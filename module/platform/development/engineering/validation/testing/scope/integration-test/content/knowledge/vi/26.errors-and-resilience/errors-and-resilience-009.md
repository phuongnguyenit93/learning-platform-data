# Giới hạn phạm vi gây lỗi có chủ đích và giữ khả năng xác định nguyên nhân

## 1. Đặt vấn đề: một phép thử lỗi không được làm hỏng các phép thử khác

Hãy xét luồng **ghi danh khóa học** của một nền tảng học tập. API `POST /enrollments` xác thực người học, kiểm tra trạng thái khóa học qua Catalog API, ghi enrollment vào PostgreSQL, lưu sự kiện outbox và để worker phát `EnrollmentCreated`. Một bài integration test muốn kiểm tra điều gì xảy ra khi Catalog API trả `503 Service Unavailable`.

Phép thử nghe có vẻ đơn giản: làm cho Catalog hỏng, gọi API, rồi chờ phản hồi. Nhưng cách gây lỗi quá rộng có thể tạo ra một loạt kết quả sai:

- Test tắt toàn bộ Catalog service/container, khiến những test khác cùng dùng service gặp lỗi không liên quan.
- Toxiproxy cắt đường mạng được nhiều bài test chia sẻ; test xuất báo cáo thất bại trong khi đang kiểm tra CSV, không phải khả năng phục hồi.
- WireMock được cấu hình trả `503` cho **mọi URL** thay vì một operation có định danh test.
- Một test sửa cấu hình retry/circuit breaker toàn bộ application context; trạng thái `OPEN` còn nguyên khi test kế tiếp chạy.
- Test làm chậm database chung, khiến các timeout xuất hiện ở chỗ khác và che dấu nguyên nhân thật.
- Consumer đang xử lý sự kiện của test A thì test B xóa queue, group offset hoặc dừng broker.
- Test nhận `500` đúng như kỳ vọng nhưng không thể chứng minh lỗi đến từ fault đã cài hay từ migration, cấu hình sai, bug Java hoặc dữ liệu fixture không hợp lệ.
- Tác vụ nền tiếp tục chạy sau khi test kết thúc và ghi tác dụng phụ vào database của lượt chạy khác.

Vì vậy, một thí nghiệm resilience tốt phải đạt **đồng thời hai điều kiện**:

1. **Blast radius được giới hạn:** chỉ đối tượng, request, kết nối, tài nguyên hoặc vùng dữ liệu được phép mới chịu fault.
2. **Nguyên nhân có thể xác định:** đủ bằng chứng để liên kết fault cụ thể với request, trạng thái service, thời điểm và kết quả nghiệp vụ đã quan sát.

Đây là bài thuộc chương **Lỗi và khả năng phục hồi** trong module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Module hướng đến kiểm thử tích hợp tương tác thật giữa API, service, database, messaging và phụ thuộc ngoài bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để tạo bộ test ổn định trong CI.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định phạm vi gây lỗi ở cấp request, operation, connection, dependency, container và CI run.
2. Chọn điểm tiêm lỗi đủ sát ranh giới muốn kiểm tra, tránh ảnh hưởng ngoài ý muốn.
3. Thiết kế một fault experiment với hypothesis, trigger, duration, owner, stop condition, control path và oracle.
4. Dùng WireMock, Toxiproxy hoặc Testcontainers trong phạm vi test sở hữu để gây lỗi có kiểm soát.
5. Đọc request journal, log, trace, metrics và DB side effect để phân biệt **nguyên nhân gốc** với hậu quả thứ cấp.
6. Xác minh đồng thời đường chịu fault và đường không chịu fault.
7. Ngăn trạng thái lỗi, thread, database row, broker message hoặc circuit breaker rò sang test khác.
8. Kết thúc thí nghiệm và cleanup đúng cả khi assertion thất bại, timeout hoặc process bị hủy.

## 2. Fault injection khác với mô phỏng một giá trị lỗi

**Fault injection** là cố ý tạo một điều kiện thất bại tại ranh giới được chọn, nhằm quan sát phản ứng của hệ thống. Nó có thể là:

- Upstream trả HTTP 503.
- HTTP response mất 800 ms thay vì 30 ms.
- Kết nối giữa service và dependency bị ngắt.
- JDBC connection tới database test không khả dụng.
- Broker tạm thời không nhận message hoặc consumer không thể ack.
- Object storage trả lỗi ghi một object cụ thể.
- Worker cố ý ném exception khi xử lý một job/event mang ID test.

Ngược lại, `when(service.call()).thenThrow(...)` tại unit test chủ yếu mô phỏng lời gọi ở mức method. Nó có giá trị cho logic xử lý ngoại lệ, nhưng không chứng minh được cấu hình HTTP client, pool, socket, Spring AOP, transaction boundary hay broker delivery.

| Cấp phép thử | Cách gây lỗi | Bằng chứng thu được | Giới hạn |
| --- | --- | --- | --- |
| Unit | Mock method ném exception | Logic mapping/error handling | Không đi qua transport |
| Component/Spring slice | Bean stub hoặc test double | Wiring và một phần Spring context | Có thể bỏ qua connection, retry thực tế |
| HTTP integration | WireMock trả status/delay/reset | Request count, headers, client timeout, retry | Không bao phủ mọi kiểu lỗi mạng |
| Network integration | Toxiproxy trên đường đi của client | Connection, latency, packet loss, bandwidth | Fault ảnh hưởng **mọi luồng qua proxy đó** |
| Service/container integration | Tắt dependency container do test sở hữu | Lỗi thực tế khi dependency mất | Blast radius rộng hơn; lifecycle phức tạp |
| End-to-end/chaos có kiểm soát | Fault tại hệ thống nhiều service | Phản ứng tổng thể | Cần ràng buộc vận hành và phạm vi nghiêm ngặt |

**Cấp gây lỗi thấp hơn không tự động tốt hơn.** Nếu mục tiêu là thử controller map một HTTP 503 thành response đúng thì WireMock đủ. Không có lý do tắt PostgreSQL hoặc toàn mạng Docker. Chọn đúng ranh giới giúp phép thử nhanh hơn, ít xung đột hơn và dễ phân tích hơn.

## 3. Mô hình blast radius: phạm vi nào thực sự chịu ảnh hưởng?

Có thể phân loại fault theo phạm vi từ hẹp đến rộng:

| Phạm vi | Ví dụ | Mức ảnh hưởng |
| --- | --- | --- |
| **Một request/event** | WireMock match chính xác path và `X-Test-Run` | Hẹp nhất, dễ cô lập |
| **Một business operation** | Worker ném lỗi chỉ với `jobId` test | Ảnh hưởng một công việc có thể retry |
| **Một client connection** | Proxy riêng cho một client bean | Ảnh hưởng mọi request dùng connection đó |
| **Một logical dependency** | Breaker/proxy riêng của Catalog gateway | Ảnh hưởng các operation chung gateway |
| **Một application instance** | Stop executor, thay config instance test | Tất cả request vào instance đó |
| **Một container/broker/database** | Stop broker hoặc DB test | Mọi client dùng resource đó |
| **Một network/CI namespace** | Tạo toxic trên proxy/network chung | Nhiều service hoặc nhiều test jobs |
| **Một môi trường dùng chung** | Kill service staging hoặc xóa dữ liệu chung | Không phù hợp với test tự động không có kiểm soát đặc biệt |

Nếu mục tiêu là “một request phải bị timeout”, nên bắt đầu từ fault chỉ match request ấy. Nếu mục tiêu là “cả hệ thống chịu được mất broker”, phải sở hữu một broker riêng và chuẩn bị oracle rộng hơn.

### Blast radius gồm ba mặt

1. **Phạm vi tài nguyên:** URL, topic, queue, pool, container, database/schema, tenant hoặc object key.
2. **Phạm vi thời gian:** từ lúc fault được kích hoạt đến khi được gỡ; có thể bao gồm thời gian retry/background task vẫn chạy.
3. **Phạm vi tác dụng phụ:** dữ liệu có thể đã commit, message đã phát, retry đã lên lịch hoặc cache đã thay đổi dù fault đã tắt.

