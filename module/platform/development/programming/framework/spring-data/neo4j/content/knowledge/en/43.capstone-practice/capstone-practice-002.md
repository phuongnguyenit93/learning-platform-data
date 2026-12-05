# Designing Entities, IDs, and Relationship Properties

In a course management application, `Student` and `Course` are two entities with their own identities. A student enrolling in a course is an event connecting those two entities. The enrollment event also has its own data such as attempt number, enrollment timestamp, status, and final score. This data describes the **relationship between the student and the course**, so it can be stored directly on the relationship in Neo4j.

This lab designs a complete Spring Data Neo4j (SDN) model at the domain level: node entities, ID strategy, optimistic locking, and relationship properties. We will use `@Node`, `@Id`, `@Version`, `@Relationship`, `@RelationshipProperties`, `@RelationshipId`, and `@TargetNode`, then connect the entities through repositories and transactional services.

## 1. Problem Statement and Business Requirements

Build the data slice for a training system with the following requirements:

- A student can enroll in multiple courses.
- A course can have multiple students.
- A student can retake the same course across different attempts.
- Each enrollment stores `attemptNo`, `enrolledAt`, `status`, and `finalScore`.
- A student can be loaded along with their enrollments and corresponding courses.
- An enrollment's status or score can be updated without changing the identity of either endpoint node.
- Node IDs are stable and can be used in APIs or integrations with other systems.

We need to distinguish three categories of data:

| Data | Example | Where stored in the graph |
|---|---|---|
| Student identity | `studentId`, `fullName`, `email` | Property of `Student` node |
| Course identity | `courseCode`, `title`, `credits` | Property of `Course` node |
| Details of an enrollment | `attemptNo`, `enrolledAt`, `status`, `finalScore` | Property of `ENROLLED_IN` relationship |

If `status` or `finalScore` were placed on the `Student` node, we would not know which enrollment the value belongs to. That is the sign that the data belongs on the relationship.

## 2. Sketching the Graph Before Writing Java

The model needs to represent a student node, a course node, and a relationship with properties in between:

```text
(:Student)
    |
    | ENROLLED_IN {
    |   attemptNo,
    |   enrolledAt,
    |   status,
    |   finalScore
    | }
    v
(:Course)
```

Sample data:

```cypher
(:Student {
    studentId: 'STU-1001',
    fullName: 'Nguyen An',
    email: 'an@example.test'
})
  -[:ENROLLED_IN {
      attemptNo: 1,
      enrolledAt: datetime('2026-09-01T08:00:00Z'),
      status: 'COMPLETED',
      finalScore: 8.5
    }]->
(:Course {
    courseCode: 'NEO4J-101',
    title: 'Graph Data Fundamentals',
    credits: 3
})
```

The relationship is directed from `Student` to `Course`. We declare only this navigation direction in the `Student` entity; there is no need to add a reverse collection in `Course` if use cases can look up students via dedicated queries. A unidirectional design keeps mapping clear and avoids over-expanding the graph.

## 3. Deciding Which Concepts Are Node Entities vs. Relationships

`Student` and `Course` are node entities because they have independent identities, exist standalone, and are queried independently. `Enrollment` in this model is a relationship properties class because it describes a single link between exactly one student and one course.

Ask yourself:

- Does the data have standalone meaning outside the two endpoints?
- Does it need to be searched, authorized, or referenced from multiple places by its own ID?
- Does it need additional relationships, such as an approver, invoice, or certificate?
- Does it have its own complex lifecycle and business states?

If `Enrollment` only describes an enrollment instance between `Student` and `Course`, relationship properties are appropriate. If later on an enrollment gains an independent lifecycle, multiple related nodes, or needs its own business key, consider modeling `Enrollment` as a node:

```text
(:Student)-[:HAS_ENROLLMENT]->(:Enrollment)-[:FOR_COURSE]->(:Course)
```

Do not choose relationship properties merely because it requires less code. Choose based on semantics and how the system needs to query, update, and protect data.

## 4. Choosing a Node ID Strategy

SDN uses `@Id` to specify the property or identifier used as the Java entity's identity. There are three common options:

| Strategy | Declaration | When appropriate |
|---|---|---|
| Pre-assigned business ID | `@Id private String studentId;` | Stable code exists from the domain or source system |
| SDN-generated UUID | `@Id @GeneratedValue(UUIDStringGenerator.class) private String id;` | Want a stable surrogate ID that can be generated across multiple app instances |
| Neo4j internal ID | `@Id @GeneratedValue private Long id;` | Technical ID used only within database scope |

Do not use mutable names or emails as primary IDs if they are not truly immutable and unique. Neo4j internal IDs are suitable for technical identification, but should not be exposed as long-lived public identifiers because internal IDs are not application business keys.

In this capstone, we use `String` business IDs: `studentId` and `courseCode`. This allows APIs and integration payloads to use stable, human-readable codes.

## 5. Why Do Pre-Assigned IDs Need @Version?

When the application assigns IDs before calling SDN, the framework cannot rely solely on whether the ID is `null` to tell whether an object is new or already exists. With business IDs, `@Version` helps SDN detect new state and supports optimistic locking.

Declare a `Long` version field:

```java
@Version
private Long version;
```

For a new entity, the initial version is `null`; SDN manages the value after saving and automatically increments it on subsequent updates. Do not assign or increment the version manually in services. The `Long` wrapper type can represent an unversioned state, whereas primitive `long` always defaults to `0`.

`@Version` does not replace uniqueness constraints. `@Version` detects stale-data updates; uniqueness constraints protect the database from creating two nodes with the same business ID.

## 6. Declaring the Student Node

Create `Student.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Student")
public class Student {

    @Id
    private String studentId;

    @Version
    private Long version;

    private String fullName;
    private String email;

    @Relationship(type = "ENROLLED_IN", direction = Relationship.Direction.OUTGOING)
    private List<Enrollment> enrollments = new ArrayList<>();

    protected Student() {
    }

    public Student(String studentId, String fullName, String email) {
        this.studentId = studentId;
        this.fullName = fullName;
        this.email = email;
    }

    public String getStudentId() {
        return studentId;
    }

    public String getFullName() {
        return fullName;
    }

    public String getEmail() {
        return email;
    }

    public Long getVersion() {
        return version;
    }

    public List<Enrollment> getEnrollments() {
        return List.copyOf(enrollments);
    }

    public void enroll(Course course, int attemptNo, java.time.ZonedDateTime enrolledAt) {
        if (attemptNo < 1) {
            throw new IllegalArgumentException("attemptNo must be greater than or equal to 1");
        }
        enrollments.add(new Enrollment(course, attemptNo, enrolledAt));
    }

    public Optional<Enrollment> findAttempt(String courseCode, int attemptNo) {
        return enrollments.stream()
            .filter(enrollment -> enrollment.getCourse().getCourseCode().equals(courseCode))
            .filter(enrollment -> enrollment.getAttemptNo() == attemptNo)
            .findFirst();
    }
}
```

Key points to note:

- `@Node("Student")` maps the class to nodes labeled `Student`.
- `@Id` marks `studentId` as the identity used by SDN for the entity.
- `@Version` supports new-entity detection and concurrent update control.
- `@Relationship` specifies type `ENROLLED_IN` and direction `OUTGOING`.
- `List<Enrollment>` allows a student to have multiple enrollments, including multiple attempts for the same course.
- The no-arg constructor is `protected` for mapping; the other constructor serves domain creation.

## 7. Declaring the Course Node

Create `Course.java`:

```java
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Course")
public class Course {

    @Id
    private String courseCode;

    @Version
    private Long version;

    private String title;
    private int credits;

    protected Course() {
    }

    public Course(String courseCode, String title, int credits) {
        this.courseCode = courseCode;
        this.title = title;
        this.credits = credits;
    }

    public String getCourseCode() {
        return courseCode;
    }

    public String getTitle() {
        return title;
    }

    public int getCredits() {
        return credits;
    }

    public Long getVersion() {
        return version;
    }
}
```

`Course` does not declare a reverse `students` or `enrollments` collection. When we need to list students in a course, we can use a repository query or dedicated Cypher. That keeps each aggregate's navigation direction clear.

## 8. Declaring the Enrollment Relationship Properties

