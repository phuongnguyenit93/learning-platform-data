# Unidirectional vs bidirectional associations and the owning side

When mapping entity associations, you need to answer two independent questions: **which directions can Java code navigate** and **which attribute determines the link written to the database**. The first question is about unidirectional/bidirectional navigation; the second is about the owning side of the mapping.

In the **Single-Valued Associations** chapter of Spring Data JPA, this lesson focuses on ManyToOne and OneToOne. Examples use Jakarta Persistence and direct foreign-key mappings. Join-table or shared-primary-key models have their own details, but they do not change the principle of clearly defining navigation directions and the source that writes the link.

## 1. Three concepts that should not be conflated

| Concept | Question | Example |
|---|---|---|
| Cardinality | At most how many target objects can each object link to? | Many Courses share one Instructor |
| Direction | Which direction(s) have a reference to navigate in the object model? | Course knows Instructor, Instructor does not hold Courses |
| Ownership | Which mapping controls the link value written? | `Course.instructor` writes `courses.instructor_id` |

A ManyToOne association can be unidirectional or half of a bidirectional association. A OneToOne association can also be unidirectional or bidirectional.

"Owner" here is not synonymous with:

- The more important object in the business domain.
- The aggregate root.
- The entity passed to `repository.save` first.
- The entity with cascade configured.
- The table created first.

Ownership is a persistence mapping rule. Other business decisions still require separate design.

## 2. What is a unidirectional association?

Example:

```text
Course ──instructor──> Instructor
```

`Course` has an `instructor` attribute. `Instructor` has no `courses` attribute.

Java code can navigate directly:

```java
course.getInstructor();
```

There is no `instructor.getCourses()` call if the `Instructor` class does not declare that method.

This does not mean the database can only join in one direction. SQL can still query Courses by `instructor_id`; a repository can also have a query retrieving an instructor's courses without adding a collection to `Instructor`.

Choose unidirectional when reverse navigation is not important enough to justify maintaining an extra reference. Do not turn every foreign key into a bidirectional association just to make the model look symmetrical.

## 3. Unidirectional ManyToOne example

Suppose an instructor teaches many courses, and each course has one instructor.

Mapping part in `Course`:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "instructor_id", nullable = false)
private Instructor instructor;
```

`Instructor` is an entity with its own primary key and does not need a `Course` collection.

Table model:

```text
instructors
  id                 PRIMARY KEY
  name

courses
  id                 PRIMARY KEY
  title
  instructor_id      FOREIGN KEY -> instructors.id
```

In this foreign-key mapping:

- `Course.instructor` is the owning side.
- `instructor_id` resides in the `courses` table.
- Many rows in `courses` can share the same `instructor_id`.
- Do not add `unique` to `instructor_id` if the business rule truly allows many courses for the same instructor.

ManyToOne represents a single-valued reference on the `Course` side; the bidirectional case uses the OneToMany side as the inverse via `mappedBy`. See [Jakarta Persistence: ManyToOne](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/ManyToOne.html).

The snippets require `jakarta.persistence` imports and belong inside complete project entities.

## 4. Adding the reverse direction does not create a second physical link

If the business genuinely needs `Instructor` to navigate to its Courses, you can add:

```java
@OneToMany(mappedBy = "instructor")
private List<Course> courses = new ArrayList<>();
```

The object model becomes:

```text
Course.instructor ──> Instructor
Course            <── Instructor.courses
```

These are two Java references representing **the same association**. This mapping still needs only the foreign key `courses.instructor_id`.

`mappedBy="instructor"` states that the `Instructor.courses` collection is mapped by the `Course.instructor` attribute on the other side. It does not ask for an `instructors.courses` column or a new foreign key to "navigate backward."

This lesson does not go deep into collection management; the example uses it to clarify the ManyToOne/OneToMany pair. See [OneToMany mappedBy](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/OneToMany.html).

## 5. The owning side controls writing the link

With a bidirectional association, there are two sources of state in memory. JPA needs to know which source determines the link mapping when synchronizing with the database.

In the FK mappings of this lesson:

| Association | Owning side | Inverse side |
|---|---|---|
| Course — Instructor | `Course.instructor` has `JoinColumn` | `Instructor.courses` has `mappedBy` |
| Learner — LearnerProfile | `LearnerProfile.learner` has `JoinColumn` | `Learner.profile` has `mappedBy` |

The inverse side is not "useless" or "SQL-read-only." It provides navigation, can carry fetch/cascade settings, and participates in object-model logic. However, do not treat changing an inverse reference as a substitute for updating the owning attribute when persisting that same link.

The owning side is determined **per association**. One entity can own one association while being the inverse side of another.

## 6. OneToOne: specifying the FK and uniqueness constraint

Suppose:

- A `Learner` has at most one `LearnerProfile`.
- Each `LearnerProfile` must belong to a `Learner`.
- The FK `learner_id` resides on `learner_profiles`.
- `learner_id` must be unique so a `Learner` cannot have two profiles.

Model:

```mermaid
erDiagram
    LEARNERS ||--o| LEARNER_PROFILES : "có hồ sơ"
    LEARNERS {
        bigint id PK
        varchar full_name
    }
    LEARNER_PROFILES {
        bigint id PK
        varchar biography
        bigint learner_id FK,UK
    }
