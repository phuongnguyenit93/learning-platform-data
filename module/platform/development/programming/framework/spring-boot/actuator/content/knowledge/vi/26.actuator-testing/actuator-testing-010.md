# Kiểm thử Observation và tracing bằng công cụ hỗ trợ tương thích

Một thao tác có timer không chứng minh nó đã tạo span. Một span xuất hiện trong tracer thử nghiệm cũng chưa chứng minh HTTP header được truyền đúng hoặc collector đã nhận trace. Khi kiểm thử observability của ứng dụng Spring Boot Actuator, cần chọn công cụ theo lớp hành vi mà bạn muốn xác nhận.

Micrometer cung cấp `TestObservationRegistry` để kiểm tra Observation và `SimpleTracer` cùng các assertion hỗ trợ để kiểm tra logic tracing trong bộ nhớ. Spring Boot có cơ chế cấu hình observability cho test, nhưng hành vi khác nhau giữa unit test, sliced test và full application test. Bài này dùng Spring Boot 3.5 làm mốc cho những cấu hình Spring Boot được nhắc tới; các dependency Micrometer phải theo bộ phiên bản tương thích của dự án.

## 1. Bốn lớp kiểm thử khác nhau

```text
Mã nghiệp vụ được instrument
          |
          v
Observation và vòng đời scope
          |
          v
ObservationHandler / tracing bridge
          |
          v
Tracer, SDK, sampling, propagation
          |
          v
Exporter -> collector -> backend
```

| Câu hỏi | Công cụ phù hợp | Chưa chứng minh điều gì? |
|---|---|---|
| Tên observation, key-value và vòng đời đúng chưa? | `TestObservationRegistry`. | SDK thật đã tạo hoặc xuất span. |
| Handler tạo span đúng tên, tag và lỗi chưa? | `SimpleTracer` và tracing assertions. | Hành vi đầy đủ của Brave/OpenTelemetry thật. |
| Bridge/SDK tạo span và parent-child đúng chưa? | Bridge thật với bộ thu span trong bộ nhớ tương thích. | Mạng, collector và nơi lưu cuối hoạt động. |
| Header trace đi qua HTTP hoặc messaging đúng chưa? | Integration test qua transport thật hoặc mock server nhận request. | Backend đã lưu toàn bộ dữ liệu. |
| Trace đã đến backend chưa? | Kiểm thử pipeline trong môi trường được chuẩn bị. | Mọi nhánh instrumentation nghiệp vụ đều đúng. |

Chọn lớp thấp nhất đủ kiểm tra hợp đồng. Không cần khởi động một tracing backend chỉ để kiểm tra tên observation của một phương thức đồng bộ.

## 2. Dependency phải cùng bộ tương thích

Các module kiểm thử thường dùng:

```xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-observation-test</artifactId>
    <scope>test</scope>
</dependency>

<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-tracing-test</artifactId>
    <scope>test</scope>
</dependency>
```

Ví dụ giả định Spring Boot BOM hoặc bộ dependency management thích hợp đã quản lý phiên bản. Module test phải tương thích với Observation API, Tracing API và bridge đang chạy. Không lấy một phiên bản test mới tùy ý chỉ để có một assertion method nhìn thấy trong tài liệu của dòng khác.

