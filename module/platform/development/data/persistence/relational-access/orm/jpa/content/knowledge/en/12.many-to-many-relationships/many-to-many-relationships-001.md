# Mapping ManyToMany via JoinTable

In the Java object model, a student can enroll in multiple courses; at the same time, a course can have multiple students. This is a **many-to-many** relationship. In a relational database, that association is usually stored via a **join table**, rather than a column containing a list of IDs.

JPA/Jakarta Persistence provides `@ManyToMany` to describe the association between entities and `@JoinTable` to specify the join table name, foreign key columns, and related mapping information. Although only a few lines of annotations are required, a proper design must also address the **owning side of the relationship**, how links are saved/deleted, uniqueness of key pairs, entity lifecycle, fetch strategy, and extensibility when the join table has business attributes.

This lesson is in the **Many-to-Many Relationships** chapter, under the **Data Persistence Relational Access ORM JPA** topic. The examples use the `jakarta.persistence` package; older JPA projects can use the `javax.persistence` namespace appropriate for their version.

## 1. Data model: why is a third table needed?

Suppose there are two objects:

- `Student`: student, having `id`, `fullName`.
- `Course`: course, having `id`, `title`.

A student can take many courses, and a course can have many students. If we add a `course_id` column in `students`, each student can only link to one course. If we add a `student_id` column in `courses`, each course can only link to one student.

We also should not store a list of IDs as a string like `"10,11,12"` in a single column: the database cannot easily enforce foreign keys on individual values, it is hard to index and JOIN, and it is hard to control duplicates and concurrent updates.

The common solution is three tables:

```text
students                  student_courses               courses
┌────┬─────────────┐       ┌────────────┬───────────┐    ┌────┬───────────┐
│ id │ full_name   │       │ student_id │ course_id │    │ id │ title     │
├────┼─────────────┤       ├────────────┼───────────┤    ├────┼───────────┤
│  1 │ Nguyễn An   │◄──────│ 1          │ 10        │───►│ 10 │ Java Core │
│  2 │ Trần Bình   │◄──┐   │ 1          │ 11        │───►│ 11 │ JPA       │
└────┴─────────────┘   └───│ 2          │ 11        │────└────┴───────────┘
                          └────────────┴───────────┘
```

A row in the `student_courses` table represents a **link**:

| student_id | course_id | Meaning |
| ---: | ---: | --- |
| 1 | 10 | Student 1 enrolls in course 10 |
| 1 | 11 | Student 1 enrolls in course 11 |
| 2 | 11 | Student 2 enrolls in course 11 |

Thanks to this design, the same student can appear in multiple link rows, and the same course can also appear in multiple rows. However, the `(student_id, course_id)` pair usually must be unique to avoid duplicating a single enrollment.

### Illustrative SQL structure

```sql
CREATE TABLE students (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL
);

CREATE TABLE courses (
    id BIGINT PRIMARY KEY,
    title VARCHAR(200) NOT NULL
);

CREATE TABLE student_courses (
    student_id BIGINT NOT NULL,
    course_id BIGINT NOT NULL,

    CONSTRAINT pk_student_courses
        PRIMARY KEY (student_id, course_id),

    CONSTRAINT fk_sc_student
        FOREIGN KEY (student_id) REFERENCES students(id),

    CONSTRAINT fk_sc_course
        FOREIGN KEY (course_id) REFERENCES courses(id)
);
```

- A composite primary key prevents duplicate link pairs.
- Foreign keys prevent linking to a non-existent student or course.
- The join table does not need a separate record when a student has not taken any courses yet.
- The join table also does not need a separate record when a course has no students yet.

This is the data structure commonly mapped by `@ManyToMany`.

## 2. Meaning of `@ManyToMany` and `@JoinTable`

In the `Student` class, the mapping can be written as:

```java
@ManyToMany(fetch = FetchType.LAZY)
@JoinTable(
    name = "student_courses",
    joinColumns = @JoinColumn(name = "student_id"),
    inverseJoinColumns = @JoinColumn(name = "course_id")
)
private Set<Course> courses = new HashSet<>();
```

Explanation:

| Component | Meaning |
| --- | --- |
| `@ManyToMany` | Describes the many-to-many relationship between `Student` and `Course` |
| `fetch = FetchType.LAZY` | Selects the lazy-loading strategy; this is also the default for `@ManyToMany` |
| `@JoinTable(name = "student_courses")` | Physical table storing the link pairs |
| `joinColumns` | Column in the join table referencing the entity **containing the field**, i.e., `Student` |
| `inverseJoinColumns` | Column in the join table referencing the **target** entity, i.e., `Course` |
| `Set<Course>` | Java collection representing the set of courses of the student |

Remember the rule:

**`joinColumns` points to the entity owning the mapping; `inverseJoinColumns` points to the related entity.**

If this annotation is placed in `Course` with the collection `Set<Student> students` and `Course` is chosen as the owning side, the two columns swap roles:

```java
@ManyToMany
@JoinTable(
    name = "student_courses",
    joinColumns = @JoinColumn(name = "course_id"),
    inverseJoinColumns = @JoinColumn(name = "student_id")
)
private Set<Student> students = new HashSet<>();
```

The SQL table can still be `student_courses`. The difference is which class holds the mapping owner.

## 3. Unidirectional ManyToMany: Student knows Course

First, we build a **unidirectional** relationship: `Student` has a collection of `Course`; the `Course` class does not have a reverse collection of students.

### `Course.java`

```java
import jakarta.persistence.*;

@Entity
@Table(name = "courses")
public class Course {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 200)
    private String title;

    protected Course() {
        // Constructor for JPA.
    }

    public Course(String title) {
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException("title");
        }
        this.title = title.trim();
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }
}
```

### `Student.java`

```java
import jakarta.persistence.*;
import java.util.Collections;
import java.util.HashSet;
import java.util.Set;

@Entity
@Table(name = "students")
public class Student {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "full_name", nullable = false, length = 120)
    private String fullName;

    @ManyToMany(fetch = FetchType.LAZY)
    @JoinTable(
        name = "student_courses",
        joinColumns = @JoinColumn(name = "student_id"),
        inverseJoinColumns = @JoinColumn(name = "course_id")
    )
    private Set<Course> courses = new HashSet<>();

    protected Student() {
        // Constructor for JPA.
    }

    public Student(String fullName) {
        if (fullName == null || fullName.isBlank()) {
            throw new IllegalArgumentException("fullName");
        }
        this.fullName = fullName.trim();
    }

    public Long getId() {
        return id;
    }

    public String getFullName() {
        return fullName;
    }

    public Set<Course> getCourses() {
        return Collections.unmodifiableSet(courses);
    }

    public void enroll(Course course) {
        if (course == null) {
            throw new IllegalArgumentException("course");
        }
        courses.add(course);
    }

    public void withdraw(Course course) {
        if (course != null) {
            courses.remove(course);
        }
    }
}
```

Key points:

- `Student.courses` is the only side mapping the association.
- `Course` does not have `getStudents()`.
- The join table `student_courses` still allows finding the students of a course using JPQL or SQL.
- There is no need to create a third Java entity for each join row if the table only represents the presence/absence of a link.
- The collection is initialized so a new object can safely call `enroll()`; when an entity is loaded, the provider can replace it with a persistent collection wrapper.

## 4. Creating new entities and saving links

The following snippet uses `EntityManager` with a resource-local transaction:

```java
EntityManager em = entityManagerFactory.createEntityManager();

try {
    em.getTransaction().begin();

    Course javaCore = new Course("Java Core");
    Course jpa = new Course("JPA và ORM");
    Student an = new Student("Nguyễn An");

    em.persist(javaCore);
    em.persist(jpa);
    em.persist(an);

    an.enroll(javaCore);
    an.enroll(jpa);

    em.getTransaction().commit();
} catch (RuntimeException ex) {
    if (em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
    throw ex;
} finally {
    em.close();
}
```

Equivalent data after a successful commit:

```text
students:
  (student_id_of_an, "Nguyễn An")

courses:
  (course_id_of_javaCore, "Java Core")
  (course_id_of_jpa, "JPA và ORM")

student_courses:
  (student_id_of_an, course_id_of_javaCore)
  (student_id_of_an, course_id_of_jpa)
```

The provider and database decide the actual generated IDs. You should not assume the IDs in the example will always be 1, 10, or 11.

### Why call `persist` for each Course?