Ví dụ, WireMock chỉ trả 503 trong 200 ms, nhưng request đó có thể tạo retry sau 500 ms. Fault window ngắn **không** đồng nghĩa mọi tác dụng phụ đều chấm dứt ngay.

```mermaid
flowchart TD
    A["Test chọn fault"] --> B["Định danh run / request / resource"]
    B --> C["Tiêm lỗi tại đúng boundary"]
    C --> D["Request mục tiêu chịu lỗi"]
    C --> E["Control request vẫn khỏe"]
    D --> F["Ghi request count, trace, DB, event"]
    E --> F
    F --> G["Gỡ fault và chờ task hoàn tất"]
    G --> H["Xác minh trạng thái sau cleanup"]
```

## 4. Viết hợp đồng thí nghiệm trước khi tạo fault

Một fault experiment cần được mô tả rõ ràng như một ca kiểm thử có thể lặp lại, không phải một loạt lệnh thao tác môi trường.

| Thành phần | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Hypothesis** | Khi có fault, hệ thống phải làm gì? | Catalog 503 khiến API trả 503 mà không tạo enrollment |
| **Injection point** | Fault nằm ở boundary nào? | HTTP GET Catalog từ Enrollment service |
| **Target selector** | Điều gì nhận diện đúng request? | `courseId=test-course-42` + `X-Test-Run=<run-id>` |
| **Fault type** | Tạo lỗi gì? | HTTP 503, không delay |
| **Fault window** | Từ lúc nào đến lúc nào? | Chỉ trong một test method |
| **Owner** | Ai cấp và dọn resource? | Test class sở hữu WireMockServer |
| **Steady-state control** | Đường nào phải vẫn hoạt động? | GET course khác trả 200 |
| **Oracle** | Bằng chứng thành công/thất bại? | HTTP result, WireMock count, DB count, outbox count |
| **Stop condition** | Khi nào ngừng fault? | Sau đủ request hoặc khi test timeout |
| **Cleanup** | Dọn cả khi lỗi ra sao? | Reset stub thuộc test, await worker, stop server sau class |
| **Diagnostic artifacts** | Cần log gì khi fail? | runId, request journal, root exception, job/trace ID |

Ví dụ Given–When–Then:

> Given: Catalog API trả 503 **chỉ** với yêu cầu tìm khóa học `fault-course-<run-id>`, đường tìm `healthy-course-<run-id>` vẫn trả 200.
>
> When: API ghi danh được gọi với khóa học lỗi.
>
> Then: response có lỗi theo hợp đồng, số lần gọi Catalog bằng retry budget; không có enrollment/outbox thành công cho yêu cầu lỗi; một request kiểm soát không bị ảnh hưởng.

Việc đo control path giúp khẳng định fault được khoanh đúng. Nếu cả request khỏe cũng 503, có thể stub match quá rộng hoặc dependency đang hỏng thật.

### Đừng thử chỉ một dấu hiệu

Chỉ assert response `503` rất yếu. API có thể trả 503 vì database không kết nối, vì request thiếu quyền, hoặc vì circuit breaker bị OPEN từ test trước. Phép thử mạnh cần **evidence chain**:

```text
Fault đã được cấu hình và active
  -> request mang đúng runId/jobId đi tới injection point
  -> upstream nhận đúng N requests / lỗi đúng kiểu
  -> application ghi nhận loại lỗi dự kiến
  -> API, DB, outbox, broker phản ứng theo contract
  -> control request vẫn chạy
  -> sau cleanup, dependency trở lại bình thường
```

## 5. Định nghĩa ranh giới trước khi chọn công cụ

Với luồng ghi danh:

```mermaid
flowchart LR
    U["Learner"] --> API["Enrollment API"]
    API --> AUTH["Authorization"]
    API --> CAT["Catalog HTTP client"]
    CAT --> F["Fault boundary: WireMock/Toxiproxy"]
    F --> S["Catalog dependency"]
    API --> DB[("PostgreSQL")]
    DB --> OUT[("Outbox")]
    OUT --> MQ["Kafka/RabbitMQ"]
    MQ --> C["Notification consumer"]
```

Một lỗi 503 do Catalog xuất hiện trước khi ghi DB có tác dụng khác lỗi database timeout sau khi enrollment đã commit. Chọn injection point sao cho nó chứng minh đúng mục tiêu:

- **Kiểm tra mapping của Catalog 503:** stub Catalog response.
- **Kiểm tra retry khi response mất sau server commit:** fault trên đường trả response, đồng thời kiểm tra idempotency server.
- **Kiểm tra không mất outbox:** làm publisher/broker lỗi sau khi DB đã commit.
- **Kiểm tra hành vi khi PostgreSQL gián đoạn:** dùng DB/container riêng hoặc fault tại connection pool/test database, xác minh transaction và phục hồi.
- **Kiểm tra worker retry:** gây lỗi cho một `eventId` ở listener/business boundary, quan sát ack/DLT theo policy.

Không thay thế mọi loại fault bằng `RuntimeException("boom")`. Exception trong Java method không đại diện đầy đủ cho connection reset, deadline, consumer rebalancing hoặc lỗi commit sau khi gửi request.

## 6. Cấp danh tính và tài nguyên riêng cho thí nghiệm

Một fault cần được match chính xác. Mỗi lần chạy test có `runId` riêng; mỗi operation có `jobId` hoặc `eventId`; fixture nằm trong vùng riêng. Tên file hoặc số ID hardcode như `123` làm test dễ “bắt” nhầm dữ liệu cũ.

```java
import java.util.UUID;

String runId = "it-" + UUID.randomUUID();
String faultCourseId = "fault-" + UUID.randomUUID();
String healthyCourseId = "healthy-" + UUID.randomUUID();
String eventId = UUID.randomUUID().toString();
```

Dùng cùng `runId` xuyên qua HTTP header, job metadata và log **nếu hợp đồng cho phép**. Nhưng header gửi từ client không phải bằng chứng xác thực hay phân quyền. Phải xác thực identity và tenant từ nguồn tin cậy; `runId` chỉ là công cụ cô lập và chẩn đoán.

Ví dụ cấu trúc namespace:

```text
ci-run-<id>
  tenant-<test-id>
    enrollment-<uuid>
    outbox-event-<uuid>
    consumer-group-<uuid>
    storage-prefix-<uuid>/
  catalog-stub
    path=/catalog/courses/fault-<uuid>
    header=X-Test-Run: it-<uuid>
```

Đừng để test B reset event journal, xóa schema, queue hoặc đổi proxy của test A. Nếu resource thực sự dùng chung, buộc điều phối tests cùng chủ sở hữu, hoặc cấp resource riêng.

## 7. Kiểm soát fault qua HTTP bằng WireMock

WireMock hữu ích khi muốn trả lỗi/delay/reset **cho một HTTP request có định danh**. Cần:

1. WireMockServer có cổng động, do test sở hữu.
2. Spring HTTP client lấy base URL từ `@DynamicPropertySource`.
3. Request gửi ID phục vụ match và correlation.
4. Stub match chính xác method, URL và header; tránh catch-all.
5. Verify request journal để biết ứng dụng thật có gọi dependency hay không.
6. Cleanup stub/journal sau mỗi test thuộc cùng class; không reset chung nếu test methods chạy song song.
7. Đóng server sau khi context/client không còn dùng, hoặc đóng Spring context trước khi resource biến mất.

### 7.1. Cấu hình HTTP client thật trong Spring

Ví dụ dùng Java 17+, Spring Boot 3.2+ (`RestClient`), Spring TestContext, JUnit Jupiter và phiên bản WireMock có API `WireMockServer`/`WireMockConfiguration`. Nếu dự án dùng WebClient/Feign, vẫn áp dụng cùng ý tưởng nhưng thay client và exception class tương ứng.

