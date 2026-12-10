# Đặt tên interface, interactor, DTO, mapper và adapter nhất quán

Trong Clean Architecture, tên class không chỉ giúp tìm file. Nó cho biết **ai sở hữu hợp đồng, trách nhiệm nào đang được thực hiện và kiểu dữ liệu thuộc ranh giới nào**. Một dự án Java có thể chia package rất đẹp nhưng vẫn khó thay đổi khi tất cả đều mang tên `CourseService`, `CourseServiceImpl`, `CourseDTO` và `CourseMapper`: đâu là Use Case, đâu là API response và đâu là mapping dữ liệu ORM?

Bài thuộc chương **Tổ chức mã Java** trong module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Theo mục tiêu module, người học áp dụng Clean Architecture để tách chính sách nghiệp vụ khỏi giao diện, database và framework theo **Dependency Rule**; thiết kế Entity, Use Case, boundary, adapter, composition root và kiểm thử phụ thuộc, giúp hệ thống dễ tái cấu trúc. Trọng tâm bài là **“Đặt tên interface, interactor, DTO, mapper và adapter nhất quán”**.

Ví dụ dùng **Java 17**, Spring Web và Spring Data JPA **chỉ ở vòng ngoài**. Domain và Application là Java thuần. Mục tiêu không phải tạo thật nhiều lớp mà dùng một ngôn ngữ tên gọi giúp bảo vệ kiến trúc và giảm thời gian đọc mã.

## 1. Một từ điển tên cho toàn bộ feature

Ví dụ: API `GET /courses/{courseId}` chỉ trả khóa học đã công bố.

| Vai trò | Tên thống nhất | Ý nghĩa khi đọc |
| --- | --- | --- |
| Input port interface | `GetPublishedCourseUseCase` | Tác vụ Application công bố cho caller |
| Interactor class | `GetPublishedCourseInteractor` | Thực hiện tác vụ, điều phối chính sách |
| Output port interface | `LoadCoursePort` | Năng lực lấy Course mà Use Case cần |
| Domain entity | `Course` | Mô hình với invariant nghiệp vụ |
| Value Object | `CourseId` | Định danh khóa học hợp lệ |
| Application input | `GetPublishedCourseQuery` | Yêu cầu đọc trung lập giao thức |
| Application output | `PublishedCourseOutput` | Dữ liệu Application được phép xuất |
| Application result | `GetPublishedCourseResult` | Found/NotFound/InvalidInput |
| HTTP DTO | `GetPublishedCourseHttpResponse` | Hợp đồng JSON ngoài cùng |
| HTTP inbound adapter | `GetPublishedCourseController` | Nhận request, map HTTP và gọi input port |
| HTTP mapper | `GetPublishedCourseHttpMapper` | Chuyển Application output thành HTTP DTO |
| Persistence model | `CourseJpaEntity` | Entity do ORM quản lý |
| Spring Data interface | `JpaCourseRepository` | Repository kỹ thuật của JPA |
| Persistence mapper | `CourseJpaMapper` | Chuyển dữ liệu ORM thành Domain |
| Persistence outbound adapter | `JpaCourseReaderAdapter` | Thực hiện `LoadCoursePort` bằng JPA |
| Composition root | `CourseWiringConfiguration` | Bind interface với implementation |

**Quy tắc:** ưu tiên **tên mục tiêu nghiệp vụ**, thêm **vai trò kiến trúc**, rồi mới thêm **công nghệ khi cần phân biệt**. Không phải mọi tên đều cần ba phần: Domain Entity chỉ cần tên tự nhiên `Course`.

Một công thức dễ duy trì:

- Input port: động từ + đối tượng + `UseCase`.
- Interactor: cùng tên tác vụ + `Interactor`.
- Output port: năng lực + `Port`.
- DTO: tên tác vụ hoặc tài nguyên + kênh + `Request/Response`.
- Mapper: tên nguồn/đích hoặc boundary + `Mapper`.
- Adapter: công nghệ + năng lực + `Adapter`.

Không cần kéo dài thành `DefaultJpaCourseReaderAdapterImplService`. Tên phải **đủ phân biệt**, không phải trưng bày mọi design pattern.

## 2. Chọn một cấu trúc package phản ánh hướng phụ thuộc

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

