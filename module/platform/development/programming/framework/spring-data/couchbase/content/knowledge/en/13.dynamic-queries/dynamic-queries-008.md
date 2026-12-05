# Verifying Querydsl Support Scope by Dependency Version

## 1. Why Is "Having Querydsl on the Classpath" Not Enough?

When building a dynamic order-filtering screen, Querydsl lets you write typed predicates like `q.status.eq("PAID")` and `q.total.goe(minTotal)` instead of concatenating field names as strings. However, a **SPRING_DATA_COUCHBASE** application can only use Querydsl reliably when multiple components are mutually compatible: the Spring Data Couchbase version, Spring Data Commons, Querydsl artifacts, annotation processor, generated `Q...` classes, repository executor, and predicate-to-SQL++ translation.

A common scenario: a project successfully generates `QOrderDocument.java`, yet Spring fails to instantiate the repository at startup; or the repository starts, yet predicates referencing an `@Field("tenant_id")` property fail to filter JSON documents properly. **Code generation alone does not prove runtime behavior.**

This lesson belongs to the **Dynamic Queries** chapter of the Spring Data Couchbase module. We will establish an evidence-based compatibility verification process instead of guessing versions. This process sits within a data-access layer encompassing document mapping, repositories, `CouchbaseTemplate`, SQL++, bucket/scope/collection, indexes, TTL, CAS, transactions, and reactive API choices to ensure performance, consistency, and operability.

**Learning objectives:**

1. Distinguish **documented support**, **API presence in artifacts**, **successful code generation**, and **successful query execution**.
2. Identify **actually resolved** dependency versions in Maven/Gradle rather than just directly declared versions.
3. Verify `CouchbaseAnnotationProcessor`, `querydsl-core`, `querydsl-apt`, `QuerydslPredicateExecutor`, and `Q...` classes under a single consistent setup.
4. Confirm supported predicate scope through minimal tests, `@Field` mapping checks, generated SQL++, and `EXPLAIN`.
5. Decide per use case whether to use Querydsl, another Spring Data API, or parameterized SQL++.

> **Principle:** Verify against your **project's pinned versions** and record the results. The examples below are instructional templates for learners to practice with, not claims that a specific project has been compiled or tested.

## 2. What Layers Make Up "Querydsl Support"?

| Verification Layer | Question | Sufficient Evidence |
| --- | --- | --- |
| **Documentation** | Does the active Spring Data Couchbase version document Querydsl? | **Version-matched** reference page, `QueryDSL Configuration` section |
| **API** | Are `QuerydslCouchbasePredicateExecutor` and `CouchbaseAnnotationProcessor` present? | Javadoc or artifact of the **exact same version** |
| **Dependencies** | Are `querydsl-core`, `querydsl-apt`, and Spring Data modules resolved consistently? | Dependency graph reports for compile, processor, and runtime |
| **Code generation** | Does the compiler generate `QOrderDocument` from `@Document`? | Clean build plus generated file in generated sources |
| **Repository** | Does the Spring context start and `QuerydslPredicateExecutor` accept `Predicate`? | Live context/repository test execution |
| **Semantics** | Do `@Field`, `AND`/`OR`, `IN`, sort/page/count filter data accurately? | Integration tests with multiple tenants and test documents |
| **Operations** | Does the query have suitable indexes and meet consistency and latency targets? | Actual SQL++, `EXPLAIN`, latency measurements, and recorded scan consistency |

One failing layer **does not imply** every other layer fails. For example, failing to generate `Q...` is usually a build issue, whereas generating `Q...` yet returning wrong results on renamed JSON fields is usually a mapping, expression, or data issue.

```mermaid
flowchart TD
    A["Pin active Spring Boot / Spring Data Couchbase version"]
    B["Read version-matched docs + Javadoc"]
    C["Inspect compile / annotationProcessor / runtime graph"]
    D["Clean build generates Q-type"]
    E["Repository context starts up"]
    F["Integration test predicates, mapping, count, page"]
    G["EXPLAIN, indexes, and latency"]
    PASS["Record: supported within tested scope"]
    FALLBACK["Narrow scope or fall back to Template/SQL++"]
    A --> B --> C --> D --> E --> F --> G --> PASS
    B -. missing API .-> FALLBACK
    D -. error .-> FALLBACK
    E -. error .-> FALLBACK
    F -. incorrect .-> FALLBACK
```

## 3. Scope Confirmed by Spring Data Couchbase Documentation

