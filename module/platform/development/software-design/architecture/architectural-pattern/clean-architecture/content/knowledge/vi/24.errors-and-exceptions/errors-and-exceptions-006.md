# Xác định trách nhiệm bắt lỗi, bổ sung ngữ cảnh và truyền lỗi qua các tầng

## 1. Giữ đúng ý nghĩa của lỗi

Một use case đăng ký khóa học có thể gặp nhiều tình huống:

- Khóa học đã đầy: kết quả nghiệp vụ có thể dự đoán.
- Mã khóa học sai định dạng: giá trị đầu vào không hợp lệ.
- Database mất kết nối: thao tác chưa thể hoàn tất.
- Database đã commit nhưng kết nối mất trước khi client nhận xác nhận: kết quả có thể chưa xác định.
- Lỗi lập trình ngoài dự kiến: cần điều tra.

Nếu mọi trường hợp đều bị bắt rồi trả về false, hoặc đều bị đổi thành HTTP 400, caller không còn biết nên sửa dữ liệu, thử lại hay báo lỗi hệ thống.

Trong Clean Architecture, **mỗi tầng chỉ xử lý lỗi khi nó có thể đưa ra quyết định có ý nghĩa ở tầng đó**. Adapter dịch lỗi framework/driver sang contract ổn định; application bổ sung ngữ cảnh use case khi hữu ích; inbound boundary chuyển lỗi thành giao thức; domain không biết HTTP, SQL hay message broker.

Bài thuộc chương **Lỗi và ngoại lệ** của module **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE**. Module tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**, đồng thời thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc.

Các ví dụ Java dùng record/sealed types của Java 17+; phần HTTP dùng Spring Framework 6. Những tên domain và test fixture không khai báo đầy đủ trong một snippet được chú thích là contract/fixture dùng chung của ví dụ.

Sau bài này, bạn có thể phân biệt business outcome với technical failure; xác định nơi catch, translate và wrap; giữ cause và ngữ cảnh hữu ích; ánh xạ lỗi ở HTTP hoặc message consumer; thiết kế retry an toàn; và kiểm thử hành vi lỗi mà không phụ thuộc framework.

## 2. Phân biệt kết quả nghiệp vụ và lỗi kỹ thuật

Không phải mọi tình huống không thành công đều cần exception.

| Tình huống | Biểu diễn phù hợp | Lý do |
| --- | --- | --- |
| Khóa học đầy | Result CourseFull | Trạng thái nghiệp vụ dự đoán được |
| Học viên đã đăng ký | Result AlreadyRegistered | Có thể là kết quả hợp lệ của yêu cầu lặp |
| Course không tồn tại | Result NotFound hoặc policy thống nhất | Use case có thể xử lý có chủ đích |
| Mã CourseCode sai | Domain validation error | Giá trị không thể trở thành domain value |
| Database unavailable | Technical exception | Use case không thể hoàn thành |
| HTTP scanner timeout | Dependency failure | Không có kết quả nghiệp vụ đáng tin |
| Null ngoài dự kiến | Unexpected exception | Có thể là bug cần điều tra |

Result type giúp caller xử lý nhánh nghiệp vụ rõ ràng:

```java
package com.acme.learning.enrollment.application;

public sealed interface RegisterResult {
    record Created(String enrollmentId) implements RegisterResult {}
    record AlreadyRegistered(String enrollmentId) implements RegisterResult {}
    record CourseFull() implements RegisterResult {}
    record CourseUnavailable() implements RegisterResult {}
    record CourseNotFound() implements RegisterResult {}
}
```

Use case trả CourseFull khi biết chắc khóa đã đầy. Nó không nên ném DatabaseUnavailable để biểu diễn điều đó. Ngược lại, nếu database không phản hồi, không được trả CourseNotFound vì chưa có bằng chứng khóa không tồn tại.

**Quy tắc thực dụng:** dùng result cho nhánh nghiệp vụ caller có thể dự đoán và xử lý; dùng exception cho việc thực thi không thể tiếp tục theo contract hoặc lỗi bất ngờ.

## 3. Quyền sở hữu lỗi theo từng tầng

