# DTO, persistence model và domain entity bị dùng chung qua mọi ranh giới

## 1. Dùng chung một model khiến các ranh giới bị dính vào nhau

Một API đăng ký khóa học có thể nhận JSON, lưu database và thực thi quy tắc nghiệp vụ. Nếu cả ba việc cùng dùng một class Enrollment, class đó thường tích lũy annotation Jackson, JPA và các field phục vụ HTTP:

~~~java
@Entity
public class Enrollment {
    @Id
    private UUID id;

    @JsonProperty("student_id")
    private UUID studentId;

    @ManyToOne(fetch = FetchType.LAZY)
    private CourseEntity course;

    private String status;
    private boolean adminOverride;
}
~~~

Lúc đầu cách làm này có vẻ tiết kiệm mapper. Nhưng thay đổi schema có thể làm thay đổi JSON; thay đổi API có thể tác động ORM; field nội bộ có thể vô tình bị serialize; domain model phải mang dependency framework và khó kiểm thử độc lập.

Clean Architecture yêu cầu tách chính sách nghiệp vụ khỏi giao diện, database và framework theo Dependency Rule. Vì vậy cần nhận diện ba loại model có mục đích khác nhau:

- **Domain entity:** biểu diễn khái niệm nghiệp vụ, bảo vệ invariant và hành vi.
- **Persistence model:** biểu diễn cách dữ liệu được lưu/truy vấn bằng ORM hoặc database schema.
- **DTO (Data Transfer Object):** biểu diễn dữ liệu đi qua một boundary, chẳng hạn HTTP request/response hoặc application input/output.

Không có nghĩa mỗi class phải được nhân bản máy móc. Mỗi boundary cần một model phù hợp với contract và ownership của nó; khi hai model thực sự có cùng trách nhiệm, cấu trúc và vòng đời, có thể cân nhắc dùng chung có chủ đích. Việc dùng một class làm model mặc định cho mọi boundary mới là dấu hiệu coupling cần xem xét.

Sau bài, người học có thể:
- Phân biệt domain entity, persistence model và DTO.
- Nhận diện rò rỉ ORM/serialization vào domain.
- Đặt mapper ở adapter sở hữu boundary.
- Giữ invariant domain và API contract độc lập với schema.
- Viết test cho mapping, persistence, serialization và hướng phụ thuộc.

## 2. Ba model, ba trách nhiệm

| Model | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| Domain entity | Nghiệp vụ cho phép trạng thái/hành vi nào? | Enrollment.confirm() |
| Persistence model | Dữ liệu được lưu trong bảng/column/relationship ra sao? | EnrollmentRow với JPA mapping |
| DTO | Dữ liệu nào đi qua boundary? | CreateEnrollmentRequest, EnrollmentResponse |
| Application DTO | Use case nhận/trả dữ liệu nào? | EnrollStudentCommand, EnrollmentResult |

### Domain entity

Domain entity có identity, state và hành vi nghiệp vụ. Nó bảo vệ invariant bất kể dữ liệu đến từ REST, message hay database.

### Persistence model

Persistence model phục vụ ORM, query, index, foreign key, lazy/eager loading, optimistic version hoặc schema migration. Nó có thể chứa annotation và cấu trúc quan hệ phù hợp database.

### DTO

DTO là dữ liệu trao đổi qua một boundary. API request/response phải ổn định theo consumer contract; application DTO phải phục vụ use case và không nhất thiết trùng JSON. Không gửi entity ORM hoặc domain object trực tiếp ra ngoài.

## 3. Ranh giới và vị trí mapping trong Clean Architecture

Một luồng tạo đăng ký có thể đi qua:

~~~mermaid
flowchart LR
    HTTP["HTTP Request DTO"] --> IN["Inbound adapter mapper"]
    IN --> UC["Application input port / use case"]
    UC --> DOM["Domain entity"]
    UC --> OUT["Output port"]
    OUT --> PERSIST["Persistence adapter"]
    PERSIST --> ROW["Persistence model"]
    ROW --> DB[("Database")]
~~~

Đọc dữ liệu đi theo chiều ngược: persistence adapter chuyển persistence model thành domain entity; use case tạo output DTO; inbound adapter chuyển output thành HTTP response DTO.

Nguyên tắc đặt mapper:
- HTTP DTO ↔ application input/output DTO: inbound adapter.
- Domain entity ↔ persistence model: outbound persistence adapter.
- Message schema ↔ application command/event: message adapter.
- Domain entity không tự biết cách serialize JSON hoặc ánh xạ JPA.
- Persistence model không được trả ra khỏi adapter như một phần của application contract.

Application có thể định nghĩa input/output DTO riêng vì đây là boundary của use case. REST adapter chịu trách nhiệm chuyển JSON transport model sang application input model.

## 4. Domain entity giữ invariant, không giữ annotation hạ tầng

Ví dụ domain model:

~~~java
package com.acme.enrollment.domain;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public final class Enrollment {
    public enum Status { PENDING, CONFIRMED, CANCELLED }

    private final UUID id;
    private final UUID studentId;
    private final UUID courseId;
    private Status status;
    private Instant confirmedAt;

    private Enrollment(
        UUID id, UUID studentId, UUID courseId,
        Status status, Instant confirmedAt
    ) {
        this.id = Objects.requireNonNull(id);
        this.studentId = Objects.requireNonNull(studentId);
        this.courseId = Objects.requireNonNull(courseId);
        this.status = Objects.requireNonNull(status);
        this.confirmedAt = confirmedAt;
        validate();
    }

    public static Enrollment start(
        UUID id, UUID studentId, UUID courseId
    ) {
        return new Enrollment(
            id, studentId, courseId, Status.PENDING, null
        );
    }

    public static Enrollment reconstitute(
        UUID id, UUID studentId, UUID courseId,
        Status status, Instant confirmedAt
    ) {
        return new Enrollment(id, studentId, courseId, status, confirmedAt);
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
    public UUID studentId() { return studentId; }
    public UUID courseId() { return courseId; }
    public Status status() { return status; }
    public Instant confirmedAt() { return confirmedAt; }
}
~~~

Domain không import jakarta.persistence, Jackson hay Spring. Constructor/factory bảo vệ trạng thái hợp lệ; use case gọi hành vi confirm, thay vì gán status tùy tiện.

reconstitute dành cho persistence adapter khôi phục trạng thái đã lưu và vẫn kiểm invariant. Không dùng factory này để bypass validation khi tạo nghiệp vụ mới.

## 5. Persistence model phản ánh schema, không thay thế domain

JPA entity nằm ở adapter persistence:

~~~java
package com.acme.enrollment.adapter.persistence;

import jakarta.persistence.*;
import java.time.Instant;
import java.util.UUID;

@Entity
@Table(
    name = "enrollments",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_enrollment_student_course",
        columnNames = {"student_id", "course_id"}
    )
)
class EnrollmentRow {
    @Id
    UUID id;

    @Column(name = "student_id", nullable = false)
    UUID studentId;

    @Column(name = "course_id", nullable = false)
    UUID courseId;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    EnrollmentStatusRow status;

    @Column(name = "confirmed_at")
    Instant confirmedAt;

    @Version
    long version;

    protected EnrollmentRow() {}
}

enum EnrollmentStatusRow {
    PENDING, CONFIRMED, CANCELLED
}
~~~

Ví dụ trên minh họa schema mapping đơn giản. Trong dự án thực tế, persistence model có thể dùng enum riêng, embedded value, foreign-key ID, audit columns hoặc quan hệ ORM. Tránh để kiểu dữ liệu ORM đi vào domain.

Không nhất thiết phải tạo object graph JPA cho mọi quan hệ. Lưu foreign key ID thay vì @ManyToOne có thể giảm lazy-loading và coupling; lựa chọn phụ thuộc query và transaction của adapter.

## 6. Mapper giữa domain và persistence model

Mapper thuộc persistence adapter vì adapter sở hữu schema và ORM:

~~~java
package com.acme.enrollment.adapter.persistence;

import com.acme.enrollment.domain.Enrollment;

final class EnrollmentMapper {
    Enrollment toDomain(EnrollmentRow row) {
        return Enrollment.reconstitute(
            row.id,
            row.studentId,
            row.courseId,
            Enrollment.Status.valueOf(row.status.name()),
            row.confirmedAt
        );
    }

    EnrollmentRow toRow(Enrollment domain) {
        EnrollmentRow row = new EnrollmentRow();
        row.id = domain.id();
        row.studentId = domain.studentId();
        row.courseId = domain.courseId();
        row.status = EnrollmentStatusRow.valueOf(domain.status().name());
        row.confirmedAt = domain.confirmedAt();
        return row;
    }
}
~~~

Repository adapter dùng mapper ở điểm vào/ra:

~~~java
public final class SqlEnrollmentRepository implements EnrollmentRepository {
    private final SpringDataEnrollmentRepository jpa;
    private final EnrollmentMapper mapper;

