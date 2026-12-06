# Choosing the Owning Side and Synchronizing Link Collections in JPA Many-to-Many Relationships

A many-to-many relationship occurs when **one entity can be linked to multiple other entities, and each entity on the opposite side can also be linked to multiple entities on the first side**. For example: a student enrolls in multiple courses, and a course has multiple students; an author writes multiple books, and a book has multiple authors; an employee participates in multiple projects, and a project has multiple employees.

In Java, both sides often hold a collection of references to each other. In a relational database, a many-to-many association is normally represented by a **join table** containing foreign keys referencing both tables. With JPA, you must clearly define the **owning side** and, if the mapping is bidirectional, the **inverse side** via `mappedBy`.

This lesson focuses on two decisions that always go together:

1. **Choosing the owning side:** which side defines the join table and determines which links are written to or deleted from the database?
2. **Synchronizing link collections:** when adding or removing a relationship, how do we keep both collections in the Java object graph reflecting the same truth?

An important point: **owning a relationship in JPA does not equate to owning entity lifecycles, data access rights, or business responsibility**. These concepts should be considered separately during design.

## 1. From domain relationship to join table

Suppose a school has two entities:

- `Student`: student, with `id`, `studentCode`, and `fullName`.
- `Course`: course, with `id`, `courseCode`, and `title`.

A student can take many courses; each course can have many students:

```text
       Student (N)                       Course (N)
    +----------------+              +----------------+
    | id             |              | id             |
    | student_code   |              | course_code    |
    | full_name      |              | title          |
    +----------------+              +----------------+
          |                                |
          | N                            N |
          +------------+-------------------+
                       |
                  student_course
               +------------------+
               | student_id  (FK) |
               | course_id   (FK) |
               +------------------+
```

Illustrative DDL:

```sql
CREATE TABLE student (
    id BIGINT PRIMARY KEY,
    student_code VARCHAR(40) NOT NULL UNIQUE,
    full_name VARCHAR(150) NOT NULL
);

CREATE TABLE course (
    id BIGINT PRIMARY KEY,
    course_code VARCHAR(40) NOT NULL UNIQUE,
    title VARCHAR(200) NOT NULL
);

CREATE TABLE student_course (
    student_id BIGINT NOT NULL,
    course_id BIGINT NOT NULL,

    CONSTRAINT pk_student_course
        PRIMARY KEY (student_id, course_id),

    CONSTRAINT fk_sc_student
        FOREIGN KEY (student_id) REFERENCES student(id),

    CONSTRAINT fk_sc_course
        FOREIGN KEY (course_id) REFERENCES course(id)
);
```

Auto-generated key syntax varies by database management system; the SQL example intentionally separates that from the relational structure.

Sample data:

**`student` table**

| id | student_code | full_name |
|---:|---|---|
| 1 | ST-001 | Nguyễn An |
| 2 | ST-002 | Trần Bình |

**`course` table**

| id | course_code | title |
|---:|---|---|
| 10 | JAVA-CORE | Java căn bản |
| 20 | JPA-ORM | Lập trình JPA |

**`student_course` table**

| student_id | course_id | Meaning |
|---:|---:|---|
| 1 | 10 | An takes Java Core |
| 1 | 20 | An takes JPA |
| 2 | 20 | Bình takes JPA |

The join table stores **one row per link pair**. The composite primary key across both columns prevents recording duplicate student–course pairs at the database level.

At the Java level, we want to navigate:

```java
student.getCourses(); // Courses of a student.
course.getStudents(); // Students of a course.
```

These two collections describe **the exact same set of links**, so they must be configured consistently.

## 2. Owning side and inverse side in `@ManyToMany`

### 2.1. The owning side manages the join table

JPA uses the **owning side** as the source of truth to update links in the `student_course` table. On this side, we typically declare:

```java
@ManyToMany
@JoinTable(
    name = "student_course",
    joinColumns = @JoinColumn(name = "student_id"),
    inverseJoinColumns = @JoinColumn(name = "course_id")
)
private Set<Course> courses = new HashSet<>();
```

Assuming the snippet above is in `Student`, `Student.courses` is the **owning side**.

The two column groups in `@JoinTable` mean:

- `joinColumns`: foreign key in the join table referencing **the entity containing the owning attribute**, here `Student`.
- `inverseJoinColumns`: foreign key in the join table referencing **the entity on the opposite side**, here `Course`.

The terms "join" and "inverse join" describe the direction of the mapping relative to **the owner of the join table**, not a requirement on SQL table column order.

### 2.2. The inverse side uses `mappedBy`

The `Course` side defines:

```java
@ManyToMany(mappedBy = "courses")
private Set<Student> students = new HashSet<>();
```

`mappedBy = "courses"` means:

> The `Course.students` collection is the reverse side of the relationship owned by the **Java attribute `Student.courses`**.

There is no second join table. Both sides use the same `student_course` table.

**`mappedBy` is the Java attribute name on the owner side**, not:

- The table name `student_course`.
- The column name `student_id` or `course_id`.
- The class name `Student`.
- A foreign key name or constraint name.

Examples:

```java
// CORRECT: Java attribute on Student.
@ManyToMany(mappedBy = "courses")
private Set<Student> students;

// INCORRECT: using the join table name.
@ManyToMany(mappedBy = "student_course")
private Set<Student> students;

// INCORRECT: using the FK column name.
@ManyToMany(mappedBy = "student_id")
private Set<Student> students;
```

### 2.3. The inverse side is still a readable relationship

Being the inverse side does not mean the collection is only for display or forbidden from being modified in Java. You can still do:

```java
course.getStudents();
```

or query via `Course.students` in JPQL. The inverse side simply **is not the authoritative source for updating the join table** when saving links.

If you only modify `Course.students` without modifying `Student.courses`, JPA has no obligation to write the link row as intended. Moreover, the live object graph can become out of sync between the two sides.

## 3. Must Student always be chosen as the owner?

**No.** In a bidirectional many-to-many relationship, from a JPA mapping perspective, either side can be chosen as the owner, provided the configuration is consistent and only **one side** manages the link.

Option A – `Student` owns:

```text
Student.courses
    @ManyToMany
    @JoinTable(name="student_course", ...)
          |
          | owns the link
          v
     student_course
          ^
          | mappedBy="courses"
Course.students
    @ManyToMany(mappedBy="courses")
```

Option B – `Course` owns:

```text
Course.students
    @ManyToMany
    @JoinTable(name="student_course", ...)
          |
          | owns the link
          v
     student_course
          ^
          | mappedBy="students"
Student.courses
    @ManyToMany(mappedBy="students")
```