| Tầng | Có thể làm gì với lỗi? | Không nên làm |
| --- | --- | --- |
| Domain | Phát hiện invariant vi phạm; trả decision hoặc ném domain exception có nghĩa rõ | Biết HTTP status, SQLState, framework exception |
| Application | Chọn business result; điều phối; thêm ngữ cảnh use case; định nghĩa lỗi của port | Bắt mọi lỗi rồi giả thành thành công |
| Outbound adapter | Catch lỗi driver/vendor; translate sang lỗi port/application-owned; cleanup tài nguyên | Đưa SQLException, RestClientException hoặc SDK type vào core |
| Inbound adapter | Parse lỗi giao thức; map application result/error sang HTTP/message/CLI | Trả stack trace hoặc chi tiết database cho client |
| Composition root/runtime | Xử lý startup/shutdown failure; quản lý process lifecycle | Chứa quy tắc nghiệp vụ |

**Catch ở nơi có thể phục hồi, chuyển đổi hoặc bổ sung ngữ cảnh.** Nếu không thể làm gì hữu ích, để lỗi truyền lên boundary phù hợp.

## 4. Translate lỗi tại adapter boundary

Application định nghĩa port:

```java
package com.acme.learning.enrollment.application.port.out;

import com.acme.learning.enrollment.domain.Enrollment;

public interface EnrollmentStore {
    void save(Enrollment enrollment);
}
```

Application cũng sở hữu lỗi mà port có thể phát ra:

```java
package com.acme.learning.enrollment.application.port.out;

public final class EnrollmentStoreUnavailable extends RuntimeException {
    public EnrollmentStoreUnavailable(String message, Throwable cause) {
        super(message, cause);
    }
}
```

JDBC adapter biết SQLException nên nó chịu trách nhiệm chuyển đổi:

```java
package com.acme.learning.enrollment.adapter.out.persistence;

import com.acme.learning.enrollment.application.port.out.*;
import com.acme.learning.enrollment.domain.Enrollment;
import javax.sql.DataSource;
import java.sql.SQLException;
import java.sql.Timestamp;

public final class JdbcEnrollmentStore implements EnrollmentStore {
    private final DataSource dataSource;

    public JdbcEnrollmentStore(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    @Override
    public void save(Enrollment enrollment) {
        String sql = """
            INSERT INTO enrollments
              (id, learner_id, course_id, status, registered_at)
            VALUES (?, ?, ?, ?, ?)
            """;

        try (var connection = dataSource.getConnection();
             var statement = connection.prepareStatement(sql)) {
            statement.setObject(1, enrollment.id().value());
            statement.setObject(2, enrollment.learnerId().value());
            statement.setObject(3, enrollment.courseId().value());
            statement.setString(4, enrollment.status().name());
            statement.setTimestamp(
                5, Timestamp.from(enrollment.registeredAt())
            );
            statement.executeUpdate();
        } catch (SQLException ex) {
            throw new EnrollmentStoreUnavailable(
                "Could not save enrollment", ex
            );
        }
    }
}
```

Ví dụ giả định ID là UUID và dùng JDBC. Exception JDBC được giữ làm cause, còn caller chỉ thấy contract EnrollmentStoreUnavailable.

Đoạn adapter rút gọn đang gom SQLException vào một lỗi kỹ thuật chung. Trong production, hãy phân loại SQLState/vendor code trước khi wrap: unique violation nên thành conflict có contract riêng; connection/timeout có thể là lỗi tạm thời; SQL syntax hoặc schema mismatch thường là lỗi triển khai và không được retry như lỗi mạng.

### 4.1. Không làm mất cause

Không viết:

```java
catch (SQLException ex) {
    throw new RuntimeException("Save failed");
}
```

Cách này làm mất nguyên nhân gốc và thông tin cần điều tra. Hãy truyền ex vào constructor exception mới.

### 4.2. Translate đúng loại lỗi

Không phải mọi SQLException đều có nghĩa “database unavailable”. Unique constraint, foreign key, timeout và connection failure có semantics khác nhau.

- Unique constraint có thể được chuyển thành conflict/result nghiệp vụ nếu contract cho phép.
- Connection failure có thể thành EnrollmentStoreUnavailable.
- SQL sai hoặc thiếu schema có thể là lỗi triển khai cần cảnh báo, không nên retry mù.

Adapter được phép biết SQLState/vendor code và ánh xạ chúng. Application không nên import loại lỗi của driver.

## 5. Bổ sung ngữ cảnh tại tầng hiểu thao tác

