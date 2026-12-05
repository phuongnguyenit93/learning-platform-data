# Dynamic projections with a Class<T> parameter

A customer query can serve multiple read needs: a picker list needs only full names, a summary screen needs the ID as well, and a business use case needs the full entity. When the filtering conditions are the same, Spring Data JPA lets you select the result type at call time through a `Class<T>` parameter.

This mechanism is called dynamic projections. It reuses the query declaration and condition contract without turning the repository into a mapper for arbitrary classes. The selected type must still fit the entity model, the query, and the projection mechanisms supported by Spring Data JPA.

This lesson uses Spring Data JPA 3.5 as reference. Examples focus on derived queries to show the mechanism most clearly, then distinguish limitations when `@Query`, native SQL, or association graphs are involved.

## 1. Core syntax

A basic method:

```java
<T> List<T> findByLastName(String lastName, Class<T> projectionType);
```

Components:

| Component | Role |
|---|---|
| `<T>` before the return type | Declares the type parameter for the method. |
| `List<T>` | List of elements in the type chosen by the caller. |
| `lastName` | Parameter participating in the filter condition. |
| `Class<T>` | Type token for the framework to determine which projection to build. |

The caller provides both runtime intent and type information to the compiler:

```java
List<CustomerNameView> names = repository.findByLastName(
        "Nguyễn", CustomerNameView.class);

List<CustomerSummary> summaries = repository.findByLastName(
        "Nguyễn", CustomerSummary.class);
```

