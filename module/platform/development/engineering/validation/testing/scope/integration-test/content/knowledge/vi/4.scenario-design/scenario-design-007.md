# Kiểm tra dependency chậm, không sẵn sàng hoặc trả kết quả không hợp lệ

## 1. Vì sao kiểm thử lỗi dependency là một phần cốt lõi của tích hợp?

Một service có thể chạy đúng khi database, message broker và API bên ngoài phản hồi nhanh, nhưng thất bại khi một phụ thuộc bị treo, trả `503`, cắt kết nối hoặc trả JSON không đúng hợp đồng. Các sự cố này thường xuất hiện ở **ranh giới tích hợp**, nơi hành vi thật phụ thuộc vào HTTP client, connection pool, timeout, transaction, retry, message delivery và cách phân loại lỗi.

Trong module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, mục tiêu là học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Ta sử dụng **JUnit 5**, **Spring TestContext**, **Testcontainers**, fixture, transaction và cô lập dữ liệu để tạo bộ kiểm thử có thể lặp lại trong CI. Ở bài thuộc chương **Thiết kế tình huống** này, trọng tâm là biến ba nhóm sự cố — **chậm**, **không sẵn sàng**, **phản hồi không hợp lệ** — thành những trường hợp có đầu vào, kỳ vọng và bằng chứng rõ ràng.

Sau bài học, bạn có thể:

- Phân biệt chậm phản hồi, timeout, lỗi kết nối, lỗi máy chủ và phản hồi sai hợp đồng.
- Lập ma trận kiểm thử theo **điểm gây lỗi → phản ứng mong đợi → bất biến dữ liệu → cách quan sát**.
- Dùng HTTP stub và fault proxy để mô phỏng lỗi một cách có kiểm soát, trong khi Spring HTTP client, database và transaction vẫn chạy thật.
- Kiểm tra retry/backoff, timeout budget, idempotency và cách xử lý kết quả không chắc chắn.
- Xác minh trạng thái cuối cùng của luồng bất đồng bộ với Awaitility và giữ test ổn định trên CI.

**Nguyên tắc:** test lỗi dependency phải chỉ ra **hành vi nào của hệ thống là đúng khi phụ thuộc gặp lỗi**, chứ không chỉ chứng minh rằng một exception đã được ném.

## 2. Luồng ví dụ và hợp đồng được giả định

Giả sử dịch vụ Order tiếp nhận yêu cầu tạo đơn. Sau khi transaction tạo đơn và outbox commit, một publisher gửi `order.created` lên Kafka. Consumer nhận sự kiện và gọi HTTP đến Inventory để giữ hàng, rồi cập nhật trạng thái đơn trong PostgreSQL.

```mermaid
flowchart LR
    CL[Client] -->|POST /orders| API[Order API]
    API --> S[Order Service]
    S -->|transaction| DB[(PostgreSQL: orders + outbox)]
    DB --> P[Outbox Publisher]
    P --> K[(Kafka)]
    K --> C[Reservation Consumer]
    C -->|POST /reservations| I[Inventory API]
    C -->|cập nhật| DB
```

Một request giữ hàng hợp lệ, theo ví dụ:

```http
POST /reservations HTTP/1.1
Content-Type: application/json
Idempotency-Key: order-8b2f

{"orderId":"order-8b2f","sku":"BOOK-01","quantity":2}
```

