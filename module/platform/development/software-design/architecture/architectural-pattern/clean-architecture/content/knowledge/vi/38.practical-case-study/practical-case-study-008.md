# Hoàn thiện kiểm thử miền, use case, adapter và Dependency Rule cho bài thực hành

## Mục tiêu

Trong bài thực hành này, ta hoàn thiện một luồng xác nhận đăng ký khóa học theo Clean Architecture. Sau bài học, người học có thể:

- Kiểm thử invariant của entity mà không cần framework.
- Kiểm thử use case qua input port và fake output port.
- Kiểm thử persistence adapter với database kiểm thử thật.
- Dùng architecture test để ngăn dependency đi sai chiều.
- Ghép các lớp bằng composition root và chọn đúng phạm vi test cho từng ranh giới.

## 1. Bài toán: xác nhận đăng ký khóa học

Một học viên đăng ký khóa học và nhận trạng thái PENDING. Hệ thống chỉ xác nhận đăng ký khi khoản thanh toán đã được ghi nhận. Một đăng ký chỉ được xác nhận một lần.

Quy tắc cần giữ:

1. Chỉ đăng ký PENDING mới được chuyển sang CONFIRMED.
2. Use case phải tìm đăng ký trong đúng tenant.
3. Nếu chưa thanh toán, không đổi trạng thái và không lưu.
4. Nếu thanh toán hợp lệ, ghi thời điểm xác nhận và lưu đăng ký.
5. Không để entity/use case phụ thuộc Spring, JDBC, ORM hoặc HTTP client.

Ta kiểm thử cùng một luồng ở bốn ranh giới: domain, application/use case, persistence adapter và dependency architecture.

## 2. Domain: giữ invariant trong entity

Entity chỉ chứa dữ liệu và hành vi miền. Nó không biết database hay trạng thái thanh toán bên ngoài.

~~~java
// domain/Enrollment.java
package example.domain;

import java.time.Instant;
import java.util.Objects;

public final class Enrollment {
    public enum Status { PENDING, CONFIRMED, CANCELLED }

    private final String id;
    private final String tenantId;
    private final String learnerId;
    private final String courseId;
    private final String paymentReference;
    private Status status;
    private Instant confirmedAt;

    public Enrollment(
        String id, String tenantId, String learnerId,
        String courseId, String paymentReference
    ) {
        this(id, tenantId, learnerId, courseId, paymentReference,
            Status.PENDING, null);
    }

    private Enrollment(
        String id, String tenantId, String learnerId,
        String courseId, String paymentReference,
        Status status, Instant confirmedAt
    ) {
        this.id = requireText(id);
        this.tenantId = requireText(tenantId);
        this.learnerId = requireText(learnerId);
        this.courseId = requireText(courseId);
        this.paymentReference = requireText(paymentReference);
        this.status = Objects.requireNonNull(status);
        if ((status == Status.CONFIRMED) != (confirmedAt != null)) {
            throw new IllegalArgumentException("INVALID_CONFIRMATION_STATE");
        }
        this.confirmedAt = confirmedAt;
    }

    public static Enrollment reconstitute(
        String id, String tenantId, String learnerId,
        String courseId, String paymentReference,
        Status status, Instant confirmedAt
    ) {
        return new Enrollment(
            id, tenantId, learnerId, courseId, paymentReference,
            status, confirmedAt
        );
    }

    public void confirm(Instant now) {
        Objects.requireNonNull(now);
        if (status != Status.PENDING) {
            throw new IllegalStateException("ENROLLMENT_NOT_PENDING");
        }
        status = Status.CONFIRMED;
        confirmedAt = now;
    }

    private static String requireText(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("REQUIRED_VALUE");
        }
        return value;
    }

    public String id() { return id; }
    public String tenantId() { return tenantId; }
    public String learnerId() { return learnerId; }
    public String courseId() { return courseId; }
    public String paymentReference() { return paymentReference; }
    public Status status() { return status; }
    public Instant confirmedAt() { return confirmedAt; }
}
~~~

