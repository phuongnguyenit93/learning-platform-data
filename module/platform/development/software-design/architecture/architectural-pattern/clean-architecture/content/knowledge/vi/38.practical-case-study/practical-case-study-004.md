# Tạo REST controller, presenter và persistence adapter cho cùng một use case

Một Use Case có thể được gọi từ HTTP, CLI hoặc message consumer, đồng thời cần lưu dữ liệu qua database. Clean Architecture tách ba vai trò: REST controller chuyển giao thức HTTP thành input của Application; presenter chuyển kết quả Use Case thành response phù hợp với caller; persistence adapter chuyển port lưu trữ thành thao tác ORM/SQL. Cả ba phục vụ cùng một Use Case nhưng thuộc các boundary khác nhau.

Bài thuộc chương **Thực hành tình huống** của module SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE. Mục tiêu của module là tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo Dependency Rule. Trọng tâm là **“Tạo REST controller, presenter và persistence adapter cho cùng một use case”**.

Ví dụ dùng Java 17, Spring MVC, Spring Data JPA, JUnit 5 và PostgreSQL. Use Case tạo khóa học qua endpoint POST /api/courses.

## 1. Nhìn toàn bộ luồng trước khi viết code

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

Các thành phần có trách nhiệm riêng:

| Thành phần | Layer | Trách nhiệm |
| --- | --- | --- |
| REST controller | Inbound adapter | Parse request, validate input, tạo command và gọi input port |
| Input port | Application | Công bố Use Case cho actor/adapter |
| Interactor | Application | Điều phối quy tắc nghiệp vụ |
| Output port | Application | Định nghĩa cách Use Case công bố kết quả |
| Presenter | Outbound/presentation adapter | Chuyển response model thành HTTP status, header và body |
| Repository port | Application | Định nghĩa capability lưu trữ mà Use Case cần |
| Persistence adapter | Outbound adapter | Ánh xạ Domain model sang ORM/SQL và thực thi lưu trữ |
| Composition Root | Bootstrap | Nối các implementation với port |

Controller và presenter đều thuộc vùng giao tiếp HTTP nhưng có chiều trách nhiệm khác nhau. Controller đi vào Use Case; presenter nhận output từ Use Case và tạo view/HTTP response. Persistence adapter là một adapter khác, phục vụ output port lưu trữ.

## 2. Xác định contract phía trong

Bắt đầu từ model và interface do Application sở hữu. Các type này không import Spring MVC, JPA hay PostgreSQL.

Command mang dữ liệu Use Case cần:

~~~java
// application/model/CreateCourseCommand.java
package com.acme.learning.application.model;

public record CreateCourseCommand(String title, int capacity) {}
~~~

Response model mô tả kết quả nghiệp vụ, không chứa HTTP status:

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

Input port và output boundary:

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

Output port được truyền theo từng lần gọi để presenter có thể giữ response riêng cho request đó. Cách này tránh một presenter singleton lưu mutable response dùng chung giữa nhiều HTTP request. Trong hệ thống khác, có thể dùng presenter factory hoặc một output boundary trả về immutable view model; điều quan trọng là không chia sẻ trạng thái response giữa các request đồng thời.

Repository port định nghĩa capability lưu khóa học:

~~~java
// application/port/out/CourseRepository.java
package com.acme.learning.application.port.out;

import com.acme.learning.domain.course.Course;

public interface CourseRepository {
    // Atomic operation: false chỉ khi normalized title đã tồn tại.
    boolean saveIfTitleAvailable(Course course);
}
~~~

Tên method mô tả nhu cầu của Application. Nó không lộ JpaRepository, EntityManager, SQL dialect hay exception của database. Hợp đồng yêu cầu thao tác nguyên tử để hai request đồng thời không thể cùng tạo một normalized title.

## 3. Đặt invariant trong Domain

HTTP validation giúp trả lỗi thân thiện, nhưng Domain vẫn phải tự bảo vệ invariant vì Use Case có thể được gọi từ adapter khác.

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

Chuẩn hóa tên phải thống nhất giữa Domain và database. Ví dụ này dùng lowercase theo Locale.ROOT sau khi strip; nếu sản phẩm cần chuẩn hóa Unicode, dấu tiếng Việt hoặc quy tắc so sánh khác, hãy định nghĩa policy duy nhất và kiểm tra cùng một contract ở cả hai phía.

