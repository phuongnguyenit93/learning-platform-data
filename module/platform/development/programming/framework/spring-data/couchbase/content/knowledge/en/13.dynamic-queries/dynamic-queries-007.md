# Querydsl: Generating Query Types and Configuring the Annotation Processor

## 1. The Problem: How to Write Compile-Time Type-Checked Dynamic Queries

An order lookup screen allows filtering by customer, status, price range, and creation time. As optional conditions multiply, writing queries with raw SQL++ strings or string-concatenated field names can let typos slip through until runtime. For example, renaming the Java property `createdAtMillis` to `createdOnMillis` while forgetting to update a `"createdAtMillis"` string literal in filter logic will not be caught by the Java compiler.

**Querydsl** provides a compile-time typed expression model. Its **annotation processing** tool reads entity class metadata and generates query types such as `QOrderDocument`. Instead of writing property names as strings, you can write `QOrderDocument.orderDocument.status.eq("PAID")` or `QOrderDocument.orderDocument.total.goe(minTotal)`. If a field is renamed or changes type, errors appear immediately at compile time.

In the **Dynamic Queries** chapter of **SPRING_DATA_COUCHBASE**, this is a complementary implementation approach alongside `Query`, `QueryCriteria`, repositories, `CouchbaseTemplate`, and SQL++. The module builds a Couchbase access layer covering document mapping, bucket/scope/collection, indexes, TTL, CAS, transactions, blocking/reactive API choices, performance, and consistency. Querydsl primarily helps **express predicates and bind them to repositories in a more type-safe way**; it does not automatically solve indexing, scan consistency, or authorization concerns.

After this lesson, you will be able to:

1. Explain the roles of **Querydsl Q-types**, the annotation processor, and `QuerydslPredicateExecutor`.
2. Configure the **Spring Data Couchbase** processor in Gradle or Maven.
3. Locate the generated sources directory and inspect `QOrderDocument` generated from `OrderDocument`.
4. Build dynamic predicates with mandatory conditions, `AND`, `OR`, status sets, and pagination.
5. Distinguish Couchbase Querydsl from `querydsl-jpa` and the JPA annotation processor.
6. Troubleshoot common issues when generating Q-types, refactoring entities, and deploying applications.

> **Compatibility note:** Examples use Java 17+, Spring Data Couchbase 5.x/6.x, and Querydsl under `com.querydsl` coordinates. Community-maintained Querydsl releases also exist under `io.github.openfeign.querydsl`; if you choose a fork, verify compatibility across all dependencies and processors rather than mixing artifacts arbitrarily. Configuration snippets are meant to integrate into an existing compatible Spring Boot/Spring Data project, not as a standalone build file.

## 2. Querydsl and the Code-Generation Pipeline

Querydsl is composed of three layers with distinct responsibilities:

| Component | Role | Example |
| --- | --- | --- |
| **Java Entity** | Defines application data structure and Couchbase mapping | `OrderDocument` with `status`, `total` |
| **APT (annotation processing tool)** | Runs during compilation, inspects annotations/types, and generates Java source | `CouchbaseAnnotationProcessor` |
| **Generated Q-type** | Represents fields as Querydsl types for building predicates | `QOrderDocument.orderDocument.status.eq(...)` |
| **Repository executor** | Translates predicates into store-specific queries and executes them | `QuerydslPredicateExecutor<OrderDocument>` |

Workflow:

```mermaid
flowchart LR
    ENTITY["OrderDocument.java: @Document, @Field, @Id"]
    COMPILER["javac + CouchbaseAnnotationProcessor"]
    QTYPE["Generated QOrderDocument.java"]
    PRED["Java service builds Predicate"]
    REPO["QuerydslPredicateExecutor"]
    SQLPP["Couchbase SQL++ Query Service"]
    ENTITY --> COMPILER --> QTYPE --> PRED --> REPO --> SQLPP
```

**Order matters:** the Q-type must exist in compiled sources **before** service code referencing it compiles. Normally the annotation processor runs during `compileJava`: the compiler generates the sources and compiles those generated sources in the same pass.

Do not confuse these names:

- `QuerydslPredicateExecutor` lives in **`org.springframework.data.querydsl`**. It is the repository contract provided by Spring Data Commons.
- `CouchbaseAnnotationProcessor` lives in **`org.springframework.data.couchbase.repository.support`**. It is the processor specialized for Couchbase mapping.
- `com.querydsl.core.types.Predicate`, `BooleanExpression`, `BooleanBuilder`, and `Q...` types belong to Querydsl's query model.
- `QueryCriteria` and `Query` live in **`org.springframework.data.couchbase.core.query`**; they belong to a different DSL that does not require Q-types.

A Q-type is **build-time generated Java code**, not a schema created inside a Couchbase bucket, scope, or collection.