Phản hồi thành công dự kiến:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"reservationId":"res-290","status":"RESERVED"}
```

Ta giả định state machine sau để viết các bài kiểm thử. Đây là **thiết kế minh họa**, cần thay trạng thái và chính sách bằng contract thực tế của dự án.

| Trạng thái | Ý nghĩa |
| --- | --- |
| `PENDING_RESERVATION` | Đơn đã tạo, chưa xác định kết quả giữ hàng |
| `RESERVED` | Inventory xác nhận đã giữ hàng và ứng dụng lưu được kết quả |
| `REJECTED` | Inventory xác nhận lỗi nghiệp vụ không thể giữ hàng, ví dụ hết tồn kho |
| `RETRY_SCHEDULED` | Lỗi tạm thời; hệ thống lên lịch thực hiện lại sau |
| `REQUIRES_REVIEW` | Không thể xác định kết quả an toàn hoặc nhận dữ liệu không đáng tin; cần xử lý được quan sát/đối soát |

Giả sử ứng dụng áp dụng:

- Connect timeout: `500 ms`; read/response timeout: `800 ms` cho mỗi lần gọi HTTP.
- Tối đa **3 lần thử** cho một chu kỳ xử lý, kể cả lần đầu; backoff tăng dần và có giới hạn.
- Lỗi 5xx, connection reset và timeout là **ứng viên retry**; lỗi 409 xác nhận hết hàng là lỗi nghiệp vụ không retry.
- Chỉ chuyển sang `RESERVED` khi có HTTP success **và** response qua validation (ví dụ `reservationId` không rỗng, `status=RESERVED`).
- Mỗi lần retry dùng **cùng một idempotency key** cho cùng thao tác giữ hàng.
- Khi chưa biết request đã được Inventory xử lý hay chưa, không được tự kết luận “chưa giữ hàng”.

Những con số trên chỉ là **cấu hình ví dụ phục vụ kiểm thử**. Trong hệ thống thật phải chọn dựa vào SLA, deadline của request, retry policy, giới hạn phía Inventory và độ trễ thực tế đo được. Ví dụ nếu client timeout sau 2 giây nhưng consumer được phép retry trong 30 giây, API cần giao tiếp theo mô hình bất đồng bộ thay vì giữ kết nối HTTP chờ tới hết.

## 3. Phân loại lỗi: cùng triệu chứng nhưng ý nghĩa khác nhau

| Nhóm | Tình huống cụ thể | Điều test cần phân biệt |
| --- | --- | --- |
| **Chậm nhưng thành công** | Inventory trả 200 sau 300 ms, thấp hơn timeout 800 ms | Ứng dụng chờ được; không retry thừa |
| **Chậm vượt ngưỡng** | Inventory trả 200 sau 1.500 ms | HTTP client timeout; có thể Inventory vẫn thực hiện side effect |
| **Không kết nối được** | Connection refused, DNS lỗi, proxy cắt socket | Không có HTTP response; không nhầm với mã 5xx |
| **HTTP tạm thời lỗi** | 503 Service Unavailable, 502/504 gateway | Retry theo policy; không gán nhãn lỗi nghiệp vụ |
| **Giới hạn tần suất** | 429 và `Retry-After` nếu contract hỗ trợ | Tôn trọng chính sách retry và budget; tránh dồn tải |
| **Lỗi nghiệp vụ** | 409 thiếu hàng hoặc 422 request sai nghiệp vụ | Có thể là terminal; không retry vô hạn |
| **JSON sai cú pháp** | 200 nhưng body là `{"status":` | Parser báo lỗi; không được chuyển thành thành công |
| **JSON sai schema** | Thiếu `reservationId`, type không đúng | Validate trước khi ghi trạng thái thành công |
| **Sai ngữ nghĩa** | 200 với `status="FAILED"` dù response mapper chạy được | Không suy luận thành công chỉ dựa vào 2xx |
| **Phản hồi mâu thuẫn** | `orderId` trong body không khớp request; dữ liệu ký số không hợp lệ | Không gắn kết quả cho sai đơn |
| **Kết quả không chắc chắn** | Server xử lý thành công rồi socket đứt trước response | Retry phải idempotent hoặc có quy trình đối soát |

Một `HTTP 200` không đồng nghĩa thành công nghiệp vụ. Một `HTTP 503` không chứng minh kết nối mạng bị đứt. Một timeout không chứng minh phía nhận **chưa** làm gì. Việc phân biệt đúng ba trường hợp này giúp assertions có ý nghĩa và tránh tạo hai lần giữ hàng.

### Phân biệt timeout theo tầng

**Connect timeout** giới hạn thời gian thiết lập kết nối. **Read/response timeout** giới hạn thời gian chờ dữ liệu theo cách triển khai của client; ở một số client, đó là thời gian chờ đọc giữa các lần nhận byte, không nhất thiết là thời gian tối đa cho **toàn bộ** request. **End-to-end deadline** giới hạn tổng thời gian một workflow có thể dành cho việc thử lại, xếp hàng và xử lý.

Ví dụ nếu mỗi lần thử có read timeout 800 ms, tối đa 3 lần, backoff 200 ms rồi 500 ms, tổng thời gian có thể vượt `3 × 800 + 200 + 500 = 3.100 ms` khi tính cả connect timeout, serialization, queueing và overhead. Không nên đặt ngân sách thời gian của business flow chỉ bằng cách cộng các con số timeout đơn lẻ; cần đo cả đường đi và đặt deadline tổng thể.

## 4. Xác định bất biến nghiệp vụ trước khi viết test

Điều quan trọng nhất khi dependency lỗi là **dữ liệu không được rơi vào trạng thái sai**. Với ví dụ Order–Inventory, có những bất biến sau:

1. Một đơn không được chuyển sang `RESERVED` nếu ứng dụng chưa nhận và xác thực một kết quả giữ hàng thành công.
2. Một `orderId` dùng một idempotency key ổn định xuyên suốt các lần thử của cùng operation.
3. Sau lỗi tạm thời, đơn không biến mất; hệ thống có dấu vết cho retry, DLQ hoặc đối soát theo contract.
4. Lỗi nghiệp vụ đã xác định như hết hàng không được retry vô hạn.
5. Số request HTTP có thể lớn hơn một, nhưng **số hiệu ứng giữ hàng nghiệp vụ** phải tuân theo hợp đồng idempotency.
6. Một phản hồi của đơn A không được cập nhật đơn B, kể cả khi dữ liệu được nhận thành công ở tầng JSON.
7. Không giữ transaction database mở suốt thời gian gọi một API bên ngoài chậm nếu kiến trúc cho phép tách transaction. Nếu có transaction, cần xác minh khả năng rollback/commit và lock đúng theo thiết kế.

Các bất biến này nên được thể hiện qua **database state, outbox/retry state, request journal, correlation ID**, chứ không chỉ qua `verify(mock).call()`.

## 5. Thiết kế ma trận tình huống

Mỗi dòng dưới đây là một **kịch bản riêng**, có điểm gây lỗi rõ ràng và một outcome quan sát được. Không gộp hết vào một test lớn khiến không xác định được nguyên nhân thất bại.

| Mã | Điều kiện dependency | Kết quả mong đợi | Bằng chứng quan sát |
| --- | --- | --- | --- |
| `S01` | 200 hợp lệ, phản hồi nhanh | `RESERVED`, không retry | DB đúng, HTTP request có key |
| `S02` | 200 hợp lệ trước timeout nhưng có độ trễ | `RESERVED` | Không timeout sai, không gửi lại |
| `S03` | 200 tới sau read timeout | Có retry / `RETRY_SCHEDULED` theo budget, chưa vội `REJECTED` | Timeout được ghi nhận, key không đổi |
| `S04` | Hai lần 503, lần ba 200 | Cuối cùng `RESERVED` | Số lần thử và backoff phù hợp |
| `S05` | 503 liên tục vượt budget | Không lặp vô hạn; có trạng thái/chế độ phục hồi | Retry count bị chặn, sự kiện còn truy vết |
| `S06` | Connection refused | Lỗi kết nối được phân loại và xử lý | Không có HTTP status giả, trạng thái chờ retry |
| `S07` | Server đóng socket giữa chừng | Kết quả chưa chắc chắn; xử lý idempotent | Cùng key khi retry; không double reservation |
| `S08` | 409 hết hàng theo contract | `REJECTED` | Không đưa về retry queue cho lỗi vĩnh viễn |
| `S09` | 200 nhưng JSON hỏng cú pháp | Không `RESERVED`; lỗi protocol được ghi nhận | DB không ghi reservation giả, log lỗi parse |
| `S10` | 200 nhưng thiếu field bắt buộc | Không `RESERVED`; không để NPE làm mất sự kiện | Validation/error state được ghi nhận |
| `S11` | 200 với dữ liệu sai kiểu/enum | Không `RESERVED` | Không bỏ qua lỗi bằng default tùy tiện |
| `S12` | 200 với `orderId` của đơn khác | Không cập nhật sai đơn | Correlation check/validation bảo vệ DB |
| `S13` | 429 kèm `Retry-After` | Hành xử đúng policy rate limit | Không retry liên tục quá nhanh |
| `S14` | Redelivery event sau timeout | Không giữ hàng nghiệp vụ hai lần | Stub/provider idempotency + DB cuối đúng |
| `S15` | Nhiều đơn xử lý đồng thời, một đơn gặp timeout | Lỗi được cô lập theo từng đơn | Đơn nhanh không bị state của đơn chậm ảnh hưởng |

**Chú ý:** bảng mô tả **hợp đồng giả định**. Ví dụ `503` có thể được retry ở ứng dụng này nhưng không ở ứng dụng khác; lỗi parse có thể vào DLQ thay vì `REQUIRES_REVIEW`. Khi áp dụng vào dự án thật, hãy viết expected result dựa trên tài liệu API và state machine đã được thống nhất.

### Dùng mẫu Given–When–Then cho từng case

**S09 – JSON sai cú pháp**

- **Given:** một đơn đang `PENDING_RESERVATION`; Inventory stub trả HTTP 200 với body `{"status":`.
- **When:** consumer gọi Inventory bằng HTTP client của ứng dụng.
- **Then:** parser báo lỗi, đơn **không** thành `RESERVED`; hệ thống lưu/đánh dấu lỗi theo policy và vẫn có khả năng truy vết `orderId`, `eventId`, số lần thử.

**S03 – Dependency chậm vượt timeout**

- **Given:** client response timeout 800 ms, stub trì hoãn 1.500 ms, mỗi request có idempotency key.
- **When:** consumer xử lý sự kiện đặt hàng.
- **Then:** một hoặc nhiều lần gọi timeout; ứng dụng tuân theo retry budget, không đánh dấu giữ hàng thành công chỉ vì stub đã từng nhận request. Nếu một lần retry về sau thành công, kết quả cuối là `RESERVED` và không có hai hiệu ứng giữ hàng.

**S04 – 503 hai lần rồi 200**

- **Given:** stub dùng stateful scenario trả `503` trong hai request đầu, sau đó trả `200` hợp lệ.
- **When:** consumer được kích hoạt.
- **Then:** hệ thống retry theo policy, đạt `RESERVED`, cùng một idempotency key, không tạo thêm bản ghi đặt hàng.

## 6. Chọn công cụ mô phỏng lỗi đúng tầng

| Công cụ | Phù hợp khi | Giới hạn cần biết |
| --- | --- | --- |
| **WireMock** / **MockWebServer** | Kiểm tra request HTTP thật, response chậm, 503, body lỗi, headers | Là server giả lập: không chứng minh API thật luôn thực hiện đúng hợp đồng |
| **Testcontainers PostgreSQL** | Kiểm tra persist trạng thái/retry, transaction, migration, unique constraint | Không tự kiểm tra network lỗi của HTTP dependency |
| **Testcontainers Kafka** | Kiểm tra broker, listener, serialization, retry/redelivery/offset | Phải cô lập topic/group; kết quả có tính bất đồng bộ |
| **Toxiproxy** (có thể chạy bằng Testcontainers) | Mô phỏng latency, mất mạng, bandwidth, reset/cắt socket | Cần đặt proxy đúng đường mạng; lỗi proxy có thể khác lỗi ứng dụng |
| **Spring TestContext** | Nạp configuration, DI, profile test, HTTP client thật | Cần tránh context cache chứa sai dynamic property hoặc state test |
| **JUnit 5 + Awaitility** | Tổ chức test và chờ trạng thái cuối cùng | Chỉ giúp quan sát; không tự giải quyết race hoặc idempotency |

**Nguyên tắc thiết kế môi trường:** ranh giới nào đang được kiểm tra thì giữ phía **client của ứng dụng** chạy thật. Nếu test hành vi HTTP, dùng một server giả lập qua socket thay vì chỉ `@MockBean`/mock Java interface. Nếu kiểm tra timeout ở tầng TCP, dùng network proxy có fault injection thay vì chỉ trả `503` (vì 503 vẫn là một HTTP response hoàn chỉnh).

```mermaid
flowchart TB
    T[JUnit + Spring TestContext] --> APP[Ứng dụng và HTTP client thật]
    T --> DB[(PostgreSQL Testcontainers)]
    T --> K[(Kafka Testcontainers)]
    APP --> DB
    APP --> K
    APP --> PX[Proxy giả lập lỗi mạng - tùy test]
    PX --> STUB[WireMock / MockWebServer]
    APP -. "Các case chỉ cần HTTP status/body" .-> STUB
```

Đối với nhóm test chỉ kiểm tra HTTP adapter, không nhất thiết khởi động Kafka và database. Có thể viết một lớp `InventoryClientIT` chạy Spring context gọn, trong khi `ReservationConsumerIT` và `OrderFlowIT` sử dụng broker/database thật. Tách như vậy giúp chẩn đoán nhanh và giảm thời gian CI.

## 7. Chuẩn bị môi trường với JUnit, Spring TestContext và WireMock

Sau đây là ví dụ cấu hình **có thể làm khung** cho ứng dụng Spring Boot. Các tên property, entity, helper và trạng thái là của hệ thống minh họa; cần thay bằng API thực trong dự án.

```java
@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class InventoryDependencyIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @RegisterExtension
    static final WireMockExtension inventory =
        WireMockExtension.newInstance()
            .options(wireMockConfig().dynamicPort())
            .build();

    @DynamicPropertySource
    static void properties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
        registry.add("inventory.base-url", inventory::baseUrl);
        registry.add("inventory.connect-timeout", () -> "500ms");
        registry.add("inventory.response-timeout", () -> "800ms");
    }

    // Dự án sẽ inject collaborator, fixture và assertion helpers phù hợp.
}
```

Mẫu dùng `@RegisterExtension` theo WireMock 3.x; Spring Boot, Testcontainers, WireMock, JUnit Jupiter và PostgreSQL driver phải được khai báo tương thích trong build. `@DynamicPropertySource` đăng ký địa chỉ stub/container vào Spring context. Với các phiên bản khác, cách đăng ký extension hoặc container có thể thay đổi. **Tuyệt đối không trỏ base URL của test về Inventory staging/production.**

Các `inventory.*-timeout` chỉ là **tên property minh họa**: production HTTP client phải thật sự bind và áp dụng những giá trị đó. Nếu test cấu hình property nhưng client bỏ qua, một tình huống “timeout đã được test” thực chất không chứng minh gì. Để kiểm tra, xem cấu hình RestClient/WebClient/HTTP client factory tương ứng và thêm một test vượt giới hạn thực tế.

Đối với consumer bất đồng bộ, `@SpringBootTest` cần có đủ môi trường và cấu hình Kafka; không nên để listener kết nối một broker dùng chung ngoài máy. Nếu chỉ kiểm tra client/adapter, hãy vô hiệu hóa hoặc không tải những bean nền không liên quan qua cấu hình test có chủ đích.

### Tạo fixture phân biệt được từng lần chạy

```java
String orderKey = "it-order-" + UUID.randomUUID();
String eventId = UUID.randomUUID().toString();
String operationKey = "reserve:" + orderKey;
```

Fixture tối thiểu cần lưu: `orderId`, `eventId`, `sku`, `quantity`, `operationKey` và trạng thái ban đầu. Dùng cùng `operationKey` cho mọi lần retry của đơn đó; không tạo UUID mới ở **mỗi lần thử**.

Nếu phải kiểm tra logic hết hạn dựa trên thời gian, inject `Clock` để cố định business time thay vì phụ thuộc `Instant.now()`. Tuy vậy timeout thật của HTTP socket vẫn cần thời gian thật hoặc công cụ kiểm soát network tương ứng; một fake clock không tự làm HTTP client timeout.

## 8. Kiểm thử dependency chậm

### 8.1. Chậm nhưng vẫn trong thời hạn

Đầu tiên tạo baseline có trễ nhẹ. Với timeout 800 ms, stub trả sau 200 ms:

```java
inventory.stubFor(post(urlEqualTo("/reservations"))
    .willReturn(okJson("""
        {"reservationId":"res-1","status":"RESERVED"}
        """).withFixedDelay(200)));
