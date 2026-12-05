# Testing Projections, Constructors, and Unloaded Data

## 1. A Correct Projection Needs More Than One Value Assertion

In the **Testing** chapter of the **SPRING_DATA_COMMONS** module, projections sit at the intersection of repository abstractions, return-type metadata, object instantiation, and each store's query capabilities.

For example, an article list screen might only need ID, title, and subtitle. The full body could be thousands of characters long. Three separate requirements must be verified:

1. Returned results contain the exact values the screen needs.
2. The projection or DTO type is instantiated properly, even when a value is allowed to be null.
3. The query path genuinely omits the full body from the dataset returned by the backend.

A test asserting only `getTitle()` does not prove the third requirement. Conversely, a SELECT with fewer columns does not prove the constructor receives arguments in the right order and types.

This lesson uses **Java 17, Spring Boot 3.5, Spring Data JPA 3.5, and Hibernate 6.6** for SQL examples. The final sections distinguish DTO constructors, JPA entities, and domains materialized by Spring Data mappers.

## 2. Distinguish Three Easily Confused States

| State | Meaning | Appropriate evidence |
| --- | --- | --- |
| Genuinely null value | Field was selected, but the record has no value | Null fixture and assertion on the result |
| Field not part of projection | The return type does not expose that field | Return-type contract |
| Unselected field or unloaded association | The execution path has not fetched that data in the current scope | Observable query/command or an appropriate load-state API |

`Optional.empty()` on a projection getter represents a null backing value per the wrapper contract. It does not on its own explain why that value is null.

Similarly, a DTO without a `body` property proves the caller does not receive that property through the DTO. It does not yet prove the application did not load the full entity and then convert it into a DTO.

You can visualize the layers to observe:

~~~text
Repository method
        |
        v
Which fields does the query select?
        |
        v
Which proxy or constructor maps the result?
        |
        v
Which getters / mappers / serializers does the caller invoke?
        |
        v
Are additional queries or data loads triggered?
~~~

Choose assertions for the right layer. Never use a symptom at the last layer to infer the entire behavior at the first layer.

## 3. Projection Type Shapes the Test Plan

| Return shape | What to test |
| --- | --- |
| Closed interface projection | Getters match properties, values, and actual query |
| Open projection using SpEL | Expression, nulls, and data the expression can access |
| DTO or record | Constructor, parameter order/types, and query mapping |
| Dynamic projection | Every type the application actually passes in |
| Nested projection | Null relationships, joins, and nested data access |
| Entity partially loaded by store mechanism | Missing-field contract, constructors, and update restrictions |

Closed projections create an optimization opportunity because required properties can be determined upfront. With open projections, SpEL expressions can access other aggregate data, so you must not assume they receive the same optimization.

Interface projections, nullable wrappers, and dynamic projections are described in [Spring Data Commons Projections](https://docs.spring.io/spring-data/commons/reference/3.5/repositories/projections.html).

A computed getter implemented as a default method using only existing getters differs from an expression accessing additional target attributes. Inspect what data the computation actually requires rather than judging solely by the getter name.

## 4. Running Example: Article List

The following public types are placed in separate Java files under the same `example.article` package. The application has Boot configuration in an appropriate package to discover entities and repositories.

For integration tests, you need JPA, Boot's test libraries, and a suitable test database. Minimal examples can use H2 in test scope; for dialect-dependent requirements, verify the same behavior on a backend representative of your project.

### 4.1. Entity with Full Content

~~~java
package example.article;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "article_record")
public class Article {

    @Id
    @GeneratedValue
    private Long id;

    @Column(name = "title_text", nullable = false)
    private String title;

    @Column(name = "subtitle_text")
    private String subtitle;

    @Column(name = "body_text", nullable = false, length = 4096)
    private String body;

    private boolean published;

    protected Article() {
    }

    public Article(
            String title,
            String subtitle,
            String body,
            boolean published) {

        this.title = title;
        this.subtitle = subtitle;
        this.body = body;
        this.published = published;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public String getSubtitle() {
        return subtitle;
    }

    public String getBody() {
        return body;
    }

    public boolean isPublished() {
        return published;
    }
}
~~~

The column name `body_text` is declared explicitly to serve the SELECT-inspection requirement. The example does not mark `body` as lazy: omitting `body` must come from the projection path rather than relying on assumptions about lazy basic fields.

### 4.2. Closed Interface Projection

~~~java
package example.article;

import java.util.Optional;

public interface ArticleTitle {