```java
package example.resilience;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
public class CatalogClient {
    private final RestClient client;

    public CatalogClient(@Value("${catalog.base-url}") String baseUrl) {
        var requestFactory = new SimpleClientHttpRequestFactory();
        requestFactory.setConnectTimeout(300);
        requestFactory.setReadTimeout(300);

        this.client = RestClient.builder()
                .baseUrl(baseUrl)
                .requestFactory(requestFactory)
                .build();
    }

    public String findTitle(String courseId, String runId) {
        return client.get()
                .uri("/catalog/courses/{id}", courseId)
                .header("X-Test-Run", runId)
                .retrieve()
                .body(String.class);
    }
}
```

Header `X-Test-Run` trong ví dụ phục vụ test. Trong hệ thống production không nên buộc business API phải nhận một test header tùy ý nếu không có contract; có thể dùng ID request/correlation đã hỗ trợ sẵn, hoặc target qua fixture URL/resource riêng. Header chưa được validate không được dùng để quyết định tenant hoặc đặc quyền.

### 7.2. Integration test lỗi hẹp và control path khỏe

```java
package example.resilience;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.junit.jupiter.api.Assertions.*;

import java.util.UUID;

import com.github.tomakehurst.wiremock.WireMockServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.web.client.HttpServerErrorException;

@SpringBootTest(classes = CatalogFaultScopeIT.TestApp.class)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@Execution(ExecutionMode.SAME_THREAD)
class CatalogFaultScopeIT {

    @SpringBootConfiguration
    @EnableAutoConfiguration
    @Import(CatalogClient.class)
    static class TestApp {}

    private static final WireMockServer BACKEND =
            new WireMockServer(options().dynamicPort());

    static {
        BACKEND.start();
    }

    @DynamicPropertySource
    static void props(DynamicPropertyRegistry registry) {
        registry.add("catalog.base-url", BACKEND::baseUrl);
    }

    @Autowired
    CatalogClient catalog;

    @BeforeEach
    void cleanStubsAndRequests() {
        // Chỉ test class này sở hữu BACKEND; methods chạy tuần tự.
        BACKEND.resetAll();
    }

    @AfterAll
    static void stopBackend() {
        BACKEND.stop();
    }

    @Test
    void faultOnlyAffectsTheTargetOperation() {
        String runId = "it-" + UUID.randomUUID();
        String badId = "fault-" + UUID.randomUUID();
        String goodId = "ok-" + UUID.randomUUID();

        String badPath = "/catalog/courses/" + badId;
        String goodPath = "/catalog/courses/" + goodId;

        BACKEND.stubFor(get(urlEqualTo(badPath))
                .withHeader("X-Test-Run", equalTo(runId))
                .willReturn(aResponse().withStatus(503)
                    .withHeader("X-Fault-Case", "catalog-unavailable")));

        BACKEND.stubFor(get(urlEqualTo(goodPath))
                .withHeader("X-Test-Run", equalTo(runId))
                .willReturn(aResponse().withStatus(200)
                    .withBody("Distributed Systems")));

        assertThrows(HttpServerErrorException.ServiceUnavailable.class,
                () -> catalog.findTitle(badId, runId));
        assertEquals("Distributed Systems",
                catalog.findTitle(goodId, runId));

        BACKEND.verify(1, getRequestedFor(urlEqualTo(badPath))
                .withHeader("X-Test-Run", equalTo(runId)));
        BACKEND.verify(1, getRequestedFor(urlEqualTo(goodPath))
                .withHeader("X-Test-Run", equalTo(runId)));
    }
}
```

**Điểm cần nhận ra:** test này không phá mạng toàn container; chỉ một URL + run header gặp `503`. Control path chứng minh client, WireMock và đường kết nối vẫn hoạt động. Hai request được xác nhận qua journal. Nếu muốn kiểm tra retry, gắn policy vào Spring bean riêng, rồi assert đúng `maxAttempts` trong request journal. Không tự suy rằng controller sẽ có status HTTP 503 chỉ vì `CatalogClient` ném exception; cần thêm test API mapping.

Test class sở hữu một server static và `resetAll()` mỗi test; `@Execution(SAME_THREAD)` ngăn *các method trong class* reset state của nhau. Nếu nhiều class share server static từ tiện ích khác thì phải có ownership/synchronization riêng. `@DirtiesContext` tránh tái dùng client/context trỏ tới server đã dừng ở test class sau.

### 7.3. Match không chính xác gây false positive

Ví dụ nguy hiểm:

```java
// CỰC KỲ RỘNG: mọi GET trên WireMock đều trả 503.
BACKEND.stubFor(get(anyUrl())
        .willReturn(aResponse().withStatus(503)));
```

Nếu test khác cùng WireMock đang kiểm tra API ảnh, nội dung khóa học hay profile, nó cũng thấy lỗi. Ngay cả trong một class, response `503` của request mục tiêu không chứng minh cấu hình chính xác nếu stub có thể match nhiều request ngoài phạm vi.

Các biện pháp thiết kế:

- Match chính xác method, URL, body/header cần thiết; dùng priority khi có fallback stub rõ ràng.
- Cấp path/resource ID riêng thay vì match wildcard.
- Assert **target request có xuất hiện** và **control request nhận thành công**.
- Tránh dùng `resetAll` trong lúc có request bất đồng bộ còn chạy.
- Log unmatched requests trong report khi test thất bại; chúng có thể cho thấy code đã gọi URL khác dự kiến.

## 8. Gây delay và timeout: giữ nghĩa của lỗi

Một HTTP 503 khác với việc server không trả response. Với timeout, ta cần biết client đang chờ phase nào, và retry có thể làm tổng thời gian tăng bao nhiêu.

### Delay theo request cụ thể

```java
String slowId = "slow-" + UUID.randomUUID();
String path = "/catalog/courses/" + slowId;

BACKEND.stubFor(get(urlEqualTo(path))
        .withHeader("X-Test-Run", equalTo(runId))
        .willReturn(aResponse()
                .withStatus(200)
                .withFixedDelay(1200)
                .withBody("late result")));

// CatalogClient ở ví dụ trên cấu hình read timeout 300 ms;
// lỗi cụ thể thường được Spring wrap thành ResourceAccessException.
assertThrows(org.springframework.web.client.ResourceAccessException.class,
        () -> catalog.findTitle(slowId, runId));

BACKEND.verify(1, getRequestedFor(urlEqualTo(path))
        .withHeader("X-Test-Run", equalTo(runId)));
```

Đoạn trên là phần thân test dùng fixture `BACKEND` và `catalog`; phải tạo `runId` và reset stubs phù hợp trước khi chạy.

**Không assert thời gian chính xác** “call kết thúc sau 300 ms” trên CI: thời gian thực gồm scheduling, connection setup và GC. Nên tạo độ cách biệt lớn giữa timeout và fixed delay, xác nhận loại lỗi và journal. Nếu cần giới hạn SLA tổng, dùng deadline với biên chấp nhận đã xác định và kiểm tra tổng số attempt.

### Tránh nhầm timeout với cancellation

Một Future hết thời gian chờ không chứng minh work đã dừng. Retry hoặc tác vụ phía server vẫn có thể tiếp tục sau khi client timeout:

```text
T0: Client gửi POST
T1: Server commit DB
T2: Response bị trễ / mất
T3: Client timeout, retry
T4: Server nhận lại cùng yêu cầu
```

Phép thử phải ghi rõ liệu thao tác có idempotency key, unique constraint, outbox/deduplication hay compensation. Kiểm tra **số bản ghi và sự kiện cuối cùng**, không chỉ kiểm tra exception của HTTP client.

## 9. Mạng lỗi: Toxiproxy cũng cần phạm vi riêng

Toxiproxy có thể thêm latency, cắt connection hoặc giới hạn bandwidth giữa ứng dụng và upstream. Điểm khác WireMock: toxic thường ảnh hưởng **mọi connection đi qua một proxy** trong lúc nó active, nên có nguy cơ gây lỗi ngoài mục tiêu.

