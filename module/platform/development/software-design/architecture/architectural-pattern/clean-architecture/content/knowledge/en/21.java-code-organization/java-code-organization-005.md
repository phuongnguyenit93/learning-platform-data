# Naming Interfaces, Interactors, DTOs, Mappers, and Adapters Consistently

In Clean Architecture, class names do more than help you locate files. They indicate **who owns the contract, which responsibility is being fulfilled, and which boundary a data type belongs to**. A Java project can have tidy packages yet remain hard to change when everything is named `CourseService`, `CourseServiceImpl`, `CourseDTO`, and `CourseMapper`: which is the Use Case, which is the API response, and which is the ORM data mapping?

This lesson belongs to the **Java Code Organization** chapter in module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Per the module objective, learners apply Clean Architecture to separate business policies from UI, databases, and frameworks under the **Dependency Rule**; design Entities, Use Cases, boundaries, adapters, composition roots, and dependency tests to make systems easier to refactor. The focus of this lesson is **“Naming interfaces, interactors, DTOs, mappers, and adapters consistently”**.

Examples use **Java 17**, with Spring Web and Spring Data JPA **only on the outer ring**. Domain and Application are plain Java. The goal is not to proliferate classes, but to adopt a naming vocabulary that protects the architecture and reduces code reading time.

## 1. A Naming Vocabulary for an Entire Feature

Example: API `GET /courses/{courseId}` returns only published courses.

| Role | Consistent Name | Meaning When Read |
| --- | --- | --- |
| Input port interface | `GetPublishedCourseUseCase` | Application task exposed to callers |
| Interactor class | `GetPublishedCourseInteractor` | Executes the task, orchestrates policies |
| Output port interface | `LoadCoursePort` | Course-loading capability needed by the Use Case |
| Domain entity | `Course` | Model with business invariants |
| Value Object | `CourseId` | Valid course identifier |
| Application input | `GetPublishedCourseQuery` | Protocol-neutral read request |
| Application output | `PublishedCourseOutput` | Application data permitted for output |
| Application result | `GetPublishedCourseResult` | Found/NotFound/InvalidInput |
| HTTP DTO | `GetPublishedCourseHttpResponse` | Outermost JSON contract |
| HTTP inbound adapter | `GetPublishedCourseController` | Receives request, maps HTTP, and calls input port |
| HTTP mapper | `GetPublishedCourseHttpMapper` | Converts Application output into HTTP DTO |
| Persistence model | `CourseJpaEntity` | Entity managed by ORM |
| Spring Data interface | `JpaCourseRepository` | Technical JPA repository |
| Persistence mapper | `CourseJpaMapper` | Converts ORM data into Domain |
| Persistence outbound adapter | `JpaCourseReaderAdapter` | Implements `LoadCoursePort` using JPA |
| Composition root | `CourseWiringConfiguration` | Binds interfaces to implementations |

**Rule:** prioritize the **business goal name**, add the **architectural role**, and only then add **technology when disambiguation is needed**. Not every name needs all three parts: a Domain Entity only needs the natural name `Course`.

A maintainable formula:

- Input port: verb + target + `UseCase`.
- Interactor: same task name + `Interactor`.
- Output port: capability + `Port`.
- DTO: task or resource name + channel + `Request/Response`.
- Mapper: source/target or boundary name + `Mapper`.
- Adapter: technology + capability + `Adapter`.

There is no need to stretch names into `DefaultJpaCourseReaderAdapterImplService`. Names must be **sufficiently distinct**, not a showcase of every design pattern.

## 2. Choose a Package Structure Reflecting Dependency Direction

~~~text
src/main/java/com/acme/learning/
  domain/course/
    Course.java
    CourseId.java
    CourseStatus.java
    CourseLevel.java
  application/
    port/in/GetPublishedCourseUseCase.java
    port/out/LoadCoursePort.java
    model/GetPublishedCourseQuery.java
    model/PublishedCourseOutput.java
    model/GetPublishedCourseResult.java
    usecase/GetPublishedCourseInteractor.java
  adapter/
    in/web/GetPublishedCourseController.java
    in/web/dto/GetPublishedCourseHttpResponse.java
    in/web/dto/ErrorHttpResponse.java
    in/web/mapper/GetPublishedCourseHttpMapper.java
    out/persistence/jpa/CourseJpaEntity.java
    out/persistence/jpa/JpaCourseRepository.java
    out/persistence/jpa/CourseJpaMapper.java
    out/persistence/jpa/JpaCourseReaderAdapter.java
  bootstrap/CourseWiringConfiguration.java
~~~

~~~mermaid
flowchart TB
    CTRL["GetPublishedCourseController"] --> PORTIN["GetPublishedCourseUseCase"]
    UC["GetPublishedCourseInteractor"] --> PORTIN
    UC --> PORTOUT["LoadCoursePort"]
    UC --> DOMAIN["Course / CourseId"]
    JPA["JpaCourseReaderAdapter"] --> PORTOUT
    JPA --> MAP["CourseJpaMapper"]
    MAP --> DOMAIN
    MAP --> ROW["CourseJpaEntity"]
    CTRL --> HTTPMAP["GetPublishedCourseHttpMapper"]
    HTTPMAP --> OUTPUT["PublishedCourseOutput"]
    ROOT["CourseWiringConfiguration"] --> UC
    ROOT --> JPA
    ROOT --> HTTPMAP
