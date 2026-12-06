# Evaluating vendor lock-in before adopting provider extensions

Hibernate offers many useful features beyond Jakarta Persistence: extended data types, batch fetching, soft delete, SQL formulas, filters, the Session API, and query options. An extension can substantially reduce boilerplate or solve a real performance issue.

In return, the application begins relying on the contract of a specific provider, a specific version, and sometimes the database as well. That cost does not appear only when wanting to replace Hibernate. It also shows up when upgrading Spring Boot, changing drivers, adding another query path, testing against a different database, or diagnosing hidden mapping behavior.

This lesson uses Spring Data JPA with Hibernate ORM 6.6 as context. The goal is knowing **which benefits justify taking on a dependency**, **where the dependency lives**, and **what evidence is needed before adoption**.

## 1. Vendor lock-in is not a binary yes-or-no label

An application can depend on specifics at multiple layers:

| Layer | Examples | What may have to change |
| --- | --- | --- |
| Standard JPA API | Entity, EntityManager, standard JPQL | Concrete behavior still needs verification on another provider |
| Spring Data | JpaRepository, projections, and repository infrastructure | How repositories are structured |
| Hibernate API/mapping | Session, @BatchSize, @JdbcTypeCode | Annotations, configuration, adapters, tests |
| Database | jsonb, JSON operators, partial indexes, vendor SQL | Schemas, queries, migrations, and operations |
| Driver/runtime | Type binding, batching, generated keys | Configuration, versions, and execution evidence |

Code importing only `jakarta.persistence` can still be database-dependent if it contains native SQL or vendor-specific `columnDefinition`.

Conversely, a Hibernate annotation isolated inside a small persistence region does not automatically make the entire domain equally hard to change.

Identify **dependency type and scope**, rather than merely counting `org.hibernate` imports.

## 2. Start from the problem to be solved

Before adding an extension, write down one concrete sentence:

- Course listings trigger many lazy queries on a critical endpoint.
- Need to store a changing group of preferences without querying every individual attribute.
- Need soft delete with a consistent visibility policy.
- Need a SQL capability or database type that standard mappings do not express conveniently.
- A computed expression in queries is duplicated and needs better organization.

Reasons such as "this annotation is concise," "the provider already has it so let's use it," or "for future-proofing" are insufficient to evaluate benefit.

A measurable requirement should also describe correctness:

```text
Cần trả danh sách đúng quyền và đúng phân trang,
giảm số lượt truy vấn quan hệ trên endpoint X,
giữ hành vi khi có entity chưa được tải,
và có kiểm thử trên database mục tiêu.
```

Do not optimize with an extension before knowing which part of the workload incurs cost.

## 3. Compare against standard or explicit alternatives

| Need | Alternatives to compare first |
| --- | --- |
| Loading needed associations | JPQL fetch join, entity graph, projection |
| Storing custom values | AttributeConverter, embeddable, relational table |
| Set-based queries | JPQL/Criteria or explicit query components |
| Filtering visibility status | Predicate/query policies and repository design |
| Computed read fields | DTO/projection, query, or appropriately managed column |
| Optimizing multiple writes | Transactions, ID generators, JDBC batching |

Standard choices are not always better. They may take more code, lack an essential capability, or carry higher runtime cost.

However, you can only evaluate an extension once you know what you are replacing.

JPA provides AttributeConverter to convert an attribute's representation, yet converters do not automatically supply query semantics over complex structures. Using standard APIs does not automatically give the same capabilities as Hibernate's JSON mapping or custom types. [Jakarta Persistence 3.1](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1.html).

## 4. Several extensions and frequently overlooked cost categories

| Mechanism | Potential benefit | Costs to evaluate |
| --- | --- | --- |
| `@BatchSize` | Reduces some lazy loads | Query counts depend on context/cache and traversal order |
| `@JdbcTypeCode` | Extended type mapping | Provider, dialect, serializer, and column type |
| `@Formula` | Computes read values via SQL | SQL syntax, execution plans, and load timing |
| `@Filter` | Adds runtime conditions | Activation scope, access paths, and behavioral testing |
| `@SoftDelete` | Manages soft-delete indicator | Query/delete semantics, constraints, and restoration ability |
| `Session` API | Accesses Hibernate-only capabilities | API signatures, adapters, and version compatibility |
| Custom SQL/type | Solves specialized cases | Row count, version, callbacks, schema, and upgrades |

