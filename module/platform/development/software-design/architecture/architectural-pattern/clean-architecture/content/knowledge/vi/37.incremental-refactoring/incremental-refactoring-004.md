# Tách nghiệp vụ khỏi controller và service phụ thuộc framework

## 1. Nhận diện vấn đề trước khi tái cấu trúc

Trong ứng dụng Spring MVC cũ, controller thường nhận request, kiểm tra quy tắc nghiệp vụ, truy cập repository và tạo response. Service được gắn @Service/@Transactional rồi tiếp tục phụ thuộc JpaRepository, WebClient, HttpStatus hoặc ObjectMapper.

Ví dụ:

~~~java
@RestController
class EnrollmentController {
    private final EnrollmentService service;

    @PostMapping("/enrollments/{id}/confirm")
    ResponseEntity<?> confirm(@PathVariable UUID id) {
        EnrollmentEntity entity = service.confirm(id);
        return ResponseEntity.ok(entity);
    }
}

@Service
class EnrollmentService {
    private final SpringDataEnrollmentRepository repository;

    @Transactional
    EnrollmentEntity confirm(UUID id) {
        EnrollmentEntity entity = repository.findById(id)
            .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));

        if (!"PENDING".equals(entity.getStatus())) {
            throw new ResponseStatusException(HttpStatus.CONFLICT);
        }

        entity.setStatus("CONFIRMED");
        return repository.save(entity);
    }
}
~~~

EnrollmentResponse và EnrollmentController là hai public top-level type nên đặt trong hai file riêng cùng package. Nếu dự án dùng request body, CreateEnrollmentRequest cũng là type riêng và được validate ở adapter.

Logic kiểm tra trạng thái và chuyển trạng thái đang gắn với HTTP, JPA và entity persistence. Hệ quả:
- Không thể kiểm thử quy tắc mà không kéo framework hoặc database vào.
- Đổi REST sang message consumer có thể phải sao chép nghiệp vụ.
- Đổi ORM/schema làm service nghiệp vụ thay đổi.
- Controller phình to và service trở thành nơi chứa mọi loại trách nhiệm.
- Transaction, HTTP error và persistence concern khó tách biệt.

Mục tiêu là đưa chính sách nghiệp vụ vào domain, điều phối use case vào application, giữ framework ở adapter và lắp ghép implementation tại composition root. Tái cấu trúc theo từng bước nhỏ để mỗi bước vẫn có thể kiểm chứng.

Sau bài, người học có thể:
- Nhận diện business rule đang nằm trong controller/service phụ thuộc framework.
- Trích xuất domain behavior và application use case.
- Định nghĩa ports cho repository và transaction.
- Chuyển HTTP/JPA/Spring concern về adapter.
- Tái cấu trúc tăng dần với characterization, unit, integration và architecture tests.

## 2. Phân loại trách nhiệm trước khi di chuyển code

Không phải mọi dòng trong controller/service đều là business logic. Hãy phân loại:

| Trách nhiệm hiện tại | Nơi phù hợp sau tái cấu trúc |
| --- | --- |
| Parse path/query/body, HTTP status, header | Inbound web adapter |
| Kiểm tra request format, null, syntax | DTO validation ở inbound adapter |
| Quy tắc trạng thái Enrollment | Domain entity/policy |
| Điều phối tìm entity, gọi hành vi, lưu kết quả | Application use case |
| Transaction manager, JPA, SQL | Outbound persistence adapter |
| HTTP client tới hệ thống khác | Outbound integration adapter |
| JSON serialization, HTTP error mapping | Web adapter |
| Tạo và nối implementation | Composition root |

Một tiêu chí hữu ích: nếu quy tắc vẫn đúng khi gọi từ REST, batch job hoặc message consumer, nó không thuộc controller. Nếu nó cần hiểu HTTP status, SQL column hay Spring annotation, đó là chi tiết adapter.