Factory reconstitute dùng khi adapter khôi phục aggregate từ persistence. Nó kiểm tra tính nhất quán giữa status và confirmedAt để dữ liệu lỗi không âm thầm tạo entity sai invariant.

### Domain test

~~~java
import example.domain.Enrollment;
import java.time.Instant;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class EnrollmentTest {
    @Test
    void confirmsPendingEnrollmentAndRecordsTime() {
        var enrollment = new Enrollment(
            "en-1", "tenant-1", "learner-1", "course-1", "pay-1"
        );
        var now = Instant.parse("2026-12-10T09:00:00Z");

        enrollment.confirm(now);

        assertEquals(Enrollment.Status.CONFIRMED, enrollment.status());
        assertEquals(now, enrollment.confirmedAt());
    }

    @Test
    void cannotConfirmTwice() {
        var enrollment = new Enrollment(
            "en-1", "tenant-1", "learner-1", "course-1", "pay-1"
        );
        enrollment.confirm(Instant.EPOCH);

        assertThrows(
            IllegalStateException.class,
            () -> enrollment.confirm(Instant.EPOCH.plusSeconds(1))
        );
    }

    @Test
    void rejectsInconsistentRestoredState() {
        assertThrows(
            IllegalArgumentException.class,
            () -> Enrollment.reconstitute(
                "en-1", "tenant-1", "learner-1", "course-1", "pay-1",
                Enrollment.Status.CONFIRMED, null
            )
        );
    }
}
~~~

Domain test không khởi tạo Spring, database hoặc mock repository. Nó xác minh trực tiếp invariant của aggregate.

## 3. Application: định nghĩa port và điều phối use case

Use case cần đọc/ghi đăng ký và hỏi trạng thái thanh toán. Application sở hữu các interface này:

~~~java
// application/EnrollmentRepository.java
package example.application;

import example.domain.Enrollment;
import java.util.Optional;

public interface EnrollmentRepository {
    Optional<Enrollment> findById(String tenantId, String enrollmentId);
    void save(Enrollment enrollment);
}

// application/PaymentStatusReader.java
package example.application;

public interface PaymentStatusReader {
    boolean isPaid(String paymentReference);
}

// application/ConfirmEnrollmentCommand.java
package example.application;

public record ConfirmEnrollmentCommand(
    String tenantId, String enrollmentId
) {}

// application/ConfirmEnrollmentResult.java
package example.application;

public sealed interface ConfirmEnrollmentResult
    permits ConfirmEnrollmentResult.Confirmed,
            ConfirmEnrollmentResult.NotFound,
            ConfirmEnrollmentResult.PaymentPending,
            ConfirmEnrollmentResult.Rejected {
    record Confirmed(String enrollmentId) implements ConfirmEnrollmentResult {}
    record NotFound() implements ConfirmEnrollmentResult {}
    record PaymentPending() implements ConfirmEnrollmentResult {}
    record Rejected(Reason reason) implements ConfirmEnrollmentResult {}

    enum Reason { ALREADY_FINAL }
}
~~~

Use case dùng Clock được inject để thời gian xác nhận có thể kiểm thử xác định:

~~~java
// application/ConfirmEnrollmentInputPort.java
package example.application;

public interface ConfirmEnrollmentInputPort {
    ConfirmEnrollmentResult execute(ConfirmEnrollmentCommand command);
}

// application/ConfirmEnrollmentUseCase.java
package example.application;

import example.domain.Enrollment;
import java.time.Clock;
import java.util.Objects;