This table is a list of questions, not a full configuration guide for each annotation.

An extension affecting visibility or soft deletes needs deeper scrutiny than a local fetch optimization: if behavior is missed on a read path, results can be business-incorrect rather than merely slow.

## 5. Public, Incubating, and Internal APIs carry different risk levels

Before relying on an API, read the Javadoc for your exact version:

- Is it a supported application-facing API?
- Is it marked deprecated or planned for removal?
- Does it have `@Incubating`?
- Does it have `@Internal` or state clearly it is an implementation detail?
- Does it require a minimum dialect or version?

In Hibernate, Internal denotes implementation details with no binary stability guarantee between releases; Incubating indicates an API that may continue evolving. Do not treat these two tiers as equivalent to all public APIs. [Hibernate package API markers](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/package-summary.html).

For example, `@SoftDelete` arrived in Hibernate 6.4 and Hibernate 6.6 Javadoc marks it Incubating. That is information to factor into upgrade decisions and tests, not a rule forbidding its use. [SoftDelete 6.6 API](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/annotations/SoftDelete.html).

Avoid reaching into an implementation class or method via reflection simply because it solves a current case. Upgrade cost is usually higher than using the matching public contract.

## 6. Case study: course preferences as JSON

Suppose each course has a few preferences read and written as a whole group:

```json
{
  "locale": "vi",
  "theme": "light",
  "catalogLabel": "Khóa học mới"
}
```

Illustrative requirements:

- Store String values only.
- Normally read/write the whole preference group.
- No requirement yet to join or aggregate across arbitrary keys.
- Currently running Hibernate and PostgreSQL.
- Want to avoid adding a new column for every small preference.

A Hibernate mapping can meet this need. Yet you must evaluate the Java mapping, serializer, and JSONB schema together.

### Illustrative entity

```java
package com.example.learning;

import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;

@Entity
@Table(name = "course_preferences")
public class CoursePreferencesEntity {

    @Id
    @Column(name = "course_id")
    private Long courseId;

    @Version
    private Long version;

    @JdbcTypeCode(SqlTypes.JSON)
    @Column(
        name = "preferences",
        columnDefinition = "jsonb",
        nullable = false
    )
    private Map<String, String> values =
        new HashMap<>();

    protected CoursePreferencesEntity() {
    }

    public CoursePreferencesEntity(
            Long courseId,
            Map<String, String> values) {

        this.courseId =
            Objects.requireNonNull(courseId);

        replaceValues(values);
    }

    public Long getCourseId() {
        return courseId;
    }

    public Map<String, String> getValues() {
        return Map.copyOf(values);
    }

    public void replaceValues(
            Map<String, String> newValues) {

        this.values = new HashMap<>(
            Map.copyOf(
                Objects.requireNonNull(newValues)
            )
        );
    }
}
```

The example disallows null keys/values; `Map.copyOf` catches such input. That is the contract of the illustrative model, not a rule for every JSON storage design.

`@JdbcTypeCode(SqlTypes.JSON)` instructs Hibernate to use JSON mapping; a supported JSON format mapper/serializer must be on the classpath. Verify the chosen mapper and dialect in practice. [Hibernate ORM 6.6 User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/).

### Related schema

```sql
create table course_preferences (
    course_id bigint primary key,
    version bigint not null,
    preferences jsonb not null
);
```

This is an illustrative PostgreSQL schema. Foreign keys to the courses table, content constraints, and data migrations must be added per the real system.

## 7. Separating each dependency in the JSON case

| Detail | Dependency |
| --- | --- |
| Entity, Id, Version, Column | JPA |
| JdbcTypeCode and SqlTypes.JSON | Hibernate |
| `columnDefinition = jsonb` | PostgreSQL syntax/data type |
| Serializing Map | JSON mapper and runtime configuration |
| Query operators inside JSON | Database SQL if used |
| GIN/expression indexes for JSON | Database indexing mechanism |