## 3. Sample Entity and Expected Q-Class

Suppose orders are mapped as follows:

```java
package com.example.orders.domain;

import java.math.BigDecimal;
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public class OrderDocument {
    @Id
    private String id;

    @Field("tenant_id")
    private String tenantId;

    @Field("customer_id")
    private String customerId;

    private String status;
    private BigDecimal total;

    @Field("created_at_ms")
    private Long createdAtMillis;

    @Field("order_number")
    private String orderNumber;

    // Constructors, getters, and setters omitted.
}
```

The corresponding JSON document might be:

```json
{
  "tenant_id": "store-01",
  "customer_id": "customer-42",
  "status": "PAID",
  "total": 450000,
  "created_at_ms": 1792992000000,
  "order_number": "SO-2026-0042"
}
```

The `@Field("tenant_id")` annotation tells Spring Data the **stored JSON field** name. The Q-type still exposes the **Java property** `tenantId`. Do not write `q.tenant_id` when the entity property is named `tenantId`.

Once the processor runs, a class named `QOrderDocument` is typically generated in the same package as the entity. The **illustrative sketch** below helps you understand the output; never hand-write or freeze this class:

```java
// Illustrates structure only, NOT a complete generated file.
package com.example.orders.domain;

public class QOrderDocument
        extends com.querydsl.core.types.dsl.EntityPathBase<OrderDocument> {

    public static final QOrderDocument orderDocument = /* generated */;
    public final com.querydsl.core.types.dsl.StringPath tenantId =
            /* generated */;
    public final com.querydsl.core.types.dsl.StringPath status =
            /* generated */;
    public final com.querydsl.core.types.dsl.NumberPath<BigDecimal> total =
            /* generated */;
    public final com.querydsl.core.types.dsl.NumberPath<Long> createdAtMillis =
            /* generated */;
}
```

In a real Q-type, the processor also generates constructors, additional fields, and metadata. It does not need to match the sketch line-for-line.

| Java Property | Typical Generated Q-Path Type | Example Comparison |
| --- | --- | --- |
| `tenantId: String` | `StringPath` | `q.tenantId.eq("store-01")` |
| `status: String` | `StringPath` | `q.status.in("PAID", "SHIPPED")` |
| `total: BigDecimal` | `NumberPath<BigDecimal>` | `q.total.goe(new BigDecimal("100000"))` |
| `createdAtMillis: Long` | `NumberPath<Long>` | `q.createdAtMillis.goe(1792992000000L)` |
| `orderNumber: String` | `StringPath` | `q.orderNumber.asc()` or `.desc()` |

Exact Q-type names, packages, and members depend on the entity, processor version, and Querydsl configuration. For nested entities, generic collections, or custom converters, inspect the generated source and verify actual queries rather than assuming every path is supported automatically.

## 4. Gradle Configuration: Couchbase-Specific Annotation Processor

The snippet below targets a **Gradle Groovy DSL (`build.gradle`)** project already configured with the Spring Boot plugin, Java plugin, and `spring-boot-starter-data-couchbase`. If you use Kotlin DSL (`build.gradle.kts`), adapt the syntax accordingly.

```groovy
// build.gradle excerpt; Java/Spring Boot plugins already configured.
def querydslVersion = '5.1.0' // Example; verify the version matching your project.

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'

    // Predicate, BooleanExpression, BooleanBuilder, and Q-path types.
    implementation "com.querydsl:querydsl-core:${querydslVersion}"

    // Per Couchbase docs, querydsl-apt is also declared as a dependency.
    implementation "com.querydsl:querydsl-apt:${querydslVersion}"

    // Compiler needs Querydsl APT and the Couchbase processor on the processor path.
    annotationProcessor "com.querydsl:querydsl-apt:${querydslVersion}"
    annotationProcessor 'org.springframework.data:spring-data-couchbase'
}

tasks.withType(JavaCompile).configureEach {
    options.compilerArgs += [
        '-processor',
        'org.springframework.data.couchbase.repository.support.CouchbaseAnnotationProcessor'
    ]
}
```

Key points to understand:

1. `implementation` places libraries needed by **compiling Java code and the running application** onto the classpath. Q-types reference `com.querydsl.core`.
2. `annotationProcessor` places libraries run during **compilation** onto the processor path. Having only `implementation` without a processor path can result in no `QOrderDocument` being generated.
3. The processor must be **`CouchbaseAnnotationProcessor`**, not `com.querydsl.apt.jpa.JPAAnnotationProcessor`. This project stores Couchbase documents rather than JPA entity mappings.
4. The processor's `spring-data-couchbase` dependency should inherit a compatible version from your Spring Boot/Spring Data BOM. If the project does not manage versions via a BOM, declare the matching version explicitly.
5. Current Couchbase documentation places `querydsl-apt` in dependencies alongside the processor configuration. If you wish to trim the runtime classpath, check your actual Spring Data version's requirements and run repository tests before changing scopes.