Official Spring Data Couchbase documentation for **5.5** and **6.0/6.x** both include a **QueryDSL Configuration** section and specify using the processor:

```text
org.springframework.data.couchbase.repository.support.CouchbaseAnnotationProcessor
```

The Javadoc for `QuerydslCouchbasePredicateExecutor` states **Since: 5.0**. This proves that the current named executor implementation was introduced in that release line; it is **not** a guarantee that every method or every predicate structure behaves identically across every patch release. Historical docs for older versions should be checked separately if your project runs an older line.

| Line Under Evaluation | Official Evidence Available | Reasonable Pre-Test Conclusion |
| --- | --- | --- |
| **5.0–5.4** | Executor Javadoc notes `Since: 5.0`; open the exact version's reference/Javadoc | Basis exists for the executor API; individual features not yet fully verified |
| **5.5.x** | Reference 5.5 includes `QueryDSL Configuration` and Gradle/Maven APT setup | Official setup guidance exists; proceed to Q-type generation and repository tests |
| **6.0.x** | Reference 6.0 continues documenting `CouchbaseAnnotationProcessor` | Official guidance exists; verify resolved Spring Data/Querydsl versions |
| **6.1/6.2.x** | 6.x reference/Javadoc describes the executor and `findAll`, `count`, `exists` methods | Querydsl repository support covers listed APIs; test application-specific behavior |
| **Very old, preview/SNAPSHOT, or undocumented versions** | Do not infer from the "latest" page | Mark **unverified**, inspect artifacts/tags, and run targeted tests |

**Important detail:** documentation for each version line can be updated over time. Never use a `/reference/` URL that always points to the latest release to draw conclusions for a pinned project version. Prefer versioned URLs, for example:

- Spring Data Couchbase 5.5: https://docs.spring.io/spring-data/couchbase/reference/5.5/couchbase/repository.html
- Spring Data Couchbase 6.0: https://docs.spring.io/spring-data/couchbase/reference/6.0/couchbase/repository.html
- Spring Data Couchbase 6.2: https://docs.spring.io/spring-data/couchbase/reference/6.2/couchbase/repository.html
- Executor Javadoc: https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/repository/support/QuerydslCouchbasePredicateExecutor.html

Latest version numbers and GA/RC status change over time, so **never hardcode "latest"** into dependency-selection logic. Pick the line managed by your application's Spring Boot/BOM, then cross-check the matching reference.

### 3.1. Confirmed API Scope Does Not Mean Full SQL++ Support

`QuerydslPredicateExecutor<T>` exposes common operations such as:

```java
Iterable<T> findAll(Predicate predicate);
Page<T> findAll(Predicate predicate, Pageable pageable);
long count(Predicate predicate);
boolean exists(Predicate predicate);
Optional<T> findOne(Predicate predicate);
```

These are **illustrative signatures** from the Spring Data interface, not a complete reproduction of source code. Some Couchbase implementations narrow return types (such as `List<T>`), yet callers coding against `QuerydslPredicateExecutor<T>` should rely on **the interface's declared types**.

Do not automatically assume the executor handles every expression:

- JOINs, `UNNEST`, advanced aggregations, or window functions in SQL++.
- `ANY ... IN ... SATISFIES ... END` across arbitrary object arrays and array indexes.
- Query-specific options such as scan consistency, query hints, and transactional semantics.
- Every nested path variant or custom converter.

These cases require **testing the SQL++ produced by Couchbase's serializer**. If the DSL cannot express a query or cannot optimize it adequately, move that specific query to `CouchbaseTemplate`, `QueryCriteria`, or parameterized SQL++.

### 3.2. `ReactiveQuerydslPredicateExecutor` Interface Is Not Proof of Couchbase Implementation

Spring Data Commons defines the interface:

```java
org.springframework.data.querydsl.ReactiveQuerydslPredicateExecutor<T>
```

However, the existence of an interface **in Commons** does not mean every data-store module provides a reactive implementation. Its Javadoc explicitly advises checking **module-specific documentation**. For Couchbase, the reference around `QuerydslCouchbasePredicateExecutor` describes a **blocking** executor, while Couchbase's reactive reference describes dedicated reactive repository/query interfaces.

Therefore, do not write `ReactiveOrderRepository extends ReactiveQuerydslPredicateExecutor<OrderDocument>` and assume official support without verifying that the repository factory recognizes and binds the interface on your chosen version. Without evidence or a passing smoke test, use `ReactiveCouchbaseTemplate` and the DSL supported by the reactive module, or the reactive Couchbase Java SDK. **Never call `.block()` on a reactive path** merely to use a blocking executor.