public final class ConfirmEnrollmentUseCase
        implements ConfirmEnrollmentInputPort {
    private final EnrollmentRepository enrollments;
    private final PaymentStatusReader payments;
    private final Clock clock;

    public ConfirmEnrollmentUseCase(
        EnrollmentRepository enrollments,
        PaymentStatusReader payments,
        Clock clock
    ) {
        this.enrollments = Objects.requireNonNull(enrollments);
        this.payments = Objects.requireNonNull(payments);
        this.clock = Objects.requireNonNull(clock);
    }

    @Override
    public ConfirmEnrollmentResult execute(
        ConfirmEnrollmentCommand command
    ) {
        var found = enrollments.findById(
            command.tenantId(), command.enrollmentId()
        );
        if (found.isEmpty()) return new ConfirmEnrollmentResult.NotFound();

        Enrollment enrollment = found.orElseThrow();
        if (enrollment.status() != Enrollment.Status.PENDING) {
            return new ConfirmEnrollmentResult.Rejected(
                ConfirmEnrollmentResult.Reason.ALREADY_FINAL
            );
        }
        if (!payments.isPaid(enrollment.paymentReference())) {
            return new ConfirmEnrollmentResult.PaymentPending();
        }

        enrollment.confirm(clock.instant());
        enrollments.save(enrollment);
        return new ConfirmEnrollmentResult.Confirmed(enrollment.id());
    }
}
~~~

Use case không biết payment provider dùng REST, message hay SDK. Adapter phải chuyển lỗi transport thành lỗi application phù hợp; lỗi provider không được giả thành PaymentPending. Với hệ thống có nhiều request đồng thời, persistence cần optimistic locking hoặc conditional update để ngăn hai request cùng xác nhận một bản ghi.

### Use-case tests với fake output port

~~~java
import example.application.*;
import example.domain.Enrollment;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ConfirmEnrollmentUseCaseTest {
    static final class FakeEnrollments implements EnrollmentRepository {
        Enrollment stored;
        int saves;

        FakeEnrollments(Enrollment stored) { this.stored = stored; }

        @Override
        public Optional<Enrollment> findById(String tenant, String id) {
            if (stored == null || !stored.tenantId().equals(tenant)
                    || !stored.id().equals(id)) {
                return Optional.empty();
            }
            return Optional.of(stored);
        }

        @Override
        public void save(Enrollment enrollment) {
            saves++;
            stored = enrollment;
        }
    }

    private ConfirmEnrollmentInputPort useCase(
        FakeEnrollments repository, boolean paid
    ) {
        return new ConfirmEnrollmentUseCase(
            repository, reference -> paid,
            Clock.fixed(
                Instant.parse("2026-12-10T09:00:00Z"), ZoneOffset.UTC
            )
        );
    }

    private Enrollment pending() {
        return new Enrollment(
            "en-1", "tenant-1", "learner-1", "course-1", "pay-1"
        );
    }

    @Test
    void confirmsAndPersistsWhenPaymentIsPaid() {
        var repository = new FakeEnrollments(pending());
        var input = useCase(repository, true);

        var result = input.execute(
            new ConfirmEnrollmentCommand("tenant-1", "en-1")
        );

        assertEquals(
            new ConfirmEnrollmentResult.Confirmed("en-1"), result
        );
        assertEquals(1, repository.saves);
        assertEquals(Enrollment.Status.CONFIRMED, repository.stored.status());
        assertEquals(
            Instant.parse("2026-12-10T09:00:00Z"),
            repository.stored.confirmedAt()
        );
    }

    @Test
    void pendingPaymentDoesNotPersistConfirmation() {
        var repository = new FakeEnrollments(pending());
        var input = useCase(repository, false);

        var result = input.execute(
            new ConfirmEnrollmentCommand("tenant-1", "en-1")
        );

        assertEquals(new ConfirmEnrollmentResult.PaymentPending(), result);
        assertEquals(0, repository.saves);
        assertEquals(Enrollment.Status.PENDING, repository.stored.status());
    }

    @Test
    void alreadyConfirmedEnrollmentIsRejectedWithoutCallingPaymentProvider() {
        var confirmed = pending();
        confirmed.confirm(Instant.EPOCH);
        var repository = new FakeEnrollments(confirmed);
        int[] paymentCalls = {0};
        PaymentStatusReader payments = reference -> {
            paymentCalls[0]++;
            return true;
        };
        var input = new ConfirmEnrollmentUseCase(
            repository, payments, Clock.systemUTC()
        );

        var result = input.execute(
            new ConfirmEnrollmentCommand("tenant-1", "en-1")
        );

        assertEquals(
            new ConfirmEnrollmentResult.Rejected(
                ConfirmEnrollmentResult.Reason.ALREADY_FINAL
            ),
            result
        );
        assertEquals(0, paymentCalls[0]);
        assertEquals(0, repository.saves);
    }

    @Test
    void missingEnrollmentDoesNotCallPaymentProvider() {
        var repository = new FakeEnrollments(null);
        int[] paymentCalls = {0};
        PaymentStatusReader payments = reference -> {
            paymentCalls[0]++;
            return true;
        };
        var input = new ConfirmEnrollmentUseCase(
            repository, payments, Clock.systemUTC()
        );

        var result = input.execute(
            new ConfirmEnrollmentCommand("tenant-1", "missing")
        );

        assertEquals(new ConfirmEnrollmentResult.NotFound(), result);
        assertEquals(0, paymentCalls[0]);
        assertEquals(0, repository.saves);
    }
}
~~~