Adapter biết câu SQL nào thất bại. Application biết **use case nào đang thực hiện và đối tượng nghiệp vụ nào liên quan**.

Một exception application có thể giữ context an toàn:

```java
package com.acme.learning.enrollment.application;

public final class RegisterEnrollmentFailed extends RuntimeException {
    private final String courseId;

    public RegisterEnrollmentFailed(String courseId, Throwable cause) {
        super("Could not register enrollment for course " + courseId, cause);
        this.courseId = courseId;
    }

    public String courseId() {
        return courseId;
    }
}
```

Use case chỉ catch lỗi port mà nó biết cách bổ sung context:

```java
package com.acme.learning.enrollment.application;

import com.acme.learning.enrollment.application.port.out.*;
import com.acme.learning.enrollment.domain.Enrollment;

public final class RegisterEnrollment {
    private final EnrollmentStore store;

    public RegisterEnrollment(EnrollmentStore store) {
        this.store = store;
    }

    public RegisterResult execute(Enrollment enrollment) {
        try {
            store.save(enrollment);
            return new RegisterResult.Created(
                enrollment.id().value().toString()
            );
        } catch (EnrollmentStoreUnavailable ex) {
            throw new RegisterEnrollmentFailed(
                enrollment.courseId().value().toString(), ex
            );
        }
    }
}
```

Không cần bọc lại mọi exception ở mọi method. Chỉ thêm wrapper khi nó cung cấp thông tin hữu ích cho caller/logging hoặc tạo abstraction ổn định hơn. Cause luôn được giữ để điều tra nguyên nhân gốc.

**Ngữ cảnh không đồng nghĩa nhồi dữ liệu vào message.** Tránh đưa access token, email, nội dung file, payment details hoặc dữ liệu cá nhân vào exception message. Dùng correlation/trace ID và structured logging để liên kết request với log.

## 6. Bắt lỗi ở inbound boundary và chuyển thành giao thức

HTTP adapter biết status code và response format. Domain/application không cần biết chúng.

Với Spring MVC 6, có thể dùng RestControllerAdvice và ProblemDetail:

Domain exception được định nghĩa trong domain package, không phụ thuộc Spring:

```java
package com.acme.learning.course.domain;

public final class InvalidCourseCode extends RuntimeException {
    public InvalidCourseCode() {
        super("INVALID_COURSE_CODE");
    }
}
```

```java
package com.acme.learning.enrollment.adapter.in.web;

import com.acme.learning.enrollment.application.RegisterEnrollmentFailed;
import com.acme.learning.course.domain.InvalidCourseCode;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;

@RestControllerAdvice
public final class ApiExceptionHandler {
    private static final Logger log =
        LoggerFactory.getLogger(ApiExceptionHandler.class);

    @ExceptionHandler(InvalidCourseCode.class)
    ResponseEntity<ProblemDetail> invalidCourseCode(
            InvalidCourseCode ex) {
        var body = ProblemDetail.forStatus(HttpStatus.UNPROCESSABLE_ENTITY);
        body.setTitle("Invalid course code");
        body.setDetail("The supplied course code is invalid.");
        return ResponseEntity.unprocessableEntity().body(body);
    }

    @ExceptionHandler(RegisterEnrollmentFailed.class)
    ResponseEntity<ProblemDetail> registrationFailed(
            RegisterEnrollmentFailed ex) {
        log.error(
            "Enrollment registration failed for courseId={}",
            ex.courseId(),
            ex
        );

        var body = ProblemDetail.forStatus(HttpStatus.SERVICE_UNAVAILABLE);
        body.setTitle("Registration temporarily unavailable");
        body.setDetail("Please retry the operation later.");
        return ResponseEntity.status(HttpStatus.SERVICE_UNAVAILABLE)
            .body(body);
    }

    @ExceptionHandler(Exception.class)
    ResponseEntity<ProblemDetail> unexpected(Exception ex) {
        log.error("Unhandled request failure", ex);

        var body = ProblemDetail.forStatus(HttpStatus.INTERNAL_SERVER_ERROR);
        body.setTitle("Internal server error");
        body.setDetail("The request could not be completed.");
        return ResponseEntity.internalServerError().body(body);
    }
}
```

Ví dụ dùng Spring 6 ProblemDetail. Trong production, thêm correlation ID theo policy. Không trả ex.getMessage() hoặc stack trace cho client.