~~~

Arrows indicate **source code dependencies**, not execution order. At runtime, the Interactor calls the port and the JPA adapter executes the query. However, **Application does not import** adapters or Spring Data.

**Are layer-based top-level packages mandatory?** No. Large projects can use `course/domain`, `course/application`, `course/adapter` (feature-first). What stays constant are ownership, role names, and import rules. Global packages like `common/dto` or `utils/mapper` are usually less clear than packages tied to a specific feature and boundary.

## 3. Domain: Distinguish `Course` from `CourseJpaEntity`

Domain Entities are named after the business domain, carrying no suffixes indicating ORM or HTTP.

~~~java
// domain/course/CourseId.java
package com.acme.learning.domain.course;

public record CourseId(String value) {
    public CourseId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("COURSE_ID_REQUIRED");
        }
        value = value.trim();
    }
}
~~~

~~~java
// domain/course/CourseLevel.java
package com.acme.learning.domain.course;

public enum CourseLevel {
    BASIC, INTERMEDIATE, ADVANCED
}
~~~

~~~java
// domain/course/CourseStatus.java
package com.acme.learning.domain.course;

public enum CourseStatus {
    DRAFT, PUBLISHED
}
~~~

~~~java
// domain/course/Course.java
package com.acme.learning.domain.course;

import java.time.Instant;
import java.util.Objects;

public final class Course {
    private final CourseId id;
    private final String title;
    private final CourseLevel level;
    private final CourseStatus status;
    private final int lessonCount;
    private final Instant publishedAt;

    public Course(
            CourseId id, String title, CourseLevel level,
            CourseStatus status, int lessonCount, Instant publishedAt) {
        this.id = Objects.requireNonNull(id);
        this.level = Objects.requireNonNull(level);
        this.status = Objects.requireNonNull(status);
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException("COURSE_TITLE_REQUIRED");
        }
        if (lessonCount < 0) {
            throw new IllegalArgumentException("INVALID_LESSON_COUNT");
        }
        if (status == CourseStatus.PUBLISHED &&
                (lessonCount == 0 || publishedAt == null)) {
            throw new IllegalArgumentException("INVALID_PUBLISHED_COURSE");
        }
        this.title = title;
        this.lessonCount = lessonCount;
        this.publishedAt = publishedAt;
    }

    public boolean isPublished() {
        return status == CourseStatus.PUBLISHED;
    }

    public CourseId id() { return id; }
    public String title() { return title; }
    public CourseLevel level() { return level; }
    public int lessonCount() { return lessonCount; }
    public Instant publishedAt() { return publishedAt; }
}
~~~

The name `CourseId` denotes a **Value Object**, while `Course` represents an Entity. Neither requires `@Entity`, `@Table`, `ResponseEntity`, or SDK clients. The illustrative invariants serve this lesson only; a production system may require richer publishing policies.

**Common pitfall:** `record` is a Java language construct, not automatically a DTO. `CourseId` uses a record yet remains a Value Object. Role is determined by **meaning and boundary**, not by the `record` keyword.

## 4. Input Port, Application Model, and Interactor

Input ports are named after **user goals**, not implementation mechanisms.

~~~java
// application/port/in/GetPublishedCourseUseCase.java
package com.acme.learning.application.port.in;

import com.acme.learning.application.model.GetPublishedCourseQuery;
import com.acme.learning.application.model.GetPublishedCourseResult;

public interface GetPublishedCourseUseCase {
    GetPublishedCourseResult execute(GetPublishedCourseQuery query);
}
~~~

~~~java
// application/model/GetPublishedCourseQuery.java
package com.acme.learning.application.model;

public record GetPublishedCourseQuery(String courseId) {}
~~~

~~~java
// application/model/PublishedCourseOutput.java
package com.acme.learning.application.model;

import com.acme.learning.domain.course.CourseLevel;
import java.time.Instant;

public record PublishedCourseOutput(
        String courseId,
        String title,
        CourseLevel level,
        int lessonCount,
        Instant publishedAt) {}
~~~

~~~java
// application/model/GetPublishedCourseResult.java
package com.acme.learning.application.model;

public sealed interface GetPublishedCourseResult
        permits GetPublishedCourseResult.Found,
                GetPublishedCourseResult.NotFound,
                GetPublishedCourseResult.InvalidInput {
    record Found(PublishedCourseOutput output)
            implements GetPublishedCourseResult {}
    record NotFound() implements GetPublishedCourseResult {}
    record InvalidInput() implements GetPublishedCourseResult {}
}
~~~

Names carry distinct reasons:

- `Query`: input requesting a **read**, not coupled to HTTP.
- `Output`: data permitted to be returned out of the Use Case.
- `Result`: the full set of outcome branches, not just success data.
- `Command`: should be preferred for intent to **mutate state**, such as `PublishCourseCommand`.

### Output Port Needed by the Interactor