```

Khởi tạo đơn rồi kích hoạt consumer theo đường thật của test. Kỳ vọng:

- Đơn chuyển `RESERVED`.
- HTTP stub thấy request đúng path, body và `Idempotency-Key`.
- **Không retry thừa**. Số lần thử có thể xác minh từ request journal trong một môi trường cô lập.

Nếu test này fail, chưa nên tin kết quả của test timeout. Baseline giúp xác nhận setup, serialization và readiness trước khi thêm fault.

### 8.2. Chậm vượt read/response timeout

Đặt delay 1.500 ms trong khi client timeout 800 ms:

```java
inventory.stubFor(post(urlEqualTo("/reservations"))
    .willReturn(okJson("""
        {"reservationId":"res-late","status":"RESERVED"}
        """).withFixedDelay(1500)));
```

Chỉ kiểm tra exception ngay tại method gọi HTTP nếu đó là **test adapter**; với test consumer/flow, kiểm tra trạng thái theo retry policy bằng truy vấn database độc lập:

```java
await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        assertThat(loadOrderStatus(orderId))
            .isEqualTo(OrderStatus.RETRY_SCHEDULED);
    });
```

`loadOrderStatus()` là helper đọc dữ liệu đã commit từ một transaction mới. Đoạn assertion trên giả định ứng dụng chuyển sang `RETRY_SCHEDULED` **sau khi đã dùng hết lượt thử của chu kỳ hiện tại**; nếu hệ thống có delayed retry worker, test phải cô lập worker hoặc quan sát state thích hợp trước khi worker xử lý tiếp.

**Bẫy:** Inventory stub đã nhận request và có thể đã thực hiện side effect ngay cả khi client timeout. Vì vậy timeout không nên được biến thành `REJECTED` hoặc lý do để sinh `Idempotency-Key` mới. Trường hợp này là “kết quả không chắc chắn”; retry, check-status hoặc reconciliation phải được thiết kế theo hợp đồng với Inventory.

### 8.3. Kiểm tra deadline tổng thể

Chỉ tăng timeout đến 30 giây để test “xanh” là một cách che lỗi. Có thể đặt hai assertions khác nhau:

1. Một lần gọi HTTP phải thất bại **trong giới hạn** đã cấu hình khi dependency treo.
2. Toàn workflow không được retry vô hạn hoặc giữ thread/connection pool mãi mãi.

Không dùng assertion kiểu `duration == 800 ms` vì CI có scheduling jitter. Dùng **ngưỡng dung sai hợp lý**, log thời gian đo được và ưu tiên xác nhận rằng timeout thật đã xảy ra; nếu hệ thống sử dụng deadline tổng thể, kiểm thử hết budget qua trạng thái/telemetry của workflow.

## 9. Kiểm thử dependency không sẵn sàng

### 9.1. HTTP 503 rồi phục hồi

WireMock hỗ trợ **scenario** đổi trạng thái qua từng request; dùng để kiểm tra hệ thống có retry thay vì thất bại ngay:

```java
inventory.stubFor(post(urlEqualTo("/reservations"))
    .inScenario("inventory-recovers")
    .whenScenarioStateIs(STARTED)
    .willReturn(aResponse().withStatus(503))
    .willSetStateTo("second-attempt"));