### 6.1. Catch-all chỉ ở outer boundary

Exception handler tổng quát là hàng rào cuối để tránh lộ exception thô. Nó không có nghĩa application nên bắt Exception quanh từng dòng code.

Ở boundary:

- Map lỗi đã biết thành status/result cụ thể.
- Ghi log lỗi bất ngờ một lần với stack trace.
- Trả response tổng quát, không tiết lộ implementation.
- Không tiếp tục thực hiện thao tác như thể request thành công.

### 6.2. Đừng log rồi rethrow ở mọi tầng

Anti-pattern:

```java
try {
    repository.save(enrollment);
} catch (RuntimeException ex) {
    log.error("Repository failed", ex);
    throw ex;
}
```

Nếu use case, adapter và controller đều log cùng exception, một lỗi sẽ tạo nhiều stack trace và alert trùng. Adapter translate; application bổ sung context; boundary ghi log ở nơi chịu trách nhiệm phản hồi. Chỉ log sớm nếu adapter xử lý một sự kiện độc lập cần telemetry riêng.

## 7. Expected failure không nên bị biến thành exception tổng quát

CourseFull là kết quả hợp lệ:

```java
public final class RegistrationCapacityPolicy {
    public record CourseSnapshot(int activeCount, int capacity) {
        public CourseSnapshot {
            if (activeCount < 0 || capacity < 0) {
                throw new IllegalArgumentException("INVALID_CAPACITY_FACTS");
            }
        }
    }

    public sealed interface Decision {
        record Available() implements Decision {}
        record Full() implements Decision {}
    }

    public Decision evaluate(CourseSnapshot course) {
        if (course.activeCount() >= course.capacity()) {
            return new Decision.Full();
        }
        return new Decision.Available();
    }
}
```

Policy trả decision thay vì ném exception cho trường hợp khóa đầy. Use case map Decision.Full thành RegisterResult.CourseFull; Decision.Available cho phép tiếp tục trong transaction. Controller map result cuối cùng sang HTTP 409/201. Không ném RuntimeException("COURSE_FULL") rồi dùng exception handler như luồng điều khiển thông thường.

Test cho decision nghiệp vụ:

```java
package com.acme.learning.enrollment.domain;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class RegistrationCapacityPolicyTest {
@Test
void fullCourseIsAnExpectedDecision() {
    var policy = new RegistrationCapacityPolicy();
    var decision = policy.evaluate(
        new RegistrationCapacityPolicy.CourseSnapshot(20, 20)
    );

    assertInstanceOf(RegistrationCapacityPolicy.Decision.Full.class, decision);
}
}
```

## 8. Retry: chỉ thử lại khi thao tác an toàn

Retry sai có thể tạo enrollment trùng, thu tiền hai lần hoặc phát event lặp. Trước khi retry, cần biết:

1. Lỗi có transient không?
2. Thao tác có idempotent không?
3. Kết quả lần trước có xác định không?
4. Có deadline và giới hạn số lần retry không?

| Lỗi | Hành vi thường phù hợp |
| --- | --- |
| Input/domain validation | Không retry; sửa dữ liệu |
| CourseFull | Không retry tự động |
| DB connection failure trước khi thực thi | Có thể retry có giới hạn |
| Commit timeout/outcome unknown | Kiểm tra idempotency/status trước khi thử lại |
| Unique conflict | Đọc trạng thái hiện hữu hoặc trả conflict |
| HTTP 429/503 | Chỉ retry theo contract, backoff và deadline |
| Programming bug | Không retry mù |

Với thao tác ghi, dùng idempotency key hoặc unique business key. Khi client retry cùng request, use case có thể trả enrollment hiện hữu thay vì tạo bản ghi thứ hai.

Không đặt retry ở controller, use case, repository và HTTP client cùng lúc. Retry chồng tầng có thể nhân số lần gọi và làm hệ thống quá tải.

## 9. Lỗi trong asynchronous message consumer

Consumer không có HTTP response để trả lỗi. Nó phải quyết định ACK, retry hoặc dead-letter theo semantics của broker.

