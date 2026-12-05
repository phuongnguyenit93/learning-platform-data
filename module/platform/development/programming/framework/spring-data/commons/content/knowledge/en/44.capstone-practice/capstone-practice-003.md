# Implementing Selective CRUD and Base Interfaces

## 1. Practice Objectives

In a learning management application, not every repository should expose all CRUD operations. Courses might be created, read, and edited, but never deleted directly. Course categories might be read-only in the current application, while updates belong to a separate administrative workflow.

This practice uses Spring Data Commons abstractions to build contracts suited to those needs:

- Create a base interface with only read-by-ID operations.
- Extend it with `save` for repositories permitted to write.
- Use `@NoRepositoryBean` for shared generic interfaces.
- Add derived queries, pagination, and projections on concrete repositories.
- Verify both the API surface and actual store behavior.

The interface design uses Commons abstractions. The illustrative model and integration choose **Spring Data JPA** to provide a concrete execution path. When applying this to another module, replace the mappings and configuration and verify corresponding feature support.

## 2. Finalizing Requirements Before Choosing Parent Interfaces

### 2.1. Desired Contracts

| Repository | Allowed | Not exposed in this contract |
| --- | --- | --- |
| Course | Read by ID, check ID existence, save new/updated, find by code, bounded listing | Delete, delete all, bulk save, unbounded read-all |
| Category | Read by ID, check ID existence, read enabled categories | Save and all delete operations |

For courses, "selective CRUD" here means picking only the required create/read/update capabilities, while deletion is replaced by a business operation to archive the course. A repository is not required to expose all four operation groups just because it accesses data.

Restricting the interface helps callers avoid accidentally invoking out-of-contract operations. It does not replace authorization, database permissions, or data constraints. Another component allowed to use `EntityManager` or a different repository could still write or delete if the system design permits it.

### 2.2. Why Not Extend `CrudRepository` and Ignore Unused Methods?

When extending `CrudRepository`, its CRUD methods become part of the inherited API. Omitting `deleteAll()` from the child interface does not make that method disappear.

Overriding it to throw `UnsupportedOperationException` still leaves the method visible and defers errors until runtime. If the requirement is to prevent consumers from calling that operation through the interface, design a narrow interface from the start.

## 3. Creating the Base Read Interface

```java
import org.springframework.data.repository.NoRepositoryBean;
import org.springframework.data.repository.Repository;

import java.util.Optional;

@NoRepositoryBean
public interface ReadByIdRepository<T, ID> extends Repository<T, ID> {

    Optional<T> findById(ID id);

    boolean existsById(ID id);
}
```

`Repository<T, ID>` is a marker interface. It declares the domain type and ID type without pulling in all methods of `CrudRepository`.

The two methods are copied following the familiar CRUD contract. In modules supporting these core operations, Spring Data can wire them to the repository's base implementation. The application does not need to write a custom lookup-by-ID implementation per entity just because it does not extend the full CRUD interface.

`findById` works with the entity's mapped identifier. Do not assume it is always a regular derived query based on a Java field literally named `id`.

### Role of `@NoRepositoryBean`

The base interface has not fixed concrete domain and ID types. This annotation tells Spring Data not to create a concrete repository bean for it.

This annotation does not create a custom implementation, select a store, or enforce read-only permissions at the database level. Concrete repositories still need to be discovered and instantiated as beans by the module's factory.

## 4. Extending with Save Capability

```java
@NoRepositoryBean
public interface SaveByIdRepository<T, ID>
        extends ReadByIdRepository<T, ID> {

    <S extends T> S save(S entity);
}
```

The generic signature of `save` preserves the contract of accepting a subtype of the domain type and returning the corresponding type. This is an intentional selective copy of a core API method.

Do not preemptively add `delete`, `saveAll`, or `findAll` to the base interface just because some future repository might need them. Shared capabilities should reflect confirmed requirements, avoiding granting every consumer broader access than intended.

Inheritance diagram:

```text
Repository<T, ID>
    -> ReadByIdRepository<T, ID>
        -> SaveByIdRepository<T, ID>
            -> CourseRepository
        -> CategoryRepository
```

The two base interfaces are annotated with `@NoRepositoryBean`. The two concrete repositories fix the types and are instantiated as beans when the store is properly configured.