Neo4j allows relationships to hold properties. SDN uses `@RelationshipProperties` to map this construct. Create `Enrollment.java`:

```java
import java.time.ZonedDateTime;

import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class Enrollment {

    @RelationshipId
    private Long id;

    @TargetNode
    private Course course;

    private int attemptNo;
    private ZonedDateTime enrolledAt;
    private String status;
    private Double finalScore;

    protected Enrollment() {
    }

    public Enrollment(Course course, int attemptNo, ZonedDateTime enrolledAt) {
        this.course = course;
        this.attemptNo = attemptNo;
        this.enrolledAt = enrolledAt;
        this.status = "ACTIVE";
    }

    public Course getCourse() {
        return course;
    }

    public int getAttemptNo() {
        return attemptNo;
    }

    public ZonedDateTime getEnrolledAt() {
        return enrolledAt;
    }

    public String getStatus() {
        return status;
    }

    public Double getFinalScore() {
        return finalScore;
    }

    public void complete(double score) {
        if (score < 0.0 || score > 10.0) {
            throw new IllegalArgumentException("Score must be between 0 and 10");
        }
        this.finalScore = score;
        this.status = "COMPLETED";
    }
}
```

`Enrollment` does not have `@Node`; it is not a node entity. `@TargetNode` designates the node at the target end of the relationship from `Student`'s perspective. `@RelationshipId` stores the internal identity of the relationship so SDN can recognize the existing relationship when synchronizing the graph. This field is not a business enrollment code and should not be exposed in APIs.

A relationship properties class requires one `@TargetNode` field to identify the opposite-end node and a relationship ID field per SDN convention. Do not assign `id` manually; SDN manages that value.

## 9. Assembling the Three Classes into a Domain Model

After creating the three files, the model has the following structure:

```text
Student.java
  @Node("Student")
  @Id studentId
  @Version version
  List<Enrollment> enrollments
       |
       | @Relationship("ENROLLED_IN")
       v
Enrollment.java
  @RelationshipProperties
  @RelationshipId id
  @TargetNode Course course
  attemptNo
  enrolledAt
  status
  finalScore
       |
       | target node
       v
Course.java
  @Node("Course")
  @Id courseCode
  @Version version
```

This is a many-to-many relationship: a student can have multiple enrollments; a course can be taken by multiple students. Neo4j stores each enrollment as a separate relationship.

## 10. Distinguishing Node IDs and Relationship IDs

This model contains three distinct types of identifiers:

| Field | Target | Role | Business ID? |
|---|---|---|---|
| `Student.studentId` | Student node | Student's business ID | Yes |
| `Course.courseCode` | Course node | Course's business code | Yes |
| `Enrollment.id` | ENROLLED_IN relationship | Internal ID for SDN to recognize the relationship | No |

Do not confuse `@RelationshipId` with a node's `@Id`. The relationship ID does not replace `attemptNo`; `attemptNo` is business data distinguishing retake attempts.

If the API needs a stable enrollment code for clients to reference, or if an enrollment has an independent lifecycle, consider turning enrollment into a node entity with its own `enrollmentId`. Do not use internal relationship IDs as public identifiers.

## 11. Creating Uniqueness Constraints for Business IDs

`@Id` defines identity in SDN mapping, but does not automatically create uniqueness constraints in the database. For Neo4j to protect business IDs against all write clients, create constraints:

```cypher
CREATE CONSTRAINT student_id_unique IF NOT EXISTS
FOR (s:Student)
REQUIRE s.studentId IS UNIQUE;

CREATE CONSTRAINT course_code_unique IF NOT EXISTS
FOR (c:Course)
REQUIRE c.courseCode IS UNIQUE;
```

Constraints guarantee that no two `Student` nodes share the same `studentId` and no two `Course` nodes share the same `courseCode`. These constraints should be managed via migrations or schema deployment rather than waiting for the application to save the first entity.

If email also must be unique, you can add a constraint on `Student.email`. Do not create a uniqueness constraint on `fullName` because multiple students can share the same name.

## 12. Creating Repositories for Both Node Entities

Create `StudentRepository.java`:

```java
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface StudentRepository extends Neo4jRepository<Student, String> {

    Optional<Student> findByEmail(String email);
}
```

Create `CourseRepository.java`:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface CourseRepository extends Neo4jRepository<Course, String> {
}
```

There is no need to create a separate repository for `Enrollment` because it is a relationship properties class, not a node aggregate. Enrollment operations are performed through the `Student` aggregate in this model.

## 13. Writing the Course Enrollment Service

The service needs to load both endpoint nodes, create the relationship properties, and save the aggregate. Wrap the entire operation in a transaction so reads and writes share a consistent boundary.

```java
import java.time.ZoneOffset;
import java.time.ZonedDateTime;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class EnrollmentService {

    private final StudentRepository studentRepository;
    private final CourseRepository courseRepository;

    public EnrollmentService(
            StudentRepository studentRepository,
            CourseRepository courseRepository) {
        this.studentRepository = studentRepository;
        this.courseRepository = courseRepository;
    }

    @Transactional
    public Student enroll(String studentId, String courseCode, int attemptNo) {
        Student student = studentRepository.findById(studentId)
            .orElseThrow(() -> new StudentNotFoundException(studentId));

        Course course = courseRepository.findById(courseCode)
            .orElseThrow(() -> new CourseNotFoundException(courseCode));

        student.enroll(course, attemptNo, ZonedDateTime.now(ZoneOffset.UTC));

        return studentRepository.save(student);
    }
}
```

`StudentNotFoundException` and `CourseNotFoundException` are application-defined business exceptions. `ZonedDateTime` stores a timezone-aware timestamp; using UTC keeps timestamps consistent across application instances.

In this model, `attemptNo` distinguishes enrollment attempts. A production service should enforce attempt rules—for example, the next attempt must be greater than the latest attempt. That rule belongs in the domain service or aggregate, not in the UI.

## 14. Updating Status and Score on the Relationship

One benefit of relationship properties is updating relationship data without turning it into a node. For example, completing a specific attempt:

```java
@Transactional
public Student completeAttempt(
        String studentId,
        String courseCode,
        int attemptNo,
        double finalScore) {

    Student student = studentRepository.findById(studentId)
        .orElseThrow(() -> new StudentNotFoundException(studentId));

    Enrollment enrollment = student.findAttempt(courseCode, attemptNo)
        .orElseThrow(() -> new EnrollmentNotFoundException(studentId, courseCode, attemptNo));

    enrollment.complete(finalScore);
    return studentRepository.save(student);
}
```

This method is added to `EnrollmentService`. It updates `status` and `finalScore` on the exact relationship matched by course and attempt number, then saves the `Student` aggregate.

When the relationship has `@RelationshipId`, SDN can recognize the existing relationship and update it instead of treating every relationship as new. Do not instantiate a new `Enrollment` object when the goal is to update an existing attempt.

## 15. Querying the Graph with Cypher to Verify Mapping

After enrolling, use Cypher to inspect both nodes and relationship properties:

```cypher
MATCH (s:Student {studentId: $studentId})
      -[e:ENROLLED_IN]->
      (c:Course)
RETURN s.studentId AS studentId,
       s.fullName AS studentName,
       c.courseCode AS courseCode,
       c.title AS courseTitle,
       e.attemptNo AS attemptNo,
       e.enrolledAt AS enrolledAt,
       e.status AS status,
       e.finalScore AS finalScore
