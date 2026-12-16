# Creating a REST Controller, Presenter, and Persistence Adapter for the Same Use Case

A Use Case can be invoked from HTTP, CLI, or a message consumer, while also needing to persist data in a database. Clean Architecture separates three roles: the REST controller translates the HTTP protocol into Application input; the presenter translates the Use Case result into a response suitable for the caller; the persistence adapter translates the storage port into ORM/SQL operations. All three serve the same Use Case, yet belong to different boundaries.

This lesson belongs to the **Practical Case Study** chapter of module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. The module's goal is to separate business policy from UI, database, and framework according to the Dependency Rule. The focus here is **"Creating a REST controller, presenter, and persistence adapter for the same use case"**.

The example uses Java 17, Spring MVC, Spring Data JPA, JUnit 5, and PostgreSQL. The Use Case creates a course via the `POST /api/courses` endpoint.

## 1. View the Whole Flow Before Writing Code

~~~mermaid
flowchart LR
    CLIENT["HTTP client"] --> CTRL["REST Controller"]
    CTRL --> IN["CreateCourseUseCase"]
    IN --> UC["CreateCourseInteractor"]
    UC --> OUT["CourseRepository port"]
    OUT --> DB["JPA persistence adapter"]
    DB --> PG[("PostgreSQL")]
    UC --> OUTPUT["CreateCourseOutputPort"]
    OUTPUT --> PRES["HTTP Presenter"]
    PRES --> CTRL
    CTRL --> CLIENT
~~~

Each component has a distinct responsibility:

| Component | Layer | Responsibility |
| --- | --- | --- |
| REST controller | Inbound adapter | Parse request, validate input, build command, and call input port |
| Input port | Application | Expose the Use Case to actors/adapters |
| Interactor | Application | Orchestrate business rules |
| Output port | Application | Define how the Use Case publishes its result |
| Presenter | Outbound/presentation adapter | Convert response model into HTTP status, headers, and body |
| Repository port | Application | Define the storage capability needed by the Use Case |
| Persistence adapter | Outbound adapter | Map Domain model to ORM/SQL and execute persistence |
| Composition Root | Bootstrap | Wire concrete implementations to ports |

The controller and presenter both belong to the HTTP communication boundary, yet have opposite directions of responsibility. The controller goes into the Use Case; the presenter receives output from the Use Case and constructs the view/HTTP response. The persistence adapter is another adapter serving the storage output port.

## 2. Define the Inner Contracts

Start with the models and interfaces owned by Application. These types do not import Spring MVC, JPA, or PostgreSQL.

The command carries the data needed by the Use Case:

~~~java
// application/model/CreateCourseCommand.java
package com.acme.learning.application.model;

public record CreateCourseCommand(String title, int capacity) {}
~~~

The response model describes the business outcome without containing an HTTP status:

~~~java
// application/model/CreateCourseResponse.java
package com.acme.learning.application.model;

public sealed interface CreateCourseResponse
        permits CreateCourseResponse.Created,
                CreateCourseResponse.DuplicateTitle {
    record Created(String courseId, String title)
            implements CreateCourseResponse {}

    record DuplicateTitle(String normalizedTitle)
            implements CreateCourseResponse {}
}
~~~

Input port and output boundary:

~~~java
// application/port/in/CreateCourseUseCase.java
package com.acme.learning.application.port.in;

import com.acme.learning.application.model.CreateCourseCommand;
import com.acme.learning.application.port.out.CreateCourseOutputPort;

public interface CreateCourseUseCase {
    void execute(
            CreateCourseCommand command,
            CreateCourseOutputPort outputPort);
}
~~~

~~~java
// application/port/out/CreateCourseOutputPort.java
package com.acme.learning.application.port.out;

import com.acme.learning.application.model.CreateCourseResponse;

public interface CreateCourseOutputPort {
    void present(CreateCourseResponse response);
}
~~~

The output port is passed per invocation so the presenter can hold a dedicated response for that request. This avoids a singleton presenter holding mutable response state shared across multiple HTTP requests. In another system, you could use a presenter factory or an output boundary that returns an immutable view model; what matters is never sharing response state across concurrent requests.

The repository port defines the capability to persist a course:

~~~java
// application/port/out/CourseRepository.java
package com.acme.learning.application.port.out;

import com.acme.learning.domain.course.Course;