## 3. Thiết kế đích: controller mỏng, use case rõ

Cấu trúc package tối thiểu:

~~~text
enrollment
├── domain
│   └── Enrollment.java
├── application
│   ├── port
│   │   ├── in
│   │   │   └── ConfirmEnrollmentUseCase.java
│   │   └── out
│   │       ├── EnrollmentRepository.java
│   │       └── TransactionRunner.java
│   └── usecase
│       └── ConfirmEnrollmentService.java
├── adapter
│   ├── in
│   │   └── rest
│   │       ├── EnrollmentController.java
│   │       ├── ConfirmEnrollmentRequest.java
│   │       └── EnrollmentResponse.java
│   └── out
│       └── persistence
│           ├── EnrollmentRow.java
│           ├── EnrollmentMapper.java
│           └── JpaEnrollmentRepositoryAdapter.java
└── bootstrap
    └── EnrollmentConfiguration.java
~~~

Dependency direction:
- Domain không import application, Spring hoặc JPA.
- Application phụ thuộc domain và các port mà nó sở hữu.
- Inbound adapter gọi input port.
- Outbound adapter triển khai output port.
- Bootstrap biết implementation cụ thể và lắp ghép chúng.

Đây là cách đưa Dependency Rule vào cấu trúc code mà không cần thay đổi toàn bộ hệ thống cùng lúc.

## 4. Bước 1: tạo characterization tests trước khi di chuyển

Trước khi sửa, ghi lại hành vi đang được client sử dụng:
- Endpoint và HTTP method.
- Request/response fields và status code.
- Quy tắc khi Enrollment không tồn tại.
- Quy tắc khi trạng thái không phải PENDING.
- Side effect và transaction hiện tại.
- Error body hoặc mã lỗi mà consumer phụ thuộc.

Ví dụ MockMvc characterization test:

~~~java
@WebMvcTest(EnrollmentController.class)
class EnrollmentControllerCharacterizationTest {
    @Autowired MockMvc mvc;
    @MockBean EnrollmentService service;

    @Test
    void confirmingPendingEnrollmentReturnsOk() throws Exception {
        given(service.confirm(any()))
            .willReturn(confirmedEnrollmentEntity());

        mvc.perform(post("/enrollments/{id}/confirm", enrollmentId))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.status").value("CONFIRMED"));
    }

    @Test
    void missingEnrollmentReturnsNotFound() throws Exception {
        given(service.confirm(enrollmentId))
            .willThrow(new EnrollmentNotFoundException());

        mvc.perform(post("/enrollments/{id}/confirm", enrollmentId))
            .andExpect(status().isNotFound());
    }
}
~~~

Đây là test minh họa: điều chỉnh mock, error handler và JSON path theo ứng dụng hiện tại. Mục tiêu là khóa hành vi quan sát được trước refactor, không khóa cấu trúc implementation cũ.

Nếu chưa có test, hãy thêm các test cho luồng quan trọng trước khi thay đổi. Không đổi đồng thời route, response contract và business policy trong cùng một bước refactor.

## 5. Bước 2: chuyển quy tắc trạng thái vào domain entity

Domain entity không biết HTTP hoặc ORM:

~~~java
package com.acme.enrollment.domain;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public final class Enrollment {
    public enum Status { PENDING, CONFIRMED, CANCELLED }

    private final UUID id;
    private Status status;
    private Instant confirmedAt;

    private Enrollment(UUID id, Status status, Instant confirmedAt) {
        this.id = Objects.requireNonNull(id);
        this.status = Objects.requireNonNull(status);
        this.confirmedAt = confirmedAt;
        validate();
    }

    public static Enrollment reconstitute(
        UUID id, Status status, Instant confirmedAt
    ) {
        return new Enrollment(id, status, confirmedAt);
    }

    public void confirm(Instant at) {
        if (status != Status.PENDING) {
            throw new IllegalStateException("ENROLLMENT_NOT_PENDING");
        }
        confirmedAt = Objects.requireNonNull(at);
        status = Status.CONFIRMED;
        validate();
    }

    private void validate() {
        if (status == Status.CONFIRMED && confirmedAt == null) {
            throw new IllegalArgumentException("CONFIRMATION_TIME_REQUIRED");
        }
        if (status == Status.PENDING && confirmedAt != null) {
            throw new IllegalArgumentException("PENDING_CANNOT_HAVE_CONFIRMATION");
        }
    }

    public UUID id() { return id; }
    public Status status() { return status; }
    public Instant confirmedAt() { return confirmedAt; }
}
~~~