### Thiết kế topology phù hợp

```mermaid
flowchart LR
    subgraph TestA["Test A"]
        A["App A"] --> PA["Proxy A"]
        PA --> DA["Dependency A"]
    end
    subgraph TestB["Test B"]
        B["App B"] --> PB["Proxy B"]
        PB --> DB["Dependency B"]
    end
```

Nếu cả A và B đi qua **cùng Proxy A**, một toxic làm chậm A cũng tác động B. Dùng instance/proxy riêng theo test hoặc CI shard khi kiểm chứng lỗi mạng; hoặc chạy tuần tự nếu môi trường không cấp được resource riêng.

### Vòng đời của một network fault

1. Khởi tạo dependency/container và proxy do test sở hữu.
2. Cấu hình client/app trỏ **thực sự qua proxy** (cổng từ Testcontainers/`getProxyPort()` hoặc endpoint được cấp).
3. Xác minh đường đi baseline trả kết quả khỏe.
4. Bật toxic trong thời gian và điều kiện giới hạn.
5. Phát request test, thu evidence: proxy state, request ID, exception, số lần gọi.
6. Xóa toxic trong `finally`, không phụ thuộc assertion thành công.
7. Chờ pending work hoàn tất hoặc kết thúc có kiểm soát.
8. Gọi lại một control request qua cùng route để xác minh recovery.

Pseudo-code minh họa:

```java
// Pseudocode: tên method/loại toxic phụ thuộc Testcontainers Toxiproxy
// version; yêu cầu là rollback fault trong finally.
Proxy proxy = createOwnedProxyForThisTest();
assertHealthyThrough(proxy);

try {
    enableLatencyToxic(proxy, 800);  // chỉ proxy thuộc test này
    assertClientTimeoutAndExpectedSideEffects();
} finally {
    removeOwnedToxics(proxy);
}

assertHealthyThrough(proxy);
```

Đây là **pseudocode**, không phải API Java của Testcontainers. Trong triển khai thật, dùng các class/API Toxiproxy phù hợp dependency. Đặc biệt, nếu không kiểm tra endpoint trong client, một test tạo toxic trên proxy nhưng ứng dụng vẫn kết nối thẳng dependency sẽ tạo **false positive**.

Không dùng `docker network disconnect`, cắt mạng máy host hoặc thay firewall runner dùng chung để kiểm tra một request đơn lẻ. Những thao tác đó mở rộng blast radius vượt phạm vi bài test.

## 10. Fault tại database: transaction và phạm vi dữ liệu phải rõ

PostgreSQL phục vụ nhiều test qua một container hoặc schema có thể chịu ảnh hưởng nếu bạn dừng DB để kiểm thử một transaction. Có ít nhất ba cấp fault khác nhau:

| Cấp fault | Ví dụ | Phạm vi |
| --- | --- | --- |
| Business/query | Vi phạm constraint có chủ đích, row conflict | Một transaction/fixture |
| Connection/client | Pool exhausted hoặc proxy DB riêng bị cắt | Những request dùng pool/proxy đó |
| Server/container | PostgreSQL container stop/restart | Tất cả connections vào DB đó |

Lỗi constraint và lỗi mất connection không có cùng semantics. Nếu mục tiêu là kiểm tra rollback của một phương thức ghi enrollment, một duplicate key có chủ đích có thể đủ. Nếu mục tiêu là phản ứng khi DB mất kết nối, cần fault tại tầng connection/server và container **được test sở hữu**.

### Chọn đơn vị tác động hẹp

- Tạo `enrollmentId`, `tenantId` riêng; chỉ tác động row/transaction gắn với ID đó.
- Nếu thử lock timeout, lock **row fixture riêng**, không lock toàn bảng dùng chung.
- Không dùng `DROP DATABASE`, `TRUNCATE` toàn bảng hoặc kill Postgres container dùng chung để giả lập một lỗi query.
- Nếu phải restart DB, cấp PostgreSQLContainer riêng, không reuse với các tests không liên quan.
- Dùng `@DynamicPropertySource`/`@ServiceConnection` để bean Spring nhận đúng endpoint container.
- Nếu Spring context cache cùng DataSource nhưng container đã stop, cần đồng bộ vòng đời context/container, có thể dùng `@DirtiesContext` ở ranh giới phù hợp.

### Rollback không đồng nghĩa mọi tác dụng phụ bị hủy

Một transaction rollback DB không thu hồi HTTP request đã gửi, Kafka message đã publish hoặc file đã ghi. Ví dụ:

```mermaid
sequenceDiagram
    participant API as Enrollment service
    participant DB as PostgreSQL
    participant MQ as Message broker

    API->>DB: INSERT enrollment
    API->>MQ: Publish EnrollmentCreated
    MQ-->>API: Accepted
    DB-->>API: Commit fails
    Note over API,MQ: Broker đã nhận event; DB rollback không thu hồi event
```

Vì vậy fault experiment cần quan sát **cả DB và message**, chọn transactional outbox khi cần bảo đảm phù hợp. Bài integration test phải xác minh commit/rollback bằng connection hoặc transaction độc lập, không chỉ assert entity trong persistence context đang mở.

Với JUnit/Spring Test, nếu method test có `@Transactional` và rollback cuối test, worker chạy thread khác không tự tham gia transaction đó. Test có thể âm thầm bỏ qua đường `AFTER_COMMIT`. Khi kiểm thử outbox hoặc xử lý nền, nên tạo giao dịch ứng dụng thật, đợi commit rồi đọc kết quả từ luồng độc lập.

## 11. Fault trên Kafka/RabbitMQ: cô lập resource và consumer

Messaging có phạm vi lỗi khác HTTP request:

| Loại lỗi | Cách gây lỗi hẹp | Bằng chứng |
| --- | --- | --- |
| Một poison event | Payload/event ID riêng khiến handler reject | Retry count, DLT/DLQ, không chặn events tốt |
| Consumer xử lý chậm | Chặn có điều khiển tại handler cho event test | Lag/backpressure, timeout, ack behavior |
| Lỗi publish một event | Stub/layer publisher phù hợp scope hoặc broker riêng | Outbox state, event ID, retries |
| Broker disconnect | Proxy riêng giữa app và broker | Producer/consumer reconnect, no duplicate |
| Pause một consumer | Listener container riêng do test sở hữu | Poll/ack/rebalance hoặc queue backlog |
| Stop broker | Broker container riêng | Toàn bộ client trong test chịu lỗi, recovery |

### Poison event không được gây đói các event khác

Nếu listener nhận event `eventId=poison-A` và ném exception, test phải đảm bảo việc retry không giữ toàn bộ partition/queue vô hạn. Cần kiểm chứng:

- Event lỗi bị retry đúng số lần/chính sách backoff.
- Sau đó đi DLT/DLQ hoặc trạng thái thất bại theo contract.
- Event tốt cùng luồng có thể tiếp tục xử lý theo thứ tự và policy của broker.
- Không có bản ghi DB thành công giả của event lỗi.
- Event ID của test khác không bị consumer đọc nhầm do group ID/queue dùng chung.
- Sau test, listener/container/consumer group được dừng hoặc trạng thái được reset đúng owner.

**Kafka:** group ID/offset có lifecycle; không dùng `auto.offset.reset=earliest` để nghĩ đã “xóa” offset cũ. Nếu các test chạy song song cùng group/topic, chúng có thể chia partition và vô tình lấy message của nhau. Dùng namespace topic/group riêng hoặc cấu hình cô lập theo test/suite.

**RabbitMQ:** không xóa exchange/queue chung sau một test nếu consumer của test khác còn dùng. Có thể cấp queue riêng cho test và binding riêng với routing key riêng. Một queue có nhiều competing consumers không có nghĩa mỗi consumer nhận mọi message.

### Tình huống test quan trọng