The `@ManyToMany` mapping above does not have `cascade = CascadeType.PERSIST`. In that case, `persist(student)` has no contract to automatically save every new/transient `Course` in the collection. If you add a `new Course(...)` without persisting it, the operation can fail when the provider synchronizes the link.

In this model, `Course` has an independent lifecycle: courses are managed separately and students simply join them. Persisting each Course separately is an explicit choice.

### When SQL is issued

`persist()` places a new entity into the persistence context according to JPA semantics; `flush()` synchronizes pending changes with the database; `commit()` confirms the transaction. The provider may batch or order SQL operations differently depending on auto-generated keys, batch configuration, and referential constraints.

Do not expect each `enroll()` call to immediately issue an `INSERT` statement.

## 5. Adding and removing links between existing entities

When Student and Course already exist in the database:

```java
em.getTransaction().begin();

Student student = em.find(Student.class, studentId);
Course course = em.find(Course.class, courseId);

if (student == null || course == null) {
    throw new IllegalArgumentException("Student or Course not found");
}

student.enroll(course);
em.getTransaction().commit();
```

If the link does not yet exist, the SQL synchronization target is:

```sql
INSERT INTO student_courses(student_id, course_id)
VALUES (?, ?);
```

To withdraw from a course:

```java
em.getTransaction().begin();

Student student = em.find(Student.class, studentId);
Course course = em.find(Course.class, courseId);

if (student == null || course == null) {
    throw new IllegalArgumentException("Student or Course not found");
}

student.withdraw(course);
em.getTransaction().commit();
```

Desired effect:

```sql
DELETE FROM student_courses
WHERE student_id = ? AND course_id = ?;
```

**Deleting a join row does not mean deleting the Course or Student.** A student withdrawing from a class does not make the course disappear from the system.

In some mappings/collections, the provider may use a more complex SQL strategy than deleting a single row; inspect the actual SQL if statement count is a performance criterion.

## 6. Bidirectional ManyToMany with `mappedBy`

When you need to navigate from `Course` to the set of enrolled students, add the reverse collection.

**Student is the owning side:**

```java
@ManyToMany(fetch = FetchType.LAZY)
@JoinTable(
    name = "student_courses",
    joinColumns = @JoinColumn(name = "student_id"),
    inverseJoinColumns = @JoinColumn(name = "course_id")
)
private Set<Course> courses = new HashSet<>();
```

**Course is the inverse side:**

```java
@ManyToMany(mappedBy = "courses", fetch = FetchType.LAZY)
private Set<Student> students = new HashSet<>();
```

With this mapping:

- `Student.courses` owns the mapping and specifies the join table.
- `Course.students` is the inverse side.
- `mappedBy = "courses"` points to the **Java field name `Student.courses`**.
- Both sides represent **a single association** and the same `student_courses` table.
- Do not declare another `@JoinTable` on `Course.students` for the same relationship.

Diagram:

```text
Student.courses                         Course.students
@ManyToMany                              @ManyToMany(mappedBy="courses")
@JoinTable("student_courses")
        │                                       │
        │       owning / inverse                │
        └───────── student_courses ─────────────┘
                  (student_id, course_id)
```

**The owning side is a JPA mapping concept**; it does not mean Student is more important than Course in the domain. You can choose Course as the owner if that fits the design, but then you must consistently swap the roles of `@JoinTable` and `mappedBy`.

### Common mistake when using `mappedBy`

Incorrect:

```java
@ManyToMany(mappedBy = "student_courses")
private Set<Student> students;
```

Because `student_courses` is the SQL table name, not the Java property on Student.

Correct:

```java
@ManyToMany(mappedBy = "courses")
private Set<Student> students;
```

## 7. Synchronizing collections on both sides

In a bidirectional relationship, two collections in memory reflect the same link.

If you only modify `Student.courses`:

```java
// Assuming code has permission to modify the collection.
student.getCourses().add(course);
```

then `Course.students` may not be updated yet. If you only modify `Course.students`, the owning side has not changed, and the provider has no obligation to treat that as a request to write a new link.

Therefore, there should be helpers on the owning side and internal methods on the inverse side.

**In Student:**

```java
public void enroll(Course course) {
    if (course == null) {
        throw new IllegalArgumentException("course");
    }

    if (courses.add(course)) {
        course.attachStudent(this);
    }
}

public void withdraw(Course course) {
    if (course != null && courses.remove(course)) {
        course.detachStudent(this);
    }
}
```