public interface CourseRepository {
    // Atomic operation: returns false only when the normalized title already exists.
    boolean saveIfTitleAvailable(Course course);
}
~~~

The method name expresses Application's need. It does not expose `JpaRepository`, `EntityManager`, SQL dialects, or database exceptions. The contract requires an atomic operation so two concurrent requests cannot create the same normalized title.

## 3. Place Invariants in the Domain

HTTP validation helps return friendly errors, yet Domain must still protect its own invariants because the Use Case may be called from other adapters.

~~~java
// domain/course/Course.java
package com.acme.learning.domain.course;

import java.util.Locale;
import java.util.UUID;

public final class Course {
    private final String id;
    private final String title;
    private final String normalizedTitle;
    private final int capacity;

    private Course(String id, String title, String normalizedTitle, int capacity) {
        this.id = id;
        this.title = title;
        this.normalizedTitle = normalizedTitle;
        this.capacity = capacity;
    }

    public static Course create(String rawTitle, int capacity) {
        if (rawTitle == null || rawTitle.isBlank()) {
            throw new IllegalArgumentException("TITLE_REQUIRED");
        }
        if (capacity <= 0) {
            throw new IllegalArgumentException("CAPACITY_MUST_BE_POSITIVE");
        }

        String title = rawTitle.strip();
        String normalized = title.toLowerCase(Locale.ROOT);

        return new Course(
                UUID.randomUUID().toString(),
                title,
                normalized,
                capacity);
    }

    public String id() { return id; }
    public String title() { return title; }
    public String normalizedTitle() { return normalizedTitle; }
    public int capacity() { return capacity; }
}
~~~

Title normalization must be consistent between Domain and the database. This example uses lowercase with `Locale.ROOT` after stripping whitespace; if the product requires Unicode normalization, Vietnamese diacritic handling, or other comparison rules, define a single policy and test the same contract on both sides.

## 4. Interactor Executes the Use Case

The interactor depends on two abstractions owned by Application: the repository port and the output port.

~~~java
// application/usecase/CreateCourseInteractor.java
package com.acme.learning.application.usecase;

import com.acme.learning.application.model.*;
import com.acme.learning.application.port.in.CreateCourseUseCase;
import com.acme.learning.application.port.out.CourseRepository;
import com.acme.learning.application.port.out.CreateCourseOutputPort;
import com.acme.learning.domain.course.Course;

public final class CreateCourseInteractor implements CreateCourseUseCase {
    private final CourseRepository courses;

    public CreateCourseInteractor(CourseRepository courses) {
        this.courses = courses;
    }

    @Override
    public void execute(
            CreateCourseCommand command,
            CreateCourseOutputPort outputPort) {
        Course course = Course.create(command.title(), command.capacity());

        boolean saved = courses.saveIfTitleAvailable(course);
        if (!saved) {
            outputPort.present(
                    new CreateCourseResponse.DuplicateTitle(
                            course.normalizedTitle()));
            return;
        }

        outputPort.present(
                new CreateCourseResponse.Created(course.id(), course.title()));
    }
}
~~~

The interactor knows nothing about which URL the request came from, which HTTP status the response needs, or whether data is saved via JPA. It only creates the aggregate, requests persistence via the port, and publishes the result via the output boundary.

If persistence encounters an error other than a duplicate title, the adapter must throw an appropriate exception for the error boundary to handle. Never turn every database exception into `DuplicateTitle`.

## 5. Create the REST Request DTO and Controller

The request DTO belongs to the inbound HTTP adapter. Bean Validation checks the request shape before the Use Case is invoked.

~~~java
// adapter/in/web/CreateCourseHttpRequest.java
package com.acme.learning.adapter.in.web;

import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record CreateCourseHttpRequest(
        @NotBlank(message = "TITLE_REQUIRED")
        @Size(max = 120, message = "TITLE_TOO_LONG")
        String title,

        @NotNull(message = "CAPACITY_REQUIRED")
        @Min(value = 1, message = "CAPACITY_MUST_BE_POSITIVE")
        @Max(value = 5000, message = "CAPACITY_TOO_LARGE")
        Integer capacity) {}
~~~

The response DTO and HTTP error also belong to the adapter:

~~~java
// adapter/in/web/CourseCreatedHttpResponse.java
package com.acme.learning.adapter.in.web;

public record CourseCreatedHttpResponse(String id, String title) {}
~~~

~~~java
// adapter/in/web/ApiErrorResponse.java
package com.acme.learning.adapter.in.web;