**Easy to miss when using Lombok or MapStruct:** the `-processor` option **explicitly lists** which processor runs. If your project uses multiple annotation processors, add all required processors in a compatible setup or adjust your processor discovery strategy. Never configure only Couchbase and inadvertently disable your other processors.

### 4.1. Gradle with Kotlin DSL

If your project uses `build.gradle.kts`, the configuration mirrors Groovy DSL:

```kotlin
// Illustrative configuration snippet for build.gradle.kts.
val querydslVersion = "5.1.0"

dependencies {
    implementation("com.querydsl:querydsl-core:${querydslVersion}")
    implementation("com.querydsl:querydsl-apt:${querydslVersion}")
    annotationProcessor("com.querydsl:querydsl-apt:${querydslVersion}")
    annotationProcessor("org.springframework.data:spring-data-couchbase")
}

tasks.withType<JavaCompile>().configureEach {
    options.compilerArgs.addAll(
        listOf(
            "-processor",
            "org.springframework.data.couchbase.repository.support.CouchbaseAnnotationProcessor"
        )
    )
}
```

Kotlin DSL requires the Java plugin to provide `JavaCompile`; if your build script does not import it implicitly, add `import org.gradle.api.tasks.compile.JavaCompile` at the top of `build.gradle.kts`. If entities reside only in `src/test/java`, configure `testAnnotationProcessor` as well for the test source set.

### 4.2. Generated Sources Directory in Gradle

With the Java plugin and default annotation processing, output typically appears at:

```text
build/
  generated/
    sources/
      annotationProcessor/
        java/
          main/
            com/example/orders/domain/QOrderDocument.java
```

Run `./gradlew compileJava` (Windows PowerShell: `.\gradlew.bat compileJava`) in your project **during practice**, then locate `QOrderDocument.java`. Never manually copy Q-type files into `src/main/java`: Gradle manages them as generated sources and must regenerate them whenever entities change. If your IDE cannot find the class even though CLI builds succeed, re-import the Gradle project and check generated source root markings in the IDE.

## 5. Maven Configuration: Compiler Plugin + Processor Path

In **Maven**, `maven-compiler-plugin` needs both the processor name and the dependencies required to execute it. The sample below assumes the project manages Spring Data Couchbase via a Spring Boot BOM/parent. The `spring-data-couchbase.version` property represents the **exact version resolved in your project**; set it to match your active dependency version instead of introducing two different Spring Data versions on the classpath.

```xml
<properties>
    <querydsl.version>5.1.0</querydsl.version>
    <!-- Must match the Spring Boot/Spring Data BOM in use. -->
    <spring-data-couchbase.version>REPLACE_WITH_MATCHING_VERSION</spring-data-couchbase.version>
</properties>

<dependencies>
    <!-- Spring Boot starter-data-couchbase is already in the application. -->
    <dependency>
        <groupId>com.querydsl</groupId>
        <artifactId>querydsl-core</artifactId>
        <version>${querydsl.version}</version>
    </dependency>
    <dependency>
        <groupId>com.querydsl</groupId>
        <artifactId>querydsl-apt</artifactId>
        <version>${querydsl.version}</version>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <configuration>
                <annotationProcessorPaths>
                    <path>
                        <groupId>com.querydsl</groupId>
                        <artifactId>querydsl-apt</artifactId>
                        <version>${querydsl.version}</version>
                    </path>
                    <path>
                        <groupId>org.springframework.data</groupId>
                        <artifactId>spring-data-couchbase</artifactId>
                        <version>${spring-data-couchbase.version}</version>
                    </path>
                </annotationProcessorPaths>
                <annotationProcessors>
                    <annotationProcessor>
                        org.springframework.data.couchbase.repository.support.CouchbaseAnnotationProcessor
                    </annotationProcessor>
                </annotationProcessors>
                <generatedSourcesDirectory>
                    ${project.build.directory}/generated-sources/annotations
                </generatedSourcesDirectory>
            </configuration>
        </plugin>
    </plugins>
</build>
```

This is a **configuration excerpt**—do not duplicate `<dependencies>`/`<build>` blocks if `pom.xml` already defines them. Merge it into your existing Maven structure. `REPLACE_WITH_MATCHING_VERSION` must be replaced with a valid version before running.

Unlike a source-generation-only configuration using `<proc>only</proc>`, the configuration above lets the compiler **continue compiling** application sources. Only use `proc:only` when you have an explicit subsequent compilation step, because `proc:only` skips regular Java compilation.

### 5.1. Verifying Maven Output