| Tình huống | Hành vi |
| --- | --- |
| Message hợp lệ, use case thành công | ACK sau khi side effect đã commit |
| Message lỗi schema/không thể sửa | Dead-letter hoặc quarantine |
| Dependency tạm thời unavailable | NACK/retry có giới hạn hoặc để message chưa ACK |
| Kết quả xử lý chưa xác định | Dùng idempotency/receipt để xác minh trước redelivery |
| Consumer bug | Ghi log/alert, không ACK giả thành công |

Pseudo-code:

```java
public void onMessage(Message message, Delivery delivery) {
    try {
        var command = mapper.toCommand(message);
        useCase.execute(command);
        delivery.ack();
    } catch (InvalidMessage ex) {
        delivery.deadLetter(ex.code());
    } catch (TransientDependencyFailure ex) {
        delivery.retryWithBackoff();
    }
}
```

Message, Delivery, InvalidMessage và TransientDependencyFailure là contract minh họa của adapter. Production cần xử lý cả exception ngoài dự kiến và bảo đảm ACK chỉ sau commit. Nếu broker redeliver sau khi consumer đã commit nhưng chưa ACK, consumer/use case phải idempotent theo event ID.

## 10. Cleanup và cancellation

Dùng try-with-resources cho connection, stream và statement. Nếu dùng finally, không để lỗi cleanup che mất lỗi gốc.

Với thread interruption, không nuốt tín hiệu:

```java
try {
    blockingClient.call();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new OperationCancelled("Operation interrupted", ex);
}
```

Khôi phục interrupt flag trước khi chuyển lỗi sang abstraction phù hợp. Không bắt InterruptedException rồi tiếp tục xử lý như thành công.

Exception trung lập này có thể được định nghĩa như sau:

```java
public final class OperationCancelled extends RuntimeException {
    public OperationCancelled(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Cancellation không đồng nghĩa thao tác chưa xảy ra. Nếu request timeout sau khi database đã commit, client có thể không biết kết quả; idempotency và query trạng thái giúp xử lý an toàn.

## 11. Kiểm thử lỗi bằng JUnit 5

### 11.1. Adapter translate và giữ cause

```java
package com.acme.learning.enrollment.adapter.out.persistence;

import com.acme.learning.enrollment.application.port.out.EnrollmentStoreUnavailable;
import org.junit.jupiter.api.Test;
import javax.sql.DataSource;
import java.sql.SQLException;
import com.acme.learning.enrollment.testfixture.TestEnrollments;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class JdbcEnrollmentStoreTest {
    @Test
    void translatesSqlFailureAndPreservesCause() throws Exception {
        var dataSource = mock(DataSource.class);
        var sqlFailure = new SQLException("connection refused", "08001");
        when(dataSource.getConnection()).thenThrow(sqlFailure);

        var store = new JdbcEnrollmentStore(dataSource);
        var enrollment = TestEnrollments.active();

        var thrown = assertThrows(
            EnrollmentStoreUnavailable.class,
            () -> store.save(enrollment)
        );

        assertSame(sqlFailure, thrown.getCause());
        assertEquals("Could not save enrollment", thrown.getMessage());
    }
}
```

Test cần JUnit 5, Mockito và fixture TestEnrollments tạo Enrollment hợp lệ. Nó xác minh adapter không làm lộ SQLException ra ngoài và không làm mất cause.

### 11.2. Use case bổ sung đúng context

```java
package com.acme.learning.enrollment.application;

import com.acme.learning.enrollment.application.port.out.EnrollmentStore;
import com.acme.learning.enrollment.application.port.out.EnrollmentStoreUnavailable;
import com.acme.learning.enrollment.testfixture.TestEnrollments;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class RegisterEnrollmentTest {
    @Test
    void addsCourseContextWhenStoreIsUnavailable() {
        var store = mock(EnrollmentStore.class);
        var enrollment = TestEnrollments.active();

        doThrow(new EnrollmentStoreUnavailable(
            "Could not save enrollment",
            new IllegalStateException("temporary store failure")
        )).when(store).save(enrollment);

        var useCase = new RegisterEnrollment(store);

        var thrown = assertThrows(
            RegisterEnrollmentFailed.class,
            () -> useCase.execute(enrollment)
        );

        assertEquals(
            enrollment.courseId().value().toString(),
            thrown.courseId()
        );
        assertInstanceOf(EnrollmentStoreUnavailable.class, thrown.getCause());
        assertInstanceOf(IllegalStateException.class, thrown.getCause().getCause());
    }
}
```

Test tập trung vào behavior của use case; không cần Spring context hay database thật.

Hai test dùng chung fixture nhỏ trong test source set:

```java
package com.acme.learning.enrollment.testfixture;