public record ApiErrorResponse(String code, String message) {}
~~~

The controller converts the request into a command and instantiates a new presenter per request:

~~~java
// adapter/in/web/CreateCourseController.java
package com.acme.learning.adapter.in.web;

import com.acme.learning.application.model.CreateCourseCommand;
import com.acme.learning.application.port.in.CreateCourseUseCase;
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/courses")
public final class CreateCourseController {
    private final CreateCourseUseCase useCase;

    public CreateCourseController(CreateCourseUseCase useCase) {
        this.useCase = useCase;
    }

    @PostMapping
    public ResponseEntity<?> create(
            @Valid @RequestBody CreateCourseHttpRequest request) {
        var presenter = new CreateCourseHttpPresenter();

        useCase.execute(
                new CreateCourseCommand(request.title(), request.capacity()),
                presenter);

        return presenter.response();
    }
}
~~~

The controller does not call the repository directly, does not instantiate JPA entities, and does not decide whether a course title already exists. Invalid requests are rejected by Spring MVC/Bean Validation before calling the input port. Domain still validates invariants to protect other callers.

## 6. Presenter Maps Results to HTTP Responses

The presenter implements the output boundary defined by Application. It knows HTTP statuses, the `Location` header, and response DTOs; Application knows none of these types.

~~~java
// adapter/in/web/CreateCourseHttpPresenter.java
package com.acme.learning.adapter.in.web;

import com.acme.learning.application.model.CreateCourseResponse;
import com.acme.learning.application.port.out.CreateCourseOutputPort;
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;

public final class CreateCourseHttpPresenter
        implements CreateCourseOutputPort {
    private ResponseEntity<?> response;

    @Override
    public void present(CreateCourseResponse result) {
        if (result instanceof CreateCourseResponse.Created created) {
            response = ResponseEntity
                    .created(URI.create("/api/courses/" + created.courseId()))
                    .body(new CourseCreatedHttpResponse(
                            created.courseId(), created.title()));
            return;
        }

        var duplicate = (CreateCourseResponse.DuplicateTitle) result;
        response = ResponseEntity.status(HttpStatus.CONFLICT)
                .body(new ApiErrorResponse(
                        "COURSE_TITLE_EXISTS",
                        "A course with this title already exists"));
    }

    public ResponseEntity<?> response() {
        if (response == null) {
            throw new IllegalStateException("PRESENTER_HAS_NO_RESPONSE");
        }
        return response;
    }
}
~~~

The presenter is stateful, but it is created per controller invocation so responses are never shared between requests. If a presenter were registered as a singleton bean holding response state in a field, two concurrent requests could overwrite each other's result.

Mapping in this example:

| Application response | HTTP response |
| --- | --- |
| `Created` | `201 Created`, `Location`, JSON with id/title |
| `DuplicateTitle` | `409 Conflict`, stable error code |

The presenter only maps an already-decided result. Determining duplicate titles belongs to the Use Case/persistence contract, not the controller or presenter.

## 7. Persistence Adapter Protects Uniqueness

The persistence adapter translates the Domain model into storage operations. A unique database constraint is the final line of defense against race conditions; checking beforehand with a separate `SELECT` followed by an `INSERT` is insufficient because two requests can both see that the title does not exist yet.

Example PostgreSQL schema:

~~~sql
CREATE TABLE courses (
    id VARCHAR(36) PRIMARY KEY,
    title VARCHAR(120) NOT NULL,
    normalized_title VARCHAR(120) NOT NULL,
    capacity INTEGER NOT NULL CHECK (capacity > 0),
    CONSTRAINT uk_courses_normalized_title UNIQUE (normalized_title)
);
~~~

The JPA repository uses an insert statement that handles conflicts on the specific constraint:

~~~java
// adapter/out/persistence/SpringDataCourseJpaRepository.java
package com.acme.learning.adapter.out.persistence;

import com.acme.learning.adapter.out.persistence.CourseJpaEntity;
import org.springframework.data.jpa.repository.*;
import org.springframework.data.repository.query.Param;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

@Repository
public interface SpringDataCourseJpaRepository
        extends JpaRepository<CourseJpaEntity, String> {

    @Modifying
    @Transactional
    @Query(value = """
        INSERT INTO courses (id, title, normalized_title, capacity)
        VALUES (:id, :title, :normalizedTitle, :capacity)
        ON CONFLICT ON CONSTRAINT uk_courses_normalized_title DO NOTHING
        """, nativeQuery = true)
    int insertIfTitleAvailable(
            @Param("id") String id,
            @Param("title") String title,
            @Param("normalizedTitle") String normalizedTitle,
            @Param("capacity") int capacity);
}
~~~