## 4. Interactor thực thi Use Case

Interactor phụ thuộc hai abstraction do Application sở hữu: repository port và output port.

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

Interactor không biết request đến từ URL nào, response cần status gì hoặc dữ liệu được lưu bằng JPA. Nó chỉ tạo aggregate, yêu cầu lưu qua port và công bố kết quả qua output boundary.

Nếu lưu trữ gặp lỗi ngoài trường hợp trùng title, adapter phải ném lỗi phù hợp để error boundary xử lý. Không biến mọi database exception thành DuplicateTitle.

## 5. Tạo REST request DTO và controller

Request DTO thuộc inbound HTTP adapter. Bean Validation kiểm tra hình dạng request trước khi Use Case được gọi.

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

Response DTO và lỗi HTTP cũng thuộc adapter:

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

Controller chuyển request thành command và tạo presenter mới cho mỗi request:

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

Controller không gọi repository trực tiếp, không tạo entity JPA và không quyết định tên khóa học đã tồn tại hay chưa. Request invalid bị Spring MVC/Bean Validation từ chối trước khi gọi input port. Domain vẫn kiểm tra invariant để bảo vệ những caller khác.

## 6. Presenter ánh xạ kết quả thành HTTP response

Presenter implement output boundary do Application định nghĩa. Nó biết HTTP status, Location header và response DTO; Application không biết những type này.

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

Presenter có state nhưng được tạo bên trong mỗi lần gọi controller, vì vậy không dùng chung response giữa các request. Nếu presenter được đăng ký thành singleton bean và lưu response vào field, hai request đồng thời có thể ghi đè kết quả của nhau.

Mapping ở ví dụ:

| Application response | HTTP response |
| --- | --- |
| Created | 201 Created, Location, JSON chứa id/title |
| DuplicateTitle | 409 Conflict, error code ổn định |

Presenter chỉ ánh xạ kết quả đã có. Quyết định trùng title thuộc Use Case/persistence contract, không thuộc controller hoặc presenter.

## 7. Persistence adapter bảo vệ tính duy nhất

Persistence adapter chuyển Domain model thành thao tác lưu trữ. Ràng buộc unique ở database là hàng phòng thủ cuối cùng trước race condition; kiểm tra trước bằng SELECT rồi INSERT riêng rẽ không đủ vì hai request có thể cùng thấy tên chưa tồn tại.

Ví dụ PostgreSQL schema:

~~~sql
CREATE TABLE courses (
    id VARCHAR(36) PRIMARY KEY,
    title VARCHAR(120) NOT NULL,
    normalized_title VARCHAR(120) NOT NULL,
    capacity INTEGER NOT NULL CHECK (capacity > 0),
    CONSTRAINT uk_courses_normalized_title UNIQUE (normalized_title)
);
~~~

JPA repository dùng câu lệnh insert có xử lý conflict theo constraint cụ thể:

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

Entity JPA thuộc adapter:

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

Adapter hiện thực port phía trong:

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

Adapter hiểu PostgreSQL và Spring Data; port không biết SQL. Câu lệnh trả 1 nếu insert thành công, 0 nếu conflict đúng constraint. Lỗi database khác vẫn được propagate. Nếu dùng database khác, thay implementation bằng câu lệnh/upsert tương ứng nhưng giữ nguyên contract của CourseRepository.

## 8. Nối ba adapter tại Composition Root

Composition Root đăng ký interactor và persistence adapter. Presenter được tạo theo request trong controller nên không cần đăng ký thành singleton bean.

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

Spring inject JpaCoursePersistenceAdapter vào CourseRepository vì adapter implement port đó. REST controller nhận CreateCourseUseCase. Mọi lựa chọn framework/implementation nằm ở vòng ngoài; Domain và Application không gọi container để tự tìm dependency.

## 9. Test Use Case bằng fake repository và output port

Unit test Use Case không cần Spring, JPA hoặc PostgreSQL. Fake repository mô phỏng contract lưu trữ; recording output port thu kết quả mà interactor công bố.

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