After running `mvn compile`, the generated Q-type usually sits at:

```text
target/
  generated-sources/
    annotations/
      com/example/orders/domain/QOrderDocument.java
```

Modern `maven-compiler-plugin` versions automatically register generated sources on the compile source path. If your IDE has not picked them up, reload the Maven project and inspect `target/generated-sources/annotations`. Do not commit generated Q-types to source control unless project conventions explicitly demand it; normally only entities and build configuration are committed.

### 5.2. Java 22+/23+ and Annotation Processors

Newer JDKs tighten opt-in requirements for annotation processing. Therefore, **do not rely on implicit processor auto-discovery**: declare both the processor path and processor class explicitly in Maven/Gradle. When multiple processors such as Lombok or MapStruct are present, configure all of them explicitly so they run together.

Never switch to `querydsl-jpa` or `jpa`/`jakarta` classifiers simply because a Spring Data JPA tutorial uses those coordinates. Here Spring Data Couchbase's processor understands Couchbase metadata; JPA's `jakarta.persistence` package conventions belong to a completely different context.

## 6. Using Q-Types with Couchbase Repositories

Once `QOrderDocument` is generated, declare the repository:

```java
package com.example.orders.repository;

import com.example.orders.domain.OrderDocument;
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.querydsl.QuerydslPredicateExecutor;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String>,
                QuerydslPredicateExecutor<OrderDocument> {
}
```

Spring Data Couchbase provides `QuerydslCouchbasePredicateExecutor` to execute `Predicate` queries on repositories. Common operations:

| Repository Call | Return Type | When to Use |
| --- | --- | --- |
| `findAll(predicate)` | Matching entities | Simple lookups |
| `findAll(predicate, pageable)` | `Page<OrderDocument>` | Filtering, sorting, and pagination |
| `findAll(predicate, sort)` | Sorted iterable/list | Filtering and sorting without paging |
| `count(predicate)` | `long` | Counting total matching records |
| `exists(predicate)` | `boolean` | Checking existence |
| `findOne(predicate)` | `Optional<OrderDocument>` | Expecting at most one result |

When using `findOne`, ensure the predicate is selective enough that at most one entity matches; if multiple entities match, the API may throw an error because a single result cannot be resolved.

First example:

```java
import com.example.orders.domain.QOrderDocument;
import com.querydsl.core.types.Predicate;

QOrderDocument q = QOrderDocument.orderDocument;

Predicate paidInCurrentTenant = q.tenantId.eq(trustedTenantId)
        .and(q.status.eq("PAID"));

Iterable<OrderDocument> paid =
        repository.findAll(paidInCurrentTenant);
```

On Couchbase, predicate queries are typically translated to SQL++; SQL++ requires **suitable secondary indexes** for conditions that do not go through KV access by document key. The final SQL++ statement may include entity-type discriminator predicates and stored field names differing from Java property names. With `@Field("tenant_id")`, inspect the actual generated query and `SpringDataCouchbaseSerializer` mapping during implementation.

## 7. Building Controlled Dynamic Predicates

### 7.1. Filter DTO

```java
package com.example.orders.service;

import java.math.BigDecimal;
import java.util.Set;

public record OrderFilter(
        String customerId,
        Set<String> statuses,
        BigDecimal minTotal,
        BigDecimal maxTotal,
        Long createdFromInclusive,
        Long createdBeforeExclusive
) {
    public OrderFilter {
        statuses = statuses == null ? null : Set.copyOf(statuses);
    }
}
```

Input conventions:

- `null` in an optional field means **do not filter by that field**.
- `statuses == null` means unfiltered; `statuses.isEmpty()` is rejected to prevent ambiguous semantics.
- `minTotal = 0` is a valid value; only `null` skips the filter.
- Time range uses **[from, before)**: inclusive lower bound, exclusive upper bound.
- `tenantId` is excluded from the DTO because it must originate from authentication metadata. Clients must never elevate their data scope by supplying a different tenant.

`Set.copyOf` performs a **defensive copy**: it prevents a caller-supplied `Set` from being mutated after the DTO is constructed. `null` elements are rejected, aligning with the valid-status convention in this example.

### 7.2. Service Using `BooleanExpression`

The following code fits in a Spring-managed service:

```java
package com.example.orders.service;

import java.math.BigDecimal;
import java.util.Set;

import com.example.orders.domain.OrderDocument;
import com.example.orders.domain.QOrderDocument;
import com.example.orders.repository.OrderRepository;
import com.querydsl.core.types.dsl.BooleanExpression;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Service;

@Service
public class OrderQuerydslService {
    private static final Set<String> ALLOWED_STATUSES =
            Set.of("NEW", "PAID", "SHIPPED", "CANCELLED");

    private final OrderRepository repository;

    public OrderQuerydslService(OrderRepository repository) {
        this.repository = repository;
    }

    public Page<OrderDocument> search(
            String trustedTenantId, OrderFilter filter,
            int page, int size) {

        if (page < 0 || size < 1 || size > 100
                || (long) page * size > 10_000L) {
            throw new IllegalArgumentException("Invalid page/size");
        }

        BooleanExpression predicate =
                buildPredicate(trustedTenantId, filter);
        Pageable pageable = PageRequest.of(
                page, size,
                Sort.by(Sort.Order.desc("createdAtMillis"),
                        Sort.Order.desc("orderNumber")));

        return repository.findAll(predicate, pageable);
    }

    public long count(String trustedTenantId, OrderFilter filter) {
        return repository.count(buildPredicate(trustedTenantId, filter));
    }

    private static BooleanExpression buildPredicate(
            String trustedTenantId, OrderFilter filter) {

        if (trustedTenantId == null || trustedTenantId.isBlank()) {
            throw new IllegalArgumentException("Missing authenticated tenant");
        }
        if (filter == null) {
            throw new IllegalArgumentException("filter must not be null");
        }
        if (filter.minTotal() != null && filter.maxTotal() != null
                && filter.minTotal().compareTo(filter.maxTotal()) > 0) {
            throw new IllegalArgumentException("minTotal > maxTotal");
        }
        if (filter.minTotal() != null
                && filter.minTotal().compareTo(BigDecimal.ZERO) < 0) {
            throw new IllegalArgumentException("minTotal must not be negative");
        }
        if (filter.createdFromInclusive() != null
                && filter.createdBeforeExclusive() != null
                && filter.createdFromInclusive()
                    >= filter.createdBeforeExclusive()) {
            throw new IllegalArgumentException("Invalid time range");
        }

        QOrderDocument q = QOrderDocument.orderDocument;
        BooleanExpression predicate = q.tenantId.eq(trustedTenantId);

        if (filter.customerId() != null
                && !filter.customerId().isBlank()) {
            predicate = predicate.and(
                    q.customerId.eq(filter.customerId().trim()));
        }

        if (filter.statuses() != null) {
            if (filter.statuses().isEmpty()
                    || !ALLOWED_STATUSES.containsAll(filter.statuses())) {
                throw new IllegalArgumentException("Invalid status list");
            }
            predicate = predicate.and(q.status.in(filter.statuses()));
        }

        if (filter.minTotal() != null) {
            predicate = predicate.and(q.total.goe(filter.minTotal()));
        }
        if (filter.maxTotal() != null) {
            predicate = predicate.and(q.total.loe(filter.maxTotal()));
        }
        if (filter.createdFromInclusive() != null) {
            predicate = predicate.and(
                    q.createdAtMillis.goe(filter.createdFromInclusive()));
        }
        if (filter.createdBeforeExclusive() != null) {
            predicate = predicate.and(
                    q.createdAtMillis.lt(filter.createdBeforeExclusive()));
        }

        return predicate;
    }
}
```

Key design choices explained:

1. `buildPredicate(...)` creates a **fresh expression** on every invocation. `BooleanExpression.and(...)` composes conditions via Querydsl's typed API without concatenating field names into SQL++ strings.
2. Every result must satisfy `q.tenantId.eq(trustedTenantId)`. This access condition always sits on the outer `AND` branch and is never taken from client filters.
3. Each optional field is added only when it carries a valid value. `status` uses `.in(Set<String>)` rather than manually chaining multiple `OR` expressions.
4. `PageRequest` holds sorting and page limits. Here `orderNumber` is assumed **unique, present, and immutable within a tenant** to serve as a secondary sort key; otherwise, pick a different tie-breaker or an appropriate cursor scheme.
5. `count(...)` calls **the exact same predicate builder**, without reusing a `Pageable` from a prior query. Even with identical predicates, counting and page fetching are two separate executions that may observe different data under concurrent mutations or TTL expirations.

### 7.3. Grouping `OR` While Staying Tenant-Scoped

Requirement: "PAID orders, or NEW orders with total at least 500,000, always within the current tenant."

```java
QOrderDocument q = QOrderDocument.orderDocument;

BooleanExpression eligible = q.status.eq("PAID")
        .or(q.status.eq("NEW")
                .and(q.total.goe(new BigDecimal("500000"))));

BooleanExpression scoped = q.tenantId.eq(trustedTenantId)
        .and(eligible);
```

SQL++ intent:

```sql
WHERE o.tenant_id = $tenantId
  AND (
        o.status = "PAID"
        OR (o.status = "NEW" AND o.total >= 500000)
      )
```

This illustrates the benefit of structured expressions: the `OR` group is constructed first and then attached to the outer tenant condition. Nevertheless, in real projects you must still **inspect the generated SQL++** and parenthesization produced by your Spring Data Couchbase version, especially before deploying authorization-sensitive predicates.