Mũi tên là **phụ thuộc mã nguồn**, không phải thứ tự chạy. At runtime, Interactor gọi port và JPA adapter thực thi truy vấn. Nhưng **Application không import** adapter hoặc Spring Data.

**Có bắt buộc dùng package theo tầng?** Không. Dự án lớn có thể dùng `course/domain`, `course/application`, `course/adapter` (feature-first). Điều không đổi là ownership, tên vai trò và quy tắc import. Một package toàn cục `common/dto` hoặc `utils/mapper` thường kém rõ hơn package có feature và boundary cụ thể.

## 3. Domain: phân biệt `Course` với `CourseJpaEntity`

Domain Entity có tên theo nghiệp vụ, không mang hậu tố thể hiện ORM hoặc HTTP.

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

Tên `CourseId` mô tả **Value Object**, còn `Course` biểu diễn Entity. Chúng không cần `@Entity`, `@Table`, `ResponseEntity` hay SDK client. Các invariant minh họa chỉ phục vụ bài học; hệ thống thật có thể cần chính sách công bố phong phú hơn.

**Điểm dễ nhầm:** `record` là cấu trúc ngôn ngữ Java, không mặc định là DTO. `CourseId` dùng record nhưng vẫn là Value Object. Quyết định vai trò phụ thuộc **ý nghĩa và ranh giới**, không phụ thuộc từ khóa `record`.

## 4. Input port, Application model và Interactor

Input port gọi theo **mục tiêu người dùng**, không gọi theo cơ chế triển khai.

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

Tên có lý do khác nhau:

- `Query`: input yêu cầu **đọc**, chưa gắn HTTP.
- `Output`: dữ liệu cho phép trả ra từ Use Case.
- `Result`: tập các nhánh kết quả, không chỉ dữ liệu thành công.
- `Command`: nên ưu tiên cho ý định **thay đổi trạng thái**, như `PublishCourseCommand`.

### Output port mà Interactor cần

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

### Interactor hiện thực input port, phụ thuộc output port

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
            // Không tiết lộ khóa học DRAFT có tồn tại.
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

Đây là một Use Case thuần. Không có `@Service`, `@Transactional` của framework, `JpaRepository` hay `ResponseEntity` trong Application. Nếu đổi SQL sang remote service, **Interactor không cần đổi**.

Một đội khác có thể dùng `GetPublishedCourseHandler` hoặc `GetPublishedCourseService` thay cho `Interactor`. Nhưng khi đã chọn `Interactor`, không nên để một phần feature dùng `*Interactor`, phần khác dùng `*ServiceImpl` cho **cùng vai trò** mà không có chủ ý.

## 5. Output port và Repository framework không phải một thứ

`LoadCoursePort` thuộc Application vì Use Case cần khả năng lấy Course. Còn `JpaCourseRepository` là interface do Spring Data triển khai, nằm ở adapter.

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

Mapper phân biệt **nguồn và đích**; nó không tự gọi SQL hoặc quyết định quyền công khai.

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

Adapter implement port, sử dụng mapper trong phạm vi hạ tầng.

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

**Vì sao có cả ba tên?**

| Tên | Trách nhiệm |
| --- | --- |
| `JpaCourseRepository` | Spring Data truy xuất `CourseJpaEntity` |
| `CourseJpaMapper` | Dựng Domain `Course` từ JPA entity |
| `JpaCourseReaderAdapter` | Cài đặt `LoadCoursePort` mà Interactor hiểu |

Nếu database có enum sai hoặc vi phạm invariant, mapper có thể ném lỗi dữ liệu. Adapter/error boundary không nên tự biến nó thành `NotFound`: đó là **lỗi hạ tầng hoặc dữ liệu**, không phải kết quả nghiệp vụ bình thường.

## 6. HTTP DTO và mapper có tên gắn với kênh

Application output có thể chứa `CourseLevel.BASIC` và `Instant`. HTTP contract lại muốn string `"beginner"` và thời gian ISO 8601. Vì thế HTTP DTO **không phải** JPA Entity hoặc Application Query.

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

Hai mapper khác nhau rõ ràng:

- `CourseJpaMapper.toDomain(CourseJpaEntity)`: Persistence → Domain.
- `GetPublishedCourseHttpMapper.toResponse(PublishedCourseOutput)`: Application → HTTP.