## 4. Step 1 — Lock Down Actual Resolved Dependency Versions

Merely seeing:

```groovy
implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'
```

does not tell you the final resolved version of `spring-data-couchbase`. Spring Boot and the Spring Data BOM typically manage `spring-data-commons`, the Couchbase SDK, and related modules as well. Versions in the resolved dependency graph can differ from what a developer thought they selected due to dependency constraints, BOM management, overrides, or conflict resolution.

First, record:

| Detail | Why You Need to Know |
| --- | --- |
| `spring-boot` / Spring Boot plugin | Identifies the platform/BOM line |
| `spring-data-couchbase` | Identifies Couchbase APIs and processor |
| `spring-data-commons` | Identifies `QuerydslPredicateExecutor` interface and return types |
| `querydsl-core` | Identifies `Predicate`, `BooleanExpression`, and Q-path types |
| `querydsl-apt` | Checks the APT version used to generate Q-types |
| `com.querydsl` vs. `io.github.openfeign.querydsl` | Identifies the Querydsl artifact lineage and avoids mixing |
| Java/JDK and compiler plugin | Affects annotation processing activation |
| Couchbase SDK, server, and indexes | Affects SQL++ execution and performance |

### 4.1. Checking with Gradle

The commands below are **for learners to run inside their own projects**; this article does not run builds itself. Using the Gradle Wrapper:

```bash
./gradlew dependencies --configuration compileClasspath
./gradlew dependencies --configuration annotationProcessor
./gradlew dependencies --configuration runtimeClasspath

./gradlew dependencyInsight --configuration compileClasspath --dependency spring-data-couchbase
./gradlew dependencyInsight --configuration compileClasspath --dependency spring-data-commons
./gradlew dependencyInsight --configuration compileClasspath --dependency querydsl-core
./gradlew dependencyInsight --configuration annotationProcessor --dependency querydsl-apt
./gradlew dependencyInsight --configuration runtimeClasspath --dependency querydsl-apt
```

On Windows, replace `./gradlew` with `.\gradlew.bat`. These reports reveal:

- **Which dependency path** pulls in `querydsl-core` or `querydsl-apt`.
- **The final selected version** after conflict resolution.
- Whether artifacts appear on **compile classpath**, **annotation processor path**, and **runtime classpath**, or only one of them.
- Whether two different Querydsl groups both provide `com.querydsl.*` classes.

**Note:** Dependency configuration names can differ if a project uses custom plugins, multi-module builds, or Kotlin/`kapt`. Always inspect the compilation configuration of **the exact module containing entities and repositories**; never inspect the root project's dependency graph as a proxy for a subproject.

### 4.2. Checking with Maven

```bash
./mvnw dependency:tree -Dincludes=org.springframework.data
./mvnw dependency:tree -Dincludes=com.querydsl
./mvnw dependency:tree -Dincludes=io.github.openfeign.querydsl
./mvnw help:effective-pom
```

On Windows, you can use `mvnw.cmd`. Maven's `dependency:tree` shows runtime/compile artifacts, yet **does not necessarily display all** artifacts configured inside `maven-compiler-plugin`'s `<annotationProcessorPaths>`. Inspect the effective POM and compiler plugin configuration to see the actual annotation processor path.

This is especially important when using `<dependencyManagement>` or a Spring Boot parent: a version written in an intermediate POM may not be the final resolved version. If `<annotationProcessorPaths>` is configured, verify both the Querydsl APT version and the `spring-data-couchbase` version inside it.

## 5. Step 2 — Verify All Three Classpaths and the Processor

Couchbase documentation specifies configuring APT with:

```text
org.springframework.data.couchbase.repository.support.CouchbaseAnnotationProcessor
```

Per the same documentation, enabling Querydsl on repositories also requires paying attention to the `querydsl-apt` dependency **at runtime**. Thus, do not just ask "did I add `annotationProcessor`?"; compare all three classpaths below:

| Classpath | What to Inspect | Symptom If Missing |
| --- | --- | --- |
| Compile | `querydsl-core`, generated `Q...`, Spring Data repository APIs | Cannot resolve `Predicate`, `QOrderDocument`, `QuerydslPredicateExecutor` |
| Annotation processing | `CouchbaseAnnotationProcessor`, `querydsl-apt`, processor dependencies | `Q...` not generated or `Processor ... not found` |
| Runtime | Querydsl classes required by repository infrastructure for your Spring Data line; Couchbase docs list `querydsl-apt` | Context fails to start, `ClassNotFoundException`/`NoClassDefFoundError` |

