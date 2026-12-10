# Tránh để mã quan sát lấn át quy tắc nghiệp vụ hoặc thay đổi kết quả use case

Logging, metrics và tracing giúp vận hành hệ thống, nhưng chúng không phải là kết quả nghiệp vụ. Một request tạo khóa học thành công vẫn phải trả về thành công nếu exporter metrics tạm thời lỗi; một exception từ Use Case vẫn phải được giữ nguyên nếu ghi log gặp sự cố. Nếu mã quan sát làm thay đổi kết quả, hệ thống đã biến một concern vận hành thành một phần của chính sách nghiệp vụ.

Trong Clean Architecture, Domain và Application quyết định kết quả nghiệp vụ. Adapter hoặc decorator ở vòng ngoài bổ sung log, metrics và trace quanh Use Case. Bài thuộc chương **Quan sát hệ thống** của module SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE, hướng tới tách chính sách nghiệp vụ khỏi giao diện, database và framework theo Dependency Rule.

Trọng tâm là **“Tránh để mã quan sát lấn át quy tắc nghiệp vụ hoặc thay đổi kết quả use case”**. Ví dụ dùng Java, JUnit 5 và Micrometer; nguyên tắc tương tự áp dụng với OpenTelemetry hoặc logging framework khác.

## 1. Phân biệt kết quả nghiệp vụ và telemetry

Một Use Case có thể trả kết quả như Created, DuplicateName hoặc CourseFull. Đó là kết quả mà caller dựa vào để tiếp tục xử lý. Telemetry mô tả việc thực thi: thời lượng, số lần gọi, outcome, dependency latency hoặc lỗi vận hành.

| Loại thông tin | Ví dụ | Có được thay đổi kết quả Use Case? |
| --- | --- | --- |
| Business result | CourseCreated, DuplicateName | Đây chính là kết quả nghiệp vụ |
| Domain event | CoursePublished, EnrollmentCompleted | Có ý nghĩa nghiệp vụ, cần bảo đảm phát hành |
| Log | Use Case bắt đầu/kết thúc, exception | Không |
| Metric | Số lần gọi, latency, tỷ lệ lỗi | Không |
| Trace/span | Quan hệ giữa request và dependency | Không |
| Audit record bắt buộc | Ai phê duyệt giao dịch, ai thay đổi quyền | Phải tuân theo chính sách lưu trữ/audit riêng |

Không gộp mọi thứ vào một khái niệm “event”. Domain event biểu diễn sự kiện nghiệp vụ; telemetry event phục vụ quan sát. Một CoursePublished có thể kích hoạt workflow khác và cần được lưu cùng transaction qua outbox. Một metric use_case.completed có thể bị mất khi hệ thống telemetry gặp sự cố mà không làm nghiệp vụ thất bại.

Audit record bắt buộc theo quy định hoặc chính sách bảo mật cũng không phải metric/log best-effort. Nếu nghiệp vụ chỉ được phép tiếp tục khi audit record đã được ghi bền vững, hãy mô hình hóa yêu cầu đó thành một port và chính sách rõ ràng; đừng âm thầm coi nó như telemetry có thể bỏ qua.

## 2. Những cách mã quan sát có thể làm sai hành vi

Các lỗi thường gặp:

- Catch exception của Use Case để log rồi trả kết quả mặc định, làm caller tưởng thành công.
- Metrics exporter ném exception trong finally, che mất exception gốc.
- Ghi log trong Domain rồi thêm dependency logger vào entity.
- Gắn user ID, order ID hoặc email làm metric label, khiến cardinality tăng không kiểm soát.
- Ghi cả request body hoặc payment token vào log.
- Retry Use Case chỉ vì việc ghi telemetry thất bại, vô tình chạy lại side effect.
- Dùng trace sampling hoặc logging level để quyết định có thực hiện nghiệp vụ hay không.

Một nguyên tắc hữu ích: **telemetry có thể không đầy đủ trong lúc sự cố, nhưng không được làm thay đổi quyết định nghiệp vụ hoặc che giấu lỗi nghiệp vụ**.

## 3. Giữ Domain và Use Case độc lập với công cụ quan sát

Use Case chỉ nên chứa chính sách:

~~~java
// application/port/in/CreateCourseUseCase.java
package com.acme.learning.application.port.in;

import com.acme.learning.application.model.CreateCourseCommand;
import com.acme.learning.application.model.CreateCourseResult;

public interface CreateCourseUseCase {
    CreateCourseResult execute(CreateCourseCommand command);
}
~~~

~~~java
// application/model/CreateCourseCommand.java
package com.acme.learning.application.model;