### 7.4. When to Use `BooleanBuilder`?

Querydsl provides `BooleanBuilder` for incremental predicate assembly:

```java
import com.querydsl.core.BooleanBuilder;
import com.querydsl.core.types.Predicate;

QOrderDocument q = QOrderDocument.orderDocument;
BooleanBuilder builder =
        new BooleanBuilder(q.tenantId.eq(trustedTenantId));

if (requestedStatus != null) {
    builder.and(q.status.eq(requestedStatus));
}

Predicate predicate = builder.getValue();
```

`BooleanBuilder` is a **mutable object**. Instantiate a new one per request; never keep a shared builder in a singleton field or a `static final` builder that subsequent requests append to. For moderate condition counts, `BooleanExpression` as in the main example makes lifecycle and grouping easier to reason about.

## 8. Connection to `@Field`, Indexes, and Couchbase SQL++

Querydsl operates on **Java entity property names**. Spring Data Couchbase's mapping layer must translate them to **actual field names in JSON documents**.

| Java / Querydsl | JSON | Equivalent SQL++ |
| --- | --- | --- |
| `q.tenantId` | `tenant_id` | `o.tenant_id` |
| `q.customerId` | `customer_id` | `o.customer_id` |
| `q.createdAtMillis` | `created_at_ms` | `o.created_at_ms` |
| `q.orderNumber` | `order_number` | `o.order_number` |
| `q.status` | `status` | `o.status` |
| `q.total` | `total` | `o.total` |

Note: this table is the **intended mapping contract**. Definitive proof comes from inspecting actual documents, generated queries, and integration test results. If `@Field` is changed without migrating old data, Q-types can still compile cleanly while queries fail to match historical documents.

For data in bucket `shop`, scope `sales`, collection `orders`, an initial pair of indexes could be:

```sql
CREATE INDEX ix_orders_tenant_status_created
ON `shop`.`sales`.`orders`(
    tenant_id, status, created_at_ms DESC, order_number DESC
);

CREATE INDEX ix_orders_tenant_created
ON `shop`.`sales`.`orders`(
    tenant_id, created_at_ms DESC, order_number DESC
);
```

The first index supports tenant + status + date queries; the second covers queries that omit status. Combinations filtering on `customer_id` or `total` may warrant different indexes. Never create every permutation blindly; run `EXPLAIN` on the **actual** SQL++ query with representative data to inspect index scan, sort, fetch, and cost.

Querydsl neither creates indexes nor turns an unindexed query into a fast one. When looking up by a known **document key**, `repository.findById(id)` or the Couchbase KV API is usually far more appropriate than running Query Service. For advanced SQL++ features such as JOINs, array indexes, `ANY ... SATISFIES`, `UNNEST`, transactions, or specialized query hints, consider `CouchbaseTemplate` or parameterized SQL++ when the predicate executor cannot express the requirement cleanly.

### 8.1. Consistency, TTL, and CAS Are Outside Q-Types

- **TTL:** Documents can expire between paginated requests even when the predicate stays identical.
- **Scan consistency:** Index-backed SQL++ queries may not immediately reflect just-written mutations under default scan consistency. Configure appropriate consistency at the repository/query layer when needed.
- **CAS:** Used for conditional updates to avoid concurrent overwrites; it does not replace query predicates.
- **Transactions:** Operations inside transactions have their own scope and semantics. Do not rely on Q-types to assume two consecutive HTTP requests see the same snapshot.
- **Reactive:** The `QuerydslPredicateExecutor` shown here is a **synchronous** repository interface. In reactive applications, verify what APIs your Spring Data Couchbase version actually supports; you may need `ReactiveCouchbaseTemplate`, `QueryCriteria`, or the reactive SQL++ SDK to avoid blocking threads.

## 9. Annotation Processing Is a Build Step, Not a Runtime Step

At application runtime:

1. `QOrderDocument.java` has already been generated and compiled into `QOrderDocument.class`.
2. Services call methods on the Q-type to construct a `Predicate`.
3. The repository receives the `Predicate` and translates it into a Couchbase query.

The application **does not invoke `CouchbaseAnnotationProcessor` on every request**. If Q-types were never generated, failures typically happen at compile time. If stale Q-types are cached by an IDE or build after entity edits, errors can surface as missing newly added fields or queries using outdated mappings.

In Gradle/Maven CI pipelines, ensure clean builds regenerate Q-types directly from repository entities. Never rely on a Q-file existing only inside a developer's local IDE without being produced by the build.

### 9.1. Common Errors and How to Isolate Them