1. Gửi một event lỗi có `eventId` test.
2. Chờ consumer thực sự nhận event qua broker.
3. Chứng minh retry/DLT/ack theo policy.
4. Gửi event tốt với ID khác, xác nhận side effect bình thường.
5. Assert độc lập dữ liệu DB cho cả hai ID.
6. Cleanup đúng topic/group/queue/test container mà test sở hữu.

Không gọi trực tiếp `listener.onMessage(...)` rồi kết luận đã kiểm tra semantics của broker; cách đó bỏ qua serialization, routing, offset/ack và redelivery.

## 12. Fault trên lưu trữ tệp và object storage

Một test export báo cáo có thể dùng local file, NFS hoặc S3-compatible object storage. Các fault phổ biến gồm:

- Không còn quyền ghi vào **thư mục test-owned**.
- Một object key nhận response lỗi từ storage adapter.
- Upload chậm vượt deadline.
- Storage trả lỗi sau khi đã lưu object, khiến retry phát sinh duplicate.
- Cleanup thất bại khi file handle còn mở.
- Object bị xóa giữa lúc consumer đang đọc.

**Không** đổi permission của thư mục hệ thống, xóa bucket chung hoặc làm đầy ổ đĩa runner để kiểm thử một request. Tạo một `@TempDir`/prefix object riêng; nếu cần quota fault, đặt quota ở container/volume mà test sở hữu và chấp nhận giới hạn của môi trường test.

Ví dụ với JUnit `@TempDir`:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class StorageScopeTest {

    @Test
    void faultFixtureLivesOnlyInItsOwnedRoot(@TempDir Path root)
            throws Exception {
        Path operationDir = Files.createTempDirectory(root, "export-");
        Path staging = Files.createTempFile(operationDir, "result-", ".part");

        // Gọi storage service với root/path thuộc test, tạo lỗi cụ thể.
        // Không can thiệp vào java.io.tmpdir hoặc volume của test khác.
        Files.writeString(staging, "fixture");
    }
}
```

Đây là ví dụ cấp phát fixture và ownership, chưa phải kiểm chứng failure behavior. Integration test thực tế phải đi qua storage service/API và assert rằng file/object khác không bị ảnh hưởng; nếu task bất đồng bộ, chờ nó hoàn tất trước khi JUnit cleanup root.

## 13. Ranh giới thời gian: kích hoạt, quan sát, hoàn tác

Đúng đối tượng nhưng sai thời điểm cũng tạo test thiếu tin cậy. Một test có thể tiêm fault **trước** khi client kết nối, hoặc **sau** khi request đã kết thúc mà vẫn tưởng đang đo timeout.

Nên chia thí nghiệm thành các pha:

```mermaid
sequenceDiagram
    participant T as Test
    participant F as Fault controller
    participant A as Application
    participant D as Dependency

    T->>D: Baseline control request
    D-->>T: Healthy
    T->>F: Install fault (scoped)
    F-->>T: Fault active / ready
    T->>A: Send target request (runId)
    A->>D: Dependency call
    D-->>A: Injected error/delay
    A-->>T: Expected result
    T->>F: Remove fault in finally
    T->>A: Control request / recovery probe
    A-->>T: Healthy
```

**Readiness là điều kiện bắt buộc:** fault controller báo “đã gửi lệnh cài đặt” chưa chắc fault đã active trên đường client đang dùng. Hãy có tín hiệu ack hoặc probe đáng tin, tránh dùng sleep cố định.

### Cửa sổ tác dụng phụ dài hơn cửa sổ fault

Gỡ fault không dừng các tác vụ đã được khởi chạy. Retry scheduler, listener container, outbox publisher và background worker có thể tiếp tục làm việc. Cleanup cần:

1. Dừng trigger các request mới.
2. Chờ outstanding operations hoàn tất hoặc hủy có kiểm soát.
3. Gỡ fault.
4. Đợi hệ thống ổn định hoặc reset state theo contract.
5. Thu evidence cuối cùng và xác minh recovery.
6. Dọn fixture, job, queue/topic/prefix, server/container theo owner.

Tùy mục tiêu, có thể gỡ fault trước khi chờ retry để kiểm tra recovery, nhưng thứ tự phải là một phần của test contract. Không để `@AfterEach` xóa DB row lúc worker vẫn đang xử lý cùng row.

## 14. Giữ bằng chứng: stimulus, observation, outcome

Để xác định nguyên nhân, cần đủ ba lớp:

**Stimulus (đã làm gì):** fault type, target, start/end, config, expected exception, runId.

**Observation (thực sự đã xảy ra gì):** request journal, downstream status, retry attempt, breaker state, log/trace span, transaction state, broker delivery.

**Outcome (nghiệp vụ ra sao):** HTTP result, enrollment count, outbox count, projection row, object storage, trạng thái job và khả năng phục hồi.

Ví dụ bảng quan sát:

| Dấu hiệu | Nguồn | Ý nghĩa |
| --- | --- | --- |
| WireMock nhận GET target và trả 503 | Request journal | Fault thực sự xảy ra ở HTTP boundary |
| HTTP client ném `HttpServerErrorException` | App log/exception | Tầng client đã nhận và phân loại 5xx |
| RetryRegistry ghi hai retry | Metrics/event | Policy chạy đủ hai lần retry |
| Breaker OPEN | CircuitBreakerRegistry | State đã đổi theo ngưỡng |
| `POST /enrollments` trả 503 | HTTP API | Hợp đồng lỗi được map ra client |
| DB không có enrollment cho `requestId` | PostgreSQL query độc lập | Không tạo side effect sai |
| Outbox không có event thành công cho ID đó | DB/broker | Không phát tín hiệu thành công giả |
| Healthy request sau khi reset trả 200 | Control probe | Recovery và blast radius phù hợp |

Không dùng một dòng log “timeout” làm bằng chứng đầy đủ. Nó có thể do test harness hết timeout, DB pool quá tải hoặc HTTP client chờ network. Kết hợp journal + exception chain + business oracle mới làm nguyên nhân rõ.

## 15. Correlation ID, trace và log để chẩn đoán

Một ID thống nhất giúp nối các thành phần, nhưng cần phân biệt:

- `testRunId`: định danh lần chạy để cô lập/log.
- `requestId`: một HTTP request.
- `operationId/jobId/eventId`: business operation bền vững, có thể sống qua retry.
- `traceId`: nhận diện distributed trace.
- `spanId`: một bước thực thi trong trace.
- `retryAttempt`: số attempt trong một logical call.

Một request retry có thể tạo nhiều network attempts và spans; **không dùng span ID làm idempotency key**. Với Kafka/RabbitMQ, business event ID ổn định dù message được giao lại.

### Log có cấu trúc

```text
time=... level=INFO  event=fault-installed  runId=it-13
    target=catalog/course-fault-13 fault=http-503
time=... level=WARN  event=dependency-call  runId=it-13
    operationId=enr-13 attempt=1 outcome=http-503 traceId=...
time=... level=WARN  event=retry-scheduled runId=it-13 attempt=2
time=... level=ERROR event=enrollment-rejected runId=it-13
    operationId=enr-13 reason=CATALOG_UNAVAILABLE
time=... level=INFO  event=fault-removed   runId=it-13
```

Các dòng trên minh họa cấu trúc, không phải format bắt buộc. Đừng ghi access token, mật khẩu, toàn body chứa thông tin học viên hoặc stack trace lặp vô hạn chỉ để chẩn đoán. Nếu cần log tenant, tuân theo chính sách bảo mật dữ liệu của tổ chức.

### Trace và quan hệ nhân quả

Một trace hữu ích phải cho thấy:

```mermaid
flowchart TD
    R["HTTP POST /enrollments"] --> C["Catalog client call"]
    C --> A1["HTTP attempt 1: 503"]
    C --> A2["HTTP attempt 2: 503"]
    C --> A3["HTTP attempt 3: 503"]
    R --> F["Error mapping: 503"]
    R --> V["DB query: no enrollment"]