Spring Data describes `Class<T>` as a parameter selecting the type when invoking a query method; you can select the root aggregate or a supported projection. [Spring Data JPA 3.5: Dynamic Projections](https://docs.spring.io/spring-data/data-jpa/reference/3.5/repositories/projections.html#projections.dynamic).

"Dynamic" here means selecting the result type at call time, not automatically adding/removing arbitrary filter conditions from a request.

## 2. Entity model for the examples

```java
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

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "first_name", nullable = false)
    private String firstName;

    @Column(name = "last_name", nullable = false)
    private String lastName;

    @Column(name = "email_address")
    private String email;

    protected Customer() {
    }

    public Customer(
            Long tenantId,
            String firstName,
            String lastName,
            String email) {
        this.tenantId = tenantId;
        this.firstName = firstName;
        this.lastName = lastName;
        this.email = email;
    }

    public Long getId() {
        return id;
    }

    public Long getTenantId() {
        return tenantId;
    }

    public String getFirstName() {
        return firstName;
    }

    public String getLastName() {
        return lastName;
    }

    public String getEmail() {
        return email;
    }
}
```

The entity omits validation to focus on projections. Projection names use Java properties such as `firstName`, not physical column names such as `first_name`.

In the example, the views sit outside the entity's type hierarchy. Do not require `Customer` to implement `CustomerNameView`; returning a supertype or interface that is itself a type of the entity can return full entities instead of an optimized projection as intended.

## 3. Two selectable projection types

### Interface projection

```java
public interface CustomerNameView {

    String getFirstName();

    String getLastName();

    default String getFullName() {
        return getFirstName() + " " + getLastName();
    }
}
```

Accessors match `Customer` properties. The default method merely combines values already present, letting callers read a display name without requiring access to additional graphs.

Interface projections are provided as proxy implementations by the framework. Callers use the interface without relying on runtime-generated proxy class names.

### Record DTO

```java
public record CustomerSummary(
        Long id,
        String firstName,
        String lastName) {
}
```

The record provides a constructor matching its components and accessors like `id()`, `firstName()`. It needs neither `@Entity` nor an ID mapping to act as a DTO projection.

Interfaces and DTO classes/records use different result-construction mechanisms. Spring Data JPA can use tuples to build interface projections, whereas class-based projections tie into JPA constructor mechanisms on corresponding query paths. [Spring Data JPA: Using Projections with JPA](https://docs.spring.io/spring-data/data-jpa/reference/3.5/repositories/projections.html#projections.jpa).

## 4. One repository, same conditions, multiple return types

```java
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;

public interface CustomerRepository extends JpaRepository<Customer, Long> {

    <T> List<T> findByTenantIdAndLastNameOrderByIdAsc(
            Long tenantId,
            String lastName,
            Class<T> projectionType);
}
```

Ways to call:

```java
List<CustomerNameView> names =
        repository.findByTenantIdAndLastNameOrderByIdAsc(
                10L, "Nguyễn", CustomerNameView.class);

List<CustomerSummary> summaries =
        repository.findByTenantIdAndLastNameOrderByIdAsc(
                10L, "Nguyễn", CustomerSummary.class);

List<Customer> entities =
        repository.findByTenantIdAndLastNameOrderByIdAsc(
                10L, "Nguyễn", Customer.class);
```

All three preserve the tenant and last-name conditions along with ID ordering. What changes is the requested representation type and how the framework constructs results per projection.

You do not need to declare three nearly identical methods just to vary the return type. Java also does not permit overloading solely by return type with identical parameter lists.

However, each call is still a separate query execution via the corresponding mechanism. Dynamic projection does not mean calling once caches all DTO variants so subsequent calls skip querying.

## 5. How much safety does type T provide?

When passing `CustomerSummary.class`, the compiler infers the element type as `CustomerSummary`:

```java
List<CustomerSummary> rows =
        repository.findByTenantIdAndLastNameOrderByIdAsc(
                tenantId, lastName, CustomerSummary.class);
```

However, the compiler does not automatically validate all Spring Data mapping rules. A DTO with a wrong property name, mismatched constructor, or unconvertible type can still fail when the framework parses or executes the query.

Distinguish two layers:

```text
Java generic type safety
    -> liên hệ Class<T> với T ở chữ ký gọi

Projection mapping contract
    -> tên property, constructor, query và kiểu dữ liệu có tương thích không
```

Do not use raw `Class`, raw `List`, or unchecked casts to mask generic inference errors. Those shortcuts can delay mapping errors until the caller extracts elements or reads fields.

`Object.class`, a random DTO, or a collection class does not become a valid projection automatically. With `Page<T>`, the selector remains the element type such as `CustomerSummary.class`, not `Page.class`.

## 6. Which Class<T> is the selector, and which Class is a query argument?

Spring Data inspects `Class`-typed parameters to detect dynamic projections. When the parameter's generic type matches the projection result type, that parameter is used for projection selection and is no longer a regular query argument or SpEL variable as you might have expected.

Example:

```java
<T> List<T> findByLastName(String lastName, Class<T> projectionType);
```

`projectionType` is not a condition equivalent to:

```text
where một thuộc tính class = projectionType
```

The documentation explicitly notes that if you genuinely need a `Class` parameter as a query argument, declare a different suitable generic type, such as `Class<?>`, rather than letting the framework recognize it as a projection selector. [Spring Data JPA: Dynamic Projection Parameters](https://docs.spring.io/spring-data/data-jpa/reference/3.5/repositories/projections.html#projections.dynamic).

This does not mean simply changing it to `Class<?>` makes any arbitrary query know how to compare classes. The query must still have a valid expression and a parameter type matching that purpose.

If a method needs both a selector and a class value for filtering, name them clearly and test how each parameter binds. Avoid two overly similar generic parameters that leave readers unsure which participates in the query.

## 7. Requirements for DTO classes and constructors

For class-based derived projections, the framework needs to know which properties to pass into the constructor. A suitable constructor, discoverable parameter names, and compatible data types are what you must verify.

Simple records usually reduce ambiguity because components clearly declare the contract:

```java
public record CustomerSummary(Long id, String firstName, String lastName) {
}
```

For classes with multiple constructors, you may need to mark the constructor with `@PersistenceCreator`:

```java
import org.springframework.data.annotation.PersistenceCreator;

public class CustomerSummaryDto {

    private final Long id;
    private final String firstName;
    private final String lastName;

    public CustomerSummaryDto(Long id) {
        this(id, null, null);
    }

    @PersistenceCreator
    public CustomerSummaryDto(Long id, String firstName, String lastName) {
        this.id = id;
        this.firstName = firstName;
        this.lastName = lastName;
    }

    public Long getId() {
        return id;
    }

    public String getFirstName() {
        return firstName;
    }

    public String getLastName() {
        return lastName;
    }
}
```

This is an alternative to a record in the example, not a requirement to provide multiple constructors. Without a real need, a single clear constructor is usually simpler.

Do not name constructor parameters `x`, `y`, `z` and expect the framework to guess `id`, `firstName`, `lastName` across every projection path. With regular classes, compiler configuration preserving parameter-name metadata must also be checked according to project setup.

A DTO having getters is not enough by itself if the framework instantiates it via constructor and the constructor does not match the results.

## 8. Closed, open, and nested interfaces have different limits

### Closed projection

When accessors match the properties to read, the framework has enough metadata to optimize data selection where query capabilities allow. `CustomerNameView` is a simple example.

### Open projection

An interface using SpEL can access other target attributes, such as computing a value from aggregates. Because the framework cannot always know beforehand all data the expression may use, do not assume it selects only two columns as a closed projection would.

If you only need to combine two existing accessors, a default method like the full-name example expresses intent more clearly than a complex expression.

### Nested projection

An interface can express a nested view of an association, yet that does not guarantee the provider selects only a single small column at each level. JPA documentation notes that accessing nested properties with joins can cause the corresponding association to be materialized more fully than expected. [Spring Data JPA: Projection Limits](https://docs.spring.io/spring-data/data-jpa/reference/3.5/repositories/projections.html).

Do not treat a `SomeNestedView.class` selector as a promise of no joins, no N+1, and no persistence-context requirement. Inspect actual SQL and access boundaries if a view traverses relationships.

DTO classes also do not automatically support every nested-object construction style that interface projections do. A report with a custom DTO graph usually needs explicitly designed queries/mappings.

## 9. Combining dynamic projections with pagination

You can declare a dynamic element type inside a `Page`:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

<T> Page<T> findByTenantIdAndLastName(
        Long tenantId,
        String lastName,
        Pageable pageable,
        Class<T> projectionType);
```

Calling:

```java
Pageable pageable = PageRequest.of(
        0,
        20,
        Sort.by(Sort.Order.asc("lastName"), Sort.Order.asc("id")));

Page<CustomerSummary> page = repository.findByTenantIdAndLastName(
        tenantId, "Nguyễn", pageable, CustomerSummary.class);
```

Requires appropriate `PageRequest` and `Sort` imports. Choosing a sort with a stable tie-breaker ensures deterministic pagination when multiple customers share the same last name.

Dynamic projections do not eliminate `Page`'s total-count cost under the query mechanism. If you need to optimize away counting, choose an appropriate return type or read approach rather than just changing the selector.

When queries involve joins, distinct, or a custom count query, verify both element counts and totals. A right DTO type does not prove pagination metadata is accurate.

Do not sort arbitrarily by DTO field names if those fields are not supported property paths or aliases in the query. If the UI sends sort options, map them to an application-allowed set.

## 10. With @Query, the selector does not rewrite arbitrary queries

A query string interacts with projections under specific rules. With JPQL, class-based projections rely on constructor expressions or query rewriting supported by Spring Data for that query shape.

If the query is already fixed:

```jpql
select new com.example.customer.CustomerSummary(c.id, c.firstName, c.lastName)
from Customer c
```

the DTO type is hardcoded directly in the expression. Do not pass `Class<T>` assuming choosing another class will automatically rewrite the constructor name inside.

Spring Data can support rewriting for certain compatible entity selects or select items, yet it does not act as a universal query converter. Queries already containing a constructor expression must be evaluated under their own rules. [Spring Data JPA: DTO Query Rewriting](https://docs.spring.io/spring-data/data-jpa/reference/3.5/repositories/projections.html#projections.dto-rewriting).

When a use case has two select shapes differing in aggregates, joins, or aliases, two explicit query methods can be easier to understand than one generic method trying to serve both.

Dynamic projections fit best when options differ only in views over a dataset with the same meaning, not when each selector implicitly triggers a different business report.

## 11. Native SQL requires clear column and mapping contracts

Native queries use database table/column names rather than a Java property model fully translated by the derived parser. Interface projections need matching aliases and types; DTO classes need result compatibility with constructors or a supported result mapping.

With native DTOs, column ordering, numeric types, aliases, nulls, and the version/provider's mapping mechanism must all be verified. Cases that do not match directly may need `@SqlResultSetMapping` or an explicit mapping mechanism for the technology in use.

Do not claim native queries never support DTOs across all versions, nor claim `Class<T>` makes every native query support every DTO. Consult documentation for your exact Spring Data JPA and provider line, backed by integration tests executing the query.

If a native query returns five fixed columns, the caller choosing a two-field DTO does not prove the database sent only two columns. The SQL shape itself must be inspected directly.

## 12. Entities, scalar DTOs, and projections do not share lifecycles

When choosing `Customer.class`, the result is an entity belonging to the persistence model. Inside a suitable transaction/persistence context, it can be managed, undergo dirty checking, and expose associations per mapping.

When choosing a record containing only scalars like `CustomerSummary`, the DTO instance is not a managed entity. Changing a value in a mutable DTO also does not trigger an UPDATE via dirty checking like modifying a managed entity.

An interface projection is a view created by the projection mechanism, not an entity write API. Do not take the fact that it has entity-like getters to infer that subsequent operations share the entity lifecycle.

If a DTO or view contains a reference to an entity, that reference itself can carry separate persistence semantics. If you want a read model independent of managed graphs, design scalar fields or explicit DTO structures as needed.

Do not call `repository.save(dto)` expecting Spring Data to look up the entity and update the selected fields. Read projections and update commands are two different contracts.

## 13. Choose types intentionally at the service boundary

A service can expose concrete methods:

```java
import java.util.List;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@Transactional(readOnly = true)
public class CustomerReadService {

    private final CustomerRepository repository;

    public CustomerReadService(CustomerRepository repository) {
        this.repository = repository;
    }

    public List<CustomerNameView> names(Long tenantId, String lastName) {
        return repository.findByTenantIdAndLastNameOrderByIdAsc(
                tenantId, lastName, CustomerNameView.class);
    }

    public List<CustomerSummary> summaries(Long tenantId, String lastName) {
        return repository.findByTenantIdAndLastNameOrderByIdAsc(
                tenantId, lastName, CustomerSummary.class);
    }
}
```

The example assumes `tenantId` was determined and authorized at an appropriate boundary. Passing `tenantId` still requires validation; dynamic projections do not add authorization automatically.

Keeping the repository method generic while giving the service explicit return types has benefits:

- Clear visibility into which use case reads which fields.
- Avoids exposing the full-entity option to every caller.
- Keeps response contracts independent of a class-name string sent by users.
- Easy to swap a single use case's DTO without changing other APIs.

If an API lets clients select display modes, map bounded modes like "compact" or "summary" to application-allowed types. Never resolve an arbitrary class name from a request and pass it directly into the repository.

Projections limit selected fields by contract, yet do not replace row-level or field-level authorization checks. A generic method can return entities if an internal caller selects the entity class; that capability must be used deliberately.

## 14. Test projections with real queries

An integration test must verify that the same conditions still filter accurately and each type materializes properly. Example with the declared entity, projections, and repository:

```java
import java.util.List;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.junit.jupiter.api.Test;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;

import static org.assertj.core.api.Assertions.assertThat;

@DataJpaTest
class CustomerDynamicProjectionTest {

    @Autowired
    CustomerRepository repository;

    @PersistenceContext
    EntityManager entityManager;

    @Test
    void selectsRepresentationWithoutChangingTenantFilter() {
        Customer expected = new Customer(
                10L, "An", "Nguyễn", "an@example.test");
        Customer otherTenant = new Customer(
                20L, "Bình", "Nguyễn", "binh@example.test");

        repository.saveAllAndFlush(List.of(expected, otherTenant));
        Long expectedId = expected.getId();
        entityManager.clear();

        List<CustomerNameView> names =
                repository.findByTenantIdAndLastNameOrderByIdAsc(
                        10L, "Nguyễn", CustomerNameView.class);

        assertThat(names).hasSize(1);
        assertThat(names.get(0).getFullName()).isEqualTo("An Nguyễn");

        List<CustomerSummary> summaries =
                repository.findByTenantIdAndLastNameOrderByIdAsc(
                        10L, "Nguyễn", CustomerSummary.class);

        assertThat(summaries).containsExactly(
                new CustomerSummary(expectedId, "An", "Nguyễn"));

        List<Customer> entities =
                repository.findByTenantIdAndLastNameOrderByIdAsc(
                        10L, "Nguyễn", Customer.class);

        assertThat(entities).hasSize(1);
        assertThat(entities.get(0).getId()).isEqualTo(expectedId);
        assertThat(entityManager.contains(entities.get(0))).isTrue();
    }
}
```

The test assumes the application has appropriate Spring Boot configuration and test database. It intentionally includes a customer from another tenant with the same last name to verify the selector does not drop the filter.

Also test according to the real contract:

- Nullable fields and interface/constructor wrapper types.
- Empty and multi-element results.
- Sorting, paging, and total element counts.
- DTOs with multiple constructors if the project uses them.
- Query strings or native mappings when not using derived queries.
- Nested projections and SQL counts if associations are targeted.

A mocked repository returning canned DTOs cannot test the dynamic projection mechanism. It can only help verify a service passes the right class when that is a separate unit-test goal.

## 15. Evaluate performance gains with real data

Dynamic projections help reuse a filter query while selecting a smaller representation. They do not automatically guarantee:

- Every selector emits SQL with the same column count or joins.
- Every interface fetches only the fields visible in Java.
- No extra queries fire when reading nested data.
- `Page` skips counting.
- DTOs are always faster than entities across all queries and data sizes.

Evaluate using observable factors:

```text
SQL thực được sinh
+ cột và join được chọn
+ số query
+ số hàng trả về
+ chi phí materialization
+ lượng dữ liệu caller thực sự dùng
```

A two-field view over a wide table can provide clear gains. Yet if the query already needs a heavy join or special aggregate, picking a dynamic projection may not address the main cost.

Do not optimize solely by checking how short the final JSON looks. The full entity may have been loaded before the serializer dropped fields; compact response payloads do not prove compact database queries.

## 16. Common mistakes

| Symptom | What to check |
|---|---|
| Generic compile fails to infer expected type | Is `T` properly linked between return type and `Class<T>`, or are raw types/casts used? |
| DTO fails to instantiate | Constructor, parameter/component names, data types, and query shape. |
| Interface getter lacks expected value | Does getter match property or alias under the query path in use? |
| Selector class fails to bind into query | Parameter was recognized as dynamic selector rather than a normal query argument. |
| Picked different DTO yet query builds old DTO | Is there a hardcoded constructor expression in JPQL? |
| Full entity returned despite picking an interface | Is the interface in the entity's type hierarchy, or did the query bypass projection? |
| Nested view fires extra queries or loads too much | Fetching/joins/materialization and association context. |
| Base method does not act like a projection query | Overriding a base method instead of declaring an appropriate query method. |
| Native projection fails across environments | Aliases, column types, dialects, constructor/result mapping, and version. |
| DTO test passes yet leaks data scope | Were mandatory filters, other tenants, and real permissions tested? |

Do not fix by switching everything to `Object` and casting in callers. That throws away type safety and makes repository contracts harder to test.

## 17. When to use and when not to use

Consider dynamic projections when:

- The same set of conditions serves a few compatible read representations.
- Projection types are finite, clear, and tested.
- Consolidating methods reduces duplication without hiding business differences.
- Internal callers can select types safely and intentionally.

Keep separate queries or methods when:

- Representations need substantially different joins, aggregates, or conditions.
- Each use case has distinct permissions and result contracts that should stay explicit.
- The query already hardcodes a specialized DTO mapping.
- Generic methods leave readers unsure which selectors are actually supported.

You do not need to make every repository method generic. Flexibility helps only when the same abstraction genuinely has multiple suitable result types.

## 18. Check your understanding

**Does Class<T> change the root entity managed by the repository?**

No. It selects the result type via the projection mechanism; the repository's domain type remains defined by the repository declaration.

**Can a Class<T> recognized as a selector still act as a normal query parameter?**

Not under the corresponding detection mechanism. If you need a class as query data, declare another suitable generic contract and a query able to use it.

**Does a Record DTO need @Entity?**

No. In the example it is a read model created from query results, not a persistence entity.

**Does passing Customer.class mean fetching only fields of the smallest projection?**

No. The caller is requesting the entity representation. Do not infer every option shares the same select list as a two-field view.

**Can you pass any arbitrary DTO because the method is generic?**

No. Generics enforce part of Java's type relationship, without proving the DTO's constructor and mapping match.

**Does a query written with select new DTOA automatically switch to DTOB when changing Class<T>?**

Do not assume so. The constructor expression already fixes the type, and query rewriting has a limited scope of support.

**Why should dynamic projections be tested with integration tests?**

To verify the framework resolves the type, selects data, binds filters, and instantiates real objects. A pre-mocked list of DTOs bypasses all of those layers.

Dynamic projections let you pick an appropriate read model at call time while reusing query conditions. Their value comes from clear type contracts and compatible options, combined with inspecting real queries to verify what data the framework fetched and materialized.