Tên trống như `CourseMapper.map()` sẽ kém hữu ích khi cùng feature có cả ORM và HTTP mapping.

### HTTP Controller gọi input port, không gọi Interactor concrete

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

Tên `Controller` đã đủ chỉ inbound HTTP adapter; không cần `GetPublishedCourseHttpControllerAdapterImpl`. Với endpoint nhỏ, có thể map Response DTO bằng pure function ngay tại adapter; **không bắt buộc mỗi endpoint có class Mapper riêng**. Ví dụ dùng một mapper độc lập để minh họa tên khi đã tách trách nhiệm.

## 7. Composition Root nối interface với implementation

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

Spring Data cung cấp implementation cho `JpaCourseRepository`; các class khác được root tạo bằng `@Bean`. Ví dụ không gắn `@Component` vào Interactor hoặc adapter; tránh **đăng ký cùng class hai lần** ngoài ý muốn.

**Composition Root** được phép biết interface phía trong và implementation phía ngoài. Ngược lại, Use Case không nên đọc `process.env`, `application.properties` hoặc tự lấy adapter từ `ApplicationContext`.

Tới đây, ta có một tuyến hoàn chỉnh: `Controller → GetPublishedCourseUseCase → Interactor → LoadCoursePort → JpaCourseReaderAdapter → JpaCourseRepository`. Tên mỗi class thể hiện đúng vai trò mà không cần tra cứu cấu hình ORM ngay lập tức.

## 8. Interface Java: tên hợp đồng quan trọng hơn tiền tố `I`

Trong Java, các interface thường mang tên **năng lực**:

~~~text
GetPublishedCourseUseCase
LoadCoursePort
PaymentCaptureGateway
CertificateNoticeSender
~~~

Thêm `I` ở đầu như `IGetPublishedCourseUseCase` không sai về cú pháp, nhưng **không giải thích trách nhiệm** tốt hơn tên ở trên. Tương tự, đuôi `Interface` hoặc `Api` không nhất thiết cần khi package và hậu tố kiến trúc đã rõ.

Chú ý một điểm dễ nhầm:

- `GetPublishedCourseUseCase` là **interface** thuộc phía trong.
- `GetPublishedCourseInteractor` là **class** triển khai chính sách.
- `LoadCoursePort` là **interface** Application sử dụng.
- `JpaCourseReaderAdapter` là **class** bên ngoài hiện thực port.
- `JpaCourseRepository` cũng là **interface**, nhưng do Spring Data quản lý, không phải Application port.

**Interface không đồng nghĩa “thuộc vòng trong”.** Phải xem **ai sở hữu nhu cầu và API**. Một interface kế thừa `JpaRepository` vẫn thuộc persistence adapter.

Một nhóm có thể dùng quy ước `CourseRepository` cho output port và `JpaCourseRepositoryAdapter` cho implementation. Đó là lựa chọn hợp lệ. Nếu đang chọn `*Port` và `*Interactor` thì nên dùng nhất quán trong feature; không cần đổi tên cả codebase chỉ để khớp ví dụ này.

## 9. DTO phải có ngữ cảnh boundary

Tên `CourseDTO` thường gây bốn câu hỏi: nó là dữ liệu **nhận vào** hay **trả ra**, từ **HTTP** hay **Application**, theo **API version** nào, và có công bố cho người dùng bên ngoài không?

| Nhu cầu | Tên hợp lý | Vị trí |
| --- | --- | --- |
| JSON body tạo khóa học | `CreateCourseHttpRequest` | `adapter.in.web.dto` |
| Application input tạo khóa học | `CreateCourseCommand` | `application.model` |
| Input cho query khóa học công khai | `GetPublishedCourseQuery` | `application.model` |
| Dữ liệu ứng dụng được phép xuất | `PublishedCourseOutput` | `application.model` |
| Các nhánh thành công/thất bại | `GetPublishedCourseResult` | `application.model` |
| JSON response endpoint GET | `GetPublishedCourseHttpResponse` | `adapter.in.web.dto` |
| Bản tin outbound cần hợp đồng khác | `CoursePublishedEventPayload` | Port hoặc message adapter theo ownership |