The JPA entity belongs to the adapter:

~~~java
// adapter/out/persistence/CourseJpaEntity.java
package com.acme.learning.adapter.out.persistence;

import jakarta.persistence.*;

@Entity
@Table(name = "courses", uniqueConstraints =
        @UniqueConstraint(name = "uk_courses_normalized_title",
                columnNames = "normalized_title"))
public class CourseJpaEntity {
    @Id
    private String id;

    @Column(nullable = false, length = 120)
    private String title;

    @Column(name = "normalized_title", nullable = false, length = 120)
    private String normalizedTitle;

    @Column(nullable = false)
    private int capacity;

    protected CourseJpaEntity() {}

    public CourseJpaEntity(
            String id, String title, String normalizedTitle, int capacity) {
        this.id = id;
        this.title = title;
        this.normalizedTitle = normalizedTitle;
        this.capacity = capacity;
    }

    public String id() { return id; }
    public String title() { return title; }
    public String normalizedTitle() { return normalizedTitle; }
    public int capacity() { return capacity; }
}
~~~

The adapter implements the inner port:

~~~java
// adapter/out/persistence/JpaCoursePersistenceAdapter.java
package com.acme.learning.adapter.out.persistence;

import com.acme.learning.application.port.out.CourseRepository;
import com.acme.learning.domain.course.Course;
import org.springframework.stereotype.Repository;

@Repository
public final class JpaCoursePersistenceAdapter implements CourseRepository {
    private final SpringDataCourseJpaRepository repository;

    public JpaCoursePersistenceAdapter(
            SpringDataCourseJpaRepository repository) {
        this.repository = repository;
    }

    @Override
    public boolean saveIfTitleAvailable(Course course) {
        int inserted = repository.insertIfTitleAvailable(
                course.id(),
                course.title(),
                course.normalizedTitle(),
                course.capacity());

        return inserted == 1;
    }
}
~~~

The adapter understands PostgreSQL and Spring Data; the port knows nothing about SQL. The statement returns `1` if the insert succeeded, `0` if it conflicted on that exact constraint. Other database errors still propagate. If using a different database, swap the implementation with the corresponding statement/upsert while preserving the `CourseRepository` contract.

## 8. Wire the Three Adapters at the Composition Root

The Composition Root registers the interactor and persistence adapter. The presenter is instantiated per request in the controller, so it does not need to be registered as a singleton bean.

~~~java
// bootstrap/CourseConfiguration.java
package com.acme.learning.bootstrap;

import com.acme.learning.application.port.in.CreateCourseUseCase;
import com.acme.learning.application.port.out.CourseRepository;
import com.acme.learning.application.usecase.CreateCourseInteractor;
import org.springframework.context.annotation.*;

@Configuration
public class CourseConfiguration {
    @Bean
    CreateCourseUseCase createCourseUseCase(CourseRepository repository) {
        return new CreateCourseInteractor(repository);
    }
}
~~~

Spring injects `JpaCoursePersistenceAdapter` into `CourseRepository` because the adapter implements that port. The REST controller receives `CreateCourseUseCase`. All framework/implementation choices live in the outer ring; Domain and Application never call the container to look up dependencies themselves.

## 9. Test the Use Case with Fake Repository and Output Port

Use Case unit tests need no Spring, JPA, or PostgreSQL. A fake repository simulates the storage contract; a recording output port captures the result published by the interactor.

~~~java
package com.acme.learning.application.usecase;

import com.acme.learning.application.model.*;
import com.acme.learning.application.port.out.*;
import com.acme.learning.domain.course.Course;
import java.util.HashSet;
import java.util.Set;

final class FakeCourseRepository implements CourseRepository {
    private final Set<String> titles = new HashSet<>();
    private final Set<Course> saved = new HashSet<>();

    @Override
    public boolean saveIfTitleAvailable(Course course) {
        if (!titles.add(course.normalizedTitle())) return false;
        saved.add(course);
        return true;
    }

    int savedCount() { return saved.size(); }
}
~~~

~~~java
package com.acme.learning.application.usecase;