public record CreateCourseCommand(String title, int capacity) {}
~~~

~~~java
// application/model/CreateCourseResult.java
package com.acme.learning.application.model;

public sealed interface CreateCourseResult
        permits CreateCourseResult.Created,
                CreateCourseResult.DuplicateName {
    record Created(String courseId) implements CreateCourseResult {}
    record DuplicateName() implements CreateCourseResult {}
}
~~~

~~~java
// application/port/out/CourseWriter.java
package com.acme.learning.application.port.out;

import com.acme.learning.domain.course.Course;

public interface CourseWriter {
    boolean existsByNormalizedTitle(String title);
    void save(Course course);
}
~~~

Interactor thực hiện quy tắc nghiệp vụ và không cần biết Micrometer, SLF4J, OpenTelemetry hay Spring:

~~~java
// application/usecase/CreateCourseInteractor.java
package com.acme.learning.application.usecase;

import com.acme.learning.application.model.*;
import com.acme.learning.application.port.in.CreateCourseUseCase;
import com.acme.learning.application.port.out.CourseWriter;
import com.acme.learning.domain.course.Course;

public final class CreateCourseInteractor implements CreateCourseUseCase {
    private final CourseWriter courses;

    public CreateCourseInteractor(CourseWriter courses) {
        this.courses = courses;
    }

    @Override
    public CreateCourseResult execute(CreateCourseCommand command) {
        if (courses.existsByNormalizedTitle(command.title())) {
            return new CreateCourseResult.DuplicateName();
        }

        var course = Course.create(command.title(), command.capacity());
        courses.save(course);
        return new CreateCourseResult.Created(course.id());
    }
}
~~~

Không thêm MeterRegistry, Logger, Span, HttpServletRequest hoặc ApplicationContext vào constructor của interactor. Nếu cần correlation context, inbound adapter hoặc tracing instrumentation thiết lập context ở boundary.

## 4. Dùng decorator để quan sát Use Case từ bên ngoài

Decorator hiện thực cùng input port, gọi Use Case thật và ghi nhận kết quả. Nó nằm ở adapter/infrastructure, không nằm trong Domain.

~~~java
// adapter/observability/UseCaseTelemetry.java
package com.acme.learning.adapter.observability;

public interface UseCaseTelemetry {
    void completed(String useCase, String outcome, long durationNanos);
    void failed(String useCase, String category, long durationNanos);
}
~~~

~~~java
// adapter/observability/ObservedCreateCourseUseCase.java
package com.acme.learning.adapter.observability;

import com.acme.learning.application.model.*;
import com.acme.learning.application.port.in.CreateCourseUseCase;

public final class ObservedCreateCourseUseCase
        implements CreateCourseUseCase {
    private final CreateCourseUseCase delegate;
    private final UseCaseTelemetry telemetry;

    public ObservedCreateCourseUseCase(
            CreateCourseUseCase delegate,
            UseCaseTelemetry telemetry) {
        this.delegate = delegate;
        this.telemetry = telemetry;
    }

    @Override
    public CreateCourseResult execute(CreateCourseCommand command) {
        long started = System.nanoTime();

        try {
            CreateCourseResult result = delegate.execute(command);
            String outcome = result instanceof CreateCourseResult.Created
                    ? "created" : "duplicate";

            safely(() -> telemetry.completed(
                    "create_course", outcome, elapsedSince(started)));
            return result;
        } catch (RuntimeException failure) {
            String category = failure instanceof IllegalArgumentException
                    ? "invalid_input" : "unexpected";

            safely(() -> telemetry.failed(
                    "create_course", category, elapsedSince(started)));
            throw failure;
        }
    }

    private static long elapsedSince(long started) {
        return Math.max(0L, System.nanoTime() - started);
    }

    private static void safely(Runnable observation) {
        try {
            observation.run();
        } catch (RuntimeException telemetryFailure) {
            // Telemetry is best-effort; it must not replace business outcome.
            // Report telemetry pipeline health through an independent channel.
        }
    }
}
~~~

Decorator giữ nguyên object result và ném lại đúng exception từ delegate. Lỗi runtime của telemetry được cô lập. Không bắt Throwable: lỗi nghiêm trọng của JVM như OutOfMemoryError không nên bị nuốt.

Trong hệ thống lớn, có thể dùng decorator chung cho nhiều Use Case thay vì viết một class cho từng Use Case. Khi đó cần một abstraction để đặt tên operation và ánh xạ outcome theo danh sách giá trị hữu hạn, tránh reflection hoặc tên class tùy tiện trở thành metric label.

## 5. Ghi metrics với label có cardinality thấp

Adapter Micrometer có thể chuyển telemetry thành timer và counter:

~~~java
// adapter/observability/MicrometerUseCaseTelemetry.java
package com.acme.learning.adapter.observability;

import io.micrometer.core.instrument.MeterRegistry;
import java.util.concurrent.TimeUnit;

public final class MicrometerUseCaseTelemetry
        implements UseCaseTelemetry {
    private final MeterRegistry registry;

    public MicrometerUseCaseTelemetry(MeterRegistry registry) {
        this.registry = registry;
    }

    @Override
    public void completed(
            String useCase, String outcome, long durationNanos) {
        registry.timer(
                "application.use_case.duration",
                "use_case", useCase,
                "outcome", outcome)
            .record(durationNanos, TimeUnit.NANOSECONDS);
    }

    @Override
    public void failed(
            String useCase, String category, long durationNanos) {
        registry.timer(
                "application.use_case.duration",
                "use_case", useCase,
                "outcome", "failed")
            .record(durationNanos, TimeUnit.NANOSECONDS);

        registry.counter(
                "application.use_case.failures",
                "use_case", useCase,
                "category", category)
            .increment();
    }
}
~~~

Label phù hợp thường là operation, outcome, bounded error category hoặc dependency name có số lượng hữu hạn. Tránh đưa các giá trị thay đổi theo từng request vào label:

- user ID, email, tenant ID tùy ý.
- order ID, course ID, payment ID.
- URL đầy đủ có path parameter.
- exception message, SQL hoặc token.

Các giá trị định danh có thể xuất hiện trong trace/log có kiểm soát nếu cần điều tra, nhưng metric label cần cardinality thấp để tránh tạo hàng triệu time series.

## 6. Đặt decorator tại Composition Root

Composition Root kết hợp interactor thật với adapter telemetry:

~~~java
@Configuration
class UseCaseConfiguration {
    @Bean
    CreateCourseUseCase createCourseUseCase(
            CourseWriter courseWriter,
            MeterRegistry meterRegistry) {
        var interactor = new CreateCourseInteractor(courseWriter);
        var telemetry = new MicrometerUseCaseTelemetry(meterRegistry);

        return new ObservedCreateCourseUseCase(interactor, telemetry);
    }
}
~~~

Application vẫn chỉ nhận CreateCourseUseCase. Nó không tự tìm MeterRegistry từ container và không đọc cấu hình observability. Có thể thay decorator bằng implementation không quan sát trong test hoặc môi trường đặc biệt mà không thay chính sách nghiệp vụ.

Nếu hệ thống dùng tracing, đặt span ở adapter/decorator tương tự. Context trace được truyền qua instrumentation hoặc message metadata; không thêm Span hay TraceContext của vendor vào Domain entity.

## 7. Test chứng minh decorator giữ nguyên business result

Test đầu tiên xác minh Use Case trả đúng result và telemetry chỉ ghi nhận:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ObservedCreateCourseUseCaseTest {
    private static final CreateCourseCommand COMMAND =
            new CreateCourseCommand("Clean Architecture", 20);

    @Test
    void returnsTheExactBusinessResultAndRecordsOutcome() {
        var expected = new CreateCourseResult.Created("course-42");
        var telemetry = new RecordingTelemetry();
        CreateCourseUseCase delegate = command -> expected;

        var observed = new ObservedCreateCourseUseCase(delegate, telemetry);
        var actual = observed.execute(COMMAND);

        assertSame(expected, actual);
        assertEquals("create_course", telemetry.useCase);
        assertEquals("created", telemetry.outcome);
        assertTrue(telemetry.durationNanos >= 0);
    }

    private static final class RecordingTelemetry implements UseCaseTelemetry {
        String useCase;
        String outcome;
        String failureCategory;
        long durationNanos;

        public void completed(String useCase, String outcome, long durationNanos) {
            this.useCase = useCase;
            this.outcome = outcome;
            this.durationNanos = durationNanos;
        }

        public void failed(String useCase, String category, long durationNanos) {
            this.useCase = useCase;
            this.failureCategory = category;
            this.durationNanos = durationNanos;
        }
    }
}
~~~

Test kế tiếp là method trong cùng test class, xác minh exception gốc không bị đổi:

~~~java
// Method trong ObservedCreateCourseUseCaseTest.
@Test
void rethrowsTheOriginalUseCaseException() {
    var failure = new IllegalStateException("course store unavailable");
    var telemetry = new RecordingTelemetry();
    CreateCourseUseCase delegate = command -> {
        throw failure;
    };

    var observed = new ObservedCreateCourseUseCase(delegate, telemetry);
    var thrown = assertThrows(
            IllegalStateException.class, () -> observed.execute(COMMAND));

    assertSame(failure, thrown);
    assertEquals("unexpected", telemetry.failureCategory);
}
~~~