The resulting data in the join table can be identical if the two `@JoinTable` configurations are declared properly.

**Do not choose the owner by "one" vs. "many"** as in a one-to-many relationship; in many-to-many, both sides are "many". There is also no rule requiring the entity created first, with the smaller ID, or on the left side of a diagram to be the owner.

### 3.1. Practical criteria for choosing

| Question | Implication for the decision |
|---|---|
| Where does the business flow usually **add/remove links**? | Choosing the side that the service or aggregate usually manipulates as the owner makes updates more natural |
| Which entity holds the link coordination methods? | Place public helper methods where business responsibility is clearest |
| Is the common API "student enrolls in course" or "course accepts student"? | Helps choose a consistent API; not a hard rule |
| Does the schema already have a join table and FK names? | Keep `@JoinTable` aligned with the schema and running migrations |
| Is one side updated more frequently? | Consider the collection loading cost and concurrency control on that side |
| Does the link carry data such as enrollment date or grade? | An **intermediate entity** may be needed instead of direct `@ManyToMany` |
| Do you need to manage links from both use cases? | Still pick one owner and have the other side **delegate** changes to the owner |

An intuitive direction in the school example is choosing `Student.courses` as the owner because the domain expresses "a student enrolls/withdraws from a course". However, if the model centers on courses and manages capacity via `Course.addStudent(student)`, choosing Course as the owner is completely valid.

More important than "which side to choose" is that **all update operations go through the chosen side** and both collections stay synchronized in memory.

### 3.2. Do not rely on cascade to choose the owner

A side having `cascade = CascadeType.PERSIST` does not automatically make it the owner. Cascade propagates entity lifecycle operations; ownership determines **who writes the join table links**.

Similarly, `fetch = FetchType.LAZY`, `@OrderBy`, and presentation concerns do not determine ownership.

## 4. Complete bidirectional mapping

Below are two entities that can serve as a starting point in an application. They use Jakarta Persistence with field access. Each entity keeps its own `Set` and only allows external code to modify the relationship through helper methods.

### 4.1. `Student` – owning side

```java
package com.example.school.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.JoinTable;
import jakarta.persistence.ManyToMany;
import jakarta.persistence.Table;

import java.util.Collections;
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

@Entity
@Table(name = "student")
public class Student {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "student_code", nullable = false, unique = true)
    private String studentCode;

    @Column(name = "full_name", nullable = false)
    private String fullName;

    @ManyToMany
    @JoinTable(
        name = "student_course",
        joinColumns = @JoinColumn(name = "student_id"),
        inverseJoinColumns = @JoinColumn(name = "course_id")
    )
    private Set<Course> courses = new HashSet<>();

    protected Student() {
        // Constructor required by JPA.
    }

    public Student(String studentCode, String fullName) {
        this.studentCode = Objects.requireNonNull(studentCode);
        this.fullName = Objects.requireNonNull(fullName);
    }

    public Long getId() {
        return id;
    }

    public String getStudentCode() {
        return studentCode;
    }

    public Set<Course> getCourses() {
        return Collections.unmodifiableSet(courses);
    }

    public void enroll(Course course) {
        Objects.requireNonNull(course, "course");

        if (courses.add(course)) {
            course.addStudentInternal(this);
        }
    }

    public void withdraw(Course course) {
        Objects.requireNonNull(course, "course");

        if (courses.remove(course)) {
            course.removeStudentInternal(this);
        }
    }
}
```

Characteristics:

- `Student.courses` carries `@JoinTable`, so it is the **owner**.
- `Set<Course>` represents an unordered link set from a business perspective and avoids duplicate additions according to `Set` semantics.
- `enroll` updates `Student.courses` first, then notifies the `Course.students` side.
- `withdraw` removes from both the owning side and the inverse side.
- `Collections.unmodifiableSet` prevents external code from mutating the collection directly and bypassing the helpers.
- `CascadeType.REMOVE` or `CascadeType.ALL` is not declared: courses exist independently of students.

The code itself does not implement `equals/hashCode` on the entities yet. When using `Set` with entities loaded from different persistence contexts or proxies, the application needs a **consistent equality strategy**; a later section explains this in detail. Within the same persistence context, JPA normally manages a single instance per entity type + ID, so the example works well to demonstrate link operations on managed entities.

### 4.2. `Course` – inverse side

```java
package com.example.school.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.ManyToMany;
import jakarta.persistence.Table;

import java.util.Collections;
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

@Entity
@Table(name = "course")
public class Course {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "course_code", nullable = false, unique = true)
    private String courseCode;

    @Column(name = "title", nullable = false)
    private String title;

    @ManyToMany(mappedBy = "courses")
    private Set<Student> students = new HashSet<>();

    protected Course() {
    }

    public Course(String courseCode, String title) {
        this.courseCode = Objects.requireNonNull(courseCode);
        this.title = Objects.requireNonNull(title);
    }

    public Long getId() {
        return id;
    }

    public String getCourseCode() {
        return courseCode;
    }

    public Set<Student> getStudents() {
        return Collections.unmodifiableSet(students);
    }

    // To support use cases starting from Course:
    public void register(Student student) {
        Objects.requireNonNull(student, "student");
        student.enroll(this); // Delegate to the owning side.
    }

    public void unregister(Student student) {
        Objects.requireNonNull(student, "student");
        student.withdraw(this); // Delegate to the owning side.
    }

    // Only Student.enroll/withdraw call these two methods.
    void addStudentInternal(Student student) {
        students.add(student);
    }

    void removeStudentInternal(Student student) {
        students.remove(student);
    }
}
```

Notably, even though code may start at `course.register(student)`, the method still calls `student.enroll(this)`, which is where **the owner collection is updated**. This forwarding ensures all use cases apply the same link-mutation rule.

The two internal helpers do not call back into `student.enroll()` to avoid infinite recursion.

## 5. Step-by-step: adding a link

Suppose Student 1 and Course 20 already exist in the database.

Inside a transaction:

```java
Student student = entityManager.find(Student.class, 1L);
Course course = entityManager.find(Course.class, 20L);

// The helper method modifies both collections in Java.
student.enroll(course);

// On flush/commit, JPA synchronizes the owning collection.
```

Object graph after `enroll`:

```text
student(id=1)
  courses:
    - course(id=20)
        students:
          - student(id=1)
```

JPA detects the change on the owning attribute `Student.courses` and can issue an equivalent SQL statement:

```sql
INSERT INTO student_course(student_id, course_id)
VALUES (1, 20);
```

The exact SQL statement and execution timing depend on the provider, flush mode, transaction, and existing data. `student.enroll(course)` **only changes Java state immediately**; it does not mean an INSERT statement has already been sent and committed on that line.