| Symptom | Common Cause | Diagnosis and Fix |
| --- | --- | --- |
| `cannot find symbol: QOrderDocument` | Processor did not run, wrong processor path, or entity not compiled | Check `compileJava`/`mvn compile` and verify Q-file in generated sources |
| `CouchbaseAnnotationProcessor not found` | Missing `spring-data-couchbase` on the annotation processor path | Add the Spring Data Couchbase artifact with a compatible version |
| `NoClassDefFoundError: com/querydsl/...` during compile | Missing Querydsl APT/core on processor path | Check dependencies and version conflicts, run a clean build |
| Compiler reports processor does not support annotations or produces no Q-type | Using `JPAAnnotationProcessor` or another processor | Select `org.springframework.data.couchbase.repository.support.CouchbaseAnnotationProcessor` |
| CLI build succeeds, IDE marks `Q...` red | IDE has not picked up generated sources directory | Re-import Gradle/Maven project and verify source roots |
| Q-type still shows old fields after editing entity | Stale generated sources or broken incremental build | Run a controlled clean build; never hand-edit Q-files |
| `javax.persistence`/`jakarta.persistence` errors | Copied Querydsl JPA config into a Couchbase module | Remove JPA processor/classifier when handling only `@Document` |
| Lombok/MapStruct stopped generating code | `-processor` only listed the Couchbase processor | Configure all active processors together |
| Querydsl compiles but repository finds no data | `@Field`/keyspace/secondary index mismatch with actual data | Inspect JSON, SQL++, `EXPLAIN`, indexes, and permissions |
| `findAll(predicate, pageable)` is too slow | Missing suitable index, deep page, or expensive sort | Cap page size, measure `EXPLAIN`, consider keyset pagination |
| `NoSuchMethodError` or `LinkageError` for Querydsl | Incompatible `querydsl-core`/`querydsl-apt` or Spring Data versions | Inspect dependency tree, align versions, run integration tests |

On Java 23+ or newer compilers, disabled implicit annotation processing can cause `Q...` classes to disappear from builds even though entities exist. Configure processors explicitly and inspect build logs and generated sources before debugging repository behavior.

### 9.2. The OpenFeign Querydsl Fork

The Querydsl ecosystem includes the OpenFeign fork (`io.github.openfeign.querydsl`) created when upstream Querydsl maintenance slowed down. Spring Data supports this fork on a **best-effort** basis. Java package names like `com.querydsl.core` may remain unchanged even though the Maven/Gradle **groupId** changes.

Never arbitrarily mix `querydsl-core` from the original group with `querydsl-apt` from the fork. If switching forks, verify every artifact, version, actual processor API, and the classpath of **`CouchbaseAnnotationProcessor`**; run a clean build, repository queries, and `@Field` mapping tests before rolling out the upgrade.

## 10. Post-Configuration Verification

### 10.1. Verifying the Build

Follow this sequence:

1. Configure the right dependencies and processor path for your project's build tool.
2. Run a clean build (`clean compileJava` in Gradle or `clean compile` in Maven) locally and in CI.
3. Verify `QOrderDocument.java` exists in **generated sources**, in the right package, with matching `StringPath` and `NumberPath` fields.
4. Temporarily rename a property on a test branch and verify compilation catches code referencing the old Q-field; revert the temporary edit afterward.
5. Ensure `QOrderDocument` compiles cleanly with the app and works on a fresh checkout on a clean machine/CI runner.

### 10.2. Repository Integration Tests

Seed data for at least two tenants, orders with `PAID`, `SHIPPED`, `NEW`, varying `total` values, and timestamps on both ends of a range.

| Input | Verification Check |
| --- | --- |
| `tenantId = store-01` only | No documents from `store-02` |
| Tenant + statuses `[PAID, SHIPPED]` | Only those two allowed statuses returned |
| `minTotal = 0` | Not treated as "unfiltered"; enforces `>= 0` |
| `minTotal > maxTotal` | Rejected before issuing a query |
| `createdFromInclusive = T` | Record at exact timestamp T is included |
| `createdBeforeExclusive = T` | Record at exact timestamp T is excluded |
| Descending date sort, tied timestamps | Secondary key `orderNumber` determines order |
| `count(predicate)` | Total matches filtered set regardless of page size |
| Q-type using `@Field("tenant_id")` | Matches actual JSON documents |
| Adding/changing `@Field` on entity | Q-type regenerates; SQL++ still uses accurate stored names |

Example integration test (assuming fixtures are seeded and repository is injected):

```java
import static org.assertj.core.api.Assertions.assertThat;
import com.example.orders.domain.QOrderDocument;
import com.querydsl.core.types.Predicate;
import org.junit.jupiter.api.Test;

@Test
void querydslPredicateMustRemainScopedToTenant() {
    QOrderDocument q = QOrderDocument.orderDocument;
    Predicate predicate = q.tenantId.eq("store-01")
            .and(q.status.in("PAID", "SHIPPED"));

    var orders = repository.findAll(predicate);

    assertThat(orders).isNotEmpty();
    assertThat(orders).allSatisfy(order ->
            assertThat(order.getTenantId()).isEqualTo("store-01"));
}
```

