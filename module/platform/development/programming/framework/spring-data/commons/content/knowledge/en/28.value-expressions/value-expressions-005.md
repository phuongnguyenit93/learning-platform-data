# Expressions in declarative queries and store-specific bind syntax

## 1. Role of expressions in declarative queries

In the `SPRING_DATA_COMMONS` module, **value expressions** help compute values from method parameters, configuration, or infrastructure-supplied context. When used with declarative queries, an expression can extract a piece of data from an input object and place the result into a query bind position.

For example, a service passes a filter containing product status and minimum stock quantity. The repository retrieves those two values to run the query. The business intent is the same, but how the query is written depends on the store:

- JPA typically uses JPQL with entities and Java properties.
- MongoDB uses query documents with MongoDB operators.
- JDBC and R2DBC use SQL, along with the bind mechanism supported by the module and driver.

Spring Data Commons provides the shared abstraction for expressions; it does not unify JPQL, SQL, and JSON into a single query language. `@Query` syntax must be read alongside the module that provides that annotation.

The goal of this lesson is to identify the exact data source of an expression, distinguish value binding from replacing query structure, and write the right syntax for each store. These decisions also affect derived queries, paging, sorting, projections, and repository extensions in a real application.

## 2. Three syntax layers to keep separate

### 2.1. The store's query language

This is the layer describing the data to retrieve:

```text
JPQL:    select p from Product p where p.status = ...
SQL:     SELECT id, status, stock FROM product WHERE status = ...
MongoDB: { 'status': ... }
```

`Product` in JPQL is an entity name, not necessarily a table name. `product` in SQL is a table name according to the active schema and dialect. Keys in MongoDB queries must match the document mapping.

### 2.2. Expressions evaluated in the application

Two forms commonly seen in value expressions:

| Form | Meaning |
| --- | --- |
| `#{...}` | SpEL expression evaluated against an evaluation context |
| `${...}` | Property placeholder resolved from configuration |

For instance, `#{#filter.status()}` reads the status from a variable in the context, while `${inventory.default-status:ACTIVE}` references configuration with a fallback value. The `#` prefix before the variable name belongs to SpEL syntax; configuration property names inside `${...}` do not take this prefix.

Spring Data describes value expressions as a combination of SpEL and property placeholders. Usage in annotations and bind markers must follow the specific module's documentation. [Value Expressions Fundamentals](https://docs.spring.io/spring-data/commons/reference/value-expressions.html).

### 2.3. Syntax marking a value to bind

When an expression supplies a value for a query condition, the module may require a prefix such as `:#{...}` or `?#{...}`. This prefix is part of the query binding syntax, not an operator inside SpEL.

For example:

```text
:#{#filter.status()}
│ └─ SpEL expression reading value from the filter variable
└─── bind marker per the syntax of the module in use
```

Similarly, `?0`, `?1`, `:status`, and `$1` are not four interchangeable ways to write the same thing. They belong to different binding mechanisms.

## 3. Store-by-store syntax comparison table

| Module | Regular parameter binding | SpEL result binding example | Key points to remember |
| --- | --- | --- | --- |
| Spring Data JPA | `:status`, `?1` | `:#{#filter.status()}`, `?#{[0]}` | JPQL positional parameters start at 1; expression argument indexes start at 0 |
| Spring Data MongoDB | `?0` | `?#{[0]}` | JSON/BSON-style query; the first argument is `?0` |
| Spring Data JDBC | `:status` | `:#{#filter.status()}` | SQL query; the module uses named parameters |
| Spring Data R2DBC | `:status`; native marker per driver | `:#{[0]}` | When mixing SpEL with regular parameters, use named notation to avoid bind-order mistakes |

The forms in the table are illustrated in each module's documentation: [JPA](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html), [MongoDB](https://docs.spring.io/spring-data/mongodb/reference/mongodb/repositories/query-methods.html), [JDBC](https://docs.spring.io/spring-data/relational/reference/jdbc/query-methods.html), [R2DBC](https://docs.spring.io/spring-data/relational/reference/r2dbc/query-methods.html).