import com.acme.learning.application.model.CreateCourseCommand;
import com.acme.learning.application.model.CreateCourseResponse;
import com.acme.learning.application.port.out.CreateCourseOutputPort;
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class CreateCourseInteractorTest {
    private static final class RecordingOutput implements CreateCourseOutputPort {
        CreateCourseResponse response;

        @Override
        public void present(CreateCourseResponse response) {
            this.response = response;
        }
    }

    @Test
    void createsCourseAndPresentsCreatedResult() {
        var repository = new FakeCourseRepository();
        var output = new RecordingOutput();
        var useCase = new CreateCourseInteractor(repository);

        useCase.execute(new CreateCourseCommand("Clean Architecture", 30), output);

        assertInstanceOf(CreateCourseResponse.Created.class, output.response);
        var created = (CreateCourseResponse.Created) output.response;
        assertEquals("Clean Architecture", created.title());
        assertEquals(1, repository.savedCount());
    }

    @Test
    void duplicateTitlePresentsConflictResultAndDoesNotSaveAgain() {
        var repository = new FakeCourseRepository();
        var useCase = new CreateCourseInteractor(repository);
        var firstOutput = new RecordingOutput();
        var secondOutput = new RecordingOutput();

        useCase.execute(new CreateCourseCommand("Clean Architecture", 30),
                firstOutput);
        useCase.execute(new CreateCourseCommand(" CLEAN ARCHITECTURE ", 20),
                secondOutput);

        assertInstanceOf(
                CreateCourseResponse.DuplicateTitle.class, secondOutput.response);
        assertEquals(1, repository.savedCount());
    }
}
~~~

These tests verify Application behavior: the outcome is presented and data is persisted only when the title does not already exist. A fake does not prove the unique constraint works concurrently; that belongs to the persistence integration test.

## 10. Test the Presenter for Status, Headers, and Body

~~~java
package com.acme.learning.adapter.in.web;

import com.acme.learning.application.model.CreateCourseResponse;
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;

class CreateCourseHttpPresenterTest {
    @Test
    void presentsCreatedResultAs201WithLocation() {
        var presenter = new CreateCourseHttpPresenter();

        presenter.present(new CreateCourseResponse.Created(
                "course-42", "Clean Architecture"));

        var response = presenter.response();
        assertEquals(HttpStatus.CREATED, response.getStatusCode());
        assertEquals(
                "/api/courses/course-42",
                response.getHeaders().getLocation().toString());

        var body = assertInstanceOf(
                CourseCreatedHttpResponse.class, response.getBody());
        assertEquals("course-42", body.id());
    }

    @Test
    void presentsDuplicateTitleAs409() {
        var presenter = new CreateCourseHttpPresenter();

        presenter.present(
                new CreateCourseResponse.DuplicateTitle("clean architecture"));

        assertEquals(HttpStatus.CONFLICT, presenter.response().getStatusCode());
        var body = assertInstanceOf(
                ApiErrorResponse.class, presenter.response().getBody());
        assertEquals("COURSE_TITLE_EXISTS", body.code());
    }
}
~~~

Presenter tests do not need to start Spring MVC. They verify that the output boundary is transformed into the right HTTP representation. If the API error schema changes, the presenter test catches the contract change.

## 11. Test the REST Controller via MockMvc

MockMvc tests routing, JSON binding, Bean Validation, and how the controller coordinates with the Use Case. Disable the filter chain in this slice if security is tested in a separate test.

~~~java
package com.acme.learning.adapter.in.web;

import com.acme.learning.application.model.CreateCourseResponse;
import com.acme.learning.application.port.in.CreateCourseUseCase;
import com.acme.learning.application.port.out.CreateCourseOutputPort;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.verifyNoInteractions;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@WebMvcTest(CreateCourseController.class)
@AutoConfigureMockMvc(addFilters = false)
class CreateCourseControllerTest {
    @Autowired
    MockMvc mvc;

    @MockBean
    CreateCourseUseCase useCase;

    @Test
    void validRequestInvokesUseCaseAndReturnsPresenterResponse()
            throws Exception {
        doAnswer(invocation -> {
            CreateCourseOutputPort output = invocation.getArgument(1);
            output.present(new CreateCourseResponse.Created(
                    "course-42", "Clean Architecture"));
            return null;
        }).when(useCase).execute(any(), any());

        mvc.perform(post("/api/courses")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"title":"Clean Architecture","capacity":30}
                    """))
            .andExpect(status().isCreated())
            .andExpect(header().string(
                    "Location", "/api/courses/course-42"))
            .andExpect(jsonPath("$.id").value("course-42"));
    }

    @Test
    void invalidRequestIsRejectedBeforeUseCase() throws Exception {
        mvc.perform(post("/api/courses")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"title":"  ","capacity":0}
                    """))
            .andExpect(status().isBadRequest());

        verifyNoInteractions(useCase);
    }
}
~~~

