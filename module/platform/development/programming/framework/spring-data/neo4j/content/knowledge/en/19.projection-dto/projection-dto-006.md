# Relationship Properties and Data Type Limitations in Projections

In Neo4j, business data does not reside solely on nodes. A relationship can also carry its own properties such as role, status, score, enrollment date, or quantity. When using Spring Data Neo4j, these properties are typically mapped using `@RelationshipProperties` and `@TargetNode`. If an API only needs a subset of data, a projection or DTO can return exactly what is required without exposing the entire entity graph.

However, projections have their own mapping rules. Interface projections must point to properties present in the domain model; DTO projections can receive additional values from custom queries, provided aliases and data types are compatible. Certain structures like `Map` are not supported in Spring Data Neo4j's DTO additional-property mechanism. Understanding these limits helps you choose the right result shape and avoid errors when mapping relationship properties.

## 1. Modeling properties on relationships

Suppose a training system manages students and courses. A student enrolls in multiple courses; each enrollment has its own status, score, and enrollment date:

```text
(Student)-[ENROLLED_IN {
    status: 'COMPLETED',
    score: 8.5,
    enrolledOn: date('2026-09-01')
}]->(Course)
```

`status`, `score`, and `enrolledOn` describe the enrollment relationship between a student and a course. They are not general attributes of `Student` or `Course`: the same student can earn different scores across different courses.

Spring Data Neo4j uses `@RelationshipProperties` to map the class representing the relationship and `@TargetNode` to identify the target node:

```java
@RelationshipProperties
public class Enrollment {

    @TargetNode
    private Course course;

    private String status;
    private Double score;
    private LocalDate enrolledOn;
}
```

The source entity holds a collection of relationship objects:

```java
@Node("Student")
public class Student {

    @Id
    private String studentId;

    private String name;

    @Relationship(type = "ENROLLED_IN", direction = Relationship.Direction.OUTGOING)
    private List<Enrollment> enrollments = new ArrayList<>();
}
```

`Course` is a separate node entity:

```java
@Node("Course")
public class Course {

    @Id
    private String courseCode;

    private String title;
}
```

When reading `Student`, the `enrollments` collection contains `Enrollment` objects. Each object holds both the relationship properties (`status`, `score`, `enrolledOn`) and a reference to the target node via `course`.

## 2. Multi-level interface projections for relationship properties

An interface projection is a proxy backed by the domain entity. Regular accessors must correspond to properties in the domain model. For relationship properties, Spring Data Neo4j treats the class annotated with `@RelationshipProperties` as an entity at the intermediate level of a multi-level projection.

You can define a projection matching the exact `Student → Enrollment → Course` structure:

```java
public interface StudentEnrollmentView {

    String getStudentId();
    String getName();
    List<EnrollmentView> getEnrollments();

    interface EnrollmentView {
        String getStatus();
        Double getScore();
        LocalDate getEnrolledOn();
        CourseView getCourse();
    }

    interface CourseView {
        String getCourseCode();
        String getTitle();
    }
}
```

The repository can return the projection instead of the full entity:

```java
public interface StudentRepository extends Neo4jRepository<Student, String> {

    Optional<StudentEnrollmentView> findProjectedByStudentId(String studentId);
}
```

The projection path matches the domain model:

| Projection accessor | Domain property | Data source |
|---|---|---|
| `getStudentId()` | `Student.studentId` | Property on `Student` node |
| `getEnrollments()` | `Student.enrollments` | `ENROLLED_IN` relationship collection |
| `getStatus()` | `Enrollment.status` | Property on relationship |
| `getScore()` | `Enrollment.score` | Property on relationship |
| `getCourse()` | `Enrollment.course` | Target node of relationship |
| `getTitle()` | `Course.title` | Property on `Course` node |

Multi-level projections limit the fields read at each level. If a screen only needs status, score, and course title, there is no need to expand other relationships on `Course`.

### Notes on projection boundaries

Accessor names must follow the properties of their corresponding class. For instance, `EnrollmentView.getScore()` maps `Enrollment.score`, not `Student.score`. If you declare a getter at the wrong level, the framework cannot infer that it belongs to a nested relationship underneath.