An **audit template** in Gradle Groovy DSL for a project already using Spring Boot dependency management:

```groovy
def querydslVersion = '5.1.0' // Illustrative example; not mandatory for every line.

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'
    implementation "com.querydsl:querydsl-core:${querydslVersion}"

    // Per Spring Data Couchbase docs, check runtime presence as well.
    implementation "com.querydsl:querydsl-apt:${querydslVersion}"

    // Code generation tool during Java compilation.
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

This snippet is **not a rigid recipe for every JDK/BOM**. What must be verified is that the build tool actually loads the processor and does not mix Querydsl versions. If the project also uses Lombok, MapStruct, or other processors, specifying a single `-processor` flag can suppress the other processors; configure the full processor list or a compatible mechanism.

### 5.1. Auditing the Maven Annotation Processor Path

Example entries that must appear or be equivalently configured:

```xml
<!-- Excerpt inside maven-compiler-plugin configuration -->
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
```

`spring-data-couchbase.version` must match the artifact **actually active in your project**, not an arbitrary number copied from an article. Also check the runtime `querydsl-apt` dependency per Spring Data Couchbase docs. Never copy a `proc:only` execution verbatim and accidentally skip normal compilation; if your project uses a separate code-generation step, ensure a subsequent step compiles the generated sources.

### 5.2. Upstream Querydsl vs. the OpenFeign Fork

Spring Data Commons notes the community Querydsl fork by **OpenFeign**, under Maven group:

```text
io.github.openfeign.querydsl
```

and states that Spring Data supports this fork on a **best-effort** basis. Upstream Querydsl uses the `com.querydsl` group. Java package names may remain `com.querydsl.*` even when the Maven group changes. Therefore, **identical imports do not prove two artifact sets can be mixed freely**.

| Scenario | Assessment |
| --- | --- |
| Core/APT both from `com.querydsl`, matching compatible version | Simplest verification path aligned with official examples |
| Core/APT both from `io.github.openfeign.querydsl`, tested with your Spring Data version | Viable option if smoke tests pass; best-effort support |
| Core from old group, APT from fork; versions unaligned | Conflict/incompatibility risk; eliminate |
| Both groups on runtime classpath supplying overlapping `com.querydsl.*` classes | Can cause classpath-order-dependent bugs, `NoSuchMethodError`, or flaky errors |
| Using `querydsl-jpa` or `JPAAnnotationProcessor` because a JPA example showed it | Not an equivalent Couchbase configuration |

If you want to adopt the fork, treat it as an isolated dependency change: pin versions, inspect the dependency graph, and verify **clean build → repository startup → integration tests** before concluding it works.

## 6. Step 3 — Clean Build and Verify Q-Types

Given the illustrative entity:

```java
package com.example.orders;

import java.math.BigDecimal;
import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public class OrderDocument {
    @Id private String id;
    @Field("tenant_id") private String tenantId;
    @Field("order_number") private String orderNumber;
    private String status;
    private BigDecimal total;
}
```

When the processor is properly configured and runs, we expect **`com.example.orders.QOrderDocument`** with paths such as `tenantId`, `status`, `total`, and `orderNumber`. These are Java property names, not the JSON key `tenant_id`.

In practice:

```bash
# Gradle
./gradlew clean compileJava

# Maven
./mvnw clean compile
```

Locate `QOrderDocument.java` in generated sources, typically:

```text
# Gradle / Java plugin
build/generated/sources/annotationProcessor/java/main/com/example/orders/QOrderDocument.java

# Maven Compiler Plugin
target/generated-sources/annotations/com/example/orders/QOrderDocument.java
```

**Key checks:**

1. The Q-type was generated **by the current build**, not left over in an IDE cache or manually committed into `src/main/java`.
2. Package/class names match and path types make sense: `StringPath` for `status`, `NumberPath<BigDecimal>` for `total`.
3. Service code references the Q-type and **compiles cleanly**.
4. Temporarily rename a property on a test branch, re-run a clean build, and verify usages of the old field fail compilation. Revert the test edit afterward.
5. If entities live in a test source set, check `testAnnotationProcessor`; for Kotlin entities, note `kapt`/KSP rather than assuming `JavaCompile` processes Kotlin sources.

Never treat "the IDE shows the Q-class" as sufficient proof: a **clean CI build** must regenerate all Q-types automatically with no manual intervention.

## 7. Step 4 — Repository Smoke Test Against Real Couchbase

### 7.1. Declaring the Repository

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;
import org.springframework.data.querydsl.QuerydslPredicateExecutor;

public interface OrderRepository
        extends CouchbaseRepository<OrderDocument, String>,
                QuerydslPredicateExecutor<OrderDocument> {
}
```