**In Course:**

```java
@ManyToMany(mappedBy = "courses")
private Set<Student> students = new HashSet<>();

public Set<Student> getStudents() {
    return Collections.unmodifiableSet(students);
}

void attachStudent(Student student) {
    students.add(student);
}

void detachStudent(Student student) {
    students.remove(student);
}
```

Usage:

```java
student.enroll(course);
student.withdraw(course);
```

After `enroll(course)`, the object graph records the link on both sides. The internal methods of Course do not call back into `Student.enroll()` to avoid recursion.

The helpers above rely on `Set.add/remove`. For JPA entities with generated IDs, the `equals()/hashCode()` strategy must be stable: if the hash code changes when the ID goes from `null` to a DB value while the object is already in a `HashSet`, membership checks or element removals can fail. An equality convention suitable for entity/proxy lifecycles and different persistence contexts is required.

**`Set` only enforces set uniqueness according to Java semantics within an object graph; the database still needs a unique constraint to handle concurrency.**

## 8. `@JoinTable` declaring column names and referenced keys

You can explicitly specify the referenced column on the Student/Course table:

```java
@JoinTable(
    name = "student_courses",
    joinColumns = @JoinColumn(
        name = "student_id",
        referencedColumnName = "id"
    ),
    inverseJoinColumns = @JoinColumn(
        name = "course_id",
        referencedColumnName = "id"
    )
)
```

`referencedColumnName = "id"` specifies the key column name on the referenced entity's table. For a simple primary key `id`, it can usually be omitted to use the default.

Summary of names:

| Component | What name is it? |
| --- | --- |
| `Student.courses` | Java property, association owning side |
| `Course.students` | Java property, association inverse side |
| `mappedBy = "courses"` | Name of the Java property on the owning side |
| `@JoinTable(name = "student_courses")` | Intermediate SQL table name |
| `@JoinColumn(name = "student_id")` | SQL column in the join table pointing to Student |
| `@JoinColumn(name = "course_id")` | SQL column in the join table pointing to Course |

Do not mix up Java field names, column names, and table names when writing `mappedBy`.

### Schema and additional constraints

```java
@ManyToMany
@JoinTable(
    name = "student_courses",
    schema = "academy",
    joinColumns = @JoinColumn(
        name = "student_id",
        nullable = false,
        foreignKey = @ForeignKey(name = "fk_sc_student")
    ),
    inverseJoinColumns = @JoinColumn(
        name = "course_id",
        nullable = false,
        foreignKey = @ForeignKey(name = "fk_sc_course")
    ),
    uniqueConstraints = @UniqueConstraint(
        name = "uq_sc_pair",
        columnNames = {"student_id", "course_id"}
    )
)
private Set<Course> courses = new HashSet<>();
```

`schema = "academy"` is an example of a SQL namespace when supported by the database. Annotations describe mapping/schema generation metadata; they do not automatically alter a production schema managed by independent migrations.

When `PRIMARY KEY(student_id, course_id)` is already used, there is normally no need to add an exact duplicate unique constraint on the same pair of columns, as their purpose overlaps.

## 9. Indexing the join table for both query directions

A composite primary key `(student_id, course_id)` typically creates an index convenient for queries starting from `student_id`:

```sql
SELECT course_id
FROM student_courses
WHERE student_id = 1;
```

However, to retrieve the students of a course:

```sql
SELECT student_id
FROM student_courses
WHERE course_id = 11;
```

it can be useful to have an additional index in the reverse order:

```sql
CREATE INDEX idx_sc_course_student
ON student_courses(course_id, student_id);
```

The decision to create an index depends on table size, queries, existing constraints, and the database execution plan. Bidirectional mapping in Java **does not mean JPA has created optimal indexes for every bidirectional query**.

## 10. JPQL queries across ManyToMany

JPA allows JPQL to traverse the collection association instead of writing the join table name directly.

### Courses of a student

```java
List<Course> courses = em.createQuery(
    "SELECT c FROM Student s JOIN s.courses c " +
    "WHERE s.id = :sid",
    Course.class
).setParameter("sid", studentId)
 .getResultList();
```

The provider automatically translates the association JOIN into SQL using the appropriate join table.

### Students of a course with bidirectional mapping

