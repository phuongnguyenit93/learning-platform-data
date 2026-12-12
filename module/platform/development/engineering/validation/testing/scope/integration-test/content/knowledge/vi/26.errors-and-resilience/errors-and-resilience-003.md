# Kiểm tra timeout, retry, circuit breaker và fallback

## 1. Vì sao một integration test cần mô phỏng lỗi có chủ đích?

Một học viên bấm **Ghi danh** trên nền tảng học tập. API ghi thông tin ghi danh vào PostgreSQL, gọi dịch vụ danh mục khóa học để lấy trạng thái đăng ký, sau đó phát sự kiện cho dịch vụ thông báo. Trong môi trường thật, dịch vụ danh mục có thể chậm, trả HTTP 503, từ chối kết nối hoặc ngắt kết nối giữa chừng. Một kiểm thử chỉ đi qua luồng thành công sẽ không phát hiện các lỗi như:

- API treo vì HTTP client không có thời hạn chờ thích hợp.
- Một request thất bại tạm thời được retry quá nhiều lần, khiến hệ thống phụ thuộc càng quá tải.
- Gửi lại lệnh ghi danh tạo hai bản ghi hoặc phát hai thông báo.
- Circuit breaker mở nhưng service vẫn tiếp tục gọi dependency do annotation không đi qua Spring proxy.
- Fallback trả dữ liệu mặc định trông giống dữ liệu thật, che lỗi và dẫn đến quyết định nghiệp vụ sai.
- Test gọi trực tiếp method đã mock, bỏ qua HTTP transport, cấu hình timeout, Spring AOP, transaction và trạng thái circuit breaker thực tế.
- Bộ test xanh khi chạy lẻ nhưng không ổn định trong CI vì state của breaker, stub, fixture và thread pool bị dùng chung.

Bài này nằm trong chương **Lỗi và khả năng phục hồi** của module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Module hướng dẫn thiết kế **kiểm thử tích hợp giữa API, service, database, messaging và phụ thuộc bên ngoài** bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu, hướng tới bộ test ổn định trong CI.

Trọng tâm không chỉ là xác nhận rằng phương thức có annotation `@Retry` hay `@CircuitBreaker`, mà là chứng minh **hệ thống thực thi đúng hợp đồng khi dependency gặp lỗi**: thời điểm dừng chờ, số lượt gọi, trạng thái breaker, kết quả trả cho client, tính nhất quán dữ liệu và tác dụng phụ.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt timeout kết nối, timeout đọc, timeout của toàn lời gọi và deadline nghiệp vụ.
2. Xác định trường hợp nào retry được; ước lượng tổng thời gian, backoff và khả năng gây tải.
3. Kiểm tra trạng thái CLOSED → OPEN → HALF_OPEN của circuit breaker.
4. Thiết kế fallback có giới hạn, giữ được tín hiệu degraded và không che lỗi bảo mật/nghiệp vụ.
5. Xây dựng integration test qua HTTP giả lập có điều khiển bằng WireMock, Spring Boot, JUnit và Resilience4j.
6. Quan sát số request thật, kết quả HTTP, dữ liệu DB và message được phát.
7. Tạo các trường hợp thất bại khó: partial success, retry sau commit, concurrency, breaker dùng chung và dependency phục hồi.
8. Cô lập thời gian, cấu hình, trạng thái breaker và fixture để test ổn định trong CI.

## 2. Bốn cơ chế giải quyết bốn loại vấn đề khác nhau

| Cơ chế | Câu hỏi nó giải quyết | Đầu ra quan sát được | Sai lầm thường gặp |
| --- | --- | --- | --- |
| **Timeout** | Chờ dependency tối đa bao lâu? | Thao tác kết thúc hoặc trả lỗi đúng hạn | Chỉ đặt timeout trên Future mà không giới hạn socket/I/O |
| **Retry** | Lỗi nào có thể thử lại và thử tối đa mấy lần? | Số attempt, backoff, kết quả hoặc lỗi cuối | Retry mọi exception, kể cả lỗi validation hoặc thao tác không idempotent |
| **Circuit breaker** | Dependency đang lỗi liên tục, có nên tạm ngừng gọi? | State CLOSED, OPEN, HALF_OPEN và call bị chặn | Dùng một breaker cho các dependency khác nhau hoặc để state rò giữa test |
| **Fallback** | Khi đường chính không dùng được, có kết quả thay thế nào an toàn? | Dữ liệu cache có nhãn degraded, lỗi có kiểm soát, hoặc phản hồi khác đã định nghĩa | Trả dữ liệu giả như dữ liệu chính xác rồi làm sai nghiệp vụ |

Các cơ chế có thể kết hợp, nhưng **thứ tự bao ngoài/bao trong ảnh hưởng kết quả**. Ví dụ, breaker ở ngoài retry có thể chỉ ghi nhận một lời gọi logic thất bại sau ba attempt; breaker ở trong retry có thể ghi nhận từng attempt. Vì thế test cần xác định *một cuộc gọi là gì* theo cấu hình aspect/decorator đang dùng và assert số invocation thực tế.

```mermaid
flowchart TD
    A["Enrollment API"] --> B["Resilience policy"]
    B --> C{"Circuit cho phép gọi?"}
    C -->|Không: OPEN| G["Fallback hoặc lỗi có kiểm soát"]
    C -->|Có| D["HTTP client có timeout"]
    D --> E{"Dependency trả kết quả?"}
    E -->|Đúng| F["Xử lý kết quả"]
    E -->|Lỗi có thể retry| R{"Còn attempt và deadline?"}
    E -->|Lỗi không retry| G
    R -->|Có| D
    R -->|Không| G
```

Sơ đồ chỉ mô tả dòng quyết định nghiệp vụ. Trên ứng dụng thật, retry và circuit breaker có thể là các lớp bọc với thứ tự khác; cần kiểm tra bằng integration test, không suy từ tên annotation.

## 3. Xác định contract trước khi viết test

Với mỗi dependency, ghi rõ:

| Quyết định | Ví dụ cho dịch vụ danh mục khóa học |
| --- | --- |
| Operation | `GET /catalog/courses/{id}/title` |
| Loại operation | Read-only, có thể retry |
| Timeout kết nối | 200 ms trong môi trường test |
| Timeout đọc | 200 ms trong môi trường test |
| Lỗi retry | Network I/O timeout, HTTP 502/503/504 theo policy |
| Lỗi không retry | 400, 401, 403, 404; lỗi schema hoặc dữ liệu không hợp lệ |
| Retry budget | Tối đa 3 attempt **bao gồm lần đầu** |
| Backoff | 50 ms cho test; production có thể exponential + jitter |
| Breaker | Mở nếu failure rate đạt ngưỡng sau tối thiểu N calls |
| Fallback | Trả giá trị cache *có nhãn stale*, hoặc trả 503; không tự suy diễn trạng thái khóa học |
| Side effect | GET không tạo enrollment/notification |
| Quan sát | HTTP status, số lần gọi WireMock, trạng thái breaker, audit/metrics, DB |

Không nên bắt đầu bằng “test retry ba lần” khi chưa xác định **lỗi nào retry**. Một exception 404 có thể biểu thị khóa học không tồn tại, và thử lại chỉ thêm tải. Tương tự, một HTTP 500 từ thao tác POST có thể xảy ra **sau khi server đã commit**, nên retry ngay có nguy cơ lặp side effect.

Trong phép thử, tách ba cấp quan sát:

1. **Policy:** số attempts, event retry, breaker state, lý do fallback.
2. **Boundary:** HTTP request thực tế đến stub, thời gian chờ, headers/correlation ID, transaction và message.
3. **Business oracle:** response trả cho client, bản ghi database, số lượng sự kiện/notification và tính idempotent.