    public SqlEnrollmentRepository(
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

Trong ví dụ minh họa, save đơn giản phù hợp khi adapter kiểm soát insert/update và version. Nếu cần cập nhật entity đang được quản lý, adapter có thể load row, áp dụng mapping có chọn lọc rồi flush để giữ optimistic version; không sao chép @Version từ domain một cách tùy tiện.

Mapper phải xử lý rõ:
- Enum/value mapping và giá trị null.
- Field mới/cũ trong migration.
- Optimistic locking/version.
- Quan hệ và aggregate ownership.
- Default database có thể tạo khi insert.
- Không để lazy proxy hoặc ORM collection thoát khỏi adapter.

## 7. DTO cho API và application boundary

HTTP request chỉ chứa dữ liệu client được phép gửi:

~~~java
package com.acme.enrollment.adapter.in.rest;

import jakarta.validation.constraints.NotNull;
import java.util.UUID;

public record CreateEnrollmentRequest(
    @NotNull UUID studentId,
    @NotNull UUID courseId
) {}
~~~

Application input model diễn đạt use case:

~~~java
package com.acme.enrollment.application.port.in;

import java.util.UUID;

public record EnrollStudentCommand(
    UUID studentId,
    UUID courseId
) {}
~~~

Output model:

~~~java
package com.acme.enrollment.application.port.in;

import java.time.Instant;
import java.util.UUID;

public record EnrollmentResult(
    UUID enrollmentId,
    String status,
    Instant confirmedAt
) {}
~~~

HTTP response là contract công khai riêng:

~~~java
package com.acme.enrollment.adapter.in.rest;

import java.time.Instant;
import java.util.UUID;

public record EnrollmentResponse(
    UUID id,
    String state,
    Instant confirmedAt
) {}
~~~

Controller chuyển đổi tại inbound adapter:

~~~java
@PostMapping("/enrollments")
ResponseEntity<EnrollmentResponse> create(
    @Valid @RequestBody CreateEnrollmentRequest request
) {
    EnrollmentResult result = enrollStudent.execute(
        new EnrollStudentCommand(request.studentId(), request.courseId())
    );

    return ResponseEntity.status(HttpStatus.CREATED).body(
        new EnrollmentResponse(
            result.enrollmentId(),
            result.status(),
            result.confirmedAt()
        )
    );
}
~~~

Client thấy field id và state; application có thể dùng tên enrollmentId và status. Đổi JSON naming hoặc thêm hypermedia không cần làm thay đổi domain.

## 8. Không trả domain entity hoặc persistence entity qua API

Trả thẳng entity tạo nhiều rủi ro:

| Rủi ro | Ví dụ |
| --- | --- |
| Lộ dữ liệu | Response serialize internalNote, adminOverride hoặc audit field |
| Contract vô tình đổi | Thêm field entity làm JSON thay đổi |
| Lazy loading | Serializer truy cập quan hệ ngoài transaction |
| Vòng tham chiếu | Course có Enrollment, Enrollment lại có Course |
| ORM leakage | Proxy/annotation phụ thuộc persistence provider |
| Mass assignment | Client gửi field mà server không nên cho phép cập nhật |
| Business invariant bị bypass | Controller bind trực tiếp vào mutable entity |

Request DTO là allowlist input. Không nhận object domain/entity hoàn chỉnh từ client rồi lưu thẳng. Use case phải xác thực identity, authorization và policy trước khi gọi domain behavior.

## 9. Kiểm thử từng boundary độc lập

### Domain test: invariant không phụ thuộc ORM

~~~java
@Test
void confirmsPendingEnrollment() {
    Enrollment enrollment =
        Enrollment.start(id, studentId, courseId);

    enrollment.confirm(Instant.parse("2026-01-10T10:00:00Z"));

    assertEquals(Enrollment.Status.CONFIRMED, enrollment.status());
}

@Test
void cannotConfirmTwice() {
    Enrollment enrollment =
        Enrollment.start(id, studentId, courseId);
    enrollment.confirm(Instant.parse("2026-01-10T10:00:00Z"));

    assertThrows(
        IllegalStateException.class,
        () -> enrollment.confirm(Instant.parse("2026-01-11T10:00:00Z"))
    );
}
~~~

Test này chứng minh domain policy và không cần Spring context/database.

### Mapper test: round-trip không làm mất dữ liệu nghiệp vụ

~~~java
@Test
void mapsDomainToRowAndBack() {
    var domain = Enrollment.start(id, studentId, courseId);
    domain.confirm(Instant.parse("2026-01-10T10:00:00Z"));

    EnrollmentRow row = mapper.toRow(domain);
    Enrollment restored = mapper.toDomain(row);

    assertEquals(domain.id(), restored.id());
    assertEquals(domain.studentId(), restored.studentId());
    assertEquals(domain.courseId(), restored.courseId());
    assertEquals(domain.status(), restored.status());
    assertEquals(domain.confirmedAt(), restored.confirmedAt());
}
~~~

Nếu persistence model có field không thuộc domain như version, createdAt hoặc audit metadata, test mapping các field đó ở adapter riêng; không ép chúng vào domain nếu nghiệp vụ không sở hữu.

### Persistence integration test

Dùng database test cùng engine production (ví dụ Testcontainers) để xác minh:
- Row insert/read được ánh xạ đúng.
- Enum, null, timestamp và unique constraint hoạt động.
- Optimistic locking phát hiện concurrent update.
- Migration tạo schema tương thích.
- Transaction rollback không để lại row dở dang.

Mapper unit test không chứng minh ORM flush, SQL dialect hoặc migration hoạt động.

### API serialization/contract test

~~~java
@Test
void responseExposesOnlyPublicContractFields() throws Exception {
    var response = new EnrollmentResponse(id, "CONFIRMED", confirmedAt);

    String json = objectMapper.writeValueAsString(response);

    assertThat(json).contains("\"id\"");
    assertThat(json).contains("\"state\":\"CONFIRMED\"");
    assertThat(json).doesNotContain("studentId");
    assertThat(json).doesNotContain("adminOverride");
}
~~~

Test bổ sung cho request validation, backward compatibility và status/error mapping. Không kiểm tra JSON bằng cách serialize domain entity; kiểm tra đúng DTO mà API công bố.

## 10. Kiểm thử kiến trúc để phát hiện model dùng sai ranh giới

ArchUnit có thể ngăn domain phụ thuộc ORM/serialization framework và ngăn API adapter phụ thuộc persistence model:

~~~java
@ArchTest
static final ArchRule domain_must_not_depend_on_persistence_or_json =
    noClasses()
        .that().resideInAPackage("..domain..")
        .should().dependOnClassesThat()
        .resideInAnyPackage(
            "jakarta.persistence..",
            "org.hibernate..",
            "com.fasterxml.jackson.."
        );

@ArchTest
static final ArchRule rest_adapter_must_not_expose_persistence_rows =
    noClasses()
        .that().resideInAPackage("..adapter.in.rest..")
        .should().dependOnClassesThat()
        .resideInAPackage("..adapter.persistence..");
~~~

Rule thứ hai có thể cần điều chỉnh nếu ứng dụng gom adapter trong package khác. Mục tiêu là REST controller không biết EnrollmentRow, JPA repository hoặc ORM proxy. Mapper/assembler đặt ở inbound boundary phù hợp sẽ giữ trách nhiệm chuyển đổi rõ ràng.

Có thể bổ sung rule:
- Domain không import adapter.
- Application không import jakarta.persistence, Spring MVC hoặc Jackson.
- DTO REST chỉ được dùng trong inbound adapter.
- Persistence row chỉ được dùng trong persistence adapter.
- Không có dependency cycle giữa các package boundary.

## 11. Khi nào có thể dùng chung model?

Không cần tạo ba bản sao nếu không có ba trách nhiệm khác nhau. Có thể dùng chung khi:
- Model là immutable value/contract nhỏ, không mang ORM hoặc transport annotation.
- Hai boundary thuộc cùng ownership và có cùng semantics/version lifecycle.
- Không lộ field nội bộ, không bypass invariant.
- Việc dùng chung không buộc consumer phụ thuộc schema hoặc framework của producer.

Ví dụ UUID, Money hoặc CourseId có thể dùng xuyên nhiều lớp nếu chúng là value type thuần và ownership rõ. Nhưng EnrollmentRow có lifecycle/schema khác Enrollment domain; CreateEnrollmentRequest có security/validation contract khác cả hai.

Không tạo mapper cho từng field một cách máy móc. Mapping có thể dùng constructor, static factory, MapStruct hoặc code thủ công. Điều cần bảo vệ là boundary và semantics, không phải số lượng class.

## 12. Anti-pattern và checklist

| Anti-pattern | Hệ quả | Cách sửa |
| --- | --- | --- |
| Một class vừa @Entity vừa là HTTP response | Framework và contract dính nhau | Tách persistence model và response DTO |
| Controller bind thẳng domain entity | Client có thể sửa field nội bộ | Request DTO + use case validation |
| Trả JPA entity từ repository port | ORM leakage, lazy loading | Adapter map sang domain |
| Domain import Jackson/JPA | Domain khó độc lập | Annotation/serialization ở adapter |
| DTO chứa business rule | Policy phân tán ở giao diện | Domain/use case giữ invariant |
| Mapper nằm trong domain | Domain biết schema/transport | Đặt mapper ở adapter sở hữu boundary |
| DTO dùng chung mọi service | Version/release coupling | Contract versioned và model theo consumer |
| MapStruct tự động bỏ qua field | Mất dữ liệu âm thầm | Mapping explicit và test field quan trọng |

Checklist review:
- Domain entity có giữ identity, invariant và hành vi?
- Persistence model chỉ nằm trong adapter lưu trữ?
- Request/response DTO có phản ánh public API contract?
- Application input/output DTO có đúng nhu cầu use case?
- Mapper có nằm ở boundary sở hữu hai model?
- Có ngăn ORM proxy/entity thoát khỏi persistence adapter?
- Có ngăn mass assignment và lộ field nội bộ?
- Có test domain, mapper, persistence, serialization và architecture?
- Schema migration có thể thay đổi mà không buộc API contract đổi theo?
- Việc dùng chung model có lý do ownership/semantics rõ ràng?

## 13. Tổng kết

Domain entity, persistence model và DTO giải quyết ba vấn đề khác nhau: **nghiệp vụ, lưu trữ và trao đổi dữ liệu**. Dùng chung chúng qua mọi boundary khiến thay đổi ORM, schema hoặc API lan sang các phần không liên quan, làm yếu Dependency Rule và tăng nguy cơ lộ dữ liệu.

Trong Clean Architecture, domain giữ invariant; application định nghĩa input/output contract của use case; inbound adapter map HTTP/message DTO; outbound adapter map persistence model; composition root lắp ghép implementation. Kiểm thử từng boundary để bảo đảm mapping không mất semantics và không có framework leakage.

**Tách model theo trách nhiệm và ownership, không theo thói quen tạo class.** Mỗi model nên thay đổi vì lý do thuộc boundary mà nó đại diện.
# DTO, persistence model và domain entity bị dùng chung qua mọi ranh giới

## 1. Dấu hiệu vi phạm: một class phục vụ mọi boundary

Một API đăng ký khóa học cần nhận JSON, thực thi quy tắc nghiệp vụ và lưu dữ liệu. Nếu cả ba việc cùng dùng một class Enrollment, class đó thường tích lũy annotation Jackson, JPA và các field phục vụ giao diện:

~~~java
@Entity
public class Enrollment {
    @Id
    private UUID id;

    @JsonProperty("student_id")
    private UUID studentId;

    @ManyToOne(fetch = FetchType.LAZY)
    private CourseEntity course;

    private String status;
    private boolean adminOverride;
}
~~~

Cách làm này có vẻ tiết kiệm mapper, nhưng tạo ra coupling:
- Thay đổi schema có thể làm thay đổi JSON response.
- Thay đổi API có thể buộc sửa mapping ORM.
- Field nội bộ có thể vô tình được serialize ra client.
- Domain phải phụ thuộc framework và khó kiểm thử độc lập.
- Lazy-loading, proxy và transaction của ORM có thể rò ra ngoài adapter.
- Client có thể gửi field mà nghiệp vụ không cho phép sửa.

Clean Architecture yêu cầu tách chính sách nghiệp vụ khỏi giao diện, database và framework theo Dependency Rule. Vì vậy cần phân biệt ba loại model:

- **Domain entity:** biểu diễn khái niệm nghiệp vụ, identity, invariant và hành vi.
- **Persistence model:** biểu diễn cách dữ liệu được lưu/truy vấn theo schema và ORM.
- **DTO (Data Transfer Object):** biểu diễn dữ liệu đi qua một boundary, chẳng hạn HTTP request/response hoặc application input/output.

Không có nghĩa mỗi class phải được nhân bản máy móc. Chỉ nên dùng chung khi trách nhiệm, semantics, ownership và vòng đời thay đổi thực sự giống nhau. Dùng một model mặc định cho mọi boundary mới là dấu hiệu coupling cần xem xét.

Sau bài, người học có thể:
- Phân biệt domain entity, persistence model và DTO.
- Nhận diện ORM/serialization leakage vào domain.
- Đặt mapper tại adapter sở hữu boundary.
- Giữ invariant domain và API contract độc lập với schema.
- Kiểm thử domain behavior, mapping, persistence, serialization và hướng phụ thuộc.

## 2. Ba model, ba trách nhiệm

| Model | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| Domain entity | Nghiệp vụ cho phép trạng thái/hành vi nào? | Enrollment.confirm() |
| Persistence model | Dữ liệu được lưu trong bảng/cột/quan hệ ra sao? | EnrollmentRow với JPA mapping |
| API DTO | Client được gửi/nhận contract nào? | CreateEnrollmentRequest, EnrollmentResponse |
| Application DTO | Use case nhận/trả dữ liệu nào? | EnrollStudentCommand, EnrollmentResult |

### Domain entity

Domain entity có identity, state và hành vi nghiệp vụ. Nó bảo vệ invariant bất kể dữ liệu đến từ REST, message hay database. Nó không cần biết tên cột, JSON property hay ORM annotation.

### Persistence model

Persistence model phục vụ ORM, query, index, foreign key, lazy/eager loading, optimistic version và schema migration. Nó có thể chứa annotation, field kỹ thuật và quan hệ phù hợp database.

### DTO

DTO là dữ liệu trao đổi qua một boundary. API request/response phản ánh public contract của client; application input/output DTO phục vụ use case. Hai loại DTO này có thể khác nhau dù truyền cùng một ý nghĩa.

## 3. Mapping nằm ở boundary sở hữu hai model

Một luồng tạo đăng ký có thể đi qua:

~~~mermaid
flowchart LR
    HTTP["HTTP Request DTO"] --> IN["Inbound adapter mapper"]
    IN --> CMD["Application command"]
    CMD --> UC["Use case"]
    UC --> DOM["Domain entity"]
    UC --> PORT["Output port"]
    PORT --> OUT["Persistence adapter"]
    OUT --> ROW["Persistence model"]
    ROW --> DB[("Database")]
~~~

Đọc dữ liệu đi theo chiều ngược: persistence adapter chuyển persistence model thành domain entity; use case tạo output model; inbound adapter chuyển output thành HTTP response DTO.

Nguyên tắc đặt mapper:
- HTTP DTO ↔ application input/output DTO: inbound adapter.
- Domain entity ↔ persistence model: outbound persistence adapter.
- Message schema ↔ application command/event: message adapter.
- Domain entity không tự serialize JSON hoặc ánh xạ JPA.
- Persistence model không thoát khỏi adapter thành application contract.

Application có thể sở hữu input/output DTO vì đó là boundary của use case. REST adapter chịu trách nhiệm chuyển JSON transport model sang application input model.

## 4. Domain entity giữ invariant, không giữ annotation hạ tầng

Ví dụ domain model:

~~~java
package com.acme.enrollment.domain;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public final class Enrollment {
    public enum Status { PENDING, CONFIRMED, CANCELLED }

    private final UUID id;
    private final UUID studentId;
    private final UUID courseId;
    private Status status;
    private Instant confirmedAt;

    private Enrollment(
        UUID id, UUID studentId, UUID courseId,
        Status status, Instant confirmedAt
    ) {
        this.id = Objects.requireNonNull(id);
        this.studentId = Objects.requireNonNull(studentId);
        this.courseId = Objects.requireNonNull(courseId);
        this.status = Objects.requireNonNull(status);
        this.confirmedAt = confirmedAt;
        validate();
    }

    public static Enrollment start(
        UUID id, UUID studentId, UUID courseId
    ) {
        return new Enrollment(
            id, studentId, courseId, Status.PENDING, null
        );
    }

    public static Enrollment reconstitute(
        UUID id, UUID studentId, UUID courseId,
        Status status, Instant confirmedAt
    ) {
        return new Enrollment(id, studentId, courseId, status, confirmedAt);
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
    public UUID studentId() { return studentId; }
    public UUID courseId() { return courseId; }
    public Status status() { return status; }
    public Instant confirmedAt() { return confirmedAt; }
}
~~~

Domain không import JPA, Jackson hay Spring. Constructor/factory bảo vệ trạng thái hợp lệ; use case gọi hành vi confirm thay vì gán status tùy tiện.

Factory reconstitute dành cho persistence adapter khôi phục state đã lưu và vẫn kiểm invariant. Không dùng factory này để bỏ qua validation khi tạo nghiệp vụ mới.

## 5. Persistence model phản ánh schema, không thay thế domain

JPA entity nằm trong adapter persistence:

~~~java
package com.acme.enrollment.adapter.persistence;

import jakarta.persistence.*;
import java.time.Instant;
import java.util.UUID;

@Entity
@Table(
    name = "enrollments",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_enrollment_student_course",
        columnNames = {"student_id", "course_id"}
    )
)
class EnrollmentRow {
    @Id
    UUID id;

    @Column(name = "student_id", nullable = false)
    UUID studentId;

    @Column(name = "course_id", nullable = false)
    UUID courseId;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    EnrollmentStatusRow status;

    @Column(name = "confirmed_at")
    Instant confirmedAt;

    @Version
    long version;

    protected EnrollmentRow() {}
}

enum EnrollmentStatusRow {
    PENDING, CONFIRMED, CANCELLED
}
~~~

Persistence enum được tách khỏi domain enum. Nhờ vậy schema có thể dùng tên legacy hoặc code lưu trữ riêng mà không buộc domain/API phải đổi theo. Nếu hai enum có cùng tên, mapper vẫn nên ánh xạ tường minh để việc đổi tên được review.

Không nhất thiết tạo object graph JPA cho mọi quan hệ. Lưu foreign key ID thay vì @ManyToOne có thể giảm lazy-loading và coupling; lựa chọn phụ thuộc query và transaction của adapter.

## 6. Mapper giữa domain và persistence model

Mapper thuộc persistence adapter vì adapter sở hữu schema và ORM:

~~~java
package com.acme.enrollment.adapter.persistence;

import com.acme.enrollment.domain.Enrollment;

final class EnrollmentMapper {
    Enrollment toDomain(EnrollmentRow row) {
        return Enrollment.reconstitute(
            row.id,
            row.studentId,
            row.courseId,
            toDomainStatus(row.status),
            row.confirmedAt
        );
    }

    EnrollmentRow toRow(Enrollment domain) {
        EnrollmentRow row = new EnrollmentRow();
        row.id = domain.id();
        row.studentId = domain.studentId();
        row.courseId = domain.courseId();
        row.status = toRowStatus(domain.status());
        row.confirmedAt = domain.confirmedAt();
        return row;
    }

    private Enrollment.Status toDomainStatus(EnrollmentStatusRow status) {
        return switch (status) {
            case PENDING -> Enrollment.Status.PENDING;
            case CONFIRMED -> Enrollment.Status.CONFIRMED;
            case CANCELLED -> Enrollment.Status.CANCELLED;
        };
    }

    private EnrollmentStatusRow toRowStatus(Enrollment.Status status) {
        return switch (status) {
            case PENDING -> EnrollmentStatusRow.PENDING;
            case CONFIRMED -> EnrollmentStatusRow.CONFIRMED;
            case CANCELLED -> EnrollmentStatusRow.CANCELLED;
        };
    }
}
~~~

Repository adapter dùng mapper ở điểm vào/ra:

~~~java
public final class SqlEnrollmentRepository implements EnrollmentRepository {
    private final SpringDataEnrollmentRepository jpa;
    private final EnrollmentMapper mapper;

    public SqlEnrollmentRepository(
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

Ví dụ save ở trên minh họa insert hoặc adapter đơn giản. Khi cập nhật entity đang được ORM quản lý, adapter có thể load row, áp dụng mapping có chọn lọc rồi flush để giữ optimistic version; không sao chép @Version từ domain một cách tùy tiện.

Mapper cần xử lý rõ enum, null, timestamp, migration, database defaults, version và aggregate ownership. Không để lazy proxy hoặc ORM collection thoát khỏi adapter.

## 7. DTO cho API và application boundary

HTTP request chỉ chứa dữ liệu client được phép gửi:

~~~java
package com.acme.enrollment.adapter.in.rest;

import jakarta.validation.constraints.NotNull;
import java.util.UUID;

public record CreateEnrollmentRequest(
    @NotNull UUID studentId,
    @NotNull UUID courseId
) {}
~~~

Application input model diễn đạt use case:

~~~java
package com.acme.enrollment.application.port.in;

import java.util.UUID;

public record EnrollStudentCommand(
    UUID studentId,
    UUID courseId
) {}
~~~

Application output model:

~~~java
package com.acme.enrollment.application.port.in;

import java.time.Instant;
import java.util.UUID;

public record EnrollmentResult(
    UUID enrollmentId,
    Enrollment.Status status,
    Instant confirmedAt
) {}
~~~

HTTP response là contract công khai riêng:

~~~java
package com.acme.enrollment.adapter.in.rest;

import java.time.Instant;
import java.util.UUID;

public record EnrollmentResponse(
    UUID id,
    String state,
    Instant confirmedAt
) {}
~~~

Controller chuyển đổi tại inbound adapter:

~~~java
@PostMapping("/enrollments")
ResponseEntity<EnrollmentResponse> create(
    @Valid @RequestBody CreateEnrollmentRequest request
) {
    EnrollmentResult result = enrollStudent.execute(
        new EnrollStudentCommand(request.studentId(), request.courseId())
    );

    return ResponseEntity.status(HttpStatus.CREATED).body(
        new EnrollmentResponse(
            result.enrollmentId(),
            result.status().name(),
            result.confirmedAt()
        )
    );
}
~~~

Client thấy field id và state; application có thể dùng enrollmentId và status. Đổi JSON naming hoặc thêm hypermedia không cần làm thay đổi domain.

## 8. Không trả domain entity hoặc persistence entity qua API

Trả thẳng entity tạo nhiều rủi ro:

| Rủi ro | Ví dụ |
| --- | --- |
| Lộ dữ liệu | Response serialize internalNote, adminOverride hoặc audit field |
| Contract vô tình đổi | Thêm field entity làm JSON thay đổi |
| Lazy loading | Serializer truy cập quan hệ ngoài transaction |
| Vòng tham chiếu | Course có Enrollment, Enrollment lại có Course |
| ORM leakage | Proxy/annotation phụ thuộc persistence provider |
| Mass assignment | Client gửi field server không cho phép cập nhật |
| Bypass invariant | Controller bind trực tiếp vào mutable entity |

Request DTO là allowlist input. Không nhận domain/entity hoàn chỉnh từ client rồi lưu thẳng. Use case phải xác thực identity, authorization và policy trước khi gọi domain behavior.

## 9. Kiểm thử domain và mapper độc lập

### Domain test: invariant không phụ thuộc ORM

~~~java
@Test
void confirmsPendingEnrollment() {
    Enrollment enrollment =
        Enrollment.start(id, studentId, courseId);

    enrollment.confirm(Instant.parse("2026-01-10T10:00:00Z"));

    assertEquals(Enrollment.Status.CONFIRMED, enrollment.status());
}

@Test
void cannotConfirmTwice() {
    Enrollment enrollment =
        Enrollment.start(id, studentId, courseId);
    enrollment.confirm(Instant.parse("2026-01-10T10:00:00Z"));

    assertThrows(
        IllegalStateException.class,
        () -> enrollment.confirm(Instant.parse("2026-01-11T10:00:00Z"))
    );
}
~~~

Test này chứng minh domain policy và không cần Spring context/database.

### Mapper test: round-trip không làm mất dữ liệu nghiệp vụ

~~~java
@Test
void mapsDomainToRowAndBack() {
    var domain = Enrollment.start(id, studentId, courseId);
    domain.confirm(Instant.parse("2026-01-10T10:00:00Z"));

    EnrollmentRow row = mapper.toRow(domain);
    Enrollment restored = mapper.toDomain(row);

    assertEquals(domain.id(), restored.id());
    assertEquals(domain.studentId(), restored.studentId());
    assertEquals(domain.courseId(), restored.courseId());
    assertEquals(domain.status(), restored.status());
    assertEquals(domain.confirmedAt(), restored.confirmedAt());
}
~~~

Nếu persistence model có field không thuộc domain như version, createdAt hoặc audit metadata, test mapping các field đó ở adapter riêng; không ép chúng vào domain nếu nghiệp vụ không sở hữu.

## 10. Kiểm thử persistence và API contract

### Persistence integration test

Dùng database test cùng engine production (ví dụ Testcontainers) để xác minh:
- Row insert/read được ánh xạ đúng.
- Enum, null, timestamp và unique constraint hoạt động.
- Optimistic locking phát hiện concurrent update.
- Migration tạo schema tương thích.
- Transaction rollback không để lại row dở dang.

Mapper unit test không chứng minh ORM flush, SQL dialect hoặc migration hoạt động.

### API serialization/contract test

~~~java
@Test
void responseExposesOnlyPublicContractFields() throws Exception {
    var response = new EnrollmentResponse(id, "CONFIRMED", confirmedAt);

    String json = objectMapper.writeValueAsString(response);

    assertTrue(json.contains("\"id\""));
    assertTrue(json.contains("\"state\":\"CONFIRMED\""));
    assertFalse(json.contains("studentId"));
    assertFalse(json.contains("adminOverride"));
}
~~~

Test bổ sung cho request validation, backward compatibility và status/error mapping. Không kiểm tra JSON bằng cách serialize domain entity; hãy kiểm tra DTO mà API công bố.

## 11. Kiểm thử kiến trúc để phát hiện model dùng sai ranh giới

ArchUnit có thể ngăn domain phụ thuộc ORM/serialization framework và ngăn REST adapter phụ thuộc persistence model:

~~~java
@ArchTest
static final ArchRule domain_must_not_depend_on_persistence_or_json =
    noClasses()
        .that().resideInAPackage("..domain..")
        .should().dependOnClassesThat()
        .resideInAnyPackage(
            "jakarta.persistence..",
            "org.hibernate..",
            "com.fasterxml.jackson.."
        );

@ArchTest
static final ArchRule rest_adapter_must_not_depend_on_persistence_rows =
    noClasses()
        .that().resideInAPackage("..adapter.in.rest..")
        .should().dependOnClassesThat()
        .resideInAPackage("..adapter.persistence..");
~~~

Rule thứ hai có thể cần điều chỉnh theo package layout thực tế. Mục tiêu là REST controller không biết EnrollmentRow, JPA repository hoặc ORM proxy. Mapper/assembler đặt ở inbound boundary giữ trách nhiệm chuyển đổi rõ ràng.

Có thể bổ sung rule:
- Domain không import adapter.
- Application không import JPA, Spring MVC hoặc Jackson.
- REST DTO chỉ được dùng trong inbound adapter.
- Persistence row chỉ được dùng trong persistence adapter.
- Không có dependency cycle giữa các package boundary.

## 12. Khi nào có thể dùng chung model?

Không cần tạo ba bản sao nếu không có ba trách nhiệm khác nhau. Có thể dùng chung khi:
- Model là immutable value/contract nhỏ, không mang ORM hoặc transport annotation.
- Hai boundary thuộc cùng ownership và có cùng semantics/version lifecycle.
- Không lộ field nội bộ, không bypass invariant.
- Việc dùng chung không buộc consumer phụ thuộc schema hoặc framework của producer.

UUID, Money hoặc CourseId có thể dùng xuyên nhiều lớp nếu chúng là value type thuần và ownership rõ. Nhưng EnrollmentRow có lifecycle/schema khác Enrollment domain; CreateEnrollmentRequest có security/validation contract khác cả hai.

Không tạo mapper cho từng field một cách máy móc. Mapping có thể dùng constructor, static factory, MapStruct hoặc code thủ công. Điều cần bảo vệ là boundary và semantics, không phải số lượng class.

## 13. Anti-pattern và checklist

| Anti-pattern | Hệ quả | Cách sửa |
| --- | --- | --- |
| Một class vừa @Entity vừa là HTTP response | Framework và contract dính nhau | Tách persistence model và response DTO |
| Controller bind thẳng domain entity | Client có thể sửa field nội bộ | Request DTO + use case validation |
| Trả JPA entity từ repository port | ORM leakage, lazy loading | Adapter map sang domain |
| Domain import Jackson/JPA | Domain khó độc lập | Annotation/serialization ở adapter |
| DTO chứa business rule | Policy phân tán ở giao diện | Domain/use case giữ invariant |
| Mapper nằm trong domain | Domain biết schema/transport | Đặt mapper ở adapter sở hữu boundary |
| DTO dùng chung mọi service | Version/release coupling | Contract versioned và model theo consumer |
| MapStruct tự động bỏ qua field | Mất dữ liệu âm thầm | Mapping explicit và test field quan trọng |

Checklist review:
- Domain entity có giữ identity, invariant và hành vi?
- Persistence model chỉ nằm trong adapter lưu trữ?
- Request/response DTO có phản ánh public API contract?
- Application input/output DTO có đúng nhu cầu use case?
- Mapper có nằm ở boundary sở hữu hai model?
- Có ngăn ORM proxy/entity thoát khỏi persistence adapter?
- Có ngăn mass assignment và lộ field nội bộ?
- Có test domain, mapper, persistence, serialization và architecture?
- Schema migration có thể thay đổi mà không buộc API contract đổi theo?
- Việc dùng chung model có lý do ownership/semantics rõ ràng?

## 14. Tổng kết

Domain entity, persistence model và DTO giải quyết ba vấn đề khác nhau: **nghiệp vụ, lưu trữ và trao đổi dữ liệu**. Dùng chung chúng qua mọi boundary khiến thay đổi ORM, schema hoặc API lan sang các phần không liên quan, làm yếu Dependency Rule và tăng nguy cơ lộ dữ liệu.

Trong Clean Architecture, domain giữ invariant; application định nghĩa input/output contract của use case; inbound adapter map HTTP/message DTO; outbound adapter map persistence model; composition root lắp ghép implementation. Kiểm thử từng boundary để bảo đảm mapping không mất semantics và không có framework leakage.

**Tách model theo trách nhiệm và ownership, không theo thói quen tạo class.** Mỗi model nên thay đổi vì lý do thuộc boundary mà nó đại diện.