~~~java
// application/port/out/LoadCoursePort.java
package com.acme.learning.application.port.out;

import com.acme.learning.domain.course.Course;
import com.acme.learning.domain.course.CourseId;
import java.util.Optional;

public interface LoadCoursePort {
    Optional<Course> loadById(CourseId id);
}
~~~

### Interactor Implements Input Port, Depends on Output Port

~~~java
// application/usecase/GetPublishedCourseInteractor.java
package com.acme.learning.application.usecase;

import com.acme.learning.application.model.*;
import com.acme.learning.application.port.in.GetPublishedCourseUseCase;
import com.acme.learning.application.port.out.LoadCoursePort;
import com.acme.learning.domain.course.Course;
import com.acme.learning.domain.course.CourseId;
import java.util.Objects;
import java.util.Optional;

public final class GetPublishedCourseInteractor
        implements GetPublishedCourseUseCase {
    private final LoadCoursePort courses;

    public GetPublishedCourseInteractor(LoadCoursePort courses) {
        this.courses = Objects.requireNonNull(courses);
    }

    @Override
    public GetPublishedCourseResult execute(
            GetPublishedCourseQuery query) {
        Objects.requireNonNull(query);

        String rawId = query.courseId();
        if (rawId == null || rawId.isBlank()) {
            return new GetPublishedCourseResult.InvalidInput();
        }

        Optional<Course> loaded = courses.loadById(
                new CourseId(rawId));

        if (loaded.isEmpty() || !loaded.get().isPublished()) {
            // Do not disclose that a DRAFT course exists.
            return new GetPublishedCourseResult.NotFound();
        }

        Course course = loaded.get();
        PublishedCourseOutput output = new PublishedCourseOutput(
                course.id().value(),
                course.title(),
                course.level(),
                course.lessonCount(),
                course.publishedAt());

        return new GetPublishedCourseResult.Found(output);
    }
}
~~~

This is a pure Use Case. There is no `@Service`, framework `@Transactional`, `JpaRepository`, or `ResponseEntity` in Application. If SQL is replaced with a remote service, **the Interactor needs no changes**.

Another team might use `GetPublishedCourseHandler` or `GetPublishedCourseService` instead of `Interactor`. However, once `Interactor` is chosen, do not let part of a feature use `*Interactor` and another part use `*ServiceImpl` for the **same role** without deliberate reason.

## 5. Output Ports and Framework Repositories Are Not the Same Thing

`LoadCoursePort` belongs to Application because the Use Case needs the capability to load a Course. `JpaCourseRepository`, on the other hand, is an interface implemented by Spring Data and sits in the adapter.

~~~java
// adapter/out/persistence/jpa/CourseJpaEntity.java
package com.acme.learning.adapter.out.persistence.jpa;

import jakarta.persistence.*;
import java.time.Instant;

@Entity
@Table(name = "courses")
public class CourseJpaEntity {
    @Id
    @Column(name = "course_id")
    private String id;

    @Column(name = "title", nullable = false)
    private String title;

    @Column(name = "level", nullable = false)
    private String level;

    @Column(name = "status", nullable = false)
    private String status;

    @Column(name = "lesson_count", nullable = false)
    private int lessonCount;

    @Column(name = "published_at")
    private Instant publishedAt;

    protected CourseJpaEntity() {}

    public String id() { return id; }
    public String title() { return title; }
    public String level() { return level; }
    public String status() { return status; }
    public int lessonCount() { return lessonCount; }
    public Instant publishedAt() { return publishedAt; }
}
~~~

~~~java
// adapter/out/persistence/jpa/JpaCourseRepository.java
package com.acme.learning.adapter.out.persistence.jpa;

import org.springframework.data.jpa.repository.JpaRepository;

public interface JpaCourseRepository
        extends JpaRepository<CourseJpaEntity, String> {}
~~~

The mapper distinguishes **source and target**; it does not run SQL itself or decide publication visibility.

~~~java
// adapter/out/persistence/jpa/CourseJpaMapper.java
package com.acme.learning.adapter.out.persistence.jpa;

import com.acme.learning.domain.course.*;

public final class CourseJpaMapper {
    public Course toDomain(CourseJpaEntity row) {
        return new Course(
                new CourseId(row.id()),
                row.title(),
                CourseLevel.valueOf(row.level()),
                CourseStatus.valueOf(row.status()),
                row.lessonCount(),
                row.publishedAt());
    }
}
~~~

The adapter implements the port, using the mapper within infrastructure boundaries.

~~~java
// adapter/out/persistence/jpa/JpaCourseReaderAdapter.java
package com.acme.learning.adapter.out.persistence.jpa;

import com.acme.learning.application.port.out.LoadCoursePort;
import com.acme.learning.domain.course.Course;
import com.acme.learning.domain.course.CourseId;
import java.util.Objects;
import java.util.Optional;

public final class JpaCourseReaderAdapter implements LoadCoursePort {
    private final JpaCourseRepository repository;
    private final CourseJpaMapper mapper;

    public JpaCourseReaderAdapter(
            JpaCourseRepository repository, CourseJpaMapper mapper) {
        this.repository = Objects.requireNonNull(repository);
        this.mapper = Objects.requireNonNull(mapper);
    }