## 4. Timeout: phải biết mình đang giới hạn lớp nào

Một thao tác HTTP có nhiều khoảng chờ:

- **Connect timeout:** giới hạn chờ tạo kết nối TCP/TLS (tùy client).
- **Read/response timeout:** giới hạn chờ dữ liệu hoặc phản hồi; chi tiết phụ thuộc HTTP client.
- **Connection-pool acquisition timeout:** chờ lấy kết nối từ pool.
- **Call timeout / overall deadline:** giới hạn toàn bộ operation, có thể bao gồm retry và backoff.
- **Server-side timeout:** server tự hủy hoặc trả lỗi vì xử lý quá lâu.
- **Business deadline:** sau một thời hạn nhất định, nghiệp vụ phải kết luận `FAILED` hoặc `PENDING`, kể cả khi công việc nền vẫn đang chạy.

**Phân biệt quan trọng:** đặt `future.get(250, MILLISECONDS)` chỉ giới hạn lúc thread chờ `Future`. Nó **không bảo đảm** HTTP socket hoặc tác vụ nền đã dừng. Nếu downstream tiếp tục xử lý, nó có thể vẫn ghi DB hoặc phát message sau khi caller trả timeout.

### Tính thời gian retry

Giả sử tối đa 3 attempt, mỗi attempt có read timeout 200 ms, backoff 50 ms giữa các attempt. Bỏ qua connect/DNS, scheduling và các độ trễ khác:

```text
Tối đa xấp xỉ = 3 × 200 ms + 2 × 50 ms = 700 ms
```

Thời gian thực có thể dài hơn vì connect timeout, giải mã, pool, xử lý ứng dụng và jitter. Nếu SLA của API là 500 ms, tổ hợp policy trên có thể vượt SLA. Cần **deadline của toàn lời gọi** và phân bổ ngân sách cho từng attempt. Một `TimeLimiter` hoặc timeout bên ngoài không tự ngắt mọi I/O đang diễn ra; nên kết hợp timeout cấp transport và cancellation có kiểm chứng.

### Case timeout nên test

| Tình huống | Fault injection | Điều cần xác minh |
| --- | --- | --- |
| Không kết nối được | Cổng đóng, proxy từ chối kết nối | Có giới hạn kết nối và lỗi được map đúng |
| Kết nối được nhưng phản hồi chậm | Stub delay dài hơn read timeout | Client dừng đợi, retry nếu policy cho phép |
| Header nhanh, body chậm | Stub/proxy làm chậm body/stream | Read timeout hoạt động ở phase cần bảo vệ |
| Retry nhiều attempt | 2 lần chậm rồi lần 3 thành công | Tổng thời gian và số request hợp đồng |
| Hết overall deadline | Một số attempts chậm vượt ngân sách | Không khởi tạo retry mới sau deadline |
| Caller đã timeout | Server xử lý xong muộn | Không giả định cancellation đã rollback side effect |

Với kiểm thử thời gian, ưu tiên **oracle về exception, trạng thái, số lần gọi và deadline có biên dư**. Đừng assert chính xác “200 ms” trên CI vì thread scheduling và tải máy biến động.

## 5. Retry: phân loại lỗi và kiểm soát tác dụng phụ

Resilience retry hữu ích cho lỗi **tạm thời** như 503 hoặc socket timeout. Nhưng retry không sửa được dữ liệu sai hay cấu hình sai.

### Bảng quyết định retry

| Kết quả dependency | Retry mặc định? | Ghi chú |
| --- | --- | --- |
| HTTP 503 / 502 / 504 | Có thể | Tối đa theo ngân sách; tôn trọng `Retry-After` nếu policy hỗ trợ |
| Read/connect timeout | Có thể | Không biết server đã xử lý hay chưa |
| HTTP 429 | Tùy policy | Backoff theo tín hiệu hạn mức; không tạo retry storm |
| HTTP 400/422 | Không | Cần sửa request |
| HTTP 401/403 | Không | Vấn đề xác thực hoặc phân quyền |
| HTTP 404 | Thường không | Ngoại lệ nếu contract nói dữ liệu eventual consistency |
| Deserialization/schema mismatch | Không | Thử lại payload giống cũ thường không giúp |
| Business conflict 409 | Tùy contract | Có thể điều phối idempotency thay vì retry mù |
| Ghi DB đã commit nhưng response bị mất | Chỉ an toàn nếu có dedup/idempotency | “Timeout” không chứng minh server chưa thành công |

**Số attempt** thường bao gồm lần gọi đầu: `maxAttempts=3` nghĩa là tối đa ba request tổng cộng, không phải ba lần retry sau lần đầu. Cấu hình cụ thể cần được xác minh theo thư viện và version.

### Idempotency cho thao tác ghi

Một integration test có thể đưa cùng `Idempotency-Key` cho hai lần gọi POST, khiến server xử lý duplicate theo policy. Ví dụ:

```text
POST /enrollments
Idempotency-Key: enroll-unique-test-17
Body: { "studentId": "s-17", "courseId": "c-42" }

Server đã commit enrollment nhưng response bị timeout.
Client retry với cùng idempotency key.
Server trả về kết quả đã xử lý / trạng thái tương đương,
không tạo enrollment hoặc message thứ hai.
```

Một khóa idempotency cần gắn đúng operation, có phạm vi (tenant/user), TTL và cơ chế lưu kết quả ổn định. Chỉ thêm UUID mới mỗi lần retry **không** tạo idempotency; nó có thể khiến server coi mỗi attempt là một yêu cầu khác.

### Backoff và jitter

Retry ngay lập tức từ hàng nghìn clients có thể tăng tải vào service đang lỗi. Các chiến lược phổ biến:

- Fixed delay: đơn giản cho test kiểm chứng số lần gọi.
- Exponential backoff: lần sau chờ lâu hơn.
- Jitter: thêm ngẫu nhiên để tránh nhiều client đồng bộ.
- Retry budget: giới hạn số attempt hoặc tổng thời gian, tính cả connect/read timeout.
- Respect `Retry-After`: cần client/policy có khả năng đọc header; không mặc định thư viện tự áp dụng.

Trong CI, ưu tiên backoff ngắn, cấu hình riêng qua test properties và kiểm tra số lần gọi thay vì timing tuyệt đối. Nếu test cần kiểm chứng jitter, nên dùng nguồn ngẫu nhiên hoặc scheduler kiểm soát được.

## 6. Circuit breaker: kiểm tra state machine, không chỉ exception

Circuit breaker thường có các trạng thái cơ bản:

- **CLOSED:** cho phép call đi qua, thu thập kết quả vào cửa sổ thống kê.
- **OPEN:** chặn call mới, trả lỗi từ chối như `CallNotPermittedException`; không gọi dependency.
- **HALF_OPEN:** sau thời gian chờ theo policy, cho một số call thăm dò để đánh giá phục hồi.
- Một số thư viện còn có các trạng thái đặc biệt như `DISABLED` hoặc `FORCED_OPEN`, tùy cấu hình.

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Đủ số call và failure/slow rate vượt ngưỡng
    OPEN --> HALF_OPEN: Hết thời gian chờ, có lời gọi thử
    HALF_OPEN --> CLOSED: Calls thăm dò đạt điều kiện phục hồi
    HALF_OPEN --> OPEN: Calls thăm dò thất bại
