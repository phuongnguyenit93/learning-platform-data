# Experimenting with Saving Fully or Partially Loaded Graphs

## Capstone Objectives

You will build a small experiment with Course and Student to observe how Spring Data Neo4j (SDN) persists an object graph in three scenarios:

1. Load the full aggregate root along with its modeled relationships, modify a relationship, and call save.
2. Load only the root node using custom Cypher, then call a regular save on the incomplete object graph.
3. Load a partial graph, but use saveAs with a projection to strictly limit which properties are allowed to be written.

After this lesson, you will be able to:

- Explain what constitutes a full object graph under SDN mapping.
- Recognize when an object constructed from a custom query may be missing relationships.
- Predict the impact of calling save when a relationship collection has not been hydrated.
- Use Neo4jTemplate.saveAs to perform bounded writes via projections.
- Write custom queries returning one record per root node and aggregating relationships/nodes with collect.
- Design tests proving nodes and relationships remain intact after saving.
- Choose among repository.save, Neo4jTemplate.saveAs, and direct Cypher updates based on the scope of change.

## 1. Problem Statement: Updating a Node Without Losing Relationships

A training system has Course and Student. One course has many students; one student can enroll in many courses.

Example initial graph:

~~~text
(:Course {code: "GRAPH-101", title: "Graph Fundamentals"})
    -[:ENROLLED]->
(:Student {code: "S-001", name: "An"})

(:Course {code: "GRAPH-101"})
    -[:ENROLLED]->
(:Student {code: "S-002", name: "Binh"})
~~~

The application needs to change the course title. There are two common ways to read the data:

- Load the aggregate root using an SDN-generated repository query. Mapping can fetch all relationships declared in the domain model.
- Use custom Cypher that returns only the Course node. The resulting object has node properties, but lacks sufficient data to know all linked students.

If you call a regular save on the second object, SDN receives an in-memory graph without the existing relationships. During persistence, the empty collection can be interpreted as the desired current set of relationships. Relationships absent from the object are at risk of being deleted.

This is a boundary issue between the data read and the data written. An object having all Java fields does not mean the entire related graph was loaded.

## 2. Rules to Verify

In SDN 8.x, `Neo4jOperations.save(entity)` saves the entity along with its related entities. This is appropriate when the object graph contains all the data you intend to synchronize.

Neo4jTemplate also provides `saveAs(entity, Projection.class)`. The projection acts as a blueprint for the write operation: only the properties and relationships defined in the projection are updated.

Two principles to uphold:

- If using regular save, load at least all the data you intend to persist afterward.
- If the object is only partially loaded, restrict what gets written using saveAs/projection or update the exact properties with Cypher.

Never treat an empty collection as a signal for "not loaded." In a standard object model, an empty collection can mean "no elements remain." The application must explicitly track what data was read before deciding how to write.

## 3. Preparing the Domain Model

Use Course as the aggregate root. Course owns the ENROLLED relationship pointing to Student. Student does not declare a reverse Course collection in this example to avoid expanding mapping into a large bidirectional graph.

### 3.1. Course

~~~java
import java.util.LinkedHashSet;
import java.util.Set;

import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Course")
public class Course {

    @Id
    @GeneratedValue
    private Long id;

    private String code;
    private String title;
    private String description;

    @Relationship(
        type = "ENROLLED",
        direction = Relationship.Direction.OUTGOING
    )
    private Set<Student> students = new LinkedHashSet<>();

    protected Course() {
    }

    public Course(String code, String title, String description) {
        this.code = code;
        this.title = title;
        this.description = description;
    }

    public Long getId() {
        return id;
    }

    public String getCode() {
        return code;
    }

    public String getTitle() {
        return title;
    }

    public void setTitle(String title) {
        this.title = title;
    }

    public String getDescription() {
        return description;
    }

    public Set<Student> getStudents() {
        return students;
    }
}
~~~

### 3.2. Student

~~~java
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Student")
public class Student {

    @Id
    @GeneratedValue
    private Long id;

    private String code;
    private String name;

    protected Student() {
    }