    @Override
    public Optional<Course> loadById(CourseId id) {
        return repository.findById(id.value())
                .map(mapper::toDomain);
    }
}
~~~

**Why all three names?**

| Name | Responsibility |
| --- | --- |
| `JpaCourseRepository` | Spring Data access to `CourseJpaEntity` |
| `CourseJpaMapper` | Reconstructs Domain `Course` from JPA entity |
| `JpaCourseReaderAdapter` | Implements `LoadCoursePort` understood by the Interactor |

If the database contains an invalid enum or invariant violation, the mapper may throw a data error. The adapter/error boundary should not turn that into `NotFound`: that is an **infrastructure or data error**, not a normal business outcome.

## 6. HTTP DTOs and Mappers Have Channel-Specific Names

Application output may hold `CourseLevel.BASIC` and `Instant`. The HTTP contract, meanwhile, expects the string `"beginner"` and an ISO 8601 timestamp. Therefore, the HTTP DTO is **neither** the JPA Entity nor the Application Query.

~~~java
// adapter/in/web/dto/GetPublishedCourseHttpResponse.java
package com.acme.learning.adapter.in.web.dto;

public record GetPublishedCourseHttpResponse(
        String id,
        String title,
        String level,
        int lessonCount,
        String publishedAt) {}
~~~

~~~java
// adapter/in/web/dto/ErrorHttpResponse.java
package com.acme.learning.adapter.in.web.dto;

public record ErrorHttpResponse(String code) {}
~~~

~~~java
// adapter/in/web/mapper/GetPublishedCourseHttpMapper.java
package com.acme.learning.adapter.in.web.mapper;

import com.acme.learning.application.model.PublishedCourseOutput;
import com.acme.learning.adapter.in.web.dto.GetPublishedCourseHttpResponse;

public final class GetPublishedCourseHttpMapper {
    public GetPublishedCourseHttpResponse toResponse(
            PublishedCourseOutput output) {
        String publicLevel = switch (output.level()) {
            case BASIC -> "beginner";
            case INTERMEDIATE -> "intermediate";
            case ADVANCED -> "advanced";
        };

        return new GetPublishedCourseHttpResponse(
                output.courseId(), output.title(), publicLevel,
                output.lessonCount(), output.publishedAt().toString());
    }
}
~~~

The two mappers are clearly distinct:

- `CourseJpaMapper.toDomain(CourseJpaEntity)`: Persistence → Domain.
- `GetPublishedCourseHttpMapper.toResponse(PublishedCourseOutput)`: Application → HTTP.

A bare name like `CourseMapper.map()` is unhelpful when the same feature contains both ORM and HTTP mapping.

### HTTP Controller Calls the Input Port, Not the Concrete Interactor

~~~java
// adapter/in/web/GetPublishedCourseController.java
package com.acme.learning.adapter.in.web;

import com.acme.learning.application.model.*;
import com.acme.learning.application.port.in.GetPublishedCourseUseCase;
import com.acme.learning.adapter.in.web.dto.ErrorHttpResponse;
import com.acme.learning.adapter.in.web.mapper.GetPublishedCourseHttpMapper;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/courses")
public final class GetPublishedCourseController {
    private final GetPublishedCourseUseCase useCase;
    private final GetPublishedCourseHttpMapper mapper;

    public GetPublishedCourseController(
            GetPublishedCourseUseCase useCase,
            GetPublishedCourseHttpMapper mapper) {
        this.useCase = useCase;
        this.mapper = mapper;
    }

    @GetMapping("/{courseId}")
    public ResponseEntity<?> get(@PathVariable String courseId) {
        var result = useCase.execute(
                new GetPublishedCourseQuery(courseId));

        if (result instanceof GetPublishedCourseResult.Found found) {
            return ResponseEntity.ok(
                    mapper.toResponse(found.output()));
        }

        if (result instanceof GetPublishedCourseResult.InvalidInput) {
            return ResponseEntity.badRequest()
                    .body(new ErrorHttpResponse("INVALID_COURSE_ID"));
        }

        return ResponseEntity.status(404)
                .body(new ErrorHttpResponse("COURSE_NOT_FOUND"));
    }
}
~~~

The name `Controller` suffices to denote the inbound HTTP adapter; there is no need for `GetPublishedCourseHttpControllerAdapterImpl`. For small endpoints, Response DTOs can be mapped by a pure function right inside the adapter; **a separate Mapper class per endpoint is not mandatory**. The example uses an independent mapper to illustrate naming when responsibilities are separated.

## 7. Composition Root Binds Interfaces to Implementations

~~~java
// bootstrap/CourseWiringConfiguration.java
package com.acme.learning.bootstrap;