inventory.stubFor(post(urlEqualTo("/reservations"))
    .inScenario("inventory-recovers")
    .whenScenarioStateIs("second-attempt")
    .willReturn(aResponse().withStatus(503))
    .willSetStateTo("recovered"));

inventory.stubFor(post(urlEqualTo("/reservations"))
    .inScenario("inventory-recovers")
    .whenScenarioStateIs("recovered")
    .willReturn(okJson("""
        {"reservationId":"res-ok","status":"RESERVED"}
        """)));
```

Với chính sách cho phép 3 lần thử trong cùng một chu kỳ, test nên kiểm tra trạng thái `RESERVED` sau lần thứ ba, request journal ghi đúng số lần thử và **cùng một** idempotency key. Nếu cơ chế retry ở Kafka có thể redeliver sau chu kỳ, phải phân biệt số lần retry **HTTP** với số lần xử lý **message**.

### 9.2. HTTP 503 liên tục

```java
inventory.stubFor(post(urlEqualTo("/reservations"))
    .willReturn(aResponse().withStatus(503)));
```

Test phải xác minh **giới hạn retry**, không chỉ trạng thái cuối. Nếu ứng dụng có chính sách 3 lần thử rồi lập lịch:

- Không có một vòng retry vô hạn làm bão hòa thread pool.
- Đơn ở `RETRY_SCHEDULED` hoặc một trạng thái recoverable đúng hợp đồng.
- `eventId` và retry metadata vẫn truy vết được.
- Metric/log phân biệt `HTTP_503` với `INVENTORY_REJECTED`.

Nếu có circuit breaker, thêm test ở tầng thích hợp để chứng minh breaker mở sau ngưỡng lỗi, request tiếp theo được từ chối nhanh, rồi thử lại khi thời gian half-open đến hạn. Tránh đẩy toàn bộ circuit-breaker state machine vào một bài end-to-end chậm; nên kiểm tra chính sách breaker riêng với đồng hồ/test scheduler có thể điều khiển.

### 9.3. Lỗi mạng thực sự: connection refused và reset

Trả `503` từ WireMock **không mô phỏng được** TCP connection refused. Để kiểm chứng lỗi mạng:

- Trỏ HTTP client vào một endpoint được kiểm soát và đảm bảo không có listener tại cổng đó để kích hoạt `Connection refused`; cần xác nhận setup không vô tình tái sử dụng cổng của service khác.
- Dùng Toxiproxy làm trung gian để gây latency, reset/cắt kết nối hoặc ngừng đường truyền, với hành vi cụ thể phụ thuộc toxic/proxy và phiên bản.
- Để kiểm tra DNS failure, dùng một resolver/test environment kiểm soát được; tránh phụ thuộc DNS thật hoặc domain có thể tồn tại trong tương lai.

Các trường hợp này nên chạy trong nhóm integration/network riêng, không làm hỏng WireMock chung của các test khác. Assert loại lỗi được hệ thống phân loại (ví dụ `CONNECT_FAILURE`, `READ_TIMEOUT`) và kết quả nghiệp vụ có thể phục hồi. Đừng so sánh nguyên văn exception message vì JDK, OS, HTTP client và runtime có thể thay đổi cách diễn đạt.

### 9.4. 429 và Retry-After

Nếu Inventory contract có trả `429 Too Many Requests` kèm `Retry-After`, hãy kiểm tra logic có **thật sự tôn trọng** hướng dẫn về thời gian thử lại và giới hạn deadline hay không. Chỉ nhận 429 rồi retry ngay có thể làm tăng tải lên một dependency đang quá tải. Nếu không có hợp đồng xử lý 429, nêu rõ ứng dụng sẽ phân loại thế nào; không suy luận tất cả mã 4xx đều là lỗi permanent.

## 10. Kiểm thử phản hồi không hợp lệ

Một dependency có thể **khỏe về mạng** nhưng gửi dữ liệu sai. Trong nhóm này cần kết hợp kiểm tra HTTP protocol, JSON mapping, validation và tác động lên database.

### 10.1. JSON sai cú pháp

```java
inventory.stubFor(post(urlEqualTo("/reservations"))
    .willReturn(aResponse()
        .withStatus(200)
        .withHeader("Content-Type", "application/json")
        .withBody("{\"status\":")));