Các test kiểm tra hành vi Application: kết quả được trình bày và dữ liệu chỉ được lưu khi tên chưa tồn tại. Fake không chứng minh unique constraint hoạt động đồng thời; điều đó thuộc persistence integration test.

## 10. Test Presenter kiểm tra status, header và body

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

Presenter test không cần khởi động Spring MVC. Nó xác minh output boundary được chuyển thành HTTP representation đúng. Nếu đổi API error schema, test presenter sẽ phát hiện thay đổi contract.

## 11. Test REST controller qua MockMvc

MockMvc kiểm tra route, JSON binding, Bean Validation và cách controller phối hợp với Use Case. Tắt filter chain trong slice này nếu security được kiểm tra ở một test riêng.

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

Test hợp lệ xác minh controller chuyển tiếp output port theo request và trả response do presenter tạo. Test invalid xác minh validation xảy ra trước Use Case. Với Spring Framework mới, có thể thay `@MockBean` bằng `@MockitoBean` theo phiên bản đang dùng.

## 12. Test persistence adapter với database thật

Persistence adapter cần integration test vì fake repository không thể chứng minh SQL, mapping, transaction hoặc unique constraint thật hoạt động.

Với PostgreSQL Testcontainers, test có thể xác minh:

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

Cần cấu hình migration/schema để tạo bảng và named unique constraint như ví dụ SQL. Testcontainers dùng PostgreSQL thật nên xác minh đúng cú pháp ON CONFLICT. Không thay bằng H2 rồi suy ra native SQL PostgreSQL chắc chắn hoạt động.

## 13. Những lỗi tích hợp thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Controller gọi repository trực tiếp | Bỏ qua Use Case và chính sách | Controller chỉ gọi input port |
| Presenter là singleton có mutable response | Request đồng thời ghi đè kết quả | Tạo presenter theo request hoặc dùng immutable return model |
| Application trả ResponseEntity | Core phụ thuộc Spring MVC | Output model trung lập, presenter ánh xạ HTTP |
| JPA entity được trả thẳng ra API | Persistence model rò sang giao diện | Presenter tạo response DTO |
| Check-then-insert không có unique constraint | Race condition tạo bản ghi trùng | Unique constraint và atomic insert |
| Mọi DataIntegrityViolation đều thành duplicate | Che lỗi database khác | Chỉ map đúng unique constraint được quy định |
| Chỉ unit test repository fake | Không kiểm tra SQL/schema thật | Integration test với database phù hợp |
| Controller chứa business rule | Quy tắc phụ thuộc HTTP | Đưa vào Domain/Use Case |

## 14. Checklist review

- [ ] Controller nhận HTTP request, validate cấu trúc và tạo Application command.
- [ ] Input port và output port thuộc Application.
- [ ] Interactor điều phối Domain và output repository port.
- [ ] Presenter ánh xạ response model sang status/header/body.
- [ ] Presenter không chia sẻ mutable response giữa các request.
- [ ] Persistence adapter hiện thực port và giữ ORM/SQL ở vòng ngoài.
- [ ] Domain invariant vẫn được bảo vệ khi không đi qua HTTP.
- [ ] Unique constraint ở database bảo vệ race condition.
- [ ] Composition Root nối Use Case và adapter.
- [ ] Unit tests bao phủ Use Case và Presenter.
- [ ] MockMvc tests bao phủ request binding, validation và response.
- [ ] Persistence integration test xác minh schema và SQL thật.

## 15. Tổng kết

Một Use Case có thể được phục vụ bởi nhiều adapter mà không làm lẫn trách nhiệm:

- REST controller chuyển HTTP thành command và gọi input port.
- Interactor thực hiện chính sách nghiệp vụ và gọi repository port.
- Presenter chuyển response model thành HTTP response.
- Persistence adapter chuyển Domain model thành thao tác database.
- Composition Root nối các implementation ở vòng ngoài.

Hãy kiểm tra cùng một Use Case qua bốn boundary: request vào, quyết định nghiệp vụ, response ra và lưu trữ. Nếu đổi HTTP framework hoặc database mà không phải sửa Domain/Application, các adapter đang bảo vệ đúng Dependency Rule.