This test assumes the entity exposes `getTenantId()` and `store-01` has at least one matching order. Always include fixtures for `store-02` with the same status so missing tenant filters are caught. Only tests running against a real Couchbase instance or equivalent integration environment truly verify mapping, indexes, and SQL++.

### 10.3. Verifying Correctness, Performance, and API Limits

- Never automatically bind arbitrary HTTP query parameters to arbitrary Q-paths. Use DTOs and an **allowlist of fields/values**, especially for tenants, authorization fields, or sensitive attributes.
- With Spring Data Web `@QuerydslPredicate`, inspect default bindings carefully and use `QuerydslBinderCustomizer` to restrict allowed fields. User-supplied predicates must always be **`AND`-combined** with server-enforced access conditions.
- Q-types do not guarantee optimal indexing: inspect the actual SQL++, run `EXPLAIN`, and measure latency on representative data.
- If your application uses `CouchbaseTemplate` for specialized SQL++ queries, do not force every query into Querydsl just to keep a single DSL; pick the tool that expresses each query most clearly.
- Q-types are compile-time code; historical document schema migrations, TTL, transactions, and CAS still require dedicated operational handling.

## 11. Practice Exercises

**Exercise 1 — Choosing the right annotation processor.** A Couchbase project defines `@Document` and declares `querydsl-apt`, yet the build uses `com.querydsl.apt.jpa.JPAAnnotationProcessor`. Explain why Q-types may fail to generate properly and fix the processor class name.

**Answer:** use `org.springframework.data.couchbase.repository.support.CouchbaseAnnotationProcessor` and ensure the Spring Data Couchbase artifact is on the annotation processor path.

**Exercise 2 — Reading Q-types.** Given the entity:

```java
@Document
public class ProductDocument {
    @Id String id;
    @Field("sku_code") String sku;
    BigDecimal price;
    Boolean active;
}
```

Write the equivalent predicate for: "SKU equals `SKU-42`, price is at least 100,000, and active is true." Assume the generated Q-type is `QProductDocument`.

**Suggested answer:**

```java
QProductDocument q = QProductDocument.productDocument;
var predicate = q.sku.eq("SKU-42")
        .and(q.price.goe(new BigDecimal("100000")))
        .and(q.active.isTrue());
```

**Exercise 3 — Proper tenant scoping.** Write the Q-type expression for "same tenant AND (PAID OR (NEW AND total > 500,000))". Highlight how parentheses are represented through `.and(...)` and `.or(...)` calls.

**Exercise 4 — Checking the build.** List three places to inspect when an IDE reports `QOrderDocument` cannot be found: the compiler processor path, generated sources output, and the IDE's imported classpath. Explain why you should never manually create a Q-file under `src/main/java`.

**Exercise 5 — Tool selection.** Compare Querydsl predicates, `CouchbaseTemplate`/`QueryCriteria`, and parameterized SQL++ across three scenarios: a multi-condition scalar filter screen; searching object array elements with `ANY ... SATISFIES`; and exact lookup by document key. Explain the roles of secondary indexes and KV access.

## 12. Key Takeaways and References

**Querydsl consists of a build-time code-generation step and a runtime predicate-execution step.** In Spring Data Couchbase, Q-types are generated by `CouchbaseAnnotationProcessor` and executed via `QuerydslPredicateExecutor`. Configuring the processor path correctly, verifying generated `Q...` files, distinguishing Java property names from JSON fields, and always enforcing a trusted tenant scope are essential for correctness. Annotation processing neither creates indexes automatically nor guarantees queries immediately see every mutation.

Official documentation:

- [Spring Data Couchbase — Couchbase repositories, QueryDSL Configuration](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html).
- [Spring Data Couchbase — `CouchbaseAnnotationProcessor` API](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/repository/support/CouchbaseAnnotationProcessor.html).
- [Spring Data Couchbase — `QuerydslCouchbasePredicateExecutor` API](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/repository/support/QuerydslCouchbasePredicateExecutor.html).
- [Spring Data Commons — Querydsl extension and `QuerydslPredicateExecutor`](https://docs.spring.io/spring-data/couchbase/reference/repositories/core-extensions.html).
- [Querydsl — Project repository](https://github.com/querydsl/querydsl).
- [OpenFeign Querydsl — Project repository](https://github.com/OpenFeign/querydsl).
- [Couchbase Server — Indexes](https://docs.couchbase.com/server/current/indexes/indexing-overview.html).