This relies purely on official interfaces; do **not** manually instantiate `new QuerydslCouchbasePredicateExecutor<>(...)` when Spring Data's repository factory wires the implementation automatically.

Example using the Q-type:

```java
import com.querydsl.core.types.dsl.BooleanExpression;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

QOrderDocument q = QOrderDocument.orderDocument;

BooleanExpression predicate = q.tenantId.eq(trustedTenantId)
        .and(q.status.in("PAID", "SHIPPED"))
        .and(q.total.goe(new BigDecimal("100000")));

Page<OrderDocument> page = repository.findAll(
        predicate,
        PageRequest.of(0, 20,
                Sort.by(Sort.Order.desc("orderNumber"))));

long total = repository.count(predicate);
```

**Authorization:** `trustedTenantId` must originate from the authenticated context. Never construct predicates solely from an arbitrary `tenantId` sent by the user over HTTP. For `OR` groups, always attach the tenant predicate at the outermost `AND`.

### 7.2. Fixture to Prove Semantics

Seed test data in the target bucket/scope/collection and create appropriate indexes:

| Document | Tenant | Status | Total | Expected for Predicate Above |
| --- | --- | --- | ---: | --- |
| A | store-01 | PAID | 200000 | Yes |
| B | store-01 | SHIPPED | 100000 | Yes |
| C | store-01 | NEW | 500000 | No |
| D | store-01 | PAID | 50000 | No |
| E | store-02 | PAID | 200000 | No |

With `trustedTenantId="store-01"`, **exactly documents A and B** should be returned; `count(predicate)` should be 2 assuming no other matching fixture documents exist. Always include at least one document from **another tenant** with the same status and total to catch missing-tenant bugs.

Suggested JUnit test structure:

```java
import static org.assertj.core.api.Assertions.assertThat;
import org.junit.jupiter.api.Test;

@Test
void querydslRepositoryMustRespectTenantAndMapping() {
    QOrderDocument q = QOrderDocument.orderDocument;
    var predicate = q.tenantId.eq("store-01")
            .and(q.status.in("PAID", "SHIPPED"))
            .and(q.total.goe(new BigDecimal("100000")));

    Iterable<OrderDocument> result = repository.findAll(predicate);

    assertThat(result)
            .extracting(OrderDocument::getTenantId)
            .containsOnly("store-01");
    assertThat(repository.count(predicate)).isEqualTo(2L);
}
```

This test assumes the fixture above is seeded, the result is non-empty, the entity exposes `getTenantId()`, and indexes are ready. For complete verification, assert on **document IDs** or `orderNumber` values matching A and B, not just the tenant.

### 7.3. Testing `OR` Groups

Construct and verify:

```java
BooleanExpression activeOrHigh = q.status.eq("PAID")
        .or(q.status.eq("NEW")
                .and(q.total.goe(new BigDecimal("500000"))));

BooleanExpression tenantScoped =
        q.tenantId.eq(trustedTenantId).and(activeOrHigh);
```

Intended logic:

```sql
WHERE tenant_id = $tenantId
  AND (
       status = "PAID"
       OR (status = "NEW" AND total >= 500000)
      )
```

Results must never include orders from another tenant even if those orders match the `OR` branch. Inspect the actual generated SQL++ to ensure parentheses, field names, and parameters are translated as expected.

## 8. Step 5 — Build a Tested Feature Scope Matrix

Avoid lumping everything under "Querydsl is fully supported." Use the table below as a **test matrix**, recording empirical results per version:

| Requirement | API/Expression to Test | What Can Be Concluded Before Testing |
| --- | --- | --- |
| Scalar comparisons `=`, `>=`, `<=` | `.eq()`, `.goe()`, `.loe()` | Q-type exposes API; must verify SQL++ and results |
| Value lists | `.in(...)` | DSL exists; verify membership and empty-list behavior |
| `AND`/`OR` grouping | `.and(...)`, `.or(...)` | DSL exists; test parentheses and tenant scoping |
| `@Field` paths | `q.tenantId` vs. JSON `tenant_id` | Must verify serializer and real documents |
| Sort, pageable | `findAll(predicate, pageable)` | Listed in executor; verify sort, size, and offset |
| Count, exists | `count(predicate)`, `exists(predicate)` | Listed in executor; test with identical filters |
| Nested objects | Q-paths for nested properties | Depends on entity, Q-type, and serializer; must test |
| Object arrays | `ANY ... SATISFIES` equivalent | **Not assumed supported**; test or use SQL++ directly |
| JOIN, UNNEST, GROUP BY | Advanced SQL++ features | Cannot be inferred from `PredicateExecutor` |
| Collection scoping | `@Scope`, `@Collection`, entity/repo config | Verify actual bucket/scope/collection |
| Read-your-writes | Scan consistency and mutation state | Not automatically guaranteed by Querydsl |
| Reactive Querydsl | `ReactiveQuerydslPredicateExecutor` | Interface exists in Commons; **Couchbase implementation unverified** |
| Transactions/CAS/TTL | Write behavior and document lifetime | Not features guaranteed by Q-types |

Record outcomes for each case in a verification log:

```text
SPRING_BOOT_VERSION       = <resolved>
SPRING_DATA_COUCHBASE     = <resolved>
SPRING_DATA_COMMONS       = <resolved>
QUERYDSL_GROUP            = <com.querydsl | io.github.openfeign.querydsl>
QUERYDSL_CORE             = <resolved>
QUERYDSL_APT              = <resolved>
JDK                      = <version>
APT_Q_TYPE               = PASS | FAIL
REPOSITORY_CONTEXT       = PASS | FAIL
SCALAR_PREDICATE         = PASS | FAIL
FIELD_MAPPING            = PASS | FAIL
TENANT_ISOLATION         = PASS | FAIL
PAGING_COUNT             = PASS | FAIL
REACTIVE_EXECUTOR        = VERIFIED | NOT_VERIFIED | NOT_USED
EXPLAIN_INDEX            = <actual index / observed plan>
```

Never mark "PASS" for an untested row; marking `NOT_VERIFIED` or `NOT_USED` is far more accurate. Tie the log to a specific **commit/build** and Couchbase environment so it can be re-checked after upgrades.

## 9. Step 6 — Verify SQL++, Indexes, and Data Scope

In Couchbase, most repository queries that do not look up by document key go through Query Service / SQL++ and require appropriate indexes. Querydsl does not create indexes, rename JSON keys, or automatically reconcile queries across different collections.

With `@Field("tenant_id")` and `@Field("order_number")`, an illustrative SQL++ index is:

```sql
CREATE INDEX ix_orders_tenant_status_order
ON `shop`.`sales`.`orders` (
    tenant_id, status, order_number DESC
);
```

Example verifying query intent at the SQL++ layer:

```sql
EXPLAIN SELECT META(o).id AS documentId,
               o.order_number, o.status, o.total
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenant_id = "store-01"
  AND o.status IN ["PAID", "SHIPPED"]
  AND o.total >= 100000
ORDER BY o.order_number DESC
LIMIT 20;
```

This SQL++ statement illustrates **intended semantics**, not a claim that Spring Data emits these exact characters. When testing, capture the real executed query, compare `WHERE`, `ORDER BY`, parentheses, field names, and any type discriminator predicates Spring Data appends. Then examine `EXPLAIN` for index scans, fetches, and sorts.

Distinguish these failure modes:

| Symptom | Likely Cause | Where to Check |
| --- | --- | --- |
| `QOrderDocument` lacks `tenantId` | Misconfigured APT or entity | Generated source, entity imports, compiler logs |
| Q-field compiles yet results are empty | Wrong JSON field name, missing index/data, or type discriminator | Raw document, generated SQL++, and `@Field` |
| Query returns results yet leaks tenants | Broken `OR` grouping or missing mandatory scope | Multi-tenant tests, inspect final `WHERE` |
| `COUNT` disagrees with page results | Concurrent mutations/TTL, scan consistency, or inconsistent filters | Predicates, timestamps, index lag |
| Predicate is accurate yet very slow | Missing suitable index, deep page, or costly sort | `EXPLAIN`, latency measurements, and query patterns |
| Read-after-write misses new document | Index-backed Query Service with insufficient scan consistency | Align consistency level with business needs |

CAS protects concurrent updates and TTL governs document expiration; neither can be replaced by a Querydsl predicate. When the **document key** is known, `repository.findById(id)` / KV access is far more suitable than running a Querydsl query to filter by ID.

## 10. Troubleshooting by Layer Where Failure Occurs

### 10.1. Compile or Annotation Processing Failures