assertSame quan trọng hơn chỉ kiểm tra loại exception: nó chứng minh decorator không bọc, thay thế hoặc che exception gốc.

## 8. Test telemetry lỗi không làm thay đổi kết quả Use Case

Đây là test bảo vệ trực tiếp yêu cầu của bài:

~~~java
// Method trong ObservedCreateCourseUseCaseTest.
@Test
void telemetryFailureDoesNotReplaceSuccessfulBusinessResult() {
    var expected = new CreateCourseResult.Created("course-42");
    UseCaseTelemetry brokenTelemetry = new UseCaseTelemetry() {
        public void completed(String useCase, String outcome, long duration) {
            throw new IllegalStateException("metrics exporter unavailable");
        }
        public void failed(String useCase, String category, long duration) {
            throw new IllegalStateException("metrics exporter unavailable");
        }
    };

    CreateCourseUseCase delegate = command -> expected;
    var observed = new ObservedCreateCourseUseCase(delegate, brokenTelemetry);

    assertSame(expected, observed.execute(COMMAND));
}
~~~

Và khi Use Case thất bại, lỗi telemetry không được che exception nghiệp vụ:

~~~java
// Method trong ObservedCreateCourseUseCaseTest.
@Test
void telemetryFailureDoesNotMaskUseCaseFailure() {
    var businessFailure = new IllegalArgumentException("invalid course");
    UseCaseTelemetry brokenTelemetry = new UseCaseTelemetry() {
        public void completed(String useCase, String outcome, long duration) {
            throw new IllegalStateException("metrics exporter unavailable");
        }
        public void failed(String useCase, String category, long duration) {
            throw new IllegalStateException("metrics exporter unavailable");
        }
    };

    CreateCourseUseCase delegate = command -> {
        throw businessFailure;
    };
    var observed = new ObservedCreateCourseUseCase(delegate, brokenTelemetry);

    var thrown = assertThrows(
            IllegalArgumentException.class, () -> observed.execute(COMMAND));

    assertSame(businessFailure, thrown);
}
~~~

Hai test này phân biệt rõ failure policy: telemetry thường là best-effort; kết quả Use Case vẫn giữ nguyên. Nếu telemetry hỏng thường xuyên, hệ thống vận hành phải có cảnh báo riêng cho pipeline telemetry, thay vì làm request nghiệp vụ thất bại.

## 9. Tránh log trùng và ghi log đúng boundary

Không nên log cùng exception ở từng tầng rồi ném tiếp. Một error boundary cuối cùng của request/job thường là nơi ghi stack trace; decorator có thể ghi metric failure hoặc span status mà không log stack trace thêm lần nữa.

Log nên có context hữu ích:

- Correlation/request ID.
- Tên Use Case hoặc operation.
- Outcome/error category.
- Dependency liên quan và duration.
- Process ID hoặc message ID đối với workflow bất đồng bộ.

Không ghi password, bearer token, payment credential, cookie, dữ liệu cá nhân không cần thiết hoặc toàn bộ request body. Exception message từ SDK cũng có thể chứa payload/credential; hãy phân loại và làm sạch trước khi log.

Nếu một lỗi đã được xử lý thành business result dự kiến như DuplicateName, thường ghi metric outcome hoặc audit event phù hợp thay vì log stack trace ở mức ERROR.

## 10. Phân biệt telemetry best-effort với audit bắt buộc

Có những hoạt động ghi nhận là một phần của invariant hoặc nghĩa vụ tuân thủ:

- Ghi nhận ai đã phê duyệt khoản vay.
- Lưu dấu vết thay đổi quyền quản trị.
- Ghi nhận đồng ý điều khoản trước khi kích hoạt tài khoản.
- Lưu chứng từ giao dịch cần đối soát.

Những bản ghi này không nên bị xử lý như một metric có thể bỏ qua. Nếu yêu cầu nghiệp vụ nói rằng không được hoàn tất thao tác khi audit chưa được lưu, hãy định nghĩa AuditTrailPort hoặc ghi audit cùng transaction/outbox phù hợp. Test phải chứng minh hành vi khi audit store lỗi.

Ngược lại, mất một điểm metrics hoặc một span export thường không được phép làm rollback nghiệp vụ. Hãy ghi rõ failure policy cho từng loại dữ liệu quan sát thay vì dùng một catch-all chung.

## 11. Tracing và correlation không được làm bẩn model nghiệp vụ

