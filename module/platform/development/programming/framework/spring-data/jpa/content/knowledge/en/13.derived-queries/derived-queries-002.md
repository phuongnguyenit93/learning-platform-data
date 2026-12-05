# Query lookup strategies: CREATE, USE_DECLARED_QUERY, and CREATE_IF_NOT_FOUND

When declaring a query method in Spring Data JPA, you can write conditions directly in the method name or supply a query via `@Query`, JPA named queries, and other supported declaration mechanisms. **The query lookup strategy determines where Spring Data obtains the query definition.**

This decision affects how repositories initialize, when missing configurations are detected, and the meaning of the query itself. It does not determine which SQL statement has the lowest cost in the database. For the persistence layer of a learning platform, understanding the strategy helps you replace a derived query with JPQL while keeping API behavior under control.

This lesson uses `jakarta.persistence` and Spring Data JPA APIs aligned with Spring Boot 3 / Spring Data JPA 3.x. The examples form a self-contained illustrative model; projects require Spring Data JPA, persistence configuration, and an appropriate database.

## 1. Which question does the strategy resolve?

Consider two methods:

```java
List<Course> findByCategoryOrderByCodeAsc(String category);

@Query("""
    select c
    from Course c
    where c.category = :category
      and c.published = true
    order by c.code asc
    """)
List<Course> listPublishedInCategory(
    @Param("category") String category
);
```

The first method can be parsed into condition `category = ?` and ordering by `code`. The latter already has an explicit JPQL query and a business-meaningful name.

When the repository is created, Spring Data needs to determine:

- Should it look up a declared query for the method?
- If none exists, is it permitted to parse the method name?
- If neither approach produces a valid query, where should it fail?

This is the job of the query lookup strategy. Once a query is obtained, the JPA provider translates the query representation into SQL and the database executes SQL according to its plan.

```text
Phương thức repository
        |
        v
Query lookup strategy
        |
        +-- Định nghĩa truy vấn khai báo
        |
        +-- Truy vấn suy diễn từ tên
        |
        v
JPA provider và SQL
        |
        v
Cơ sở dữ liệu
```

Distinguish two close terms: "query lookup" is finding how the query is defined for the method; "query execution" is running that query with concrete parameters.

## 2. Three options in one table

| Strategy | Selected definition source | When a declared query is missing | Derives from method name? |
| --- | --- | --- | --- |
| `CREATE` | Creates query from method name | Does not use declaration lookup as a selection step | Yes |
| `USE_DECLARED_QUERY` | Already declared query | Fails with an error, does not derive | No |
| `CREATE_IF_NOT_FOUND` | Prefers declaration; creates from name if missing | Falls back to parsing method name | Yes, when no declaration is found |