import com.acme.learning.enrollment.domain.*;
import java.time.Instant;
import java.util.UUID;

public final class TestEnrollments {
    private TestEnrollments() {}

    public static Enrollment active() {
        return Enrollment.register(
            new EnrollmentId(UUID.randomUUID()),
            new LearnerId(UUID.randomUUID()),
            new CourseId(UUID.randomUUID()),
            Instant.parse("2026-01-10T09:00:00Z")
        );
    }
}
```

### 11.3. Test boundary không rò thông tin nội bộ

Với controller advice, kiểm tra:

- InvalidCourseCode trả 422 và thông báo an toàn.
- RegisterEnrollmentFailed trả 503.
- Lỗi bất ngờ trả 500 với nội dung tổng quát.
- Response không chứa SQLState, connection string hoặc stack trace.

### 11.4. Integration tests

Dùng database/broker test thật khi cần xác minh unique constraint, transaction rollback, commit outcome unknown, ACK chỉ sau commit và redelivery không tạo side effect trùng. Mock không chứng minh semantics transaction hoặc delivery của hạ tầng thật.

## 12. Lỗi thường gặp

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Catch Exception trong mọi method | Che lỗi, mất stack/context | Catch loại lỗi cụ thể tại nơi xử lý được |
| Catch rồi bỏ qua | Caller tưởng thành công | Trả result rõ hoặc propagate |
| Throw exception mới không có cause | Mất nguyên nhân gốc | Truyền cause vào constructor |
| Dùng exception cho CourseFull | Luồng điều khiển khó hiểu | Business result |
| Đưa SQLException qua application | Core phụ thuộc driver | Adapter translate sang port error |
| Trả raw exception message cho client | Rò thông tin nội bộ | Boundary mapping sang public error |
| Log cùng lỗi ở mọi tầng | Log/alert trùng | Log một lần ở boundary phù hợp |
| Retry mọi lỗi | Duplicate side effects | Retry có phân loại, deadline và idempotency |
| Nuốt interrupt | Shutdown/cancellation lỗi | Restore interrupt flag và propagate |
| Xóa context khi wrap | Khó điều tra | Giữ cause và thêm context an toàn |

## 13. Quy trình review

1. Liệt kê business outcomes và technical failures riêng.
2. Xác định adapter nào nhìn thấy exception framework/driver.
3. Định nghĩa lỗi ổn định ở port/application boundary.
4. Translate lỗi vendor tại adapter và giữ cause.
5. Chỉ wrap ở application khi có thêm context hữu ích.
6. Map sang HTTP/message/CLI ở inbound boundary.
7. Chọn retry theo transient nature, idempotency và kết quả có xác định.
8. Log một lần với correlation ID; không ghi secret hoặc payload nhạy cảm.
9. Test adapter translation, application context, boundary mapping và integration semantics.

## 14. Bài tập thực hành

1. **CourseFull:** Thiết kế RegisterResult để khóa đầy là business outcome. Viết test chứng minh không ném exception.
2. **Database outage:** Adapter JDBC nhận SQLState connection failure. Translate sang lỗi port, giữ cause và viết JUnit test.
3. **Context:** Use case đăng ký thêm courseId vào exception khi store unavailable. Tránh đưa learner email/token vào message.
4. **HTTP mapping:** Viết exception advice trả 422 cho validation, 503 cho dependency unavailable và 500 tổng quát cho lỗi bất ngờ.
5. **Message redelivery:** Consumer commit thành công nhưng crash trước ACK. Thiết kế dedup theo event ID và test side effect không lặp.

**Kết luận:** Bắt lỗi đúng tầng là giữ đúng **ngữ nghĩa và quyền sở hữu**: adapter dịch chi tiết công nghệ, application bổ sung ngữ cảnh use case, inbound boundary chuyển lỗi thành giao thức, còn domain chỉ diễn đạt quy tắc nghiệp vụ. Hãy giữ cause, không log lặp, không trả chi tiết nội bộ và chỉ retry khi thao tác an toàn. Nhờ vậy lỗi đi qua các tầng mà vẫn giữ thông tin cần thiết, trong khi **Dependency Rule** không bị phá vỡ.