    public Student(String code, String name) {
        this.code = code;
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    public String getCode() {
        return code;
    }

    public String getName() {
        return name;
    }
}
~~~

In this example, SDN-generated `id` identifies the entity. The `code` property serves as the business code to look up courses and students in the lab. For domains using a business ID as `@Id` instead of a generated ID, design `@Version` according to SDN's optimistic locking rules.

## 4. Declaring Repositories and Custom Queries

Declare repositories for Course and Student. CourseRepository has both a standard derived finder and a custom query returning only the Course node:

~~~java
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

public interface CourseRepository
        extends Neo4jRepository<Course, Long> {

    Optional<Course> findByCode(String code);

    @Query("""
        MATCH (c:Course {code: $code})
        RETURN c
        """)
    Optional<Course> findRootOnlyByCode(@Param("code") String code);
}
~~~

Repository for Student:

~~~java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface StudentRepository
        extends Neo4jRepository<Student, Long> {
}
~~~

The `findRootOnlyByCode` method returns only node `c`. It intentionally omits ENROLLED relationships and Student nodes. This serves as the input for the partial graph experiment.

In real projects, custom queries can return a partial graph by matching only one branch, limiting relationships, returning only the root node, or using a projection with selected properties. Understand exactly what a query returns before passing the resulting object into a save operation.

## 5. Preparing Test Data

Each experiment must start from a graph in the same initial state: one Course and two Students connected by two ENROLLED relationships.

~~~java
private Course seedCourse() {
    Student an = studentRepository.save(
        new Student("S-001", "An")
    );

    Student binh = studentRepository.save(
        new Student("S-002", "Binh")
    );

    Course course = new Course(
        "GRAPH-101",
        "Graph Fundamentals",
        "Introduction to graph persistence"
    );

    course.getStudents().add(an);
    course.getStudents().add(binh);

    return courseRepository.save(course);
}
~~~

After seeding, verify node and relationship counts with Cypher:

~~~cypher
MATCH (c:Course {code: "GRAPH-101"})
OPTIONAL MATCH (c)-[r:ENROLLED]->(s:Student)
RETURN c.code AS course,
       count(DISTINCT s) AS studentCount,
       count(r) AS enrollmentCount
~~~

Expected result:

| Metric | Value |
| --- | ---: |
| Course | 1 |
| Student | 2 |
| ENROLLED | 2 |

Use a dedicated test database or test transaction rollback. Never run experiments that intentionally delete relationships on shared data.

## 6. Experiment A: Load the Full Graph, Then Save

Load Course using the SDN-generated repository finder:

~~~java
Course course = courseRepository.findByCode("GRAPH-101")
    .orElseThrow();

assertThat(course.getStudents())
    .extracting(Student::getCode)
    .containsExactlyInAnyOrder("S-001", "S-002");
~~~

With this domain model, the SDN-generated query hydrates the relationships declared on Course. This is a full graph within the scope of the active mapping; it does not mean the entire database or every undeclared relationship in the database is loaded.

Now remove student S-002 from the collection and change the title:

~~~java
course.getStudents().removeIf(
    student -> student.getCode().equals("S-002")
);

course.setTitle("Graph Persistence Lab");

course = courseRepository.save(course);
~~~

Reload from the database:

~~~java
Course reloaded = courseRepository.findByCode("GRAPH-101")
    .orElseThrow();

assertThat(reloaded.getTitle())
    .isEqualTo("Graph Persistence Lab");

assertThat(reloaded.getStudents())
    .extracting(Student::getCode)
    .containsExactly("S-001");
~~~

Expected outcome:

- The `title` property is updated.
- The ENROLLED relationship to S-001 remains.
- The ENROLLED relationship to S-002 is deleted because the application intentionally removed that student from the full collection.
- Student S-002 remains an independent node in the graph unless a separate node deletion occurs.

This is the expected behavior: the application loaded the full association to manage, expressed the desired relationship state in the collection, and persisted the change.

## 7. Experiment B: Load Only the Root Node, Then Call Regular Save

Reset the fixture to have two relationships. Use the custom query that returns only Course:

~~~java
Course partial = courseRepository
    .findRootOnlyByCode("GRAPH-101")
    .orElseThrow();

assertThat(partial.getCode()).isEqualTo("GRAPH-101");
assertThat(partial.getStudents()).isEmpty();
~~~

This object has only the root node and its returned properties. The `students` collection does not reflect the two relationships existing in the database.

Change only the title, then call regular save:

~~~java
partial.setTitle("Renamed from a partial graph");

courseRepository.save(partial);
~~~

Then reload using the full finder and inspect:

~~~java
Course reloaded = courseRepository.findByCode("GRAPH-101")
    .orElseThrow();

assertThat(reloaded.getTitle())
    .isEqualTo("Renamed from a partial graph");

assertThat(reloaded.getStudents()).isEmpty();
~~~

In this experiment, save received an object graph without associations. Because regular save persists related entities according to the passed-in object, the empty association state can be written as the desired state. Both ENROLLED relationships are removed from the graph.

This is a dangerous situation: the business intent was only to rename the title, yet the persisted object represented a graph missing its relationships.

Do not assume an empty collection always means deleting relationships in every API or every custom mapping. Inspect the exact query, projection, and how the object was constructed. The safe rule is never to call full save on an object whose associations were not completely loaded.

## 8. Experiment C: Partial Graph and saveAs with a Node-Property-Only Projection

Recreate the fixture with two students. Read root-only as in Experiment B:

~~~java
Course partial = courseRepository
    .findRootOnlyByCode("GRAPH-101")
    .orElseThrow();

partial.setTitle("Updated without loading students");
~~~

Define a projection for the properties permitted to be written:

~~~java
public interface CourseCoreProjection {