```

Khi HTTP client nhận body, parser phải thất bại có kiểm soát. Đơn không được thành `RESERVED`; lỗi parse phải được chuyển thành loại lỗi nội bộ rõ ràng, ví dụ `INVALID_DEPENDENCY_RESPONSE`. Nếu chính sách đưa vào DLQ/quarantine, test phải quan sát đúng kết quả đó. Không để một `NullPointerException` không được xử lý làm consumer mất khả năng ack/retry theo contract.

### 10.2. JSON hợp lệ nhưng sai schema

```java
inventory.stubFor(post(urlEqualTo("/reservations"))
    .willReturn(okJson("""
        {"reservationId":null,"status":"RESERVED"}
        """)));
```

Payload parse thành công không có nghĩa là hợp lệ. Mẫu test minh họa:

```java
@Test
void missingReservationIdMustNotConfirmOrder() {
    String externalId = "it-" + UUID.randomUUID();
    inventory.stubFor(post(urlEqualTo("/reservations"))
        .willReturn(okJson("""
            {"reservationId":null,"status":"RESERVED"}
            """)));

    UUID orderId = createOrderAndDispatchEvent(externalId);

    await().atMost(Duration.ofSeconds(15))
        .untilAsserted(() ->
            assertThat(loadOrderStatus(orderId))
                .isEqualTo(OrderStatus.REQUIRES_REVIEW)
        );

    assertThat(loadReservationId(orderId)).isNull();
}
```

Các helper `createOrderAndDispatchEvent`, `loadOrderStatus`, `loadReservationId` và `OrderStatus` là API giả định. Test sẽ đúng khi ứng dụng thực sự quy định phản hồi thiếu `reservationId` chuyển sang `REQUIRES_REVIEW`; nếu policy của dự án khác, thay expected state nhưng vẫn giữ bất biến **không xác nhận thành công từ dữ liệu thiếu**.

Ngoài trường null, nên thử:

- `reservationId` rỗng hoặc chứa khoảng trắng.
- `status` không có, sai kiểu (`42` thay vì string), hoặc không thuộc tập giá trị hợp lệ.
- `Content-Type` không phù hợp với hợp đồng.
- Body rỗng, response bị cắt nửa chừng.
- `orderId`/correlation ID trong response không khớp request (nếu API trả về).
- Một trường bắt buộc bị thay tên ở phiên bản API mới.

Đối với JSON có **field thừa**, hành vi chấp nhận hay từ chối tùy cấu hình mapper và chiến lược backward compatibility. Đừng mặc định field thừa là lỗi nếu contract yêu cầu ignore unknown fields.

### 10.3. Sai ngữ nghĩa và phản hồi mâu thuẫn

Ví dụ dependency trả:

```json
{
  "reservationId": "res-123",
  "status": "REJECTED",
  "reason": "OUT_OF_STOCK"
}
```

Nếu đây là format hợp lệ biểu diễn kết quả nghiệp vụ thì ứng dụng phải xử lý như **rejection** dù HTTP trả 200; không xem đó là lỗi parse. Nếu API contract đòi status `REJECTED` phải đi kèm 409, đây lại là **vi phạm contract** cần được phân loại. Hãy viết test theo tài liệu nguồn, không gán nghĩa của một trường chỉ dựa trên tên gọi.

Với response có business key sai, tuyệt đối không cập nhật hàng của một đơn khác chỉ vì response chứa ID có vẻ hợp lệ. Ngoài parser, test cần kiểm chứng cross-field validation và điều kiện update gắn với `orderId` ban đầu.

## 11. Retry, idempotency và kết quả không chắc chắn

Một nguy cơ đặc biệt khi dependency chậm là: **request có thể đã tạo side effect dù client không nhận response**.

```mermaid
sequenceDiagram
    participant C as Reservation Consumer
    participant I as Inventory API
    participant D as Database
    C->>I: POST /reservations (key=reserve:order-1)
    I->>I: Ghi nhận giữ hàng thành công
    I--xC: Response mất / timeout
    C->>D: Ghi RETRY_SCHEDULED
    Note over C,I: Chưa biết phía Inventory đã hoàn tất hay chưa
    C->>I: Retry với cùng key
    I-->>C: Kết quả của thao tác đã ghi nhận
    C->>D: Ghi RESERVED