Do not treat the table as a guarantee across all historical versions. When switching modules or upgrading versions, re-verify the syntax, evaluation context source, and limits of the query parser in use.

Notably, in a JPA example with exactly one parameter, `?1` and `?#{[0]}` can both read data from the first argument. The two numbers differ because one is the JPQL parameter index while the other accesses the expression's argument array.

## 4. A filter used to compare modules

Use the following record as input for the standalone examples:

```java
import java.util.Objects;

public record ProductFilter(String status, int minStock) {

    public ProductFilter {
        Objects.requireNonNull(status, "Status is required");
        if (status.isBlank()) {
            throw new IllegalArgumentException("Status must not be blank");
        }
        if (minStock < 0) {
            throw new IllegalArgumentException("Minimum stock must be non-negative");
        }
    }
}
```

Sample invocation:

```java
ProductFilter filter = new ProductFilter("ACTIVE", 10);
```

The query intent is to find products with `status` equal to `ACTIVE` and `stock` greater than or equal to `10`. The record holds input data; it does not contain user-supplied SpEL code.

Each example below belongs to its own application or module setup. `Product`, `MongoProduct`, and `ProductRow` are the respective store models with valid mappings for ID, status, and stock. The code snippets focus on query declarations rather than building one application containing all four repository types at once.

## 5. JPA: binding values and referencing entity names

### 5.1. Extracting data from a parameter object

```java
import java.util.List;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

public interface ProductJpaRepository extends Repository<Product, Long> {

    @Query("""
        select p from Product p
        where p.status = :#{#filter.status()}
          and p.stock >= :#{#filter.minStock()}
        """)
    List<Product> search(@Param("filter") ProductFilter filter);
}
```

Here:

- `Product` is a JPA entity with Java properties `status` and `stock`.
- `@Param("filter")` names the parameter so the expression references it clearly.
- `#filter.status()` yields a `String`; `#filter.minStock()` yields a number.
- The results are used as parameter values, not user-authored JPQL fragments.

`@Param` is a Commons annotation for binding method parameters by name. The example declares the name explicitly so it does not depend on whether Java parameter names are preserved during compilation. [Param](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/query/Param.html).

If the service has already extracted the two values, the query can simply use `:status` and `:minStock` with two regular parameters. Do not add SpEL when reading the value brings no concrete benefit.

### 5.2. Entity names belong to a different mechanism

In JPA cases that support an entity-name template, you may encounter:

```java
@Query("select p from #{#entityName} p where p.status = :status")
List<Product> findConfiguredStatus(@Param("status") String status);
```

`#{#entityName}` appears in the entity name position of the JPQL text. It differs from `:#{...}` used to produce bound values. The `entityName` variable serves this template context; it is not automatically present in the same variable set of a parameter expression context. [JPA Query Methods](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html).

Do not use `:tableName` or `:entityName` as a regular parameter and expect the database/provider to treat the passed string as a table or entity name. Bound values represent data, whereas identifiers belong to query structure.

### 5.3. Property placeholders in supported queries

In JPA versions that support the corresponding value expression syntax, the documentation illustrates property placeholders as bound values. That idea can be applied to default status configuration:

```java
@Query("select p from Product p where p.status = ?${inventory.default-status:ACTIVE}")
List<Product> findWithDefaultStatus();
```

The source of the value is `Environment`, not an argument named `inventory`. The fallback value `ACTIVE` is also bound data. Having this property in the application does not guarantee every `@Query` module understands the same syntax; check support in the version in use.

Do not confuse configuration properties with per-user context. An application-wide default status differs from the tenant or permissions of a specific request.

## 6. MongoDB: expressions inside query documents

```java
import java.util.List;
import org.springframework.data.mongodb.repository.MongoRepository;
import org.springframework.data.mongodb.repository.Query;

public interface ProductMongoRepository
        extends MongoRepository<MongoProduct, String> {

    @Query("""
        {
          'status': ?#{[0].status()},
          'stock': { '$gte': ?#{[0].minStock()} }
        }
        """)
    List<MongoProduct> search(ProductFilter filter);
}
```

In this declaration, `[0]` is the first `ProductFilter` argument. `'$gte'` is the MongoDB operator written statically in the query; the expression supplies the numeric value for that operator.