Domain entity bảo vệ invariant: chỉ Enrollment đang PENDING mới được confirm; trạng thái CONFIRMED phải có thời điểm xác nhận.

Nếu hệ thống cũ có các trạng thái hợp lệ khác, hãy mô hình hóa đầy đủ trước khi thay thế. Không âm thầm đổi semantics chỉ để code mới đơn giản hơn.

## 6. Bước 3: định nghĩa input port và output ports

Input port là contract use case mà controller hoặc message consumer gọi:

~~~java
package com.acme.enrollment.application.port.in;

import java.time.Instant;
import java.util.UUID;

public interface ConfirmEnrollmentUseCase {
    ConfirmEnrollmentResult execute(ConfirmEnrollmentCommand command);
}

public record ConfirmEnrollmentCommand(UUID enrollmentId) {}

public record ConfirmEnrollmentResult(
    UUID enrollmentId,
    String status,
    Instant confirmedAt
) {}
~~~

Interface, command và result là các public top-level type riêng, đặt trong file tương ứng dưới application/port/in.

Output ports thuộc application vì use case quyết định dữ liệu cần đọc/ghi và transaction boundary:

~~~java
package com.acme.enrollment.application.port.out;

import com.acme.enrollment.domain.Enrollment;
import java.util.Optional;
import java.util.UUID;

public interface EnrollmentRepository {
    Optional<Enrollment> findById(UUID id);
    void save(Enrollment enrollment);
}

public interface TransactionRunner {
    <T> T required(java.util.function.Supplier<T> work);
}
~~~

Mỗi public top-level type ở ví dụ được đặt trong file riêng theo package tương ứng. Application exception cũng thuần Java:

~~~java
package com.acme.enrollment.application;

public final class EnrollmentNotFoundException extends RuntimeException {
    public EnrollmentNotFoundException() {
        super("ENROLLMENT_NOT_FOUND");
    }
}
~~~

Port mô tả nhu cầu của application, không sao chép API của Spring Data. Ví dụ use case cần findById/save, không cần JpaRepository, EntityManager hoặc PageRequest nếu nghiệp vụ không cần những khái niệm đó.

## 7. Bước 4: chuyển orchestration vào application use case

Application điều phối transaction, repository và domain behavior:

~~~java
package com.acme.enrollment.application.usecase;

// Imports: application ports và EnrollmentNotFoundException.
import com.acme.enrollment.application.port.in.*;
import com.acme.enrollment.application.port.out.*;
import com.acme.enrollment.application.EnrollmentNotFoundException;
import java.time.Clock;

public final class ConfirmEnrollmentService
    implements ConfirmEnrollmentUseCase {

    private final EnrollmentRepository repository;
    private final TransactionRunner transactions;
    private final Clock clock;

    public ConfirmEnrollmentService(
        EnrollmentRepository repository,
        TransactionRunner transactions,
        Clock clock
    ) {
        this.repository = repository;
        this.transactions = transactions;
        this.clock = clock;
    }

    @Override
    public ConfirmEnrollmentResult execute(
        ConfirmEnrollmentCommand command
    ) {
        return transactions.required(() -> {
            var enrollment = repository.findById(command.enrollmentId())
                .orElseThrow(EnrollmentNotFoundException::new);

            enrollment.confirm(clock.instant());
            repository.save(enrollment);

            return new ConfirmEnrollmentResult(
                enrollment.id(),
                enrollment.status().name(),
                enrollment.confirmedAt()
            );
        });
    }
}
~~~