```

This is a bidirectional association in Java, yet the database still uses a single FK.

If `learner_id` is not unique, the schema permits multiple profiles pointing to the same `Learner`. Having OneToOne intent in code alone does not replace checking actual constraints in the deployed schema.

`JoinColumn` describes the join column; for OneToOne or ManyToOne using a direct FK, the column resides on the table of the source entity bearing the mapping. See [JoinColumn API](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/JoinColumn.html).

## 7. Entity Learner is the inverse side

File `Learner.java`:

```java
package com.example.learner;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToOne;
import jakarta.persistence.Table;
import java.util.Objects;

@Entity
@Table(name = "learners")
public class Learner {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "full_name", nullable = false)
    private String fullName;

    @OneToOne(mappedBy = "learner", fetch = FetchType.LAZY)
    private LearnerProfile profile;

    protected Learner() {
    }

    public Learner(String fullName) {
        this.fullName = Objects.requireNonNull(fullName);
    }

    public Long getId() {
        return id;
    }

    public String getFullName() {
        return fullName;
    }

    public LearnerProfile getProfile() {
        return profile;
    }

    public void attachProfile(LearnerProfile profile) {
        Objects.requireNonNull(profile);
        if (this.profile != null && this.profile != profile) {
            throw new IllegalStateException(
                    "Learner already has a profile");
        }
        profile.assignLearner(this);
        this.profile = profile;
    }
}
```

`mappedBy="learner"` points to the `learner` attribute in `LearnerProfile`, not the `learner_id` column name.

The `attachProfile` helper is for attaching an initial profile and keeping both sides consistent. It is not a complete implementation for replacing, transferring, or deleting profiles. Those operations require their own rules and update ordering.

The example uses field access because `Id` and mappings are placed on fields. If the project uses property access, place annotations consistently on getters per the access strategy.

## 8. LearnerProfile is the owning side

File `LearnerProfile.java`:

```java
package com.example.learner;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.OneToOne;
import jakarta.persistence.Table;
import java.util.Objects;

@Entity
@Table(name = "learner_profiles")
public class LearnerProfile {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(length = 1000)
    private String biography;

    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(
            name = "learner_id",
            nullable = false,
            unique = true)
    private Learner learner;

    protected LearnerProfile() {
    }

    public LearnerProfile(String biography) {
        this.biography = biography;
    }

    public Long getId() {
        return id;
    }

    public String getBiography() {
        return biography;
    }

    public Learner getLearner() {
        return learner;
    }