Simply deleting Hibernate imports does not turn a JSONB column into a portable column across every provider/database.

Switching JSONB to text may let reads/writes use a different converter, yet query/index semantics also change.

This is why migration cost must be evaluated across multiple layers, not merely the count of annotations to edit.

## 8. Other options for the same requirement

### Key/value pair table

You could store:

```text
course_preference_entries
    course_id
    preference_key
    preference_value
```

Advantages can include expressing queries by key/value relationally using standard mappings. In return, reading/writing the whole group involves multiple rows, constraints, and fetch plans.

### Structured columns or embeddables

Fits when properties are stable with clear business meaning. Can leverage column constraints and dedicated data types.

In return, every structural change may require a migration. If the real model is no longer "free-form options," that can be an advantage rather than a drawback.

### Converter to a text column

You can use a JPA AttributeConverter to turn a value into a text representation. Using a standard annotation removes one provider-specific API dependency, yet still needs a serialization library and data contract.

Do not treat a text converter as fully equivalent to JSONB: inner querying, indexing, validation, and how the database understands the data differ.

### Keeping Hibernate JSON mapping

Can be a sensible choice when data is read/written as a small document, target environments are clear, and the team accepts matching tests/migrations.

Choose by semantics and workload, not by a goal of "zero Hibernate imports at any cost."

## 9. When querying inside JSON, dependency depth changes

Initially the app only reads/writes the entire map. Later a requirement arrives to find all courses with locale vi:

```sql
select course_id
from course_preferences
where preferences ->> 'locale' = 'vi';
```

This is a PostgreSQL-specific query. If optimization is needed, expression indexes or other suitable index types may appear too.

At that point the cost is no longer a single mapping field. Query contracts, migrations, and execution plans now depend on the database's JSON structure.

Re-evaluate decisions when use cases evolve. A choice reasonable at the "store whole document" stage may need a different model if later many queries must filter, join, and aggregate individual attributes.

Do not assume "flexible" data needs no schema: the application still has an implicit schema of keys, types, and payload versions.

## 10. Isolating dependencies behind application contracts

An output that does not expose Hibernate:

```java
package com.example.learning;

import java.util.Map;

public record CoursePreferences(
    Long courseId,
    Map<String, String> values
) {
    public CoursePreferences {
        values = Map.copyOf(values);
    }
}
```

Read contract:

```java
package com.example.learning;

import java.util.Optional;

public interface CoursePreferencesReader {

    Optional<CoursePreferences> findForCourse(
        Long courseId
    );
}
```

A persistence adapter can use CoursePreferencesEntity, JpaRepository, and JSON mapping to implement this contract. Business services receive application data without needing Session or a Hibernate-specific JSON type.

```text
Use case
    |
CoursePreferencesReader
    |
Persistence adapter
    |
JPA repository + Hibernate JSON mapping
    |
PostgreSQL JSONB
```

Benefits of isolation:

- Fewer call sites touching provider-specific APIs.
- When changing mappings, services rarely have to change signatures.
- A focused place to test and document decisions.

However, adapters do not erase schema, data, or transaction-behavior dependencies. They only bound the blast radius of change.

Also do not create an interface layer merely to wrap every CRUD method if no useful boundary exists. Contracts should arise from use-case needs.

## 11. Evaluating initial integration costs

For each extension, document:

| Question | Why it matters |
| --- | --- |
| Minimum Hibernate version needed? | Avoid compiling against APIs absent at runtime |
| Auxiliary libraries needed? | Mappings may depend on serializers or extra modules |
| Schema migrations needed? | Annotations do not guarantee the database matches |
| Configuration at factory/session/query level? | Avoid enabling at the wrong scope |
| Changes transactions/fetching/callbacks? | Correctness can change |
| Do native/bulk write paths share semantics? | ORM extensions do not cover every writer |
| When are errors detected? | May surface only at flush or deserialization |

The benefit of "less code" must be weighed against this new code, configuration, and testing surface.