    Long getId();

    String getCode();

    String getTitle();

    String getDescription();
}
~~~

Use Neo4jTemplate to persist via the projection:

~~~java
import org.springframework.data.neo4j.core.Neo4jTemplate;
import org.springframework.stereotype.Service;

@Service
public class CourseUpdateService {

    private final CourseRepository courseRepository;
    private final Neo4jTemplate neo4jTemplate;

    public CourseUpdateService(
            CourseRepository courseRepository,
            Neo4jTemplate neo4jTemplate) {
        this.courseRepository = courseRepository;
        this.neo4jTemplate = neo4jTemplate;
    }

    public CourseCoreProjection renameCourse(String code) {
        Course partial = courseRepository
            .findRootOnlyByCode(code)
            .orElseThrow();

        partial.setTitle("Updated without loading students");

        return neo4jTemplate.saveAs(
            partial,
            CourseCoreProjection.class
        );
    }
}
~~~

The projection does not declare `students`. Therefore, `saveAs` updates only the node properties included in the projection and does not synchronize the unpopulated `students` collection.

Verify again:

~~~java
Course reloaded = courseRepository.findByCode("GRAPH-101")
    .orElseThrow();

assertThat(reloaded.getTitle())
    .isEqualTo("Updated without loading students");

assertThat(reloaded.getStudents())
    .extracting(Student::getCode)
    .containsExactlyInAnyOrder("S-001", "S-002");
~~~

Expected outcome:

| Component | Result |
| --- | --- |
| Course.title | Updated |
| Course.description | Unchanged |
| Course.students | Unmodified |
| ENROLLED | Still has 2 relationships |

This is the right choice when the business operation updates only root node properties and does not need to read or write associations.

Note: the object returned by `saveAs` is a projection, not a fully hydrated aggregate. Do not treat it as a complete Course and subsequently pass it to `repository.save`. If further operations need the full graph, reload the entity with a full query.

## 9. Experiment D: Projection with Relationships When Updating Associations

If the business operation needs to change the `students` collection, the projection must describe that association as well.

~~~java
public interface CourseWithStudentsProjection {

    Long getId();

    String getTitle();

    Set<StudentProjection> getStudents();

    interface StudentProjection {
        Long getId();

        String getCode();