    void assignLearner(Learner learner) {
        Objects.requireNonNull(learner);
        if (this.learner != null && this.learner != learner) {
            throw new IllegalStateException(
                    "Profile already belongs to another learner");
        }
        this.learner = learner;
    }
}
```

The OneToOne pair uses `mappedBy` on the non-owning side to point to the owning attribute. By default there is no cascade; `LAZY` is a requested hint under the JPA contract rather than a guarantee that every situation will never incur an extra query. See [OneToOne API](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/OneToOne.html).

`Learner` may be the center of the business domain while `LearnerProfile` still owns the mapping's FK. There is no need to move the FK into the `learners` table just to make the "owner" name match the aggregate root.

## 9. Why must both sides be synchronized?

Consider three in-memory states:

| State modified | What can the database rely on? | Object graph |
|---|---|---|
| Only `Learner.profile` | Owner `LearnerProfile.learner` is not set properly | Expected link may fail to persist |
| Only `LearnerProfile.learner` | FK has the right source if entity is managed/saved properly | `Learner.profile` may remain null or stale |
| Both | Owner is correct | Bidirectional navigation is consistent |

JPA does not automatically invoke setters to keep two Java fields synchronized right after every assignment in application code.

Conceptual example:

```text
learner.profile = profile
profile.learner = null
```

This is an inconsistent graph. It does not satisfy the mandatory contract of the profile side. A `save` call on `Learner` does not automatically infer all business intent from the inverse reference and fix the FK.

Also avoid the overly strong reverse conclusion: if cascade is present and the owning graph is already valid, calling `save` on the inverse side can still persist/merge related objects. **Ownership and where the `save` call starts are not the same concept.**

Use helpers to protect invariants rather than scattering pairs of setters across controllers/services.

## 10. Saving both entities in one transaction

Example using `EntityManager` inside a transactional service method:

```java
Learner learner = new Learner("Nguyễn An");
LearnerProfile profile =
        new LearnerProfile("Đang học persistence");

learner.attachProfile(profile);

entityManager.persist(learner);
entityManager.persist(profile);
```

No cascade is configured on the two entities, so the example explicitly persists both. Target `Learner` is persisted before the profile referencing it; JPA/the provider still manages SQL and flush timing according to the ID strategy.

With Spring Data JPA, you can use the corresponding repositories within the same `@Transactional` boundary. `save` uses `persist` or `merge` depending on whether the entity is detected as new or existing; it does not change the owning side of the association. See [Spring Data JPA: Persisting Entities](https://docs.spring.io/spring-data/jpa/reference/jpa/entity-persistence.html).

A business operation creating both typically needs a service transaction spanning the calls, rather than treating two independent `save` calls as an atomic unit. See [Spring Data JPA: Transactionality](https://docs.spring.io/spring-data/jpa/reference/jpa/transactions.html).

Do not call `saveAndFlush` after every assignment just to force links to appear. First verify that the owner and entity states are correct.

## 11. Ownership differs from cascade, fetch, and orphan removal

| Mechanism | Decision |
|---|---|
| Ownership | Which attribute writes the link |
| Cascade | Which operations propagate to related objects |
| Fetch | Under what demand related data is loaded |
| Orphan removal | Whether an entity is deleted when removed from a supported association |
| Database constraint | Which values the database accepts |

For example:

- Cascade PERSIST does not fix an owner pointing incorrectly.
- LAZY does not transfer ownership.
- EAGER does not guarantee all data is always fetched in a single JOIN.
- Setting the inverse side to null does not automatically mean DELETE without a suitable deletion policy.
- Cascade REMOVE on ManyToOne to a shared `Instructor` can be a serious business error.

The two example entities intentionally leave `CascadeType.ALL` and `orphanRemoval` disabled. Only add them when the object lifecycle requires them and with tests covering delete/replace behavior.

Bidirectional associations are not automatically more efficient than unidirectional ones. They add navigation capability and add graph-management responsibility. Mapping and fetch options can be checked in [Hibernate ORM: Associations](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#associations).

## 12. Common misconceptions about mappedBy

### mappedBy is not a column name

Correct:

```java
@OneToOne(mappedBy = "learner")
private LearnerProfile profile;
```

Wrong for the presented entities:

```java
@OneToOne(mappedBy = "learner_id")
private LearnerProfile profile;
```

`learner_id` is the column, while `learner` is the Java attribute on the owning side.

### Do not put mappedBy on both sides

If both sides say the association is mapped by the other side, there is no valid owning source for the same association by design.

### Do not put a new JoinColumn on both sides to "make it bidirectional"

For example, `learners.profile_id` and `learner_profiles.learner_id` create two potentially independent FKs rather than two sides of a single association. They can conflict: Learner A points to Profile B while Profile B points to Learner C.

If two independent relationships are truly needed, name them and enforce separate invariants. If you only need bidirectional navigation for one relationship, use owner and `mappedBy` consistently.

### Do not use insertable=false, updatable=false as a synonym

Those are column write-control flags, not a substitute for the inverse concept. A design mapping the same column across multiple attributes must be justified separately to avoid duplicate mappings or two write sources.

## 13. Testing data after flush and clear

Asserting only that `learner.getProfile()` returns the profile right after the helper proves the object graph, not that the FK was saved.

An illustrative integration test:

```java
package com.example.learner;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.boot.test.autoconfigure.orm.jpa.TestEntityManager;

