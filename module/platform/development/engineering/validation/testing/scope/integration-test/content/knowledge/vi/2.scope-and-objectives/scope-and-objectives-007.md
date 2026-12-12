# Lập tiêu chí đạt theo hành vi thay vì chỉ kiểm tra kết nối

> **Chương:** Phạm vi và mục tiêu  
> **Phạm vi module:** Thiết kế kiểm thử tích hợp nhằm xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành với JUnit, Spring TestContext, Testcontainers, fixture, transaction, cô lập dữ liệu và vận hành ổn định trong CI.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao HTTP `200`, kết nối database thành công hoặc broker phản hồi `ACK` **không đủ** chứng minh một nghiệp vụ đã thực hiện đúng.
2. Chuyển một yêu cầu nghiệp vụ thành tiêu chí đạt cụ thể theo mô hình **Given – When – Then**, có thể kiểm chứng bằng kết quả quan sát được.
3. Xác định **ranh giới tích hợp**, đầu vào, dữ liệu tiền điều kiện, trạng thái cuối, tác động phụ, lỗi cần bắt và giới hạn thời gian của kiểm thử.
4. Thiết kế assertion cho API, service, PostgreSQL, messaging và phụ thuộc HTTP bên ngoài; phân biệt kết quả đã ghi nhận với kết quả thực sự được commit hoặc xử lý bất đồng bộ.
5. Tạo được bộ tiêu chí và test ổn định khi chạy độc lập, chạy song song và chạy trong CI.

## 2. “Kết nối được” khác với “hành vi đúng” như thế nào?

Xét hệ thống đặt hàng gồm `OrderController` → `OrderService` → PostgreSQL, đồng thời phát sự kiện `OrderCreated` qua broker để service thanh toán xử lý. Một số bài test chỉ kiểm tra:

```java
assertThat(dataSource.getConnection().isValid(2)).isTrue();
assertThat(mockMvc.perform(get("/health")).andReturn()
    .getResponse().getStatus()).isEqualTo(200);
```

Hai assertion trên có giá trị như **kiểm tra khả năng truy cập/liveness** ở một phạm vi nhỏ. Chúng không trả lời được liệu người dùng đặt hàng thành công, số lượng và tổng tiền được lưu đúng, transaction đã commit, dữ liệu có bị nhân đôi hay downstream có xử lý được sự kiện.

Tương tự, các quan sát sau chỉ là **tín hiệu trung gian**:

| Tín hiệu | Chứng minh được điều gì? | Chưa chứng minh được điều gì? |
|---|---|---|
| HTTP `201 Created` | Endpoint đã trả mã trạng thái dự kiến | Bản ghi, chi tiết đơn và trạng thái có được lưu đúng hay không |
| `repository.save()` được gọi | Code đã gọi phương thức repository | SQL đã chạy thành công, constraint được áp dụng hoặc transaction đã commit |
| PostgreSQL chấp nhận kết nối | Database có thể truy cập tại thời điểm kiểm tra | Query, schema, migration, khóa và quy tắc dữ liệu có đúng không |
| Producer nhận ACK từ Kafka | Broker đã xác nhận thao tác produce theo cấu hình ack | Consumer đã nhận, parse và xử lý đúng nghiệp vụ hay chưa |
| Mock HTTP dependency trả `200` | Client nhận được phản hồi giả lập | Client đã diễn giải dữ liệu đúng, retry/fallback đúng hoặc nhà cung cấp thật tương thích hay chưa |
| Message được consumer nhận | Một lần nhận message đã xảy ra | Side effect trong database downstream có thành công và an toàn khi nhận trùng hay không |

**Nguyên tắc cốt lõi:** tiêu chí đạt phải mô tả **hành vi quan sát được tại ranh giới có ý nghĩa nghiệp vụ**, không dừng ở tín hiệu “đã kết nối”, “đã gọi”, “không ném exception” hoặc “trả về status thành công”.