```

Nếu Inventory có contract idempotency, cùng key và cùng payload phải ánh xạ tới cùng một thao tác giữ hàng; server không tạo một reservation thứ hai. Nếu provider **không** hỗ trợ idempotency, ứng dụng cần một cơ chế tra cứu trạng thái hoặc đối soát; đơn thuần gửi lại không chứng minh hiệu ứng xảy ra đúng một lần.

Phân biệt:

- **At-least-once message delivery:** Kafka listener có thể xử lý lại event.
- **At-most-once processing trong một thành phần:** tránh lặp ở mức consumer có thể làm mất khả năng retry nếu đánh dấu trước side effect.
- **Exactly-once business effect:** đòi hỏi bảo đảm idempotency hoặc transaction/đối soát phù hợp ở điểm side effect; không suy ra từ việc broker hoặc producer có chế độ exactly-once.

Khi kiểm tra duplicate:

1. Gửi cùng event hai lần hoặc cho consumer xử lý lại sau timeout.
2. Xác minh các lần HTTP dùng cùng idempotency key.
3. Cho stub/provider test duy trì một **effect ledger** theo key để đo số reservation thật được tạo.
4. Assert chỉ có **một** effect cho key đó và trạng thái database cuối cùng nhất quán.

WireMock request journal có thể chứng minh số lần **gọi**, nhưng nếu chỉ đếm rằng có hai HTTP request thì không thể tự chứng minh server chỉ giữ hàng một lần. Muốn kiểm tra effect, cần stub có state/logic idempotency hoặc một provider sandbox có khả năng đối soát.

### Không mở transaction DB xuyên suốt HTTP chậm một cách vô thức

Nếu `@Transactional` bao cả lời gọi Inventory, một timeout 10 giây có thể giữ connection, lock và transaction mở suốt 10 giây. Với luồng bất đồng bộ, thiết kế thường tách:

1. Transaction A: ghi trạng thái chuẩn bị xử lý rồi commit.
2. Gọi HTTP bên ngoài không giữ transaction DB kéo dài, có timeout rõ.
3. Transaction B: lưu kết quả/retry metadata một cách idempotent.

Nếu kiến trúc có yêu cầu giao dịch đặc biệt, phải kiểm chứng ranh giới commit/rollback đúng với thiết kế; không mặc định một annotation `@Transactional` đủ để làm HTTP và DB cùng có atomicity.

## 12. Assertions đáng tin trong luồng bất đồng bộ

### Quan sát trạng thái thay vì chờ cố định

```java
// Dễ flaky: độ trễ còn tùy CI, broker, GC và network.
Thread.sleep(3000);
assertThat(loadOrderStatus(orderId))
    .isEqualTo(OrderStatus.RESERVED);

// Tốt hơn: polling điều kiện nghiệp vụ có giới hạn.
await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() ->
        assertThat(loadOrderStatus(orderId))
            .isEqualTo(OrderStatus.RESERVED)
    );
