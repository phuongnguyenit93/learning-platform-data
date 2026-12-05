# Querying Across Multiple Relationships and Filtering on Relationship Properties

A Cypher query often needs to traverse multiple relationships to find the right business data. For example, to find students enrolled in a course offered during a specific term, an application needs to traverse from `Student` through `ENROLLED_IN` to `Course`, and then through `OFFERED_BY` to `Department`. Query conditions may live on nodes, such as department code, as well as on relationships, such as enrollment status, score, term, or campus.

When writing custom Cypher in Spring Data Neo4j, assign variables to each relationship, filter the right properties on each edge, and return an appropriate result structure. This lesson shows how to model, write multi-hop queries, pass parameters, and map results into projections.

## 1. A Graph Model with Relationship Properties

Suppose an academic system has three node labels:

- `Student`: students, with `studentId` and `name`.
- `Course`: courses, with `courseCode` and `title`.
- `Department`: owning departments, with `departmentCode` and `name`.

Two relationship types connect the nodes:

```text
(Student)-[ENROLLED_IN]->(Course)-[OFFERED_BY]->(Department)
```

Each relationship carries its own data:

| Relationship | Property | Meaning |
|---|---|---|
| `ENROLLED_IN` | `status` | Enrollment status of the student in the course |
| `ENROLLED_IN` | `score` | Student's score in the course |
| `ENROLLED_IN` | `enrolledOn` | Enrollment date |
| `OFFERED_BY` | `term` | Term in which the course is offered |
| `OFFERED_BY` | `campus` | Campus where the course is held |

Placing `status` and `score` on `ENROLLED_IN` makes sense because these values belong to the relationship between a student and a course. A student can have different statuses or scores in different courses. Similarly, `term` and `campus` describe a department's course offering rather than fixed properties of the `Course` node.

## 2. Mapping Relationship Properties in Spring Data Neo4j

Spring Data Neo4j uses `@RelationshipProperties` to map properties residing on a relationship and `@TargetNode` to indicate the target node of that relationship.

Example `Enrollment` class:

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

The `Student` entity holds a collection of enrollments:

```java
@Node("Student")
public class Student {
    @Id
    private String studentId;

    private String name;

    @Relationship(type = "ENROLLED_IN", direction = Relationship.Direction.OUTGOING)
    private Set<Enrollment> enrollments = new HashSet<>();
}
```

Similarly, modeling course offerings:

```java
@RelationshipProperties
public class Offering {
    @TargetNode
    private Department department;

    private String term;
    private String campus;
}

@Node("Course")
public class Course {
    @Id
    private String courseCode;

    private String title;

    @Relationship(type = "OFFERED_BY", direction = Relationship.Direction.OUTGOING)
    private Set<Offering> offerings = new HashSet<>();
}
```

`Department` is a node entity with identifier `departmentCode` and property `name`. The snippets above focus on mapping structure; a real application needs constructors, getters, validation, and appropriate domain methods.

When a relationship has properties, the collection holds `Enrollment` or `Offering` objects rather than only target nodes. This lets the application read both the related node and the data attached to the edge.

## 3. MATCH Across Multiple Relationships

To match students, courses, and departments, write a pattern chaining consecutive nodes and relationships:

```cypher
MATCH (s:Student)-[e:ENROLLED_IN]->(c:Course)-[o:OFFERED_BY]->(d:Department)
RETURN s, e, c, o, d
```

In the pattern:

- `s` is the `Student` node.
- `e` is the `ENROLLED_IN` relationship connecting the student to the course.
- `c` is the `Course` node.
- `o` is the `OFFERED_BY` relationship connecting the course to the department.
- `d` is the `Department` node.

Each relationship variable (`e`, `o`) allows access to the properties of that specific relationship. If you omit the variable, such as `-[:ENROLLED_IN]->`, the query still traverses the edge, but cannot directly reference the edge's properties in subsequent expressions.

Arrow direction must match the graph model. If data was created in the opposite direction, the pattern above will not find a path. You can reverse the pattern direction when needed:

```cypher
MATCH (d:Department)<-[o:OFFERED_BY]-(c:Course)<-[e:ENROLLED_IN]-(s:Student)
RETURN s, e, c, o, d
```

These two patterns represent the exact same relationship directions in the graph, differing only in left-to-right ordering.

## 4. Filtering on Properties of Each Relationship

After assigning variables to relationships, you can use `WHERE` to filter properties on each edge. For example, finding students with an active enrollment, a score meeting a threshold, and a course offered in a specific term by a department:

```cypher
MATCH (s:Student)-[e:ENROLLED_IN]->(c:Course)-[o:OFFERED_BY]->(d:Department)
WHERE e.status = $status
  AND e.score >= $minScore
  AND o.term = $term
  AND d.departmentCode = $departmentCode
RETURN s, e, c, o, d
```

The conditions apply as follows:

1. `e.status = $status` filters enrollment status on the `ENROLLED_IN` relationship.
2. `e.score >= $minScore` filters the score on that same enrollment relationship.
3. `o.term = $term` filters the course offering on the `OFFERED_BY` relationship.
4. `d.departmentCode = $departmentCode` filters the department node.

Crucially, `e.score` and `o.term` belong to two different relationships. Do not mistake them for properties of `Student`, `Course`, or `Department`.

You can combine conditions using `OR`, but use parentheses to preserve the intended meaning:

```cypher
MATCH (s:Student)-[e:ENROLLED_IN]->(c:Course)-[o:OFFERED_BY]->(d:Department)
WHERE e.status = $status
  AND (e.score >= $minScore OR e.status = 'EXEMPT')
  AND o.term = $term
RETURN s, c, d, e.score AS score, o.campus AS campus
```

Here, enrollment status must match `$status`, while either the score meets the threshold or the status is exempt. The term condition still applies to the `OFFERED_BY` relationship.

## 5. Writing the Custom Query in a Repository

In Spring Data Neo4j, `@Query` lets you declare Cypher directly on a repository. When the result consists of selected fields across multiple nodes and relationships, an interface projection returns exactly the data needed without building the entire entity graph.

Define the projection:

```java
public interface EnrollmentPathView {
    String getStudentId();
    String getStudentName();
    String getCourseCode();
    String getCourseTitle();
    String getEnrollmentStatus();
    Double getScore();
    String getTerm();
    String getCampus();
    String getDepartmentCode();
    String getDepartmentName();
}
```

Repository using Cypher and named parameters:

```java
public interface StudentRepository extends Neo4jRepository<Student, String> {

    @Query("""
        MATCH (s:Student)-[e:ENROLLED_IN]->(c:Course)-[o:OFFERED_BY]->(d:Department)
        WHERE e.status = $status
          AND e.score >= $minScore
          AND o.term = $term
          AND d.departmentCode = $departmentCode
        RETURN s.studentId AS studentId,
               s.name AS studentName,
               c.courseCode AS courseCode,
               c.title AS courseTitle,
               e.status AS enrollmentStatus,
               e.score AS score,
               o.term AS term,
               o.campus AS campus,
               d.departmentCode AS departmentCode,
               d.name AS departmentName
        ORDER BY e.score DESC, s.studentId ASC
        """)
    List<EnrollmentPathView> searchEnrollmentPaths(
        @Param("status") String status,
        @Param("minScore") Double minScore,
        @Param("term") String term,
        @Param("departmentCode") String departmentCode
    );
}
```

Aliases in `RETURN` must match the property names exposed by the projection. For example, `s.studentId AS studentId` maps to `getStudentId()`, and `e.score AS score` maps to `getScore()`.

Each result row represents one matching `Student → Course → Department` path. If a student enrolls in multiple courses within the same department and term, that student can appear in multiple rows. That is the right result if the report needs each individual enrollment; if one row per student is needed, use aggregation or `DISTINCT` over the desired fields.

## 6. Passing Parameters Safely and with the Right Types

Input values should be passed using named parameters such as `$status`, `$minScore`, `$term`, and `$departmentCode`. In the repository, use `@Param` to bind Java parameters to Cypher placeholders.

Do not concatenate input strings into the query string:

```java
// Avoid: input data is concatenated directly into Cypher
String cypher = "MATCH (s:Student) WHERE s.name = '" + studentName + "' RETURN s";
```

Use parameters instead:

```cypher
MATCH (s:Student)
WHERE s.name = $studentName
RETURN s
```

Parameters protect input values from being interpreted as part of Cypher syntax and allow query reuse. Java types should also match property types: `Double` for floating-point scores, `LocalDate` for dates, `String` for codes or statuses.

Regular parameters substitute values in expressions, not arbitrary label names, relationship types, or property names. If pattern structure must vary, design controlled queries and only pick from pre-approved structures.

## 7. Filtering Across Multiple Relationships in One Path

When a query traverses multiple edges, each relationship can have independent conditions. For instance, selecting students enrolled after a given date in courses offered at a main campus:

```cypher
MATCH (s:Student)-[e:ENROLLED_IN]->(c:Course)-[o:OFFERED_BY]->(d:Department)
WHERE e.enrolledOn >= date($fromDate)
  AND e.status IN ['ACTIVE', 'COMPLETED']
  AND o.campus = $campus
  AND d.departmentCode = $departmentCode
RETURN s.name AS studentName,
       c.title AS courseTitle,
       e.enrolledOn AS enrolledOn,
       e.status AS enrollmentStatus,
       o.campus AS campus
ORDER BY e.enrolledOn DESC
```

`e.enrolledOn` and `e.status` both belong to the enrollment relationship. `o.campus` belongs to the course offering relationship. `d.departmentCode` belongs to the department node. Clearly distinguishing the owner of each property is critical to avoid filtering the wrong data.

If an `OR` condition spans properties across two edges, group them explicitly:

```cypher
WHERE (e.score >= $minScore AND e.status = 'ACTIVE')
   OR (o.campus = $preferredCampus AND e.status = 'EXEMPT')
```

Do not omit parentheses when both branches contain multiple conditions. Otherwise, operator precedence can cause the query to return more paths than intended.

## 8. OPTIONAL MATCH When a Relationship May Not Exist

`MATCH` requires the entire pattern to exist. If a course does not yet have an `OFFERED_BY` relationship, a `MATCH` spanning both relationships excludes that course from the results.

If you want to keep the student and course even when offering details are missing, use `OPTIONAL MATCH`:

```cypher
MATCH (s:Student)-[e:ENROLLED_IN]->(c:Course)
WHERE e.status = $status
OPTIONAL MATCH (c)-[o:OFFERED_BY]->(d:Department)
WHERE o.term = $term
RETURN s.studentId AS studentId,
       c.courseCode AS courseCode,
       o.term AS term,
       d.departmentCode AS departmentCode
```

The `WHERE` clause immediately following `OPTIONAL MATCH` belongs to the optional pattern. If there is no relationship matching the term, the row can still be preserved with `o` and `d` as `null`.

Conversely, placing `o.term = $term` in a separate `WHERE` after the optional part completes will filter out rows where `o = null`. When you want to preserve left-hand records, keep the condition scoped to `OPTIONAL MATCH` or use an appropriate conditional expression.

## 9. Aggregating Results Across Multiple Relationships

If a report needs student counts and average scores by department, you can aggregate after filtering the paths:

```cypher
MATCH (s:Student)-[e:ENROLLED_IN]->(c:Course)-[o:OFFERED_BY]->(d:Department)
WHERE e.status = $status
  AND o.term = $term
WITH d, count(DISTINCT s) AS studentCount,
     count(DISTINCT c) AS courseCount,
     avg(e.score) AS averageScore
RETURN d.departmentCode AS departmentCode,
       d.name AS departmentName,
       studentCount,
       courseCount,
       averageScore
ORDER BY averageScore DESC
```

Aggregation expressions are evaluated over the paths remaining after `WHERE`. `count(DISTINCT s)` counts distinct students, `count(DISTINCT c)` counts distinct courses, and `avg(e.score)` computes the mean score across enrollments in the group.

If one student has multiple valid enrollments in the same group, `studentCount` still counts that student once, while `averageScore` averages across each enrollment relationship. Clearly define the denominator and unit of the report before writing aggregations. If you need a per-student average, aggregate scores at the student level first before computing the department-level average.