**Symptom:** `cannot find symbol: QOrderDocument`.

Resolution order:

1. Verify `OrderDocument` carries `@Document` and compiles in the expected source set.
2. Check that the annotation processor path contains both `spring-data-couchbase` and `querydsl-apt`.
3. Verify the processor class is `CouchbaseAnnotationProcessor` in the right package, not the JPA processor.
4. Run a clean build to purge stale generated sources.
5. Check the generated sources directory and Gradle/Maven IDE project import.
6. If a newer JDK/compiler requires explicit opt-in processing, declare the processor explicitly and verify Lombok/MapStruct were not accidentally disabled.

**Symptom:** `Processor ... not found` or `NoClassDefFoundError: com/querydsl/apt/...`.

Most likely the **annotation processing** classpath is incomplete—not a Couchbase server error. Inspect the processor path report rather than just the runtime dependency tree.

### 10.2. Repository Startup or Runtime Failures

**Symptom:** `ClassNotFoundException`, `NoClassDefFoundError`, `NoSuchMethodError`, `LinkageError`, or repository factory fails to instantiate the executor.

Check:

- Whether `spring-data-couchbase` and `spring-data-commons` belong to the same release train/BOM.
- Whether Querydsl core and APT versions match across all required classpaths.
- Whether `com.querydsl` and `io.github.openfeign.querydsl` are mixed or produce duplicate classes.
- Whether Couchbase documentation's requirement for `querydsl-apt` at runtime is satisfied.
- Whether a reactive interface was mistakenly combined with Couchbase's blocking executor.

Never fix this by blindly adding multiple jar versions onto the classpath; that only makes failures more erratic.

### 10.3. Build Succeeds Yet SQL++ Results Are Wrong

The issue may lie **outside Querydsl**:

- Documents were written with an older `@Field` alias and have not been migrated.
- The query lacks an index, or the index does not cover `MISSING` fields as expected.
- Documents reside in a different bucket/scope/collection than the repository queries.
- Tenant predicates or type discriminators are mismatched.
- Query values are passed with the wrong JSON type (numbers sent as strings, inconsistent timestamps).
- Pagination lacks total ordering, or data mutates between requests.

This is why integration tests against real Couchbase are indispensable—compiling `Q...` alone is never enough.

## 11. Decision Framework for Choosing the Right Tool

Do not choose Querydsl solely because Q-types exist. Pick the tool matching your **verified API scope**:

| Need | Preferred Tool to Evaluate First | Acceptance Criteria |
| --- | --- | --- |
| Many optional scalar predicates, sorting/paging | Querydsl + `QuerydslPredicateExecutor` | Aligned dependencies, Q-types generate cleanly, mapping and integration tests PASS |
| Simple dynamic queries in Spring Data without APT | `CouchbaseTemplate` + `Query`/`QueryCriteria` | Generated query has correct grouping and field mapping |
| Queries with multiple `OR` branches and tenant scoping | Querydsl or `QueryCriteria`; SQL++ if needed | Verified parentheses and strict tenant isolation |
| `ANY` on object arrays, `UNNEST`, JOINs, or custom aggregations | Parameterized SQL++ | Tested semantics, index coverage, and latency |
| Lookup by document key | KV API or `repository.findById` | No Query Service or secondary index overhead |
| Reactive streams | Native reactive APIs supported by Couchbase | Never force a blocking executor onto a reactive pipeline |
| Read immediately after write | Query with appropriate scan consistency or KV | Meets defined SLAs and consistency guarantees |

**Decision rule:** Choose Querydsl when type-safety clearly pays off **and** your current version's support matrix has been verified. Otherwise, a well-parameterized, well-tested, properly indexed `CouchbaseTemplate` or SQL++ query can be simpler and more transparent.

## 12. Upgrade Acceptance Checklist

Before upgrading Spring Boot, Spring Data Couchbase, or Querydsl:

1. **Record before/after versions** from the resolved dependency graph rather than guessing from starter names.
2. **Pin the BOM/release train** or unify Spring Data version management.
3. **Check Querydsl groupId and APT/core** across compile, processor, and runtime classpaths.
4. **Read version-matched reference/Javadoc**, never assuming the "latest" page reflects your system.
5. **Clean build to regenerate Q-types**; verify no stale generated sources remain.
6. **Start the repository context** with `QuerydslPredicateExecutor`.
7. **Run multi-tenant fixtures** covering predicates, `AND`/`OR`, `IN`, sort/page/count, and `@Field` mappings.
8. **Inspect SQL++ and `EXPLAIN`** with real indexes, and measure key query latencies.
9. **Verify read-after-write, TTL, CAS, and transactions** per business requirements; Querydsl does not replace these mechanisms.
10. **Record `PASS/FAIL/NOT_VERIFIED`** per capability; claim support only where backed by evidence.