        String getName();
    }
}
~~~

Load the full Course before modifying the association:

~~~java
Course course = courseRepository.findByCode("GRAPH-101")
    .orElseThrow();

course.setTitle("Selected relationship update");

course.getStudents().removeIf(
    student -> student.getCode().equals("S-002")
);

CourseWithStudentsProjection saved = neo4jTemplate.saveAs(
    course,
    CourseWithStudentsProjection.class
);
~~~

The projection includes `students`, so this association falls within the persisted scope. Reloading afterward should show one student:

~~~java
Course reloaded = courseRepository.findByCode("GRAPH-101")
    .orElseThrow();

assertThat(reloaded.getStudents())
    .extracting(Student::getCode)
    .containsExactly("S-001");
~~~

A projection can restrict which Student properties get written. However, if the projection includes the `students` association, the passed-in collection must still contain all relationships the application intends to retain. Do not pass a subset from a paginated query as though it were the complete list.

## 10. Custom Cypher Must Return Enough Data to Hydrate Associations

SDN processes query results record by record. When a custom query returns multiple records for the same root node, object mapping may not assemble the relationships into a complete aggregate as you expect.

Example problematic query:

~~~cypher
MATCH (c:Course {code: $code})-[r:ENROLLED]->(s:Student)
RETURN c, r, s
~~~

If Course has two students, the query produces two records for the same Course node. A Course object may appear duplicated in the results while each record carries only part of the relationships.

To return one record for the root and collect its relationships:

~~~cypher
MATCH (c:Course {code: $code})
OPTIONAL MATCH (c)-[r:ENROLLED]->(s:Student)
RETURN c, collect(r), collect(s)
~~~

The result has one record containing node `c`, the relationship list, and the related Student list. SDN can use those collections to hydrate the association on Course.

Key points to remember when writing custom queries:

- Return one record per root entity to be mapped.
- Use `collect` to aggregate relationships and related nodes instead of producing multiple records repeating the root.
- Return both the relationship and the target node if associations need mapping.
- If multi-level mapping is required, return sufficient nodes/relationships for all those levels.
- With multiple paths, collect or deduplicate repeated nodes and relationships.
- Never assume returning only the root node provides complete associations for a subsequent save.

## 11. Comparing Persistence Options

| Scenario | Suitable approach | Reason |
| --- | --- | --- |
| Loaded full associations and want to sync the entire aggregate | `repository.save(entity)` or `template.save(entity)` | The object graph represents the full relationship state to write |
| Loaded only root node, want to update title | `Neo4jTemplate.saveAs(entity, CoreProjection.class)` | Projection restricts writes to root properties |
| Only updating a few fields and object mapping isn't needed | Custom Cypher with MATCH/SET | Updates exact properties without serializing an object graph |
| Want to add/remove associations | Load full collection then save, or `saveAs` with a projection containing the association | SDN needs to know the desired relationship set |
| Only hold a partial collection due to pagination | Do not save that collection as the entire aggregate | Unloaded items could be interpreted as removed |
| Need to save multiple roots using the same projection | `saveAllAs` or fluent save operation | Applies the same persistence boundary across multiple entities |

Example updating a single property with Cypher:

~~~java
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Service;

@Service
public class CourseCypherUpdater {

    private final Neo4jClient neo4jClient;

    public CourseCypherUpdater(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    public void rename(String code, String newTitle) {
        neo4jClient.query("""
            MATCH (c:Course {code: $code})
            SET c.title = $title
            RETURN c.code AS code
            """)
            .bind(code).to("code")
            .bind(newTitle).to("title")
            .fetch()
            .one();
    }
}
~~~

Custom Cypher fits small, clear operations where mapping the whole aggregate is unnecessary. When using Cypher directly, the application assumes responsibility for maintaining consistency with domain logic, optimistic locking, auditing, and other update rules.

## 12. Integration Testing Experiment

Place the experiments in a test class backed by a dedicated Neo4j test database. You can use `@DataNeo4jTest` or `@SpringBootTest` depending on test scope; configure Testcontainers or a Neo4j test server according to project setup.

Example test structure:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.data.neo4j.test.autoconfigure.DataNeo4jTest;
import org.springframework.data.neo4j.core.Neo4jTemplate;

@DataNeo4jTest
class CourseGraphSaveExperimentTest {

    @Autowired
    CourseRepository courseRepository;

    @Autowired
    StudentRepository studentRepository;

    @Autowired
    Neo4jTemplate neo4jTemplate;