If using an annotation whose SQL or runtime impact the team cannot explain, narrow the experiment before putting it into critical business paths.

## 12. Evaluating testing costs

Tests must prove the behavior the extension supplies, not merely that the entity instantiates cleanly.

For the JSON case, test:

- Persist, flush, clear, then re-read.
- Unicode and strings with special characters.
- Empty maps.
- Contract for null keys/values.
- Replacing the whole map and re-reading after commit.
- Detecting version conflicts when two transactions update.
- Legacy data missing newer keys.
- Invalid payloads already present in the database.
- Specialized queries/indexes if the app uses them.

Do not compare JSON strings assuming strict key ordering when the contract is an unordered object/map.

Mock repositories do not test JSON binding. A simulated embedded database also does not fully substitute for PostgreSQL JSONB, operators, and planner behavior.

If supporting two providers or two databases is a genuine requirement, run tests across that matrix. If no such requirement exists, focus deep testing on the supported environment rather than building a synthetic matrix that adds no value.

## 13. Evaluating upgrade costs

An extension may still compile after an upgrade while SQL emission, type binding, or fetching behavior changes.

Before a significant upgrade, verify:

- Did APIs/annotations change or become deprecated?
- Did dialects and default column types change?
- Did query translation change?
- Does dirty checking/serialization affect existing data?
- Are there changes to caching, callbacks, or row counts?
- Do integration tests cover real use cases?

Keep ORM, Spring Data, framework, and driver versions inside your project's compatibility matrix. Never upgrade a single provider JAR alone to get a new annotation and assume the entire integration remains supported.

Public APIs still require regression tests. Internal or Incubating APIs typically require closer change monitoring per their published stability status.

Recurring upgrade cost can matter far more than a hypothetical "swap provider" capability that was never a product requirement.

## 14. Evaluating operational costs

An extension can make persistence behavior harder to spot inside services.

Examples:

| Feature | Operational question |
| --- | --- |
| Batch fetching | Why do query counts vary with cache/context state? |
| Formula | Why did SELECT gain extra expressions or expensive subqueries? |
| Filter | Which sessions enabled the condition, and which paths bypass it? |
| Soft delete | Why does a row still exist yet disappear from some queries? |
| JSON mapping | Are deserialization errors due to bad data or mapper/version shifts? |
| Custom SQL | Do row counts, versions, and callbacks obey the contract? |

Maintain visibility into SQL, accurate binds, execution plans, and runtime errors. Never log sensitive data wholesale solely to diagnose mappings.

Visibility-related features must be tested across findById, relationship queries, native SQL, bulk updates, and other writers in scope. Never treat an ORM filter as an entire authorization mechanism.

## 15. Evaluating switching costs

A useful estimate breaks down into parts:

```text
Chi phí chuyển đổi
    = thay API/mapping
    + thay query
    + chuyển schema và dữ liệu
    + kiểm chứng semantics
    + điều phối triển khai
    + vận hành trong thời gian chuyển tiếp
```

This is a thinking framework, not a formula calculating exact hours.

For JSONB:

- Changing annotations may be fast.
- Migrating data to a key/value table can be much larger.
- Updating queries/indexes and checking versions/concurrency takes extra work.
- Other writers or analytics systems may also depend on the old schema.

For a Session-specific optimization wrapped inside a small adapter, switching cost may consist mainly of swapping execution mechanics and re-measuring.

Do not assign the exact same "vendor lock-in" severity to every extension.

## 16. Three generally sound decisions

| Illustrative context | Well-founded decision |
| --- | --- |
| Supporting Hibernate/PostgreSQL only, JSON solves a clear need, integration tests exist | JSON mapping can be accepted with limits documented |
| Must support multiple providers from day one, extension only saves a few lines | Prefer standard or explicit alternatives |
| Extension fixes a measured performance bottleneck inside one persistence component | Can adopt after re-measuring correctness and costs |
| Wanting to use an Internal API via reflection for a tiny helper | Find a public API or redesign |
| Feature alters visibility yet access paths remain untested | Insufficient evidence to broaden usage |
| Not yet sure which query is slow | Measure and profile before adding optimization annotations |