ORDER BY e.attemptNo;
```

The query clearly shows where each piece of data resides:

- `s.*` are properties on the `Student` node.
- `c.*` are properties on the `Course` node.
- `e.*` are properties on the `ENROLLED_IN` relationship.

If `finalScore` is not yet set, its value can be `null`. There is no need to create an extra helper node just to store a property describing an enrollment.

## 16. Comparing SDN Mapping with Raw Cypher

SDN annotations describe a Java structure corresponding to the graph:

| Java | Neo4j |
|---|---|
| `@Node("Student")` | `Student` label |
| `@Id studentId` | Node identity property `studentId` |
| `@Version version` | SDN-managed version property |
| `@Relationship(type = "ENROLLED_IN")` | `ENROLLED_IN` relationship type |
| `@RelationshipProperties` | Class mapping relationship properties |
| `@TargetNode Course course` | `Course` node at the opposite end |
| `@RelationshipId Long id` | Internal relationship identity used in mapping |

SDN generates and maps Cypher based on metadata. When using repositories or `Neo4jTemplate`, you do not need to write Cypher manually for basic CRUD. Custom Cypher is useful when you need traversals, aggregations, or custom read models; in those cases, return all nodes and relationships required by the mapper.

## 17. Rules of Thumb for Designing Relationship Properties

**Put properties in the right place.** `enrolledAt`, `attemptNo`, `status`, and `finalScore` describe an enrollment event, so they belong on the relationship. `fullName` belongs on Student; `title` belongs on Course.

**Choose direction clearly.** `Student -> Course` is the declared direction. If you need a list of students in a course, query in reverse via a repository/Cypher rather than adding bidirectional mapping by default.

**Use collections intentionally.** `List<Enrollment>` represents enrollments ordered logically via `attemptNo`; do not rely on collection ordering to represent attempt numbers.

**Keep relationship IDs internal.** `@RelationshipId` helps SDN manage relationship identity. Business identifiers like `attemptNo` remain dedicated properties.

**Do not cram independent lifecycles into a relationship.** When Enrollment needs multiple other relationships, references from multiple aggregates, or its own public ID, convert it into a node.

## 18. Testing Node and Relationship Property Mapping

You can use `@DataNeo4jTest` to verify mapping against a test Neo4j database configured in the project:

```java
import java.time.ZoneOffset;
import java.time.ZonedDateTime;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.data.neo4j.DataNeo4jTest;

import static org.assertj.core.api.Assertions.assertThat;

@DataNeo4jTest
class EnrollmentMappingTest {

    @Autowired
    StudentRepository studentRepository;

    @Autowired
    CourseRepository courseRepository;