    Long getId();

    String getTitle();

    Optional<String> getSubtitle();
}
~~~

The getters correspond to properties of `Article`. The `subtitle` getter uses a wrapper so callers handle the null case explicitly.

The projection does not extend `Article`, and `Article` does not implement this interface. Returning a supertype of the entity is not equivalent to creating an independent view.

### 4.3. DTO as a Record

~~~java
package example.article;

public record ArticleCard(
        Long id,
        String title,
        String subtitle) {

    public ArticleCard {
        if (id == null) {
            throw new IllegalArgumentException("Missing id");
        }

        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException("Missing title");
        }
    }
}
~~~

The record has a canonical constructor for the three components of the view. It allows a null subtitle while requiring ID and title.

Do not add a “body must have a value” rule to this constructor: `body` is not part of the card's contract. Rules requiring full data belong in a type or operation that has full data available to check.

### 4.4. Repository

~~~java
package example.article;

import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;

public interface ArticleRepository
        extends JpaRepository<Article, Long> {

    List<ArticleTitle>
    findByPublishedTrueOrderByTitleAscIdAsc();

    @Query("""
            select new example.article.ArticleCard(
                a.id, a.title, a.subtitle)
              from Article a
             where a.published = true
             order by a.title asc, a.id asc
            """)
    List<ArticleCard> findPublishedCards();

    <T> List<T> findByPublishedTrueOrderByTitleAscIdAsc(
            Class<T> viewType);
}
~~~

The DTO query uses an explicit constructor expression with the fully qualified class name. The dynamic query allows choosing the view type at the call site.

