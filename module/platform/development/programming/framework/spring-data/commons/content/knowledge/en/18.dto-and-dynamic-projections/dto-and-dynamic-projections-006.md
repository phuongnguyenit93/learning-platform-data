# Property Names, Aliases, and Store-Specific Result Mapping

## 1. A single value can pass through multiple naming layers

When a DTO receives null values or fails to instantiate, the root cause often lies in the contract between the query and the result mapper. Two names that both mean "customer name" in business terms are not necessarily treated as identical by the framework.

Four naming layers must be distinguished:

| Layer | Example | Where it is decided |
|---|---|---|
| Domain property | `Customer.fullName` | Java model |
| Storage name | Column or field `full_name` | Schema, mapping, and naming strategy |
| Query output name | Alias `display_name` or `displayName` | SQL, JPQL, aggregation |
| Read model member | `displayName`, `getDisplayName()` | DTO, projection, and target mapper |

A mapping path might look like:

```text
Customer.fullName
        |
        | domain mapping
        v
customers.full_name
        |
        | query selects data and assigns alias
        v
display_name
        |
        | result type's mapper
        v
CustomerLabel.displayName
```

Each arrow requires a specific rule. Spring Data Commons provides the shared projection abstraction, while the store module decides how to read a row, tuple, or document and instantiate the result.

This lesson uses the same "customer label" idea to compare JPA, JDBC, R2DBC, and MongoDB. The examples belong to separate store configurations; do not combine annotations of the same short name onto a single entity.

## 2. Derived projections start from domain properties

Suppose the `Customer` domain has:

| Property | Type in relational example |
|---|---|
| `id` | `Long` |
| `fullName` | `String` |
| `active` | `boolean` |

For a projection directly following the domain, you can declare:

```java
public interface CustomerNameView {
    Long getId();
    String getFullName();
}
```

Or a DTO:

```java
package example.readmodel;

public record CustomerName(Long id, String fullName) {
}
```

A corresponding repository query, when the store supports that projection path:

```java
List<CustomerName> findByActiveTrueOrderByIdAsc();
```

The `getFullName()` accessor and `fullName` constructor parameter describe the `fullName` property. If the property is stored as `full_name`, domain mapping is responsible for translating the name.

The name `displayName` does not automatically become a synonym for `fullName`. The DTO below may suit an explicitly written query, yet it will not automatically match a derived projection of the domain above:

```java
package example.readmodel;

public record CustomerLabel(Long customerId, String displayName) {
}
```