## 5. Illustrating the Course Model with JPA

### 5.1. Business Status

```java
public enum CourseStatus {
    DRAFT,
    ARCHIVED
}
```

Within this exercise's scope, new courses start in draft status. When no longer active, the application transitions them to `ARCHIVED` instead of exposing direct deletion.

### 5.2. Entity

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;
import jakarta.persistence.Version;

@Entity
@Table(
    name = "course",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_course_code",
        columnNames = "course_code"
    )
)
public class Course {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "course_code", nullable = false, updatable = false)
    private String code;

    @Column(nullable = false)
    private String title;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private CourseStatus status;

    @Version
    private Long version;

    protected Course() {
    }

    public Course(String code, String title) {
        this.code = required(code, "Course code");
        this.title = required(title, "Course title");
        this.status = CourseStatus.DRAFT;
    }

    public void rename(String title) {
        if (status == CourseStatus.ARCHIVED) {
            throw new IllegalStateException("Course is already archived");
        }
        this.title = required(title, "Course title");
    }

    public void archive() {
        this.status = CourseStatus.ARCHIVED;
    }

    private static String required(String value, String label) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(label + " must not be blank");
        }
        return value.strip();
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

    public CourseStatus getStatus() {
        return status;
    }

    public Long getVersion() {
        return version;
    }
}
```

This example uses Jakarta Persistence and Java with its standard string APIs. The ID generation strategy must be supported by the database/provider in the practice environment.

`@Version` in the example is the JPA annotation. Do not swap it with a similarly named annotation from another module and assume the exact same semantics apply.

The unique constraint expresses the non-duplicate code requirement. When managing schema with migrations, create the corresponding constraint in the real schema; do not assume Java annotations always modify a live database automatically.

The code rule here preserves casing after trimming leading and trailing whitespace. If the business requires case-insensitive uniqueness, define normalization and an appropriate datastore constraint rather than merely changing one query to `IgnoreCase`.

## 6. Concrete Repository and List Projection

### 6.1. Projection for List Screens

```java
public interface CourseSummary {
    Long getId();
    String getCode();
    String getTitle();
    CourseStatus getStatus();
}
```

### 6.2. Course Repository

```java
public interface CourseRepository
        extends SaveByIdRepository<Course, Long> {

    Optional<Course> findByCode(String code);

    boolean existsByCode(String code);

    Slice<CourseSummary> findByStatus(
        CourseStatus status,
        Pageable pageable
    );
}
```

Common imports are omitted. In this JPA example, `findByCode`, `existsByCode`, and `findByStatus` are query methods matching Java properties of `Course`.

The Java field name is `code` even though the storage column is named `course_code`. Derived queries must not be written using SQL column names.

`Slice` fits a list requirement that only needs to know whether more items follow. If the product needs an exact total count, choose `Page` along with its corresponding cost and verification. Do not switch types just to avoid a count query when totals remain part of the contract.

There is no unbounded `findAll()` on the interface. Consumers wanting to list courses must use queries designed for list requirements.

Projections must also be verified against real queries and modules. Declaring a projection interface does not guarantee every store reads the exact subset of fields or produces the same query shape.

## 7. Read-Only Repository for Categories

A simple JPA model:

```java
@Entity
public class Category {

    @Id
    private Long id;

    @Column(nullable = false)
    private String name;

    private boolean enabled;

    protected Category() {
    }