Các test này kiểm tra kết quả nghiệp vụ, thứ tự điều phối ở mức cần thiết và việc không ghi khi payment chưa hoàn tất hoặc enrollment không tồn tại. Clock cố định giúp assertion thời gian không phụ thuộc đồng hồ máy chạy CI.

## 4. Persistence adapter: kiểm thử mapping với H2

JDBC adapter là chi tiết hạ tầng triển khai EnrollmentRepository. Nó chuyển row thành aggregate và ngược lại:

~~~java
// adapter/persistence/JdbcEnrollmentRepositoryAdapter.java
package example.adapter.persistence;

import example.application.EnrollmentRepository;
import example.domain.Enrollment;
import org.springframework.jdbc.core.JdbcTemplate;
import java.sql.Timestamp;
import java.util.Optional;

public final class JdbcEnrollmentRepositoryAdapter
        implements EnrollmentRepository {
    private final JdbcTemplate jdbc;

    public JdbcEnrollmentRepositoryAdapter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public Optional<Enrollment> findById(String tenantId, String id) {
        var rows = jdbc.query(
            """
            SELECT id, tenant_id, learner_id, course_id, payment_reference,
                   status, confirmed_at
            FROM enrollments
            WHERE tenant_id = ? AND id = ?
            """,
            (rs, rowNum) -> {
                Timestamp confirmed = rs.getTimestamp("confirmed_at");
                return Enrollment.reconstitute(
                    rs.getString("id"),
                    rs.getString("tenant_id"),
                    rs.getString("learner_id"),
                    rs.getString("course_id"),
                    rs.getString("payment_reference"),
                    Enrollment.Status.valueOf(rs.getString("status")),
                    confirmed == null ? null : confirmed.toInstant()
                );
            },
            tenantId, id
        );
        return rows.stream().findFirst();
    }

    @Override
    public void save(Enrollment enrollment) {
        Timestamp confirmed = enrollment.confirmedAt() == null
            ? null : Timestamp.from(enrollment.confirmedAt());
        int updated = jdbc.update(
            """
            UPDATE enrollments
            SET status = ?, confirmed_at = ?
            WHERE tenant_id = ? AND id = ? AND status = 'PENDING'
            """,
            enrollment.status().name(), confirmed,
            enrollment.tenantId(), enrollment.id()
        );
        if (updated != 1) {
            throw new IllegalStateException("ENROLLMENT_WRITE_CONFLICT");
        }
    }
}
~~~

Điều kiện status trong UPDATE là một hàng rào cạnh tranh: nếu hai request cùng đọc PENDING, chỉ request đầu tiên cập nhật được một hàng. Ứng dụng thực tế nên ánh xạ conflict sang lỗi application có chủ đích và cân nhắc version column nếu có nhiều loại cập nhật.

### Adapter integration test

Dùng H2 để kiểm tra SQL, tenant scoping và mapping thời gian. Ví dụ dùng Spring Boot JDBC test slice:

~~~java
import example.application.EnrollmentRepository;
import example.adapter.persistence.JdbcEnrollmentRepositoryAdapter;
import example.domain.Enrollment;
import java.sql.Timestamp;
import java.time.Instant;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.JdbcTest;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import static org.junit.jupiter.api.Assertions.*;

@JdbcTest
@Import(JdbcEnrollmentRepositoryAdapter.class)
class JdbcEnrollmentRepositoryAdapterTest {
    @Autowired JdbcTemplate jdbc;
    @Autowired EnrollmentRepository repository;

    @BeforeEach
    void createSchemaAndRow() {
        jdbc.execute("DROP TABLE IF EXISTS enrollments");
        jdbc.execute("""
            CREATE TABLE enrollments (
                id VARCHAR(40) NOT NULL,
                tenant_id VARCHAR(40) NOT NULL,
                learner_id VARCHAR(40) NOT NULL,
                course_id VARCHAR(40) NOT NULL,
                payment_reference VARCHAR(80) NOT NULL,
                status VARCHAR(20) NOT NULL,
                confirmed_at TIMESTAMP NULL,
                PRIMARY KEY (tenant_id, id)
            )
            """);
        jdbc.update("""
            INSERT INTO enrollments
                (id, tenant_id, learner_id, course_id, payment_reference,
                 status, confirmed_at)
            VALUES (?, ?, ?, ?, ?, 'PENDING', NULL)
            """,
            "en-1", "tenant-1", "learner-1", "course-1", "pay-1"
        );
    }

    @Test
    void loadsDomainAndPersistsConfirmation() {
        var enrollment = repository.findById("tenant-1", "en-1")
            .orElseThrow();
        var confirmedAt = Instant.parse("2026-12-10T09:00:00Z");
        enrollment.confirm(confirmedAt);

        repository.save(enrollment);

        var row = jdbc.queryForMap(
            "SELECT status, confirmed_at FROM enrollments " +
            "WHERE tenant_id = ? AND id = ?",
            "tenant-1", "en-1"
        );
        assertEquals("CONFIRMED", row.get("status"));
        assertEquals(
            confirmedAt,
            ((Timestamp) row.get("confirmed_at")).toInstant()
        );
    }

    @Test
    void doesNotReadEnrollmentFromAnotherTenant() {
        assertTrue(repository.findById("tenant-2", "en-1").isEmpty());
    }

    @Test
    void rejectsWriteWhenAnotherTransactionChangedTheStatus() {
        var enrollment = repository.findById("tenant-1", "en-1")
            .orElseThrow();
        enrollment.confirm(Instant.parse("2026-12-10T09:00:00Z"));
        jdbc.update(
            "UPDATE enrollments SET status = 'CANCELLED' " +
            "WHERE tenant_id = ? AND id = ?",
            "tenant-1", "en-1"
        );

        assertThrows(
            IllegalStateException.class,
            () -> repository.save(enrollment)
        );
    }
}
~~~

Test này chạy adapter và database H2 thật, không mock JdbcTemplate. Nó kiểm tra mapping và SQL tenant scope; nó không chứng minh transaction trên database production hoặc mọi hành vi của provider thanh toán. Những ranh giới đó cần integration test tương ứng.

## 5. Dependency Rule: biến hướng phụ thuộc thành test

Đặt package theo vai trò, ví dụ:

~~~text
example/
  domain/
  application/
  adapter/
    persistence/
    payment/
    web/
  bootstrap/
~~~

Domain không phụ thuộc application, adapter hay framework. Application có thể phụ thuộc domain và thư viện Java thuần, nhưng không phụ thuộc adapter hoặc framework. Adapter được phép phụ thuộc application/domain và công nghệ nó triển khai.

~~~java
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(packages = "example")
class DependencyRuleTest {
    @ArchTest
    static final ArchRule domainDoesNotDependOutward =
        noClasses()
            .that().resideInAPackage("example.domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "example.application..",
                "example.adapter..",
                "org.springframework..",
                "jakarta.persistence.."
            );