```mermaid
flowchart LR
    A[Request được chấp nhận] --> B[Service thực thi quy tắc]
    B --> C[(Dữ liệu được commit)]
    C --> D[(Outbox / broker)]
    D --> E[Consumer xử lý]
    E --> F[Trạng thái nghiệp vụ quan sát được]
```

Không phải test nào cũng cần đi đến nút cuối. Điều quan trọng là **nêu rõ nút nào được kiểm chứng**, rồi viết assertion cho nút đó. Nếu chỉ kiểm tra API + database thì không tuyên bố đã xác minh việc giao sự kiện tới consumer.

## 3. Cấu trúc của một tiêu chí đạt có thể kiểm chứng

Một tiêu chí tốt thường trả lời được bảy câu hỏi:

| Thành phần | Câu hỏi phải trả lời | Ví dụ |
|---|---|---|
| **Tiền điều kiện** (`Given`) | Những dữ liệu và phụ thuộc nào có sẵn? | SKU `BOOK-1` còn 5 sản phẩm, khách hàng hợp lệ, PostgreSQL và ứng dụng đã sẵn sàng |
| **Kích thích** (`When`) | Hành động nào kích hoạt hành vi? | Gửi `POST /orders` với SKU `BOOK-1`, `quantity=2`, request key mới |
| **Đầu ra trực tiếp** | API hay method trả gì? | HTTP `201`, response có `orderId`, `status=CREATED` |
| **Trạng thái bền vững** | Database/transaction có kết quả gì? | Đúng một đơn và một dòng hàng tương ứng được commit; số lượng là `2` |
| **Tác động phụ** | Message, HTTP call, audit hoặc hành vi downstream nào cần đúng? | Một sự kiện logic `OrderCreated` cho `orderId`; nội dung khớp bản ghi |
| **Bất biến/không được xảy ra** | Điều gì tuyệt đối không phát sinh? | Không nhân đôi đơn khi gửi lại cùng khóa; không có đơn khi input không hợp lệ |
| **Mốc thời gian và phạm vi** | Quan sát trong bao lâu, ở thành phần nào? | Database kiểm tra sau khi request hoàn tất; sự kiện đợi tối đa 10 giây trong test integration với broker |

Có thể viết dạng **Given – When – Then**:

```gherkin
Scenario: Tạo đơn hợp lệ lưu một đơn hàng và phát sự kiện
  Given sản phẩm "BOOK-1" tồn tại, còn 5 sản phẩm
    And chưa có đơn hàng với request key "req-123"
  When client gửi POST /orders với "BOOK-1", số lượng 2
    And header Idempotency-Key là "req-123"
  Then API trả 201 và body có orderId, status "CREATED"
    And PostgreSQL chứa đúng một đơn với request key "req-123"
    And đơn có một dòng hàng "BOOK-1", quantity 2
    And sự kiện logic "OrderCreated" có cùng orderId
      được quan sát trong thời hạn cho phép
```

Trong test thực tế, request key phải **duy nhất cho mỗi lần chạy**; `req-123` chỉ là ký hiệu trong đặc tả. Cần thống nhất trước liệu “phát sự kiện” là ghi outbox bền vững, publish tới broker hay consumer xử lý thành công; ba mốc này là ba kết quả khác nhau.

### Viết tiêu chí đủ chặt nhưng không ràng buộc chi tiết triển khai

**Yếu:** “Service gọi `orderRepository.save()` một lần.”  
**Tốt hơn:** “Sau request hợp lệ, truy vấn PostgreSQL từ một transaction khác thấy đúng một đơn chứa request key và các dòng hàng đúng.”

**Yếu:** “Kafka producer không báo lỗi.”  
**Tốt hơn:** “Consumer thử nghiệm đọc được `OrderCreated` của đúng `orderId` trên topic được cấu hình; payload có `eventId`, `orderId`, `eventVersion` và giá trị cần thiết.”

**Yếu:** “Không có exception khi inventory API trả `503`.”  
**Tốt hơn:** “Khi inventory trả `503`, API trả phản hồi lỗi theo hợp đồng đã thống nhất, không commit đơn mới và không ghi sự kiện tạo đơn.”