```

Điều kiện mở thường phụ thuộc **minimumNumberOfCalls**, **slidingWindowSize**, loại cửa sổ và **failureRateThreshold**. Ví dụ cửa sổ 2 calls, tối thiểu 2 calls, ngưỡng 50%: sau 2 lần thất bại, breaker mở. Sau đó lần thứ 3 không được gửi tới upstream.

**Các trường hợp cần hiểu rõ:**

- Có thể cấu hình cách tính lỗi 4xx, validation exception và slow calls khác nhau.
- Breaker hoạt động trên **instance được đặt tên**; nhiều bean/method cùng tên có thể chia sẻ state trong một application context.
- Nếu retry bọc breaker hoặc ngược lại, số call tính vào cửa sổ không nhất thiết bằng số HTTP attempts.
- Khi OPEN, fallback có thể được gọi mà upstream **không nhận request nào**.
- Chuyển HALF_OPEN có thể phụ thuộc thời điểm xuất hiện call thử hoặc cấu hình tự động chuyển trạng thái. Không nên chờ bằng `Thread.sleep` vô điều kiện.
- Nếu breaker giữ state từ test trước, test sau có thể lỗi ở lần gọi đầu tiên; cần reset qua registry hoặc cô lập context.

### Ma trận kiểm tra breaker

| Test | Given | When | Then |
| --- | --- | --- | --- |
| Closed | Breaker mới/reset | Upstream 200 | Request đến upstream; state CLOSED |
| Failure accumulation | Upstream 503 | Đủ số lần lỗi | State OPEN theo ngưỡng |
| Fail fast | State OPEN | Gọi tiếp | `CallNotPermittedException` hoặc fallback; **không thêm HTTP request** |
| Recovery | OPEN đã hết thời gian chờ | Call thử thành công | HALF_OPEN rồi CLOSED nếu đủ mẫu |
| Reopen | HALF_OPEN | Call thử thất bại | Quay OPEN |
| Ignored exception | Cấu hình bỏ qua 404 | Upstream 404 | Failure rate không tính 404 theo policy |
| Concurrency | Nhiều requests song song | Trạng thái đổi giữa chừng | Không vượt semantics cho phép; side effects đúng |
| Isolation | Hai test cùng registry | Test sau khởi động | Không kế thừa state ngoài mong muốn |

## 7. Fallback: phương án thay thế phải được quy định bằng contract

Không phải lỗi nào cũng có fallback an toàn. Ví dụ:

- Xem tên khóa học: có thể hiển thị tên cache với cờ `stale=true`.
- Xem danh sách đề xuất: có thể trả danh sách rỗng kèm trạng thái degraded nếu UI chấp nhận.
- Ghi danh, thanh toán, cấp chứng chỉ: không được báo thành công giả nếu giao dịch chính thất bại.
- Kiểm tra phân quyền: **không** fallback thành “cho phép” khi dependency xác thực bị lỗi.

Một response thể hiện rõ nguồn dữ liệu:

```json
{
  "courseId": "c-42",
  "title": "Tên gần nhất trong cache",
  "source": "CACHE",
  "degraded": true
}
```

Nếu không có cache đáng tin cậy, lỗi có kiểm soát như 503 có thể chính xác hơn một title giả. Ngoài dữ liệu trả về, fallback cần ghi metric/log có giới hạn và correlation ID để vận hành nhận biết dịch vụ đang suy giảm.

### Những gì test phải xác nhận

1. Fallback **chỉ** chạy với exception hoặc trạng thái breaker được hợp đồng cho phép.
2. Không tạo side effect không liên quan hoặc vượt tenant/user scope.
3. Kết quả phân biệt cache và dữ liệu thực; nếu trả HTTP thì status/header/body đúng.
4. Lỗi 400/401/403/404 không bị tự động biến thành “thành công” trừ khi product contract nói rõ.
5. Khi upstream phục hồi, hệ thống quay về đường chính; không tiếp tục trả cache vô hạn.
6. Khi fallback cũng thất bại, ứng dụng có đường xử lý lỗi rõ và không che stack trace gốc khỏi observability.

**Không nên** viết một method fallback bắt mọi `Throwable` rồi trả giá trị rỗng như một kết quả hợp lệ; lỗi lập trình, authorization và lỗi hạ tầng có semantics khác nhau.

## 8. Công cụ: thực thi policy thật và điều khiển dependency

Kiểm thử cần cân bằng độ chân thực và độ ổn định:

| Công cụ / ranh giới | Kiểm chứng được | Giới hạn |
| --- | --- | --- |
| **JUnit 5 + SpringBootTest** | Bean wiring, AOP, config, controller/service/DB | Khởi tạo context tốn thời gian |
| **WireMock** | HTTP 200/4xx/5xx, delay, thứ tự response, request count, headers | Không thay thế hoàn toàn mạng thật |
| **Resilience4j** | Retry/CircuitBreaker/TimeLimiter/Bulkhead/fallback state | Annotation cần dependency/AOP và invocation qua proxy |
| **Testcontainers** | PostgreSQL, Kafka/RabbitMQ, phụ thuộc dạng container | Startup và Docker readiness cần kiểm soát |
| **Toxiproxy** | Latency, cắt kết nối, mất băng thông giữa ứng dụng và upstream | Phải route client qua proxy và quản lý toxic |
| **Awaitility / Future timeout** | Đồng bộ test với kết quả async có deadline | Timeout của test không thay client timeout |
| **Metric/tracing exporter test** | Tỷ lệ lỗi, attempt, breaker event, correlation ID | Cần cô lập registry/exporter và lọc theo test |

Với HTTP dependency, **WireMockServer chạy trên cổng động** thường đủ cho retry, status code và read timeout. Với lỗi mạng cấp transport, có thể thêm Toxiproxy/Testcontainers. Với DB rollback, message retry hoặc job bất đồng bộ, dùng container thật tại ranh giới tương ứng.

Không cần khởi tạo toàn bộ production infrastructure cho mỗi test. Chọn ranh giới phù hợp với hành vi muốn kiểm chứng; nêu rõ những phần đã giả lập.

## 9. Ví dụ xuyên suốt với Spring Boot, Resilience4j và WireMock

Các ví dụ sau minh họa một dịch vụ danh mục bên ngoài. Giả định ứng dụng dùng **Java 17+, Spring Boot 3.x, Spring Framework 6.x, JUnit Jupiter, Spring AOP, Resilience4j Spring Boot integration và WireMock** phù hợp version. Tên dependency và API có thể thay đổi giữa major versions; cần ghép đúng phiên bản trong dự án. Trình bày các lớp theo cùng package ứng dụng để Spring component scan tìm thấy.

### 9.1. Spring RestClient thực sự gọi HTTP

```java
package example.integration;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
public class CatalogHttpClient {

    private final RestClient restClient;

    public CatalogHttpClient(
            @Value("${app.catalog.base-url}") String baseUrl) {

        var requestFactory = new SimpleClientHttpRequestFactory();
        requestFactory.setConnectTimeout(200);
        requestFactory.setReadTimeout(200);

        this.restClient = RestClient.builder()
                .baseUrl(baseUrl)
                .requestFactory(requestFactory)
                .build();
    }

    public String fetchTitle(String courseId) {
        return restClient.get()
                .uri("/catalog/courses/{id}/title", courseId)
                .retrieve()
                .body(String.class);
    }
}
```

Khi WireMock trả 503, `retrieve()` có thể ném `HttpServerErrorException`. Khi phản hồi HTTP bị trì hoãn quá read timeout, lỗi thường được Spring ánh xạ thành `ResourceAccessException` với nguyên nhân I/O. Mỗi method test cần kiểm tra exception thực tế trong phiên bản client đang dùng.

Giá trị 200 ms chỉ phục vụ kiểm thử ví dụ. Production phải chọn timeout dựa trên SLO, đặc tính dependency và ngân sách toàn request. Test nên sử dụng endpoint/cổng động do WireMock cung cấp.

### 9.2. Hai chính sách riêng giúp test dễ định vị

```java
package example.integration;