```

Tuy nhiên, điều kiện phủ định như “không bao giờ retry lần 4” không thể được chứng minh chỉ bằng một thời điểm quan sát. Cần dựa vào **retry state đã terminal**, kế hoạch schedule hoặc cửa sổ quan sát đúng policy. Cũng không nên assert trạng thái `RETRY_SCHEDULED` nếu worker có thể lập tức chuyển state sang xử lý lại; phải kiểm soát scheduler/clock hoặc kiểm tra state ổn định hơn.

### Kết hợp ba nguồn bằng chứng

| Nguồn | Ví dụ assertion | Trả lời câu hỏi |
| --- | --- | --- |
| **HTTP stub journal** | Path/body/header/key, số lần gọi, response được stub trả | Ứng dụng đã gửi gì? |
| **Database thật** | `orders.status`, `reservation_id`, `retry_count`, `next_retry_at` | Ứng dụng đã commit kết quả nào? |
| **Messaging và telemetry** | Event ID/offset, DLQ, log/metric theo lỗi, correlation ID | Workflow có thể truy vết và phục hồi không? |

Đừng chỉ `verify(client).post()` khi mục tiêu là tích hợp HTTP/serialization. Đừng chỉ đọc đối tượng JPA đang nằm trong persistence context rồi cho rằng một request/consumer thread khác đã commit. Hãy truy vấn lại từ một transaction hoặc connection độc lập sau khi hành vi dự kiến hoàn tất.

### Assertions về thời gian phải có ngữ cảnh

Nếu kiểm tra backoff, ưu tiên test policy/scheduler bằng đồng hồ kiểm soát được để xác minh lịch retry. Trong integration test có HTTP thật, chỉ assert được một khoảng thời gian rộng đủ chịu được jitter; log actual latency khi fail. Nếu test bắt buộc kiểm tra `Retry-After`, có thể đo request timestamps qua journal ở một khoảng hợp lý, đồng thời xác nhận tổng retry budget không bị vượt.

## 13. Cô lập test để chạy ổn định trong CI

### Dữ liệu và trạng thái chia sẻ

Các test fault injection dễ tác động lẫn nhau vì state có thể nằm ở nhiều nơi: database, Kafka offsets, HTTP stub scenario, circuit breaker, retry scheduler và connection pool.

| Shared state | Rủi ro | Biện pháp |
| --- | --- | --- |
| PostgreSQL | Đơn tồn dư, khóa bảng, retry worker xử lý nhầm | Key riêng theo test; DB/container cô lập; cleanup có điều kiện |
| Kafka | Event từ test cũ, group offset/lag khác kỳ vọng | Topic/group và event ID riêng; chờ readiness |
| WireMock scenario | Case trước để scenario ở state `recovered` | Reset stubs/scenarios/request journal theo test hoặc dùng server riêng |
| Circuit breaker | Một test làm breaker mở, ảnh hưởng test sau | Instance/context riêng hoặc reset state qua API test được hỗ trợ |
| Scheduler | Delayed retry của test cũ xuất hiện trong test mới | Clock/scheduler có thể kiểm soát, dữ liệu riêng, dừng job trước cleanup |
| Spring TestContext cache | Context tái dùng với base URL hoặc bean state cũ | Cấu hình context ổn định, lifecycle rõ; dùng `@DirtiesContext` khi thật cần |
| Network port | Xung đột khi CI chạy song song | Dynamic port, URL được inject từ server/container thực |

**Quy tắc transaction:** `@Transactional` trên test method chỉ tự rollback các thao tác tham gia **transaction của test**. HTTP server thread và Kafka listener thường commit trong transaction riêng. Không dùng rollback của test làm cơ chế cleanup duy nhất cho các luồng bất đồng bộ. Nếu một retry task còn chạy sau khi test kết thúc, cleanup sớm sẽ gây lỗi hoặc tạo lại dữ liệu ngoài dự kiến.

### Readiness và thời gian chờ

- Đợi container, broker, consumer subscription/assignment và HTTP stub sẵn sàng **trước** khi phát event.
- Dùng dynamic port; không dùng một cổng cố định trên máy CI.
- Cấu hình response timeout cố định theo test; không dựa vào network ngoài.
- Với test retry, xác định ai kiểm soát lịch retry (ứng dụng, Kafka listener, scheduler). Tránh để nhiều tầng retry cùng chạy mà không biết budget tổng.
- Đặt timeout cho Awaitility đủ bù startup/runtime jitter, nhưng không tăng tùy tiện để che race.
- Lưu log ứng dụng, container, request journal và trạng thái DB khi fail.

### Chia nhóm test theo chi phí

| Nhóm | Phạm vi | Khi chạy |
| --- | --- | --- |
| Adapter integration | Spring HTTP client + WireMock, body lỗi, 4xx/5xx, delay | Mỗi PR ảnh hưởng HTTP integration |
| Persistence/messaging integration | PostgreSQL/Kafka Testcontainers, retry state, event replay | CI trước merge hoặc theo module liên quan |
| Network fault integration | Toxiproxy, disconnect, reset socket | CI định kỳ và PR thay đổi fault policy |
| Full-flow integration | API → DB/outbox → Kafka → HTTP stub → DB | Một số kịch bản cốt lõi trước phát hành |

Các job độc lập có thể chạy song song khi đã cô lập hạ tầng. Không cần biến mọi ca malformed JSON thành một full-flow test nhiều phút. Một test nhỏ chứng minh parser/validation, một test consumer chứng minh trạng thái retry và một test đầy đủ chứng minh đường đi thật thường dễ chẩn đoán hơn.

## 14. Ví dụ triển khai một bộ kịch bản hoàn chỉnh

Giả sử nhóm cần xác minh yêu cầu: **“Khi Inventory chậm hoặc lỗi tạm thời, đơn không bị ghi nhận thành công sai; hệ thống phục hồi khi Inventory trở lại bình thường.”**

Có thể chia thành bốn ca:

**Ca A — Baseline:** trả 200 hợp lệ ngay. Kiểm tra trạng thái `RESERVED`, một request HTTP, không có retry. Nếu không qua ca này, cần sửa test harness trước.

**Ca B — Chậm nhưng thành công:** delay 200 ms với timeout 800 ms. Kiểm tra hệ thống vẫn thành công mà không retry. Đây là đối chứng để biết timeout setting được xử lý hợp lý.

**Ca C — Timeout rồi phục hồi:** lần đầu delay 1.500 ms, lần sau trả 200. Kiểm tra dùng lại idempotency key, kết quả cuối là `RESERVED`; cần một effect ledger để chứng minh không giữ hàng hai lần.

**Ca D — Không hợp lệ:** 200 nhưng thiếu `reservationId`. Kiểm tra đơn không `RESERVED`, lỗi được phân loại, có dấu vết phục hồi/đối soát đúng policy.

Bảng chấp nhận của cả bộ:

| Tiêu chí | Ca A | Ca B | Ca C | Ca D |
| --- | --- | --- | --- | --- |
| HTTP client thực được sử dụng | ✓ | ✓ | ✓ | ✓ |
| State DB được xác minh sau commit | ✓ | ✓ | ✓ | ✓ |
| Retry/idempotency được kiểm tra | Không retry | Không retry | Cùng key, không double effect | Theo policy lỗi parse |
| Không ghi thành công sai | ✓ | ✓ | ✓ | ✓ |
| Test chạy không cần dịch vụ bên ngoài thật | ✓ | ✓ | ✓ | ✓ |

Các ca này có thể phát triển theo thứ tự **A → B → C → D**: xác minh happy path, thêm latency, thêm lỗi network/timeouts, rồi thêm lỗi contract. Khi một test fail, phạm vi nguyên nhân dễ khoanh hơn so với việc vừa giả lập timeout, vừa gửi JSON sai, vừa làm broker restart trong cùng một case.

## 15. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài thực hành

Thiết kế một lớp `InventoryDependencyIT` và một lớp `ReservationConsumerIT` cho hệ thống ví dụ:

1. Tạo fixture `orderId` và `eventId` riêng, thiết lập PostgreSQL và Kafka Testcontainers ở lớp cần thiết.
2. Dùng WireMock tạo ba stub: `200` sau 200 ms, `503` hai lần rồi `200`, và `200` với JSON thiếu `reservationId`.
3. Cấu hình timeout của **HTTP client thực** và xác minh chính sách retry/backoff.
4. Với mỗi case, đọc lại trạng thái đơn qua database sau commit; đối chiếu request journal và idempotency key.
5. Thêm một ca timeout xảy ra sau khi stub ghi nhận side effect; giải thích cách chứng minh không double reservation.
6. Chạy lặp trong CI, chủ động reset WireMock state và tránh phụ thuộc thứ tự các test.

### Câu hỏi suy luận

1. Vì sao WireMock trả `503` không chứng minh rằng code xử lý được `Connection refused`?
2. Nếu client timeout ở giây thứ nhất nhưng Inventory thực tế đã giữ hàng, điều gì có thể xảy ra khi consumer retry với key mới?
3. Một response `200` có `status="RESERVED"` nhưng `reservationId=null` có nên làm đơn thành `RESERVED` không? Vì sao?
4. Vì sao assertion “HTTP chỉ được gọi một lần” có thể không phù hợp với thiết kế at-least-once?
5. Làm sao xác minh retry budget đã dừng mà không dựa vào `Thread.sleep()` cố định?
6. Vì sao rollback transaction của JUnit test không dọn được dữ liệu mà Kafka consumer đã commit?
7. Khi test fail ngẫu nhiên trên CI, bạn sẽ xem trước các log/metric/ID nào để xác định lỗi do môi trường hay lỗi nghiệp vụ?

## 16. Checklist đánh giá chất lượng kịch bản

- [ ] Mỗi case mô tả rõ **điểm gây lỗi** (network, status, body, schema, semantic).
- [ ] Có đầu vào, trạng thái ban đầu, response stub và kết quả nghiệp vụ mong đợi.
- [ ] HTTP client/Spring configuration thật được dùng ở ranh giới cần kiểm chứng.
- [ ] Phân biệt lỗi tạm thời, lỗi vĩnh viễn và kết quả không chắc chắn.
- [ ] Có timeout và retry budget; không retry vô hạn hoặc retry ngay lập tức khi policy cấm.
- [ ] Cùng một idempotency key được giữ xuyên các lần thử.
- [ ] Không chuyển đơn thành công khi response không hợp lệ hoặc thiếu xác nhận.
- [ ] Trạng thái cuối và retry metadata được đọc từ transaction/database độc lập.
- [ ] Không dựa vào sleep cố định; có polling điều kiện và timeout có giới hạn.
- [ ] Fixture, stub scenario, DB, Kafka và scheduler được cô lập hoặc reset phù hợp.
- [ ] CI lưu đủ correlation ID, trạng thái DB, request journal và log để điều tra.
- [ ] Các hành vi được kiểm thử khớp với contract thực tế của dependency, không suy từ mock tự tạo.

## 17. Tổng kết

Kiểm thử dependency chậm, không sẵn sàng hoặc trả dữ liệu sai đòi hỏi **thiết kế tình huống theo hợp đồng và hậu quả nghiệp vụ**. Hãy gây lỗi đúng tầng (delay, timeout, TCP, HTTP status, JSON, semantic), giữ các ranh giới cần kiểm tra chạy thật bằng Spring TestContext, Testcontainers và HTTP client, rồi chứng minh trạng thái đã commit, retry đúng ngân sách và idempotency an toàn. Một bộ test tích hợp tốt giúp đội phát triển biết hệ thống **phản ứng ra sao và có phục hồi được không** khi các phụ thuộc không hành xử lý tưởng, đồng thời vẫn chạy ổn định trong CI.