The valid-request test verifies that the controller passes a per-request output port and returns the response built by the presenter. The invalid-request test verifies that validation runs before the Use Case. On newer Spring Framework versions, replace `@MockBean` with `@MockitoBean` as appropriate for your version.

## 12. Test the Persistence Adapter Against a Real Database

The persistence adapter requires integration tests because a fake repository cannot prove SQL, mapping, transactions, or real unique constraints work.

With PostgreSQL Testcontainers, a test can verify:

~~~gradle
dependencies {
    testImplementation("org.testcontainers:junit-jupiter:<compatible-version>")
    testImplementation("org.testcontainers:postgresql:<compatible-version>")
}
~~~

~~~java
package com.acme.learning.adapter.out.persistence;

import com.acme.learning.domain.course.Course;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase.Replace;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import static org.junit.jupiter.api.Assertions.*;

@DataJpaTest
@AutoConfigureTestDatabase(replace = Replace.NONE)
@Import(JpaCoursePersistenceAdapter.class)
@Testcontainers
class JpaCoursePersistenceAdapterTest {
    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    JpaCoursePersistenceAdapter adapter;

    @Test
    void uniqueNormalizedTitleAllowsOnlyOneInsert() {
        var first = Course.create("Clean Architecture", 30);
        var duplicate = Course.create(" CLEAN ARCHITECTURE ", 20);

        assertTrue(adapter.saveIfTitleAvailable(first));
        assertFalse(adapter.saveIfTitleAvailable(duplicate));
    }
}
~~~

Configure migrations/schema to create the table and named unique constraint as shown in the SQL example. Testcontainers uses real PostgreSQL, so it verifies the exact `ON CONFLICT` syntax. Do not substitute H2 and assume native PostgreSQL SQL is guaranteed to work.

## 13. Common Integration Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Controller calls repository directly | Bypasses Use Case and policies | Controller calls only the input port |
| Presenter is a singleton with mutable response | Concurrent requests overwrite results | Instantiate presenter per request or return immutable model |
| Application returns `ResponseEntity` | Core depends on Spring MVC | Neutral output model; presenter maps to HTTP |
| JPA entity returned directly from API | Persistence model leaks into interface | Presenter builds response DTO |
| Check-then-insert without unique constraint | Race condition creates duplicate records | Unique constraint and atomic insert |
| Every `DataIntegrityViolation` treated as duplicate | Masks other database errors | Map only the specified unique constraint |
| Only unit testing fake repository | Real SQL/schema goes untested | Integration test against a compatible database |
| Controller contains business rules | Rules become coupled to HTTP | Move rules into Domain/Use Case |

## 14. Review Checklist

- [ ] Controller receives HTTP request, validates structure, and builds Application command.
- [ ] Input port and output port belong to Application.
- [ ] Interactor coordinates Domain and the output repository port.
- [ ] Presenter maps response model to status/header/body.
- [ ] Presenter does not share mutable response state across requests.
- [ ] Persistence adapter implements the port and keeps ORM/SQL in the outer ring.
- [ ] Domain invariants remain protected when not invoked through HTTP.
- [ ] Database unique constraint protects against race conditions.
- [ ] Composition Root wires the Use Case and adapters.
- [ ] Unit tests cover the Use Case and Presenter.
- [ ] MockMvc tests cover request binding, validation, and response.
- [ ] Persistence integration test verifies real schema and SQL.

## 15. Summary

A single Use Case can be served by multiple adapters without mixing responsibilities:

- The REST controller translates HTTP into a command and invokes the input port.
- The interactor executes business policy and calls the repository port.
- The presenter translates the response model into an HTTP response.
- The persistence adapter translates the Domain model into database operations.
- The Composition Root wires concrete implementations in the outer ring.

Test the same Use Case across four boundaries: inbound request, business decision, outbound response, and persistence. If you can swap the HTTP framework or database without modifying Domain or Application, the adapters are upholding the Dependency Rule properly.