    @Test
    void mapsRelationshipPropertiesBetweenStudentAndCourse() {
        Course course = courseRepository.save(
            new Course("NEO4J-101", "Graph Data Fundamentals", 3)
        );

        Student student = new Student(
            "STU-1001", "Nguyen An", "an@example.test"
        );
        student.enroll(
            course,
            1,
            ZonedDateTime.of(2026, 9, 1, 8, 0, 0, 0, ZoneOffset.UTC)
        );

        studentRepository.save(student);

        Student loaded = studentRepository.findById("STU-1001").orElseThrow();
        Enrollment enrollment = loaded.getEnrollments().get(0);

        assertThat(enrollment.getCourse().getCourseCode()).isEqualTo("NEO4J-101");
        assertThat(enrollment.getAttemptNo()).isEqualTo(1);
        assertThat(enrollment.getStatus()).isEqualTo("ACTIVE");
        assertThat(enrollment.getEnrolledAt()).isEqualTo(
            ZonedDateTime.of(2026, 9, 1, 8, 0, 0, 0, ZoneOffset.UTC)
        );
        assertThat(enrollment.getFinalScore()).isNull();
    }
}
```

The test uses `get(0)` after creating exactly one enrollment. A Neo4j database matching the application's test configuration is required; relationship property mapping cannot be verified using mock repositories alone.

`@DataNeo4jTest` typically runs inside a test transaction and rolls back afterward. Assertions in the test confirm SDN wrote and read the relationship within that transaction; if you need to verify data persisted after an actual commit, use a test without a test-managed transaction or explicitly commit/end the test transaction.

## 19. Additional Cases to Test

1. Save a Student with no enrollments and verify the loaded collection is empty.
2. Save a Student with multiple distinct Courses.
3. Save two enrollments for the same Course with different `attemptNo` values.
4. Read back and verify `status`, `enrolledAt`, and `attemptNo` reside on the relationship.
5. Update the score of one enrollment and verify the other enrollment remains unchanged.
6. Verify `studentId` and `courseCode` cannot be duplicated thanks to database constraints.
7. Concurrently update the same Student and verify optimistic locking works.
8. Verify a reverse query from Course finds the expected Students even though the entity does not declare a bidirectional relationship.
9. Verify internal `Enrollment.id` is never exposed in API responses.
10. Evaluate behavior when converting Enrollment into a node if business needs introduce an independent lifecycle.

## 20. Common Pitfalls

| Symptom | Possible cause | Fix |
|---|---|---|
| SDN does not recognize Enrollment as relationship properties | Missing `@RelationshipProperties` | Annotate the class with the annotation from the correct SDN package. |
| Opposite-end node of the relationship is unknown | Missing or misconfigured `@TargetNode` | Declare exactly one target node field in the relationship properties class. |
| Relationship is rewritten as new or loses properties | Missing relationship ID mapping | Declare a `Long` field with `@RelationshipId` and let SDN manage it. |
| Putting `@Node` on Enrollment when properties belong on the edge | Confusing relationship properties with node entities | Use `@RelationshipProperties` for data belonging to the relationship. |
| `@Id` exists but database still contains duplicate IDs | Missing uniqueness constraint | Create constraints on the label and ID property. |
| Entity uses assigned IDs but new/existing state is misdetected | Missing `@Version` | Add a `Long` field with `@Version` and do not mutate it manually. |
| Relationship is not read as expected | Wrong type or direction | Check type, `OUTGOING`/`INCOMING`, and the actual direction in the graph. |
| Graph is loaded too broadly | Unnecessary bidirectional mapping | Keep one navigation direction or use projections/bounded queries. |
| Cannot update a single specific enrollment | Matching only by Student and Course, ignoring attempt | Use a business property such as `attemptNo` to identify the enrollment. |
| Need to reference Enrollment from multiple aggregates | Relationship properties lack standalone business identity | Consider promoting Enrollment to a node entity. |

## 21. Workflow for Designing Entities, IDs, and Relationship Properties

1. Write down business requirements and identify entities that exist independently.
2. Choose node labels for each entity, such as `Student` and `Course`.
3. Choose a stable ID for each node; avoid mutable fields as business IDs.
4. If using assigned IDs, add `@Version Long` so SDN detects new entities and supports optimistic locking.
5. Identify data describing the link; turn it into relationship properties.
6. Declare the relationship class with `@RelationshipProperties`, one `@TargetNode`, and `@RelationshipId`.
7. Declare the relationship on the owning aggregate with explicit type and direction.
8. Create repositories for node aggregates, not for relationship properties classes.
9. Create uniqueness constraints for business IDs at the Neo4j level.
10. Write transactional services to load both endpoints, create/update relationship properties, and save the aggregate.
11. Inspect the graph with Cypher to verify properties sit on the right nodes or relationships.
12. Write integration tests for create, read, update, multiple relationships, and concurrency.
13. Re-evaluate the model if a relationship begins acquiring its own lifecycle, identity, or separate relationships.

## 22. Key Takeaways

`@Node` maps a Java entity to a Neo4j node; `@Id` defines node identity; `@Version` supports new-entity detection and optimistic locking when using pre-assigned IDs. Business IDs should be stable, and uniqueness constraints must be created separately in the database to enforce uniqueness.

When data describes a link between two nodes, use `@RelationshipProperties` together with `@TargetNode` to represent the target node and the relationship's properties. `@RelationshipId` is an internal identifier for mapping, not a business ID. Choose explicit types and directions, avoiding bidirectional mapping when unnecessary. If a relationship has an independent lifecycle or identity, promote it to a node entity. Combining a sound domain model, constraints, repositories, transactions, and integration tests creates a graph foundation that is easy to understand, safe to update, and aligned with business requirements.

## References

- [Spring Data Neo4j – Metadata-based Mapping](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/metadata-based-mapping.html)
- [Spring Data Neo4j – Handling and provisioning of unique IDs](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/mapping-ids.html)
- [Spring Data Neo4j – RelationshipProperties API](https://docs.spring.io/spring-data/neo4j/docs/current/api/org/springframework/data/neo4j/core/schema/RelationshipProperties.html)
- [Spring Data Neo4j – RelationshipId API](https://docs.spring.io/spring-data/neo4j/docs/current/api/org/springframework/data/neo4j/core/schema/RelationshipId.html)
- [Neo4j Cypher Manual – Constraints](https://neo4j.com/docs/cypher-manual/current/schema/constraints/)