Commons describes how interface accessors match properties and how DTOs use constructor parameter names to identify input data. With regular classes, parameter-name metadata must be preserved; with multiple constructors, the appropriate constructor must be selected. See [Commons — Projections](https://docs.spring.io/spring-data/commons/reference/repositories/projections.html).

In the sections below, `CustomerName` is the read model that keeps domain names; `CustomerLabel` is the read model with custom output names.

## 3. JPA: aliases for interfaces and arguments for DTOs are two different contracts

### 3.1. Interface reading from an aliased JPQL result

An interface for the label can be declared as:

```java
public interface CustomerLabelView {
    Long getCustomerId();
    String getDisplayName();
}
```

In a JPA repository, the query can produce the corresponding output names:

```java
import java.util.List;

import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

// Method in the Customer entity's repository.
@Query("""
        select c.id as customerId,
               c.fullName as displayName
        from Customer c
        where c.active = :active
        order by c.id
        """)
List<CustomerLabelView> loadLabelViews(
        @Param("active") boolean active);
```

`c.fullName` is the entity property used in JPQL. `displayName` is the alias of the selected item, serving the `getDisplayName()` getter.

This is a view of an explicitly declared output query. It does not require the domain itself to have a `displayName` property for a derived query to infer.

Spring Data JPA typically uses `Tuple` to construct interface projections. Therefore, when a query selects multiple expressions, output names are a key part of the contract. See [JPA 3.5 — Projections](https://docs.spring.io/spring-data/jpa/reference/3.5/repositories/projections.html).

### 3.2. DTOs in JPQL constructor expressions receive arguments positionally

With the `example.readmodel.CustomerLabel` record declared in section 2:

```java
@Query("""
        select new example.readmodel.CustomerLabel(
                c.id, c.fullName)
        from Customer c
        where c.active = :active
        order by c.id
        """)
List<CustomerLabel> loadLabelDtos(
        @Param("active") boolean active);
```

The constructor call means:

```text
customerId  <- first argument: c.id
displayName <- second argument: c.fullName
```

The constructor parameter `displayName` does not need to be a property on `Customer` inside an explicit `new` expression. The query supplies the argument directly.

Do not write:

```text
new example.readmodel.CustomerLabel(
    c.id as customerId,
    c.fullName as displayName)
```

JPQL constructor expressions do not use aliases inside the argument list. Aliasing suited for interface tuples must not be copied verbatim into `select new`.

In particular, when two arguments share the same Java type, swapping their order can construct a semantically wrong DTO even though the query still matches the constructor signature. Parameter names do not turn a constructor expression into a named-argument call.

### 3.3. Aliases do not automatically perform type conversion

If a query returns a count yet the DTO requires a date-time, assigning a matching alias does not resolve the type mismatch. You must choose the right expression, constructor, or converter.

Similarly, aliases do not change row count. A one-to-many join can still produce multiple rows per customer. Having the right column-name shape does not confirm that result cardinality is business-correct.

## 4. JPA native SQL: checking column labels and result-set mapping

### 4.1. Native SQL uses actual storage names

With table `customers(id, full_name, active)`, a SQL query for the interface above could be:

```sql
select id as "customerId",
       full_name as "displayName"
from customers
where active = true
order by id;
```

The SQL snippets in this lesson assume PostgreSQL-compatible syntax. For other dialects, adjust boolean literals and identifier quoting.

Here, `full_name` is the physical column. Aliases are quoted to preserve the desired output casing. When applying this, you still need to check the actual column labels reported by the driver/provider.

Do not assume every mapper converts every snake_case name to camelCase in the same way. Some paths have fallback naming support; that is no reason to overlook the target query's result contract.

### 4.2. Explicit constructor mapping

When you need to map a native result explicitly to `CustomerLabel`, you can use JPA's `@SqlResultSetMapping`. Example minimal entity in a JPA configuration:

```java
import jakarta.persistence.Column;
import jakarta.persistence.ColumnResult;
import jakarta.persistence.ConstructorResult;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.SqlResultSetMapping;
import jakarta.persistence.Table;

@Entity
@Table(name = "customers")
@SqlResultSetMapping(
        name = "CustomerLabelMapping",
        classes = @ConstructorResult(
                targetClass = example.readmodel.CustomerLabel.class,
                columns = {
                        @ColumnResult(
                                name = "customer_id",
                                type = Long.class),
                        @ColumnResult(
                                name = "display_name",
                                type = String.class)
                }))
public class Customer {

    @Id
    private Long id;

    @Column(name = "full_name")
    private String fullName;

    private boolean active;

    protected Customer() {
    }
}
```

The mapping annotation goes on an entity managed by the persistence unit, not arbitrarily placed on the DTO expecting the provider to auto-discover it.

The repository can reference the mapping name using the `@NativeQuery` API that supports that attribute:

```java
import java.util.List;

import example.readmodel.CustomerLabel;
import org.springframework.data.jpa.repository.NativeQuery;

@NativeQuery(
        value = """
                select id as customer_id,
                       full_name as display_name
                from customers
                where active = true
                order by id
                """,
        sqlResultSetMapping = "CustomerLabelMapping")
List<CustomerLabel> loadNativeLabels();
```

`@NativeQuery` exists since Spring Data JPA 3.4; Javadoc 3.5.4 documents the `sqlResultSetMapping` attribute. When using another version, verify the exact API rather than copying an annotation absent from your dependencies. See [NativeQuery 3.5.4](https://docs.spring.io/spring-data/data-jpa/docs/3.5.4/api/org/springframework/data/jpa/repository/NativeQuery.html).

The order in `@ConstructorResult.columns` must match the constructor parameter order. The names in `@ColumnResult` reference SQL output columns; they do not need to match DTO field names. See [Jakarta Persistence — ConstructorResult](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/ConstructorResult.html).

The example intentionally uses snake_case aliases and explicit mapping:

```text
customer_id  -> Long argument   -> customerId
display_name -> String argument -> displayName
```

This is an option when you need tight mapping control. Not every native DTO query strictly requires a result-set mapping; direct mappability depends on the result shape, types, and version in use.

## 5. JDBC: SQL output must align with the RowMapper

With Spring Data JDBC, declared SQL queries must return the columns needed by the read path's mapper. The JDBC 3.5 documentation notes that columns required for entity constructors must be supplied; you cannot issue an arbitrary `select` and assume omitted fields are somehow populated.

If you need a read model with custom names, a custom `RowMapper` expresses the contract precisely:

```java
import java.sql.ResultSet;
import java.sql.SQLException;

import example.readmodel.CustomerLabel;
import org.springframework.jdbc.core.RowMapper;

public final class CustomerLabelRowMapper
        implements RowMapper<CustomerLabel> {

    @Override
    public CustomerLabel mapRow(ResultSet rs, int rowNum)
            throws SQLException {

        return new CustomerLabel(
                rs.getLong("customer_id"),
                rs.getString("display_name"));
    }
}
```

The example assumes `customer_id` is non-null and compatible with `long`. If the column can be null, you need a read approach that preserves that state; plain `getLong` does not distinguish SQL null from zero.

JDBC repository method:

```java
import java.util.List;

import example.readmodel.CustomerLabel;
import org.springframework.data.jdbc.repository.query.Query;

@Query(
        value = """
                select id as customer_id,
                       full_name as display_name
                from customers
                where active = true
                order by id
                """,
        rowMapperClass = CustomerLabelRowMapper.class)
List<CustomerLabel> loadJdbcLabels();
```

`RowMapper` explicitly reads column labels and invokes the constructor. Constructor parameter names do not need to match aliases because Java code explicitly specifies each lookup.

JDBC 3.5 supports specifying `rowMapperClass` or referencing a mapper bean via `rowMapperRef`. The example class has a public default constructor because no explicit constructor is declared. When using a custom mapper, also note that lifecycle callbacks/events do not run along the normal entity-mapping path. See [JDBC 3.5 — Query Methods](https://docs.spring.io/spring-data/relational/reference/3.5/jdbc/query-methods.html).

The key point to remember is that query and mapper must evolve together. Changing an alias from `display_name` to `name` while leaving `rs.getString("display_name")` intact breaks the contract.

## 6. R2DBC: distinguishing derived DTOs from @Query DTOs

The R2DBC 3.5 documentation highlights two distinct mapping paths:

- Derived queries use the domain type as their basis, and DTOs use only properties present on the domain.
- String-based queries with `@Query` map results directly into the DTO; domain-type field mappings are not applied as they are on the derived path.

Thus, a `@Column` annotation on `Customer.fullName` does not explain how to populate a DTO with a `displayName` property when the DTO is mapped directly. See [R2DBC 3.5 — Result Mapping](https://docs.spring.io/spring-data/relational/reference/3.5/r2dbc/repositories.html#r2dbc.repositories.projections).

You can declare mappings directly on the result DTO:

```java
import org.springframework.data.relational.core.mapping.Column;

public record R2dbcCustomerLabel(
        @Column("customer_id") Long customerId,
        @Column("display_name") String displayName) {
}
```

The R2DBC query returns those exact column names:

```java
import org.springframework.data.r2dbc.repository.Query;
import reactor.core.publisher.Flux;

@Query("""
        select id as customer_id,
               full_name as display_name
        from customers
        where active = true
        order by id
        """)
Flux<R2dbcCustomerLabel> loadR2dbcLabels();
```

The example uses a record and DTO mapping metadata. With a regular class, appropriate constructor and parameter metadata are needed to instantiate objects.

The naming strategy also affects expected column names if not explicitly declared. The R2DBC converter has naming conventions and allows customization via `NamingStrategy`; see [R2DBC — Mapping](https://docs.spring.io/spring-data/relational/reference/r2dbc/mapping.html).

In this example, `Flux` represents reactive result delivery. It does not fix wrong aliases or rename input properties for the DTO.

## 7. MongoDB: stored fields vs. pipeline output fields

### 7.1. Domain mapping with @Field

Standalone MongoDB example using a string ID:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.mapping.Field;

@Document("customers")
public class CustomerDocument {

    @Id
    private String id;

    @Field("full_name")
    private String fullName;
}
```

Sample document:

```json
{
  "_id": "C-41",
  "full_name": "Nguyễn An"
}
```

The Java property is `fullName`; the BSON field name is `full_name`. `@Field` describes that link. `@Id` maps the identifier in the example to `_id`. See [MongoDB — Object Mapping](https://docs.spring.io/spring-data/mongodb/reference/mongodb/mapping/mapping.html).

### 7.2. Typed aggregation has separate source and target types

Output DTO:

```java
public record MongoCustomerLabel(
        String customerId,
        String displayName) {
}
```

A typed aggregation can select and rename fields:

```java
import java.util.List;

import org.springframework.data.mongodb.core.aggregation.Aggregation;
import org.springframework.data.mongodb.core.aggregation.TypedAggregation;

TypedAggregation<CustomerDocument> aggregation =
        Aggregation.newAggregation(
                CustomerDocument.class,
                Aggregation.project()
                        .and("id").as("customerId")
                        .and("fullName").as("displayName")
                        .andExclude("_id"));

List<MongoCustomerLabel> labels =
        mongoTemplate
                .aggregate(aggregation, MongoCustomerLabel.class)
                .getMappedResults();
```

Typed aggregation knows the source type to resolve property references according to its mapping, including `@Field`. The pipeline picks values from the source and produces output fields named to match the DTO.

Expected result shape:

```json
{
  "customerId": "C-41",
  "displayName": "Nguyễn An"
}
```

This is a mapping-oriented example, not execution output read from a live MongoDB instance.

Here, the domain's `@Field("full_name")` helps read the source; the `displayName` alias produced by the pipeline describes the output. Both happen on opposite sides of the transformation.

After a project stage renames fields, subsequent stages must use remaining fields or newly created aliases. Do not keep referencing old fields excluded from the pipeline. See [MongoDB — Aggregation Framework Support](https://docs.spring.io/spring-data/mongodb/reference/mongodb/aggregation-framework.html#mongo.aggregation.projection).

If changing the MongoDB ID to `ObjectId`, re-evaluate the type of `customerId` or declare a matching conversion. Simply assigning matching aliases does not turn a BSON type into any arbitrary Java type.

## 8. Dynamic projections swap the result type, not the query itself

A query method can accept a projection type:

```java
<T> List<T> findByActiveTrueOrderByIdAsc(Class<T> resultType);
```

With a supported query path, the caller can choose:

```java
List<CustomerName> rows =
        repository.findByActiveTrueOrderByIdAsc(CustomerName.class);

List<CustomerNameView> views =
        repository.findByActiveTrueOrderByIdAsc(CustomerNameView.class);
```

Both types rely on the domain's `id` and `fullName`. The dynamic projection mechanism is described in [Commons — Dynamic Projections](https://docs.spring.io/spring-data/commons/reference/repositories/projections.html#projection.dynamic).

Do not substitute `CustomerLabel.class` and expect the framework to automatically know `customerId` comes from `id` and `displayName` comes from `fullName` in a derived query. Different names still require a grounded mapping path.

Similarly, passing `Class<T>` does not turn a fixed native SQL query into a valid query for every DTO. The query, data types, and mapper must still be compatible with the chosen type.

## 9. Mapping strategy selection matrix

| Read path | Which names to check first? | How to handle output renaming |
|---|---|---|
| Derived interface projection | Accessors against domain properties | Keep names matching or choose an explicit query/mapping |
| Derived DTO projection | Constructor parameters against domain properties | Do not assume different names are synonyms |
| JPA interface from tuple | Result aliases against accessors | Assign explicit aliases to each expression |
| JPA JPQL `select new` | Order, argument types, and constructor | Place expressions in the exact positions |
| JPA native DTO with mapping | Column labels with `@ColumnResult`, then constructor | Declare result-set mapping when needed |
| JDBC custom RowMapper | Column labels read by mapper code | Update query and mapper together |
| R2DBC @Query DTO | Row results against target DTO metadata | Alias or map on the target DTO |
| Mongo typed aggregation | Source properties, pipeline fields, and target type metadata | Use appropriate projection/aliases in the pipeline |

This table describes specific paths, not a guarantee matrix across all releases. When switching stores or upgrading versions, consult the reference docs and APIs of your actual dependency set.

Annotations with the same short name can also belong to different packages:

```text
JPA Query:
org.springframework.data.jpa.repository.Query

JDBC Query:
org.springframework.data.jdbc.repository.query.Query

R2DBC Query:
org.springframework.data.r2dbc.repository.Query

MongoDB Query:
org.springframework.data.mongodb.repository.Query
```

Do not use the same query string across these annotations just because their short names are all `@Query`. Their query languages and mapping mechanisms differ.

## 10. Diagnosing missing or wrong result data

Start from a single sample row or document and trace it along the mapping path.

1. Identify the domain type, result type, and query in use.
2. Inspect source properties and their column/field storage mappings.
3. Determine the exact data emitted by the query: names, order, types, and nulls.
4. Cross-check that data against the target tuple accessor, constructor, or mapper.
5. Trace a concrete value to ensure it lands in the right Java field.

Useful scenarios when applying this:

| Scenario | What to observe |
|---|---|
| Property `fullName` stored as `full_name` | Whether the query uses domain or physical names as appropriate for context |
| Getter `getDisplayName()` returns null | Whether alias/mapping actually provides `displayName` |
| DTO swaps two values of the same type | Whether expression order or constructor call is swapped |
| Join returns two columns both named `id` | Assign distinct aliases, avoid ambiguous column labels |
| Value is null | Distinguish genuinely null data from a missing projection input |
| Count or monetary amount has wrong type | Inspect runtime types and conversion rules, not just aliases |
| Native query changes column order | Whether positional mapping still aligns |
| Mongo project renames a field | Which names subsequent pipeline stages reference |
| Swapping DTO in a dynamic projection | Whether a fixed query still supplies enough data |
| Upgrading provider/driver version | Whether column labels and conversions changed |

If an accessor returns `Optional.empty()`, that is not enough to conclude the source data is null. An unmapped output name can produce the exact same symptom on some processing paths.

With joins, pick distinct names such as `customer_id` and `order_id` rather than a result with multiple indistinguishable `id` columns. For constructors, use test samples with distinct values to expose positional swaps.

These scenarios are practice guidance for target applications; they do not describe a test suite run in this project.

## 11. Preserving name contracts when evolving read models

A single rename can affect multiple places: domain properties, storage mappings, declared queries, aliases, and DTOs. Not every place must adopt the exact same name, yet the relationship between them must remain explicit.

For a screen needing `customerId` and `displayName`, you can either pick a DTO keeping domain names and map in the service, or write a query producing the exact output names. The choice depends on reuse level, store capabilities, and mapping maintenance cost.

A maintainable design can explain where every value comes from and where it goes. Aliases are only one link in the chain; right names, right types, right positions, and right execution paths together yield reliable projection results.