import com.acme.learning.application.port.in.GetPublishedCourseUseCase;
import com.acme.learning.application.port.out.LoadCoursePort;
import com.acme.learning.application.usecase.GetPublishedCourseInteractor;
import com.acme.learning.adapter.in.web.mapper.GetPublishedCourseHttpMapper;
import com.acme.learning.adapter.out.persistence.jpa.*;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CourseWiringConfiguration {
    @Bean
    CourseJpaMapper courseJpaMapper() {
        return new CourseJpaMapper();
    }

    @Bean
    LoadCoursePort loadCoursePort(
            JpaCourseRepository repository,
            CourseJpaMapper mapper) {
        return new JpaCourseReaderAdapter(repository, mapper);
    }

    @Bean
    GetPublishedCourseUseCase getPublishedCourseUseCase(
            LoadCoursePort reader) {
        return new GetPublishedCourseInteractor(reader);
    }

    @Bean
    GetPublishedCourseHttpMapper getPublishedCourseHttpMapper() {
        return new GetPublishedCourseHttpMapper();
    }
}
~~~

Spring Data supplies the implementation for `JpaCourseRepository`; the other classes are created by root using `@Bean`. The example avoids putting `@Component` on the Interactor or adapter, preventing **unintentional duplicate bean registration**.

The **Composition Root** is allowed to know inner interfaces and outer implementations. Conversely, the Use Case should not read `process.env`, `application.properties`, or pull adapters from `ApplicationContext`.

At this point, we have a complete chain: `Controller → GetPublishedCourseUseCase → Interactor → LoadCoursePort → JpaCourseReaderAdapter → JpaCourseRepository`. Each class name communicates its exact role without needing to inspect ORM configuration right away.

## 8. Java Interfaces: Contract Names Matter More Than an `I` Prefix

In Java, interfaces usually carry **capability** names:

~~~text
GetPublishedCourseUseCase
LoadCoursePort
PaymentCaptureGateway
CertificateNoticeSender
~~~

Prepending `I` as in `IGetPublishedCourseUseCase` is syntactically legal, but **explains responsibility no better** than the names above. Likewise, suffixes like `Interface` or `Api` are unnecessary when packages and architectural suffixes are already clear.

Note an easy point of confusion:

- `GetPublishedCourseUseCase` is an **interface** on the inside.
- `GetPublishedCourseInteractor` is a **class** implementing policy.
- `LoadCoursePort` is an **interface** used by Application.
- `JpaCourseReaderAdapter` is an outer **class** implementing the port.
- `JpaCourseRepository` is also an **interface**, but managed by Spring Data—not an Application port.

**An interface does not automatically mean “inner ring”.** You must check **who owns the need and the API**. An interface extending `JpaRepository` still belongs to the persistence adapter.

A team may adopt the convention `CourseRepository` for an output port and `JpaCourseRepositoryAdapter` for its implementation. That is a valid choice. If you choose `*Port` and `*Interactor`, apply them consistently across the feature; there is no need to rename an entire codebase just to match this example.

## 9. DTOs Must Carry Boundary Context

The name `CourseDTO` typically raises four questions: is it **input** or **output**, from **HTTP** or **Application**, for which **API version**, and is it exposed to external users?

| Need | Reasonable Name | Location |
| --- | --- | --- |
| JSON body to create a course | `CreateCourseHttpRequest` | `adapter.in.web.dto` |
| Application input to create a course | `CreateCourseCommand` | `application.model` |
| Input for public course query | `GetPublishedCourseQuery` | `application.model` |
| Application data allowed for output | `PublishedCourseOutput` | `application.model` |
| Success/failure branches | `GetPublishedCourseResult` | `application.model` |
| JSON response of GET endpoint | `GetPublishedCourseHttpResponse` | `adapter.in.web.dto` |
| Outbound message needing a different contract | `CoursePublishedEventPayload` | Port or message adapter per ownership |

**Do not reuse a single DTO to optimize for “fewer mappers”** if the JSON API, Application model, and DB schema have different reasons to change. Renaming a JSON field from `"id"` to `"courseId"` should not force edits to the Domain Entity.

With a single endpoint and a clear `web.dto` package, a short name like `CourseResponse` may suffice. When multiple endpoints, versions, or channels exist, qualifiers such as `GetPublishedCourseHttpResponse` or `CourseResponseV2` make contracts easy to distinguish.

### DTO and Java `record` Are Two Different Concepts

- `CourseId` is a Value Object written as a `record`.
- `GetPublishedCourseQuery` is an Application input record.
- `GetPublishedCourseHttpResponse` is an HTTP DTO record.
- `CourseJpaEntity` is an ORM class, not a DTO simply because it has getters.

**Role lies in semantics and ownership**, not in a language keyword.

## 10. Mappers: Source–Target Naming, Direction, and Purity

The two mappers in the example do not need a shared superclass:

~~~text
CourseJpaEntity
     │ CourseJpaMapper.toDomain()
     ▼
Course (Domain Entity)
     │ Interactor applies policies
     ▼
PublishedCourseOutput
     │ GetPublishedCourseHttpMapper.toResponse()
     ▼
GetPublishedCourseHttpResponse
~~~

Method naming conventions:

| Conversion | Method Name |
| --- | --- |
| JPA → Domain | `toDomain(CourseJpaEntity)` |
| Domain → JPA, if writing is needed | `toJpaEntity(Course)` |
| HTTP request → Application input | `toQuery(...)` or `toCommand(...)` |
| Application output → HTTP response | `toResponse(PublishedCourseOutput)` |
| Provider response → Application outcome | `toOutcome(...)` |