Service này không cần @Service hoặc @Transactional. Tên class có chữ Service không làm nó phụ thuộc framework; điều quyết định là imports, annotations và API mà nó dùng.

Clock là abstraction có sẵn trong JDK nên có thể inject Clock.fixed trong test. TransactionRunner là port để application mô tả boundary; Spring adapter sẽ thực thi transaction thực tế.

Nếu use case gọi external API, cân nhắc thực hiện network call ngoài transaction database và dùng outbox/workflow khi cần phối hợp side effect. Không giữ transaction DB mở trong lúc chờ network nếu không có lý do rõ ràng.

## 8. Bước 5: giữ controller ở vai trò inbound adapter

Controller chỉ nhận HTTP, chuyển DTO sang command, gọi input port và chuyển kết quả sang response:

~~~java
package com.acme.enrollment.adapter.in.rest;

import com.acme.enrollment.application.port.in.*;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import java.time.Instant;
import java.util.UUID;

public record EnrollmentResponse(
    UUID id,
    String status,
    Instant confirmedAt
) {}

@RestController
@RequestMapping("/enrollments")
public class EnrollmentController {
    private final ConfirmEnrollmentUseCase useCase;

    public EnrollmentController(ConfirmEnrollmentUseCase useCase) {
        this.useCase = useCase;
    }

    @PostMapping("/{id}/confirm")
    public ResponseEntity<EnrollmentResponse> confirm(
        @PathVariable UUID id
    ) {
        var result = useCase.execute(new ConfirmEnrollmentCommand(id));
        var response = new EnrollmentResponse(
            result.enrollmentId(),
            result.status(),
            result.confirmedAt()
        );
        return ResponseEntity.ok(response);
    }
}
~~~

EnrollmentResponse và EnrollmentController là hai public top-level type nên đặt trong hai file riêng cùng package. Nếu API nhận request body, CreateEnrollmentRequest cũng là type riêng và được validate ở adapter.

Request body rỗng nên ví dụ không cần @RequestBody; nếu API hiện tại nhận body, hãy tạo request DTO riêng và validate ở adapter. Controller không truy cập repository, không gọi domain constructor để thực thi policy, không tự mở transaction.

Dùng @ControllerAdvice để ánh xạ application/domain errors thành HTTP:
- EnrollmentNotFoundException → 404.
- Invalid transition → 409.
- Request validation error → 400.
- Unexpected infrastructure error → 500 với response không làm lộ chi tiết nội bộ.

HTTP status là concern của adapter. Use case không nên ném ResponseStatusException hoặc trả ResponseEntity.

## 9. Bước 6: chuyển persistence và transaction sang outbound adapter

Persistence model vẫn có thể dùng JPA, nhưng chỉ ở adapter:

~~~java
@Entity
@Table(name = "enrollments")
public class EnrollmentRow {
    @Id
    UUID id;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    EnrollmentStatusRow status;

    @Column(name = "confirmed_at")
    Instant confirmedAt;

    protected EnrollmentRow() {}
}

enum EnrollmentStatusRow {
    PENDING, CONFIRMED, CANCELLED
}
~~~

Mapper chuyển giữa row và domain:

~~~java
final class EnrollmentMapper {
    Enrollment toDomain(EnrollmentRow row) {
        return Enrollment.reconstitute(
            row.id,
            Enrollment.Status.valueOf(row.status.name()),
            row.confirmedAt
        );
    }

    EnrollmentRow toRow(Enrollment domain) {
        var row = new EnrollmentRow();
        row.id = domain.id();
        row.status = EnrollmentStatusRow.valueOf(domain.status().name());
        row.confirmedAt = domain.confirmedAt();
        return row;
    }
}
~~~