**Không dùng một DTO duy nhất để tối ưu “bớt mapper”** nếu JSON API, Application model và schema DB có các lý do thay đổi khác nhau. Việc thay một field JSON `"id"` thành `"courseId"` không nên buộc sửa Domain Entity.

Với một endpoint duy nhất và package đã rõ `web.dto`, tên ngắn `CourseResponse` có thể đủ. Nhưng khi có nhiều endpoint/version/kênh, thêm qualifier `GetPublishedCourseHttpResponse` hoặc `CourseResponseV2` làm hợp đồng dễ phân biệt.

### DTO và Java record là hai khái niệm khác nhau

- `CourseId` là Value Object nhưng được viết bằng `record`.
- `GetPublishedCourseQuery` là Application input record.
- `GetPublishedCourseHttpResponse` là HTTP DTO record.
- `CourseJpaEntity` là ORM class, không nên chỉ vì có getter mà gọi là DTO.

**Vai trò nằm ở ngữ nghĩa và quyền sở hữu**, không nằm ở từ khóa ngôn ngữ.

## 10. Mapper: tên nguồn–đích, hướng chuyển và độ thuần

Hai mapper trong ví dụ không cần một lớp cha chung:

~~~text
CourseJpaEntity
     │ CourseJpaMapper.toDomain()
     ▼
Course (Domain Entity)
     │ Interactor áp chính sách
     ▼
PublishedCourseOutput
     │ GetPublishedCourseHttpMapper.toResponse()
     ▼
GetPublishedCourseHttpResponse
~~~

Quy ước method:

| Phép chuyển đổi | Tên method |
| --- | --- |
| JPA → Domain | `toDomain(CourseJpaEntity)` |
| Domain → JPA, nếu cần ghi | `toJpaEntity(Course)` |
| HTTP request → Application input | `toQuery(...)` hoặc `toCommand(...)` |
| Application output → HTTP response | `toResponse(PublishedCourseOutput)` |
| Provider response → Application outcome | `toOutcome(...)` |

Những method `map()` hoặc `convert()` có thể ổn khi type parameters và package rất rõ, nhưng dễ mơ hồ trong class chứa nhiều hướng mapping.

**Trách nhiệm của mapper nên là chuyển đổi dữ liệu**, không phải:

- Query DB hoặc truy cập lazy association.
- Xác thực quyền actor theo luật nghiệp vụ.
- Quyết định khóa học nào có thể công bố.
- Gửi request HTTP đến một provider.
- Bắt mọi exception rồi trả kết quả mặc định.

Nếu chuyển đổi cần thông tin không có sẵn trong input, hãy kiểm tra lại contract của Use Case/port thay vì để mapper âm thầm gọi Repository.

### Mapping tự động có thay đổi cách tổ chức không?

MapStruct hoặc công cụ code generation có thể giảm boilerplate ở adapter. Nhưng tên interface `CourseJpaMapper`, các method `toDomain/toJpaEntity`, whitelist field và hướng import vẫn phải rõ. Không để auto mapper serialize nguyên ORM graph qua HTTP.

## 11. Tên adapter khi có nhiều implementation

Giả sử `LoadCoursePort` có cả database thật, bản đọc cache và bản fake:

~~~text
LoadCoursePort
  ├── JpaCourseReaderAdapter
  ├── CachedCourseReaderAdapter
  └── InMemoryCourseReaderAdapter
~~~

Mỗi tên thể hiện **đặc điểm triển khai**; Use Case vẫn chỉ biết `LoadCoursePort`.

Khi cả hai implementation cùng được đăng ký trong Spring, phải có **binding rõ ràng** theo qualifier, profile hoặc bean factory. Không cho Interactor tự đọc biến môi trường để chọn:

~~~java
// PHẢN VÍ DỤ trong Application:
if ("memory".equals(System.getenv("COURSE_READER_KIND"))) {
    return new InMemoryCourseReaderAdapter();
}
return new JpaCourseReaderAdapter(...);
~~~

Thay vào đó, Composition Root quyết định môi trường nào được dùng adapter nào, từ chối cấu hình không an toàn và quản lý vòng đời resource.

