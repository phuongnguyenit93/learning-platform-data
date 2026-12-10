# Tránh nuốt lỗi, log trùng lặp và để exception của framework trở thành API của lõi

Exception là một phần của luồng điều khiển, nhưng cách xử lý nó cũng là một quyết định kiến trúc. Một adapter có thể bắt lỗi database rồi trả `null`; Use Case có thể ghi log rồi ném lại; Controller có thể trả nguyên văn message của ORM. Mỗi hành động riêng lẻ trông có vẻ tiện, nhưng kết hợp lại sẽ làm mất nguyên nhân, tạo log trùng và khiến Application phụ thuộc framework.

Trong Clean Architecture, **Domain và Application sở hữu ngữ nghĩa lỗi mà chính sách cần hiểu**. Adapter biết lỗi cụ thể của HTTP, ORM, message broker hoặc SDK và chuyển đổi chúng tại boundary. Error boundary bên ngoài quyết định cách báo lỗi cho client, log và retry. Bài thuộc chương **Lỗi và ngoại lệ** của module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`; module hướng tới tách chính sách nghiệp vụ khỏi giao diện, database và framework theo **Dependency Rule**.

Bài tập trung vào đề bài **“Tránh nuốt lỗi, log trùng lặp và để exception của framework trở thành API của lõi”**. Ví dụ dùng Java 17 và Spring ở adapter; các hợp đồng phía trong không phụ thuộc Spring/JPA.

## 1. Ba lỗi thiết kế thường gặp

**Nuốt lỗi:** bắt exception nhưng không trả kết quả thất bại, không ném lại và không ghi nhận có ý nghĩa.

~~~java
// PHẢN VÍ DỤ: lỗi DB bị biến thành "không có khóa học".
public Optional<Course> findCourse(String id) {
    try {
        return repository.findById(id).map(mapper::toDomain);
    } catch (DataAccessException ex) {
        return Optional.empty();
    }
}
~~~

Use Case sẽ hiểu database lỗi giống hệt Course không tồn tại. Hệ thống có thể trả `404` trong khi database đang mất kết nối.

**Log rồi ném lại ở mọi tầng:** cùng một lỗi được log trong Repository, Adapter, Use Case và Controller. Một request tạo bốn stack trace gần giống nhau, làm nhiễu cảnh báo và khó tìm nguyên nhân đầu tiên.

**Để exception framework lọt vào lõi:** Application bắt `DataAccessException`, `ResponseStatusException` hoặc `HttpMessageNotReadableException`. Khi đổi ORM/web framework, chính sách phải thay đổi theo.

Nguyên tắc xuyên suốt: **giữ nguyên ý nghĩa lỗi, chỉ chuyển đổi khi qua boundary, và xác định một nơi chịu trách nhiệm log cuối cùng**.

## 2. Phân loại trước khi quyết định dùng result hay exception

Không phải mọi tình huống “không thành công” đều là exception.

| Tình huống | Biểu diễn phù hợp | Ví dụ |
| --- | --- | --- |
| Kết quả nghiệp vụ dự kiến | Application result | Course không tồn tại, đã ghi danh, hết chỗ |
| Input không hợp lệ | Boundary validation hoặc result | Thiếu course ID, JSON sai |
| Vi phạm invariant | Domain exception hoặc kết quả từ chối theo contract | Không thể công bố khóa học chưa có bài học |
| Lỗi hạ tầng có thể xảy ra | Exception trung lập hoặc failure result | Database unavailable, timeout |
| Lỗi lập trình không dự kiến | Exception không bị che | Null ngoài dự kiến, invariant nội bộ bị phá |

Một câu hỏi hữu ích: **caller có thể xử lý nhánh này như một phần bình thường của nghiệp vụ không?** Nếu có, ưu tiên result có kiểu. Nếu hệ thống không thể thực hiện contract do sự cố hạ tầng, exception thường phù hợp hơn. Không dùng exception làm nhánh điều khiển cho mọi NotFound hoặc AlreadyEnrolled.

## 3. Application định nghĩa kết quả nghiệp vụ

Ví dụ Use Case ghi danh:

~~~java
// application/model/EnrollLearnerResult.java
package com.acme.learning.application.model;

public sealed interface EnrollLearnerResult
        permits EnrollLearnerResult.Enrolled,
                EnrollLearnerResult.CourseNotFound,
                EnrollLearnerResult.AlreadyEnrolled,
                EnrollLearnerResult.CourseFull {
    record Enrolled(String enrollmentId)
            implements EnrollLearnerResult {}
    record CourseNotFound()
            implements EnrollLearnerResult {}
    record AlreadyEnrolled()
            implements EnrollLearnerResult {}
    record CourseFull()
            implements EnrollLearnerResult {}
}
~~~

Các trường hợp trên là **kết quả dự kiến**, không phải lỗi database. Chúng không nên được mã hóa bằng `DataIntegrityViolationException` hoặc `ResponseStatusException`.

Command và actor identity là model trung lập của Application:

~~~java
package com.acme.learning.application.model;

public record LearnerId(String value) {}
public record EnrollLearnerCommand(LearnerId learnerId, String courseId) {}
~~~

Output port thuộc Application:

~~~java
// application/port/out/EnrollmentWriter.java
package com.acme.learning.application.port.out;

import com.acme.learning.application.model.LearnerId;

public interface EnrollmentWriter {
    EnrollWriteResult enroll(LearnerId learnerId, String courseId);
}
~~~

~~~java
// application/port/out/EnrollWriteResult.java
package com.acme.learning.application.port.out;

public sealed interface EnrollWriteResult
        permits EnrollWriteResult.Created,
                EnrollWriteResult.MissingCourse,
                EnrollWriteResult.Duplicate,
                EnrollWriteResult.Full {
    record Created(String enrollmentId) implements EnrollWriteResult {}
    record MissingCourse() implements EnrollWriteResult {}
    record Duplicate() implements EnrollWriteResult {}
    record Full() implements EnrollWriteResult {}
}
~~~

Port không khai báo JpaRepository, DataAccessException hoặc HTTP status. Nó mô tả khả năng Application cần và các kết quả bình thường có thể xảy ra.

## 4. Lõi không cần biết exception của framework

Nếu Application cần nhận diện một lỗi hạ tầng cụ thể để điều phối, định nghĩa exception bằng ngôn ngữ trung lập của chính ứng dụng.

~~~java
// application/error/CourseCatalogUnavailableException.java
package com.acme.learning.application.error;

public final class CourseCatalogUnavailableException
        extends RuntimeException {
    public CourseCatalogUnavailableException(
            String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

Exception này không mang SQLException, DataAccessException, RestClientException hoặc HTTP status trong API công khai. Cause được giữ để chẩn đoán ở lớp ngoài, nhưng không được trả nguyên văn cho client.

Không nên tạo một hierarchy khổng lồ chỉ để bọc mọi lỗi. Chỉ tạo loại exception riêng khi caller hoặc error boundary cần phân biệt cách xử lý, ví dụ unavailable có thể retry còn lỗi cấu hình thì không.

## 5. Adapter chuyển exception framework đúng một lần

Ví dụ JPA adapter:

Port đọc Course được Application sở hữu:

~~~java
// application/port/out/CourseReader.java
package com.acme.learning.application.port.out;

import com.acme.learning.domain.course.Course;
import java.util.Optional;

public interface CourseReader {
    Optional<Course> findById(String courseId);
}
~~~

~~~java
// adapter/out/persistence/JpaCourseCatalogAdapter.java
package com.acme.learning.adapter.out.persistence;

import com.acme.learning.application.error.CourseCatalogUnavailableException;
import com.acme.learning.application.port.out.CourseReader;
import com.acme.learning.domain.course.Course;
import org.springframework.dao.DataAccessResourceFailureException;

import java.util.Optional;

public final class JpaCourseCatalogAdapter implements CourseReader {
    private final SpringDataCourseRepository repository;
    private final CourseJpaMapper mapper;

    public JpaCourseCatalogAdapter(
            SpringDataCourseRepository repository,
            CourseJpaMapper mapper) {
        this.repository = repository;
        this.mapper = mapper;
    }

    @Override
    public Optional<Course> findById(String courseId) {
        try {
            return repository.findById(courseId).map(mapper::toDomain);
        } catch (DataAccessResourceFailureException ex) {
            throw new CourseCatalogUnavailableException(
                    "Course catalog is temporarily unavailable", ex);
        }
    }
}
~~~

Điểm cần giữ:

- Adapter là nơi biết `DataAccessResourceFailureException`.
- Application chỉ biết `CourseCatalogUnavailableException` nếu thật sự cần phân biệt tình huống này.
- Cause không bị bỏ mất; stack trace gốc vẫn có thể được truy vết.
- Adapter **không log rồi ném lại** nếu error boundary bên ngoài sẽ chịu trách nhiệm log.
- Không catch `Exception` hoặc `RuntimeException` một cách tổng quát để biến mọi lỗi thành unavailable. Lỗi lập trình, mapping bug hoặc cấu hình sai cần giữ đúng phân loại.

Trong thực tế, có thể map riêng lỗi transient, constraint conflict và lỗi dữ liệu không hợp lệ. Chỉ map những exception mà adapter hiểu chắc chắn; nếu chưa hiểu, để lỗi nổi lên error boundary thay vì đoán.

## 6. Không biến lỗi kỹ thuật thành dữ liệu rỗng hoặc kết quả thành công

Những cách sau làm mất thông tin:

~~~java
// PHẢN VÍ DỤ: DB outage thành danh sách rỗng.
public List<Course> listCourses() {
    try {
        return repository.findAll().stream().map(mapper::toDomain).toList();
    } catch (DataAccessException ex) {
        return List.of();
    }
}

// PHẢN VÍ DỤ: lỗi gửi mail thành "đã gửi".
public NoticeResult sendNotice(Notice notice) {
    try {
        gateway.send(notice);
        return NoticeResult.sent();
    } catch (Exception ex) {
        return NoticeResult.sent();
    }
}
~~~

Kết quả là hệ thống báo dữ liệu không có hoặc side effect đã thành công dù thực tế không thể xác định. Nếu lỗi có thể xử lý như một trạng thái nghiệp vụ, trả một result rõ như DeliveryUnknown; nếu là sự cố ngoài dự kiến, ném exception và để boundary xử lý.

**Không trả null, Optional.empty() hoặc list rỗng để đại diện cho mọi lỗi.** Những giá trị đó nên giữ một ý nghĩa duy nhất trong contract, ví dụ “không tìm thấy”.

## 7. Use Case không log rồi ném lại cùng lỗi

~~~java
// application/usecase/EnrollLearnerInteractor.java
package com.acme.learning.application.usecase;

import com.acme.learning.application.model.*;
import com.acme.learning.application.port.in.EnrollLearnerUseCase;
import com.acme.learning.application.port.out.*;

public final class EnrollLearnerInteractor
        implements EnrollLearnerUseCase {
    private final EnrollmentWriter writer;

    public EnrollLearnerInteractor(EnrollmentWriter writer) {
        this.writer = writer;
    }

    @Override
    public EnrollLearnerResult execute(EnrollLearnerCommand command) {
        EnrollWriteResult result =
                writer.enroll(command.learnerId(), command.courseId());

        if (result instanceof EnrollWriteResult.Created created) {
            return new EnrollLearnerResult.Enrolled(created.enrollmentId());
        }
        if (result instanceof EnrollWriteResult.MissingCourse) {
            return new EnrollLearnerResult.CourseNotFound();
        }
        if (result instanceof EnrollWriteResult.Duplicate) {
            return new EnrollLearnerResult.AlreadyEnrolled();
        }
        if (result instanceof EnrollWriteResult.Full) {
            return new EnrollLearnerResult.CourseFull();
        }
        throw new IllegalStateException("UNMAPPED_ENROLLMENT_RESULT");
    }
}
~~~

Interactor không bắt `CourseCatalogUnavailableException` chỉ để log rồi ném lại. Lỗi hạ tầng đi qua Application đến error boundary; business result được trả bình thường.

Nếu Use Case có thể **phục hồi bằng một hành động nghiệp vụ cụ thể**, nó có thể bắt loại exception trung lập ở đúng điểm và chuyển thành kết quả phù hợp. Không bắt catch-all, không tiếp tục như thể thao tác đã thành công.
## 8. Log một lần tại nơi quyết định kết thúc request/job

Một quy tắc vận hành dễ áp dụng:

- Adapter dịch lỗi nhưng không log stack trace rồi ném tiếp.
- Use Case không log lỗi chỉ để rethrow.
- Error boundary là nơi ghi log cuối cùng khi request thất bại.
- Worker/job runner ghi nhận một lần khi retry đã hết hoặc chuyển sang dead-letter.
- Nếu lỗi được xử lý thành kết quả bình thường, ghi metric/event phù hợp; không nhất thiết log stack trace ở mức ERROR.

Ví dụ `@RestControllerAdvice` là HTTP error boundary:

~~~java
// adapter/in/web/ApiExceptionHandler.java
package com.acme.learning.adapter.in.web;

import com.acme.learning.application.error.CourseCatalogUnavailableException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestControllerAdvice
public final class ApiExceptionHandler {
    private static final Logger log =
            LoggerFactory.getLogger(ApiExceptionHandler.class);

    @ExceptionHandler(CourseCatalogUnavailableException.class)
    public ResponseEntity<ApiError> catalogUnavailable(
            CourseCatalogUnavailableException ex) {
        String errorId = java.util.UUID.randomUUID().toString();

        log.error("Course catalog unavailable errorId={}", errorId, ex);

        return ResponseEntity.status(503)
                .body(new ApiError(
                        "SERVICE_UNAVAILABLE",
                        "Please try again later",
                        errorId));
    }

    @ExceptionHandler(Exception.class)
    public ResponseEntity<ApiError> unexpected(Exception ex) {
        String errorId = java.util.UUID.randomUUID().toString();
        log.error("Unexpected request failure errorId={}", errorId, ex);
        return ResponseEntity.status(500)
                .body(new ApiError(
                        "INTERNAL_ERROR", "An unexpected error occurred", errorId));
    }

    public record ApiError(
            String code, String message, String errorId) {}
}
~~~

Client nhận mã lỗi ổn định và thông điệp an toàn; log nội bộ giữ exception/cause để chẩn đoán. Không gửi stack trace, SQL, tên bảng, connection string hoặc thông tin nhạy cảm trong response.

**Một lỗi chỉ nên có một nơi ghi stack trace ở mức ERROR cho cùng một lần xử lý.** Những tầng khác có thể thêm context bằng exception message/cause hoặc structured tracing, nhưng không lặp log cùng throwable.

## 9. Log context, không log bí mật

Log hữu ích nên giúp nối sự kiện và xác định tác vụ:

- Correlation/request ID.
- Use Case hoặc operation name.
- Error category/code.
- Resource ID nếu được phép và không nhạy cảm.
- Retry attempt và outcome.
- Duration, dependency name hoặc adapter type.

Không log password, session ID, cookie, bearer token, API key, toàn bộ request body có dữ liệu cá nhân, SQL bind values nhạy cảm hoặc exception message của provider nếu nó có thể chứa credentials/payload.

~~~json
{
  "event": "request.failed",
  "operation": "EnrollLearner",
  "errorCode": "COURSE_CATALOG_UNAVAILABLE",
  "requestId": "req-8f31",
  "status": 503
}
~~~

Nếu cần correlation ID, adapter lấy từ request context và gắn vào logging scope. Không bắt buộc thêm `HttpServletRequest` hoặc `MDC` vào tham số Domain/Use Case.

## 10. Retry ở nơi sở hữu chính sách retry

Không phải exception nào cũng retry được.

| Loại lỗi | Retry? | Lưu ý |
| --- | --- | --- |
| Input/validation error | Không | Gửi lại cùng input vẫn sai |
| Business rejection | Không | Ví dụ hết chỗ, đã ghi danh |
| Timeout/connection reset | Có thể | Kết quả side effect có thể chưa xác định |
| Deadlock/serialization failure | Có thể | Retry toàn transaction, giới hạn số lần |
| Unique constraint duplicate | Thường không | Map thành kết quả nghiệp vụ nếu đúng constraint |
| Authentication/permission failure | Không | Cần credential/quyền mới |
| Misconfiguration | Không | Cần sửa cấu hình |

Retry policy nên có giới hạn, exponential backoff và jitter. Với thao tác ghi, cần idempotency key hoặc cơ chế đối soát để tránh lặp side effect khi lần trước đã commit nhưng response bị mất.

Đặt retry ở nơi hiểu được **đơn vị công việc**: transaction runner retry toàn transaction; message consumer retry message; client retry request theo API contract. Tránh retry ở cả adapter, Use Case, Controller và gateway cùng lúc vì số lần thử có thể nhân lên ngoài dự kiến.

## 11. Test để phát hiện nuốt lỗi và log trùng

**Test Use Case:** business result được trả bình thường; lỗi port không bị biến thành success hoặc empty result.

~~~java
@Test
void propagatesCatalogFailureInsteadOfReportingNotFound() {
    var failure = new CourseCatalogUnavailableException(
            "catalog unavailable", new RuntimeException("connection reset"));

    EnrollmentWriter writer = (learnerId, courseId) -> {
        throw failure;
    };

    var useCase = new EnrollLearnerInteractor(writer);

    var thrown = assertThrows(
            CourseCatalogUnavailableException.class,
            () -> useCase.execute(new EnrollLearnerCommand(
                    new LearnerId("learner-1"), "course-1")));

    assertSame(failure, thrown);
}
~~~

Test này bảo vệ điều quan trọng: lỗi kỹ thuật không được biến thành `NotFound`. Ví dụ dùng `GetCourseInteractor`/`CourseReader` như một Use Case đọc độc lập; điều chỉnh tên theo codebase thực tế.

**Test adapter:** exception framework được chuyển đổi và giữ nguyên cause.

~~~java
@Test
void translatesDataAccessFailureAndPreservesCause() {
    var dbFailure = new DataAccessResourceFailureException("connection lost");

    when(repository.findById("course-1")).thenThrow(dbFailure);

    var adapter = new JpaCourseCatalogAdapter(repository, mapper);

    var thrown = assertThrows(
            CourseCatalogUnavailableException.class,
            () -> adapter.findById("course-1"));

    assertSame(dbFailure, thrown.getCause());
}
~~~

**Test error boundary:** kiểm tra status và body không chứa chi tiết nội bộ.

~~~java
@Test
void hidesInfrastructureDetailsFromHttpClient() {
    var handler = new ApiExceptionHandler();

    var response = handler.catalogUnavailable(
            new CourseCatalogUnavailableException(
                    "private database host", new RuntimeException("secret")));

    assertEquals(503, response.getStatusCode().value());
    assertEquals("SERVICE_UNAVAILABLE", response.getBody().code());
    assertFalse(response.getBody().message().contains("private database host"));
}
~~~

Để xác minh không log trùng, dùng appender test hoặc log capture và gửi một exception qua đúng pipeline; khẳng định có đúng một event ERROR ở boundary. Đừng kiểm tra logger nội bộ bằng cách buộc mọi class phải log.

## 12. Anti-pattern và cách sửa

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Catch rồi trả null/empty | Mất khác biệt giữa not-found và outage | Giữ result đúng nghĩa hoặc ném lỗi |
| Catch Exception rồi trả success | Báo thành công giả | Chỉ bắt lỗi hiểu được; rethrow lỗi khác |
| Log rồi throw ở mọi tầng | Stack trace trùng, cảnh báo nhiễu | Một error boundary sở hữu log cuối |
| Application import DataAccessException | Framework leak vào core | Adapter dịch sang contract trung lập |
| Trả exception message cho client | Lộ SQL, host, token hoặc nội bộ | Error code/message an toàn |
| Bọc exception nhưng bỏ cause | Mất stack trace gốc | Constructor nhận cause |
| Bắt mọi lỗi thành NotFound | Che outage và bug | Map từng loại lỗi cụ thể |
| Retry ở nhiều tầng | Khuếch đại số lần thử | Một retry owner cho mỗi đơn vị công việc |
| Retry lệnh ghi không idempotent | Tạo side effect trùng | Idempotency và reconciliation |
| Dùng exception cho mọi business branch | Control flow khó đọc | Result type cho nhánh dự kiến |

## 13. Checklist review

- [ ] Phân biệt business result với lỗi kỹ thuật.
- [ ] NotFound không được dùng để che database outage.
- [ ] Application/Domain không import exception của Spring, ORM, HTTP hoặc SDK.
- [ ] Adapter chỉ dịch các exception framework đã hiểu rõ.
- [ ] Exception mới giữ nguyên cause và không làm mất stack trace.
- [ ] Không catch-all rồi tiếp tục như thành công.
- [ ] Không log stack trace rồi ném lại ở mọi tầng.
- [ ] Có một error boundary chịu trách nhiệm log cuối cùng cho request/job.
- [ ] Response client không chứa stack trace, SQL hoặc secrets.
- [ ] Retry có owner, giới hạn, backoff và idempotency phù hợp.
- [ ] Test chứng minh lỗi không bị nuốt, cause được giữ và response được che chi tiết nội bộ.
- [ ] Log/metric đủ context nhưng không chứa credential hoặc dữ liệu nhạy cảm.

## 14. Tổng kết

Clean Architecture cần **giữ ngữ nghĩa lỗi rõ ràng qua từng boundary**:

- Domain/Application định nghĩa kết quả nghiệp vụ và những lỗi trung lập mà chính sách cần hiểu.
- Adapter chuyển exception framework/SDK sang contract phía trong, giữ nguyên cause và không che lỗi.
- Use Case không log rồi ném lại cùng lỗi; nó xử lý business result và để lỗi kỹ thuật lan đến boundary.
- Error boundary quyết định status/response, log một lần và không tiết lộ chi tiết nội bộ.
- Retry thuộc về nơi sở hữu đơn vị công việc, có giới hạn và bảo vệ idempotency.
- Tests phải phát hiện lỗi bị biến thành NotFound/success, mất cause hoặc lộ chi tiết framework.

Câu hỏi review cuối cùng: **“Nếu database mất kết nối, liệu hệ thống có báo đúng một lỗi có thể chẩn đoán, giữ được nguyên nhân gốc và trả thông điệp an toàn — hay biến nó thành dữ liệu rỗng, log bốn lần và làm Application phụ thuộc ORM?”** Nếu đường đi của lỗi rõ ràng từ adapter đến error boundary, kiến trúc đã bảo vệ được cả khả năng thay đổi lẫn khả năng vận hành.
