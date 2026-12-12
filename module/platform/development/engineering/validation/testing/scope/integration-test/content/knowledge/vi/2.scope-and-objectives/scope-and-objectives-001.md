# Xác định hệ thống được kiểm thử và các dependency nằm trong phạm vi

> **Chương:** Phạm vi và mục tiêu  
> **Chủ đề:** Integration testing — xác định *system under test* (SUT), ranh giới tích hợp và các phụ thuộc cần được kiểm chứng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả chính xác **hệ thống được kiểm thử (SUT)** cho một kịch bản tích hợp: điểm bắt đầu, các thành phần chạy thật, điểm kết thúc và kết quả cần quan sát.
2. Vẽ luồng phụ thuộc giữa API, service, cơ sở dữ liệu, message broker và dịch vụ ngoài; phân biệt dependency **thật**, **giả lập có kiểm soát** và **ngoài phạm vi**.
3. Lựa chọn cách chạy dependency bằng Spring TestContext, Testcontainers hoặc test double dựa trên rủi ro và mục tiêu kiểm thử.
4. Viết tuyên bố phạm vi có thể kiểm chứng, tránh gọi một bài kiểm thử là “tích hợp đầy đủ” khi nó mới xác minh một phần của luồng.
5. Nhận diện tác động của transaction, dữ liệu dùng chung, thời gian, xử lý bất đồng bộ và cấu hình CI đối với ranh giới kiểm thử.

## 1. Vì sao phải xác định phạm vi trước khi viết test?

Trong unit test, ta thường chủ động cô lập một lớp hoặc hàm. Trong **integration test**, điều cần xác minh là các thành phần phối hợp với nhau **qua ranh giới thực**: HTTP, lời gọi giữa các bean, JDBC, ORM, message protocol, cache hoặc API từ một hệ thống khác. Một test có thể chạy rất nhiều bean nhưng vẫn không kiểm chứng ranh giới quan trọng nếu mọi kết nối ra ngoài đều bị mock.

Ví dụ, kiểm tra rằng `OrderService` đã gọi `orderRepository.save()` chưa chứng minh PostgreSQL thực sự lưu đúng bản ghi, áp dụng unique constraint hay xử lý transaction như môi trường vận hành. Tương tự, mock `KafkaTemplate` chỉ chứng minh có lời gọi Java; nó chưa chứng minh thông điệp được serialize đúng và gửi được đến broker.

**SUT (*system under test*)** là tập thành phần có hành vi đang được kiểm chứng trong **một kịch bản cụ thể**. SUT không mặc nhiên bằng toàn bộ hệ thống, toàn bộ repository hoặc toàn bộ ứng dụng triển khai. Đối với một API Spring Boot, SUT có thể là controller + service + persistence adapter; đối với một luồng sự kiện, SUT có thể là producer, broker và consumer. Phạm vi phải được nêu rõ cho từng kịch bản.

Ba khái niệm cần tách biệt:

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **SUT** | Hành vi của những thành phần nào được đánh giá? | `OrdersController`, `OrderService`, `OrderRepository` |
| **Dependency** | SUT cần thành phần/dịch vụ nào để chạy đúng? | PostgreSQL, Kafka, HTTP payment service, clock, cấu hình xác thực |
| **Ranh giới kiểm thử** | Kết nối nào chạy thật, kết nối nào được mô phỏng, kết nối nào chưa được kiểm chứng? | JDBC thật đến PostgreSQL; HTTP thật đến payment stub; payment provider thật ngoài phạm vi |

Một dependency có thể cần tồn tại để khởi động ứng dụng mà vẫn **không** nằm trong mục tiêu xác minh của test. Việc “container chạy thành công” cũng không tự động chứng minh tích hợp với container đó đã được kiểm tra: test phải thật sự đi qua kết nối và quan sát kết quả có ý nghĩa.

## 2. Lập bản đồ luồng tích hợp từ một nghiệp vụ

Giả sử một hệ thống xử lý đặt hàng có luồng:

- Khách hàng gọi `POST /orders` qua HTTP.
- Controller xác thực dữ liệu và gọi service tạo đơn.
- Service ghi đơn hàng và bản ghi outbox trong cùng transaction PostgreSQL.
- Một thành phần nền đọc outbox và công bố sự kiện `OrderCreated` tới Kafka.
- Một bước thanh toán sử dụng HTTP client để gọi payment provider; trong môi trường test có thể định tuyến HTTP client này đến stub.

Đây là sơ đồ các dependency có thể tham gia; **không có nghĩa mọi test đều phải chạy hết các nhánh**:

```mermaid
flowchart LR
    Test["JUnit / HTTP client"] -->|"HTTP"| API
    subgraph APP["Ứng dụng Order (Spring Boot)"]
        API["OrdersController"] --> Service["OrderService"]
        Service --> Repo["OrderRepository"]
        Service --> Outbox["OutboxRepository"]
        Service --> Pay["PaymentHttpClient"]
        Relay["Outbox relay"] 
    end
    Repo -->|"JDBC / SQL"| DB[("PostgreSQL<br/>Testcontainers")]
    Outbox --> DB
    Relay -->|"đọc outbox"| DB
    Relay -->|"Kafka protocol"| Broker["Kafka<br/>Testcontainers"]
    Pay -->|"HTTP"| Stub["Payment stub<br/>WireMock"]
    Broker -.-> Consumer["Consumer / dịch vụ khác<br/>chỉ có trong phạm vi nếu được chọn"]
```

Mỗi **cạnh** trong sơ đồ là một ứng viên kiểm thử tích hợp. Hãy chọn cạnh theo câu hỏi muốn trả lời:

- “HTTP request có tạo bản ghi đúng trong PostgreSQL không?” cần API, cấu hình Spring, service, repository và PostgreSQL chạy thật.
- “Ứng dụng tạo HTTP request đúng và xử lý mã lỗi từ payment API không?” cần HTTP client thực cùng một stub HTTP trả về các phản hồi được điều khiển.
- “Outbox relay có công bố sự kiện đọc được bởi Kafka consumer không?” cần outbox, relay, Kafka thật và một consumer/đầu đọc thật. Nếu chỉ kiểm tra dòng outbox trong database, **chưa** chứng minh thông điệp tới Kafka.
- “Dịch vụ thanh toán đối tác có chấp nhận request này không?” cần môi trường sandbox hoặc kiểm thử hợp đồng với đối tác; một stub do ta tự viết không thể chứng minh điều đó.

Vì vậy, tiêu đề “kiểm thử tạo đơn hàng” là chưa đủ. Cần tuyên bố rõ **điểm vào → các ranh giới thật → bằng chứng đầu ra**.

## 3. Phân loại dependency theo mức độ tham gia

Mỗi dependency nên được gán một chế độ cụ thể cho từng kịch bản:

| Chế độ | Cách triển khai | Điều thực sự được chứng minh | Giới hạn |
| --- | --- | --- | --- |
| **Thật, nằm trong phạm vi** | Chạy implementation thật; kết nối đến PostgreSQL/Kafka/Redis bằng Testcontainers, hoặc chạy service thực | Cấu hình, protocol, serialization, câu lệnh/constraint và hành vi tại ranh giới đã đi qua | Vẫn phụ thuộc độ tương đồng giữa môi trường test và production |
| **Giả lập có kiểm soát** | WireMock, MockWebServer, fake service, giả lập cloud API; chỉ giả lập tại ranh giới đã chỉ định | Logic tích hợp phía ứng dụng: URL, header, payload, timeout, mapping response và nhánh lỗi | Không chứng minh implementation hoặc vận hành của bên thứ ba |
| **Ngoài phạm vi** | Không đi qua trong kịch bản; tắt worker không liên quan hoặc tách thành test khác | Không có bảo đảm nào về dependency bị loại | Phải ghi nhận phần kiểm chứng còn thiếu |

Ví dụ phân loại cho hệ thống đặt hàng:

| Dependency / thành phần | Lựa chọn thông thường | Khi nào đưa vào phạm vi? |
| --- | --- | --- |
| REST controller, validation, service, Spring bean wiring | **Thật** | Khi kiểm chứng luồng request đi vào ứng dụng |
| Repository, JPA/JDBC, PostgreSQL | **PostgreSQL thật qua Testcontainers** | Khi cần kiểm chứng SQL, mapping, transaction, migration, constraint, locking |
| Kafka producer, broker, consumer | **Kafka thật qua Testcontainers** cho bài kiểm thử messaging | Khi mục tiêu là publication, serialization, partition/key, offset, retry hoặc consumption |
| Payment provider/REST service ngoài | **HTTP client thật + stub** cho phần lớn test nội bộ | Kiểm chứng xử lý request/response, timeout, lỗi; bổ sung sandbox/contract test khi cần xác nhận phía đối tác |
| Redis/cache | Redis thật khi test TTL, serialization, invalidation hoặc cache consistency | Không cần thêm chỉ vì dependency xuất hiện trong cấu hình |
| Object storage, email, SMS | Emulator, test double hoặc sandbox tùy mục tiêu | Chọn implementation thật/sandbox khi hành vi provider cụ thể là trọng tâm |
| Clock, scheduler, random ID, feature flag | Điều khiển bằng cấu hình/fixture | Khi các yếu tố này ảnh hưởng thời điểm, tính tái lập hoặc đường đi của kịch bản |

**Quy tắc quyết định:** Nếu lỗi có thể chỉ xuất hiện do đặc tính của dependency (ví dụ PostgreSQL constraint, Kafka serialization, Redis TTL), cần một test chạy qua implementation đủ thật của dependency đó. Nếu mục tiêu chỉ là cách ứng dụng **phản ứng** với kết quả từ hệ thống ngoài, một stub tại ranh giới giao thức thường phù hợp hơn.

Không có một lựa chọn “real hay mock” đúng cho mọi bài. Quyết định phụ thuộc mục tiêu, rủi ro, mức kiểm soát môi trường và chi phí ổn định trong CI.

## 4. Quy trình xác định SUT và dependency

### Bước 1: Viết câu hỏi nghiệp vụ dưới dạng có thể quan sát

Tránh mục tiêu mơ hồ như “test OrderService hoạt động tốt”. Hãy viết:

> Khi nhận `POST /orders` hợp lệ với `clientRequestId` mới, hệ thống trả HTTP 201 và lưu đúng một đơn hàng cùng khóa idempotency trong PostgreSQL sau khi transaction hoàn tất.

Câu này xác định **trigger**, **đường đi**, **đầu ra** và **trạng thái cần kiểm chứng**. Nó chưa yêu cầu Kafka, nên không nên mặc nhiên đưa consumer Kafka vào test.

### Bước 2: Đi theo luồng thực thi và liệt kê dependency

Lập bản đồ từ điểm vào đến tác dụng phụ:

1. Điểm vào: HTTP endpoint, message listener, scheduled task, command hoặc sự kiện.
2. Logic ứng dụng: controller/filter, validation, service, mapper, security, transaction boundary.
3. Adapter đi ra: database, cache, HTTP/gRPC client, broker, filesystem, cloud service.
4. Hệ thống hạ tầng: migration, connection pool, secret/config, schema registry, token issuer, clock.
5. Hành vi bất đồng bộ: outbox relay, consumer, retry job, dead-letter queue, background thread.

Ghi cả các phụ thuộc **ẩn**. Ví dụ, endpoint có thể chỉ gọi repository nhưng Spring context vẫn khởi tạo một Kafka listener hoặc HTTP client cần endpoint cấu hình. Nếu phụ thuộc ẩn làm bài kiểm thử không khởi động được, phải chọn rõ: tạo dependency tương ứng, thay bằng cấu hình test có chủ đích, hoặc thu nhỏ context.

### Bước 3: Chọn ranh giới theo lỗi muốn phát hiện