### 5.1. Why update both collections?

Because in Java, both references need to tell the same story:

```java
boolean inOwner = student.getCourses().contains(course);
boolean inInverse = course.getStudents().contains(student);

// After a proper helper call, both are expected to be true.
```

If only the owning side is updated, JPA can save the join table properly, but a previously loaded `course.getStudents()` may still not contain the student. That is an **inconsistent object graph** within the same session.

If only the inverse side is updated, the object graph is also inconsistent, and JPA may **not write the join table row** because the owner did not change.

Therefore, helpers must ensure two things:

1. **Persistence correctness:** update the owning collection.
2. **In-memory consistency:** update the corresponding inverse collection.

These two requirements are independent in nature, yet both are needed in a reliable bidirectional mapping.

### 5.2. Creating both entities without cascade

In the mapping example above, `@ManyToMany` configures no cascade. Persist each new entity before the transaction ends:

```java
Student student = new Student("ST-003", "Lê Chi");
Course course = new Course("JDBC", "JDBC căn bản");

entityManager.persist(student);
entityManager.persist(course);

student.enroll(course);

// Within the transaction, JPA handles the write ordering of entities and join table.
// With IDENTITY, the provider may need to INSERT to obtain IDs before
// writing student_course.
```

Because there is no cascade, `persist(student)` does not automatically create an independent `Course` if it has not been persisted. Linking two new unmanaged entities while skipping persist/cascade can lead to transient-state or FK errors.

In services using Spring or Jakarta EE, transactions may be managed by the container/framework; the code snippet only describes entity operations and makes no specific assumption about how transactions are opened/closed.

### 5.3. Checking for duplicate additions

`Set.add(course)` returns `false` when the collection already contains an equal element according to the equality policy. The written helper avoids redundantly updating the inverse side when no new element was added.

However, **`Set` only prevents duplicates in memory via `equals/hashCode`**, not globally across two transactions. A **composite primary key or unique constraint** on `(student_id, course_id)` is required to prevent duplicate pairs in the database.

If two requests simultaneously enroll a student in a course, a race condition can occur. The service must decide how to handle unique violations, concurrency control, or appropriate idempotency logic.

## 6. Step-by-step: removing a link

Suppose Student 1 is no longer taking Course 20:

```java
Student student = entityManager.find(Student.class, 1L);
Course course = entityManager.find(Course.class, 20L);

student.withdraw(course);
```

In Java:

- `student.courses` no longer contains `course`.
- `course.students` no longer contains `student`.

JPA can synchronize with equivalent SQL:

```sql
DELETE FROM student_course
WHERE student_id = 1
  AND course_id = 20;
```

**Not**:

```sql
DELETE FROM course WHERE id = 20;
```

Withdrawing from a course only **deletes the link**, not the course itself. Course 20 may still be used by many other students.

Nor does it automatically delete Student 1. `@ManyToMany` is a relationship between **two entities with independent lifecycles** in this example.

### 6.1. What if only the inverse side is modified?

Misintended code:

```java
// Suppose code allows direct collection manipulation.
course.getMutableStudents().remove(student);

// student.courses has not been modified.
```

With `Student.courses` mapped as the owner, the request to delete the link in the database is not expressed by modifying the inverse collection alone. Even though `course.students` in memory lost the element, the `student_course` row may still exist after commit.

Call:

```java
course.unregister(student);
```

This method delegates to the owner and synchronizes both sides.

### 6.2. What if only the owning side is modified?

```java
student.getMutableCourses().remove(course);
```

The owner changed, so JPA can delete the join row. However, if `course.students` is already loaded, that collection may still contain the student. After refreshing state or opening a new persistence context, the data reflects the database, but **in the current context** code may make decisions based on an incorrect object graph.

Adding/removing via helpers is a simple way to avoid stale/divergent state within the application.

## 7. Relationship between owner, `mappedBy`, and column names

Comparing the concepts side by side:

| Component | Example | Role |
|---|---|---|
| Owning attribute | `Student.courses` | Source of updates for the link set |
| Inverse attribute | `Course.students` | Reverse navigation path in the object graph |
| `mappedBy` | `"courses"` | Java attribute name on the owning side |
| Join table | `student_course` | Table containing the relationship pairs |
| `joinColumns` | `student_id` | FK from the join table to the owning-side entity |
| `inverseJoinColumns` | `course_id` | FK from the join table to the opposite-side entity |
| Primary key/unique | `(student_id, course_id)` | Prevents duplicate links in the DB |
| Cascade | E.g., `PERSIST` or `MERGE` | Propagates entity lifecycle operations; does not determine owner |
| Fetch | `LAZY` or `EAGER` | Controls data loading requests; does not determine owner |

Specifically, if you rename the Java field:

```java
// Before:
private Set<Course> courses;

// After:
private Set<Course> enrolledCourses;
```

then the inverse side must change to:

```java
@ManyToMany(mappedBy = "enrolledCourses")
private Set<Student> students;
```

The SQL columns `student_id` and `course_id` do not need to change simply because the Java field name was refactored.

## 8. Why not declare both sides as owners?

A common mistake is writing:

```java
// Student.java
@ManyToMany
@JoinTable(name = "student_course")
private Set<Course> courses;

// Course.java
@ManyToMany
@JoinTable(name = "student_course")
private Set<Student> students;
```

With two annotations lacking `mappedBy`, JPA is given **two independent owning associations**, even though they happen to share the same join table name. This creates conflicting mappings or unexpected SQL operations, depending on the provider and configuration.

Fix by:

- Keeping `@JoinTable` on **one** owning side.
- Having the other side use `@ManyToMany(mappedBy = "...")` pointing accurately to the owner attribute.
- Synchronizing both collections via helpers.

**Do not create an extra `@JoinTable` on the inverse side** for the same bidirectional relationship. If you truly need two distinct many-to-many relationships between the same two entities, give them separate property names and join tables with clear business meanings.

For example, an application might have both `Project.members` and `Project.reviewers` pointing to `Employee`, but those are **two separate relationships**. Each relationship needs its own mapping configuration and join table; do not reuse `mappedBy` arbitrarily.

## 9. `Set`, `List`, and link correctness

### 9.1. Why is `Set` usually chosen?

A "whether a student is enrolled in a course" relationship has **membership** semantics: either present or absent. `Set` fits because:

- Duplicate elements according to `equals` are undesirable.
- Addition/removal can be expressed using `add` and `remove`.
- Enrollment order is not implicitly required.
- It aligns with a unique key on the `(student_id, course_id)` pair.

Example:

```java
private Set<Course> courses = new HashSet<>();
```