    @ArchTest
    static final ArchRule applicationDoesNotDependOnAdaptersOrFramework =
        noClasses()
            .that().resideInAPackage("example.application..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "example.adapter..",
                "org.springframework..",
                "org.hibernate..",
                "jakarta.persistence..",
                "java.sql..",
                "java.net.http.."
            );
}
~~~

Nếu dự án dùng package prefix khác hoặc framework khác, cập nhật rule theo cấu trúc thật. Đừng thêm ngoại lệ rộng để làm test qua; mỗi ngoại lệ cần lý do và owner.

## 6. Ghép các lớp ở composition root

Composition root là nơi duy nhất biết cả use case lẫn implementation cụ thể:

~~~groovy
// Gradle test dependencies; versions can be managed by the Spring Boot BOM.
testImplementation("org.springframework.boot:spring-boot-starter-test")
testImplementation("com.tngtech.archunit:archunit-junit5:" + archunitVersion)
testRuntimeOnly("com.h2database:h2")
~~~

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.time.Clock;

@Configuration
class EnrollmentConfiguration {
    @Bean
    ConfirmEnrollmentInputPort confirmEnrollment(
        EnrollmentRepository repository,
        PaymentStatusReader payments,
        Clock clock
    ) {
        return new ConfirmEnrollmentUseCase(repository, payments, clock);
    }
}
~~~

Các bean adapter được cấu hình riêng: JdbcEnrollmentRepositoryAdapter nhận JdbcTemplate; HttpPaymentStatusAdapter nhận HTTP client. Application không tự khởi tạo adapter. Trong test use case, truyền fake trực tiếp; trong integration test, composition root lắp adapter thật.

## 7. Ma trận kiểm thử và thứ tự chạy

| Lớp kiểm thử | Điều cần chứng minh | Phụ thuộc |
| --- | --- | --- |
| Domain unit | State transition và invariant | JUnit, không framework |
| Use-case unit | Kết quả nghiệp vụ, gọi port và không ghi khi bị từ chối | Fake ports, Clock cố định |
| Adapter integration | SQL, mapping, tenant scope, concurrency guard | H2/JDBC hoặc DB test |
| Dependency architecture | Domain/application không phụ thuộc vòng ngoài | ArchUnit |
| Composition/e2e | Wiring và luồng thực tế qua các adapter | Spring context, test environment |

Chạy nhóm test nhanh (domain/use case/architecture) trong mỗi lần sửa; chạy adapter integration khi sửa persistence/payment adapter; chạy end-to-end cho luồng phát hành quan trọng. Khi một nhóm thất bại, xác định ranh giới gây lỗi trước khi sửa test.

## 8. Checklist hoàn thiện bài thực hành

- [ ] Entity tự bảo vệ invariant và không import framework.
- [ ] Use case gọi input port và chỉ phụ thuộc các output port do application sở hữu.
- [ ] Mỗi nhánh nghiệp vụ quan trọng có assertion về result và side effect.
- [ ] Clock/ID/dữ liệu test có tính xác định.
- [ ] Persistence adapter ánh xạ row/domain và lọc theo tenant.
- [ ] Adapter test dùng database kiểm thử, không giả lập chính JDBC adapter.
- [ ] Dependency Rule có architecture test trong CI.
- [ ] Composition root là nơi wire implementation cụ thể.
- [ ] Test matrix nêu rõ bằng chứng và giới hạn của từng loại test.

## Ghi nhớ

**Một bài thực hành Clean Architecture hoàn chỉnh cần chứng minh cả hành vi miền, điều phối use case, chuyển đổi ở adapter và hướng phụ thuộc.** Domain test bảo vệ invariant; use-case test bảo vệ policy; adapter integration test bảo vệ mapping/công nghệ; ArchUnit bảo vệ Dependency Rule.

Khi bốn lớp bằng chứng cùng đạt, ta có cơ sở để thay đổi persistence, payment provider hoặc inbound adapter mà không phải viết lại chính sách xác nhận đăng ký.