```java
List<Student> students = em.createQuery(
    "SELECT s FROM Course c JOIN c.students s " +
    "WHERE c.id = :cid",
    Student.class
).setParameter("cid", courseId)
 .getResultList();
```

### Reverse query without bidirectional mapping

Even if `Course` does not have `students`, we can still start from Student:

```java
List<Student> students = em.createQuery(
    "SELECT DISTINCT s FROM Student s JOIN s.courses c " +
    "WHERE c.id = :cid",
    Student.class
).setParameter("cid", courseId)
 .getResultList();
```

Therefore, you do not need to add bidirectional mapping solely to support a reverse query via a repository.

### Checking if a link exists

```java
boolean exists = !em.createQuery(
    "SELECT s.id FROM Student s JOIN s.courses c " +
    "WHERE s.id = :sid AND c.id = :cid",
    Long.class
).setParameter("sid", studentId)
 .setParameter("cid", courseId)
 .setMaxResults(1)
 .getResultList()
 .isEmpty();
```

This clearly expresses an existence check for a link, rather than loading an entire large collection just to call `contains()`.

## 11. LAZY fetching and N+1

By default, `@ManyToMany` uses `FetchType.LAZY`. The provider may defer loading courses until the collection is accessed:

```java
Student student = em.find(Student.class, studentId);
int count = student.getCourses().size();
```

In some providers, calling `size()` may trigger SQL to load the collection; if the persistence context is already closed and the collection has not been loaded, lazy access may fail.

### N+1 example

```java
List<Student> students = em.createQuery(
    "SELECT s FROM Student s",
    Student.class
).getResultList();

for (Student s : students) {
    System.out.println(s.getCourses().size());
}
```

One query can occur to fetch the Students, followed by one query per Student to load their courses. This is called N+1. You should not fix this by setting all collections to `EAGER` because that can over-fetch data in other use cases.

### Fetch join when the object graph is needed

```java
List<Student> students = em.createQuery(
    "SELECT DISTINCT s FROM Student s " +
    "LEFT JOIN FETCH s.courses " +
    "WHERE s.id IN :ids",
    Student.class
).setParameter("ids", selectedStudentIds)
 .getResultList();
```

`LEFT JOIN FETCH` keeps students without any courses and requests loading courses. `DISTINCT` expresses the intent to avoid duplicating root Student instances when the JOIN produces multiple rows.

**Be careful with pagination:** a collection fetch join can multiply SQL rows for each Student; applying `setMaxResults` directly can cause incorrect pagination or inefficient provider handling. One strategy is to query the page of IDs first and then fetch related data by that set of IDs, or use DTO projection if managed entities are not needed.

### Entity graph

```java
EntityGraph<Student> graph =
    em.createEntityGraph(Student.class);
graph.addAttributeNodes("courses");

Map<String, Object> hints = Map.of(
    "jakarta.persistence.fetchgraph", graph
);

Student student = em.find(Student.class, studentId, hints);
```

An entity graph controls the fetch plan per use case; it does not change the owning side or the join table schema.

## 12. Cascade and the difference between deleting a link and deleting an entity

Students typically share Courses. Therefore, consider carefully before using:

```java
@ManyToMany(cascade = CascadeType.ALL)
private Set<Course> courses;
```

`CascadeType.ALL` includes `REMOVE`. If deleting a Student cascades removal to related Courses, shared courses may be erroneously deleted or cause FK violations.

Distinguish between:

| Operation | Meaning |
| --- | --- |
| `student.withdraw(course)` | Deletes the link in the join table |
| `em.remove(student)` | Deletes the Student entity, along with handling related links |
| `em.remove(course)` | Deletes the Course entity, must consider existing links |
| `CascadeType.REMOVE` | Propagates entity deletion, not just deleting the join row |

`@ManyToMany` **does not have an `orphanRemoval` attribute** in standard JPA. A Course no longer in one Student's collection may still be used by other Students; it is not automatically an orphan entity.

In many applications, it is best not to enable cascade on `@ManyToMany`, to persist Courses separately, and to only manage the relationship during enrollment/withdrawal. If a specific use case requires `CascadeType.PERSIST`, define the lifecycle precisely and avoid adding REMOVE merely for convenience.

## 13. Java collections do not replace SQL constraints