    public Category(Long id, String name, boolean enabled) {
        this.id = id;
        this.name = name;
        this.enabled = enabled;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public boolean isEnabled() {
        return enabled;
    }
}
```

```java
public interface CategoryRepository
        extends ReadByIdRepository<Category, Long> {

    List<Category> findByEnabledTrueOrderByNameAsc();
}
```

The category repository does not accept `save` because it does not extend the write-capable base interface. Seeding category data can belong to migrations, an administrative workflow, or separate test fixtures.

The list in this example assumes the category set is small and reasonably bounded by business rules. If that dataset grows large, update the query contract to enforce limits/pagination rather than treating any `List`-returning method as indefinitely safe.

"Read-only" here refers to the repository surface. In JPA, managed objects can still participate in dirty checking if mutated inside an appropriate write transaction. Do not treat the absence of a `save` method as the sole security boundary.

## 8. Service Exposing Business Commands Instead of Arbitrary Operations

### 8.1. DTOs at the Application Boundary

```java
public record CourseDetail(
    Long id,
    String code,
    String title,
    CourseStatus status
) {
    static CourseDetail from(Course course) {
        return new CourseDetail(
            course.getId(),
            course.getCode(),
            course.getTitle(),
            course.getStatus()
        );
    }
}
```

```java
public record CourseListItem(
    Long id,
    String code,
    String title,
    CourseStatus status
) {
}
```

DTOs hold only the values to return, avoiding coupling outer layers directly to entities and persistence resources. For example, `version` is not included in a response captured before flush; if an API needs `version` to detect edits from stale clients, explicitly design when `version` is read and the update contract.

### 8.2. Create, Rename, and Archive

```java
@Service
@Transactional(readOnly = true)
public class CourseService {

    private final CourseRepository courses;

    public CourseService(CourseRepository courses) {
        this.courses = courses;
    }

    @Transactional
    public CourseDetail create(String code, String title) {
        Course saved = courses.save(new Course(code, title));
        return CourseDetail.from(saved);
    }

    public CourseDetail get(Long id) {
        return CourseDetail.from(requiredCourse(id));
    }

    @Transactional
    public CourseDetail rename(Long id, String newTitle) {
        Course course = requiredCourse(id);
        course.rename(newTitle);

        Course saved = courses.save(course);
        return CourseDetail.from(saved);
    }

    @Transactional
    public void archive(Long id) {
        Course course = requiredCourse(id);
        course.archive();
        courses.save(course);
    }

    public Slice<CourseListItem> list(
            CourseStatus status, int page, int size) {
        if (status == null || page < 0 || size < 1 || size > 100) {
            throw new IllegalArgumentException("Invalid filter or pagination parameters");
        }

        Pageable pageable = PageRequest.of(
            page,
            size,
            Sort.by(
                Sort.Order.asc("title"),
                Sort.Order.asc("id")
            )
        );

        return courses.findByStatus(status, pageable)
            .map(summary -> new CourseListItem(
                summary.getId(),
                summary.getCode(),
                summary.getTitle(),
                summary.getStatus()
            ));
    }