However, `Set` only works effectively if **`equals/hashCode` are stable and correct**. If entity equality changes after adding to the Set, `remove` may fail to find the element.

### 9.2. Can `List` be used?

Yes:

```java
@ManyToMany
@JoinTable(name = "student_course", ...)
private List<Course> courses = new ArrayList<>();
```

But you must be clear on the semantics:

- `List` allows duplicate elements at the Java level.
- A `List` without `@OrderColumn` does not implicitly preserve insertion order in a portable manner.
- `@OrderBy` requests sorting based on an entity attribute on read, which differs from storing the position of each link.
- `@OrderColumn` is used for collection mappings when persistent ordering is desired, affecting the schema and SQL.
- Across providers, bag/list collections can cause add/remove operations and fetch joins to behave or perform differently than `Set`.

If the business requirement is simply "enrolled or not", **`Set` and a unique constraint** usually express the meaning more accurately.

### 9.3. Entity equality is a practical issue

Suppose `Course.id` is generated by the database on persist. Before persist, `id == null`; after persist, `id` has a value.

A dangerous implementation:

```java
@Override
public int hashCode() {
    return Objects.hash(id);
}
```

If a Course is added to a `HashSet` before `id` is assigned, and then the ID appears and changes the hash, the object can end up in the wrong bucket. Then:

```java
student.getCourses().contains(course);
student.getCourses().remove(course);
```

may return unexpected results. This bug directly affects link-synchronization helpers.

Some equality design approaches:

- Based on a **unique, stable, and immutable business key** (if it truly meets these criteria).
- Based on the database ID for persisted entities, paired with a stable `hashCode` strategy and proper `null`/proxy handling.
- Using object identity within a clear scope, such as a single persistence context, without assuming comparisons hold across detached instances.

There is no single `equals/hashCode` pattern suitable for every entity, especially with proxies or auto-generated IDs. Avoid generating `equals/hashCode` from **entire relationship collections**.

### 9.4. Do not include both collections in `toString()` or `equals()`

In a bidirectional relationship:

```text
Student.toString()
  -> courses
      -> Course.toString()
          -> students
              -> Student.toString()
                  -> ...
```

There is a risk of infinite recursion, `StackOverflowError`, or triggering cascading lazy loading. Some auto-generated Lombok annotations like `@Data` can include associations in these methods unless explicitly excluded.

Keep `toString` to necessary scalar fields; define equality according to entity identity appropriate for the entity, rather than comparing the entire object graph.

### 9.5. Preserve the persistent collection managed by JPA

After loading an entity, the provider may replace the collection with a wrapper for change tracking. Avoid writing arbitrary setters that replace the entire collection:

```java
public void setCourses(Set<Course> newCourses) {
    this.courses = newCourses; // Easy to skip inverse synchronization.
}
```

Even if the provider still detects changes, this code does not update `Course.students` and can make membership logic, orphan/link tracking, or lazy loading hard to control.

A clearer approach is to call controlled add/remove helpers, or perform set synchronization by diffing elements to add and elements to remove.

## 10. Synchronizing a link set with a new list

Business workflows often do not just add/remove one course, but receive an entire new list of course IDs from the UI:

```json
{
  "studentId": 1,
  "courseIds": [10, 20, 30]
}
```

With JPA, you should not construct dummy entities containing only IDs and replace the entire collection without verifying existence. The service can load the corresponding `Course` instances and apply changes via helpers.

Suppose `desiredCourses` is a `Set<Course>` resolved from IDs within the transaction, and the entities are in the appropriate persistence context:

```java
public void replaceEnrollments(
        Student student,
        Set<Course> desiredCourses
) {
    Set<Course> current = new HashSet<>(student.getCourses());

    for (Course existing : current) {
        if (!desiredCourses.contains(existing)) {
            student.withdraw(existing);
        }
    }

    for (Course desired : desiredCourses) {
        if (!student.getCourses().contains(desired)) {
            student.enroll(desired);
        }
    }
}
```

Meaning:

1. Create a copy `current` to avoid mutating a collection while iterating over it.
2. Remove links no longer in the desired set.
3. Add new links.
4. Keep unchanged links intact.
5. All changes go through helpers, ensuring owner and inverse consistency.

**Condition:** `Course`'s `equals/hashCode` must be suitable for `contains` to work. For entities that are different instances with the same ID, comparing by object identity may not suffice. In many applications, comparing by **stable ID** at the service layer and calling helpers on managed entities is easier to control.

### 10.1. Comparing by ID when receiving API input

A service-layer approach:

```java
Set<Long> desiredIds = new HashSet<>(request.courseIds());

// Step 1: validate IDs, enrollment permissions, and course existence.
// Step 2: load required Courses within the transaction.
// Step 3: compare by Course.id and call enroll/withdraw helpers.
// Step 4: let JPA flush/commit changes on the owning collection.
```

Do not accept arbitrary `Course` objects sent by clients and batch-call `merge` just to build links. The entity manager needs proper references, and the service must enforce permissions and enrollment rules.

### 10.2. Business invariants in synchronization operations

For example, a course has a 30-seat limit, disallows enrollment after a deadline, and only eligible students may join. A pure link-management helper like `enroll` does not resolve those rules.

The service can be structured as:

```java
@Transactional
public void enrollStudent(Long studentId, Long courseId) {
    Student student = studentRepository.findById(studentId)
        .orElseThrow();

    Course course = courseRepository.findById(courseId)
        .orElseThrow();

    enrollmentPolicy.checkAllowed(student, course);

    student.enroll(course);
}
```

This is a Spring Data/JPA illustration; `@Transactional` and repositories are Spring components, not mandatory Jakarta Persistence syntax. Checking seat capacity across multiple concurrent transactions requires an appropriate locking strategy or constraint to avoid exceeding limits, not just `Set.add`.

## 11. Unidirectional vs. bidirectional relationships: is `mappedBy` always needed?

If the application **only needs to query from Student to Course**, it is not strictly necessary to declare `Course.students`.

Unidirectional example:

```java
@Entity
public class Student {

    @Id
    private Long id;

    @ManyToMany
    @JoinTable(
        name = "student_course",
        joinColumns = @JoinColumn(name = "student_id"),
        inverseJoinColumns = @JoinColumn(name = "course_id")
    )
    private Set<Course> courses = new HashSet<>();

    protected Student() {
    }
}
```

In this approach:

- `Student.courses` is the only side declaring the association.
- There is no inverse collection, so **there is no `mappedBy`**.
- No helper is needed to update `Course.students` because that property does not exist.
- The join table is still managed by the `Student.courses` mapping.

**A unidirectional relationship does not change the many-to-many nature in the database.** It simply narrows the navigation paths in the Java model.