Đánh dấu từng kết nối là **thật**, **stub/fake** hoặc **ngoài phạm vi**, rồi viết lý do. Ưu tiên lỗi khó phát hiện bằng unit test: ánh xạ SQL, transaction commit, khóa duy nhất, deserialize JSON, routing HTTP, message key, retry và hiệu ứng của cơ chế bất đồng bộ.

### Bước 4: Xác định nguồn bằng chứng

Kiểm tra **kết quả có thể quan sát**, không dừng ở việc xác minh method invocation:

- API: mã HTTP, header, response body và lỗi validation.
- Database: bản ghi, quan hệ, constraint, phiên bản migration, trạng thái sau **commit**.
- External HTTP client: request thực đến stub, body/header, xử lý timeout/4xx/5xx.
- Messaging: message đã đến broker/consumer, key, payload, schema, số lần xử lý hoặc trạng thái lưu sau consumption.
- Resilience: retry có giới hạn, idempotency, không tạo trùng tác dụng phụ, khả năng phục hồi sau lỗi.

### Bước 5: Ghi nhận môi trường và điều kiện cô lập

Với mỗi dependency thật, chỉ rõ phiên bản/protocol, cấu hình kết nối, schema và dữ liệu chuẩn bị. Với dependency giả lập, chỉ rõ các response đã mô phỏng và phần hợp đồng chưa được xác minh. Với dữ liệu bất đồng bộ, cần deadline và tiêu chí hoàn thành thay vì chờ một khoảng cố định.

### Bước 6: Chốt phạm vi bằng một tuyên bố ngắn

Mẫu có thể tái sử dụng:

```text
SUT:
  <điểm vào và các thành phần thực>
Mục tiêu:
  <hành vi/kết quả cần kiểm chứng>
Dependency THẬT:
  <dịch vụ/protocol/schema/phiên bản quan trọng>
Dependency GIẢ LẬP:
  <ranh giới và phản hồi giả lập>
NGOÀI PHẠM VI:
  <thành phần, bảo đảm chưa được xác minh>
Bằng chứng PASS:
  <assertions và trạng thái sau commit/consumption>
Cô lập:
  <fixture, cleanup, correlation ID, timeout, cấu hình CI>
```

Mẫu này giúp người review nhận ra test bảo vệ rủi ro nào, cũng như phần nào vẫn cần một bộ kiểm thử khác.

## 5. Ma trận phạm vi cho cùng một hệ thống

Không cần một bài integration test duy nhất bao phủ mọi thứ. Nên chia các **đường tích hợp có ý nghĩa** thành những kịch bản đủ nhỏ để điều tra khi lỗi.

| Kịch bản | SUT và dependency chạy thật | Dependency giả lập/ngoài phạm vi | Assertion cốt lõi |
| --- | --- | --- | --- |
| **A. API → PostgreSQL** | HTTP server, controller, service, JPA/JDBC, PostgreSQL | Payment được stub nếu bị gọi; Kafka publisher/consumer ngoài phạm vi | HTTP 201 và đúng một dòng đơn hàng sau commit; constraint có hiệu lực |
| **B. HTTP client → Payment stub** | Payment client và transport HTTP, logic mapping response | Payment provider thật ngoài phạm vi | URL/header/body đúng; 200, 4xx, 5xx, timeout được xử lý đúng |
| **C. Outbox → Kafka** | PostgreSQL, outbox relay, Kafka broker, consumer đọc sự kiện test | Payment provider và các consumer nghiệp vụ khác ngoài phạm vi | Event tới broker, có đúng key/payload; không nhầm việc chỉ lưu outbox là đã publish |
| **D. Kafka → nghiệp vụ consumer → PostgreSQL** | Kafka broker, listener, service, PostgreSQL | Producer upstream có thể được thay bởi test publisher | Event được deserialize, xử lý và ghi trạng thái; replay không gây trùng |
| **E. Tương thích payment provider** | HTTP client thật + sandbox của provider hoặc contract verification | Không phải phần bắt buộc của bộ CI cục bộ | Hợp đồng thực tế được xác nhận theo chiến lược riêng, có credentials và giới hạn an toàn |