import io.github.resilience4j.circuitbreaker.annotation.CircuitBreaker;
import io.github.resilience4j.retry.annotation.Retry;
import org.springframework.stereotype.Service;
import org.springframework.web.client.HttpServerErrorException;
import org.springframework.web.client.ResourceAccessException;
import io.github.resilience4j.circuitbreaker.CallNotPermittedException;

@Service
public class CatalogGateway {

    private final CatalogHttpClient http;

    public CatalogGateway(CatalogHttpClient http) {
        this.http = http;
    }

    // Đường cơ sở: dùng riêng để kiểm tra timeout của transport.
    public String rawTitle(String courseId) {
        return http.fetchTitle(courseId);
    }

    @Retry(name = "catalogRetry")
    public String titleWithRetry(String courseId) {
        return http.fetchTitle(courseId);
    }

    @CircuitBreaker(name = "catalogBreaker")
    public String titleWithBreaker(String courseId) {
        return http.fetchTitle(courseId);
    }

    @CircuitBreaker(name = "catalogBreaker", fallbackMethod = "cachedFallback")
    public CourseTitleView titleWithFallback(String courseId) {
        return new CourseTitleView(
                courseId, http.fetchTitle(courseId), "REMOTE", false);
    }

    // Hợp đồng minh họa: chỉ degrade khi lỗi dependency/breaker.
    public CourseTitleView cachedFallback(
            String courseId, RuntimeException failure) {

        if (!(failure instanceof HttpServerErrorException
                || failure instanceof ResourceAccessException
                || failure instanceof CallNotPermittedException)) {
            throw failure;
        }

        // Trong ứng dụng thật, thay bằng cache theo tenant có TTL.
        return new CourseTitleView(
                courseId, "Tên gần nhất trong cache", "CACHE", true);
    }
}
```

```java
package example.integration;

public record CourseTitleView(
        String courseId,
        String title,
        String source,
        boolean degraded) {}
```

Trong ví dụ, mỗi method làm rõ **một policy**. Khi kết hợp policy vào production, phải kiểm tra thứ tự aspects/annotations và fallback signature. Method có annotation phải được gọi qua **Spring proxy được inject**, không được gọi qua `this.titleWithRetry(...)` trong cùng bean nếu ứng dụng dùng proxy AOP thông thường.

Fallback minh họa không thực sự đọc cache; khi triển khai thật phải có repository/cache được xác minh, version và TTL. Nếu không có dữ liệu fallback hợp lệ thì trả lỗi thay vì bịa title.

### 9.3. Cấu hình test policy bằng YAML

```yaml
# Ví dụ cấu hình dành cho test profile, không áp dụng trực tiếp cho production
resilience4j:
  retry:
    instances:
      catalogRetry:
        maxAttempts: 3
        waitDuration: 50ms
        retryExceptions:
          - org.springframework.web.client.HttpServerErrorException
          - org.springframework.web.client.ResourceAccessException

  circuitbreaker:
    instances:
      catalogBreaker:
        slidingWindowType: COUNT_BASED
        slidingWindowSize: 2
        minimumNumberOfCalls: 2
        failureRateThreshold: 50
        waitDurationInOpenState: 30s
        permittedNumberOfCallsInHalfOpenState: 1
```

**Về 5xx:** cấu hình trên minh họa loại `HttpServerErrorException` do RestClient ném cho lỗi 5xx. Nếu client dùng exception type riêng, hãy cập nhật `retryExceptions` hoặc predicate; tuyệt đối không mặc định mọi exception từ mọi client cùng một kiểu. Muốn retry HTTP 429/503 chọn lọc hay tôn trọng `Retry-After`, cần policy được thiết kế và test riêng.

Spring AOP starter/integration phải hiện diện để annotation thực sự hoạt động. Có thể kiểm chứng dễ nhất bằng test số HTTP requests: nếu ghi `maxAttempts: 3` nhưng chỉ thấy một request cho 503, hãy kiểm tra proxy, config và exception classification.

## 10. Integration test retry qua HTTP thật của WireMock

Ví dụ test class đặt trong package được Spring Boot test load; `CatalogGateway` và `CatalogHttpClient` là hai bean ứng dụng ở trên. Test này dùng WireMock server ở cổng ngẫu nhiên và truyền URL qua `@DynamicPropertySource` **trước khi Spring tạo HTTP client**.

```java
package example.integration;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.junit.jupiter.api.Assertions.*;

import com.github.tomakehurst.wiremock.WireMockServer;
import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerRegistry;
import io.github.resilience4j.circuitbreaker.CallNotPermittedException;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.web.client.HttpServerErrorException;
import org.springframework.web.client.ResourceAccessException;

@SpringBootTest(properties = {
        "resilience4j.retry.instances.catalogRetry.maxAttempts=3",
        "resilience4j.retry.instances.catalogRetry.waitDuration=50ms",
        "resilience4j.retry.instances.catalogRetry.retryExceptions[0]="
                + "org.springframework.web.client.HttpServerErrorException",
        "resilience4j.retry.instances.catalogRetry.retryExceptions[1]="
                + "org.springframework.web.client.ResourceAccessException",
        "resilience4j.circuitbreaker.instances.catalogBreaker.slidingWindowType=COUNT_BASED",
        "resilience4j.circuitbreaker.instances.catalogBreaker.slidingWindowSize=2",
        "resilience4j.circuitbreaker.instances.catalogBreaker.minimumNumberOfCalls=2",
        "resilience4j.circuitbreaker.instances.catalogBreaker.failureRateThreshold=50",
        "resilience4j.circuitbreaker.instances.catalogBreaker.waitDurationInOpenState=30s"
})
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class CatalogResilienceIT {

    private static final WireMockServer BACKEND =
            new WireMockServer(options().dynamicPort());

    static {
        BACKEND.start();
    }

    @DynamicPropertySource
    static void registerProperties(DynamicPropertyRegistry registry) {
        registry.add("app.catalog.base-url", BACKEND::baseUrl);
    }

    @Autowired
    CatalogGateway gateway;

    @Autowired
    CircuitBreakerRegistry breakerRegistry;

    @BeforeEach
    void resetDependencyAndPolicy() {
        BACKEND.resetAll();
        breakerRegistry.circuitBreaker("catalogBreaker").reset();
    }

    @AfterAll
    static void stopBackend() {
        BACKEND.stop();
    }

    @Test
    void retries503ExactlyThreeTotalAttempts() {
        BACKEND.stubFor(
                get(urlEqualTo("/catalog/courses/c-42/title"))
                .willReturn(aResponse().withStatus(503)));

        assertThrows(HttpServerErrorException.class,
                () -> gateway.titleWithRetry("c-42"));

        BACKEND.verify(3,
                getRequestedFor(
                    urlEqualTo("/catalog/courses/c-42/title")));
    }

    @Test
    void circuitOpensAndBlocksTheThirdCall() {
        String url = "/catalog/courses/c-42/title";

        BACKEND.stubFor(get(urlEqualTo(url))
                .willReturn(aResponse().withStatus(503)));

        assertThrows(HttpServerErrorException.class,
                () -> gateway.titleWithBreaker("c-42"));
        assertThrows(HttpServerErrorException.class,
                () -> gateway.titleWithBreaker("c-42"));

        CircuitBreaker breaker =
                breakerRegistry.circuitBreaker("catalogBreaker");

        assertEquals(CircuitBreaker.State.OPEN, breaker.getState());

        assertThrows(CallNotPermittedException.class,
                () -> gateway.titleWithBreaker("c-42"));

        // Lần thứ ba bị chặn trong ứng dụng, upstream chỉ nhận 2 request.
        BACKEND.verify(2, getRequestedFor(urlEqualTo(url)));
    }

    @Test
    void timeoutFailsWithinTheConfiguredReadBoundary() {
        String url = "/catalog/courses/slow/title";

        BACKEND.stubFor(get(urlEqualTo(url))
                .willReturn(aResponse()
                    .withFixedDelay(900)
                    .withStatus(200)
                    .withBody("Too late")));

        assertThrows(ResourceAccessException.class,
                () -> gateway.rawTitle("slow"));

        BACKEND.verify(1, getRequestedFor(urlEqualTo(url)));
    }
}
```

Test dùng **một WireMockServer trên cổng động** có lifecycle theo class. `@DirtiesContext(AFTER_CLASS)` tránh cache Spring context chứa HTTP client trỏ về server đã dừng. Trong code production, cấu hình retry/breaker nên nằm trong test profile hoặc application config thay vì nhồi vào annotation của test; đoạn property ở đây giúp ví dụ tự chứa.

**Giải thích oracle:**

- Retry 503: xác minh exception cuối cùng và **3 request HTTP**, không chỉ verify `@Retry` tồn tại.
- Circuit breaker: reset trước test, hai 503 làm state `OPEN`, request thứ ba fail fast và **không** chạm WireMock.
- Timeout: upstream có response delay 900 ms; RestClient read timeout 200 ms khiến call thất bại qua transport.
- Dynamic property: HTTP client dùng đúng WireMock cổng động; không hardcode `localhost:8080` hoặc phụ thuộc server thật.

Ví dụ giả định class test không chạy method song song vì chúng chia sẻ WireMock và breaker. Nếu bật JUnit parallel execution ở cấp method, hãy cấp stub/server/registry riêng cho mỗi test hoặc điều phối resource isolation; không dựa vào `@BeforeEach resetAll()` để bảo vệ state toàn cục giữa các method đồng thời.

### Tính ổn định của test timeout

Fault delay nên **lớn hơn đáng kể** client timeout (900 ms so với 200 ms), tránh hai mốc gần nhau gây race. Nếu CI quá tải, tăng độ cách biệt hoặc bổ sung ghi nhận nguyên nhân exception, nhưng không mở timeout vô hạn để “chữa” flaky. Socket timeout ở một số client có thể được wrap trong loại exception khác; xác minh từ thư viện thực tế.

Không nên assert test hoàn thành đúng 200 ms: Java scheduler, startup của HTTP connection, server queue và GC khiến thời gian toàn test khác timeout cấu hình.

## 11. Test retry có phục hồi: lỗi hai lần rồi thành công

Một policy retry đúng phải chứng minh cả trường hợp **từ chối/loại bỏ lỗi** và **phục hồi sau lỗi tạm thời**.

WireMock hỗ trợ scenarios để đổi response theo lượt gọi. Ví dụ:

```java
import static com.github.tomakehurst.wiremock.client.WireMock.*;