Nested projections are also bounded by the entity they represent. `RelationshipProperties` is part of that entity chain, so an intermediate projection is needed for the relationship if you want to access properties on the edge as well as the target node.

## 3. DTO projections for flat results from custom Cypher

When an API needs a flat data row—such as one row per enrollment—a DTO is often easier to use than a nested projection.

Example DTO as a Java record:

```java
public record EnrollmentRow(
    String studentId,
    String studentName,
    String courseCode,
    String courseTitle,
    String enrollmentStatus,
    Double score,
    LocalDate enrolledOn
) {}
```

A custom query returns node and relationship properties as columns with matching aliases:

```java
public interface StudentRepository extends Neo4jRepository<Student, String> {

    @Query("""
        MATCH (s:Student)-[e:ENROLLED_IN]->(c:Course)
        WHERE s.studentId = $studentId
        RETURN s.studentId AS studentId,
               s.name AS studentName,
               c.courseCode AS courseCode,
               c.title AS courseTitle,
               e.status AS enrollmentStatus,
               e.score AS score,
               e.enrolledOn AS enrolledOn
        ORDER BY c.courseCode
        """)
    List<EnrollmentRow> findEnrollmentRows(
        @Param("studentId") String studentId
    );
}
```

In the query, `e` is the `ENROLLED_IN` relationship variable. Thus `e.status`, `e.score`, and `e.enrolledOn` read data from the edge. Aliases such as `enrollmentStatus` and `score` must match the record component names exactly. Each result row is converted into an `EnrollmentRow`.

DTOs fit well when the returned data has a custom API or reporting shape. A DTO does not need to mirror the domain entity, and custom queries can supply values computed in Cypher.

## 4. DTOs can receive additional properties from query results

Unlike regular interface projections, DTO projections in Spring Data Neo4j are more flexible when used with custom queries. The framework first maps properties of the domain type. For additional properties in the DTO, SDN looks up corresponding values in the result record.

For example, suppose you also need the student's total course count and average score:

```java
public record StudentEnrollmentStats(
    String studentId,
    Long enrollmentCount,
    Double averageScore
) {}
```

```java
@Query("""
    MATCH (s:Student {studentId: $studentId})
    OPTIONAL MATCH (s)-[e:ENROLLED_IN]->(:Course)
    RETURN s.studentId AS studentId,
           count(e) AS enrollmentCount,
           avg(e.score) AS averageScore
    """)
Optional<StudentEnrollmentStats> findEnrollmentStats(
    @Param("studentId") String studentId
);
```

`enrollmentCount` and `averageScore` are not properties stored directly on the `Student` node; they are aggregated values from the custom query. The aliases in the result record must match the `enrollmentCount` and `averageScore` component names.

When the student exists but has no enrollments yet, `OPTIONAL MATCH` preserves the student row: `count(e)` is `0`, while `avg(e.score)` is `null`. When the student does not exist, there is no result row and `Optional` is empty. Therefore, `Long` and `Double` in the DTO are appropriate wrapper types for nullable cases; avoid primitive `double` if a column can lack a value.

## 5. Data type limitations in DTO projections

For additional properties returned by a custom query into a DTO, Spring Data Neo4j requires the data types to belong to mappable groups:

- **Simple types:** simple types recognized by SDN in `Neo4jSimpleTypes`, which can be converted from Neo4j values.
- **Known persistent entities:** entity types recognized by Spring Data Neo4j in mapping metadata.
- **Collections of supported types:** collections containing compatible simple types or persistent entities can be used.
- **Map:** not supported as an additional property of a DTO under this projection mechanism.

Additional property names must match column names in the record exactly. If the DTO declares `averageScore`, the query must return `AS averageScore`; an alias `avgScore` is not automatically treated as the same name.

| Result shape | Suitable mapping approach |
|---|---|
| `String`, `Long`, `Double`, supported temporal types | Scalar component in a DTO or matching projection getter |
| Known node entity | DTO property of the entity type or nested projection following the model |
| Collection of supported scalars/entities | Collection with explicit generic type |
| Arbitrary map such as `Map<String, Object>` | Do not use as an additional DTO projection property; consider `Neo4jClient` and manual mapping |
| Multi-level nested structure | Multi-level interface projection or DTO with supported persistent entity structure |