JPA has dedicated mechanisms for interface projections, DTO constructor expressions, and nested relationship queries. See [Using Projections with JPA](https://docs.spring.io/spring-data/jpa/reference/3.5/repositories/projections.html#projections.jpa).

Do not guess at changing the return type of a base CRUD method to create a projection. The example uses dedicated query methods for this purpose.

## 5. Constructor Unit Test: Verify the DTO Contract

~~~java
package example.article;

import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class ArticleCardTest {

    @Test
    void acceptsMissingOptionalSubtitle() {
        ArticleCard card = new ArticleCard(7L, "Alpha", null);

        assertThat(card.id()).isEqualTo(7L);
        assertThat(card.title()).isEqualTo("Alpha");
        assertThat(card.subtitle()).isNull();
    }

    @Test
    void rejectsBlankTitle() {
        assertThatThrownBy(
                () -> new ArticleCard(7L, " ", null))
                .isInstanceOf(IllegalArgumentException.class)
                .hasMessage("Missing title");
    }

    @Test
    void rejectsMissingId() {
        assertThatThrownBy(
                () -> new ArticleCard(null, "Alpha", null))
                .isInstanceOf(IllegalArgumentException.class)
                .hasMessage("Missing id");
    }
}
~~~

These tests prove the constructor accepts or rejects inputs per contract. They do not prove the query feeds the right data into the constructor.

Integration tests are still necessary to catch swapped title/subtitle arguments, missing parameters, or incompatible result types. Two parameters both typed `String` mean a parameter-order swap can slip past pure type checking.

Do not mock `ArticleCard` in mapping tests. When the object is mocked, the real constructor may never execute at all.

## 6. Capturing SQL in a Hibernate Integration Test

To verify the requirement not to select `body`, the example uses `StatementInspector`. This is a Hibernate API that observes SQL before the JDBC statement is prepared, not a generic Commons API.

According to the [StatementInspector 6.6 API](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/resource/jdbc/spi/StatementInspector.html), an inspector registered on the session factory can be shared across sessions. The collector below stores data per thread for the imperative JPA example running on the test-calling thread.

### 6.1. Collector Used in Tests

~~~java
package example.article;

import java.util.ArrayList;
import java.util.List;

import org.hibernate.resource.jdbc.spi.StatementInspector;

public final class SqlCapture implements StatementInspector {

    private final ThreadLocal<List<String>> captured =
            ThreadLocal.withInitial(ArrayList::new);

    @Override
    public String inspect(String sql) {
        captured.get().add(sql);
        return sql;
    }

    public List<String> statements() {
        return List.copyOf(captured.get());
    }

    public void reset() {
        captured.remove();
    }
}
~~~

`inspect` returns the SQL untouched so execution behavior does not change. `reset` starts a measurement window and cleans up thread-local data after the test.

This is a small collector for a synchronous example. When work runs on other threads, you need a mechanism tying statements to the right scenario; do not assume `ThreadLocal` follows asynchronous tasks.

### 6.2. Registering via Test Configuration

~~~java
package example.article;

import org.springframework.boot.autoconfigure.orm.jpa.HibernatePropertiesCustomizer;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;

@TestConfiguration(proxyBeanMethods = false)
public class SqlCaptureConfiguration {

    @Bean
    SqlCapture sqlCapture() {
        return new SqlCapture();
    }

    @Bean
    HibernatePropertiesCustomizer statementInspector(
            SqlCapture capture) {

        return properties -> properties.put(
                "hibernate.session_factory.statement_inspector",
                capture);
    }
}
~~~

`HibernatePropertiesCustomizer` lets you add properties before Boot creates `EntityManagerFactory`. See the [HibernatePropertiesCustomizer API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/autoconfigure/orm/jpa/HibernatePropertiesCustomizer.html).

If the project already configures another inspector, integrate with the existing configuration. Do not blindly replace it and strip away other instrumentation the project relies on.

## 7. Integration Test for Values, Constructors, and Selected Columns

### 7.1. Fixture with Distinguishable Data

| Article | Subtitle | Body | Published | Purpose |
| --- | --- | --- | --- | --- |
| Alpha | null | Long non-empty string | true | Test valid null handling |
| Beta | Preview | Long non-empty string | true | Test distinct mapped values |
| Draft | Hidden | Non-empty string | false | Catch missing filter condition |

`Body` must contain real data. If the fixture left `body` null, a null result assertion could not distinguish “body was not selected” from “a null value was selected.”

### 7.2. Complete Test

~~~java
package example.article;

import java.util.List;
import java.util.Locale;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.boot.test.autoconfigure.orm.jpa.TestEntityManager;
import org.springframework.context.annotation.Import;

import static org.assertj.core.api.Assertions.assertThat;

@DataJpaTest(properties = {
        "spring.jpa.hibernate.ddl-auto=create-drop",
        "spring.jpa.properties.hibernate.use_sql_comments=false",
        "spring.jpa.properties.hibernate.cache.use_query_cache=false",
        "spring.jpa.properties.hibernate.cache.use_second_level_cache=false"
})
@Import(SqlCaptureConfiguration.class)
class ArticleViewsTest {

    @Autowired
    private ArticleRepository repository;

    @Autowired
    private TestEntityManager entityManager;

    @Autowired
    private SqlCapture sqlCapture;

    private Long alphaId;
    private Long betaId;

    @BeforeEach
    void setUp() {
        String body = "BODY_" + "x".repeat(2048);

        Article alpha = repository.save(
                new Article("Alpha", null, body, true));
        Article beta = repository.save(
                new Article("Beta", "Preview", body, true));

        repository.save(
                new Article("Draft", "Hidden", body, false));

        entityManager.flush();
        alphaId = alpha.getId();
        betaId = beta.getId();
        entityManager.clear();

        sqlCapture.reset();
    }

    @AfterEach
    void clearCapturedSql() {
        sqlCapture.reset();
    }

    @Test
    void mapsClosedProjectionAndNullableWrapper() {
        List<ArticleTitle> views = repository
                .findByPublishedTrueOrderByTitleAscIdAsc();

        assertThat(views)
                .extracting(ArticleTitle::getTitle)
                .containsExactly("Alpha", "Beta");

        assertThat(views.get(0).getId()).isEqualTo(alphaId);
        assertThat(views.get(0).getSubtitle()).isEmpty();

        assertThat(views.get(1).getId()).isEqualTo(betaId);
        assertThat(views.get(1).getSubtitle())
                .contains("Preview");

        assertNoBodyInObservedSelects();
    }

    @Test
    void mapsConstructorExpressionIntoRecord() {
        List<ArticleCard> cards =
                repository.findPublishedCards();

        assertThat(cards).containsExactly(
                new ArticleCard(alphaId, "Alpha", null),
                new ArticleCard(betaId, "Beta", "Preview"));

        assertNoBodyInObservedSelects();
    }

    @Test
    void mapsDynamicProjectionIntoRequestedDto() {
        List<ArticleCard> cards = repository
                .findByPublishedTrueOrderByTitleAscIdAsc(
                        ArticleCard.class);

        assertThat(cards).containsExactly(
                new ArticleCard(alphaId, "Alpha", null),
                new ArticleCard(betaId, "Beta", "Preview"));

        assertNoBodyInObservedSelects();
    }

    private void assertNoBodyInObservedSelects() {
        List<String> selects = sqlCapture.statements().stream()
                .map(sql -> sql.toLowerCase(Locale.ROOT))
                .filter(sql -> sql.stripLeading()
                        .startsWith("select"))
                .toList();

        assertThat(selects).isNotEmpty();

        assertThat(selects).allSatisfy(sql ->
                assertThat(sql)
                        .contains("title_text", "subtitle_text")
                        .doesNotContain("body_text", "*"));
    }
}
~~~

The example assumes an isolated test database with no seed data outside the fixture. `create-drop` generates the illustrative schema in that environment; migration testing is a separate goal.

### 7.3. Why Does Data Preparation Order Matter?

The fixture is saved and flushed before clearing the persistence context. Only after that is the SQL collector reset.

If you reset before flushing, the fixture `INSERT`s can leak into the observation window. If entities stay in the persistence context or query cache is enabled for a different scenario, the test may fail to observe the real data-loading path under evaluation.

Assertions invoke the projection getters before inspecting the captured SQL. Thus, the measurement window also covers how the caller accesses values in the example.

The test requires at least one real `SELECT` so an empty SQL list cannot make “does not contain body” pass vacuously.

### 7.4. What Do the SQL Assertions Protect?

For the simple queries in the example, the test checks that observed `SELECT` statements include the needed columns, omit `body_text`, and do not use a wildcard.

Do not compare exact SQL strings, aliases, or whitespace generated by Hibernate. Those details can change while the contract being protected still holds.

This is statement/column-level evidence for the JPA path under test. It is not a measurement of physical bytes read from disk by the database.

If a query includes subqueries, aggregates, comments, or complex structure, use an observer/parser more capable than this illustrative helper. Do not generalize a simple string check into a universal rule for all SQL.

## 8. DTO Constructors, Entity Constructors, and Persistence Creators Differ

| Object | Mechanism to verify | Typical mistake |
| --- | --- | --- |
| Example record DTO | Canonical constructor receiving projection results | Swapped arguments, out-of-contract nulls |
| DTO class with multiple constructors | Constructor-selection metadata or query constructor expression | Picking wrong signature, missing required info |
| JPA entity | JPA provider's entity creation and loading mechanism | Misapplying another module's creator rules |
| Domain created by Spring Data mapper | Creator and property population of that module | Constructor requiring a field absent from results |

`@PersistenceCreator` marks the preferred constructor or factory in mechanisms that support it. The annotation does not supply a field omitted by the query and does not fix a wrong argument order in a JPQL constructor expression. See the [PersistenceCreator API](https://docs.spring.io/spring-data/commons/docs/3.5.x/api/org/springframework/data/annotation/PersistenceCreator.html).

When using a DTO class with multiple constructors for metadata-inferred projections, declare the appropriate constructor per the module's rules. With ordinary classes, also ensure required parameter-name metadata is present in the build.

Do not apply Commons' materialization algorithm verbatim to JPA entities. [Object Mapping Fundamentals](https://docs.spring.io/spring-data/commons/reference/3.5/object-mapping.html) defines the scope of this mapping layer and directs readers to consult the store module.

A constructor can work when called directly with `new` yet still not be chosen by the mapper. Therefore, test directly through the real repository/converter for important cases.

## 9. Unloaded Data and Domain Invariants

Suppose a full domain object requires a non-null `body` in its constructor. If a store allows a query selecting only ID and title and then materializing that same domain class, the constructor may receive inputs insufficient to uphold the invariant.

Do not fix this by automatically supplying an empty `body` just so reading succeeds, if an empty `body` has a distinct business meaning. The right design is usually a separate read model containing only the fields actually selected.

A test plan should separate:

1. Unit tests for full-domain invariants.
2. Unit tests for read-DTO contracts.
3. Integration tests for each repository path's mapping.
4. Verification of queries/commands that restrict data as required.

Missing fields, fields with null values, and fields with default values need separate fixtures if they carry different meanings. For primitive types, do not assume a missing field is always converted to `0` or `false` identically across all mappers; object instantiation or conversion failures may occur.

Fields such as version, review status, or auditing metadata also do not magically appear in a view simply because the full domain has them.

A partially read object should not be treated as a full aggregate for save operations. If updating from a list screen, pass the ID with an explicit update command and load/coordinate the data required by business logic.

## 10. Nested Projections, Lazy Loading, and Real Consumers

### 10.1. Nested Projections Do Not Guarantee Fewer Joins

In JPA, projections restrict top-level attributes; nested property paths requiring joins can still materialize broader relationship data. A small nested interface does not prove the backend selected only a single nested column.

If the requirement is “do not load the author relationship,” do not put an `author` getter on the view and assume the relationship stays unloaded. Observe the queries and behavior as the consumer reads data.

### 10.2. Use a Load-State API for Appropriate Entities

For entities that genuinely have lazy associations, you can inspect load state with `PersistenceUnitUtil.isLoaded(entity, attributeName)` before accessing the association.

This API is for entities belonging to a persistence unit, not for arbitrary use on record DTOs or projection interface proxies. See [Jakarta Persistence PersistenceUnitUtil](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/PersistenceUnitUtil.html).

Do not call the association getter, `toString()`, or a deep assertion that can trigger loading before measuring state. Once accessed, the test observes a different point in time than intended.

### 10.3. Measure Downstream Result Usage as Well

An initial query can be small while a mapper, serializer, or computed getter fetches more data afterward. When the contract covers an entire screen or API response, the observation window must include that consumer.

When the requirement is no extra queries after leaving the repository, capture SQL before and after running the real mapper or serialization. If using a projection capable of deferred access, test at the transaction boundary the application actually uses.

Do not treat “no extra query fired right when receiving the list” as proof that subsequent operations will not load more data.

## 11. Applying to Other Stores

With MongoDB, field restrictions and returned documents are what you observe instead of `SELECT`. The documentation shows examples selecting only specific fields, where omitted properties are not populated as in a full read. See [JSON-based Query Methods and Field Restriction](https://docs.spring.io/spring-data/mongodb/reference/4.5/mongodb/repositories/query-methods.html#mongodb.repositories.queries.json-based).

When testing, inspect both the command/projection sent to MongoDB and the mapped object. A null Java property alone does not reliably distinguish whether the source document contained null or the field was excluded from the result.

With JDBC or R2DBC, use the query/mapping observability of the respective module and driver. For reactive flows, ensure the pipeline is subscribed to, all results are read, and completion occurs within the observation scope; merely constructing a publisher does not execute the query.

Shared names like `Projection`, `Repository`, or common annotations do not give all stores the same constructor, join, or data-loading mechanics. Your test suite must exercise the capabilities your application genuinely relies on.

## 12. Defect Matrix and How to Catch Them

| Possible defect | Discriminating test |
| --- | --- |
| Getter points to the wrong property | Fixture with distinct values, assert each field |
| Null subtitle breaks the caller | Null fixture and corresponding wrapper/DTO test |
| Two `String` parameters swapped | Integration test of constructor with distinct values |
| Mapper chooses the wrong constructor | Read through real repository/converter |
| DTO omits `body` yet query still loads full entity | Observe `SELECT`/command across both query and consumer |
| SQL uses a wildcard | Check explicitly for wildcards, not just `body` column name |
| Query cache suppresses statements | Require observable queries in the measurement scenario |
| Nested getter triggers extra queries | Measure even after accessing getters |
| Assertion accidentally loads an association | Check load state before access, avoid deep traversal |
| Missing field treated as complete data | Separate tests for read model and update operations |
| Constructor unit test passes while mapping fails | Keep integration tests for real DTO instantiation paths |
| Dynamic projection works for only one type | Execute all view types the application actually uses |

A useful projection test suite must prove the right values, the right object-creation path, and the right queried data scope. Every conclusion should rest on direct evidence from the layer under test while keeping the boundaries of the chosen storage module clear.