Một hệ thống tích hợp lớn có thể còn cần kiểm thử end-to-end qua các service thật. Nhưng end-to-end chỉ nên bổ sung cho các hành trình xuyên hệ thống cần thiết; việc gom mọi dependency vào mọi test làm tăng thời gian chạy, độ dao động và khó xác định nguồn lỗi.

## 6. Ví dụ Spring Boot: tuyên bố phạm vi và test API → database

**Giả định của ví dụ:** ứng dụng Spring Boot có endpoint `POST /orders`, bảng `orders(client_request_id, sku, quantity, ...)`, và khi nhận request hợp lệ sẽ commit đơn hàng rồi trả HTTP 201. Mục tiêu **chỉ** là kết nối API → service → PostgreSQL. Các dependency không liên quan đến kịch bản được cấu hình riêng cho profile test.

Tuyên bố phạm vi:

```text
SUT: REST endpoint /orders, Spring bean wiring, OrderService, repository/JPA.
Thật: HTTP server trên cổng ngẫu nhiên; PostgreSQL chạy bằng Testcontainers.
Giả lập: payment API nếu luồng tạo đơn có gọi; mô phỏng ở ranh giới HTTP.
Ngoài phạm vi: Kafka publication/consumption, payment provider thực.
PASS: HTTP 201 và dữ liệu đọc lại từ PostgreSQL có đúng một đơn hàng.
Cô lập: clientRequestId ngẫu nhiên cho từng test; cleanup dữ liệu có chủ đích.
```

Ví dụ dưới đây dùng **Spring Boot 3.1+**, JUnit Jupiter, AssertJ và Testcontainers. Các import và dependency cần có tương ứng `spring-boot-starter-test`, `spring-boot-testcontainers`, `org.testcontainers:postgresql` và `org.testcontainers:junit-jupiter`.

```java
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderApiPersistenceIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired
    TestRestTemplate http;

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void postOrderPersistsOneRecord() {
        String requestId = UUID.randomUUID().toString();
        Map<String, Object> request = Map.of(
                "clientRequestId", requestId,
                "sku", "BOOK-1",
                "quantity", 2
        );

        var response = http.postForEntity("/orders", request, Map.class);
        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);

        Integer rows = jdbc.queryForObject(
                "select count(*) from orders " +
                "where client_request_id = ? and sku = ? and quantity = ?",
                Integer.class, requestId, "BOOK-1", 2
        );
        assertThat(rows).isEqualTo(1);
    }
}
```

**Điểm cần hiểu trong ví dụ:**

- `@SpringBootTest(RANDOM_PORT)` khởi động ứng dụng với HTTP server thực; `TestRestTemplate` đi qua cổng HTTP thay vì gọi trực tiếp method controller.
- `@ServiceConnection` cung cấp thông tin kết nối từ PostgreSQL container vào Spring Boot. Database thật có thể chạy migration và thực thi SQL/constraint bằng đúng engine được chọn. Cần cấu hình Flyway/Liquibase của ứng dụng hoạt động trong test nếu migration là một phần phạm vi.
- Kiểm tra bằng `JdbcTemplate` đọc database sau khi request hoàn thành giúp chứng minh tác dụng phụ thực thay vì chỉ kiểm tra một mock invocation. Thử nghiệm phải đối chiếu schema và business rule thực tế.
- `UUID` giảm đụng độ dữ liệu giữa test nhưng **không thay cho cleanup** và không tự ngăn tác động của test khác. Nếu API yêu cầu xác thực hoặc payment client hoạt động lúc khởi tạo, profile test phải cấu hình chúng một cách rõ ràng.
- Đây là **ví dụ minh họa theo giả định endpoint/schema**; cần điều chỉnh DTO, xác thực, migration và cấu hình dự án để chạy được. Nó **chưa chứng minh** Kafka hoặc provider thanh toán thực hoạt động.

### Transaction và dữ liệu cần được tính vào phạm vi