Micrometer có module riêng cho Observation tests và các module test/integration-test cho Tracing. `SimpleTracer` là implementation phục vụ unit test, không phải tracer production. [Micrometer Observation Testing](https://docs.micrometer.io/micrometer/reference/observation/testing.html), [Micrometer Tracing Testing](https://docs.micrometer.io/tracing/reference/testing.html).

Ứng dụng thực tế có thể sử dụng Actuator, một bridge Brave hoặc OpenTelemetry và exporter tương ứng. Những dependency production đó cần được xác định theo kiến trúc; hai dependency test trên không tự tạo toàn bộ pipeline xuất trace.

## 3. Mã instrumentation cần kiểm tra

Ví dụ một lớp nghiệp vụ nhận `ObservationRegistry`:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

public final class OrderChecks {

    private final ObservationRegistry observationRegistry;

    public OrderChecks(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    public void validate(Runnable work) {
        Observation.createNotStarted("orders.validate", observationRegistry)
                .contextualName("validate order")
                .lowCardinalityKeyValue("operation", "validate")
                .observe(work);
    }
}
```

Hợp đồng instrumentation trong ví dụ:

- Observation có tên ổn định `orders.validate`.
- Contextual name mô tả công việc cụ thể bằng một tên vẫn có tập giá trị hữu hạn.
- Key-value `operation=validate` có cardinality thấp.
- Phạm vi đo bao quanh `work.run()` đồng bộ.
- Observation được kết thúc cả khi thao tác ném exception.
- Scope của caller được khôi phục sau khi thao tác kết thúc.

`observe(...)` giúp quản lý lifecycle và scope cho thao tác được bao. Tuy nhiên, nếu `work` chỉ lập lịch một công việc bất đồng bộ rồi trả về, phạm vi này kết thúc trước công việc phía sau. Test đồng bộ không được dùng để khẳng định đã đo toàn bộ một pipeline bất đồng bộ.

## 4. Unit test Observation bằng TestObservationRegistry

```java
import io.micrometer.observation.tck.TestObservationRegistry;
import org.junit.jupiter.api.Test;

import static io.micrometer.observation.tck.TestObservationRegistryAssert.assertThat;

class OrderChecksObservationTest {

    @Test
    void recordsObservationAndClosesScope() {
        TestObservationRegistry registry = TestObservationRegistry.create();
        OrderChecks checks = new OrderChecks(registry);

        checks.validate(() -> {
            // Công việc đồng bộ cần được quan sát.
        });

        assertThat(registry)
                .doesNotHaveAnyRemainingCurrentObservation()
                .hasObservationWithNameEqualTo("orders.validate")
                .that()
                .hasLowCardinalityKeyValue("operation", "validate")
                .hasBeenStarted()
                .hasBeenStopped();
    }
}
```

Mẫu kiểm tra điều instrumentation cần cam kết, thay vì kiểm tra thời lượng bằng một con số chính xác phụ thuộc tốc độ máy CI. `TestObservationRegistry` còn hỗ trợ validator phát hiện các thứ tự lifecycle không hợp lệ, chẳng hạn gọi stop trước start hoặc tín hiệu lỗi sau khi đã stop. [Micrometer: Observation Test Registry](https://docs.micrometer.io/micrometer/reference/observation/testing.html).

Không thay registry bằng một Mockito mock rồi chỉ verify `start()` đã được gọi nếu mục tiêu là kiểm tra lifecycle Observation thật. Mock có thể bỏ qua hành vi scope, handler và validation mà công cụ chuyên dụng cung cấp.

### Kiểm tra nhánh exception

Một test khác cần xác nhận lỗi nghiệp vụ vẫn được truyền ra và observation vẫn dừng:

```java
import io.micrometer.observation.tck.TestObservationRegistry;
import org.junit.jupiter.api.Test;

import static io.micrometer.observation.tck.TestObservationRegistryAssert.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class OrderChecksFailureObservationTest {

    @Test
    void stopsObservationWhenWorkFails() {
        TestObservationRegistry registry = TestObservationRegistry.create();
        OrderChecks checks = new OrderChecks(registry);
        IllegalStateException failure =
                new IllegalStateException("validation failed");

        assertThatThrownBy(() -> checks.validate(() -> {
            throw failure;
        })).isSameAs(failure);

        assertThat(registry)
                .doesNotHaveAnyRemainingCurrentObservation()
                .hasObservationWithNameEqualTo("orders.validate")
                .that()
                .hasBeenStarted()
                .hasBeenStopped();
    }
}
```

Test này kiểm tra truyền exception và kết thúc lifecycle. Nó chưa assert cách lỗi được chuyển thành span; phần đó thuộc bài kiểm tra handler/tracing tiếp theo.

Kiểm tra current observation ở đây gắn với scope của luồng test đang chạy. Không suy rằng assertion này tự quét và chứng minh không có context leak ở mọi thread của ứng dụng.

## 5. Kiểm tra Observation tạo span bằng SimpleTracer

Một Observation không tự đồng nghĩa với một span. Cần có tracing observation handler phù hợp để tạo, đặt scope và kết thúc span.

Ví dụ sau nối registry thường với handler tracing và tracer thử nghiệm:

```java
import io.micrometer.observation.ObservationRegistry;
import io.micrometer.tracing.handler.DefaultTracingObservationHandler;
import io.micrometer.tracing.test.simple.SimpleTracer;
import io.micrometer.tracing.test.simple.TracerAssert;
import org.junit.jupiter.api.Test;

class OrderChecksTracingTest {

    @Test
    void mapsObservationToSpan() {
        ObservationRegistry registry = ObservationRegistry.create();
        SimpleTracer tracer = new SimpleTracer();

        registry.observationConfig().observationHandler(
                new DefaultTracingObservationHandler(tracer));

        new OrderChecks(registry).validate(() -> {
            // Công việc đồng bộ trong scope tracing.
        });

        TracerAssert.assertThat(tracer)
                .onlySpan()
                .hasNameEqualTo("validate order")
                .hasTag("operation", "validate");

        org.assertj.core.api.Assertions.assertThat(tracer.currentSpan())
                .isNull();
    }

    @Test
    void recordsFailureOnSpan() {
        ObservationRegistry registry = ObservationRegistry.create();
        SimpleTracer tracer = new SimpleTracer();
        registry.observationConfig().observationHandler(
                new DefaultTracingObservationHandler(tracer));

        IllegalStateException failure =
                new IllegalStateException("validation failed");

        org.assertj.core.api.Assertions.assertThatThrownBy(() ->
                new OrderChecks(registry).validate(() -> {
                    throw failure;
                }))
                .isSameAs(failure);

        TracerAssert.assertThat(tracer)
                .onlySpan()
                .hasNameEqualTo("validate order")
                .assertThatThrowable()
                .isSameAs(failure);

        org.assertj.core.api.Assertions.assertThat(tracer.currentSpan())
                .isNull();
    }
}
```

Những test này kiểm tra cầu nối từ observation qua handler tới span thử nghiệm, gồm tên, tag và lỗi. Micrometer cung cấp `TracerAssert` để viết các assertion theo mô hình span thay vì phụ thuộc vào định dạng log. [Micrometer: Tracing Unit Tests](https://docs.micrometer.io/tracing/reference/testing.html).

Không đưa thêm nhiều tracing handler cùng xử lý một context nếu mục tiêu chỉ là một span. Đăng ký handler trùng hoặc kết hợp instrumentation tự động với thủ công có thể tạo span kép. Khi test thấy hai span, trước hết kiểm tra topology handler và phạm vi instrumentation.

### Giới hạn của SimpleTracer

`SimpleTracer` không thay thế việc xác nhận:

- Bộ truyền W3C hoặc B3 thật.
- Cách sampling của SDK production.
- Cách baggage và metadata được biểu diễn.
- Hành vi exporter theo batch.
- Kết nối tới collector hoặc backend.
- Mọi chi tiết scope và concurrency của implementation production.

Đây là công cụ cô lập logic, không phải một backend tracing chạy trong bộ nhớ với tất cả đặc tính production.

## 6. Kiểm tra parent-child và khôi phục scope

Khi nghiệp vụ có các bước lồng nhau, hợp đồng thường gồm:

```text
HTTP server span
       |
       v
orders.validate
       |
       v
HTTP client span tới dependency
```

Cần kiểm tra quan hệ, không chỉ đếm số span:

- Các span thuộc cùng trace khi hợp đồng yêu cầu.
- Parent ID của span con đúng với span cha mong muốn.
- Span con kết thúc không làm mất scope cha đang hoạt động.
- Sau khi đóng scope ngoài, không còn current span bị giữ ở thread đó.

Không assert trace ID hoặc span ID bằng một chuỗi hằng do SDK sinh ngẫu nhiên. Assert sự bằng nhau giữa những ID cần liên hệ và sự khác nhau giữa những span khác nhau.

Không giả định observation tạo sau trong mã luôn tự là con của observation tạo trước. Parent phụ thuộc scope/context đang có hiệu lực tại lúc tạo và handler đang dùng. Hai observation tạo nối tiếp ngoài scope có thể là hai thao tác độc lập.

Với một ứng dụng có nhiều instrumentation tự động, số span toàn cục có thể thay đổi khi thêm client hoặc framework. Lọc theo tên, loại và ngữ cảnh thuộc hợp đồng đang kiểm tra thay vì yêu cầu toàn bộ test context chỉ có đúng một span. Assertion `onlySpan()` trong ví dụ phù hợp vì registry và tracer được tạo mới, chỉ có một thao tác thử.

## 7. Kiểm tra bridge thật mà không gọi backend ngoài

Khi cần xác nhận tích hợp Brave hoặc OpenTelemetry, dùng chính bridge và SDK tương ứng với production, nhưng thu span bằng công cụ trong bộ nhớ được phiên bản đó hỗ trợ.

Luồng kiểm tra:

```text
Instrumentation thật
       |
       v
ObservationRegistry và handler thật
       |
       v
Bridge + tracer/SDK thật
       |
       v
Bộ thu span kiểm thử trong bộ nhớ
       |
       v
Assertion trên những span đã hoàn tất
```

Với OpenTelemetry, bộ công cụ SDK testing có các thành phần exporter trong bộ nhớ. Với Brave, có handler kiểm thử tương ứng. Chọn API và dependency theo bridge đang dùng, không đưa lớp của Brave vào một test mà ứng dụng chỉ cấu hình OpenTelemetry.

Micrometer còn có module hỗ trợ integration test cho các tổ hợp tracer. Khả năng và API của module phải được đối chiếu theo phiên bản; không coi một mẫu runner trong tài liệu mới là tương thích mặc định với mọi dòng Spring Boot. [Micrometer: Tracing Integration Tests](https://docs.micrometer.io/tracing/reference/testing.html).

Nếu exporter/processor xử lý bất đồng bộ, span kết thúc trong ứng dụng chưa chắc đã có ngay ở bộ thu. Dùng cơ chế flush hoặc polling có deadline mà công cụ hỗ trợ, rồi đóng SDK và tài nguyên do test sở hữu.

Không dùng sleep dài cố định để che việc không biết span được xử lý lúc nào. Cũng không cần chờ lịch gửi production hàng chục giây nếu mục tiêu chỉ là kiểm tra mapping span trong bộ nhớ.

## 8. Spring Boot test không tự giống lúc chạy production

Trong Spring Boot 3.5, `@SpringBootTest` không tự cấu hình các thành phần tracing báo cáo ra ngoài theo cách chạy ứng dụng bình thường. `@AutoConfigureObservability` là annotation liên quan khi cần bật cấu hình observability cho integration test. Sliced test có thể được cấp no-op tracer thay vì pipeline xuất trace. [Spring Boot: Testing Observability](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html).

Ví dụ annotation của dòng này:

```java
import org.springframework.boot.test.autoconfigure.actuate.observability.AutoConfigureObservability;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
@AutoConfigureObservability
class ObservationWiringTest {
    // Cấu hình bộ thu trong bộ nhớ và assertion theo mục tiêu test.
}
```

Đoạn trên minh họa nơi bật auto-configuration, chưa phải một test hoàn chỉnh. Annotation không tự thêm bridge, dependency exporter hoặc bộ thu test. Không thể inject một `TestObservationRegistry` chỉ vì đã thêm annotation rồi mặc định Boot sẽ tạo đúng lớp đó.

Nếu muốn lớp nghiệp vụ trong Spring dùng test registry, cần cung cấp registry kiểm thử qua cấu hình test có chủ đích và xác nhận đó là registry thực sự được inject. Giữ một topology rõ ràng, tránh vô tình có hai registry hoặc hai tracer độc lập khiến test ghi ở nơi này nhưng assert ở nơi khác.

Cũng cần phân biệt bật cấu hình observability với cho phép gửi ra môi trường ngoài. Thuộc tính của `@AutoConfigureObservability` có thể điều khiển reporting metrics và tracing theo phiên bản. Custom reporter do ứng dụng tự tạo cần cơ chế điều kiện phù hợp; không giả định annotation sẽ chặn mọi bean gửi dữ liệu do mã riêng tạo ra. [Spring Boot: AutoConfigureObservability API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/autoconfigure/actuate/observability/AutoConfigureObservability.html).

Trước khi bật trong CI, xác định exporter nào có thể hoạt động và thay đường gửi bằng bộ thu thuộc môi trường test.

## 9. Kiểm thử HTTP instrumentation và propagation

Nếu yêu cầu là “request gửi tới dependency phải mang trace context”, gọi service Java trực tiếp chưa đủ. Cần một client thực hiện request qua đường được instrument và một server kiểm thử nhận header.

Một quy trình có thể gồm:

1. Cấu hình một bridge thật và bộ thu span trong bộ nhớ.
2. Tạo parent span hoặc observation theo hợp đồng.
3. Gọi dependency qua client được Spring Boot cấu hình observability.
4. Mock server ghi lại header propagation nhận được.
5. Kiểm tra header theo định dạng đã chọn và liên hệ với trace/span đang thử.
6. Kiểm tra client span cùng quan hệ parent-child.
7. Nếu có server instrumentation ở đầu nhận, kiểm tra chuỗi quan hệ đầy đủ.

Không assert “có một header khác rỗng” rồi kết luận propagation đúng. Cần biết đang dùng W3C `traceparent`, B3 hoặc một định dạng khác, và kiểm tra quan hệ ID theo hợp đồng tương ứng.

Client tự tạo ngoài cấu hình framework có thể thiếu instrumentation hoặc customizer. Nếu production dùng builder được inject nhưng test dùng một client mới hoàn toàn, hai đường có thể không kiểm tra cùng hành vi.

Test HTTP server span nên gọi route nghiệp vụ thuộc mục tiêu, thay vì dựa vào một lời gọi probe Actuator rồi giả định mọi request của ứng dụng được quan sát giống nhau. Endpoint quản trị, bộ lọc observation và convention có thể có chính sách riêng.

## 10. Sampling làm assertion span biến động như thế nào?

Một integration test chỉ nhìn các span được thu có thể không thấy span khi sampling không chọn nó. Đây khác với lỗi Observation chưa chạy.

Với test cần xác nhận span được ghi, có thể đặt chính sách sampling xác định trong cấu hình test, ví dụ của Spring Boot 3.5:

```yaml
management:
  tracing:
    sampling:
      probability: 1.0
```

Đây là cấu hình minh họa cho môi trường kiểm thử. Nó không tự tạo tracer hoặc exporter, và không phải đề xuất giữ 100% cho mọi lưu lượng production. Spring Boot có cấu hình sampling riêng cho tracing. [Spring Boot: Tracing](https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html).

Nếu chính sách sampling phụ thuộc parent truyền vào, cần kiểm tra cả context đã sampled và không sampled theo hành vi bridge. Không chỉ tăng probability rồi bỏ qua mọi khác biệt giữa root span và trace đã có context từ upstream.

Khi mục tiêu là logic Observation thuần túy, dùng test registry giúp tránh biến test đó thành một bài đánh giá sampling của SDK.

## 11. Bất đồng bộ và reactive cần kiểm tra context ở đúng chỗ

Scope thường liên quan context của thread hoặc cơ chế context propagation của framework. Việc tạo một thread mới không tự bảo đảm parent span được mang theo.

Một test đồng bộ đậu không đủ cho các trường hợp:

- Gửi tác vụ qua executor.
- Callback của `CompletableFuture`.
- Luồng xử lý Reactor đổi scheduler.
- Consumer nhận message ở thread khác.

Test tương ứng cần:

- Chạy công việc trên ranh giới bất đồng bộ thật của use case.
- Chờ completion bằng deadline rõ ràng.
- Kiểm tra trace ID và parent tại nơi công việc thực thi.
- Kiểm tra observation/span dừng khi công việc hoàn tất, lỗi hoặc bị hủy theo hợp đồng.
- Xác nhận context cũ không bị giữ cho công việc tiếp theo trên cùng worker.

Nếu có cấu hình context propagation hoặc accessor toàn cục, test phải quản lý phần trạng thái do nó tạo và dọn đúng vòng đời. Không đăng ký lặp một hook ở mỗi method rồi bỏ lại để test sau chịu ảnh hưởng.

Đừng sửa assertion thành “chỉ cần có hai span” khi quan hệ parent bị mất. Điều đó che mất chính hành vi propagation mà ứng dụng cần bảo đảm.

## 12. Key-value, cardinality và thông tin riêng tư

Observation có low-cardinality và high-cardinality key-values. Phân loại này giúp các handler lựa chọn dữ liệu theo mục đích, nhưng không phải một cơ chế tự động làm dữ liệu trở nên an toàn.

Những hợp đồng có thể kiểm tra:

- Tên operation ổn định, không chứa ID mỗi request.
- Tag metric dùng tập giá trị hữu hạn.
- Trace chỉ mang thông tin đã được phép thu thập.
- Không có authorization token, mật khẩu, cookie hoặc payload nhạy cảm.
- URI dùng mẫu route khi cần giữ cardinality thấp.

Đặt request ID vào high-cardinality không tự có nghĩa được phép lưu nó ở mọi backend hoặc mọi môi trường. Cần chính sách dữ liệu riêng, đặc biệt với baggage có thể đi sang nhiều service.

Một test bảo vệ dữ liệu nên assert những field quan trọng không xuất hiện ở dữ liệu đã qua handler/bridge, thay vì chỉ nhìn mã nơi tạo Observation. Filter hoặc convention có thể thêm thông tin ở các bước khác.

## 13. Quản lý trạng thái và tài nguyên test

Với unit test, tạo registry và tracer mới cho từng test thường giúp cô lập dữ liệu. Tránh dùng static global registry hoặc tracer dùng chung chỉ để giảm vài dòng setup.

Với full context được cache, cần có chiến lược riêng:

- Xóa dữ liệu thu do test sở hữu trước khi tạo thao tác mới.
- Không xóa span của test khác đang chạy song song.
- Lọc theo operation hoặc context thuộc use case thay vì dựa vào thứ tự span toàn cục.
- Đóng SDK, exporter, mock server và executor do test tạo ra.
- Không đóng registry hoặc tracer do application context quản lý từ một method test dùng tạm.

Nếu dùng annotation instrumentation dựa trên AOP, phải gọi bean qua proxy thích hợp để kiểm tra wiring. Tạo đối tượng bằng `new` hoặc self-invocation có thể bỏ qua aspect. Ngược lại, nếu đã dùng instrumentation thủ công, cần tránh thêm aspect cùng phạm vi làm dữ liệu bị nhân đôi.

## 14. Chẩn đoán khi không thấy observation hoặc span

| Triệu chứng | Kiểm tra ưu tiên |
|---|---|
| Không có observation trong test registry | Registry được inject có đúng đối tượng đang assert, code có đi qua nhánh instrument không? |
| Observation có nhưng không có span | Có handler tracing, tracer có no-op, predicate/filter có loại bỏ không? |
| Span có tên khác mong đợi | Contextual name, convention và handler đang chọn tên nào? |
| Span không có tag | Tag được thêm lúc nào, handler nào ánh xạ, filter có loại dữ liệu không? |
| Có hai span thay vì một | Instrumentation tự động và thủ công trùng, handler bị đăng ký lặp. |
| Parent-child sai | Scope hiện tại, điểm tạo span và ranh giới bất đồng bộ. |
| Chỉ đôi lúc không thu được span | Sampling, completion chưa xong, bộ xử lý async hoặc dữ liệu test dùng chung. |
| Spring test có tracer nhưng assertion không thấy dữ liệu | Tracer có thể là no-op hoặc không phải tracer mà bộ thu đang quan sát. |
| Span có trong bộ nhớ nhưng backend trống | Exporter, collector, quyền và ingest thuộc những chặng chưa được test. |
| Test chạy chung lỗi | Context cache, scope leak, hook/accessor toàn cục hoặc bộ thu không cô lập. |

Một assertion fail cần giữ đủ ngữ cảnh tên span, loại span và quan hệ để chẩn đoán. Không in nguyên baggage hoặc payload có thông tin nhạy cảm vào log CI chỉ để xem tại sao test khác mong đợi.

## 15. Ma trận kiểm thử theo mức độ cần thiết

| Tình huống | Bài kiểm tra nên có |
|---|---|
| Thêm một Observation thủ công | Unit test tên, key-value, start/stop, scope và nhánh lỗi. |
| Thêm tracing handler riêng | Test với SimpleTracer cho tên, tag, lỗi và loại span cần thiết. |
| Đổi bridge hoặc cấu hình convention | Integration test với bridge thật và bộ thu tương thích. |
| Thêm HTTP client gọi service khác | Test propagation header và parent-child qua đường client thật. |
| Đổi executor hoặc reactive pipeline | Test context propagation cùng lifecycle bất đồng bộ. |
| Đổi collector hoặc exporter | Kiểm thử pipeline có receiver và xác nhận dữ liệu ở chặng được chọn. |
| Thêm dữ liệu vào trace hoặc baggage | Kiểm tra dữ liệu được phép và thông tin phải loại bỏ. |

Không cần lặp mọi tầng cho mọi chỉnh sửa. Chọn bài kiểm tra theo lớp hành vi thay đổi, đồng thời giữ một số kiểm thử tích hợp cho những điểm nối quan trọng.

## 16. Tự kiểm tra cách hiểu

**TestObservationRegistry thấy observation đã stop. Có chắc collector đã nhận trace không?**

Không. Test đó xác nhận lifecycle Observation trong bộ nhớ, chưa kiểm tra toàn bộ tracing hoặc đường xuất.

**Có thể dùng SimpleTracer để chứng minh W3C propagation của client production đúng không?**

Không đủ. Cần client, propagator và bridge thích hợp, cùng đầu nhận kiểm tra header thực.

**Vì sao một Spring sliced test có Tracer nhưng không có span để assert?**

Tracer có thể là no-op theo cơ chế test. Phải xác nhận loại tracer và cấu hình mà bài kiểm tra thật sự cần.

**Tại sao không assert trace ID bằng một chuỗi cố định?**

ID do tracer tạo thường không cố định. Cần assert quan hệ giữa các ID của những span hoặc header thuộc cùng trace.

**Một span lỗi có thay thế assertion exception nghiệp vụ không?**

Không. Cần kiểm tra cả lỗi được truyền hoặc xử lý đúng theo hợp đồng và dữ liệu tracing ghi nhận đúng. Hai mặt có thể sai độc lập.

**Vì sao một test đồng bộ đậu nhưng mất parent khi qua executor?**

Context không tự đi qua mọi ranh giới thread. Cần cơ chế propagation phù hợp và một test thực thi đúng ranh giới đó.

**Bật @AutoConfigureObservability đã đủ cho test backend chưa?**

Chưa. Còn dependency, bridge, bộ thu hoặc exporter, sampling và đường dữ liệu thực tế. Annotation là một phần cấu hình, không phải bằng chứng pipeline đã hoạt động.

Kiểm thử Observation và tracing có hiệu quả khi công cụ phù hợp với điều cần chứng minh. Giữ riêng lifecycle, mapping span, propagation và export giúp assertion rõ ràng, test ổn định và kết luận không vượt quá bằng chứng đã thu.