Methods named `map()` or `convert()` can work when type parameters and packages are crystal clear, but become ambiguous in a class handling multiple mapping directions.

**A mapper's responsibility should be data conversion**, not:

- Querying the DB or accessing lazy associations.
- Authorizing actor permissions per business rules.
- Deciding which courses can be published.
- Sending HTTP requests to a provider.
- Catching all exceptions and returning default results.

If conversion requires data missing from the input, re-examine the Use Case/port contract instead of letting the mapper silently call a Repository.

### Does Automated Mapping Change the Organization?

MapStruct or code generation tools can reduce adapter boilerplate. Still, the interface name `CourseJpaMapper`, methods `toDomain`/`toJpaEntity`, field whitelists, and import directions must stay explicit. Do not let an auto-mapper serialize an entire ORM graph directly over HTTP.

## 11. Naming Adapters When Multiple Implementations Exist

Suppose `LoadCoursePort` has a real database implementation, a cached reader, and a fake:

~~~text
LoadCoursePort
  ├── JpaCourseReaderAdapter
  ├── CachedCourseReaderAdapter
  └── InMemoryCourseReaderAdapter
~~~

Each name expresses its **implementation characteristic**; the Use Case still knows only `LoadCoursePort`.

When two implementations are both registered in Spring, there must be **explicit binding** via qualifiers, profiles, or bean factories. Do not let the Interactor read environment variables to pick one:

~~~java
// COUNTER-EXAMPLE in Application:
if ("memory".equals(System.getenv("COURSE_READER_KIND"))) {
    return new InMemoryCourseReaderAdapter();
}
return new JpaCourseReaderAdapter(...);
~~~

Instead, the Composition Root decides which environment uses which adapter, rejects unsafe configurations, and manages resource lifecycles.

**Do not overuse `Default...`.** `DefaultCourseReaderAdapter` does not explain why it is the default; `JpaCourseReaderAdapter`, `InMemoryCourseReaderAdapter`, or `ReplicaCourseReaderAdapter` usually carry far more information. If something genuinely represents an application default policy, document the rule explicitly.

### Same Interface, Different Guarantees

An adapter reading from a replica may return staler data than the primary. If a Use Case requires read-your-writes or version checks before committing, merely naming it `ReplicaCourseReaderAdapter` while sharing the same contract is not enough. **The port must express consistency requirements**, or the Root must bind an implementation guaranteeing the contract. Good names aid review, but cannot replace behavioral testing.

## 12. Class and Package Naming as the Codebase Scales

With multiple features, group by feature first, boundaries second:

~~~text
com.acme.learning.course/
  domain/
  application/port/in/
  application/port/out/
  application/model/
  application/usecase/
  adapter/in/web/
  adapter/out/persistence/jpa/

com.acme.learning.enrollment/
  domain/
  application/
  adapter/

com.acme.learning.bootstrap/
  CourseWiringConfiguration
  EnrollmentWiringConfiguration
~~~

This keeps code for the same task close together while preserving the **Dependency Rule**.

Avoid catch-all packages:

~~~text
common/dto/
common/mapper/
common/service/
utils/
impl/
model/
~~~

Those packages obscure who owns a model or mapper. A shared module is valuable only when it contains **stable contracts genuinely used by multiple consumers**; do not dump every response DTO into `common.model` merely because there are many endpoints.

In Java multi-module projects (Maven/Gradle), dependency direction can be enforced with module dependencies or ArchUnit: Domain is independent; Application depends on Domain; adapters depend on ports; bootstrap depends on both Application and adapters. Package names support this, though they do not replace it.

## 13. Testing by Name: One Test per Responsibility

**Interactor tests** use a fake `LoadCoursePort`, requiring neither Spring nor a DB:

~~~java
// test: application/usecase/GetPublishedCourseInteractorTest.java
package com.acme.learning.application.usecase;

import com.acme.learning.application.model.*;
import com.acme.learning.application.port.in.GetPublishedCourseUseCase;
import com.acme.learning.application.port.out.LoadCoursePort;
import com.acme.learning.domain.course.*;
import org.junit.jupiter.api.Test;
import java.time.Instant;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.*;

class GetPublishedCourseInteractorTest {

    @Test
    void publishedCourseReturnsFound() {
        LoadCoursePort fake = id -> Optional.of(new Course(
                id, "Clean Architecture",
                CourseLevel.BASIC, CourseStatus.PUBLISHED,
                8, Instant.parse("2026-01-01T00:00:00Z")));

        GetPublishedCourseUseCase useCase =
                new GetPublishedCourseInteractor(fake);

        var result = useCase.execute(
                new GetPublishedCourseQuery("course-42"));

        var found = assertInstanceOf(
                GetPublishedCourseResult.Found.class, result);

        assertEquals("course-42", found.output().courseId());
        assertEquals(8, found.output().lessonCount());
    }