Điều dễ gây hiểu nhầm: gắn `@Transactional` lên test gọi HTTP bằng `RANDOM_PORT` không bảo đảm rollback thay đổi do endpoint thực hiện. Request được xử lý ở transaction/thread của server, tách khỏi transaction của test. Do đó, với test HTTP + DB cần cơ chế dọn dữ liệu riêng (cleanup có thứ tự, database/schema cô lập, fixture có khóa riêng, hoặc cơ chế reset được kiểm soát).

Với những bài test repository chạy trong cùng transaction của Spring TestContext, rollback test có thể có tác dụng. Nhưng muốn kiểm tra hành vi **sau commit** như outbox dispatch, event listener sau transaction hoặc constraint tại commit thì phải chủ động tạo/đợi commit thật. Cần xác định đúng ranh giới transaction trước khi chọn assertion.

## 7. Khi nào test với broker, external API và xử lý bất đồng bộ?

### Messaging: chứng minh thông điệp thực sự qua broker

Một bài kiểm thử Kafka đủ ranh giới có thể tạo dữ liệu outbox trong PostgreSQL, bật relay thực, gửi qua Kafka Testcontainers và dùng consumer được cấu hình trong test để đọc message. Khi đó:

1. Chuẩn bị fixture mang `eventId` hoặc `correlationId` duy nhất.
2. Kích hoạt luồng tạo message.
3. Đọc từ Kafka hoặc quan sát hiệu ứng của consumer **bằng polling với deadline**.
4. Xác minh key, payload, metadata và hành vi idempotency/duplicate theo hợp đồng.
5. Làm sạch trạng thái của consumer, offset/topic hoặc dùng tên topic/group được cô lập theo quy ước của dự án.

Ví dụ đoạn assertion khi trạng thái được cập nhật bất đồng bộ (thư viện Awaitility):

```java
await()
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() ->
        assertThat(orderReadModel.findStatusByEventId(eventId))
            .isEqualTo("PROCESSED")
    );
```

Đoạn này chỉ minh họa cách **đợi điều kiện**; `orderReadModel` và `eventId` phải được thiết lập bởi fixture thực của test. Không dùng `Thread.sleep(10000)` rồi hy vọng consumer đã chạy: như vậy vừa chậm vừa dễ flaky. Nếu mục tiêu là chứng minh **publication**, cần kiểm tra phía broker/consumer; chỉ thấy outbox row chưa đủ.

### External HTTP: chứng minh phía client, không suy diễn phía provider

Khi gắn payment API vào test:

- Nếu mục tiêu là **request serialization, header, timeout, retry, fallback**, chạy HTTP client thật tới WireMock/MockWebServer và xác minh request thực nhận được cùng kết quả ứng dụng.
- Nếu mục tiêu là **contract với đối tác**, cần kiểm thử hợp đồng hoặc sandbox phù hợp; stub tự định nghĩa có thể sai so với provider.
- Nếu mục tiêu là **resilience**, chủ động thử 429, 500, disconnect, response chậm, dữ liệu không hợp lệ. Quy định chính xác số lần retry, idempotency key và tác dụng phụ được phép xảy ra.
- Nếu luồng liên quan cả charge bên ngoài và commit database, đừng giả định hai hành động có atomic transaction xuyên hệ thống. Phạm vi riêng nên kiểm chứng trạng thái lỗi, retry hoặc compensation khi một bên thành công và bên kia thất bại.

Với mọi dependency giả lập, ghi cụ thể **stub dùng giao thức thật ở ranh giới nào**. Mock trực tiếp interface `PaymentClient` chỉ phù hợp kiểm thử logic service; nó không kiểm tra HTTP serialization, network error hoặc cấu hình URL.

## 8. Các lựa chọn ảnh hưởng trực tiếp đến CI và độ ổn định