```

Tùy instrumentation, retry attempts có thể là các spans riêng hoặc events trong cùng span. Không hardcode mong đợi “đúng 3 child spans” nếu thư viện không tạo như vậy; nên assert relationships, tags/status và số network attempts từ journal phù hợp.

**MDC chỉ chứa chuỗi traceId** không chứng minh distributed tracing được propagate. Với async/messaging, cần inject/extract context bằng tracer/propagator thực tế và quan sát span parent/link phù hợp.

## 16. Phân biệt lỗi được tiêm với lỗi phát sinh ngẫu nhiên

Hệ thống có thể đang lỗi trước khi ta tiêm fault. Khi test assert đúng exception nhưng thực chất dependency chưa từng nhận request, phép thử có thể tạo **false positive**.

Dùng thiết kế có đối chứng:

1. **Baseline trước fault:** gọi đường khỏe tới cùng dependency, chứng minh kết nối và fixture đúng.
2. **Fault active:** xác minh controller đã cài fault cho đúng selector.
3. **Target request:** assert lỗi dự kiến và journal chứa target.
4. **Concurrent control:** nếu phù hợp, gửi request khác qua cùng dependency mà không khớp selector, assert thành công.
5. **Recovery:** sau khi gỡ fault, gọi lại target/healthy path, xác minh trở về trạng thái bình thường.
6. **Negative checks:** không xuất hiện DB/message/file từ request lỗi ngoài những gì contract cho phép.

Một nguồn lỗi quan trọng là **cấu hình môi trường**: WireMock mới được start nhưng HTTP client đã cache base URL của server cũ, hoặc Toxiproxy có toxic nhưng client kết nối trực tiếp upstream. Baseline/control request và request journal sẽ phát hiện sai lệch này.

### Đừng kết luận từ HTTP status duy nhất

| Test chỉ nhìn thấy | Có thể là | Bằng chứng bổ sung |
| --- | --- | --- |
| API 500 | Catalog 503, DB lỗi, bug null pointer | Catalog journal + root exception |
| API timeout | Upstream chậm, pool cạn, test deadlock | Phase timing, thread dump, downstream journal |
| Circuit OPEN | Đúng ngưỡng hoặc state cũ | State reset + events + count |
| DB không có row | Rollback đúng hoặc service chưa nhận request | API invocation + transaction log |
| Không có Kafka message | Outbox không ghi hoặc consumer đã lấy message | Outbox query + producer ack + consumer probe |
| Worker exception | Fault đã tiêm hoặc fixture sai | Job/event ID + error type + trigger evidence |

## 17. Dọn trạng thái sau fault là một phần của kết quả test

Nếu test làm breaker OPEN, thêm WireMock stub, kích hoạt toxic hoặc khóa row rồi kết thúc mà không cleanup, test kế tiếp có thể thất bại vì residual state.

### Vòng đời gợi ý

| Resource | Ai sở hữu | Cleanup |
| --- | --- | --- |
| WireMockServer per class | Test class | Reset stubs/journal đúng thời điểm; stop sau class |
| Toxiproxy per test | Test method/container | Xóa toxic trong `finally`, stop đúng proxy |
| Circuit breaker | Spring test context hoặc test case | `breaker.reset()` trong phạm vi được test sở hữu |
| Kafka topic/group | Suite/test namespace | Dọn hoặc hủy theo lifecycle; không xóa shared resource |
| RabbitMQ queue/binding | Test resource owner | Delete riêng queue/binding sau consumer ngừng |
| PostgreSQL fixture | Test transaction hoặc unique IDs | Rollback/cleanup đúng committed state |
| Storage path/object | `@TempDir` hoặc test prefix | Đóng streams/workers rồi xóa root/prefix |
| Async worker | Executor/context owner | Chờ/hủy có deadline, shutdown đúng vòng đời |
| Metrics/tracing exporter | Test context | Lọc và xóa records theo test/registry |

**Đừng gọi cleanup rộng để chữa một lỗi hẹp.** Ví dụ, `@DirtiesContext` hữu ích khi context giữ resource đã dừng, nhưng không dọn topic/queue/container state ngoài Spring. `resetAll()` trên WireMock chung có thể phá stub đang phục vụ test khác. Tắt Docker container dùng chung cũng vậy.

### Cleanup khi assertion thất bại

```java
// Ý tưởng khi fault controller có thể tắt theo scope:
var fault = faultController.installFor(runId, target);
try {
    invokeTarget();
    assertExpectedResponse();
    assertExpectedSideEffects();
} finally {
    fault.close();              // rollback fault
    awaitOutstandingWork();     // hoặc thứ tự đã quy định trong contract
    recordDiagnostics(runId);   // nếu cần, không lộ secret
}
```

Đây là pseudocode vì `faultController` do dự án tự cung cấp. Ý chính: đường rollback fault chạy trong `finally` hoặc resource `AutoCloseable` để tránh leak khi assertion throw. Các bước sau `fault.close()` cũng có thể fail; trong code production cần bảo đảm ngoại lệ cleanup không che mất lỗi gốc (ví dụ ghi lỗi phụ/suppressed exception hoặc dùng test extension có cơ chế tổng hợp lỗi).

Nếu CI runner bị kill cứng, `finally`/`@AfterAll` có thể không chạy. Cần môi trường ephemeral, TTL trên namespace, cleanup theo run ID đã kết thúc và resource isolation từ đầu; không phụ thuộc duy nhất vào hook Java.

## 18. Spring TestContext, Testcontainers và chạy song song

Trong Spring, bean singleton và context cache có thể khiến các test chia sẻ HttpClient, CircuitBreakerRegistry, Executor, connection pool hoặc trạng thái retry. Testcontainers cũng có lifecycle riêng, không nhất thiết bằng lifecycle ApplicationContext.

### Tránh hai loại tái sử dụng bất tương thích

- Context cache giữ HTTP client đến server/container đã stop: lớp test sau có `Connection refused` dù không hề tiêm lỗi.
- Container được reuse nhưng topic/queue/DB records còn từ lần trước: test mới nhận event cũ hoặc breaker/consumer đã ở trạng thái lạ.

Các lựa chọn:

1. Tạo container/proxy theo **context hoặc suite** rồi cô lập từng operation bằng ID/prefix.
2. Tạo instance riêng theo test class và dùng `@DirtiesContext` đúng phạm vi để context không giữ endpoint cũ.
3. Với một resource dùng chung thật sự, bật chế độ chạy tuần tự/lock test resource để tránh thao tác reset hoặc kill đồng thời.
4. Nếu cần chạy song song, cấp server/queue/tenant/schema/proxy riêng thay vì reset global state.

Không dùng static mutable global `faultEnabled=true` trong application context dùng chung. Test A bật rồi test B nhìn thấy lỗi; kể cả reset trong `@AfterEach` vẫn có cửa sổ race.

### Testcontainers với proxy

Hãy phân biệt:

- **Port host** mà test JVM dùng để gọi HTTP stub.
- **Port/container network alias** mà application container dùng để gọi dependency.
- **Port proxy** trong Toxiproxy nếu có.
- **Spring dynamic property** được thiết lập khi tạo context.

Đường kết nối thực tế phải khớp với hướng fault. Nếu application chạy trong Docker còn WireMock chạy trên host, `localhost` ở container là chính container đó, không phải host. Dùng hostname/port mà môi trường Testcontainers cung cấp và verify từ cả hai phía.

## 19. Tạo failure oracle cho hệ thống bất đồng bộ

Resilience flow thường kéo dài sau HTTP response: outbox publisher, retry scheduler, email notification, object export và Kafka consumer. Một assertion ngay khi controller trả 202 có thể sai vì job chưa kết thúc.

### Phân biệt các mốc

```text
Request accepted
    -> transaction committed
    -> outbox publisher scheduled
    -> broker accepted message
    -> consumer received message
    -> consumer DB commit
    -> ack/offset committed
    -> downstream side effect visible