Do not declare `Object` or `Map<String, Object>` expecting SDN to infer an arbitrary dynamic structure. If results have varying shapes or need to retain arbitrary keys, read the records with `Neo4jClient` and convert them according to the API contract.

## 6. Limitations of interface projections

Regular interface projections are proxies over domain entities. Getters must resolve to properties of the corresponding entity. For example, if `Student` has no `averageScore` property, adding `Double getAverageScore()` to the interface will not make SDN compute the average enrollment score automatically.

For aggregated data or new columns generated in custom Cypher, a DTO projection or `Neo4jClient` is more appropriate. Distinguish carefully:

| Need | Choice |
|---|---|
| Read a subset of existing node properties | Interface projection |
| Read relationship properties present in entity mapping | Interface projection nested through the `@RelationshipProperties` class |
| Read a subset of linked target nodes | Nested interface projection |
| Add aggregated columns absent from the entity | DTO projection with `@Query` |
| Map maps or custom result types | `Neo4jClient` with a manual mapper |

## 7. Handling null and corresponding Java types

Properties on relationships may not exist. For instance, a new enrollment may not have a score yet, so `e.score` is null. The projection should reflect this possibility:

```java
public interface EnrollmentView {
    String getStatus();
    Double getScore();
    LocalDate getEnrolledOn();
}
```

`Double` and `LocalDate` are reference types capable of representing null. Using `double` cannot naturally represent null and can lead to conversion errors or default values with incorrect business meaning.

When using `Neo4jClient` for manual mapping, check for null before calling conversion methods:

```java
Double score = record.get("score").isNull()
    ? null
    : record.get("score").asDouble();
```

For aggregated results:

- `count(e)` returns a 64-bit integer count, typically mapped to `Long`.
- `avg(e.score)` returns a floating-point average and can be null when there are no valid values.
- `collect(e.status)` returns a collection of non-null values; declare a compatible collection type and element type.

Do not replace null with `0` if the business logic needs to distinguish "no score yet" from "score of 0". If a default value is desired, express it explicitly in Cypher with `coalesce()` or in the service according to business rules.

## 8. Aliases as a contract between Cypher and DTOs

For DTO projections, aliases are part of the mapping contract. For example:

```cypher
MATCH (s:Student)-[e:ENROLLED_IN]->(c:Course)
RETURN s.studentId AS studentId,
       e.status AS enrollmentStatus,
       e.score AS score
```

must correspond to the DTO:

```java
public record EnrollmentSummary(
    String studentId,
    String enrollmentStatus,
    Double score
) {}
```

If you rename the `enrollmentStatus` alias to `status` without changing the DTO, the framework has no basis to guess that the two names are synonymous. Likewise, returned data types must align with component types. Inspect column aliases and types whenever encountering mapping errors.

## 9. Projections are a read shape, not implicitly a full entity

Projections reduce the amount of data transferred from Neo4j and restrict the constructed object graph. However, a projection does not necessarily contain all data of an aggregate. If you use a projection as a blueprint to write via `Neo4jTemplate`, only the properties and relationships declared in the projection are updated.

For example, a projection loads only two out of five relationships of a node. If that projection is later used to save as though it were the full state, relationships absent from the projection may be removed from the persisted state. Spring Data Neo4j documentation advises loading at least all data to be retained to avoid data loss, especially for relationships.

Therefore:

- Use read projections for APIs and reports when only a subset of data is needed.
- Do not turn an interface projection into a writable entity without first supplying all data that must be preserved.
- When saving with a projection blueprint, explicitly define which fields and relationships may be updated.
- For business update operations, consider loading the full aggregate along the required write boundary before saving.

## 10. Using Neo4jClient when flexible result types are needed

When a custom query returns a structure that does not fit DTO projection limits, `Neo4jClient` lets you read each record and map manually. For example, returning a result map to build a dynamic report:

```java
var rows = neo4jClient.query("""
    MATCH (s:Student)-[e:ENROLLED_IN]->(c:Course)
    WHERE s.studentId = $studentId
    RETURN s.studentId AS studentId,
           c.courseCode AS courseCode,
           e.status AS status,
           e.score AS score
    ORDER BY c.courseCode
    """)
    .bind(studentId).to("studentId")
    .fetch()
    .all();
```