| Yếu tố | Quyết định cần ghi trong phạm vi | Hệ quả nếu bỏ qua |
| --- | --- | --- |
| **Phiên bản dependency** | Engine PostgreSQL, Kafka, Redis, driver và schema/migration được kiểm tra | Test pass trên H2 hoặc giả lập nhưng lỗi trên dialect/driver thật |
| **Khởi tạo Spring context** | Dùng full context hay slice test và bean nào thực sự được nạp | Bean ngoài mục tiêu vô tình kéo thêm network dependency hoặc che mất wiring thực |
| **Fixture và cleanup** | Dữ liệu đầu vào, khóa duy nhất, reset DB/cache, isolation theo test | Trùng key, phụ thuộc thứ tự chạy, rò rỉ dữ liệu giữa test |
| **Transaction** | Commit ở đâu, cần quan sát trước/sau commit, cleanup như thế nào | Assertion thấy dữ liệu chưa commit hoặc rollback không có hiệu lực |
| **Bất đồng bộ** | Deadline polling, correlation ID, retry budget, group/topic riêng | Flaky do race condition hoặc đọc nhầm event của test khác |
| **Tác nhân ngoài** | Stub/sandbox nào, cấu hình endpoint và credentials ra sao | Phụ thuộc mạng hoặc giới hạn bên thứ ba; test không tái lập |
| **Thời gian và ngẫu nhiên** | Cố định `Clock`, seed, timezone, timestamp khi cần | Lỗi phụ thuộc giờ chạy, múi giờ hoặc dữ liệu sinh ngẫu nhiên |
| **Song song và tài nguyên CI** | Container reuse, tên resource, parallel isolation, timeout hợp lý | Nhiều bài test tranh chấp port/topic/schema, gây deadlock hoặc quá tải runner |

**Nguyên tắc cô lập:** Mỗi test phải có thể chạy độc lập, lặp lại được và không cần thứ tự thực thi. Khóa nghiệp vụ duy nhất, transaction phù hợp và cleanup kiểm soát quan trọng hơn việc cố giữ mọi service đang chạy để tái sử dụng.

**Nguyên tắc tính thực tế:** Dependency thật nên được dùng ở những chỗ hành vi của nó quyết định tính đúng đắn. Giả lập có thể giúp tăng tính ổn định cho dependency bên ngoài, nhưng phải giữ nguyên giao thức ở ranh giới mà test muốn bảo vệ.

## 9. Các lỗi thường gặp khi xác định phạm vi

| Sai lầm | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| Gọi test “end-to-end” vì dùng `@SpringBootTest` | Full Spring context không đồng nghĩa tất cả kết nối đã chạy thật | Ghi điểm vào, các dependency thật, assertion ở điểm cuối |
| Mock repository rồi khẳng định đã test database integration | Không đụng đến SQL, migration, constraint hoặc transaction | Dùng database thực khi cần kiểm chứng persistence |
| Dùng H2 thay PostgreSQL mà không ghi hạn chế | Khác SQL dialect, type, locking, sequence và constraint | Dùng PostgreSQL Testcontainers cho các rủi ro phụ thuộc engine |
| Chỉ assert HTTP 200/201 | Có thể không có bản ghi hoặc event bị mất | Assert trạng thái và tác dụng phụ sau ranh giới được chọn |
| Coi stub của đối tác là bằng chứng contract thật | Stub có thể lạc hậu, thiếu trường hoặc phản hồi sai | Tách contract/sandbox verification; quản lý version của stub |
| Mọi test đều khởi động Kafka + Redis + tất cả microservice | Khởi tạo chậm, khó debug, CI dễ dao động | Tách test theo cạnh tích hợp và mục tiêu |
| Dùng `Thread.sleep` hoặc dựa vào thứ tự test | Tranh chấp thời gian, chạy không ổn định | Poll có deadline, correlation ID và dữ liệu cô lập |
| Mong `@Transactional` trên test HTTP tự rollback server | Client test và request server dùng transaction khác nhau | Cleanup/isolated database đúng cách, quan sát sau commit |
| Đánh đồng “đã lưu outbox” với “đã publish Kafka” | Event có thể mắc kẹt ở relay hoặc serialization lỗi | Kiểm tra broker/consumer trong test publication riêng |

## 10. Checklist chốt phạm vi trước khi code

Một bài integration test được xác định rõ khi có thể trả lời **có** cho những câu sau:

- [ ] Mục tiêu được diễn đạt bằng một hành vi và đầu ra có thể quan sát.
- [ ] SUT có điểm vào, điểm cuối và các thành phần implementation thật được nêu tên.
- [ ] Mọi cạnh quan trọng trong luồng có quyết định thật / stub / ngoài phạm vi.
- [ ] Dependency được chọn đủ thật để bắt lớp lỗi mục tiêu (SQL, HTTP, messaging, cache...).
- [ ] Assertions kiểm chứng kết quả sau ranh giới, không chỉ số lần gọi method.
- [ ] Các giả lập được ghi rõ và không bị dùng để khẳng định tính tương thích với provider thật.
- [ ] Transaction, dữ liệu fixture, cleanup và chạy song song đã được tính đến.
- [ ] Nếu có bất đồng bộ, test dùng correlation ID và polling có deadline.
- [ ] Test chạy được trong CI với cấu hình, tài nguyên, version dependency và secrets hợp lý.
- [ ] Những ranh giới còn thiếu có nơi kiểm thử khác hoặc được công khai là chưa được kiểm chứng.

## 11. Bài tập áp dụng

**Tình huống:** Một dịch vụ đăng ký nhận `POST /subscriptions`, lưu trạng thái `PENDING` vào PostgreSQL, công bố `SubscriptionCreated` lên Kafka. Một consumer gửi email qua provider ngoài. Mục tiêu được giao là: *“Xác minh API đăng ký ghi dữ liệu đúng và sự kiện đến Kafka; không kiểm thử việc gửi email thực tế.”*

Hãy xác định SUT và dependency. Một đáp án có phạm vi hợp lý:

| Hạng mục | Quyết định | Lý do |
| --- | --- | --- |
| API, service, repository, outbox relay | Chạy thật | Nằm trên đường xử lý muốn kiểm chứng |
| PostgreSQL | Chạy thật qua Testcontainers | Cần đọc trạng thái đã commit và bản ghi outbox |
| Kafka broker | Chạy thật qua Testcontainers | Mục tiêu khẳng định message đến broker |
| Consumer nghiệp vụ gửi email | Ngoài phạm vi; test consumer đọc message có thể chỉ thu thập bằng chứng | Không để email làm tác dụng phụ trong test này |
| Email provider | Ngoài phạm vi, không phát thư thật | Không nằm trong mục tiêu được giao |
| Assert | HTTP 201, bản ghi `PENDING`, một event mang đúng subscription ID/key/payload xuất hiện ở consumer test trong deadline | Chứng minh cả API → DB và relay → Kafka |

Nếu chỉ dùng `@MockBean` (hoặc cơ chế thay bean tương đương) cho Kafka producer rồi `verify(send(...))`, câu trả lời chưa đạt mục tiêu “sự kiện đến Kafka”. Nếu chỉ kiểm tra database, cũng chưa đạt mục tiêu đó. Ngược lại, đưa email provider thật vào làm dependency bắt buộc sẽ nới phạm vi không cần thiết.

**Tự đánh giá thêm:** Nếu người phụ trách đổi mục tiêu thành “email được gửi đúng một lần sau khi Kafka redeliver”, phạm vi cần mở rộng đến consumer, cơ chế deduplication/idempotency và một email API stub có khả năng ghi nhận request. Cần kiểm chứng tác dụng phụ đã được gửi đi một lần theo điều kiện lỗi được mô phỏng; không thể chỉ khẳng định số lần gọi xử lý nội bộ.

## Ghi nhớ

Phạm vi integration test được xác định bằng **hành vi cần chứng minh, đường đi qua các ranh giới thực và bằng chứng đầu ra**. Hãy lựa chọn đúng dependency để chạy thật, mô phỏng những ranh giới nằm ngoài mục tiêu bằng giao thức phù hợp, và nêu rõ bảo đảm nào test chưa cung cấp. Khi phạm vi rõ ràng, JUnit, Spring TestContext, Testcontainers, fixture và transaction trở thành những công cụ phục vụ một mục tiêu kiểm chứng cụ thể, giúp bộ test vừa có giá trị vừa ổn định trong CI.