**Đừng lạm dụng tên `Default...`.** `DefaultCourseReaderAdapter` không nói mặc định vì sao; `JpaCourseReaderAdapter`, `InMemoryCourseReaderAdapter` hoặc `ReplicaCourseReaderAdapter` thường cung cấp thông tin hữu ích hơn. Nếu đó thực sự là chính sách mặc định của ứng dụng, hãy ghi rõ quy tắc.

### Cùng interface nhưng khác bảo đảm

Một adapter đọc từ replica có thể trả dữ liệu trễ hơn primary. Nếu một Use Case yêu cầu đọc sau ghi hoặc kiểm tra version trước commit, chỉ đổi tên `ReplicaCourseReaderAdapter` mà giữ cùng contract không đủ. **Port phải diễn đạt yêu cầu nhất quán**, hoặc Root phải bind implementation bảo đảm contract. Tên tốt giúp review, nhưng không thay được kiểm thử hành vi.

## 12. Tên lớp và package khi codebase mở rộng

Với nhiều feature, có thể gom theo feature trước, ranh giới sau:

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

Cách này giúp code cùng tác vụ nằm gần nhau, nhưng vẫn bảo vệ **Dependency Rule**.

Tránh các package gom tạp:

~~~text
common/dto/
common/mapper/
common/service/
utils/
impl/
model/
~~~

Các package đó không nói rõ ai sở hữu model hay mapper. Một module dùng chung chỉ có giá trị khi chứa **hợp đồng ổn định được nhiều consumer dùng thực sự**; không nên đặt mọi response DTO vào `common.model` chỉ vì có nhiều endpoint.

Trong Java multi-module (Maven/Gradle), có thể kiểm tra dependency direction bằng module dependency hoặc ArchUnit: Domain độc lập; Application phụ thuộc Domain; adapter phụ thuộc port; bootstrap phụ thuộc cả Application và adapter. Tên package hỗ trợ việc này nhưng không thay thế nó.

## 13. Kiểm thử từ tên: một test cho một trách nhiệm

**Interactor test** dùng fake `LoadCoursePort`, không cần Spring hay DB:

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

**HTTP mapper test** bảo vệ response contract, không cần JPA:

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

**Persistence integration test** kiểm tra `CourseJpaMapper` và `JpaCourseReaderAdapter` với database/JPA schema thực. Mock `JpaCourseRepository` không chứng minh tên cột, mapping `Instant` hoặc enum thật đúng.

**HTTP contract test** kiểm tra 200/400/404 và JSON fields bằng một test ở inbound adapter; không dùng test HTTP để thay thế unit test Interactor.

Nhìn tên test sẽ biết đang bảo vệ: **chính sách**, **mapping** hay **integration**.

## 14. Architecture test: tên gọi phải phản ánh phụ thuộc thật

Quy tắc kiểm tra imports:

~~~text
domain/**       FORBID application/**, adapter/**, bootstrap/**
application/**  FORBID adapter/**, bootstrap/**,
                org.springframework/**, jakarta.persistence/**
adapter/**      ALLOW application/**, domain/** và framework phù hợp
bootstrap/**    ALLOW domain/**, application/**, adapter/**
~~~

Có thể dùng ArchUnit, dependency-cruiser tương đương trong hệ sinh thái khác hoặc quy tắc Gradle/Maven module dependency. Tên class tốt nhưng import sai vẫn là vi phạm:

~~~java
// PHẢN VÍ DỤ: dù class tên Interactor, phụ thuộc vẫn đi ra ngoài.
import com.acme.learning.adapter.out.persistence.jpa.JpaCourseReaderAdapter;
import org.springframework.http.ResponseEntity;
~~~

Hai kiểm tra review bổ sung:

1. **Không có Service Locator trong lõi:** Interactor không gọi `applicationContext.getBean(...)` hoặc global resolver.
2. **Không có semantic leakage:** output port không dùng signature kiểu `executeSql(query)` nếu Use Case chỉ cần `loadById(CourseId)`.

Tên nhất quán giúp phát hiện vấn đề, nhưng **test hướng dependency** mới giúp chống hồi quy khi nhiều người cùng sửa mã.

## 15. Bẫy đặt tên thường gặp

| Tên/thiết kế | Vấn đề | Cách sửa |
| --- | --- | --- |
| `CourseServiceImpl` | Không rõ nó thực hiện Use Case gì | `GetPublishedCourseInteractor` |
| `ICourseRepository` + `CourseRepositoryImpl` | Phần lớn tên chỉ lặp cú pháp | `LoadCoursePort` + `JpaCourseReaderAdapter` |
| `CourseDTO` dùng ở cả HTTP và persistence | Trộn hợp đồng khác nhau | DTO theo boundary |
| `CourseMapper` dùng cho JPA và JSON | Không rõ nguồn–đích | Hai mapper có qualifier |
| `CourseEntity` vừa thuộc Domain vừa là JPA | Lẫn nghiệp vụ và ORM schema | `Course`, `CourseJpaEntity` |
| `JpaCourseRepository` trong Application | Framework leak vào lõi | Port thuộc Application |
| `CommonUtil` chứa format và SQL | Không có ownership | Đưa về đúng adapter |
| Interactor tự tạo JPA adapter | Sai dependency direction | Inject output port |
| `HttpResponse` chứa ORM entity | Lộ dữ liệu/lazy proxy | Whitelist từ output model |
| `AdapterImplService` | Hậu tố nhiều nhưng ít thông tin | Tên công nghệ + khả năng |
| Interface cho mọi class chỉ để tạo DI | Boilerplate không có consumer | Tạo abstraction khi có hợp đồng cần bảo vệ |

**Không cần tối đa hóa độ dài tên.** Ưu tiên phân biệt trách nhiệm; dùng package để cung cấp bối cảnh còn thiếu.

## 16. Thống nhất quy ước trong nhóm và đổi tên an toàn

Một nhóm có thể lập “naming glossary” ngắn:

- Input port: `*UseCase`, implementation: `*Interactor`.
- Output port: tên capability + `Port`.
- Application input: `*Command` khi thay đổi trạng thái, `*Query` khi đọc.
- Application output: `*Output`; kết quả nhiều nhánh: `*Result`.
- HTTP boundary DTO: `*HttpRequest` / `*HttpResponse`.
- ORM model: `*JpaEntity`; framework repository: `Jpa*Repository`.
- Adapter: công nghệ/nguồn + capability + `Adapter`.
- Mapper: qualifier theo boundary và method theo hướng.
- Composition Root: `*WiringConfiguration` hoặc `*CompositionRoot` ở bootstrap.

**Đây là một bộ ví dụ, không phải tiêu chuẩn Java bắt buộc.** Dự án dùng `InputBoundary`, `Handler` hoặc `CourseReader` cũng có thể đúng. Điều quan trọng là **chọn một cách và áp dụng đều trong một feature**, không vừa `GetCourseServiceImpl` vừa `GetCourseInteractor` cho cùng vai trò.

Lộ trình đổi tên trong codebase cũ:

1. Liệt kê file theo **vai trò thực tế**, không suy ra vai trò chỉ từ tên cũ.
2. Chọn một feature nhỏ, lập bảng `tên cũ → tên mới`.
3. Dùng IDE rename refactor để đổi package/import mà **không sửa business logic** cùng lúc.
4. Kiểm tra Spring bean registrations, qualifiers, reflection/config strings nếu có.
5. Chạy compiler, unit tests, integration/contract tests và architecture rules theo quy trình dự án.
6. Rà public JSON/serialization: đổi tên Java record field có thể **vô tình đổi API contract** nếu serializer dùng tên field.
7. Đưa quy ước vào code review template, áp dụng tăng dần, tránh một chiến dịch đổi tên hàng loạt thiếu test.

## 17. Câu hỏi vận dụng

**A.** `ICourseService` và `CourseServiceImpl` chỉ thực hiện công bố khóa học. Tên nào rõ hơn?

*Đáp án:* `PublishCourseUseCase` cho interface và `PublishCourseInteractor` cho implementation; điều chỉnh theo từ vựng đã thống nhất của nhóm.

**B.** Hai class tên `CourseEntity`, một trong Domain và một có `@Entity`. Nên làm gì?

*Đáp án:* Đặt Domain là `Course`, persistence là `CourseJpaEntity`, dùng mapper chuyển đổi.

**C.** API trả `level: "beginner"` nhưng Domain dùng `CourseLevel.BASIC`. Nên đổi ở đâu?

*Đáp án:* HTTP adapter/mapper; Domain không biết tên enum JSON public.

**D.** `CourseMapper` vừa gọi SQL vừa format response. Sai ở đâu?

*Đáp án:* Trộn I/O và presentation. Tách repository adapter, `CourseJpaMapper` và `GetPublishedCourseHttpMapper`.

**E.** `GetPublishedCourseInteractor` inject trực tiếp `JpaCourseRepository`. Có đúng vì đó cũng là interface không?

*Đáp án:* Không. Đây là interface của Spring Data ở vòng ngoài. Interactor phụ thuộc `LoadCoursePort`.

**F.** Thêm `InMemoryCourseReaderAdapter` để test. Có cần đổi Interactor không?

*Đáp án:* Không nếu cùng port. Chỉ thay binding/fake trong test.

**G.** Có bắt buộc mọi record trong Application kết thúc bằng `DTO`?

*Đáp án:* Không. `Query`, `Command`, `Output` và `Result` thể hiện vai trò chính xác hơn.

**H.** Hai bean cùng implement `LoadCoursePort`, container có thể resolve tùy ý. Có chấp nhận không?

*Đáp án:* Không. Phải chọn rõ bằng config/qualifier hoặc tách port theo nhu cầu nhất quán.

**I.** Đổi tên `CourseServiceImpl` thành `GetPublishedCourseInteractor` nhưng vẫn gọi SQL trực tiếp. Đã áp dụng Clean Architecture chưa?

*Đáp án:* Chưa. Tên không thay thế việc đảo ngược phụ thuộc và kiểm thử ranh giới.

## 18. Checklist trước khi merge

- [ ] Input port và Interactor có tên phân biệt hợp đồng với implementation.
- [ ] Output port theo nhu cầu Use Case, không lộ SQL/ORM/SDK.
- [ ] Domain Entity có tên nghiệp vụ, JPA Entity có qualification riêng.
- [ ] Application `Command/Query/Output/Result` khác HTTP DTO.
- [ ] Mapper thể hiện boundary và hướng chuyển đổi, không làm I/O.
- [ ] Adapter có tên chỉ rõ công nghệ/nguồn khi có nhiều implementation.
- [ ] Controller chỉ phụ thuộc input port, không cần biết concrete Interactor.
- [ ] Composition Root chọn implementation, không dùng Service Locator trong Use Case.
- [ ] Package và tên nhất quán trong feature, không có `common.dto` vô chủ.
- [ ] Nhiều implementation có binding/qualifier, scope và contract rõ.
- [ ] Unit test Interactor/mapper tách biệt; integration test JPA/HTTP contract.
- [ ] Architecture test chặn Application import adapter/Spring/JPA.

## 19. Tổng kết

**Tên tốt là một phần của kiến trúc** vì nó chỉ ra nơi đặt hợp đồng và trách nhiệm:

- `GetPublishedCourseUseCase` là input port, `GetPublishedCourseInteractor` là implementation.
- `LoadCoursePort` là output port; `JpaCourseReaderAdapter` cài đặt nó bằng JPA.
- `GetPublishedCourseQuery`, `PublishedCourseOutput` và `GetPublishedCourseResult` là model Application; `GetPublishedCourseHttpResponse` là DTO bên ngoài.
- `Course` là Domain Entity; `CourseJpaEntity` và `JpaCourseRepository` thuộc persistence adapter.
- `CourseJpaMapper` và `GetPublishedCourseHttpMapper` dịch dữ liệu qua **hai ranh giới khác nhau**.
- `CourseWiringConfiguration` là Composition Root bind interface với implementation.

Không có một bộ hậu tố bắt buộc cho mọi dự án Java. Hãy chọn tên diễn đạt **mục tiêu nghiệp vụ, vai trò kiến trúc và biên công nghệ khi cần**, rồi giữ nhất quán bằng code review và dependency tests.

**Câu hỏi kiểm tra cuối:** chỉ nhìn **tên, package và constructor**, người đọc có biết interface do ai sở hữu, DTO thuộc biên nào, mapper chuyển từ đâu đến đâu và adapter nào được bind ở Composition Root không? Nếu có, cách tổ chức mã Java đang hỗ trợ Clean Architecture thay vì che khuất nó.