`Set<Course>` deduplicates according to `equals()/hashCode()` inside the JVM. However, two concurrent requests can run in two separate persistence contexts:

```text
Transaction T1                 Transaction T2
add Student 1–Course 10        add Student 1–Course 10
            │                              │
            └──── contend for same pair ───┘
```

T1's `Set` cannot see T2's set. If both try to insert, a unique constraint or composite primary key on the join table prevents two rows with the same pair.

Therefore:

- Use appropriate collection semantics in Java.
- Use an appropriate `PRIMARY KEY` or `UNIQUE` constraint in the database.
- Handle exceptions or transaction contention according to business policy.
- Do not rely solely on a `contains()` check before writing to guarantee uniqueness when multiple requests run concurrently.

`@Version` on the owner entity may be involved in optimistic locking, but you should not assume every provider increments the version for every join table modification in the same way. For strict concurrency requirements, verify SQL/locking behavior with your actual provider and database.

## 14. When the join table needs business data: the Enrollment model

`@ManyToMany` is suitable when the `student_courses` table only contains foreign keys. However, if the system needs to store:

- `enrolledAt`: enrollment timestamp.
- `status`: active, completed, withdrawn.
- `grade`: grade/score.
- `approvedBy`: approver.

then a join row has its **own business lifecycle**. A `Set<Course>` collection has no direct place to hold `grade` per Student–Course pair.

In that case, create an `Enrollment` entity, replacing a direct ManyToMany with two ManyToOne relationships:

```text
Student 1 ── * Enrollment * ── 1 Course
                │
                ├── enrolledAt
                ├── status
                └── grade
```

### SQL structure

```sql
CREATE TABLE enrollments (
    student_id BIGINT NOT NULL REFERENCES students(id),
    course_id BIGINT NOT NULL REFERENCES courses(id),
    enrolled_at TIMESTAMP NOT NULL,
    status VARCHAR(20) NOT NULL,
    grade DECIMAL(5,2),
    PRIMARY KEY (student_id, course_id)
);
```

### Composite key with `@Embeddable`

```java
import jakarta.persistence.Embeddable;
import java.io.Serializable;
import java.util.Objects;

@Embeddable
public class EnrollmentId implements Serializable {

    private Long studentId;
    private Long courseId;

    protected EnrollmentId() {}

    public EnrollmentId(Long studentId, Long courseId) {
        this.studentId = Objects.requireNonNull(studentId);
        this.courseId = Objects.requireNonNull(courseId);
    }

    public Long getStudentId() { return studentId; }
    public Long getCourseId() { return courseId; }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof EnrollmentId value)) return false;
        return Objects.equals(studentId, value.studentId)
            && Objects.equals(courseId, value.courseId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(studentId, courseId);
    }
}
```

### Association entity with `@EmbeddedId` and `@MapsId`

```java
import jakarta.persistence.*;
import java.time.Instant;

@Entity
@Table(name = "enrollments")
public class Enrollment {

    @EmbeddedId
    private EnrollmentId id;

    @MapsId("studentId")
    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "student_id", nullable = false)
    private Student student;

    @MapsId("courseId")
    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "course_id", nullable = false)
    private Course course;

    @Column(name = "enrolled_at", nullable = false)
    private Instant enrolledAt;

    @Column(nullable = false, length = 20)
    private String status;

    protected Enrollment() {}

    public Enrollment(Student student, Course course, Instant time) {
        if (student == null || course == null || time == null) {
            throw new IllegalArgumentException("Missing enrollment data");
        }
        if (student.getId() == null || course.getId() == null) {
            throw new IllegalArgumentException(
                "Persist Student and Course before Enrollment"
            );
        }

        this.student = student;
        this.course = course;
        this.id = new EnrollmentId(student.getId(), course.getId());
        this.enrolledAt = time;
        this.status = "IN_PROGRESS";
    }

    public EnrollmentId getId() { return id; }

    public void complete() {
        status = "COMPLETED";
    }
}
```

`@MapsId` uses the associations to determine the components of the composite key. The example requires Student and Course to already have IDs; if creating them simultaneously with database-generated identities, persist/cascade operations must be ordered appropriately.

On the Student side, `Set<Course>` can be replaced with:

```java
@OneToMany(mappedBy = "student")
private Set<Enrollment> enrollments = new HashSet<>();
```