JPA repository adapter triển khai port:

~~~java
// SpringDataEnrollmentRepository.java — file riêng; imports JpaRepository và UUID.
public interface SpringDataEnrollmentRepository
    extends JpaRepository<EnrollmentRow, UUID> {}

// JpaEnrollmentRepositoryAdapter.java — imports Spring @Repository,
// Optional, UUID, domain Enrollment và application EnrollmentRepository.
@Repository
class JpaEnrollmentRepositoryAdapter implements EnrollmentRepository {
    private final SpringDataEnrollmentRepository jpa;
    private final EnrollmentMapper mapper;

    JpaEnrollmentRepositoryAdapter(
        SpringDataEnrollmentRepository jpa,
        EnrollmentMapper mapper
    ) {
        this.jpa = jpa;
        this.mapper = mapper;
    }

    @Override
    public Optional<Enrollment> findById(UUID id) {
        return jpa.findById(id).map(mapper::toDomain);
    }

    @Override
    public void save(Enrollment enrollment) {
        jpa.save(mapper.toRow(enrollment));
    }
}
~~~

SpringDataEnrollmentRepository và JpaEnrollmentRepositoryAdapter nằm ở hai file riêng. EnrollmentRow là JPA entity; chỉ adapter persistence được import type này.

Transaction adapter dùng Spring TransactionTemplate:

~~~java
// Imports: TransactionTemplate và java.util.function.Supplier.
@Component
class SpringTransactionRunner implements TransactionRunner {
    private final TransactionTemplate template;

    SpringTransactionRunner(TransactionTemplate template) {
        this.template = template;
    }

    @Override
    public <T> T required(Supplier<T> work) {
        return template.execute(status -> work.get());
    }
}
~~~

Ví dụ dùng unchecked exceptions để rollback theo mặc định của Spring. Nếu application cần checked exception, cấu hình rollback rule tương ứng. Repository adapter phải dùng cùng transaction manager/context với TransactionRunner.

## 10. Bước 7: lắp ghép tại composition root

Composition root là nơi biết cả abstraction và implementation:

~~~java
@Configuration
class EnrollmentConfiguration {
    @Bean
    ConfirmEnrollmentUseCase confirmEnrollment(
        EnrollmentRepository repository,
        TransactionRunner transactions,
        Clock clock
    ) {
        return new ConfirmEnrollmentService(repository, transactions, clock);
    }

    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }
}
~~~

Spring có thể tự tạo bean cho adapter qua @Repository/@Component. Use case được tạo ở cấu hình composition root và chỉ nhận các port. Domain/application không cần import Spring.

Có thể chọn để use case là bean @Component nếu chấp nhận framework annotation trong application. Nhưng khi mục tiêu là application thuần, wiring ở bootstrap giúp boundary rõ và dễ đổi framework hơn.

## 11. Kiểm thử sau mỗi bước tách

### Domain test

~~~java
// Imports: JUnit 5 Test/assertions, java.time.Instant,
// java.util.UUID, domain Enrollment.
@Test
void confirmsPendingEnrollment() {
    // id, studentId và courseId là UUID fixtures cố định.
    var enrollment = Enrollment.reconstitute(
        id, Enrollment.Status.PENDING, null
    );

    enrollment.confirm(Instant.parse("2026-02-01T10:00:00Z"));

    assertEquals(Enrollment.Status.CONFIRMED, enrollment.status());
}

@Test
void rejectsConfirmationWhenAlreadyConfirmed() {
    var enrollment = Enrollment.reconstitute(
        id,
        Enrollment.Status.CONFIRMED,
        Instant.parse("2026-02-01T10:00:00Z")
    );

    assertThrows(
        IllegalStateException.class,
        () -> enrollment.confirm(Instant.parse("2026-02-02T10:00:00Z"))
    );
}
~~~