String url = "/catalog/courses/c-42/title";

BACKEND.stubFor(get(urlEqualTo(url))
        .inScenario("catalog-recovery")
        .whenScenarioStateIs(STARTED)
        .willReturn(aResponse().withStatus(503))
        .willSetStateTo("FAILED_ONCE"));

BACKEND.stubFor(get(urlEqualTo(url))
        .inScenario("catalog-recovery")
        .whenScenarioStateIs("FAILED_ONCE")
        .willReturn(aResponse().withStatus(503))
        .willSetStateTo("READY"));

BACKEND.stubFor(get(urlEqualTo(url))
        .inScenario("catalog-recovery")
        .whenScenarioStateIs("READY")
        .willReturn(aResponse().withStatus(200)
                .withBody("Distributed Systems")));

assertEquals("Distributed Systems", gateway.titleWithRetry("c-42"));
BACKEND.verify(3, getRequestedFor(urlEqualTo(url)));
```

Đoạn này là **thân test**, sử dụng fixture `BACKEND`/`gateway` của class ở mục 10. Hãy reset scenario trước mỗi test để số request và state không lẫn nhau.

Đo lường bổ sung có ích: `RetryRegistry`/event publisher/metrics cho biết có đúng hai retry và một successful call. Event listener dành riêng test cần có lifecycle/cleanup; không đăng ký listener lặp lại trên registry dùng chung khiến các test sau phát sự kiện kép.

Một test khác phải xác minh **404 không retry**: upstream trả 404, gateway ném `HttpClientErrorException.NotFound` và WireMock thấy đúng **1 request**, theo cấu hình retry chỉ chọn `HttpServerErrorException` và `ResourceAccessException`.

## 12. Half-open và phục hồi: kiểm tra cả chiều quay lại CLOSED

Test breaker không hoàn chỉnh nếu chỉ xác minh OPEN rồi dừng. Một hệ thống phục hồi cần cho upstream thăm dò và mở lại đường gọi khi dependency khỏe.

Các bước Given–When–Then:

1. Given breaker đang CLOSED, upstream trả đủ lỗi để breaker OPEN.
2. When gọi thêm lúc OPEN, gateway fail fast và WireMock không tăng request count.
3. Given đã đến thời điểm cho phép HALF_OPEN theo cấu hình, upstream bắt đầu trả 200.
4. When gọi thăm dò theo số permitted calls, request được đi qua.
5. Then breaker trở lại CLOSED theo policy, các request tiếp theo được phục vụ bình thường.

Ví dụ minh họa với `CircuitBreakerRegistry`:

```java
CircuitBreaker breaker =
        breakerRegistry.circuitBreaker("catalogBreaker");

assertEquals(CircuitBreaker.State.OPEN, breaker.getState());

// Có thể chuyển trạng thái trực tiếp trong test hẹp để kiểm tra
// logic cho phép thăm dò, nhưng việc này KHÔNG chứng minh wait duration.
breaker.transitionToHalfOpenState();

assertEquals(CircuitBreaker.State.HALF_OPEN, breaker.getState());

// Stub upstream 200, gọi gateway qua Spring proxy;
// nếu cấu hình chỉ cho 1 probe thành công, breaker có thể CLOSED.
```

**Cần phân biệt hai phép thử:**

- **State-machine test:** chuyển state chủ động để xác minh allow/block/probe với thời gian test ngắn; tránh phụ thuộc wall-clock.
- **Time-policy integration test:** giữ `waitDurationInOpenState` thật, sử dụng khoảng chờ có timeout/điều kiện, kiểm tra breaker chỉ cho phép probe khi đúng hạn. Nếu thư viện cho cấu hình clock/scheduler kiểm soát được, ưu tiên cách đó. Không dùng một lệnh chuyển state bằng tay để kết luận tính đúng của thời gian chờ tự động.

Một breaker đặt thời gian OPEN rất dài cho production không nên ép bài test CI chờ hàng chục giây; override cấu hình trong test context. Tuy nhiên phải kiểm tra ít nhất một tình huống cho đúng luồng chuyển trạng thái theo thời gian bằng cách không can thiệp state.

## 13. Test fallback: thành công có suy giảm và lỗi không được che

Trong ví dụ `CatalogGateway.titleWithFallback`, có thể kiểm tra:

```java
@Test
void returnsExplicitDegradedResultWhenUpstreamFails() {
    BACKEND.stubFor(get(urlEqualTo("/catalog/courses/c-42/title"))
            .willReturn(aResponse().withStatus(503)));

    CourseTitleView result = gateway.titleWithFallback("c-42");

    assertEquals("c-42", result.courseId());
    assertEquals("CACHE", result.source());
    assertTrue(result.degraded());
    assertNotNull(result.title());

    BACKEND.verify(1, getRequestedFor(
            urlEqualTo("/catalog/courses/c-42/title")));
}
```

Ví dụ fallback trả placeholder từ mã minh họa; trong ứng dụng thật, nên assert chính xác cache entry theo `tenantId`, `courseId` và timestamp/TTL. Nếu cache không có, cần assert exception hoặc HTTP 503 theo contract.

Một phép thử đối nghịch quan trọng:

```java
@Test
void doesNotUseFallbackForNotFound() {
    BACKEND.stubFor(get(urlEqualTo("/catalog/courses/missing/title"))
            .willReturn(aResponse().withStatus(404)));

    assertThrows(org.springframework.web.client.HttpClientErrorException.NotFound.class,
            () -> gateway.titleWithFallback("missing"));

    BACKEND.verify(1, getRequestedFor(
            urlEqualTo("/catalog/courses/missing/title")));
}
```

Fallback method tự ném lại những runtime exception không thuộc loại dependency được phép degrade; như vậy **404 không biến thành title giả**. Test này cần registry breaker được reset trước để call thực sự đi đến upstream, không bị OPEN từ test trước.

### Fallback ở HTTP API

Nếu business contract trả degraded result, API nên làm rõ `degraded` hoặc header cảnh báo tùy thiết kế. Nếu fallback không thể thỏa điều kiện nghiệp vụ, trả lỗi rõ ràng và correlation ID; đừng “cứ 200 OK” để biểu đồ availability đẹp hơn.

Khi fallback đọc local cache, cần test:

- Cache entry thuộc đúng tenant/user scope.
- Entry hết TTL bị từ chối.
- Không dùng dữ liệu nhạy cảm đã bị thu hồi quyền.
- Cache lỗi có đường xử lý phù hợp.
- Fallback không vô tình tạo enrollment, payment hoặc notification.

## 14. TimeLimiter, cancellation và công việc bất đồng bộ

Resilience4j `TimeLimiter` thường được dùng cho lời gọi async như `CompletableFuture`/`CompletionStage`. Khác với read timeout của HTTP client, nó ràng buộc thời gian chờ kết quả của một future.

Ví dụ ý tưởng:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

import io.github.resilience4j.timelimiter.annotation.TimeLimiter;

@TimeLimiter(name = "catalogDeadline")
public CompletableFuture<String> titleAsync(
        String id, Executor ioExecutor) {

    return CompletableFuture.supplyAsync(
            () -> catalogHttpClient.fetchTitle(id), ioExecutor);
}
```