The Course side can have:

```java
@OneToMany(mappedBy = "course")
private Set<Enrollment> enrollments = new HashSet<>();
```

Do not casually keep an extra `@ManyToMany` mapping writing to the same table as Enrollment, as having two association update paths easily leads to conflicts.

### Dedicated ID for Enrollment

If Enrollment needs an independent ID, you can use `@Id @GeneratedValue` and still declare two `@ManyToOne` associations. When the business rule is one enrollment per student per course, keep a unique constraint on the student/course pair. If re-enrolling multiple times by term is allowed, redesign the business key, such as adding `term_id` or `attempt`.

## 15. When to choose ManyToMany, when to choose an association entity?

| Requirement | `@ManyToMany + @JoinTable` | `Enrollment` entity |
| --- | --- | --- |
| Link has only two foreign keys | Concise, appropriate | Possible, but adds complexity |
| Link has status/grade/enrollment date | Cannot be represented directly | Appropriate |
| Needs audit or soft delete per link | Limited | Easy to model |
| Needs a dedicated ID per link | No representing entity | Possible |
| Needs per-link updates by business rules | Only via collection changes | Has its own methods/lifecycle |
| Two entities have independent lifecycles | Suitable if cascade is chosen properly | Still suitable |

A pragmatic rule: **once a join table starts carrying information that the business needs to read, update, or audit, treat it as an entity rather than just a hidden table behind ManyToMany**.

## 16. Migrations and mapping changes

### Renaming the join table

If the database currently has `student_course_links(student_fk, course_fk)` and new code switches to `student_courses(student_id, course_id)`, simply changing `@JoinTable` does not automatically migrate data. It can create an empty new table or cause SQL statements to access the wrong table.

Either DDL/data migration is required, or the mapping must remain aligned with the existing schema.

### Changing unidirectional to bidirectional

If `Student.courses` is already the owning side, adding `Course.students` with `mappedBy = "courses"` usually still uses the same join table. No second join table needs to be created. Ensure both mappings describe the same association, not two independent associations.

### Converting ManyToMany to Enrollment

When adding `enrolled_at` and `status` columns:

1. Determine values for historical data.
2. Expand the schema in an order that allows running application versions to continue functioning.
3. Switch from collection operations to Enrollment entity operations.
4. Backfill new values if needed.
5. Update repositories, services, APIs, and reports.
6. Verify unique constraints, indexes, and concurrent transactions.

In particular, if older instances still insert into the join table without `enrolled_at` while the new schema requires `NOT NULL` with no default, a rolling deployment can cause failures. An appropriate **expand–migrate–contract** plan should be established.

## 17. Avoid returning bidirectional entities directly via JSON

If Student has a collection of Courses, and Course has a collection of Students, a serializer can loop infinitely:

```text
Student
  courses[0]
    students[0]
      courses[0]
        students[0]
          ...
```

Returning JPA entities directly from an API can cause:

- Huge duplicated data or infinite recursion.
- Lazy loading triggering unexpected SQL queries.
- Errors when the persistence context is closed.
- Exposing internal structures that are not part of the API contract.

Design DTOs tailored to your needs, for example:

```java
public record CourseView(Long id, String title) {}

public record StudentView(
    Long id,
    String fullName,
    List<CourseView> courses
) {}
```

Jackson JSON annotations are not JPA mappings; while useful, they do not replace clear endpoint design and fetch plans.

## 18. Common mistakes

**Swapping the two columns in `@JoinTable`.** If the annotation is in Student, `joinColumns` points to Student and `inverseJoinColumns` points to Course. Reversing them can corrupt the schema or data.

**Using the join table name for `mappedBy`.** `mappedBy` must be the property name on the owning entity.

**Both sides declaring a join table for one association.** This easily creates two independent mappings. One side owns it; the other uses `mappedBy`.

**Modifying only the inverse collection.** Updating `Course.students` without modifying `Student.courses` is not a reliable way to persist changes to the join table.

**Enabling `CascadeType.ALL` without considering Course deletion.** REMOVE can cascade to shared entities.

**Missing a unique constraint on the join table.** `Set` does not prevent duplicates across transactions.

**Putting business attributes into the join table while still using ManyToMany directly.** Create an association entity if you must manage data belonging to the link itself.

**Loading the entire collection just to check membership.** An existence query is usually better for large collections.