Tránh gắn tiêu chí với số lần gọi một method riêng tư, SQL query cụ thể hoặc chuỗi log nếu hành vi đó không phải hợp đồng của sản phẩm. Chỉ kiểm tra chi tiết nội bộ khi chúng có ý nghĩa riêng (ví dụ giới hạn retry để tránh gọi API tính phí quá nhiều lần).

## 4. Từ mục tiêu nghiệp vụ đến ma trận tình huống

### 4.1. Ví dụ xuyên suốt: tạo đơn hàng có tính idempotent

Giả định hệ thống có yêu cầu:

- Client gửi `POST /orders` với `Idempotency-Key`; mỗi khóa được dùng cho một yêu cầu tạo đơn và payload cụ thể.
- API trả `201` khi tạo đơn mới, body có `orderId` và trạng thái `CREATED`.
- PostgreSQL giữ đơn hàng và chi tiết đơn; unique constraint bảo vệ request key.
- Sự kiện `OrderCreated` được publish qua broker sau khi dữ liệu được ghi bền vững, có thông tin để downstream nhận diện/khử trùng lặp. Có thể áp dụng **transactional outbox** nếu cần tránh lỗi lệch trạng thái giữa DB và broker.
- Khi gọi lại cùng key và cùng payload, hệ thống trả thông tin đơn cũ và không tạo thêm đơn hoặc tác động nghiệp vụ mới. Trường hợp key cũ nhưng payload khác trả `409` theo quy ước của ví dụ.

Các mã HTTP/chiến lược idempotency bên dưới là **hợp đồng giả định của hệ thống minh họa**, không phải quy tắc bắt buộc của mọi API. Đội phát triển cần xác nhận các kỳ vọng này với sản phẩm trước khi viết test.

| Mã | Given / When | Tiêu chí đạt về hành vi | Ranh giới kiểm chứng |
|---|---|---|---|
| AC-01 | Sản phẩm đủ hàng; POST hợp lệ với key mới | `201`; `orderId` hợp lệ; đúng một row đơn và dòng hàng, thông tin nhất quán | API → service → PostgreSQL |
| AC-02 | Request có `quantity=0` | `400` với mã lỗi phù hợp; không có đơn hay outbox event mới | API → validation → PostgreSQL |
| AC-03 | Gửi lại cùng key và cùng payload | Nhận lại cùng `orderId`; không tạo row và tác động nghiệp vụ thứ hai | API → service → PostgreSQL |
| AC-04 | Gửi lại key cũ nhưng payload khác | `409`; dữ liệu đơn ban đầu không đổi | API → service → PostgreSQL |
| AC-05 | Hai request cùng key đến đồng thời | Chỉ một đơn có thể commit, cả hai phản hồi tuân thủ hợp đồng idempotency; không phát sinh hai đơn | API → service → PostgreSQL thật, có cạnh tranh |
| AC-06 | Lưu đơn thành công | Có sự kiện logic `OrderCreated` với `orderId` tương ứng; consumer thử nghiệm có thể parse | Outbox/producer → broker → consumer thử nghiệm |
| AC-07 | Consumer nhận lại cùng `eventId` | Side effect downstream chỉ áp dụng một lần về mặt nghiệp vụ | Consumer → database downstream |
| AC-08 | Inventory HTTP trả `503` hoặc timeout | Có mã lỗi/fallback đã thống nhất; không tạo đơn khi chưa thể xác nhận tồn kho | Client HTTP → HTTP stub + service → PostgreSQL |
| AC-09 | Transaction lưu đơn thất bại | Không có đơn ở trạng thái tạo một phần, không có outbox event đã commit cho đơn lỗi | Service → PostgreSQL transaction |

Một số yêu cầu cần tách thành nhiều test: AC-01 không nhất thiết phải đợi Kafka; AC-06 kiểm chứng broker; AC-07 kiểm chứng idempotency của consumer. Phân tách giúp lỗi CI chỉ đúng vùng trục trặc và giảm thời gian dựng hạ tầng cho các test không cần dùng broker.

### 4.2. Quy tắc cho tình huống thành công, thất bại và biên