Trace context giúp nối request HTTP với Use Case, database và message consumer. Inbound adapter trích xuất context từ header chuẩn; instrumentation tạo span; outbound adapter inject context vào lời gọi tiếp theo.

Không thêm traceId, Span, HttpServletRequest hoặc MDC vào constructor Domain chỉ để truyền correlation. Với message bất đồng bộ, lưu correlation/causation ID trong envelope hoặc metadata giao thức, rồi khôi phục context tại consumer boundary.

Trace sampling chỉ quyết định có ghi span hay không. Nó không được quyết định có chạy Use Case, có lưu dữ liệu hay có phát domain event hay không.

## 12. Kiểm tra instrumentation không làm đổi semantics

Ngoài unit tests của decorator, nên có các kiểm tra:

| Tình huống | Assertion |
| --- | --- |
| Use Case trả Created | Caller nhận đúng result; một completion observation được ghi |
| Use Case trả DuplicateName | Caller vẫn nhận DuplicateName |
| Use Case ném exception | Cùng exception được ném lại |
| Metrics registry lỗi | Business result không đổi |
| Logging/tracing exporter lỗi | Không làm request thất bại |
| Sampling tắt | Nghiệp vụ vẫn chạy đầy đủ |
| Retry HTTP/message | Telemetry không tự kích hoạt thêm một lần Use Case |
| Audit bắt buộc lỗi | Kết quả theo đúng policy audit, không bị nhầm là telemetry thường |

Dùng fake telemetry để kiểm tra failure behavior có tính xác định. Với Micrometer, có thể dùng SimpleMeterRegistry để xác minh tên metric, tag và số lần ghi; không cần gọi exporter production trong unit test.

## 13. Anti-pattern cần tránh

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Domain entity gọi Logger/MeterRegistry | Domain phụ thuộc công cụ vận hành | Quan sát ở adapter/decorator |
| Metrics exception thay business result | Request lỗi vì exporter | Cô lập lỗi telemetry |
| Catch Use Case exception rồi trả success | Che lỗi nghiệp vụ | Giữ nguyên result/exception |
| Log stack trace ở mọi tầng | Log trùng, khó điều tra | Một error boundary ghi log cuối |
| Metric tag chứa user/order ID | Cardinality tăng mạnh | Tag theo operation/outcome hữu hạn |
| Log toàn bộ request/token | Rò dữ liệu nhạy cảm | Redact và allowlist field |
| Dùng trace sampling để bỏ qua Use Case | Thay đổi nghiệp vụ | Sampling chỉ áp dụng telemetry |
| Coi audit bắt buộc là best-effort | Mất chứng cứ cần thiết | Audit port và failure policy riêng |

## 14. Checklist review

- [ ] Domain/Application không phụ thuộc logging, metrics hoặc tracing SDK.
- [ ] Telemetry được gắn ở adapter/decorator hoặc instrumentation boundary.
- [ ] Decorator trả đúng result và giữ nguyên exception từ Use Case.
- [ ] Lỗi metrics/logging/exporter không làm đổi kết quả nghiệp vụ theo policy đã chọn.
- [ ] Không retry Use Case chỉ vì telemetry thất bại.
- [ ] Metric labels có cardinality thấp, không chứa ID tùy ý.
- [ ] Log không chứa credential, token hoặc dữ liệu cá nhân không cần thiết.
- [ ] Trace context được truyền ở boundary, không thêm vendor type vào Domain.
- [ ] Domain event được phân biệt với telemetry event.
- [ ] Audit bắt buộc có contract, durability và failure policy riêng.
- [ ] Có tests cho telemetry success, telemetry failure và business exception preservation.

## 15. Tổng kết

Mã quan sát phải giúp hiểu hệ thống mà không trở thành một phần của chính sách nghiệp vụ:

- Domain/Application quyết định result, invariant và domain event.
- Adapter/decorator ghi log, metrics và trace bên ngoài Use Case.
- Telemetry failure được cô lập để không che result hoặc exception gốc.
- Metric labels có cardinality thấp; log và trace không làm lộ dữ liệu nhạy cảm.
- Audit bắt buộc được mô hình hóa riêng, không bị nhầm với telemetry best-effort.
- Tests phải chứng minh bật, tắt hoặc làm hỏng telemetry không làm thay đổi semantics của Use Case.

Câu hỏi review cuối cùng: **“Nếu metrics exporter ngừng hoạt động đúng lúc tạo khóa học, caller có vẫn nhận đúng kết quả nghiệp vụ; và nếu Use Case thất bại, exception gốc có còn nguyên vẹn để error boundary xử lý không?”** Nếu test chứng minh được cả hai, instrumentation đang đứng đúng phía ngoài của boundary.