Ví dụ trên chỉ minh họa chữ ký async; trong Spring ứng dụng thực tế, `Executor` nên được inject vào bean, còn method được gọi qua proxy. Cần thêm integration dependency, scheduler và cấu hình phù hợp Resilience4j version đang dùng. Không truyền một Executor tùy ý từ HTTP request vào method ứng dụng.

Cấu hình minh họa:

```yaml
resilience4j:
  timelimiter:
    instances:
      catalogDeadline:
        timeoutDuration: 500ms
        cancelRunningFuture: true
```

**Cảnh báo về cancellation semantics:** `cancelRunningFuture=true` không bảo đảm cắt mọi I/O blocking hoặc hủy transaction đang xử lý ở downstream. Phải kiểm tra HTTP client timeout, khả năng interrupt, cách CompletableFuture được triển khai và side effect sau timeout. Đặc biệt `CompletableFuture.cancel()` không nhất thiết interrupt computation đang chạy. Vì vậy test phải xác minh **không còn mutation bất hợp lệ** sau timeout, hoặc áp dụng idempotency/outbox/compensation theo contract.

Với nhiều retry, deadline toàn operation và mỗi attempt phải phối hợp. Ví dụ overall deadline 500 ms nên khiến retry không tiếp tục sau khi đã hết ngân sách; xác nhận bằng request count và thời điểm phát sinh request thay vì chỉ kiểm tra một `TimeoutException`.

## 15. Concurrency: tránh retry storm và breaker bị chia sẻ sai phạm vi

Chạy song song tạo ra các tình huống mà test tuần tự không thấy:

- 100 requests đồng thời gặp 503, mỗi request retry 3 lần: upstream có thể nhận tới 300 attempts.
- Một breaker state OPEN được chia sẻ giữa nhiều tenants dù nghiệp vụ cần cách ly theo tenant hoặc endpoint.
- Một tenant gọi sai khiến breaker dùng chung ngăn tenant khác truy cập dependency vẫn khỏe.
- Khi HALF_OPEN chỉ cho phép một số probes, các request khác cần fail fast.
- Worker thread pool bị giữ bởi sleep/backoff, làm tăng request latency và queue length.
- Fallback dùng cache chung mà không gắn tenant key, gây rò dữ liệu.

### Lựa chọn phạm vi breaker

| Phạm vi | Khi phù hợp | Rủi ro |
| --- | --- | --- |
| Theo dependency/service | Một upstream chung và lỗi chung | Một endpoint tệ ảnh hưởng endpoint khỏe |
| Theo operation/endpoint | Mỗi operation có profile lỗi riêng | Tăng số breaker/state cần quản lý |
| Theo tenant | Cần policy hoặc upstream độc lập theo tenant | Cardinality rất lớn, gây tốn bộ nhớ và metrics |
| Theo request | Hầu như không phù hợp | Breaker không tích lũy đủ lịch sử để phát hiện lỗi |

Không tạo breaker mới cho mỗi HTTP request. Ngược lại, không dùng một breaker toàn hệ thống cho mọi dependency nếu đặc tính failure khác nhau.

### Ma trận concurrency

| Tình huống | Oracle |
| --- | --- |
| Nhiều callers gặp lỗi cùng lúc | Tổng requests và retry budget không vượt contract |
| Breaker bắt đầu OPEN giữa burst | Requests đã đi qua có thể hoàn thành; call mới bị chặn |
| HALF_OPEN permit giới hạn | Chỉ số probes hợp lệ được upstream nhận |
| Tenant A/B khác nhau | Không trộn response hoặc cache/fallback giữa tenants |
| Một request timeout sau khi server commit | DB không tạo duplicate, retry đúng idempotency |
| Thread pool đầy/rejection | Failure được phản ánh và không làm job/message mất im lặng |

Nếu cần deterministic concurrency test, dùng `CountDownLatch` hoặc barrier có timeout tại ranh giới có thể kiểm soát. Không dựa vào `Thread.sleep` để giả lập hai luồng “đủ đồng thời”.

## 16. Kết hợp retry, breaker và fallback: kiểm tra thứ tự thực thi

Hai cách bọc policy dẫn đến số liệu khác nhau:

```text
Cách A: CircuitBreaker( Retry( HTTP call ) )
  -> breaker ghi nhận kết quả cuối của một logical request
  -> retry có thể phát 3 HTTP attempts trước khi breaker thấy failure

Cách B: Retry( CircuitBreaker( HTTP call ) )
  -> breaker có thể ghi nhận từng attempt
  -> breaker OPEN sớm; retry có thể gặp CallNotPermittedException
```

Resilience4j Spring annotations có thứ tự aspect mặc định hoặc cấu hình aspect order tùy integration/version. Không tự suy thứ tự từ thứ tự viết annotation trong Java source.

Để kiểm thử:

1. Gắn một policy kết hợp vào một **bean riêng** (để chắc chắn đi qua proxy).
2. Dùng upstream stub trả 503 liên tục.
3. Ghi nhận request count trên WireMock.
4. Ghi nhận `RetryRegistry` events và `CircuitBreakerRegistry` events/state.
5. Gọi đủ nhiều logical requests và kiểm tra breaker mở ở thời điểm mong muốn.
6. Đổi upstream sang 200 và kiểm tra phục hồi, không bị fallback che mất.
7. Assert không ghi DB/message trùng khi một attempt đã có side effect.

Chỉ assert “cuối cùng trả cached title” là chưa đủ, vì có thể retry không chạy hoặc breaker không mở mà fallback vẫn trả cùng kết quả.

## 17. Side effect giữa nhiều dependency: API, database và messaging

Một integration test có thể pass nếu chỉ kiểm tra response mà bỏ qua side effect.

Ví dụ:

```mermaid
sequenceDiagram
    participant U as Learner
    participant API as Enrollment API
    participant DB as PostgreSQL
    participant CAT as Catalog HTTP
    participant OUT as Outbox / Messaging

    U->>API: POST /enrollments
    API->>CAT: GET catalog (retry/timeout)
    CAT-->>API: 503 / timeout / success
    API->>DB: Commit enrollment + outbox khi hợp lệ
    DB-->>API: Commit result
    API-->>U: 2xx hoặc lỗi/degraded theo contract
    OUT->>OUT: Publish event từ outbox đã commit
```

Thiết kế nghiệp vụ có thể gọi Catalog trước hoặc sau commit, nhưng contract phải rõ:

- Nếu Catalog chưa xác nhận khóa học hợp lệ, API có được tạo enrollment không?
- Khi Catalog lỗi tạm, có trả 503 và **không tạo row** không?
- Nếu service chấp nhận ghi danh và xử lý sau, response có phải 202/PENDING không?
- Nếu downstream gửi response thất bại sau khi commit, client retry có tạo row/message thứ hai không?
- Fallback có được quyết định điều kiện tiên quyết để cấp quyền học hay không?

### Ví dụ ma trận dữ liệu

| Given | When | Then |
| --- | --- | --- |
| Catalog 200, khóa học mở | POST enrollment | 1 enrollment, 1 outbox event, response đúng |
| Catalog 503 cả ba attempt | POST enrollment | Response theo contract; không có enrollment nếu quy tắc yêu cầu catalog trước |
| Catalog chậm hơn timeout | POST enrollment | Không treo; DB và message không bị tạo ngoài ý muốn |
| Catalog lỗi sau lần thứ nhất, lần hai 200 | POST enrollment | Enrollment đúng 1 lần, log retry đúng |
| Server nhận POST nhưng response mất | Client retry cùng idempotency key | Không tạo enrollment/message kép |
| Breaker OPEN | POST enrollment | Fail fast hoặc fallback an toàn, không gọi Catalog |
| Fallback stale, khóa học đã bị hủy | POST enrollment | Không cấp quyền dựa trên stale dữ liệu nếu contract cấm |
| Publish outbox thất bại | Worker retry | Cùng event ID, consumer idempotent |

**Không nhầm transaction:** `@Transactional` trên test method có thể rollback dữ liệu của caller nhưng không rollback transaction do worker async/broker consumer mở. Nếu kiểm thử AFTER_COMMIT hoặc outbox, hãy để ứng dụng thực sự commit và query DB độc lập, sau đó cleanup fixture theo ID test.

### Đo được cả message và database

Có thể dùng PostgreSQLContainer và Kafka/RabbitMQ Testcontainers để quan sát:

- Bản ghi enrollment có ID/tenant đúng.
- Outbox row có event ID duy nhất.
- Event phát ra tối đa theo contract.
- Consumer xử lý idempotent dưới retry/redelivery.
- Khi dependency lỗi, không có event “thành công” giả.

Mỗi test dùng tenant, enrollment ID, idempotency key, event ID và consumer group namespace riêng. Đừng assert bằng “count tổng bảng” khi CI chạy song song; query theo correlation ID/fixture riêng.

## 18. Test network fault và partial failure

HTTP 503 mô phỏng được một loại lỗi rõ ràng, nhưng lỗi network có nhiều hình thức:

| Fault | Công cụ phù hợp | Nguy cơ trong thực tế |
| --- | --- | --- |
| Delay response | WireMock fixed delay | Read timeout/overall deadline |
| HTTP 502/503/504 | WireMock status | Retry, breaker, fallback |
| Connection refused | Cổng không listen / proxy | Connect timeout, nhanh thất bại |
| Connection reset | Network proxy fault / WireMock fault phù hợp | Lỗi giữa request/response, partial success |
| Packet loss, latency, bandwidth | Toxiproxy | Jitter, timeout và khả năng chịu mạng xấu |
| Dependency khởi động chậm | Testcontainers wait strategy | Readiness và startup order |
| DB deadlock/connection exhaustion | DB test + fault injection | Retry transaction đúng mức, không phá nhất quán |
| Kafka broker chậm/không sẵn sàng | Kafka Testcontainers / cấu hình client | Producer timeout, backpressure và duplicate |

Nếu dùng Testcontainers với Toxiproxy, phải đảm bảo **Spring client thực sự đi qua proxy**. Tạo toxic trên một proxy nhưng client vẫn kết nối thẳng container sẽ khiến test xanh giả. Chú ý đổi port/endpoint qua `@DynamicPropertySource` và khởi tạo proxy trước khi application context tạo client.

Một HTTP timeout sau khi gửi request không cho biết server đã ghi DB hay chưa. Nếu sau đó retry một POST không idempotent, side effect có thể nhân đôi. Test cần chủ động giả lập “server xử lý thành công nhưng response bị cắt” nếu ranh giới này nằm trong phạm vi.

## 19. Bài thực hành: đảm bảo ghi danh khi catalog gián đoạn

**Bối cảnh:** `EnrollmentService` nhận request ghi danh, hỏi Catalog khóa học có mở đăng ký hay không, lưu enrollment + outbox vào PostgreSQL và phát `EnrollmentCreated`. Hệ thống muốn thử lại lỗi tạm thời, ngắt sớm khi Catalog đang hỏng và không tạo side effect sai.

### Yêu cầu

1. Dựng Spring Boot test context với Catalog client và Resilience4j policy thật.
2. Dùng WireMock dynamic port cho Catalog; inject URL bằng Spring `@DynamicPropertySource`.
3. Cấu hình connect/read timeout, retry policy và circuit breaker trong test profile.
4. Ghi rõ loại exception/status nào được retry; 404 và validation error không retry.
5. Test Catalog 503 hai lần rồi 200, assert đúng ba request và một enrollment.
6. Test Catalog 503 liên tục: hết retry budget, không có enrollment/outbox sai.
7. Test upstream chậm quá read timeout: API hoàn tất theo error contract và không treo vô hạn.
8. Test breaker từ CLOSED sang OPEN, call tiếp fail fast và WireMock không nhận request mới.
9. Test HALF_OPEN bằng probe thành công rồi CLOSED; kiểm tra bằng state và request count.
10. Test fallback nếu được chấp nhận: response có `source=CACHE` và `degraded=true`, không làm sai validation ghi danh.
11. Với POST enrollment, dùng idempotency key ổn định qua retry; assert một bản ghi và một event.
12. Dùng PostgreSQLContainer và broker thật nếu cần chứng minh database + outbox + messaging.
13. Thử concurrency/tenant isolation, exception trong fallback, scheduler executor và trạng thái test cleanup.
14. Chạy theo CI với cổng động, dữ liệu fixture riêng, timeouts có biên an toàn và không hardcode sleep.

### Given–When–Then mẫu

| Test | Given | When | Then |
| --- | --- | --- | --- |
| Happy path | Catalog 200 | Lấy thông tin | 1 request, dữ liệu đúng |
| Retry recover | 503, 503, 200 | Lấy thông tin | Thành công ở attempt 3 |
| Exhausted retry | Catalog 503 liên tục | Lấy thông tin | 3 attempts, lỗi cuối đúng |
| Non-retryable | Catalog 404 | Lấy thông tin | 1 attempt, không fallback sai |
| Read timeout | Catalog delay dài hơn client timeout | Lấy thông tin | Lỗi timeout được map đúng |
| Breaker opens | Hai failure đủ ngưỡng | Gọi thêm | OPEN, không thêm HTTP request |
| Half-open recovery | OPEN hết thời hạn, Catalog khỏe | Probe | Trở CLOSED theo policy |
| Fallback degraded | Breaker OPEN hoặc lỗi tạm | Gọi API | Trả cache có cờ degraded hoặc lỗi rõ |
| Write idempotency | Server commit, response mất | Retry POST | Chỉ 1 enrollment + 1 event |
| Concurrency | Nhiều clients gặp 503 | Gọi đồng thời | Không vượt retry/permit policy |
| Rollback | Business rule từ chối | Gọi API | Không có DB row/event “thành công” |
| Isolation | Hai test chạy song song | Kết thúc và cleanup | Không dùng chung breaker/fixture ngoài ý muốn |