Đừng chỉ lập happy path. Với mỗi hành vi quan trọng, hãy viết tối thiểu:

1. **Thành công:** đầu vào hợp lệ tạo kết quả và side effect đúng.
2. **Bị từ chối:** đầu vào không hợp lệ không làm thay đổi dữ liệu hoặc gây phát thông điệp ngoài ý muốn.
3. **Lỗi phụ thuộc:** database, broker hoặc HTTP dependency không sẵn sàng thì xử lý theo cơ chế được thiết kế; không tuyên bố thành công giả.
4. **Lặp lại/cạnh tranh:** retry, message nhận trùng và request đến đồng thời không vi phạm unique constraint hoặc bất biến nghiệp vụ.
5. **Ranh giới thời gian:** tác vụ đồng bộ kiểm tra ngay sau khi hoàn tất; tác vụ bất đồng bộ có timeout đo được và thông điệp được xác định theo correlation key.

## 5. Chọn đúng nơi quan sát kết quả

```mermaid
flowchart TD
    A[Tiêu chí cần chứng minh] --> B{Kết quả nằm ở đâu?}
    B -->|Response ngay| C[Assert HTTP status, body, header]
    B -->|Trạng thái lưu bền| D[Query database thật sau transaction]
    B -->|Bản tin gửi đi| E[Đọc broker bằng consumer thử nghiệm]
    B -->|Hành vi của HTTP client| F[HTTP stub + assert request/response]
    B -->|Consumer xử lý| G[Assert dữ liệu downstream / side effect]
    C --> H[Đối chiếu cùng requestId/orderId]
    D --> H
    E --> H
    F --> H
    G --> H
```

### 5.1. API: kiểm tra ý nghĩa của phản hồi

Với HTTP, thường cần assert **mã trạng thái**, **cấu trúc body**, **giá trị nghiệp vụ**, và khi có trong hợp đồng thì **header `Location`**, `Retry-After` hoặc mã lỗi máy đọc được. `status().isCreated()` là điều kiện cần cho một API tạo mới, nhưng hiếm khi là điều kiện đủ.

Nên tránh assertion chỉ kiểm tra chuỗi JSON có từ `CREATED`: cần kiểm tra đúng path `$.status`, định dạng `$.orderId` và liên hệ giữa giá trị này với dữ liệu lưu.

### 5.2. Database và transaction: kiểm tra trạng thái đã commit

Khi mục tiêu là persistence, hãy dùng database cùng loại với production nếu hành vi phụ thuộc engine, SQL dialect, lock, constraint hoặc mức cô lập transaction. Assertion nên truy vấn theo **khóa sở hữu của test**, kiểm tra cả dữ liệu **có** và **không có**:

```sql
-- Với một external_id riêng của test
select count(*)
from orders
where external_id = :externalId;

select status, currency, total_amount
from orders
where external_id = :externalId;
```

Nếu tính toàn vẹn của chi tiết là mục tiêu, kiểm tra `order_items` và tổng tiền tương ứng; nếu muốn kiểm chứng rollback, kiểm tra rằng **không** có row/outbox event đã commit. Tránh assert “đã gọi `save`” rồi kết luận transaction thành công: việc gọi `save` không đồng nghĩa đã flush hoặc commit.

**Lưu ý về Spring TestContext:** Một test gắn `@Transactional` có thể tự rollback thao tác trong test-managed transaction, khiến test tưởng như dữ liệu chưa từng được commit. Với kiểm thử cần chứng minh commit thật, nên chọn ranh giới giao dịch rõ ràng, không bọc toàn bộ test vào transaction rollback mặc định, hoặc quan sát trạng thái từ transaction độc lập. Request chạy qua HTTP server thật, xử lý ở thread khác và sự kiện đã publish không tự bị rollback theo transaction của test.

### 5.3. Messaging: xác nhận hậu quả nghiệp vụ, không chỉ ACK

Tiêu chí về message cần chỉ rõ **mốc được bảo đảm**:

1. **Outbox đã commit:** row sự kiện nằm cùng transaction với đơn; đây là bằng chứng về ý định phát sự kiện bền vững.
2. **Broker nhận sự kiện:** consumer thử nghiệm đọc đúng topic/key/payload và correlation ID trong thời hạn được công bố.
3. **Consumer xử lý:** trạng thái nghiệp vụ downstream đúng, kể cả khi broker chuyển phát trùng hoặc handler retry.

Một hệ thống at-least-once có thể chuyển phát cùng sự kiện nhiều lần. Vì vậy, tiêu chí “đúng một hiệu ứng nghiệp vụ” thường thực tế hơn tuyên bố “broker chỉ phát đúng một message” nếu kiến trúc không bảo đảm exactly-once. Cần dùng `eventId`, khóa idempotency và kiểm thử xử lý trùng theo thiết kế cụ thể.

### 5.4. Phụ thuộc HTTP: kiểm tra hành vi client có kiểm soát

Nếu service phải gọi inventory API, dùng HTTP stub (ví dụ WireMock) để kiểm chứng request gửi đi và cách ứng dụng xử lý response `200`, `404`, `429`, `503`, timeout hoặc body sai schema. Ví dụ tiêu chí rõ ràng: “Khi inventory trả `503` liên tiếp, `OrderService` không ghi đơn; API trả `503` với mã `INVENTORY_UNAVAILABLE` trong giới hạn thời gian đã đặt; số lần retry không vượt cấu hình.”

Test với stub có thể chứng minh logic client trước các phản hồi dựng sẵn; để xác nhận provider thực tương thích, hãy bổ sung **contract test** hoặc một kiểm thử tích hợp riêng với provider trong môi trường kiểm soát.

## 6. Hiện thực tiêu chí bằng JUnit, Spring TestContext và Testcontainers

### 6.1. Điều kiện giả định cho ví dụ

Ứng dụng Spring Boot minh họa cung cấp:

- `POST /orders` nhận `{ "externalId": "...", "amount": 120000, "currency": "VND" }`, trả `201` và `{ "orderId": "...", "status": "CREATED" }` khi hợp lệ.
- PostgreSQL có bảng `orders(id, external_id, amount, currency, status)` và migration chạy trong test profile. `external_id` có ràng buộc duy nhất.
- Số tiền là đơn vị nhỏ nhất được ứng dụng quy ước; trong ví dụ VND dùng số nguyên. Luật định giá thực tế cần xác minh riêng nếu số tiền được tính từ sản phẩm/thuế.
- Các hệ thống ngoài ranh giới persistence test (nếu có) được giả lập hoặc vô hiệu hóa một cách chủ đích; không để network thực gây lỗi ngẫu nhiên.