@DataJpaTest
class LearnerRelationshipTest {

    @Autowired
    TestEntityManager entityManager;

    @Test
    void persistsOneRelationshipAndLoadsBothDirections() {
        Learner learner = new Learner("Nguyễn An");
        LearnerProfile profile =
                new LearnerProfile("Đang học persistence");
        learner.attachProfile(profile);

        entityManager.persist(learner);
        entityManager.persist(profile);
        entityManager.flush();

        Long learnerId = learner.getId();
        Long profileId = profile.getId();
        entityManager.clear();

        Learner loadedLearner =
                entityManager.find(Learner.class, learnerId);
        LearnerProfile loadedProfile =
                entityManager.find(LearnerProfile.class, profileId);

        assertNotNull(loadedLearner.getProfile());
        assertNotNull(loadedProfile.getLearner());
        assertEquals(
                profileId,
                loadedLearner.getProfile().getId());
        assertEquals(
                learnerId,
                loadedProfile.getLearner().getId());

        Number storedForeignKey = (Number) entityManager
                .getEntityManager()
                .createNativeQuery(
                        "select learner_id from learner_profiles where id = :id")
                .setParameter("id", profileId)
                .getSingleResult();

        assertEquals(learnerId.longValue(), storedForeignKey.longValue());
    }
}
```

Assume the project has main configuration, scans both entities, and includes data-jpa starter, test starter, and an appropriate test database. IDENTITY must be supported by the database in the example.

@DataJpaTest runs JPA-focused tests according to the test transaction/database configuration. See [DataJpaTest API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/autoconfigure/orm/jpa/DataJpaTest.html).

The test verifies the FK and navigation after a fresh load. It does not guarantee identical SQL counts or lazy behavior across every provider. Important constraint and dialect tests should also run against the target database.

## 14. 1-to-1 and optional constraints are not completely symmetrical

In the example:

- `learner_profiles.learner_id NOT NULL` forces each profile to have a learner.
- `UNIQUE` enforces at most one profile per learner.
- `Learner.profile` can be null because a learner may not have created a profile yet.

An FK on the profile table does not force every `learner` row to have a `profile` row. If business rules require "every learner always has a profile," enforce it via creation workflow, appropriate constraints/models, and transactions; looking at `NOT NULL` on the profile table alone is not enough.

Similarly, an object-graph check in a helper does not replace a `UNIQUE` constraint when two concurrent transactions create profiles for the same learner.

When replacing a profile, DELETE/INSERT ordering or FK updates can hit unique and mandatory constraints. Design that use case explicitly rather than placing arbitrary setters and hoping the provider resolves every conflict automatically.

## 15. Navigation and querying are two different needs

Unidirectional associations still allow repositories to query in reverse using conditions, such as finding Courses by `instructor.id`.

Bidirectional associations are helpful when logic frequently needs to traverse the reverse relationship inside an already managed graph. However, they are not required for every reporting query or list API.

Options:

| Need | Direction to consider |
|---|---|
| Course always needs to know Instructor | Unidirectional ManyToOne may suffice |
| Need paginated Courses for an Instructor | A repository query may fit better than loading a large collection |
| Invariants require managing the whole graph | Bidirectional with consistent helpers |
| API only needs a few fields from both tables | Projection/DTO or appropriate query |
| Too much lazy data outside transactions | Design fetches per use case rather than switching all associations to EAGER |

Do not add a large collection just to replace a query with clear filtering, sorting, and pagination.

## 16. Impact on JSON, equals, and toString

Bidirectional associations create Java reference cycles:

```text
Learner -> LearnerProfile -> Learner -> ...
```

This can cause:

- JSON serializers to loop infinitely without a suitable contract.
- Recursive `toString`.
- `equals`/`hashCode` dragging in the entire graph.
- Unintended lazy access during logging or serialization.

JPA does not decide the API's JSON schema. DTOs help expose only the required fields; JSON annotations serve a different purpose than `mappedBy`.

Do not auto-generate `equals`/`hashCode` or `toString` covering every association just because Lombok is convenient. Correct ownership does not prevent object/API-layer bugs.

## 17. Quick diagnostic table

| Symptom | What to check |
|---|---|
| FK is null even though inverse side was assigned | Was the owner updated? |
| One side of object is right, the other is null | Was a helper synchronizing both sides used? |
| `mappedBy` reports property not found | Was a column name used instead of a Java attribute name? |
| Two unexpected FKs exist | Did both sides declare independent `JoinColumn`s? |
| Transient object exception | Related new entity not yet persisted and lacks suitable cascade? |
| UNIQUE violation | Is one target referenced by multiple 1-to-1 owners? |
| Saving learner does not save profile | Check state, cascade, and explicit persistence |
| Many SELECTs | Fetch plan, N+1, and queries; not automatically caused by ownership |
| Recursive JSON/`toString` | Bidirectional reference cycle and API schema |
| Deleting a Course affects a shared Instructor | Does cascade remove match the lifecycle? |
| In-memory-only test passes but reload fails | Missing flush-clear-load or wrong owner |

Do not switch all associations to cascade ALL or EAGER as a blanket fix for these symptoms. Each mechanism answers a different question.

## 18. Design workflow and practice exercise

When adding an association:

1. Write down cardinality and optionality in business language.
2. Identify the FK table/column and required constraints.
3. Choose the navigation directions genuinely needed in Java.
4. Place the owner according to the chosen mapping.
5. If bidirectional, use `mappedBy` with the exact attribute name.
6. Write helpers to keep the graph consistent.
7. Choose cascade, fetch, and deletion separately per use case.
8. Save within an appropriate transaction.
9. Verify the FK, constraints, and fresh reload.
10. Review API serialization and query patterns.

Practice:

- Sketch unidirectional Course → Instructor.
- Add `Instructor.courses` as an inverse and confirm no second FK is needed.
- Create the Learner/LearnerProfile pair following the example.
- Verify the helper assigns both references.
- Persist, flush, clear, and reload.
- Try creating two profiles for the same learner in a test database to understand UNIQUE.
- Compare a reverse lookup query against adding a reverse reference to the entity.
- List what must change when business rules allow replacing a profile.

The test snippets are practice guidelines, not claims that they have been executed on the reader's environment.

You should be able to explain:

- Why unidirectional/bidirectional is not cardinality?
- Why SQL can still query in reverse when the object model is unidirectional?
- Why an aggregate root can be the inverse side?
- Why `mappedBy` uses a Java attribute name?
- Why updating only the inverse side may fail to persist the expected FK?
- Why a correct owner alone is not enough to keep the object graph consistent?
- Why cascade does not determine ownership?
- Why `NOT NULL` on profile does not force every learner to have a profile?

Proper associations align the object graph, owning mapping, and database constraints. Keeping these three parts distinct helps Spring Data JPA persist links according to business intent and prevents bugs that surface only after flush or the next load.