## 10. Optimizing Multi-Relationship Queries

Multi-hop queries can generate many intermediate paths. To keep costs reasonable:

- **Start from selective nodes:** filter on an appropriate department code, student ID, or course code to reduce the initial node set.
- **Specify clear labels and relationship types:** avoid overly generic patterns such as `(a)-[r]->(b)` when edge types are known by the domain.
- **Use parameters and consistent data types:** avoid repeated casting or string conversions per relationship in frequent queries.
- **Return only required fields:** use projections for reporting results instead of returning full entity graphs.
- **Control cardinality:** multiple relationship branches in a single pattern can multiply row counts. Use `WITH`, `collect(DISTINCT ...)`, or subqueries when aggregating branches separately.
- **Check indexes:** indexes on node properties used as starting points, such as `departmentCode`, `studentId`, or `courseCode`, can make queries more selective. Support for relationship property indexes depends on the Neo4j version and index type; verify with execution plans.
- **Use EXPLAIN and PROFILE:** inspect operators, row counts, and data volume traversed against realistic datasets.

Example creating an index for department code:

```cypher
CREATE INDEX department_code_index IF NOT EXISTS
FOR (d:Department)
ON (d.departmentCode)
```

If queries frequently filter on `e.status` or `o.term`, check relationship property index support on your Neo4j version and confirm the planner uses it. Do not add an index just because a property appears in `WHERE`; indexes also incur storage and write-update overhead.

## 11. Testing Query Results

Integration tests should construct data covering multiple cases to verify every condition on relationships:

1. A student with an `ACTIVE` enrollment, score above the threshold, and a course offered in the matching term and department.
2. A student with a score below the threshold.
3. A student with status `CANCELLED`.
4. A course offered in a different term.
5. A course belonging to a different department.
6. A course without an `OFFERED_BY` relationship to verify `OPTIONAL MATCH` behavior.

For each case, verify both row count and projection field values. Specifically check that `score` comes from `ENROLLED_IN`, while `term` and `campus` come from `OFFERED_BY`.

When testing aggregations, include data where one student takes multiple courses in the same department to verify `count(DISTINCT s)` does not double-count. When computing averages, verify the aggregation unit and handling of `null` scores according to business rules.

## 12. Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| No results even though nodes exist | Relationship direction in pattern does not match the graph | Check edge direction with a simple `MATCH` or reverse the pattern. |
| Filtering the wrong relationship value | Accessing property on a node instead of the relationship variable | Assign a variable to the edge, e.g. `[e:ENROLLED_IN]`, then filter `e.status`. |
| Too many rows returned | A node participates in multiple paths or branches cross-multiply | Define the per-row unit, use `DISTINCT`, `WITH`, or appropriate aggregation. |
| Projection has `null` fields | Alias in `RETURN` does not match getter or property is actually missing | Match aliases with getter names; inspect source data. |
| OPTIONAL MATCH drops left-hand records | Condition on optional relationship placed in a later `WHERE` | Place the condition right after `OPTIONAL MATCH` so it stays scoped to the optional pattern. |
| Query slows down as data grows | Broad pattern, unselective starting point, or high cardinality | Use appropriate indexes, narrow the pattern, and measure with `PROFILE`. |

## 13. Key Takeaways

To query across multiple relationships, assign a variable to each edge and use the right variable when filtering relationship properties. In the example model, `e.status`, `e.score`, and `e.enrolledOn` belong to `ENROLLED_IN`; `o.term` and `o.campus` belong to `OFFERED_BY`. `MATCH` connects nodes along relationship directions, while `WHERE` combines conditions across nodes and individual edges.

In Spring Data Neo4j, use `@RelationshipProperties` and `@TargetNode` to map data on relationships. Use `@Query` with named parameters for clear Cypher, and projections when results only need specific fields. When optional relationships exist, keep conditions scoped properly to `OPTIONAL MATCH`; when aggregating, clearly define the units for counting and averaging. Finally, measure cardinality and execution plans before optimizing indexes or scaling queries.