### Câu hỏi tự đánh giá

1. `maxAttempts=3` có nghĩa là ba lần retry hay ba request tổng cộng?
2. Vì sao `Future.get(timeout)` không đồng nghĩa hủy HTTP request?
3. Trường hợp nào HTTP 503 nên retry, trường hợp nào nên báo lỗi sớm?
4. Vì sao HTTP 404 thường không nên retry?
5. Khi retry một POST, server đã commit nhưng response bị mất, rủi ro gì xuất hiện?
6. Cách kết hợp retry và circuit breaker ảnh hưởng failure count như thế nào?
7. Vì sao CircuitBreaker OPEN cần kiểm tra **không gửi request** tới upstream?
8. Phép thử chuyển breaker thủ công sang HALF_OPEN có xác minh được wait duration không?
9. Fallback có thể vi phạm phân quyền hoặc logic ghi danh như thế nào?
10. Vì sao trả `200 OK` với title mặc định có thể khiến hệ thống tưởng dependency vẫn khỏe?
11. Test nào phân biệt timeout transport với timeout của future?
12. Vì sao `@Retry` có thể không chạy nếu gọi method nội bộ cùng bean?
13. Làm sao kiểm tra retry không tạo message duplicate?
14. Vì sao hardcode port và dùng chung breaker registry dễ làm CI flaky?
15. WireMock và Toxiproxy kiểm tra các loại lỗi khác nhau ở đâu?

## 20. Chẩn đoán lỗi integration test resilience

| Triệu chứng | Nguyên nhân có thể | Kiểm tra đầu tiên |
| --- | --- | --- |
| Đặt maxAttempts 3 nhưng chỉ thấy 1 request | Annotation bỏ qua proxy, sai exception type, config không được load | Spring bean wiring, RetryRegistry, exception class |
| Nhiều request hơn dự kiến | Retry ở HTTP client + gateway + consumer cùng lúc | Các tầng retry và request logs |
| Test breaker fail khi chạy cả suite | State OPEN từ test trước | Registry reset/context isolation |
| Circuit không OPEN dù HTTP 503 | min calls chưa đủ, ignore exceptions, aspect order | CircuitBreakerMetrics/events |
| Breaker OPEN nhưng WireMock vẫn tăng request | Có call khác, policy không nằm trên gateway được gọi | Logs theo correlation ID, bean proxy |
| Read timeout test không ném exception | Read timeout không áp dụng, client khác, stub chưa match | Request factory và WireMock journal |
| Fallback luôn trả 200 | Fallback quá rộng hoặc controller map lỗi sai | Exception filter và API contract |
| Fallback trả dữ liệu tenant khác | Cache key thiếu tenant, global mutable context | Cache key, tenant scope |
| Test pass local nhưng timeout trên CI | Máy tải cao, stub response delay quá sát timeout, test đợi sleep | Timeout budget, traces, Awaitility |
| Retry thành công nhưng DB trùng | POST thiếu idempotency hoặc side effect trước retry | Idempotency key, unique constraint, outbox |
| Lỗi broker/DB sau test | Container shutdown trước worker hoặc cached Spring context | Container/context lifecycle |
| Toxiproxy test vẫn xanh khi toxic nặng | Ứng dụng kết nối thẳng upstream | Dynamic endpoint và proxy port |
| Retry test pass nhưng không có attempt count | Chỉ assert cuối, chưa verify transport | WireMock request journal |
| Gọi TimeLimiter trả timeout nhưng worker vẫn ghi DB | Cancellation không ngắt I/O hoặc transaction | Worker logs, DB side effects sau deadline |

### Quy trình triage

1. Chốt tên operation, URL, tenant/request ID và policy được áp dụng.
2. Đối chiếu số HTTP requests trên WireMock/Toxiproxy với logs ứng dụng.
3. Kiểm tra exception class ở tầng HTTP client và predicate retry.
4. Quan sát retry events, breaker state/events và thứ tự AOP.
5. Xác minh cấu hình timeout ở client **đang được gọi**, không chỉ ở bean khác.
6. Đối chiếu DB/outbox/queue bằng business ID sau commit.
7. Kiểm tra fixture, state breaker và consumer context có được reset giữa tests không.
8. Phân biệt lỗi logic cố định với flakiness do thời gian, concurrency hoặc lifecycle.

## 21. Checklist review trước khi chạy CI

- [ ] Đã ghi rõ contract của timeout, retry, circuit breaker và fallback cho từng dependency.
- [ ] HTTP client có connect/read timeout; overall deadline nếu contract yêu cầu.
- [ ] Retry chỉ chọn lỗi tạm thời; 4xx/validation/authorization được phân loại rõ.
- [ ] Max attempts và backoff không vượt SLA của API.
- [ ] Retry các thao tác ghi có idempotency key và cơ chế chống side effect kép.
- [ ] Circuit breaker có threshold, sliding window và min calls xác định.
- [ ] Test có CLOSED, OPEN, HALF_OPEN và hồi phục, với state reset/cô lập.
- [ ] Fallback có semantics degraded hoặc error contract, không tạo thành công giả.
- [ ] Annotation/decorator chạy qua Spring proxy và executor đúng.
- [ ] Test có WireMock/Toxiproxy hoặc dependency thật ở ranh giới cần xác minh.
- [ ] Stub sử dụng endpoint và cổng động, được reset theo owner.
- [ ] Assert số request HTTP thực và lỗi cuối, không chỉ assert method call.
- [ ] Test timeout dùng delay cách biệt đủ lớn, không assert timing chính xác trên CI.
- [ ] Test có nhánh 503, 404, timeout, retry recover/exhausted và fallback fail.
- [ ] Test có concurrency, circuit state isolation và retry khi server đã xử lý.
- [ ] DB, outbox và messaging side effects được kiểm chứng bằng IDs riêng.
- [ ] Không dùng test transaction rollback để thay thế kiểm tra commit của worker.
- [ ] Container, context, breaker registry và background task có lifecycle tương thích.
- [ ] Log/metrics đủ correlation ID, không ghi token hoặc dữ liệu nhạy cảm.
- [ ] Test có timeout hữu hạn, failure diagnostics và cleanup rõ ràng.

## 22. Tổng kết

Kiểm tra khả năng phục hồi không kết thúc ở việc khẳng định “service đã retry” hoặc “circuit breaker đã mở”. Một integration test tốt phải xác minh **hệ thống thật đi qua ranh giới lỗi như thế nào**: HTTP client dừng chờ đúng thời hạn, retry đúng exception và số attempt, breaker dừng gọi upstream ở trạng thái OPEN, HALF_OPEN thăm dò đúng policy, còn fallback giữ được hợp đồng nghiệp vụ và tín hiệu suy giảm.

Khi phối hợp JUnit, Spring TestContext, WireMock, Resilience4j, Testcontainers và fixture cô lập, có thể kiểm tra cả phương diện vận hành lẫn tính nhất quán của API, database và messaging. Đặc biệt, retry sau một kết quả không chắc chắn không được tạo bản ghi hoặc sự kiện trùng; timeout không được hiểu nhầm thành hủy giao dịch; fallback không được thay đổi phân quyền. Đó là những phép chứng minh giúp bộ integration test phát hiện lỗi resilience trước khi chúng gây sự cố trong CI hoặc production.