"Can be accepted" does not mean skipping migrations and tests. "Prefer standard" also does not mean building a more complex custom system just to avoid an intentional dependency.

## 17. Writing a concise yet sufficient technical decision record

An illustrative decision record for the JSON case:

```text
Vấn đề:
Tùy chọn khóa học là một map nhỏ, đọc/ghi theo toàn bộ giá trị.

Lựa chọn:
Dùng Hibernate JSON mapping trên PostgreSQL JSONB.

Lợi ích:
Mapping trực tiếp Map<String, String>; tránh bảng entry
khi chưa có nhu cầu query quan hệ theo từng key.

Phạm vi phụ thuộc:
Entity persistence, migration JSONB, JSON mapper,
các query JSON nếu được bổ sung.

Giới hạn:
Không tuyên bố hỗ trợ provider/database khác.
Không dùng JSON để thay các trường nghiệp vụ có invariant rõ.

Bằng chứng:
Integration test round-trip, update, version conflict,
dữ liệu cũ và Unicode trên database mục tiêu.

Phương án chuyển đổi:
Adapter giữ đầu ra ứng dụng; nếu đổi cách lưu,
cần migration dữ liệu và viết lại query liên quan.

Điểm xem xét lại:
Khi query theo key trở nên phổ biến hoặc thêm database mục tiêu.
```

You do not need a lengthy document for every annotation. What needs recording are the rationale, scope, evidence, and conditions triggering reconsideration.

## 18. Signs dependency is spreading

Review the design when:

- Services and controllers begin accepting Session or ORM-internal types.
- Database-specific native SQL is copy-pasted across many places.
- A visibility annotation is interpreted differently across teams.
- Every upgrade forces changes across unrelated use cases.
- Tests run only with mocks because mappings are too hard to reproduce.
- Schemas are edited manually to fit an extension while migrations lag behind.
- Domain models cannot express business rules if annotations are removed.
- Bulk/native paths silently bypass ORM semantics.

The fix is usually re-establishing boundaries, consolidating provider-specific persistence, and adding tests at the right layer—not necessarily ripping out every extension immediately.

## 19. Distinguishing portability from correctness

A standard API can be implemented by providers with different SQL statements. LAZY also carries hint/limit semantics depending on mapping types; locking and pagination rely on database capabilities in many spots.

Therefore, "using JPA only" does not replace integration tests or execution plans. It reduces certain API dependencies without proving identical behavior or performance.

Conversely, a solution using an extension can be completely correct and easy to operate within a supported matrix when isolated, verified, and clearly documented.

Two questions should be answered separately:

```text
Giải pháp có đúng trong môi trường được hỗ trợ không?

Nếu môi trường thay đổi, cần đổi những phần nào và chi phí ra sao?
```

Do not treat portability as the sole metric for persistence quality.

## 20. Pre-adoption evaluation workflow

1. Describe the concrete business or performance problem.
2. Identify standard or explicit alternatives.
3. Read the API docs for the exact version and stability tier.
4. Separate provider, database, driver, and auxiliary library dependencies.
5. Decide where mappings/APIs live to bound scope.
6. Check SQL, transactions, callbacks, and bulk/native paths.
7. Write integration tests for critical semantics.
8. Measure gains if the goal is performance.
9. Record upgrade, data, and operational costs.
10. Decide to adopt, constrain scope, or defer pending more evidence.

## 21. Practice exercises

1. Pick a Hibernate feature under consideration and write down the exact problem it solves.
2. List at least one standard option or explicit implementation alternative.
3. Classify dependencies by API, schema, query, and runtime.
4. For the JSON case, perform round-trip and update tests on PostgreSQL.
5. Add a query filtering by a JSON key, then re-evaluate dependency depth.
6. Design an application output contract that exposes no EntityManager/Session/provider types.
7. Inspect Javadoc for Public, Incubating, Internal, or deprecation markers.
8. Write a short decision record covering benefits, limits, and revisit triggers.

The goal is the ability to take on a dependency intentionally and keep it under control, rather than adding extensions out of convenience or rejecting every extension solely because it sits outside JPA.