If the method only takes a status, regular binding is sufficient:

```java
@Query("{ 'status': ?0 }")
List<MongoProduct> findByExplicitStatus(String status);
```

Do not write `?1` assuming every Spring Data repository numbers parameters from 1. For the method above, `?0` is what references the first argument.

MongoDB documentation supports expressions producing predicate values or substructures, and recommends letting an expression produce the entire bound value rather than embedding it in the middle of a BSON string. [MongoDB-specific Query Methods](https://docs.spring.io/spring-data/mongodb/reference/mongodb/repositories/query-methods.html).

An example to avoid as a design practice:

```java
// Embedding an expression inside a BSON string makes quoting hard to control.
@Query("{ 'status': 'prefix-?#{[0]}' }")
List<MongoProduct> findWithEmbeddedExpression(String suffix);
```

If you truly need a prefixed value, compute the complete value in the service and bind it, or let a trusted expression produce the full value in a module-supported position. Do not build JSON strings from input data and pass them as query structure.

Some APIs allow passing structured objects such as documents or maps. When choosing that design, clearly specify allowed types and operators; being able to bind a String value does not mean every BSON structure shares the same contract.

## 7. JDBC: named parameters and SQL

```java
import java.util.List;
import org.springframework.data.jdbc.repository.query.Query;
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.query.Param;

public interface ProductJdbcRepository
        extends CrudRepository<ProductRow, Long> {

    @Query("""
        SELECT id, status, stock
        FROM product
        WHERE status = :#{#filter.status()}
          AND stock >= :#{#filter.minStock()}
        """)
    List<ProductRow> search(@Param("filter") ProductFilter filter);
}
```

This is SQL, so table and column names must match the schema. The selected column set must also be sufficient for the mapper to construct `ProductRow`; a valid bind expression cannot fix a result missing a column required by the constructor.

Spring Data JDBC describes the `:`-prefixed expression form as a bind variable: the SpEL result is assigned to a bind variable. This module uses named parameters. The documentation also distinguishes query-content substitution expressions, which have different evaluation timing from parameter expressions. [JDBC Query Methods](https://docs.spring.io/spring-data/relational/reference/jdbc/query-methods.html).

Therefore, do not change `:#{#filter.status()}` to `?#{[0]}` by copying from MongoDB. Nor should you treat raw JDBC driver `?` syntax as proof that Spring Data JDBC's query annotation supports the same declaration style.

If a table name must be derived from mapping metadata, use the exact template mechanism supported by your JDBC version. Do not take an arbitrary table name from a request and place it there.

## 8. R2DBC: named notation and native bind markers

```java
import org.springframework.data.r2dbc.repository.Query;
import org.springframework.data.repository.reactive.ReactiveCrudRepository;
import reactor.core.publisher.Flux;

public interface ProductR2dbcRepository
        extends ReactiveCrudRepository<ProductRow, Long> {

    @Query("""
        SELECT id, status, stock
        FROM product
        WHERE status = :#{[0].status()}
          AND stock >= :#{[0].minStock()}
        """)
    Flux<ProductRow> search(ProductFilter filter);
}
```

This still uses argument array `[0]`, but the outer marker is `:`. The query does not use `?#{...}` like the MongoDB example.

Another declaration combines an expression-computed value with a regular named parameter:

```java
import org.springframework.data.repository.query.Param;

@Query("""
    SELECT id, status, stock
    FROM product
    WHERE status = :#{#filter.status()}
      AND stock >= :minStock
    """)
Flux<ProductRow> searchWithThreshold(
        @Param("filter") ProductFilter filter,
        @Param("minStock") int minStock);
```

R2DBC has driver-specific native bind markers, such as `$1` in some PostgreSQL declarations. When combining SpEL with regular parameters, the documentation recommends named notation instead of native markers to keep bind order accurate. [R2DBC Query Methods](https://docs.spring.io/spring-data/relational/reference/r2dbc/query-methods.html).

The presence of `Flux` does not make the markers identical to reactive MongoDB or JPA. Do not put blocking work inside an expression just because it returns a small value. When a query needs reactive context, use the context/extension mechanism supported by the module rather than assuming data in a `ThreadLocal` at pipeline assembly time still exists at execution time.

## 9. Binding values differs from replacing query structure

Consider a requirement to find products by status:

```text
Data:                ACTIVE
Fixed operator:      status = ...
Fixed identifier:    status
```

Bind `ACTIVE` into the appropriate data position. However, passing the string `status = 'ACTIVE'` into a bind parameter does not turn that string into a new predicate.

| Goal | Appropriate handling |
| --- | --- |
| Compare status with an input value | Bind a String |
| Extract a threshold from a DTO property | Expression reading the property and binding the result |
| Omit or add multiple predicates depending on filters | Query builder, Criteria, Specification, or fragment supported by the store |
| Change sort field from a UI option | Map the option to an allowed field and use supported sorting |
| Change table or collection name | Store-specific mapping/template design with trusted configuration |
| Return a different projection | Choose appropriate query declaration, return type, and mapping |

Do not try to express an entire filtering language inside one long ternary expression. As filter combinations grow, queries constructed with dedicated APIs usually make conditions, data types, and store limits clearer.

At the same time, distinguish the two execution places:

```text
SpEL expression: evaluated inside the Java application.
JPQL/SQL/MongoDB query: processed by the provider and/or database.
```

`stock >= :#{#filter.minStock()}` does not mean SpEL iterates over every record and checks stock. It computes the threshold; filtering records belongs to the store's query.

## 10. Evaluation context, data types, and lifecycle

### 10.1. Variables only exist when supplied by the context

`#filter`, the argument array, `#entityName`, and extension functions are not a single global variable set shared across every annotation. The evaluation context defines variables, the root object, and property/method access capabilities. [SpEL Evaluation](https://docs.spring.io/spring-framework/reference/core/expressions/evaluation.html).

Utilities such as `principal` or tenant functions require the corresponding integration mechanism. Having a security bean in the application is not enough to conclude that every query expression can access it.

When context data governs access scope, handle missing data explicitly. Do not fall back to "all tenants" or drop a predicate because a variable was not supplied. A client-supplied tenant value also does not become an authenticated tenant merely because it was bound with valid syntax.

### 10.2. Expression results must have the right type

With the sample filter, the expected results are a `String` and an integer. If an expression accidentally produces the string `"10"` instead of the number `10`, conversion and comparison behavior depend on the mapper, provider, or driver. Do not rely on one database's implicit casting and treat it as a universal Spring Data contract.

Similarly, a collection used in an `IN` condition does not mean a module can substitute it into every list form or every position in a query. Check how the specific store binds collections and what an empty collection means.

### 10.3. Parsing an expression differs from evaluating it to a value

A `ValueExpression` object represents the parsed string and is evaluated with the `ValueEvaluationContext` supplied for that evaluation. Results may be null or vary by context. [ValueExpression](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/expression/ValueExpression.html).

The bind path can be pictured in responsibility steps:

```text
Trusted query and expression
  -> identify template parts and bind parts
  -> obtain invocation arguments/context
  -> compute values to bind
  -> bind via module/provider/driver mechanism
  -> execute query and map results
```

The diagram does not claim every template type is re-evaluated on every invocation. Some structural templates may be evaluated before the first execution, while parameter value expressions are evaluated per run. Determine which kind of expression you are using before relying on a specific evaluation timing.

Caching the parsed part does not mean caching results per previous user. If the application builds custom extensions, do not store a request's value in a shared field and reuse it for another request. For queries containing both a data part and a count part, also do not assume they trigger only a single evaluation or helper call.

## 11. Situations that are syntactically valid yet behaviorally wrong

### 11.1. Null does not automatically create an optional condition

An expression returning null does not automatically make a predicate disappear. In SQL/JPQL, equality comparison with null is not equivalent to `IS NULL`. MongoDB has its own rules for null and missing properties.

If a filter allows omitting status, specify clearly whether "omitting status" means no filter, matching null status, or reporting missing data. The main example uses `ProductFilter`'s constructor to reject a null status and avoid leaving the query to guess this meaning.

### 11.2. Parameter binding does not strip wildcard meaning

A safely bound string can still contain `%` or `_` with special meaning in `LIKE`, or regex metacharacters when a query uses regex. This is an operator-semantics concern, distinct from treating data as expression code.

If the requirement is literal character matching, use an escaping policy suited to the operator and store. Do not copy a JPA context's escape helper to MongoDB and assume it handles regex. When using derived queries instead of declarative queries, still check that module's value-handling contract.

### 11.3. Page and count must share the same filtering scope

JPA `@Query` can declare `countQuery` for paging. The content query and the count query must keep the same business predicates, especially when using expressions for tenant or status. [JPA Query API](https://docs.spring.io/spring-data/jpa/docs/current/api/org/springframework/data/jpa/repository/Query.html).

Do not assume adding `Pageable` to any method with a query String will make every store rewrite the query automatically. For JDBC/R2DBC, check the module's declarative query limits. Bind expressions do not automatically add pagination, sorting, or projection mapping.

### 11.4. Expressions do not replace auditing and transactions

Computing a timestamp or username in a query does not trigger an entity's full auditing workflow. A direct update query can also follow a different path than saving an entity. Use the store's proper callback, auditing, and transaction capabilities rather than extrapolating from the expression abstraction.

## 12. Keeping expressions trusted and maintainable

Keep **expression strings** clearly separate from **input values**:

```text
Application-defined expression string: :#{#filter.status()}
Client-supplied value:                 ACTIVE
```

Do not feed a client-entered string into a SpEL parser to "support flexible filtering." An input value looking like `#{...}` should remain data when the contract only expects a status; do not re-evaluate it as an expression. Nor should you concatenate input into a JPQL, SQL, or JSON snippet and treat that as binding.

Keep methods invoked by expressions as small, side-effect-free getters or calculations. If an expression calls remote services, writes data, or depends on mutable runtime state, the query becomes unpredictable and hard to verify. Move data preparation into the service layer once logic goes beyond extracting parameters.

When conditions are simple, prefer direct binding. When reading properties from a structured input, a short expression makes the declaration clearer. When query structure must vary across multiple branches, use a query builder or fragment mechanism appropriate to the store.

## 13. Practice and diagnostic guidance

You can use the same dataset across the four examples in their respective integration environments:

| Product | Status | Stock |
| --- | --- | --- |
| A | ACTIVE | 5 |
| B | ACTIVE | 10 |
| C | ACTIVE | 25 |
| D | DISABLED | 40 |

With `ProductFilter("ACTIVE", 10)`, the expected results are B and C. With `ProductFilter("ACTIVE", 20)`, only C remains. Do not rely on result order if the query specifies no sort.

A post-configuration verification pass should cover:

1. Two consecutive calls with different filters, to detect retained bind values.
2. Boundary case where threshold equals stock, to distinguish `>=` from `>`.
3. First argument and second argument, to detect `?1`, `?0`, and `[0]` mix-ups.
4. Values with special characters, to ensure the data contract stays intact.
5. Return types and column/field mapping, to distinguish bind errors from result mapping errors.
6. Pagination/count and per-user context if the real product uses those features.

Common diagnostic checks:

| Symptom | Where to check |
| --- | --- |
| Query annotation not recognized or parser expects wrong language | Check `@Query` import and repository module |
| Variable `filter` not found | Check `@Param`, parameter-name retention, and context |
| Argument access error or wrong value retrieved | Distinguish query bind index from argument array index |
| Expression produces right value but database reports type error | Check result type, mapper, and store target type |
| Query runs but returns too few or too many records | Check null handling, operators, wildcards, and business conditions |
| Results are right but total count in Page is wrong | Compare predicates between content query and count query |
| Fails only after switching R2DBC driver | Check native markers and mixing them with SpEL |

Testing an expression with a standalone parser only validates part of the syntax and the evaluation context supplied by the test. It does not prove the query annotation is recognized by the module, parameters are bound properly, or the database understands the final query.

When reading a `@Query` declaration, identify in order: the module providing the annotation, the query language, the source of each value, the bind marker, and the result type. Reading in this order keeps Spring Data Commons' expression abstraction within its proper scope while keeping store-specific capabilities clear.