    @Test
    void draftDoesNotExposeExistence() {
        LoadCoursePort fake = id -> Optional.of(new Course(
                id, "Draft", CourseLevel.BASIC,
                CourseStatus.DRAFT, 0, null));

        var useCase = new GetPublishedCourseInteractor(fake);
        var result = useCase.execute(
                new GetPublishedCourseQuery("course-42"));

        assertInstanceOf(
                GetPublishedCourseResult.NotFound.class, result);
    }
}
~~~

**HTTP mapper tests** protect the response contract without needing JPA:

~~~java
// test: adapter/in/web/mapper/GetPublishedCourseHttpMapperTest.java
package com.acme.learning.adapter.in.web.mapper;

import com.acme.learning.application.model.PublishedCourseOutput;
import com.acme.learning.domain.course.CourseLevel;
import org.junit.jupiter.api.Test;
import java.time.Instant;

import static org.junit.jupiter.api.Assertions.*;

class GetPublishedCourseHttpMapperTest {

    @Test
    void mapsApplicationOutputToHttpContract() {
        var mapper = new GetPublishedCourseHttpMapper();
        var dto = mapper.toResponse(new PublishedCourseOutput(
                "course-42", "Clean Architecture",
                CourseLevel.BASIC, 8,
                Instant.parse("2026-01-01T00:00:00Z")));

        assertEquals("beginner", dto.level());
        assertEquals("course-42", dto.id());
        assertEquals("2026-01-01T00:00:00Z", dto.publishedAt());
    }
}
~~~

**Persistence integration tests** verify `CourseJpaMapper` and `JpaCourseReaderAdapter` against a real database/JPA schema. Mocking `JpaCourseRepository` does not prove column names, `Instant` mapping, or real enum mappings are right.

**HTTP contract tests** verify 200/400/404 and JSON fields in an inbound adapter test; do not use HTTP tests as a replacement for Interactor unit tests.

Just by looking at the test name, you know whether it protects **policy**, **mapping**, or **integration**.

## 14. Architecture Tests: Names Must Reflect Real Dependencies

Import checking rules:

~~~text
domain/**       FORBID application/**, adapter/**, bootstrap/**
application/**  FORBID adapter/**, bootstrap/**,
                org.springframework/**, jakarta.persistence/**
adapter/**      ALLOW application/**, domain/** and appropriate frameworks
bootstrap/**    ALLOW domain/**, application/**, adapter/**
~~~

You can use ArchUnit, dependency-cruiser equivalents in other ecosystems, or Gradle/Maven module dependency rules. Good class names with bad imports are still a violation:

~~~java
// COUNTER-EXAMPLE: even though the class is named Interactor, dependencies point outward.
import com.acme.learning.adapter.out.persistence.jpa.JpaCourseReaderAdapter;
import org.springframework.http.ResponseEntity;
~~~

Two additional review checks:

1. **No Service Locator in the core:** Interactors do not call `applicationContext.getBean(...)` or a global resolver.
2. **No semantic leakage:** output ports do not use signatures like `executeSql(query)` when the Use Case only needs `loadById(CourseId)`.

Consistent names help spot problems, but **dependency direction tests** prevent regressions when multiple people edit code simultaneously.

## 15. Common Naming Traps

| Name / Design | Problem | Fix |
| --- | --- | --- |
| `CourseServiceImpl` | Unclear which Use Case it executes | `GetPublishedCourseInteractor` |
| `ICourseRepository` + `CourseRepositoryImpl` | Mostly syntactic repetition | `LoadCoursePort` + `JpaCourseReaderAdapter` |
| `CourseDTO` used in both HTTP and persistence | Mixes different contracts | Separate DTOs per boundary |
| `CourseMapper` used for both JPA and JSON | Unclear source–target | Two qualified mappers |
| `CourseEntity` acting as both Domain and JPA | Mixes business logic and ORM schema | `Course`, `CourseJpaEntity` |
| `JpaCourseRepository` in Application | Framework leak into core | Port owned by Application |
| `CommonUtil` holding formatting and SQL | No clear ownership | Move to appropriate adapters |
| Interactor instantiates JPA adapter itself | Wrong dependency direction | Inject output port |
| `HttpResponse` holds ORM entity | Leaks data/lazy proxies | Whitelist from output model |
| `AdapterImplService` | Many suffixes, little information | Technology + capability name |
| Interfaces for every class solely for DI | Boilerplate without consumers | Create abstractions where contracts need protection |

**Do not maximize name length.** Prioritize distinguishing responsibilities; use packages to supply remaining context.

## 16. Aligning Team Conventions and Renaming Safely

A team can establish a concise “naming glossary”:

- Input port: `*UseCase`, implementation: `*Interactor`.
- Output port: capability name + `Port`.
- Application input: `*Command` for state changes, `*Query` for reads.
- Application output: `*Output`; multi-branch outcome: `*Result`.
- HTTP boundary DTO: `*HttpRequest` / `*HttpResponse`.
- ORM model: `*JpaEntity`; framework repository: `Jpa*Repository`.
- Adapter: technology/source + capability + `Adapter`.
- Mapper: boundary-qualified name and directional methods.
- Composition Root: `*WiringConfiguration` or `*CompositionRoot` in bootstrap.

**This is one example set, not a mandatory Java standard.** Projects using `InputBoundary`, `Handler`, or `CourseReader` can be equally valid. What matters is **choosing one convention and applying it uniformly within a feature**, rather than mixing `GetCourseServiceImpl` and `GetCourseInteractor` for the same role.

Roadmap for renaming in a legacy codebase:

1. Inventory files by **actual responsibility**, not by inferring responsibility from old names alone.
2. Pick a small feature and build an `old name → new name` mapping table.
3. Use IDE rename refactoring to update packages/imports without **simultaneously altering business logic**.
4. Check Spring bean registrations, qualifiers, and reflection/config strings if any.
5. Run the compiler, unit tests, integration/contract tests, and architecture rules per project workflow.
6. Audit public JSON/serialization: renaming a Java record field can **accidentally alter an API contract** if the serializer uses field names.
7. Put conventions into code review templates and apply incrementally, avoiding mass renames lacking test coverage.

## 17. Applied Questions

**A.** `ICourseService` and `CourseServiceImpl` only handle publishing courses. What names are clearer?

*Answer:* `PublishCourseUseCase` for the interface and `PublishCourseInteractor` for the implementation; adjust to the team's agreed vocabulary.

**B.** Two classes are named `CourseEntity`, one in Domain and one annotated with `@Entity`. What should be done?

*Answer:* Name the Domain class `Course`, the persistence class `CourseJpaEntity`, and use a mapper to convert.

**C.** The API returns `level: "beginner"`, while Domain uses `CourseLevel.BASIC`. Where should the conversion live?

*Answer:* In the HTTP adapter/mapper; Domain does not know public JSON enum strings.

**D.** `CourseMapper` both executes SQL and formats responses. What is wrong?

*Answer:* It mixes I/O and presentation. Separate the repository adapter, `CourseJpaMapper`, and `GetPublishedCourseHttpMapper`.

**E.** `GetPublishedCourseInteractor` injects `JpaCourseRepository` directly. Is this valid since it is also an interface?

*Answer:* No. That is an outer-ring Spring Data interface. The Interactor depends on `LoadCoursePort`.

**F.** Adding `InMemoryCourseReaderAdapter` for testing. Must the Interactor change?

*Answer:* No, if it implements the same port. Only swap the binding/fake in tests.

**G.** Must every record in Application end with `DTO`?

*Answer:* No. `Query`, `Command`, `Output`, and `Result` express roles far more accurately.

**H.** Two beans both implement `LoadCoursePort`, and the container resolves arbitrarily. Is this acceptable?

*Answer:* No. Choose explicitly via configuration/qualifiers or separate ports by consistency requirements.

**I.** Renaming `CourseServiceImpl` to `GetPublishedCourseInteractor` while still calling SQL directly. Have we applied Clean Architecture?

*Answer:* Not yet. Naming does not substitute for dependency inversion and boundary testing.

## 18. Pre-Merge Checklist

- [ ] Input port and Interactor names distinguish contract from implementation.
- [ ] Output ports reflect Use-Case needs without leaking SQL/ORM/SDKs.
- [ ] Domain Entities have business names, while JPA Entities carry distinct qualification.
- [ ] Application `Command/Query/Output/Result` differ from HTTP DTOs.
- [ ] Mappers express boundaries and conversion direction without performing I/O.
- [ ] Adapters have names indicating technology/source when multiple implementations exist.
- [ ] Controllers depend only on input ports and do not know concrete Interactors.
- [ ] Composition Root selects implementations; no Service Locator is used in Use Cases.
- [ ] Packages and names are consistent within a feature, with no ownerless `common.dto`.
- [ ] Multiple implementations have explicit bindings/qualifiers, scopes, and contracts.
- [ ] Interactor/mapper unit tests are isolated; integration tests cover JPA/HTTP contracts.
- [ ] Architecture tests prevent Application from importing adapters/Spring/JPA.

## 19. Summary

**Good names are part of architecture** because they point out where contracts and responsibilities live:

- `GetPublishedCourseUseCase` is the input port; `GetPublishedCourseInteractor` is the implementation.
- `LoadCoursePort` is the output port; `JpaCourseReaderAdapter` implements it via JPA.
- `GetPublishedCourseQuery`, `PublishedCourseOutput`, and `GetPublishedCourseResult` are Application models; `GetPublishedCourseHttpResponse` is the outer DTO.
- `Course` is the Domain Entity; `CourseJpaEntity` and `JpaCourseRepository` belong to the persistence adapter.
- `CourseJpaMapper` and `GetPublishedCourseHttpMapper` translate data across **two different boundaries**.
- `CourseWiringConfiguration` is the Composition Root binding interfaces to implementations.

There is no single mandatory set of suffixes for every Java project. Choose names expressing **business goal, architectural role, and technology boundary when needed**, then keep them consistent via code reviews and dependency tests.

**Final Self-Check Question:** Looking solely at **names, packages, and constructors**, can a reader tell who owns an interface, which boundary a DTO belongs to, where a mapper converts from and to, and which adapter is bound in the Composition Root? If so, your Java code organization supports Clean Architecture rather than obscuring it.