`CREATE_IF_NOT_FOUND` is the default. This describes the repository infrastructure; Spring Data JPA supports all three options. [Query Lookup Strategies Documentation](https://docs.spring.io/spring-data/jpa/reference/3.5/repositories/query-methods-details.html#repositories.query-methods.query-lookup-strategies).

The table above applies to **query methods that need resolution**. Built-in base operations such as `save`, `findById`, and `deleteById` have implementations from the base repository; they do not suddenly require `@Query` just because you select `USE_DECLARED_QUERY`. Similarly, a method implemented by a repository fragment is handled by that implementation.

## 3. Data model for the examples

A course has a code, title, content category, and publication flag. Using `code` to check results avoids depending on auto-generated IDs.

```java
package com.example.learning;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "courses")
public class Course {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true)
    private String code;

    @Column(nullable = false)
    private String title;

    @Column(nullable = false)
    private String category;

    @Column(nullable = false)
    private boolean published;

    protected Course() {
    }

    public Course(
            String code,
            String title,
            String category,
            boolean published) {
        this.code = code;
        this.title = title;
        this.category = category;
        this.published = published;
    }

    public Long getId() {
        return id;
    }

    public String getCode() {
        return code;
    }

    public String getTitle() {
        return title;
    }

    public String getCategory() {
        return category;
    }

    public boolean isPublished() {
        return published;
    }
}
```

Sample data:

| code | title | category | published |
| --- | --- | --- | --- |
| S-01 | Spring Basics | spring | true |
| S-02 | Internal Spring | spring | false |
| J-01 | Java Basics | java | true |

With parameter `"spring"`:

- A query filtering only by `category` must return `S-01, S-02`.
- A query filtering by `category` and `published = true` must return only `S-01`.

This distinction helps catch cases where the strategy selected a definition different from what the author expected.

## 4. CREATE: takes the method name as the definition

With `CREATE`, the repository can declare:

```java
package com.example.learning;

import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;

public interface CourseRepository
        extends JpaRepository<Course, Long> {

    List<Course> findByCategoryOrderByCodeAsc(String category);

    List<Course> findByCategoryAndPublishedTrueOrderByCodeAsc(
        String category
    );
}
```

The meanings of the two methods correspond respectively to:

```jpql
select c
from Course c
where c.category = :category
order by c.code asc
```

and:

```jpql
select c
from Course c
where c.category = :category
  and c.published = true
order by c.code asc
```

The JPQL snippets here explain meaning for learning; Spring Data does not have to construct those exact literal strings. In JPA, derived queries are built via the Criteria API. Property names are validated against the entity's Java model. [Spring Data JPA Query Creation Documentation](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/query-methods.html#jpa.query-methods.query-creation).

For example, `findByCategoryName` will not automatically guess which SQL column you want if the entity only has a `category` property. Renaming the column with `@Column(name = "...")` also does not make the parser switch to reading column names.

### CREATE does not mean "prefer name yet still use @Query when needed"

This is a common point of confusion. In the standard JPA mechanism examined here, `CREATE` selects the branch that builds queries from names. You cannot rely on `@Query` to rescue a name that cannot be derived.

For instance:

```java
@Query("""
    select c
    from Course c
    where c.category = :category
      and c.published = true
    """)
List<Course> listPublishedInCategory(
    @Param("category") String category
);
```

The name `listPublishedInCategory` may be very clear to readers, yet it is not a valid derived query name for this model. Under `CREATE`, the presence of the JPQL string does not turn the strategy into a declaration-first mechanism.

In Spring Data JPA 3.5 source code, the `CREATE` branch constructs a `PartTreeJpaQuery`, whereas the combined branch calls the declared-query lookup step first. This explains the example's behavior, and is not an internal API to call from applications. [JpaQueryLookupStrategy Source](https://github.com/spring-projects/spring-data-jpa/blob/3.5.x/spring-data-jpa/src/main/java/org/springframework/data/jpa/repository/query/JpaQueryLookupStrategy.java).

Therefore, choosing `CREATE` for a repository group means query methods in that group must fit name-based derivation.

## 5. USE_DECLARED_QUERY: requires a declared definition

With `USE_DECLARED_QUERY`, a business method can be written as:

```java
package com.example.learning;

import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface CourseRepository
        extends JpaRepository<Course, Long> {

    @Query("""
        select c
        from Course c
        where c.category = :category
          and c.published = true
        order by c.code asc
        """)
    List<Course> listPublishedInCategory(
        @Param("category") String category
    );
}
```

This method has a JPQL declaration, so it does not need a `findBy...` style name.

Conversely, adding:

```java
List<Course> findByCategoryOrderByCodeAsc(String category);
```

without a corresponding declaration elsewhere makes the repository invalid under this strategy. The fact that the method name is completely derivable does not override the "must have a declaration" policy.

In applications where a repository group is required to state all business queries explicitly, this choice helps catch methods missing definitions. However, it does not prove a query is business-correct, does not verify execution plans, and does not replace testing with data.

Nor should `USE_DECLARED_QUERY` be interpreted as "every query must use hand-written SQL." `@Query` contains JPQL by default. JPA named queries can also be JPQL. Native SQL is a separate option.

## 6. CREATE_IF_NOT_FOUND: prefers declarations, then derives

This mode allows a repository to mix both approaches:

```java
package com.example.learning;

import java.util.List;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface CourseRepository
        extends JpaRepository<Course, Long> {

    List<Course> findByCategoryOrderByCodeAsc(String category);

    @Query("""
        select c
        from Course c
        where c.category = :category
          and c.published = true
        order by c.code asc
        """)
    List<Course> listPublishedInCategory(
        @Param("category") String category
    );
}
```

With the sample data:

```text
findByCategoryOrderByCodeAsc("spring")
=> [S-01, S-02]

listPublishedInCategory("spring")
=> [S-01]
```

The processing flow can be illustrated as:

```mermaid
flowchart TD
    A[Query method] --> B{Tìm thấy khai báo?}
    B -->|Có| C[Tạo truy vấn từ khai báo]
    B -->|Không| D[Phân tích tên phương thức]
    C --> E{Hợp lệ?}
    E -->|Có| F[Sẵn sàng thực thi]
    E -->|Không| G[Báo lỗi]
    D --> H{Tên và thuộc tính hợp lệ?}
    H -->|Có| F
    H -->|Không| G
```

**"Not found" and "found but invalid" are two different cases.**

This example has a valid derivable name yet a declared JPQL query with a wrong property:

```java
@Query("""
    select c
    from Course c
    where c.missingCategory = :category
    """)
List<Course> findByCategoryOrderByCodeAsc(
    @Param("category") String category
);
```

With `CREATE_IF_NOT_FOUND`, do not expect Spring Data to discard the broken JPQL and run a derived query by `category`. A selected declaration that fails to build a query must be fixed. The fallback branch is not a catch-all for every declaration exception. This is clear in the source code: the combined strategy only switches branches when the lookup step signals no query exists. [CreateIfNotFoundQueryLookupStrategy Source](https://github.com/spring-projects/spring-data-jpa/blob/3.5.x/spring-data-jpa/src/main/java/org/springframework/data/jpa/repository/query/JpaQueryLookupStrategy.java).

This behavior prevents a typo from silently turning into a different query.

## 7. "Declared query" is not just @Query

In Spring Data JPA, common declaration sources include:

| Source | Example placement | What to check |
| --- | --- | --- |
| `@Query` on query method | Repository interface | JPQL/SQL string and parameters |
| JPA `@NamedQuery` | Entity metadata | Named query name and JPQL |
| Named query in `META-INF/orm.xml` | JPA configuration | Resource must be loaded by persistence unit |
| Spring Data named query properties | Default `META-INF/jpa-named-queries.properties` | Key name and resource location |

JPA named queries by convention use the form `DomainName.methodName`. For example, adding the declaration below to entity `Course`:

```java
@NamedQuery(
    name = "Course.listPublishedInCategory",
    query = """
        select c
        from Course c
        where c.category = :category
          and c.published = true
        order by c.code asc
        """
)
```

Add `import jakarta.persistence.NamedQuery;`. The repository can then declare the method without a `@Query` string:

```java
List<Course> listPublishedInCategory(
    @Param("category") String category
);
```

The named query example is **an alternative** to the `@Query` string in the previous section. Do not add duplicate definitions just to make the configuration look thorough.

A `@Query` with a query string on the method takes precedence over a convention-based JPA named query. This lets you tune a query right at the repository, while requiring maintainers to inspect the method declaration as well rather than looking only at the entity. [JPA Named Queries and @Query Documentation](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/query-methods.html#jpa.query-methods.named-queries).

For properties, `@EnableJpaRepositories` has a `namedQueriesLocation` attribute; the default lookup location is `META-INF/jpa-named-queries.properties`. Do not confuse this file with `orm.xml`: one is Spring Data's named-queries resource mechanism, and the other is JPA metadata. [EnableJpaRepositories API](https://docs.spring.io/spring-data/jpa/docs/current/api/org/springframework/data/jpa/repository/config/EnableJpaRepositories.html).

In diagnostic practice, a method that "works without `@Query`" may have found a named query. Without checking these sources, you cannot conclude it is being derived from the name.

## 8. Configuring the strategy in Java

Set the strategy on the configuration creating the repository group:

```java
package com.example.learning;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;
import org.springframework.data.repository.query.QueryLookupStrategy;

@Configuration(proxyBeanMethods = false)
@EnableJpaRepositories(
    basePackageClasses = CourseRepository.class,
    queryLookupStrategy =
        QueryLookupStrategy.Key.CREATE_IF_NOT_FOUND
)
public class JpaRepositoryConfig {
}
```

To switch policies, change the enum to:

```java
QueryLookupStrategy.Key.CREATE
```

or:

```java
QueryLookupStrategy.Key.USE_DECLARED_QUERY
```

`basePackageClasses` identifies the scanned package based on the specified class. If you want different strategies in the same application, separate repositories into packages with clear scan scopes and create corresponding configurations. Avoid having two configurations register the same repository.

This is repository infrastructure configuration, not an annotation placed individually on a query method. Nor should you invent an `application.yml` key based purely on the enum name and assume Spring Boot will understand it. The Java example above directly shows the configuration API.

In a Spring Boot application that already has explicit repository configuration, modify the configuration managing that package. When adding a new configuration, verify repository scanning, entity scanning, and persistence unit scope, especially with multiple datasources. Changing the lookup strategy does not move repositories to a different `EntityManagerFactory`.

## 9. One method name, two different results

Consider a repository with only the following query method:

```java
@Query("""
    select c
    from Course c
    where c.category = :category
      and c.published = true
    order by c.code asc
    """)
List<Course> findByCategoryOrderByCodeAsc(
    @Param("category") String category
);
```

The method name contains only the category condition. The JPQL string includes an additional published condition.

| Strategy | Definition deciding condition | Result for `"spring"` |
| --- | --- | --- |
| `CREATE` | Name `findByCategoryOrderByCodeAsc` | `S-01, S-02` |
| `USE_DECLARED_QUERY` | `@Query` string | `S-01` |
| `CREATE_IF_NOT_FOUND` | `@Query` string | `S-01` |

This is an intentional example for observing strategies. In production code, a name like `findPublishedByCategory` also does not mean the parser automatically adds `published = true`: descriptive text before `By` does not turn into a predicate. With derived queries, use explicit expressions such as `findByCategoryAndPublishedTrue...`.

The practical lesson is not to treat changing strategy as a harmless configuration tweak. If the same method has multiple interpretations, changing strategy can drop a business condition while the application still starts up cleanly.

A team using `CREATE_IF_NOT_FOUND` must also be careful when removing `@Query`: if the name is still validly derivable, the application can continue running yet switch to a query with a different meaning.

## 10. Prediction matrix before running

Assuming no named queries or custom implementations exist:

| Case | `CREATE` | `USE_DECLARED_QUERY` | `CREATE_IF_NOT_FOUND` |
| --- | --- | --- | --- |
| Valid derivable name, no declaration | Creates from name | Error: missing declaration | Creates from name |
| Non-derivable name, valid `@Query` | Name parsing error | Uses declaration | Uses declaration |
| Valid derivable name, valid `@Query` | Creates from name | Uses declaration | Uses declaration |
| Valid derivable name, `@Query` has wrong JPQL property | Creates from name in this example | Declaration error | Declaration error |
| Invalid derivable name, no declaration | Name/property error | Error: missing declaration | Name/property error |

This matrix describes simple read query methods in this lesson and does not extend to guarantees for every special annotation or every JPA provider. Independent JPA metadata errors, such as an invalid `@NamedQuery` checked by the provider when creating the persistence unit, can still cause the application to fail even if no query method selects it.

To pinpoint an error accurately, you need to know the strategy, declaration source, bootstrap process, and library version.

## 11. When do errors appear?

With default bootstrap, repositories are typically initialized and validated at application startup. Thus, wrong property names or missing declarations usually prevent the application context from starting.

However, timing also depends on the bootstrap mode:

| Bootstrap mode | What to know when checking query methods |
| --- | --- |
| `DEFAULT` | Repositories are usually created early |
| `LAZY` | Repository creation and validation can wait until first interaction |
| `DEFERRED` | Initialization is triggered at context refresh before startup completes |

Do not equate lookup strategy with bootstrap mode: one chooses how queries are resolved; the other affects when repositories are initialized. [Bootstrap Mode Documentation](https://docs.spring.io/spring-data/jpa/reference/3.5/repositories/create-instances.html#jpa.bootstrap-mode).

Also distinguish "repository created successfully" from "every query will definitely run successfully." SQL errors depending on database, permissions, actual schema, or data may surface only at execution time. In particular, native SQL does not receive the same semantic validation at query creation time as JPQL.

Do not use `LAZY` as if it fixed query errors: it may merely defer the failure to the first request.

## 12. Verifying with tests using distinguishing data

You can test each configuration with separate application contexts. To focus on strategy selection, the example below creates repositories via `JpaRepositoryFactory` inside a transactional JPA test.

Assumptions:

- Entity `Course` from section 3 is within the application's entity scan scope.
- The Spring Boot 3 project has `spring-boot-starter-data-jpa`, `spring-boot-starter-test`, and an embedded test database such as H2.
- A Spring Boot application configuration discoverable by `@DataJpaTest` exists.
- No named queries are added for the methods of the test below.

Place the test file in package `com.example.learning`:

```java
package com.example.learning;

import java.util.List;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.EnumSource;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.jpa.repository.support.JpaRepositoryFactory;
import org.springframework.data.repository.NoRepositoryBean;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;
import org.springframework.data.repository.query.QueryLookupStrategy.Key;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@DataJpaTest
class QueryLookupStrategyTest {

    @PersistenceContext
    EntityManager entityManager;

    @BeforeEach
    void insertCourses() {
        entityManager.persist(
            new Course("S-01", "Spring căn bản", "spring", true)
        );
        entityManager.persist(
            new Course("S-02", "Spring nội bộ", "spring", false)
        );
        entityManager.persist(
            new Course("J-01", "Java căn bản", "java", true)
        );
        entityManager.flush();
        entityManager.clear();
    }

    @ParameterizedTest
    @EnumSource(
        value = Key.class,
        names = {"CREATE", "CREATE_IF_NOT_FOUND"}
    )
    void derivesWhenAllowed(Key key) {
        OnlyDerivedRepository repository =
            repository(OnlyDerivedRepository.class, key);

        assertThat(
            repository.findByCategoryOrderByCodeAsc("spring")
        )
            .extracting(Course::getCode)
            .containsExactly("S-01", "S-02");
    }

    @Test
    void declaredOnlyRejectsMissingDeclaration() {
        assertThatThrownBy(() ->
            repository(
                OnlyDerivedRepository.class,
                Key.USE_DECLARED_QUERY
            )
        ).isInstanceOf(RuntimeException.class);
    }

    @ParameterizedTest
    @EnumSource(Key.class)
    void strategyChangesWhichDefinitionIsUsed(Key key) {
        ConflictingRepository repository =
            repository(ConflictingRepository.class, key);

        List<Course> result =
            repository.findByCategoryOrderByCodeAsc("spring");

        if (key == Key.CREATE) {
            assertThat(result)
                .extracting(Course::getCode)
                .containsExactly("S-01", "S-02");
        } else {
            assertThat(result)
                .extracting(Course::getCode)
                .containsExactly("S-01");
        }
    }

    @Test
    void invalidDeclarationDoesNotFallBackToMethodName() {
        assertThatThrownBy(() ->
            repository(
                InvalidDeclaredRepository.class,
                Key.CREATE_IF_NOT_FOUND
            )
        )
            .isInstanceOf(RuntimeException.class)
            .hasStackTraceContaining("missingCategory");
    }

    private <R> R repository(Class<R> type, Key key) {
        JpaRepositoryFactory factory =
            new JpaRepositoryFactory(entityManager);
        factory.setQueryLookupStrategyKey(key);
        return factory.getRepository(type);
    }

    @NoRepositoryBean
    interface OnlyDerivedRepository
            extends Repository<Course, Long> {

        List<Course> findByCategoryOrderByCodeAsc(
            String category
        );
    }

    @NoRepositoryBean
    interface ConflictingRepository
            extends Repository<Course, Long> {

        @Query("""
            select c
            from Course c
            where c.category = :category
              and c.published = true
            order by c.code asc
            """)
        List<Course> findByCategoryOrderByCodeAsc(
            @Param("category") String category
        );
    }

    @NoRepositoryBean
    interface InvalidDeclaredRepository
            extends Repository<Course, Long> {

        @Query("""
            select c
            from Course c
            where c.missingCategory = :category
            """)
        List<Course> findByCategoryOrderByCodeAsc(
            @Param("category") String category
        );
    }
}
```

`@NoRepositoryBean` here prevents the test interfaces from becoming auto-scanned repository beans; the test still passes them directly to the factory to inspect each strategy.

The public APIs `JpaRepositoryFactory(EntityManager)`, `setQueryLookupStrategyKey`, and `getRepository` provide the way to construct proxies in this test. [JpaRepositoryFactory API](https://docs.spring.io/spring-data/jpa/docs/current/api/org/springframework/data/jpa/repository/support/JpaRepositoryFactory.html), [RepositoryFactorySupport API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/core/support/RepositoryFactorySupport.html).

The crucial point of the test is **asserting the result contents**, not just asserting the repository was created. If the test data contained only published courses, queries with and without `published = true` would return the exact same result; the test would miss the difference.

A test constructing the factory directly does not verify that the application's `@EnableJpaRepositories` configuration scans the right package or uses the right persistence unit. That belongs to application-context configuration tests. Wrapped exceptions can also change across versions, so the example does not bind every missing-declaration case to a specific internal exception class.

## 13. What the strategy does not do automatically

### Does not replace transaction boundaries

Using a derived query or `@Query` does not answer whether business logic needs consistent reads within the same transaction or atomic writes across multiple entities. Place transaction boundaries by use case in services or per the application's transaction policy.

### Does not guarantee performance

Two definition approaches can produce equivalent conditions, yet performance still depends on joins, fetches, indexes, pagination, data volume, and database. Choosing `USE_DECLARED_QUERY` does not mean the query is already optimized. Choosing `CREATE` also does not mean the database always performs worse.

### Does not invent missing business conditions

The name `findByCategory` does not automatically know only published courses should be visible. If access or status conditions are required, express them in the query or an appropriate guard mechanism, then test against data capable of violating the condition.

### Does not turn every method into a query method

Base CRUD methods, default methods with bodies, and repository fragments have their own execution mechanisms. When hitting an error on a method, determine whether it is actually going through query lookup before changing the strategy.

## 14. Diagnosing by symptom

| Symptom | Possibilities to check | Fix |
| --- | --- | --- |
| `findBy...` name looks right yet repository fails missing declaration | Using `USE_DECLARED_QUERY` | Add the right declaration or pick a policy allowing derivation |
| Has `@Query` yet error reports property not found from method name | Using `CREATE`, or another method is the source of the error | Identify the right method and repository configuration |
| Removed `@Query` yet app still runs with different results | `CREATE_IF_NOT_FOUND` derived from the method name | Compare old and new conditions with distinguishing data |
| Renaming method stopped named query from being picked | Convention name `domain.method` changed | Update declaration name and tests |
| Invalid `@Query` with no fallback | Declaration exists but is invalid | Fix JPQL, properties, or parameter binding |
| Changed strategy in one config yet repository behavior unchanged | Config does not manage that package, or another scan config exists | Verify bean registration scope |
| Startup succeeds yet first call fails | Lazy bootstrap or runtime-only failure | Identify the failing stage rather than concluding the strategy was ignored |

A useful way to read stack traces is tracing from the repository bean name to the query method name, and then to the root cause. The outermost "could not create bean" exception only tells you the consequence; details like missing property, invalid query, or missing declaration point to the right fix.

Do not switch from `USE_DECLARED_QUERY` to `CREATE_IF_NOT_FOUND` just to make an error disappear without understanding which conditions the method will execute afterward.

## 15. Choosing a strategy and changing it safely

A practical workflow:

1. Define the policy for the repository group: allow mixing or require declarations for all business queries.
2. Document which package is configured by which `@EnableJpaRepositories`.
3. Audit methods whose names are validly derivable while their declarations add different conditions.
4. Write sample data distinguishing key conditions, such as unpublished courses.
5. Initialize repositories and run queries in an appropriate test environment.
6. When using native SQL or database-specific features, test on the target DBMS.
7. When changing strategy, re-evaluate queries that still start up cleanly; initialization failure is not the only signal.

`CREATE_IF_NOT_FOUND` fits a repository mixing simple name-based queries with queries needing clear JPQL expression. `USE_DECLARED_QUERY` enforces requiring explicit declarations for all query methods in that scope. `CREATE` expresses choosing name-based derivation for query methods.

This is a choice about how queries are defined and maintained. To decide, start from codebase policy and query clarity, then verify behavior with real results.

## 16. Practice exercise

Using the entity and sample data above, perform the following changes in isolated variants:

1. Keep only `findByCategoryOrderByCodeAsc` with no declaration. Predict the result or error under all three strategies.
2. Add `@Query` filtering `published = true` to the same method. Explain why `CREATE` and the other two strategies yield different results.
3. Rename it to `listPublishedInCategory` while keeping valid JPQL. Determine which strategies remain suitable.
4. Intentionally mistype `c.category` as `c.missingCategory`. Observe the error under `CREATE_IF_NOT_FOUND`.
5. Replace the `@Query` string with a convention-based JPA named query. Then rename the method and re-check lookup.
6. Remove the published condition in one query variant and check whether tests catch course `S-02` being returned.

After the practice exercise, you should be able to explain each query method's definition source, why fallback occurs or does not occur, and why a successful startup is not enough to prove a query meets requirements.