Here, results are read as maps keyed by column aliases rather than asking a DTO projection to automatically map an extra `Map` property. For applications with a fixed response schema, DTOs remain easier to type-check; use maps only when the structure genuinely requires flexibility.

If custom conversion handling is needed, use `fetchAs(...).mappedBy(...)` to read each `Record`, check for nulls, convert types, and construct the DTO using application logic.

For regular DTO classes, provide a constructor that Spring Data can use to identify input properties. If the class has multiple constructors, mark the desired constructor with `@PersistenceCreator`. Java records are often convenient because their canonical constructor directly matches the record components.

## 11. Testing projections with relationship properties

Integration tests should verify data on the source node, the relationship, and the target node. A good test scenario:

1. Create one `Student` and two `Course` nodes.
2. Create two `ENROLLED_IN` relationships with different statuses, scores, and enrollment dates.
3. Read using the interface projection and verify the `enrollments` collection contains both elements.
4. Verify each element has the correct `status`, `score`, `enrolledOn`, and `course` projection.
5. Read using the custom query DTO and verify aliases, row ordering, numeric types, and date types.
6. Create an enrollment without a score yet to confirm `score` is null without error.
7. Test both a non-existent student and an existing student with no enrollments.
8. Test a DTO projection with a mismatched alias or incompatible type to catch mapping errors during development.

Tests should run against an isolated Neo4j instance. Do not only assert element counts; verify every property belongs to the right relationship so the `score` of one enrollment is never confused with another.

## 12. Common mistakes

| Symptom | Possible cause | Resolution |
|---|---|---|
| Projection cannot read score on relationship | Getter declared at the `Student` level instead of the intermediate `Enrollment` projection | Create a nested projection for the `@RelationshipProperties` class. |
| Nested projection cannot read target node | Accessor name does not match the `@TargetNode` property | Declare a getter matching the target node property, e.g., `getCourse()`. |
| New DTO field is always null | Custom query is missing an alias or the alias does not match the DTO name exactly | Set `AS` to match the DTO component/property name. |
| DTO projection reports unsupported type | Additional property uses `Map` or a type outside SDN's supported group | Use simple types, compatible persistent entities/collections, or map manually with `Neo4jClient`. |
| Error when mapping a null score | Using primitive `double` or invoking conversion without a null check | Use `Double` and handle null explicitly. |
| Collection result is missing relationships | Query does not return enough data for mapping or pattern matches only partially | Check Cypher, relationship variables, and returned data. |
| Saving a projection loses relationships | Using a partial projection as a blueprint to write the full aggregate | Load all data to preserve or explicitly restrict what may be written. |

## 13. Projection selection workflow

1. Decide whether the result should follow the domain structure or a flat report row.
2. If reading the entity graph, map relationships with `@RelationshipProperties` and create nested interface projections per level.
3. If computed columns or new aliases are needed, use a DTO projection with a custom `@Query`.
4. Verify each alias matches the getter or DTO component name exactly.
5. Choose Java types matching Neo4j types; use wrappers for nullable values.
6. Avoid `Map` in additional DTO projection properties; use `Neo4jClient` if map-shaped results are needed.
7. Verify row counts, empty collections, nulls, repeated relationships, and missing data.
8. If the projection is used for writing, ensure all properties and relationships to retain are loaded.

## 14. Key takeaways

With Spring Data Neo4j, properties on a relationship are mapped to a `@RelationshipProperties` class. Multi-level interface projections can traverse the source entity, the relationship properties class, and the target node using accessors matching each level's properties.

DTO projections fit flat results or aggregated values from custom Cypher queries. Additional properties in a DTO must match aliases exactly and use supported simple types, persistent entities, or collections; `Map` is not supported in this mechanism. When flexible results are required, use `Neo4jClient` to map records manually. Always check nulls, data types, and row counts, and remember that a partial read projection is not automatically complete enough to rewrite the entire aggregate.

## References

- [Spring Data Neo4j – Projections](https://docs.spring.io/spring-data/neo4j/reference/projections/sdn-projections.html)
- [Spring Data Commons – Projections](https://docs.spring.io/spring-data/neo4j/reference/repositories/projections.html)