Consider **bidirectional** when querying from both sides is a frequent requirement, or business logic needs to maintain both collections. Bidirectional mapping makes navigation convenient, but also increases synchronization responsibility and introduces JSON/`toString` circular-reference risks.

Once both sides exist, never treat them as two independent associations merely because code wants to traverse in both directions.

## 12. Re-choosing the owning side after the system already has data

In theory, you can switch ownership from `Student.courses` to `Course.students`. However, in a running project, you must consider:

- The existing join table name or migration-controlled schema.
- The direction of `joinColumns` and `inverseJoinColumns`.
- FK names, unique constraints, and column ordering.
- Services/helpers currently updating the owning collection.
- Queries, entity graphs, and tests depending on attribute names.
- How the provider tracks collection changes.

Example before switching:

```java
// Student (owner)
@ManyToMany
@JoinTable(
    name = "student_course",
    joinColumns = @JoinColumn(name = "student_id"),
    inverseJoinColumns = @JoinColumn(name = "course_id")
)
private Set<Course> courses;
```

After switching, if you want `Course.students` to become the owner:

```java
// Course (new owner)
@ManyToMany
@JoinTable(
    name = "student_course",
    joinColumns = @JoinColumn(name = "course_id"),
    inverseJoinColumns = @JoinColumn(name = "student_id")
)
private Set<Student> students;

// Student (new inverse)
@ManyToMany(mappedBy = "students")
private Set<Course> courses;
```

**Note the reversed column direction:** on the new Course side, `joinColumns` must reference Course, so it is `course_id`.

If you keep the same table and column names as the old schema, you may not need to alter the join table data. However, code changes the owner and update flows; if mappings auto-generate the schema, omitting explicit configuration may cause the provider to choose different default names.

Treat this as an **application-impacting mapping change** requiring migration or schema verification during release. Do not simply edit `mappedBy` and assume behavior remains unchanged.

## 13. Cascade and deleting related entities

### 13.1. Cascade differs from ownership

JPA cascade types such as `PERSIST`, `MERGE`, `REMOVE`, `REFRESH`, and `DETACH` are used to propagate lifecycle operations to related entities.

Example:

```java
@ManyToMany(cascade = {
    CascadeType.PERSIST,
    CascadeType.MERGE
})
private Set<Course> courses;
```

This configuration allows propagating persist/merge in appropriate cases. It **does not** make this side the owner if it is already marked with `mappedBy`, nor does it mean adding elements to the inverse collection will write to the join table.

When two entities are independent like `Student` and `Course`, many projects choose **no cascade** or very limited cascade to prevent unintended creations/deletions.

### 13.2. Why avoid `CascadeType.REMOVE` in many-to-many?

Suppose:

```text
Student An  ------+
                  |
                  +------> Course JPA
                  |
Student Bình -----+
```

If Student An is deleted, it makes sense to delete An's `student_course` join rows, not `Course JPA`, because Bình is still enrolled.

If configured as:

```java
@ManyToMany(cascade = CascadeType.ALL)
private Set<Course> courses;
```

`ALL` includes `REMOVE`, which can cause deleting a Student to attempt deleting related Courses. This is dangerous for entities referenced by multiple parties; it can fail due to FKs or corrupt data if the schema allows it.

**Recommendation for two independent entities:** do not cascade remove across a many-to-many relationship. Manage Student and Course lifecycles separately; join table rows are deleted via link operations or entity deletion according to appropriate JPA/DB mechanisms.

### 13.3. `orphanRemoval` does not apply to `@ManyToMany`

`orphanRemoval` is an attribute of mappings like `@OneToOne` and `@OneToMany`; **`@ManyToMany` has no `orphanRemoval` element**.

Removing a Course from `student.courses` means **deleting the relationship**, not "the Course has become an orphan and must be deleted".

If the linked object does not have an independent lifecycle, re-evaluate whether this is truly a many-to-many relationship between two independent entities or whether an association entity should be used.

## 14. When the join table has its own data: use an intermediate entity

In many systems, "course enrollment" is not just an ID pair. It may contain:

- Enrollment timestamp.
- Status: approved, active, cancelled.
- Exam grade.
- Approver.
- Tuition price or change history.

Then the join table has additional attributes:

```sql
CREATE TABLE enrollment (
    student_id BIGINT NOT NULL,
    course_id BIGINT NOT NULL,
    enrolled_at TIMESTAMP NOT NULL,
    status VARCHAR(20) NOT NULL,
    grade VARCHAR(10),

    PRIMARY KEY (student_id, course_id),
    FOREIGN KEY (student_id) REFERENCES student(id),
    FOREIGN KEY (course_id) REFERENCES course(id)
);
```

The `enrollment` table now has **its own business data and rules**. Modeling it as an `Enrollment` entity is usually clearer:

```text
Student (1) ------------ (N) Enrollment (N) ------------ (1) Course
                                |
                                +-- enrolledAt
                                +-- status
                                +-- grade
```

### 14.1. Example `Enrollment` using a composite key

```java
@Embeddable
public class EnrollmentId implements java.io.Serializable {

    private Long studentId;
    private Long courseId;

    protected EnrollmentId() {
    }

    public EnrollmentId(Long studentId, Long courseId) {
        this.studentId = studentId;
        this.courseId = courseId;
    }

    public Long getStudentId() { return studentId; }
    public Long getCourseId() { return courseId; }

    @Override
    public boolean equals(Object obj) {
        if (this == obj) return true;
        if (!(obj instanceof EnrollmentId other)) return false;
        return java.util.Objects.equals(studentId, other.studentId)
            && java.util.Objects.equals(courseId, other.courseId);
    }

    @Override
    public int hashCode() {
        return java.util.Objects.hash(studentId, courseId);
    }
}
```

```java
@Entity
@Table(name = "enrollment")
public class Enrollment {

    @EmbeddedId
    private EnrollmentId id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @MapsId("studentId")
    @JoinColumn(name = "student_id")
    private Student student;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @MapsId("courseId")
    @JoinColumn(name = "course_id")
    private Course course;

    private java.time.Instant enrolledAt;

    @Enumerated(EnumType.STRING)
    private EnrollmentStatus status;

    protected Enrollment() {
    }

    public Enrollment(Student student, Course course) {
        this.student = java.util.Objects.requireNonNull(student);
        this.course = java.util.Objects.requireNonNull(course);
        this.enrolledAt = java.time.Instant.now();
        this.status = EnrollmentStatus.ACTIVE;
        // ID is mapped from associations via @MapsId.
    }
}

enum EnrollmentStatus {
    ACTIVE,
    CANCELLED
}
```