**Using List and assuming insertion order is preserved.** Use proper ordering mappings or queries.

**Updating the join table with SQL outside JPA and reusing a loaded collection.** The persistence context and shared cache can become stale; clear synchronization boundaries are required.

## 19. Practice exercises

### Exercise 1: Identifying key columns

```java
@ManyToMany
@JoinTable(
    name = "teacher_subjects",
    joinColumns = @JoinColumn(name = "teacher_id"),
    inverseJoinColumns = @JoinColumn(name = "subject_id")
)
private Set<Subject> subjects;
```

The annotation is in class `Teacher`. Which column references Teacher, and which references Subject?

**Answer:** `teacher_id` references Teacher; `subject_id` references Subject.

### Exercise 2: Adding the inverse side

`Teacher.subjects` is the owning side. Class `Subject` needs a collection of teachers.

```java
@ManyToMany(mappedBy = "subjects")
private Set<Teacher> teachers = new HashSet<>();
```

`mappedBy` must be `"subjects"`, not `"teacher_subjects"`.

### Exercise 3: Deleting a link

Student 1 withdraws from course 10, while many other students are still taking that course.

**Answer:** Delete the key pair in the join table; keep Course 10 and Student 1 intact.

### Exercise 4: Two concurrent enrollment requests

Two transactions concurrently add the same Student–Course pair.

**Answer:** One transaction's `HashSet` does not know about the other transaction's operations. A database PK or UNIQUE constraint on the key pair and proper exception handling are required.

### Exercise 5: Adding enrollment status

You need to store `enrolledAt`, `status`, and `grade` for each enrollment.

**Answer:** Consider an `Enrollment` entity with two `@ManyToOne` relationships and dedicated fields; pure `@ManyToMany` cannot fully represent join-row metadata.

### Exercise 6: Querying how many students a Course has

No need to load all Students if only displaying a count. Use a JPQL aggregate query or appropriate projection to minimize object graph loading costs.

### Exercise 7: Pagination

A page displays 20 Students, each having multiple Courses. Do not automatically apply pagination directly on a collection `JOIN FETCH` query. Consider fetching the page of IDs first and then loading related data, or querying a DTO as needed.

## 20. Design checklist before using JoinTable

When building a many-to-many relationship, verify step by step:

1. Do the two sides truly have many-to-many cardinality?
2. Does the join table only contain foreign keys, or does it also contain business data?
3. Which entity will be the owning side and carry `@JoinTable`?
4. Do `joinColumns` and `inverseJoinColumns` reference the right tables/columns?
5. Is it necessary to declare the inverse side with `mappedBy`?
6. Must each link pair be unique, and which DB constraint enforces it?
7. Do indexes support queries in both directions?
8. Do Student/Course have independent lifecycles, and should cascade remove be avoided?
9. Do target entities already exist / are they managed before creating links?
10. Should the collection use Set or List; are `equals/hashCode` stable?
11. When bidirectional, do helpers synchronize both sides?
12. Are there N+1, pagination, or large collection queries requiring optimization?
13. Could the JSON API encounter circular references?
14. Do mapping changes require historical data migration?
15. Can concurrent transactions create duplicate links or lost updates?

## Conclusion

**`@ManyToMany` describes a many-to-many relationship between two entities, while `@JoinTable` specifies the SQL join table storing the link pairs.** `joinColumns` references the owning entity; `inverseJoinColumns` references the target entity. In a bidirectional relationship, the inverse side uses `mappedBy` to point to the Java field on the owning side.

When adding or removing an element from the owning-side collection within an appropriate persistence context, JPA synchronizes **the links in the join table**, rather than automatically creating or deleting shared entities. Therefore, it is essential to understand lifecycle, cascade, collection equality, key-pair constraints, and queries tailored to real use cases.

If the join table only has two foreign keys, `@ManyToMany` is a clean and appropriate choice. When the link has an enrollment date, status, grade, or dedicated identity, transition to an **association entity** to represent the business rules and data of the link itself.

The final question should always be clear: **"Who owns the mapping, what keys does the join table store, which Java operation changes the link, and is there any business data belonging solely to the join row?"**. When answered correctly, you can use `@ManyToMany` and `@JoinTable` consistently, keep code maintainable, and prevent subtle data bugs.