```

Mỗi mốc có oracle riêng. `KafkaTemplate.send().get()` chỉ chứng minh producer send outcome, không chứng minh consumer đã commit DB. `RabbitTemplate.convertAndSend()` không chứng minh queue consumer đã xử lý. `Future.get(timeout)` đợi task result, không tự chứng minh tất cả bên ngoài đã commit nếu task spawn công việc khác.

Vì vậy:

- Dùng Awaitility, latch hoặc status API có timeout để chờ trạng thái cuối.
- Query DB bằng connection/transaction độc lập khi phải xác minh commit.
- Xác minh message theo event ID, không dựa vào tổng số message trong topic/queue chung.
- Khi retry, nhận diện **attempt** và **logical event** khác nhau.
- Sau test lỗi, phát event tốt để xác minh consumer vẫn tiến triển.
- Đừng xóa fixture trong khi retry đang chờ backoff.

### Ví dụ assertion bằng Awaitility

```java
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;

await()
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() -> {
        // repository thực tế thuộc application; truy vấn theo run ID riêng
        ExportJob job = exportJobRepository.findByJobId(jobId).orElseThrow();
        assertEquals("FAILED", job.getStatus());
        assertEquals("DEPENDENCY_UNAVAILABLE", job.getFailureReason());
    });
```

`ExportJob` và repository là loại của ứng dụng minh họa. Để tránh false positive, test cần chắc chắn trạng thái `FAILED` bắt nguồn từ fault đã tiêm, dùng log/event/journal theo `jobId` và không chỉ dựa vào một giá trị trong DB.

## 20. Phản ứng thứ cấp: retry, circuit breaker và fallback

Một fault nhỏ có thể gây hiệu ứng dây chuyền:

```mermaid
flowchart LR
    F["Catalog trả 503"] --> R["Retry 3 attempts"]
    R --> CB["Breaker tích lũy failures"]
    CB --> FB["Fallback hoặc fail fast"]
    FB --> H["API response"]
    H --> OP["DB/outbox side effects"]
```

Cần ghi rõ **lỗi nào là nguyên nhân**, **hành vi nào là cơ chế phản ứng**, **biểu hiện nào là hệ quả**:

- Nguyên nhân: Catalog trả 503 cho request `runId=it-13`.
- Phản ứng: client retry theo policy; breaker chuyển OPEN sau ngưỡng.
- Hệ quả: API trả 503 hoặc fallback degraded; không tạo enrollment/outbox thành công.
- Recovery: bỏ fault, breaker cho probe sau thời gian OPEN, request mới hoạt động bình thường.

Nếu breaker đã OPEN trước khi test bắt đầu, Catalog có thể **không nhận request nào**. Do đó test thử fault HTTP cần reset/kiểm tra breaker CLOSED trước khi kích hoạt, hoặc chủ đích kiểm tra fail-fast khi OPEN.

### Thứ tự decorators ảnh hưởng evidence

```text
CircuitBreaker( Retry( HTTP call ) )
  -> breaker có thể tính một logical request sau tất cả attempts

Retry( CircuitBreaker( HTTP call ) )
  -> breaker có thể tính từng attempt, mở sớm hơn