### Use case test với fake ports

~~~java
// Imports: JUnit 5 Test/assertions, java.time.Clock/Instant/ZoneOffset,
// java.util.Optional/UUID, application classes và domain Enrollment.
@Test
void confirmsAndPersistsEnrollment() {
    var repository = new FakeEnrollmentRepository(
        Enrollment.reconstitute(id, Enrollment.Status.PENDING, null)
    );
    var clock = Clock.fixed(
        Instant.parse("2026-02-01T10:00:00Z"), ZoneOffset.UTC
    );
    var useCase = new ConfirmEnrollmentService(
        repository, new DirectTransactionRunner(), clock
    );

    var result = useCase.execute(new ConfirmEnrollmentCommand(id));

    assertEquals("CONFIRMED", result.status());
    assertEquals(Instant.parse("2026-02-01T10:00:00Z"), result.confirmedAt());
    assertEquals(Enrollment.Status.CONFIRMED,
        repository.saved().orElseThrow().status());
}

@Test
void returnsNotFoundWhenEnrollmentDoesNotExist() {
    var useCase = new ConfirmEnrollmentService(
        new FakeEnrollmentRepository(),
        new DirectTransactionRunner(),
        Clock.fixed(Instant.EPOCH, ZoneOffset.UTC)
    );

    assertThrows(
        EnrollmentNotFoundException.class,
        () -> useCase.execute(new ConfirmEnrollmentCommand(id))
    );
}
~~~

Fake repository và transaction runner cho test:

~~~java
final class FakeEnrollmentRepository implements EnrollmentRepository {
    private Enrollment current;

    FakeEnrollmentRepository() {}

    FakeEnrollmentRepository(Enrollment initial) {
        current = initial;
    }

    @Override
    public Optional<Enrollment> findById(UUID id) {
        return current != null && current.id().equals(id)
            ? Optional.of(current)
            : Optional.empty();
    }

    @Override
    public void save(Enrollment enrollment) {
        current = enrollment;
    }

    Optional<Enrollment> saved() {
        return Optional.ofNullable(current);
    }
}

final class DirectTransactionRunner implements TransactionRunner {
    @Override
    public <T> T required(Supplier<T> work) {
        return work.get();
    }
}
~~~

Fake repository và DirectTransactionRunner là test fixtures; runner trực tiếp không chứng minh rollback. Unit tests ở đây xác nhận application orchestration và domain behavior.

Test source cần import Optional, UUID, Supplier, Clock, Instant, ZoneOffset và các JUnit 5 assertions. Fixture ID phải cố định để test tái lập.

### Adapter integration tests

Dùng database test cùng engine production để xác minh:
- JPA row được map sang domain và ngược lại.
- Transaction rollback khi ghi thất bại.
- Optimistic locking/unique constraint hoạt động.
- Migration tương thích với schema hiện tại.

### Controller tests

Dùng MockMvc để xác nhận route, validation, HTTP status và response DTO. Mock input port để controller test không cần database hoặc Spring Data repository.

### Architecture tests

ArchUnit ngăn framework và persistence adapter rò vào inner layer:

~~~java
// Imports: ArchTest, ArchRule, JUnit test runner và static ArchRuleDefinition.noClasses.
@ArchTest
static final ArchRule domain_must_not_depend_on_frameworks =
    noClasses()
        .that().resideInAPackage("..domain..")
        .should().dependOnClassesThat()
        .resideInAnyPackage("org.springframework..", "jakarta.persistence..");

@ArchTest
static final ArchRule controller_must_not_use_persistence_adapter =
    noClasses()
        .that().resideInAPackage("..adapter.in.rest..")
        .should().dependOnClassesThat()
        .resideInAPackage("..adapter.out.persistence..");
~~~

Các rule cần điều chỉnh package pattern theo project thực tế. Chạy chúng trong build để ngăn code mới đưa JPA vào domain hoặc khiến controller gọi repository adapter trực tiếp.