This example focuses on mapping structure. For real applications, properly design composite key initialization/synchronization, entity lifecycles, and helpers on both sides, especially before Student/Course IDs are assigned. `@MapsId` allows key components to be derived from the IDs of the associations.

You can replace the composite key with a surrogate `Long` ID and a `(student_id, course_id)` unique constraint when the business model benefits from it.

### 14.2. Where does ownership reside now?

We no longer use a direct `@ManyToMany`. Instead, there are two relationships:

```java
// In Enrollment
@ManyToOne
@MapsId("studentId")
private Student student;

@ManyToOne
@MapsId("courseId")
private Course course;
```

The `@ManyToOne` fields in `Enrollment` are the owning sides of the links to `Student` and `Course`.

If navigation from Student/Course is needed:

```java
// In Student
@OneToMany(mappedBy = "student")
private Set<Enrollment> enrollments;

// In Course
@OneToMany(mappedBy = "course")
private Set<Enrollment> enrollments;
```

`mappedBy` now points to `Enrollment.student` and `Enrollment.course`, no longer directly to a `Set<Course>`/`Set<Student>`.

**Signal to use an intermediate entity:** when a "link" needs to be searched, approved, graded, historized, or have its status modified as an independent business concept, `Enrollment` is usually more appropriate than pure `@ManyToMany`.

## 15. Transactions and entity state when synchronizing collections

### 15.1. Operating on managed entities

Inside a transaction:

```java
Student student = entityManager.find(Student.class, studentId);
Course course = entityManager.find(Course.class, courseId);

student.enroll(course);

// JPA dirty checking/collection tracking.
// On flush/commit, the join table is synchronized.
```

The provider may manage collections via wrappers, snapshots, or change-tracking mechanisms. Calling `entityManager.persist(student)` again is unnecessary when `student` is already managed.

`flush()` **is not `commit()`**: SQL may have executed inside the transaction, yet the outcome can still be rolled back.

### 15.2. Operating on detached entities

Suppose an entity has detached from the persistence context:

```java
Student detachedStudent = ...; // Obtained from a request/cached object.
detachedStudent.enroll(detachedCourse);
```

Modifying a detached object **does not automatically write to the database**. `merge` can be used to copy state onto a managed instance in appropriate cases, but it is not a safe default for every collection update request.

For an "enroll in course ID 20" operation, a more controllable approach is usually:

1. Within a transaction, find the managed `Student` by ID.
2. Find the managed `Course` or an appropriate reference.
3. Validate permissions and business conditions.
4. Call `student.enroll(course)`.
5. Commit the transaction and handle conflicts/constraints if any occur.

Do not let clients submit a large entity graph and blindly `merge` it, as this can accidentally add/remove multiple links or overwrite properties the client should not modify.

### 15.3. The result of `merge` is a managed instance

If using `merge`:

```java
Student managedStudent = entityManager.merge(detachedStudent);
```

The returned instance is the managed object under the JPA contract; `detachedStudent` remains detached. Handling collections and cascades must align with the mapping; do not treat `merge` as "directly save everything from a DTO".

### 15.4. Deleting an entity and cleaning up the join table

When deleting a Student linked to Courses, the system must ensure join rows no longer reference the deleted Student. The provider may clean up the join table during removal; the DB may also have `ON DELETE CASCADE` if the schema is configured that way.

Determine the deletion policy consistently across the database and JPA provider. **Do not treat deleting a Student as a reason to delete a Course**. Additionally, if native SQL or bulk operations are used to delete, the persistence context may retain stale state and fail to automatically synchronize managed object graphs.

## 16. Concurrency and uniqueness constraints

### 16.1. Two transactions adding the same link concurrently

Suppose two requests try to enroll at the same time:

```text
Transaction A                  Transaction B
-------------------------      -------------------------
Read Student 1                 Read Student 1
Check not in Course 20         Check not in Course 20
Add Course 20 to Set           Add Course 20 to Set
INSERT join row                INSERT join row
COMMIT                         COMMIT or conflict
```

The `Set` in each transaction may both see "not present yet". `Set.contains` alone cannot prevent duplicates in a multi-transaction system.

Required:

- A composite primary key or unique constraint on `(student_id, course_id)`.
- Appropriate handling of uniqueness errors and deciding whether the operation should be idempotent.
- If seat capacity or an aggregate condition must be checked, appropriate transaction isolation/locking to prevent violating invariants.

### 16.2. Does `@Version` automatically solve all race conditions?

Optimistic locking can be configured on an entity:

```java
@Version
private long version;
```

However, the effect of modifying an association collection on the owner's version can depend on the mapping and provider mechanics, especially with bulk SQL or inverse-side changes.

**Do not assume `@Version` alone comprehensively protects the join table from all duplicate inserts and seat-limit violations.** Unique constraints and transaction strategies are still necessary.

### 16.3. Deleting the same link twice

Two requests simultaneously withdrawing a student from the same course may both observe the link as existing. Depending on transaction execution, the second request may see an already modified collection or encounter contention.

The service should define semantics:

- **Idempotent withdrawal:** if the link no longer exists, consider the desired state achieved.
- **Strict validation:** if the enrollment does not exist, return a business error.
- **Audit:** if each cancellation action must be recorded, an intermediate entity with status/history may be more suitable than deleting a plain join row.

This is a business decision, not behavior dictated by `mappedBy`.

## 17. Loading many-to-many data and N+1

### 17.1. `@ManyToMany` defaults to LAZY

If unspecified:

```java
@ManyToMany
private Set<Course> courses;
```

the collection mapping has **`FetchType.LAZY` by default** in JPA. This means collection data is requested to load lazily according to the provider's mechanism; actual SQL timing still depends on the fetch plan, queries, and persistence context.

Do not return entities directly from an API after the transaction closes expecting a serializer to automatically read `courses`. This can cause lazy initialization errors or unexpected queries if the context remains open.

### 17.2. N+1 when iterating over multiple Students

```java
List<Student> students = entityManager.createQuery(
    "select s from Student s",
    Student.class
).getResultList();

for (Student student : students) {
    System.out.println(student.getCourses().size());
}
```

If the provider must load the collection separately for each student, one list query can trigger multiple join-table/course queries. This is a manifestation of **N+1**.

The solution depends on the use case:

- `JOIN FETCH` when the entity graph with its collection is needed, noting row multiplication on join.
- Entity graph to express the fetch plan.
- DTO projection when only a few columns or link counts are needed.
- Aggregate queries like `COUNT` when only the total course count is needed.
- Batch fetching if supported by the provider and suited to the workload.

Example getting only course counts:

```java
List<Object[]> rows = entityManager.createQuery(
    """
    select s.id, count(c)
    from Student s
    left join s.courses c
    group by s.id
    """,
    Object[].class
).getResultList();
```

This query does not need to load entire `Course` entities just to count them. This is an example of **querying for the required data**, separate from the relationship ownership concern.

### 17.3. Fetch join can multiply rows

```java
List<Student> students = entityManager.createQuery(
    """
    select distinct s
    from Student s
    left join fetch s.courses
    where s.id in :ids
    """,
    Student.class
)
.setParameter("ids", List.of(1L, 2L))
.getResultList();
```

A Student with 10 Courses can appear in 10 rows of the SQL result set. JPA/the provider must process these rows to construct the entities and collections. `DISTINCT` in JPQL expresses non-duplicated root entity results; exact SQL/provider handling may vary.

With pagination, collection fetch joins require special care because row multiplication can make SQL limits no longer match the desired number of Students. A common strategy is to paginate Student IDs first, then query the required Courses for those IDs.

Ownership and fetching are two distinct concerns. Switching the owning side is not an automatic way to eliminate N+1.

## 18. API interaction and serialization

An input DTO should express the business request, for example:

```java
public record ReplaceStudentCoursesRequest(
    Set<Long> courseIds
) {
}
```

An output DTO:

```java
public record CourseSummary(
    Long id,
    String courseCode,
    String title
) {
}

public record StudentCourseResponse(
    Long studentId,
    Set<CourseSummary> courses
) {
}
```

DTOs are not JPA entities; they allow the API to control exposed fields. The service is responsible for resolving Course IDs into entities and applying changes via helpers.

Do not return both `Student` and `Course` with bidirectional collections directly to a JSON serializer. That can lead to:

```text
Student
  -> Course
      -> Student
          -> Course
              -> ...
```

Besides infinite loops, serializers can trigger heavy lazy loading or expose data outside the API contract.

Use DTOs or deliberate serialization configurations; do not change `mappedBy` merely to fix JSON circular references.

## 19. Common misconceptions and implementation mistakes

### 19.1. "The parent entity must be the owner"

In many-to-many, there is no "one" side to determine ownership by FK. Either Student or Course can be the owner. Choose based on update flows, schema, and consistency, not declaration order.

### 19.2. "`mappedBy` must equal the join table name"

False. `mappedBy` requires **the Java persistent attribute name** on the owning entity. In the example, `mappedBy = "courses"`, while the join table is named `student_course`.

### 19.3. "Having `@JoinTable` on both sides is safer"

False. Two sides managing the same association can create conflicting mappings. Only one side owns; the inverse side uses `mappedBy`.

### 19.4. "Adding to the inverse side alone makes JPA write the link"

Not guaranteed. The owning side is the source for updating the join table. Call helpers that ensure both owner and inverse are modified.

### 19.5. "Modifying only the owner makes the application completely consistent"

The database may be updated correctly, but an already-loaded inverse collection in the same context can become stale. Synchronize both sides so business code has a consistent graph.

### 19.6. "`CascadeType.ALL` is a safe default"

No. `ALL` includes `REMOVE`, which can try to delete Courses when deleting a Student. With two independent entities, do not cascade remove merely because a many-to-many exists.

### 19.7. "Removing from the collection deletes the target entity"

No. In a pure many-to-many relationship, removing from the owning collection deletes the **join row**, not the Course or Student.

### 19.8. "`orphanRemoval = true` works on `@ManyToMany`"

No. The `@ManyToMany` annotation has no `orphanRemoval` attribute. If links have their own lifecycle, consider an intermediate entity.

### 19.9. "Using `Set` means the DB will never have duplicate pairs"

No. Two transactions can insert concurrently; a composite PK or unique constraint in the DB is required.

### 19.10. "Every entity with an auto-generated ID can use `Objects.hash(id)`"

Unsafe if an object's hash changes after the ID appears. This breaks `HashSet` membership and removal. Equality must be stable across the entity lifecycle.

### 19.11. "`List` always preserves insertion order in the database"

Not by default. Distinguish between `@OrderBy` and `@OrderColumn`, as well as the business meaning of collection order.

### 19.12. "`@ManyToMany(fetch = EAGER)` runs faster"

Cannot be assumed. EAGER can load huge numbers of rows or trigger secondary selects. Measure SQL and load link collections only when the use case requires it.

### 19.13. "Replacing the entire `Set` with a new Set is the best way to update"

This can break inverse consistency, depend on provider wrappers, or produce unnecessary SQL. Using add/remove helpers, or computing set diffs, is usually clearer.

### 19.14. "`mappedBy` makes the inverse side read-only"

The inverse side can still be used for reading, querying, and maintaining the object graph. It simply does not drive join table changes on write.

### 19.15. "When adding metadata to the join table, just add `@Column` to `@ManyToMany`"

Inappropriate. Direct `@ManyToMany` primarily describes a link between two entities; when the link has its own attributes, an intermediate entity like `Enrollment` with two `@ManyToOne` associations expresses it more completely.

### 19.16. "Just calling `merge` on a detached Student makes all links right"

Not guaranteed. `merge` has rules for cascades, state graphs, and the returned managed object. Services should operate on managed Student and Course instances within a transaction to control specific changes.

## 20. Selection and implementation workflow

When designing a JPA many-to-many relationship, follow this workflow:

1. **Identify business nature:** do both sides have independent lifecycles? Does the link have its own attributes?
2. **Check schema:** which join table, which FKs, and which unique/primary key on the pair?
3. **Decide navigation direction:** is unidirectional sufficient, or is bidirectional required?
4. **Choose the owner:** the side typically responsible for adding/removing links in the service/aggregate.
5. **Declare `@JoinTable` on the owner:** set `joinColumns` and `inverseJoinColumns` properly.
6. **Declare `mappedBy` on the inverse side:** point to the owner's Java attribute name, not SQL column names.
7. **Create synchronizing helper methods:** every add/remove operation must update the owning collection and the corresponding inverse collection.
8. **Choose a collection with fitting semantics:** usually `Set` for membership; build stable equality if needed.
9. **Evaluate cascade:** avoid `REMOVE` between independent entities; do not look for `orphanRemoval` on `@ManyToMany`.
10. **Control transactions and concurrency:** operate on managed entities, protect with PK/unique constraints, and define conflict semantics.
11. **Control fetching and APIs:** avoid returning bidirectional object graphs directly; use projections/DTOs or use-case fetch plans.
12. **If links have their own metadata/lifecycle:** consider replacing `@ManyToMany` with an intermediate entity.

Decision diagram:

```text
                  Two entities linked N:N?
                            |
                            v
           Does the join table have its own attributes/lifecycle?
                    /                 \
                  Yes                  No
                   |                   |
                   v                   v
          Association entity     Direct @ManyToMany
          (two @ManyToOne)             |
                                       v
                            Need bidirectional navigation?
                                /             \
                              No              Yes
                               |               |
                               v               v
                       One side @JoinTable   Choose an owner
                       no mappedBy             |
                                               v
                                  Owner: @JoinTable
                                  Inverse: mappedBy
                                               |
                                               v
                                  Add/remove helpers update
                                  both owning and inverse Sets
                                               |
                                               v
                                  UNIQUE/PK constraint +
                                  transaction + fetch plan
```

## 21. Applied exercises

### Exercise 1: Identify the owning side

```java
@Entity
class Author {
    @ManyToMany
    @JoinTable(
        name = "author_book",
        joinColumns = @JoinColumn(name = "author_id"),
        inverseJoinColumns = @JoinColumn(name = "book_id")
    )
    Set<Book> books = new HashSet<>();
}

@Entity
class Book {
    @ManyToMany(mappedBy = "books")
    Set<Author> authors = new HashSet<>();
}
```

**Question:** Who owns the relationship? What does `mappedBy` point to?

**Answer:** `Author.books` owns the `author_book` join table. `Book.authors` is the inverse side and `mappedBy = "books"` points to the `Author.books` attribute name.

### Exercise 2: Adding a link from the inverse side

A developer writes:

```java
book.getAuthors().add(author);
```

**Question:** Is a row in `author_book` guaranteed to be created?

**Answer:** No, if only the inverse side is modified. You must update the owning collection `author.books` while keeping `book.authors` synchronized. Use a helper like `author.addBook(book)` or `book.addAuthor(author)` that delegates to the owner.

### Exercise 3: Explain `joinColumns` and `inverseJoinColumns`

In `Author.books`:

```java
@JoinTable(
    name = "author_book",
    joinColumns = @JoinColumn(name = "author_id"),
    inverseJoinColumns = @JoinColumn(name = "book_id")
)
```

**Question:** Why is `author_id` in `joinColumns`?

**Answer:** Because `Author` holds the owning attribute. `joinColumns` is the FK in the join table referencing the owning entity; `inverseJoinColumns` points to the target entity `Book`.

### Exercise 4: Switch owner to Book

You want `Book.authors` to become the owner.

**Task:** Update both declarations.

**Suggested answer:**

```java
// Book (new owner)
@ManyToMany
@JoinTable(
    name = "author_book",
    joinColumns = @JoinColumn(name = "book_id"),
    inverseJoinColumns = @JoinColumn(name = "author_id")
)
private Set<Author> authors;

// Author (new inverse)
@ManyToMany(mappedBy = "authors")
private Set<Book> books;
```

You must update helpers and all update flows so they modify `Book.authors` as the primary source.

### Exercise 5: Removing a student from a course

`Student.courses` is the owner. An application calls:

```java
student.withdraw(course);
```

**Question:** Which table should change, and which entities are kept?

**Answer:** Delete the `(student_id, course_id)` pair in the `student_course` table. The `student` and `course` rows remain; the course can continue to be used by other students.

### Exercise 6: Should `CascadeType.ALL` be used?

`Course` has 100 students. Someone proposes:

```java
@ManyToMany(cascade = CascadeType.ALL)
private Set<Course> courses;
```

**Question:** What is the risk when deleting a Student?

**Answer:** `ALL` includes `REMOVE`; the provider might try to delete the Course instead of just deleting the join row. That is inappropriate when Course exists independently and is referenced by other students.

### Exercise 7: Why is a unique constraint needed?

Two requests simultaneously enroll Student 1 in Course 10. Each transaction checks its Set and sees no existing link.

**Question:** Can `Set` prevent duplicate pairs in the DB?

**Answer:** No. Two transactions have separate state. Use a composite PK or `UNIQUE(student_id, course_id)` in the DB, and design the service to handle concurrent operations.

### Exercise 8: Converting many-to-many to an association entity

The `student_course` table gains `enrolled_at` and `grade`.

**Question:** How should it be mapped?

**Answer:** Create an `Enrollment` entity containing the link data and two `@ManyToOne` associations to Student and Course. You can use a composite key via `@EmbeddedId`/`@MapsId` or a surrogate ID with an appropriate unique key.

### Exercise 9: Relationship ordering

The UI needs to display courses by enrollment timestamp. The `Set<Course>` collection has no timestamp metadata.

**Question:** Does `@OrderBy("title")` express this accurately?

**Answer:** No, it sorts by Course's `title` attribute, not by enrollment timestamp. If the timestamp is an attribute of the link, consider `Enrollment.enrolledAt` and query ordered by that field.

### Exercise 10: When is bidirectional mapping not needed?

The application only has a use case to fetch the Roles of a User, and never needs to navigate from Role to its set of Users via the object model.

**Question:** Are `Role.users` and `mappedBy` needed?

**Answer:** Not required. You can use a unidirectional `@ManyToMany` on `User.roles` with `@JoinTable`. The join table still represents many-to-many; avoid creating an inverse collection when unnecessary.

## 22. Core takeaways

- In a bidirectional `@ManyToMany`, **only one side is the owning side**. That side defines `@JoinTable` and manages adding/removing links in the join table.
- The inverse side uses **`mappedBy` pointing to the Java attribute name on the owning side**. It does not point to SQL table or column names.
- **Either side** can be chosen as the owner. The choice should align with business update flows and the schema, and then be applied consistently.
- When modifying a bidirectional relationship, update the **owning collection** so JPA writes the link and the **inverse collection** so the Java object graph is immediately accurate within the transaction.
- **`Set` does not replace a unique constraint**; entity equality must be appropriate when using `HashSet`, especially with auto-generated IDs or detached entities.
- Adding/removing a many-to-many link normally only adds/deletes a **join table row**, without deleting the entity on the opposite side.
- **Do not arbitrarily cascade `REMOVE`** across many-to-many relationships between independent entities; `@ManyToMany` also does not support `orphanRemoval`.
- If the link has its own data or lifecycle, consider an **intermediate entity** like `Enrollment` with two `@ManyToOne` associations.
- Fetch strategies, transactions, concurrency, and DTOs/APIs are separate concerns that must be handled alongside the design without confusing them with ownership.

When making decisions for a many-to-many relationship in JPA, start from **what the join table stores and which business operation changes the foreign key pair**. Then choose an owning attribute, have the other side reference it via `mappedBy`, and implement consistent helpers. This keeps **the schema, Java state, and persistence behavior** accurately representing the same set of links.