```

Spring Resilience4j AOP có thứ tự aspect theo version/cấu hình. Không suy thứ tự từ việc annotation được viết dòng nào trước. Thu **request count WireMock + RetryRegistry events + CircuitBreakerRegistry events** để chứng minh thực tế. Không cần giữ toàn bộ registry metrics của các test khác; lọc theo instance name/ID và reset đúng ownership.

### Fallback không được che sự cố

Một fallback luôn trả `200 OK` với dữ liệu mặc định có thể che cả fault đã tiêm lẫn lỗi nghiệp vụ thật. Nếu có fallback, test phải assert:

- Response chỉ rõ dữ liệu thay thế, ví dụ `source=CACHE` và `degraded=true`.
- Không fallback cho lỗi authorization/validation khi contract cấm.
- Cache/prefix gắn tenant, không trả dữ liệu của test khác.
- Metrics/log vẫn ghi nhận dependency failure.
- Sau recovery, đường chính được dùng lại.

## 21. Nguyên tắc “fail closed” khi công cụ tiêm lỗi không hoạt động

Một phép thử fault không được báo xanh nếu không chứng minh fault đã active. Ví dụ, test dùng status 503 nhưng WireMock journal không ghi request mục tiêu; có thể API trả 503 vì lý do khác.

Hãy coi **không tiêm được fault** là lỗi setup hoặc kết quả inconclusive cần fail test, không phải “pass”:

- Không tạo được Toxiproxy toxic → fail setup.
- Fault selector không match request nào → fail assertion.
- App không route qua proxy → fail baseline/routing probe.
- Broker chưa ready trước khi tiêm fault → fail precondition.
- Fixture thiếu hoặc tenant sai → fail preflight.
- Circuit breaker đã OPEN trước thí nghiệm HTTP fault → reset hoặc tạo context riêng theo mục tiêu.
- Test mất quyền cleanup resource → fail và báo đúng resource; không bỏ qua để suite trông xanh.

Một lỗi tiêm sai phạm vi cũng phải fail test: nếu control request đồng thời bị 503, blast radius không đạt.

## 22. Quy trình triage khi bài test lỗi thất thường

Khi test pass một mình nhưng fail trong suite:

1. Ghi lại `runId`, test name, worker/shard, Spring context ID và endpoint dependency (đã mask thông tin nhạy cảm).
2. Xác minh fault config được áp dụng cho đúng resource và đúng thời điểm.
3. Kiểm tra request journal/consumer metadata: mục tiêu có thực sự chạm injection point?
4. Kiểm tra các request không liên quan có vô tình chịu fault hay không.
5. Đọc exception chain và HTTP client/broker/DB logs tại thời điểm lỗi.
6. So sánh retry count, breaker state và background tasks còn chạy.
7. Query side effects theo fixture ID độc lập, kiểm tra đã commit hay chưa.
8. Kiểm tra cleanup: toxic còn tồn tại, stub chưa reset, shared schema/queue bị xóa, container đã stop, context cache trỏ stale endpoint.
9. Chạy lại với concurrency giống CI và resource độc lập; tránh thêm `Thread.sleep` như cách che race.
10. Báo cáo một timeline ngắn có **cause → response → side effect → recovery**, kèm evidence cụ thể.

Bảng triệu chứng:

| Triệu chứng | Khả năng thường gặp | Điểm kiểm tra đầu tiên |
| --- | --- | --- |
| Target nhận 503, control cũng 503 | Stub wildcard/proxy chung hoặc dependency thật hỏng | WireMock mapping, proxy ownership |
| API 503 nhưng WireMock không thấy request | Circuit OPEN, lỗi trước client, URL trỏ sai | Circuit state, app logs, dynamic property |
| Timeout dù đã gỡ fault | Background retry vẫn chạy, pool hết connection | Thread pool, pending futures, retry scheduler |
| Test sau nhận 503 “không rõ nguồn” | Stub/toxic còn sót | Per-test cleanup, shared state |
| DB có row dù HTTP lỗi | Server commit trước khi response mất | Transaction timeline, idempotency key |
| Không có message nhưng DB có row | Outbox publisher chưa chạy hoặc broker lỗi | Outbox status, producer callback, consumer |
| Kafka event của test khác xuất hiện | Group/topic/offset dùng chung | eventId, group ID, topic namespace |
| Test pass nếu chạy một mình | Resource collision hoặc ordering dependency | JUnit parallel config, shared context |
| Toxiproxy fault không đổi kết quả | Client không đi qua proxy | Proxy port, routes, packet/journal |
| Fault active quá lâu | Cleanup không chạy khi assertion throw | Finally/AutoCloseable, process lifecycle |
| Trace bị đứt | Context propagation thiếu | traceparent, span parent/link |
| Không thể xác định nguyên nhân | Chỉ assert API status, thiếu evidence | Journal + exception + DB oracle |

## 23. Bài thực hành: cô lập lỗi Catalog trong luồng ghi danh

### Bối cảnh

`Enrollment API` gọi `Catalog API` để xác minh khóa học còn mở đăng ký, rồi ghi dữ liệu vào PostgreSQL và tạo outbox event cho Kafka. Bộ test chạy song song với các bài export/notification trên CI. Nhiệm vụ là kiểm tra khả năng chống lỗi Catalog **chỉ với một yêu cầu**, giữ các thao tác khác khỏe và thu đủ evidence để quy trách nhiệm.

### Các bước thực hiện

1. Dựng Spring Boot integration test với `EnrollmentController`, `EnrollmentService`, database thật qua PostgreSQLContainer nếu cần kiểm chứng commit.
2. Dựng một WireMockServer riêng (dynamic port) đại diện cho Catalog, inject URL qua `@DynamicPropertySource`.
3. Cấp `runId`, `requestId`, `tenantId`, `courseId` và `enrollmentId` riêng cho test.
4. Thiết lập baseline: Catalog với course khỏe trả 200, API hoạt động và DB fixture hợp lệ.
5. Tạo fault stub **chỉ** cho `GET /catalog/courses/<faultCourseId>` + header `X-Test-Run`.
6. Gọi API ghi danh course lỗi; thu HTTP response và exception/trace của request.
7. Assert WireMock thấy đúng attempt count theo retry policy.
8. Query PostgreSQL theo request/enrollment ID và xác minh không có enrollment/outbox “thành công” nếu contract cấm ghi danh khi Catalog lỗi.
9. Gọi đồng thời một request khác với course khỏe và xác minh response + row/outbox đúng, không chịu fault.
10. Reset fault, chờ retry/job tồn đọng và kiểm tra request mới hoạt động.
11. Gây một exception có chủ đích giữa các bước để xác nhận cleanup trong `finally` hoặc JUnit lifecycle hook.
12. Chạy hai test methods hoặc hai CI shards song song; thay đổi cách cấp namespace/registry nếu có xung đột.
13. Nếu kiểm tra mạng thực, dùng Toxiproxy riêng cho Catalog client của test; xác minh client đã đi qua proxy bằng baseline.
14. Lưu tối thiểu fault timeline, journal, error class, trace ID và database assertions vào test report khi thất bại.

### Ma trận Given–When–Then

| Given | When | Then |
| --- | --- | --- |
| Catalog khỏe, test chưa tiêm fault | Gọi course khỏe | 200 và dữ liệu đúng |
| Stub 503 chỉ match faultCourseId/runId | Gọi course lỗi | Lỗi hợp đồng, N attempts, không side effect sai |
| Stub lỗi đang active | Gọi course khỏe | 200; fault không lan rộng |
| Caller retry POST sau response mất | Gửi cùng idempotency key | Không có enrollment/outbox kép |
| Breaker chưa reset và đã OPEN | Bắt đầu experiment HTTP | Preflight fail/reset, không kết luận từ 503 giả |
| Có toxic trên proxy riêng | Gọi qua proxy | Lỗi đúng kiểu; request ngoài proxy khỏe |
| Worker đang retry | Bắt đầu cleanup | Chờ/hủy đúng, không để dữ liệu lẫn sang test kế |
| Fault handler tự ném exception | Test đi vào finally | Fault được gỡ, control probe hồi phục |
| Event lỗi được consumer nhận | Gửi event tốt sau đó | Retry/DLT đúng và event tốt vẫn tiến triển |
| Spring context cache trỏ server đã dừng | Chạy test class sau | Không dùng stale URL; context/resource đồng bộ |

### Câu hỏi tự đánh giá

1. Blast radius có những trục nào ngoài số lượng service bị lỗi?
2. Vì sao WireMock stub `get(anyUrl())` thường là lựa chọn nguy hiểm trong suite song song?
3. Làm sao phân biệt API 503 do Catalog thật sự trả 503 với API 503 do circuit breaker đã OPEN trước test?
4. Tại sao cần control request vẫn khỏe trong khi fault active?
5. Vì sao test timeout cần xác nhận HTTP client có đi qua route bị inject?
6. Gỡ toxic xong có bảo đảm mọi retry/background job đã kết thúc không?
7. Vì sao rollback DB không tự thu hồi message đã gửi?
8. Kafka group ID/topic dùng chung tạo interference như thế nào?
9. `@DirtiesContext` giải quyết vấn đề gì và không giải quyết loại state ngoài Spring nào?
10. Một test chỉ assert exception có thể xanh giả vì những nguyên nhân nào?
11. Nếu server commit POST rồi response mất, phải kiểm tra gì trước khi retry?
12. Vì sao cần `eventId` ổn định thay vì dùng `traceId` làm khóa chống trùng?
13. Cần thu thập ba lớp evidence nào để truy nguyên nhân?
14. Khi CI bị kill cứng, phương án nào ngăn resource fault tồn tại mãi?
15. Trong trường hợp nào thực sự cần stop toàn bộ broker container để test, và owner nào được phép làm vậy?

## 24. Checklist kiểm tra trước khi merge test

- [ ] Fault có hypothesis, boundary, selector, owner, duration và stop condition rõ.
- [ ] Mọi resource bị thao tác thuộc test/suite được phép sở hữu.
- [ ] Không tiêm lỗi vào service/staging/broker/database dùng chung ngoài scope đã thống nhất.
- [ ] Có run ID, business ID, event ID và fixture cô lập.
- [ ] Có baseline khỏe trước fault và control request trong lúc fault active.
- [ ] Fault được cài thành công; test fail nếu selector không match.
- [ ] App thực sự dùng endpoint/proxy đang bị tiêm lỗi.
- [ ] HTTP stub match chính xác method, path và điều kiện cần thiết.
- [ ] Không dùng cấu hình wildcard hoặc kill resource chung nếu mục tiêu chỉ một request.
- [ ] Retry, breaker, timeout và fallback được quan sát ở tầng policy và HTTP journal.
- [ ] Kiểm tra root exception, request count và business result, không chỉ HTTP status.
- [ ] Query DB/outbox/broker sau commit theo ID riêng, có timeout hữu hạn.
- [ ] Kiểm tra impact trên request tốt khác và khả năng phục hồi sau cleanup.
- [ ] Toxic, stub, breaker state và consumer có lifecycle reset/gỡ rõ.
- [ ] Cleanup chạy khi assertion/exception thất bại và không che lỗi gốc.
- [ ] Spring TestContext cache phù hợp lifecycle container, server và connection.
- [ ] Nếu chạy song song, không reset/stop resource của test khác.
- [ ] Trace/log/metrics có correlation rõ, không lộ token hay dữ liệu người học.
- [ ] Test không dựa vào sleep cố định hoặc timing tuyệt đối sát ngưỡng CI.
- [ ] Có giới hạn TTL/teardown cho tài nguyên nếu process bị kill.
- [ ] Report đủ thông tin phân biệt **fault đã tiêm** và **lỗi hệ thống có sẵn**.

## 25. Tổng kết

Gây lỗi có chủ đích chỉ tạo ra bằng chứng đáng tin khi **fault được khoanh vào đúng ranh giới cần kiểm thử** và hệ thống có đủ dấu vết để chứng minh nguyên nhân. Một HTTP 503, timeout hay broker disconnect là *kích thích* của thí nghiệm; số attempt, state của breaker, response, DB commit và message delivery mới cho biết hệ thống phản ứng ra sao. Control path khỏe và recovery probe giúp phát hiện lỗi tiêm quá rộng hoặc trạng thái còn sót.

Trong integration test dùng JUnit, Spring TestContext, Testcontainers, database, messaging và phụ thuộc ngoài, hãy cấp namespace riêng, chọn fault gần hành vi cần kiểm chứng, chờ trạng thái bất đồng bộ đúng mốc, thu evidence theo request/job/event ID và cleanup theo owner ngay cả khi test thất bại. Khi đó lỗi xảy ra trong CI sẽ có **phạm vi được kiểm soát, nguyên nhân có thể giải thích và kết quả nghiệp vụ kiểm chứng được**, thay vì tạo thêm sự cố ngẫu nhiên cho những bài test khác.