## 12. Tái cấu trúc theo lát cắt nhỏ, không viết lại toàn bộ

Một trình tự an toàn:

1. **Đo hành vi hiện tại:** thêm characterization tests cho endpoint và error contract.
2. **Tách transport DTO:** ngừng bind/serialize trực tiếp JPA entity.
3. **Đưa business rule vào domain:** trích xuất method và giữ nguyên semantics.
4. **Định nghĩa input/output ports:** xác định use case và dependency cần thiết.
5. **Di chuyển orchestration:** tạo use case thuần, test bằng fake.
6. **Bọc persistence:** triển khai repository port và mapper trong adapter.
7. **Đặt transaction boundary:** kiểm tra tất cả write cần atomic cùng transaction.
8. **Chuyển wiring:** lắp ghép tại composition root.
9. **Xóa code cũ:** bỏ business rule trùng lặp và framework dependency không còn cần.
10. **Thêm architecture rule:** ngăn controller truy cập persistence, domain/application import framework.

Nếu nhiều controller hoặc message consumer đang gọi service cũ, có thể giữ một facade tạm thời chỉ delegate sang use case. Di chuyển caller từng nhóm, sau đó xóa facade. Không duy trì hai nơi cùng chứa business rule.

Sau mỗi bước, chạy test phù hợp và review diff. Giữ route/API contract ổn định trừ khi có yêu cầu thay đổi riêng.

## 13. Anti-pattern và checklist

| Anti-pattern | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Chỉ đổi tên Service thành UseCase | Framework coupling vẫn còn | Loại imports/annotations hạ tầng khỏi application |
| Chuyển toàn bộ code controller sang service mới | Chỉ di chuyển vị trí, không tách trách nhiệm | Phân loại transport, policy, orchestration, persistence |
| Use case trả ResponseEntity | Application phụ thuộc HTTP | Trả application result |
| Domain entity mang @Entity/@JsonProperty | ORM/API coupling | Persistence model và DTO riêng |
| Application gọi JpaRepository | Dependency Rule bị đảo | Output port do application sở hữu |
| Controller gọi repository để kiểm tra policy | Business rule phân tán | Gọi input port |
| Transaction đặt tùy tiện ở nhiều layer | Atomicity khó hiểu | Một boundary rõ qua TransactionRunner |
| Viết lại endpoint cùng lúc với refactor | Khó phân biệt regression | Characterization tests và thay đổi nhỏ |
| Giữ facade cũ vô thời hạn | Hai đường thực thi cùng tồn tại | Đặt mốc xóa facade sau migration |

Checklist review:
- Controller chỉ xử lý HTTP và mapping DTO?
- Business invariant nằm trong domain?
- Use case điều phối qua ports, không import framework?
- Persistence adapter map row ↔ domain?
- Transaction boundary bao trùm các thay đổi cần atomic?
- Composition root là nơi lắp ghép implementation?
- Characterization tests giữ hành vi cũ?
- Domain/use case tests chạy không cần Spring context?
- Adapter integration tests kiểm tra transaction và mapping thật?
- Code cũ/facade được loại bỏ sau khi caller di chuyển?

## 14. Tổng kết

Tách nghiệp vụ khỏi controller và service phụ thuộc framework là quá trình đưa từng trách nhiệm về đúng boundary. Controller nhận request và trả response; domain giữ invariant; application use case điều phối; adapter triển khai persistence/integration ports; composition root lắp ghép framework.

Hãy bắt đầu bằng characterization tests, tách DTO và domain behavior, rồi chuyển từng use case sang application ports. Mỗi bước cần có test tương ứng để giữ hành vi và tránh refactor lớn không kiểm soát.

**Mục tiêu không phải tạo thêm nhiều lớp. Mục tiêu là để business policy có thể thay đổi và kiểm thử mà không cần thay đổi controller, ORM hay framework.**