    private Course requiredCourse(Long id) {
        return courses.findById(id)
            .orElseThrow(() ->
                new IllegalArgumentException("Course not found"));
    }
}
```

This example uses Spring Framework transactions, assuming the service is invoked through a proxy and an appropriate JPA transaction manager. Imports are omitted.

With JPA, changes to a managed entity can be persisted via dirty checking. The example still calls `save` to demonstrate the write contract being practiced, and uses the returned object rather than assuming every implementation returns the exact input reference.

A write transaction may surface certain errors only at flush or commit time. Callers must handle the outcome of the entire transaction boundary, not treat passing the `save()` line as proof of a successful commit.

The service has no delete method. The `archive` command expresses business intent and performs a controlled state transition. Authorization should be enforced at the appropriate boundary in a real application.

## 9. Constraints and Existence Checks Have Different Roles

`existsByCode` can be used for early feedback in the user experience. However, a check-then-save sequence still has a race window:

```text
A checks code -> not found
B checks code -> not found
A creates course
B also creates course
```

A unique constraint in the datastore is still required to enforce code uniqueness. When translating errors into business messages, accurately distinguish which constraint failed rather than turning every write error into "code already exists".

Similarly, `existsById` followed by `findById` does not guarantee data stays unchanged between calls and incurs an extra round-trip. When you need the object to modify it, reading once with `findById` and handling absence is usually cleaner.

`Version` helps detect concurrent updates under JPA's mechanism. It does not automatically resolve duplicate requests or cross-record invariants. Do not add unconditional retries for every error just because an entity has a version.

## 10. Configuring Repositories and Models for the Chosen Store

An illustrative Spring Boot configuration using JPA:

```java
@Configuration(proxyBeanMethods = false)
@EnableJpaRepositories(
    basePackageClasses = {
        CourseRepository.class,
        CategoryRepository.class
    }
)
@EntityScan(basePackageClasses = {Course.class, Category.class})
class LearningRepositoryConfiguration {
}
```

The configuration class must be loaded via scanning or import. `@EntityScan` is provided by Spring Boot; the package import must match the application version. Datasource, provider, and infrastructure beans must also be configured.

Concrete repositories must not be annotated directly with `@NoRepositoryBean`. The two base interfaces carry that annotation to prevent instantiating incomplete generic beans.

You do not need to add `@Repository` to each interface just for Spring Data to create an implementation when repository scanning is configured properly.

### When the Application Uses Multiple Stores

The base interfaces extend only the common `Repository`, so they do not automatically pick JPA, MongoDB, or another module. If multiple repository factories are present, restrict packages, mappings, and configurations so each repository belongs to the right store.

In the JPA example, `@Entity` and the `@EnableJpaRepositories` scope are the relevant signals. If migrating to a document store, design the corresponding mapping and factory rather than keeping JPA annotations and expecting swapping dependencies alone to suffice.

Selective contracts can be reused in intent, but support for derived queries, projections, transactions, auditing, and versioning must be confirmed for the actual module.

## 11. Verifying the API Surface

The following calls do not belong to the designed contract:

```java
// Lines illustrating compilation errors; do not include in test sources that need to compile.
courseRepository.deleteAll();
courseRepository.saveAll(courses);
courseRepository.findAll();
categoryRepository.save(category);
```

The goal is for errors to be caught when a consumer tries to invoke them through that interface, rather than failing only at runtime.

You can add an API contract test to guard the forbidden method list:

```java
@Test
void doesNotExposeUnboundedOrDestructiveMethods() {
    Set<String> methods = Arrays.stream(CourseRepository.class.getMethods())
        .map(Method::getName)
        .collect(Collectors.toSet());

    assertThat(methods).doesNotContain(
        "delete",
        "deleteById",
        "deleteAll",
        "saveAll",
        "findAll"
    );
}
```

This example uses JUnit Jupiter and AssertJ, with imports omitted. This test protects a specific requirement on the API surface. It does not prove datastore permissions, queries, or transactions, so additional behavioral tests are needed.

If controlled batching is needed later, do not weaken the test and dump every method into the base interface. Identify which repository or capability genuinely needs expansion and define its bounds.

## 12. Integration Testing Copied Methods and Additional Queries

### 12.1. Saving and Re-Reading Through the Selective Interface

In a JPA test with a real repository, `EntityManager`, and appropriate test transaction:

```java
@Test
void savesAndReadsCourseThroughSelectiveContract() {
    Course saved = courses.save(
        new Course("JAVA-101", "Java Fundamentals")
    );
    Long id = saved.getId();

    entityManager.flush();
    entityManager.clear();

    assertThat(courses.findById(id))
        .get()
        .extracting(Course::getCode)
        .isEqualTo("JAVA-101");
}
```

This example uses AssertJ assertions and assumes the test harness has configured beans and schema. Flushing/clearing prevents merely observing an object still cached in the persistence context. This technique belongs to JPA and does not apply verbatim to every store.

Tests should also verify `existsById` for both present and absent IDs. For `findById`, assert empty results per the contract rather than converting absence into a default entity.

### 12.2. Category Fixtures Without Adding `save` to the Repository

Test data can be prepared using separate fixture infrastructure:

```java
@Test
void readsOnlyEnabledCategories() {
    entityManager.persist(new Category(10L, "Backend", true));
    entityManager.persist(new Category(20L, "Legacy", false));
    entityManager.flush();
    entityManager.clear();

    assertThat(categories.findByEnabledTrueOrderByNameAsc())
        .extracting(Category::getName)
        .containsExactly("Backend");
}
```

Using `EntityManager` in tests to seed data does not force the application to expose `save` on `CategoryRepository`. Distinguish test fixture privileges from the repository contract intended for consumers.

### 12.3. Pagination and Projections Require Control Data

Seed more courses than one slice size, including both draft and archived statuses. Add at least two courses with identical titles but different IDs to verify the tie-breaker criterion.

Verify carefully:

- Only the requested status is returned.
- Projection fields hold exact values.
- Ordering follows `title`, then `id`.
- The slice respects the exact limit and `hasNext` is accurate when more data remains.
- Navigating to the next slice neither skips nor duplicates items due to unstable ordering in the test dataset.

Stable ordering does not automatically create a snapshot when data is written concurrently. If a problem requires stronger guarantees across multi-page traversal, specify additional read semantics and an appropriate pagination strategy.

## 13. Testing the Service and Error Scenarios

| Scenario | Expected outcome |
| --- | --- |
| Create valid course | Receives an ID and can be re-read via repository |
| Create duplicate code | Store enforces uniqueness; error handled at appropriate boundary |
| Rename draft course | Saves new title per rules |
| Rename archived course | Rejected per business rules |
| Lookup non-existent ID | Repository returns empty; service applies chosen error policy |
| Negative page or out-of-range size | Service rejects before querying |
| Two concurrent updates | Version checked via actual provider and transaction |
| Base interfaces in scan | Do not produce standalone generic beans |

Service unit tests with mocks can verify orchestration logic, but do not prove the copied `save` is wired to the right base implementation. Integration tests are what verify the module's factory, mappings, and queries.

When testing uniqueness or version errors in JPA, include flush/commit in the observation scope. Do not hardcode a single exception type across all operation paths if they go through different exception translation mechanisms.

If adding auditing as an extension, enable auditing and configure an appropriate actor/time provider. Do not assume adding annotations to the entity alone guarantees metadata appears on every write path.

## 14. Organizing Interfaces by Capability as the Project Grows

The initial design has two clear capabilities: read-by-ID and save. As needs grow, you can introduce dedicated interfaces for meaningful contract groups rather than creating one base repository containing every operation ever requested.

For instance, a filtered listing capability or a fragment for complex query logic should be named after its specific responsibility. Do not declare a custom method with the same name as a CRUD method and assume the framework wires it to the base implementation.

If a custom fragment is needed, verify the inherited interface, discovered implementation, and resolution precedence when signatures overlap. If you only need standard CRUD methods already supported by the module, copying the exact signature into a selective interface is usually simpler than writing a custom implementation.

Do not let a broad write interface become a dependency of a component that only needs reads. Consumers can be designed around a narrower application port when responsibilities need to be restricted at the business layer. Repository abstractions and application ports serve different roles, even though both are Java interfaces.

## 15. Practice Completion Criteria

The practice achieves its objectives when you can demonstrate:

1. Both base interfaces expose only the chosen methods and are annotated with `@NoRepositoryBean`.
2. `CourseRepository` provides read/save plus additional queries without inheriting unintended delete or read-all APIs.
3. `CategoryRepository` exposes no write methods.
4. Real repository proxies execute the copied base operations.
5. Projections and slices return accurate data, ordering, and bounds.
6. The service demonstrates create, rename, and archive behaviors via explicit commands.
7. Uniqueness, versioning, and transaction errors are verified against the store.
8. Scanning configuration does not instantiate base interfaces as beans and does not bind repositories to the wrong store.

These criteria serve as practical guidelines for the implementer. They separate API-surface evidence from data and configuration evidence, helping evaluate concrete results rather than counting how many interfaces were created.

## 16. Extension Exercise

A new team needs to search courses by example, and an administrative task needs batch saving. Not every service should be granted those two capabilities.

Propose:

- Which capabilities belong on a concrete repository and which should become separate capability interfaces.
- Whether `QueryByExampleExecutor` should be exposed or a narrower business API is better.
- Which matchers, projections, and result types the target store supports.
- Which validation, versioning, callback, and auditing rules batch operations must preserve.
- Which consumers may receive the new interface and which tests guard the API surface.

Do not add both Query by Example and `saveAll` to the shared base interface just because one consumer needs them. Extension decisions must follow usage contracts and store capabilities.

## 17. Key Takeaways

Selective CRUD starts from the marker `Repository`, copying only the exact base signatures the application requires. Base interfaces use `@NoRepositoryBean`; concrete repositories fix domain/ID types and add appropriate queries.

A narrow API surface clarifies responsibilities, while correctness of mappings, transactions, versioning, projections, and constraints still requires verification against the module and datastore. A repository omitting delete methods is an API design decision; permission and data guarantees still require appropriate mechanisms at the relevant layers.
