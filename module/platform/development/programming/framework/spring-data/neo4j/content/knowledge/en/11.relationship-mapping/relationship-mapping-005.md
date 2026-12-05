# Choosing the owning side responsible for updates in a bidirectional model

In Neo4j, a relationship is directed and connects two nodes. At the Java layer, Spring Data Neo4j (SDN) can map the same relationship from both the source node and the target node. Bidirectional mapping makes navigation convenient, but it also raises a question: when adding or removing a relationship, which part of the application is responsible for persisting that change?

You need to distinguish between the relationship direction in the graph, the mapping direction via `@Relationship`, and the update responsibility in business logic. The mapping direction tells SDN how to read or write the relationship relative to the entity. Update responsibility should be clearly defined in the domain/service layer so all operations follow one consistent rule.

## 1. Relationship direction does not automatically determine business ownership

Suppose a system manages student course enrollments. The graph has an `ENROLLED_IN` relationship from `Student` to `Course`:

~~~text
(Student)-[:ENROLLED_IN]->(Course)
~~~

In SDN, `direction = OUTGOING` on `Student` describes the relationship going from student to course. On the `Course` side, the same relationship can be viewed with `INCOMING` direction. Both perspectives represent the same relationship in Neo4j; there is no need to create an additional reverse relationship.

`@Relationship(direction = OUTGOING)` and `@Relationship(direction = INCOMING)` describe how the relationship is mapped relative to the current node. They are not an authorization mechanism or an ownership declaration like `mappedBy` in JPA. Therefore, the application must define which entity or use case acts as the focal point for performing changes.

A maintainable convention is to choose one aggregate root or service to coordinate creating and deleting the relationship. Other features can query the graph in the reverse direction without rewriting the same relationship themselves.

## 2. Modeling both sides of the same relationship

Example mapping the relationship from the `Student` side:

~~~java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

import java.util.HashSet;
import java.util.Set;

@Node("Student")
public class Student {
    @Id
    private String id;

    private String name;

    @Relationship(type = "ENROLLED_IN", direction = Relationship.Direction.OUTGOING)
    private Set<Course> courses = new HashSet<>();

    // Constructors, getters, and setters omitted.
}
~~~

On the `Course` side, you can map the same relationship in the incoming direction:

~~~java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

import java.util.HashSet;
import java.util.Set;

@Node("Course")
public class Course {
    @Id
    private String id;

    private String title;

    @Relationship(type = "ENROLLED_IN", direction = Relationship.Direction.INCOMING)
    private Set<Student> students = new HashSet<>();

    // Constructors, getters, and setters omitted.
}
~~~

With these two declarations, `Student.courses` and `Course.students` are two views of the `ENROLLED_IN` relationship. When reading a student, the application can navigate to the courses; when reading a course, the application can navigate to the students.

However, having two Java properties does not mean the two collections automatically stay synchronized in memory whenever one side changes. If the application holds both `Student` and `Course`, adding a course to `student.getCourses()` does not automatically add the student to `course.getStudents()`. For both in-memory objects to reflect the same state, domain code must update both references or reload the data after writing.

## 3. Choosing one side as the write owner in the business layer

In the enrollment example, you can choose `Student` as the focal point responsible for changing the relationship. All enrollment or unenrollment operations go through `EnrollmentService`. The `Course` side primarily serves queries for the student list.

This rule should be reflected in the service API: the caller sends `studentId` and `courseId`; the service checks enrollment conditions and then performs a single write operation. Callers do not modify `Course.students` across multiple different places.

Example updating the relationship with Cypher through a repository:

~~~java
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface StudentRepository extends Neo4jRepository<Student, String> {

    @Query("""
        MATCH (student:Student {id: $studentId})
        MATCH (course:Course {id: $courseId})
        MERGE (student)-[:ENROLLED_IN]->(course)
        """)
    void enroll(@Param("studentId") String studentId,
                @Param("courseId") String courseId);

    @Query("""
        MATCH (student:Student {id: $studentId})
              -[enrollment:ENROLLED_IN]->
              (course:Course {id: $courseId})
        DELETE enrollment
        """)
    void unenroll(@Param("studentId") String studentId,
                  @Param("courseId") String courseId);
}
~~~

`MERGE` finds or creates the relationship pattern between that pair of nodes, so sequential calls with the same pattern reuse the existing relationship. The two `MATCH` clauses require both the student and the course to exist; if either node does not exist, the query does not create a relationship. For strict uniqueness requirements under concurrent load, design appropriate concurrency controls; do not treat `MERGE` alone as a uniqueness guarantee in every scenario.

The service is where business rules and transactions live:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class EnrollmentService {
    private final StudentRepository studentRepository;

    public EnrollmentService(StudentRepository studentRepository) {
        this.studentRepository = studentRepository;
    }

    @Transactional
    public void enroll(String studentId, String courseId) {
        // Enrollment conditions can be checked before writing.
        studentRepository.enroll(studentId, courseId);
    }

    @Transactional
    public void unenroll(String studentId, String courseId) {
        studentRepository.unenroll(studentId, courseId);
    }
}
~~~

In a real system, the service can validate course status, capacity limits, registration deadlines, or student eligibility. Validation and write operations must reside in an appropriate transaction to preserve consistency. If multiple concurrent requests register for the last available seat, design an explicit concurrency control mechanism for the capacity check; a relationship `MERGE` does not enforce that business limit by itself.

## 4. Querying from the opposite side without writing from that side

Even though `Student` is the write owner, the application can still find students for a course using Cypher:

~~~cypher
MATCH (course:Course {id: $courseId})<-[:ENROLLED_IN]-(student:Student)
RETURN student.id AS id, student.name AS name
ORDER BY name
~~~

The repository on the `Course` side can provide this read capability:

~~~java
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

import java.util.List;

public interface StudentSummary {
    String getId();
    String getName();
}

public interface CourseRepository extends Neo4jRepository<Course, String> {

    @Query("""
        MATCH (course:Course {id: $courseId})<-[:ENROLLED_IN]-(student:Student)
        RETURN student.id AS id, student.name AS name
        ORDER BY name
        """)
    List<StudentSummary> findStudents(@Param("courseId") String courseId);
}
~~~

The query traverses against the stored relationship direction to find students. It does not need to create another relationship from `Course` to `Student`, nor does it need to call `save(course)` just to update the student list.

If you need the enrollment count, use aggregation instead of loading full entities:

~~~cypher
MATCH (course:Course {id: $courseId})
OPTIONAL MATCH (course)<-[:ENROLLED_IN]-(student:Student)
RETURN course.id AS courseId, count(DISTINCT student) AS enrollmentCount
~~~

Dedicated projection-based reads keep the API contract clear and prevent unintended write operations.

## 5. Synchronizing both sides in memory

If the domain holds both entities and needs to manipulate the object graph before saving, provide clearly named business methods to update both sides:

~~~java
public void addCourse(Course course) {
    courses.add(course);
    course.addStudentReference(this);
}

public void addStudentReference(Student student) {
    students.add(student);
}
~~~

This example only illustrates in-memory object synchronization. It does not replace the write-owner convention and does not mean SDN automatically knows which collection is the source of truth when the two sides differ. Clearly define which object is saved as the aggregate root and avoid calling `save` from both sides for the same change unless the impact of each save is explicitly designed.

If both objects do not need to exist in the same object graph, a simpler approach is to map the collection only on the write owner side and use Cypher queries to read the reverse direction. This is often easier to control for large relationships or cyclic references.

## 6. Risks of saving from the non-owning side

An SDN entity can contain `@Relationship` fields that the mapper uses to synchronize the graph when saving. If an application reads an entity with partially loaded relationships, modifies a simple property, and saves it again, you must understand the graph shape passed into the save operation and the behavior of the SDN version in use.

Risks when multiple places write to the same relationship include:

- Two services may apply different rules to the same relationship.
- A collection containing only partial data may be mistaken for the entire relationship state to be saved.
- An object in memory may hold an outdated inverse collection after another transaction modifies the graph.
- Saving both entities at different times can make debugging harder because it is unclear which operation was the last source of change.

To reduce these risks:

1. Designate one service or aggregate root responsible for writing the relationship.
2. Use projections/DTOs for read-only screens or reverse-direction queries.
3. Do not use an entity with an incompletely loaded relationship collection as input to a full-graph save operation.
4. After a write operation, reload data if the latest object graph is needed on both sides.
5. Use transactions for validation and update steps that require atomicity.

## 7. Relationships with their own properties

If the relationship carries data such as enrollment date, status, or enrollment source, use relationship properties. For example:

~~~java
import java.time.LocalDate;

import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class Enrollment {
    @RelationshipId
    private Long id;

    private LocalDate enrolledAt;

    private String status;

    @TargetNode
    private Course course;
}
~~~

The `Student` side can map a `Set<Enrollment>` collection in the `OUTGOING` direction:

~~~java
@Relationship(type = "ENROLLED_IN", direction = Relationship.Direction.OUTGOING)
private Set<Enrollment> enrollments = new HashSet<>();
~~~

Then the service responsible for updating the relationship must also manage enrollment properties such as status and enrollment date. If `Course` also maps the relationship in the incoming direction, clearly define how relationship properties are read and updated from that side to prevent two conflicting in-memory representations.

When a relationship has its own properties, do not simply delete and recreate the relationship if the business requires preserving history or relationship identity. Explicitly decide whether the operation updates the current relationship state, ends an enrollment, or creates a new enrollment under a historical model.

## 8. Choosing a strategy by relationship type

| Scenario | Suitable strategy |
| --- | --- |
| Simple relationship, one use case primarily writes from one side | One `@Relationship` collection as the main write path |
| Frequent queries needed from the opposite side | Write reverse-direction Cypher or add an inverse mapping with a read-only convention |
| Both sides must be manipulated within the same domain operation | One coordinating service, synchronize objects in memory, and save following the chosen convention |
| Relationship has business properties | `@RelationshipProperties` and a single point managing relationship state |
| Large relationship or frequently paginated collection | Query dedicated projections, avoid loading the entire collection into the entity |

## 9. Self-check exercises

1. In the graph `(Student)-[:ENROLLED_IN]->(Course)`, what do `OUTGOING` on `Student` and `INCOMING` on `Course` describe?
2. Why does the `@Relationship` direction not automatically determine which service owns business update rights?
3. Choosing `Student` as the write owner: describe the flow for enrolling in and unenrolling from a course.
4. Write a Cypher query to find all students for a `courseId` without creating a reverse relationship.
5. Why does modifying `Student.courses` not automatically update `Course.students` in two objects currently in memory?
6. When a relationship has `status` and `enrolledAt`, what additional responsibilities should be added to the service managing the relationship?

Upon completing this lesson, you should be able to establish a clear write owner for a relationship, understand how SDN maps the same relationship from both directions, and know how to query the reverse direction without creating multiple places responsible for updates. This keeps the relationship model consistent, testable, and maintainable.