    private Course seedCourse() {
        Student an = studentRepository.save(
            new Student("S-001", "An")
        );

        Student binh = studentRepository.save(
            new Student("S-002", "Binh")
        );

        Course course = new Course(
            "GRAPH-101",
            "Graph Fundamentals",
            "Introduction to graph persistence"
        );

        course.getStudents().add(an);
        course.getStudents().add(binh);

        return courseRepository.save(course);
    }

    @Test
    void fullGraphSavePersistsIntentionalRelationshipRemoval() {
        seedCourse();

        Course course = courseRepository
            .findByCode("GRAPH-101")
            .orElseThrow();

        assertThat(course.getStudents()).hasSize(2);

        course.getStudents().removeIf(
            student -> student.getCode().equals("S-002")
        );

        courseRepository.save(course);

        Course reloaded = courseRepository
            .findByCode("GRAPH-101")
            .orElseThrow();

        assertThat(reloaded.getStudents())
            .extracting(Student::getCode)
            .containsExactlyInAnyOrder("S-001");
    }

    @Test
    void partialGraphAndSaveAsPreservesUnselectedRelationships() {
        seedCourse();

        Course partial = courseRepository
            .findRootOnlyByCode("GRAPH-101")
            .orElseThrow();

        assertThat(partial.getStudents()).isEmpty();

        partial.setTitle("Updated safely");

        neo4jTemplate.saveAs(
            partial,
            CourseCoreProjection.class
        );

        Course reloaded = courseRepository
            .findByCode("GRAPH-101")
            .orElseThrow();

        assertThat(reloaded.getTitle()).isEqualTo("Updated safely");
        assertThat(reloaded.getStudents()).hasSize(2);
    }
}
~~~

The example uses Spring Boot 4's `@DataNeo4jTest` package: `org.springframework.boot.data.neo4j.test.autoconfigure.DataNeo4jTest`. For Spring Boot 3, the corresponding import is `org.springframework.boot.test.autoconfigure.data.neo4j.DataNeo4jTest`. The test illustrates the two primary behaviors; add domain/repository imports and test database configuration as required by your project. Each test must start with an independent fixture so earlier runs never affect subsequent tests.

### 12.1. Adding a Test Demonstrating the Risk

You can add a separate test illustrating what happens when calling regular save on a root-only object:

~~~java
@Test
void savingRootOnlyObjectCanRemoveAssociationsMissingFromObject() {
    seedCourse();

    Course partial = courseRepository
        .findRootOnlyByCode("GRAPH-101")
        .orElseThrow();

    assertThat(partial.getStudents()).isEmpty();

    partial.setTitle("Unsafe partial save");
    courseRepository.save(partial);

    Course reloaded = courseRepository
        .findByCode("GRAPH-101")
        .orElseThrow();

    assertThat(reloaded.getTitle()).isEqualTo("Unsafe partial save");
    assertThat(reloaded.getStudents()).isEmpty();
}
~~~

This test is an intentional experiment to observe the consequence of persisting an object graph missing its associations. Run it only in an isolated test database.

## 13. Inspecting the Graph Directly After Each Save

Do not assert only on the returned object. Re-query the graph via repository or Cypher to confirm what actually remains in the database.

Count Student nodes linked to Course:

~~~cypher
MATCH (c:Course {code: $code})
OPTIONAL MATCH (c)-[r:ENROLLED]->(s:Student)
RETURN count(DISTINCT s) AS students,
       count(r) AS relationships
~~~

List the relationships:

~~~cypher
MATCH (c:Course {code: $code})-[r:ENROLLED]->(s:Student)
RETURN c.code AS course,
       type(r) AS relationship,
       s.code AS student
ORDER BY student
~~~

Verify each scenario:

| Scenario | Relationship count after save |
| --- | ---: |
| Full load, intentional removal of one Student | 1 |
| Partial root, regular save | May drop to 0 |
| Partial root, saveAs core projection | 2 |
| Full load, saveAs projection with students after removing one Student | 1 |

The final outcome depends on the exact fixture and projection. If counts differ from expectations, check what the query returned, what collections were hydrated, and which properties appear in the projection.

## 14. Factors That Cause Partial Graph Loading

| Data source | Why the graph may be incomplete | Remedy |
| --- | --- | --- |
| Custom `@Query` returning only root node | Record lacks required relationships for mapping | Return relationships and related nodes or use `saveAs` |
| Custom query returning multiple records per root | Each record carries only part of the associations | `collect` relationships and nodes into one record per root |
| Projection with only a few fields | Other fields/relationships are outside the projection | Use the projection as the save boundary |
| Query with LIMIT or pagination | Only a slice of the collection was read | Do not persist that collection as complete state |
| Mapping declares only one relationship direction | Object graph does not represent every direction in the DB | Choose aggregate root and mapping direction deliberately |
| Model has many bidirectional relationships | Queries may expand very deeply | Limit unnecessary bidirectional mapping; use projections |
| Object constructed manually from request DTO | Associations may not have been loaded from DB | Load the aggregate or use scoped `saveAs`/Cypher |
| Projection has only scalar fields | Contains no data to update associations | Use a projection containing the association if business logic updates links |

A "full" graph is always defined relative to the persistence goal. You do not need to load the entire database. You need to load all the properties and relationships that the save operation will manage.

## 15. Notes on RelationshipProperties and Attributed Relationships

In real systems, relationships may carry semester, score, role, or createdAt. In those cases, use `@RelationshipProperties` and `@TargetNode` to map the relationship as its own class.

Example:

~~~java
import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class Enrollment {

    @RelationshipId
    private Long id;

    private String semester;
    private Integer score;

    @TargetNode
    private Student student;

    protected Enrollment() {
    }

    public Enrollment(
            Student student,
            String semester,
            Integer score) {
        this.student = student;
        this.semester = semester;
        this.score = score;
    }
}
~~~

Course can replace `Set<Student>` with `Set<Enrollment>`:

~~~java
@Relationship(type = "ENROLLED", direction = Relationship.Direction.OUTGOING)
private Set<Enrollment> enrollments = new LinkedHashSet<>();
~~~

When using relationship properties:

- Declare `@RelationshipId` so SDN identifies internal relationships when persisting.
- `@TargetNode` designates the node at the opposite end of the relationship.
- A projection used to persist the association must include the relationship properties and corresponding target node.
- Reading only a subset of Enrollments and then writing the full collection can still drop unloaded relationships from the persisted state.
- To edit a single property on one relationship, load the full association being managed or write Cypher targeting that exact relationship by an identifying condition.

## 16. Transactions and Concurrent Updates

Experiments should run inside transactions so seeding, saving, and assertions share a consistent boundary. When a use case updates nodes and relationships together, place operations in the same transaction if they must commit or roll back atomically.

For applications where multiple requests modify the same Course concurrently, consider optimistic locking with `@Version`. SDN supports `@Version` on a `Long` field; SDN increments the value automatically and you should never mutate it manually.

When an optimistic locking failure occurs:

1. Reload the latest aggregate from the database.
2. Determine which user changes remain valid.
3. Re-apply changes onto the fresh graph.
4. Persist with `save` or `saveAs` using the appropriate projection.
5. Never blindly retry on an old object graph that might already have stale or missing relationships.

Projections constrain write scope, but they do not replace transactions or concurrency control mechanisms.

## 17. Decision Checklist Before Calling Save

Before every persist operation, answer:

1. Was this object loaded from a repository finder, custom Cypher, projection, or constructed from a request?
2. Did the query return all relationships that the operation will manage?
3. Is an empty collection a real business state or merely a result of not fetching associations?
4. Do I intend to update root properties, one relationship, or the entire aggregate?
5. If using `saveAs`, does the projection include exactly the fields/associations to write?
6. If the projection includes an association, does the collection hold all relationships to retain?
7. Could I use direct Cypher `SET` for a simple property change?
8. Does the test verify the graph after commit/rollback with a fresh read?

Decision tree:

~~~text
Loaded all data needed to persist?
    |
    +-- Yes --> save(entity) if syncing that graph
    |
    +-- No
          |
          +-- Changing scalar fields only?
          |      +-- saveAs(entity, CoreProjection)
          |      +-- or Cypher MATCH/SET
          |
          +-- Changing relationships?
                 +-- Load full associations to manage
                 +-- Use a projection including the association
                 +-- Or update relationships via Cypher
~~~

## 18. Capstone Acceptance Criteria

The lab is considered complete when you can demonstrate:

- [ ] Created a Course linked to at least two Students.
- [ ] Loaded Course via a derived finder and verified associations are hydrated.
- [ ] Intentionally removed one Student from the full collection and saved.
- [ ] Reloaded and confirmed only the selected relationship was deleted.
- [ ] Wrote a custom query returning only the root node.
- [ ] Proved the returned object lacks the `students` collection.
- [ ] Ran regular save on the partial graph in an isolated test database and observed the risk of relationship loss.
- [ ] Used `saveAs` with a projection containing only root properties.
- [ ] Verified relationships outside the projection remained intact.
- [ ] Created a projection including the relationship and verified the association updates according to loaded data.
- [ ] Wrote Cypher queries checking node and relationship counts after each scenario.
- [ ] Explained why a full object graph per mapping does not equate to the entire database graph.

## 19. Extension Exercises

1. Add `Enrollment` with `semester` and `score` using `@RelationshipProperties`. Create a projection writing only Course's `title` and prove relationship properties remain unchanged.
2. Create a projection including `enrollments`, modify the `score` of one Enrollment, and verify remaining relationships stay intact.
3. Write a custom query returning Course with `collect(r)` and `collect(s)`, then compare object mapping against a query returning only `c`.
4. Create a paginated query for Students and explain why saving the first page's collection as all students of Course would be unsafe.
5. Use `saveAllAs` to persist multiple Courses with the same projection and verify relationships outside the projection survive.
6. Write Cypher to update `title` and compare it with `saveAs` in terms of data read, transaction boundaries, and callback applicability.
7. Enable `@Version`, have two transactions read the same Course concurrently, and attempt updates to observe optimistic locking.

## 20. Self-Assessment Questions

1. What is a full object graph under SDN mapping?
2. Why can regular `save` delete relationships when an object is only partially loaded?
3. Does a custom query returning only the root node provide enough data to persist all associations?
4. Why should custom queries with relationships aggregate data using `collect`?
5. How does `saveAs` differ from `save` in terms of persistence boundaries?
6. Does a projection omitting a relationship modify that relationship?
7. If a projection declares a relationship collection but the object holds only part of it, what can happen?
8. When should you use Cypher `MATCH/SET` instead of mapping an entity and calling `save`?
9. Why should an empty collection not be treated as "unloaded" state?
10. How do you verify relationships remain intact after a save?
11. Why should you avoid mapping every relationship in a graph bidirectionally?
12. How does `@Version` help when multiple requests update an aggregate concurrently?
13. Should the result returned by `saveAs` be reused afterward as a full entity?
14. What must be done before persisting an entity built from a request DTO?

## References

- [Spring Data Neo4j – Projections](https://docs.spring.io/spring-data/neo4j/reference/projections/sdn-projections.html)
- [Spring Data Neo4j – Neo4jTemplate API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/Neo4jTemplate.html)
- [Spring Data Neo4j – Neo4jOperations API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/Neo4jOperations.html)
- [Spring Data Neo4j – Metadata-based Mapping](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/metadata-based-mapping.html)
- [Spring Data Neo4j – Custom Queries](https://docs.spring.io/spring-data/neo4j/reference/appendix/custom-queries.html)
- [Spring Data Neo4j – FAQ: Mapping named paths](https://docs.spring.io/spring-data/neo4j/reference/faq.html)

## Conclusion

`save(entity)` is appropriate when the object graph contains all the properties and relationships the application intends to synchronize. If an object is only partially hydrated, a missing collection can be interpreted as the desired relationship state and lead to lost relationships.

For operations updating only part of the graph, use `saveAs` with a projection to specify exactly which fields and associations may be persisted, or use direct Cypher updates when the scope of change is small. For custom queries, return enough nodes and relationships in a record structure that SDN can map. Always re-read the graph after saving to verify actual nodes, relationships, and properties in the database.