Ví dụ sau minh họa **AC-01** qua `MockMvc` và PostgreSQL thật. Cần Spring Boot Test, Spring JDBC, Testcontainers PostgreSQL/JUnit Jupiter, Spring Boot Testcontainers và môi trường có khả năng chạy Docker. `@ServiceConnection` yêu cầu bản Spring Boot hỗ trợ tính năng này (Spring Boot 3.1+).

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@AutoConfigureMockMvc
@Testcontainers
class OrderBehaviorIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    @Test
    void creatingOrderPersistsOneCorrectOrder() throws Exception {
        String externalId = "it-" + UUID.randomUUID();
        String requestBody = """
            {"externalId":"%s","amount":120000,"currency":"VND"}
            """.formatted(externalId);

        mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(requestBody))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.orderId").isNotEmpty())
            .andExpect(jsonPath("$.status").value("CREATED"));

        Integer count = jdbc.queryForObject(
            "select count(*) from orders where external_id = ?",
            Integer.class, externalId);
        assertThat(count).isEqualTo(1);

        Map<String, Object> order = jdbc.queryForMap(
            "select status, amount, currency from orders " +
                "where external_id = ?", externalId);

        assertThat(order.get("status")).isEqualTo("CREATED");
        assertThat(((Number) order.get("amount")).longValue())
            .isEqualTo(120000L);
        assertThat(order.get("currency")).isEqualTo("VND");
    }
}
```

Test này kiểm chứng **HTTP mapping + xử lý ứng dụng + JDBC/JPA + PostgreSQL** nằm trong ứng dụng Spring. `MockMvc` không mở HTTP socket thật; nếu mục tiêu gồm cổng mạng/serialization qua server thực, dùng `@SpringBootTest(webEnvironment = RANDOM_PORT)` và HTTP client. Test cũng **chưa** chứng minh consumer Kafka nhận sự kiện: tiêu chí đó cần test riêng với broker.

Khi áp dụng vào dự án thật, thay tên cột, request/response và fixture theo schema hiện hữu. Mẫu code giả định migration tạo bảng `orders` như mô tả; không thể chạy độc lập khi thiếu ứng dụng tương ứng.

### 6.2. Tiêu chí cho case bị từ chối

Giả sử `amount=0` bị business rule từ chối. Tiêu chí cần có cả **lỗi được trả về** và **không phát sinh tác dụng phụ**:

```java
@Test
void invalidAmountDoesNotPersistOrder() throws Exception {
    String externalId = "it-" + UUID.randomUUID();
    String body = """
        {"externalId":"%s","amount":0,"currency":"VND"}
        """.formatted(externalId);

    mvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content(body))
        .andExpect(status().isBadRequest());

    Integer rows = jdbc.queryForObject(
        "select count(*) from orders where external_id = ?",
        Integer.class, externalId);
    assertThat(rows).isZero();
}
```

Đoạn trên là **method bổ sung bên trong class `OrderBehaviorIT`**, dùng chung các field `mvc`, `jdbc` của ví dụ trước. Nếu hệ thống dùng outbox, bổ sung assertion không có outbox event liên quan đến `externalId`; nếu hệ thống cho phép amount bằng `0`, hãy chọn đầu vào bất hợp lệ thật theo quy định nghiệp vụ.

### 6.3. Tiêu chí cho hoạt động bất đồng bộ

Giả sử publisher đẩy event từ outbox lên Kafka. Sau request, test broker nên dùng một consumer riêng và đợi một sự kiện có đúng correlation key, với **timeout hữu hạn**:

```java
// Giả mã có cấu trúc: sử dụng Kafka consumer test đã đăng ký trước khi publish.
await().atMost(Duration.ofSeconds(10)).untilAsserted(() -> {
    var records = pollEventsFor(externalId);
    assertThat(records)
        .anySatisfy(event -> {
            assertThat(event.type()).isEqualTo("OrderCreated");
            assertThat(event.externalId()).isEqualTo(externalId);
        });
});
```

`pollEventsFor` là helper minh họa, **không phải API của Awaitility/Kafka**. Để test chạy được, cần Kafka Testcontainers, topic test, consumer group/offset riêng, serializer/deserializer tương ứng, và một helper poll không làm mất message cần quan sát giữa các lần thử. Không dùng `Thread.sleep(5000)` làm tiêu chí “message đã gửi”, vì thời gian xử lý và CI load thay đổi.

Nếu yêu cầu là “consumer đã hoàn tất công việc”, việc đọc message trên broker chưa đủ: test phải quan sát trạng thái downstream hoặc side effect tại consumer. Với nhiều thông điệp trong broker, luôn lọc theo `eventId`/`orderId`/`externalId` thay vì giả định message đầu tiên là của test.

## 7. Fixture, transaction và cô lập dữ liệu là một phần của tiêu chí đạt

Một test thỏa assertion trên máy cá nhân nhưng chỉ chạy được nhờ dữ liệu cũ hoặc thứ tự test không phải kiểm thử tích hợp đáng tin cậy. Tiêu chí kỹ thuật cần gồm:

| Vấn đề | Quy tắc thiết kế kiểm thử | Dấu hiệu PASS |
|---|---|---|
| Fixture | Test tạo dữ liệu tối thiểu cho đúng tình huống; sản phẩm, khách hàng hoặc tồn kho do test sở hữu | Không phụ thuộc database đã chứa sẵn record từ test trước |
| Khóa dữ liệu | Mỗi test dùng request key/ID riêng | Chạy lại nhiều lần không vướng dữ liệu cũ |
| Transaction | Xác định rõ commit/rollback và thời điểm quan sát | Assert từ transaction khác thấy đúng dữ liệu đã commit, hoặc không thấy dữ liệu khi rollback |
| Cleanup | Xóa theo dữ liệu thuộc test, schema/container riêng, hoặc rollback khi phạm vi cho phép | Chạy song song không xóa dữ liệu của test khác |
| Thời gian | Clock cố định cho logic ngày giờ, timeout hữu hạn cho async | Không phụ thuộc múi giờ, thời điểm hiện tại hay `sleep` tùy ý |
| Dependency | PostgreSQL/broker có phiên bản xác định; HTTP ngoài phạm vi được stub | Kết quả lặp lại trên CI và local |
| Độc lập thứ tự | Không dùng thứ tự ID tự tăng hoặc kỳ vọng test khác tạo dữ liệu | PASS khi chạy một mình hoặc chạy cùng cả suite |

**Chọn cơ chế dọn dữ liệu theo ranh giới:**

- Với unit test hoặc một số repository test chạy trong cùng test-managed transaction, rollback có thể phù hợp.
- Với test HTTP chạy qua server riêng, xử lý message, async handler hoặc khi cần chứng minh commit, rollback trong thread test không bảo đảm khôi phục toàn bộ tác động phụ. Ưu tiên namespace/schema/container cô lập hoặc cleanup nhắm chính xác dữ liệu test sở hữu.
- Nếu container database dùng chung nhiều test để giảm chi phí, tránh dùng `TRUNCATE` bừa bãi khi đang chạy parallel. Một mã định danh duy nhất giúp kiểm tra và cleanup theo scope.

Nếu test còn kiểm chứng sự kiện Kafka, phải dọn topic/group hoặc dùng key phân biệt; dọn database thôi không ngăn được message cũ tác động tới test sau.

## 8. Định nghĩa “đạt” cho CI

“Test xanh” cần diễn giải được rằng hệ thống đã đáp ứng tiêu chí được công bố **trong điều kiện hạ tầng có thể tái lập**. Một checklist thiết thực:

- [ ] Mỗi test đặt tên theo hành vi (`createsOrderAndPersistsIt`) và gắn với ít nhất một AC.
- [ ] Assertion xem xét cả response và trạng thái nghiệp vụ liên quan; với lỗi, có assertion không phát sinh tác động phụ.
- [ ] Test khai báo ranh giới thực: PostgreSQL thật, broker thật hay HTTP stub; không gắn nhãn “broker integration” khi chỉ mock `KafkaTemplate`.
- [ ] Migration/schema và dependency được chuẩn bị trong môi trường test; container image có phiên bản ổn định.
- [ ] Fixture được tạo hoặc seed minh bạch; dữ liệu test cô lập, không phụ thuộc thứ tự/chạy lại.
- [ ] Hoạt động async có điều kiện chờ, timeout và correlation ID; tránh `sleep` cố định.
- [ ] Log lỗi hiển thị request key/order ID, SQL/exception hữu ích và thông tin container/broker khi thất bại, tránh log thông tin nhạy cảm.
- [ ] Test được chạy cả riêng lẻ và trong suite/CI phù hợp; lỗi hạ tầng (không khởi động được container) được phân biệt với assertion nghiệp vụ thất bại.

### Ví dụ định nghĩa hoàn thành cho một pull request

Một thay đổi cho endpoint tạo đơn có thể được coi là đáp ứng yêu cầu khi: unit test kiểm tra các quy tắc tính toán/validation liên quan; integration test **AC-01 đến AC-05** xác minh response và trạng thái PostgreSQL; kiểm thử broker hoặc outbox **AC-06** xác minh mốc sự kiện mà kiến trúc cam kết; contract test xác minh schema event được downstream sử dụng; và các test bắt buộc trong CI đều PASS. Số lượng test cụ thể phụ thuộc rủi ro và phạm vi thay đổi, không có tỷ lệ phần trăm cố định áp dụng cho mọi hệ thống.

## 9. Các lỗi thường gặp khi soạn tiêu chí

| Cách viết thiếu chặt | Vấn đề | Cách sửa |
|---|---|---|
| “Đảm bảo API hoạt động.” | Không có đầu vào và kết quả đo được | “POST hợp lệ trả `201`, `orderId` và đúng một row có cùng khóa” |
| “Kết nối được với database.” | Có thể PASS dù câu SQL/migration lỗi | Chạy query thật và assert trạng thái sau transaction |
| “Đã gửi Kafka thành công.” | Không rõ chỉ ACK, broker nhận hay consumer xử lý | Chỉ rõ mốc publish, consume hoặc side effect cần kiểm chứng |
| “Dữ liệu luôn đúng.” | Không nêu bất biến cụ thể | Ghi rõ số lượng, tiền, trạng thái, unique key, ràng buộc giao dịch |
| “Sự kiện phải đến ngay lập tức.” | Không có giới hạn thời gian đo được; async phụ thuộc tải | Dùng timeout hữu hạn đã thỏa thuận và điều kiện event cụ thể |
| “Chạy 100% trên máy của tôi.” | Không tái lập, phụ thuộc môi trường cá nhân | Tạo fixture, container có phiên bản và dữ liệu cô lập trong CI |
| “Thất bại thì không thay đổi gì.” | Chưa rõ phạm vi và loại tác động | Chỉ ra row, outbox, message và trạng thái nào phải giữ nguyên |

## 10. Thực hành: tự viết tiêu chí đạt

**Bối cảnh:** `Payment Service` tiêu thụ `OrderCreated`. Khi nhận một event hợp lệ, nó tạo một payment ở trạng thái `PENDING`. Broker có thể chuyển phát lại cùng event.

**Yêu cầu thực hành:** Viết ba kịch bản Given – When – Then cho (a) nhận event hợp lệ lần đầu, (b) nhận lại cùng `eventId`, (c) event thiếu `orderId`. Mỗi kịch bản cần nêu: nguồn dữ liệu test, điều kiện quan sát, kết quả ở database, thời hạn chờ nếu có và trạng thái hệ thống khi xảy ra lỗi.

**Gợi ý đáp án:**

| Tình huống | Tiêu chí có thể kiểm chứng |
|---|---|
| Event hợp lệ lần đầu | Trong giới hạn chờ, database thanh toán có đúng một payment tham chiếu `orderId` và trạng thái `PENDING`; có bản ghi nhận diện `eventId` đã xử lý theo thiết kế |
| Nhận lại `eventId` | Payment vẫn chỉ có một hiệu ứng nghiệp vụ; không tạo thêm payment dù consumer được gọi nhiều lần; cơ chế ack/retry theo quy định |
| Event thiếu `orderId` | Không tạo payment; message được từ chối/chuyển vào dead-letter hoặc xử lý theo chính sách lỗi đã thống nhất; có dấu vết quan sát được nhưng không để consumer kẹt vô hạn |

**Tự đánh giá:** Một tiêu chí đạt chuẩn khi người khác đọc vào biết phải **chuẩn bị gì**, **thực hiện gì**, **quan sát ở đâu**, **giá trị nào phải đúng**, **điều gì không được xảy ra** và **khi nào kết luận PASS/FAIL**. Nếu bỏ đi assertion kết nối mà test vẫn bảo vệ đúng bất biến nghiệp vụ, tiêu chí đã được đặt đúng trọng tâm.

## 11. Ghi nhớ

Kiểm thử tích hợp có giá trị khi chứng minh được những thành phần **phối hợp tạo ra kết quả nghiệp vụ đúng**. Một API trả mã thành công, database kết nối được hay broker nhận message chỉ là các bước trung gian. Hãy xuất phát từ hành vi kỳ vọng, chia nhỏ theo ranh giới quan sát hợp lý, mô tả trạng thái và tác động phụ có thể đo được, rồi tổ chức fixture, transaction và môi trường CI để mọi lần chạy đều có cùng ý nghĩa.