A library upgrade can alter the boundary between APT and runtime without touching service code. Therefore, **build and repository smoke tests** belong in CI whenever Querydsl is a critical dependency.

## 13. Practice Exercises

**Exercise 1 — Identifying evidence.** A project generates `QOrderDocument`, yet `OrderRepository extends QuerydslPredicateExecutor<OrderDocument>` causes Spring context startup to fail. Identify which verification layer passed, which failed, and the first three places to inspect.

**Hint:** Code generation passed; runtime/repository failed. Check the runtime dependency graph, `querydsl-apt` presence per Couchbase docs, and the `spring-data-couchbase`/`spring-data-commons` versions.

**Exercise 2 — Dependency conflict.** In Gradle, `querydsl-core` comes from `com.querydsl` while `querydsl-apt` comes from the OpenFeign fork. Explain why compiling `import com.querydsl.core.types.Predicate` does not prove compatibility, and explain how to verify it.

**Hint:** Different Maven groupIds can share identical Java package names. Inspect compile/processor/runtime graphs, unify on one artifact family, and re-run builds and repository tests.

**Exercise 3 — Distinguishing reactive support.** You find `ReactiveQuerydslPredicateExecutor<T>` in Spring Data Commons. Why can't you conclude that `ReactiveCouchbaseRepository` automatically supports this interface?

**Hint:** Commons defines shared contracts; Couchbase module implementations must be verified separately via versioned reference/Javadoc and integration tests.

**Exercise 4 — Filling the support matrix.** Using your project's versions, fill out the template in Section 8 and mark `PASS`, `FAIL`, or `NOT_VERIFIED` for `eq`, `in`, `count`, `Pageable`, `@Field`, nested objects, array predicates, and reactive execution.

**Exercise 5 — Real-world scenario.** An order search API requires matching tenant, status in a set, and at least one line item matching both SKU and minimum quantity. Choose between Querydsl and parameterized SQL++, and explain how to verify same-element semantics (`ANY ... SATISFIES`) and index usage.

## 14. Summary and References

**Querydsl support is never determined by library name alone.** You must pin the resolved Spring Data Couchbase, Spring Data Commons, and Querydsl versions, configure the right annotation processor, generate fresh Q-types, start the repository cleanly, and verify SQL++ execution against real data. Scalar predicates, pagination, and counting are straightforward starting points to verify; specialized or reactive queries require dedicated evidence. This layered verification approach keeps dependency upgrades safe while preserving Querydsl's compile-time type safety.

Official references for version-by-version verification:

- [Spring Data Couchbase 5.5 — Couchbase repositories / QueryDSL Configuration](https://docs.spring.io/spring-data/couchbase/reference/5.5/couchbase/repository.html).
- [Spring Data Couchbase 6.0 — Couchbase repositories / QueryDSL Configuration](https://docs.spring.io/spring-data/couchbase/reference/6.0/couchbase/repository.html).
- [Spring Data Couchbase 6.2 — Couchbase repositories / QueryDSL Configuration](https://docs.spring.io/spring-data/couchbase/reference/6.2/couchbase/repository.html).
- [Spring Data Couchbase — `QuerydslCouchbasePredicateExecutor` Javadoc](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/repository/support/QuerydslCouchbasePredicateExecutor.html).
- [Spring Data Couchbase — `CouchbaseAnnotationProcessor` Javadoc](https://docs.spring.io/spring-data/couchbase/reference/api/java/org/springframework/data/couchbase/repository/support/CouchbaseAnnotationProcessor.html).
- [Spring Data Commons — Querydsl extension and OpenFeign fork note](https://docs.spring.io/spring-data/couchbase/reference/repositories/core-extensions.html).
- [Spring Data Commons — `ReactiveQuerydslPredicateExecutor` Javadoc](https://docs.spring.io/spring-data/couchbase/reference/data-commons/api/java/org/springframework/data/querydsl/ReactiveQuerydslPredicateExecutor.html).
- [Spring Data Commons — Dependency Management and Spring Boot](https://docs.spring.io/spring-data/couchbase/reference/data-commons/dependencies.html).
- [Couchbase SQL++ — Indexes](https://docs.couchbase.com/server/current/indexes/indexing-overview.html).
