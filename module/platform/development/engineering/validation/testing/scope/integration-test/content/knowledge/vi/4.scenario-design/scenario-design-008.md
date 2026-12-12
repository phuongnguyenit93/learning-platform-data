# Xác định tính bất biến nghiệp vụ xuyên qua nhiều thành phần

> **Chương:** Thiết kế tình huống  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — thiết kế kiểm thử tích hợp xác minh tương tác thực giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành với JUnit, Spring TestContext, Testcontainers, fixture, transaction và cơ chế cô lập dữ liệu để bộ test ổn định trong CI.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phát biểu một **bất biến nghiệp vụ** (*business invariant*) dưới dạng điều kiện có thể kiểm tra trên trạng thái của nhiều thành phần.
2. Phân biệt bất biến cần đúng ở **mọi trạng thái đã commit** với điều kiện phải đúng **sau khi hệ thống bất đồng bộ hội tụ**.
3. Xác định nguồn dữ liệu đáng tin cậy, ranh giới transaction, bằng chứng đầu ra và các sự kiện làm thay đổi bất biến.
4. Chuyển bất biến thành các kịch bản kiểm thử tích hợp cho luồng thành công, từ chối, lặp request, cạnh tranh tài nguyên, retry, thất bại từng phần và xử lý trễ.
5. Viết các assertion có giá trị bằng HTTP thực, PostgreSQL qua Testcontainers, event/broker thực và polling có deadline, đồng thời tránh kiểm tra nhầm chi tiết triển khai.

## 1. Bất biến nghiệp vụ là gì?

**Bất biến nghiệp vụ** là một quy tắc về trạng thái hoặc quan hệ dữ liệu mà hệ thống phải duy trì tại **những điểm quan sát được quy định rõ** trong quá trình xử lý nghiệp vụ. Khi quy tắc liên quan đến API, service, database, queue, consumer hoặc hệ thống ngoài, ta gọi đó là bất biến **xuyên thành phần**.

Ví dụ, với hệ thống đặt hàng:

- **Không bán quá tồn kho:** số lượng tồn khả dụng không được âm sau khi một giao dịch giữ hàng đã commit.
- **Không giữ hàng hai lần cho một lệnh duy nhất:** gửi lại cùng một `idempotencyKey` với cùng nội dung không được tạo thêm đơn và reservation.
- **Không có đơn được ghi nhận thành công mà thiếu reservation:** nếu đơn có trạng thái `RESERVED`, phải có reservation tương ứng với đúng số lượng.
- **Không cấp quyền lợi hai lần khi nhận trùng sự kiện:** consumer nhận lại cùng một `eventId` vẫn chỉ làm thay đổi quyền lợi một lần.

Một bất biến cần nhiều thông tin hơn câu “API trả HTTP 201”. HTTP 201 chỉ cho biết kết quả trả về ở biên API; một test tích hợp nên kiểm tra cả trạng thái thực đã lưu hoặc tác dụng phụ ở hệ thống bên kia ranh giới.

**Không phải mọi mong đợi đều là bất biến.** “Request tạo đơn thường hoàn tất dưới 500 ms” là yêu cầu hiệu năng; “mọi sự kiện cuối cùng sẽ được xử lý trong 10 giây” là điều kiện tiến triển trong môi trường test. Chúng cũng có thể được kiểm thử, nhưng cần phân biệt với ràng buộc an toàn để chọn cách quan sát đúng.

## 2. Viết bất biến thành điều kiện chính xác

Một mẫu diễn đạt hữu ích:

> Với mỗi **đối tượng nghiệp vụ** và **mốc trạng thái**, nếu **điều kiện tiền đề** đúng thì **ràng buộc** phải đúng trên **nguồn dữ liệu** đã chọn, kể cả khi xảy ra **lặp, đồng thời hoặc lỗi**.

Ví dụ:

> Với mỗi SKU không nhập thêm hàng trong thời gian kiểm thử, sau mỗi transaction giữ hoặc xác nhận bán hàng đã commit, tổng số lượng `available + reserved + sold` phải bằng `initialTotal`; đồng thời mọi đại lượng đều không âm.

Ký hiệu hóa:

```text
Với mọi SKU s, tại các mốc trạng thái đã commit:
  available(s) >= 0
  reserved(s)  >= 0
  sold(s)      >= 0
  available(s) + reserved(s) + sold(s) = initialTotal(s)

Giả thiết: không bổ sung/hủy bỏ hàng trong khoảng quan sát;
          mỗi đơn vị hàng thuộc đúng một trong ba trạng thái.
```

Điều kiện trên **chỉ chính xác khi mô hình tồn kho thực sự dùng ba ngăn số lượng**. Nếu dự án quản lý tồn bằng ledger, snapshot, đơn vị kho hoặc cơ chế backorder khác, cần diễn đạt bất biến theo mô hình đó. Test không được tự áp đặt một công thức không thuộc hợp đồng nghiệp vụ.

### Phân biệt ba kiểu quy tắc

| Loại | Ví dụ | Khi nào kiểm tra? | Cách kiểm tra |
| --- | --- | --- | --- |
| **Safety invariant**: điều không được phép xảy ra | `available >= 0`, không có hai lần cấp quyền cho cùng một giao dịch | Sau từng điểm commit, kể cả khi lỗi/retry/concurrency | Đọc trạng thái nguồn và đối chiếu ràng buộc |
| **Quan hệ nhất quán tại transaction boundary** | Order `RESERVED` phải có reservation và outbox record cùng giao dịch | Ngay sau commit của service/database | SQL trên DB thật, kiểm tra các bảng liên quan |
| **Điều kiện hội tụ/eventual consistency** | Read model của consumer cuối cùng phản ánh đúng `orderVersion` đã phát | Sau khi thông điệp được xử lý, trong deadline đã thiết kế | Polling theo correlation ID/version; xác minh hệ thống đích |

Không được gọi việc “ngay sau HTTP 201, mọi consumer đều nhìn thấy đơn” là bất biến nếu kiến trúc sử dụng message bất đồng bộ. Trạng thái nhất thời chưa đồng bộ có thể **hợp lệ**; trạng thái sai sau khi xử lý hoàn tất hoặc sau deadline cam kết mới là vi phạm cần điều tra.

## 3. Khảo sát luồng nghiệp vụ xuyên nhiều thành phần

Giả sử một hệ thống bán hàng đơn giản có:

1. `Order API` nhận yêu cầu đặt hàng mang `idempotencyKey`.
2. `OrderService` phối hợp giữ hàng thông qua `InventoryService`.
3. PostgreSQL lưu `orders`, `reservations`, `inventory` và `outbox_events`. Các ghi này nằm trong **một transaction database** ở ví dụ chính.
4. `Outbox relay` đọc sự kiện đã commit và gửi `OrderReserved` đến Kafka.
5. `OrderProjectionConsumer` đọc sự kiện và cập nhật `order_read_model` dùng cho truy vấn.
6. `PaymentClient` có thể gọi dịch vụ thanh toán ngoài ở một bước riêng; không giả định có transaction ACID chung với provider.

```mermaid
flowchart LR
    Test["JUnit / REST client"] -->|"POST /orders"| API["Order API"]
    subgraph APP["Ứng dụng Spring Boot"]
        API --> Order["OrderService"]
        Order --> Inventory["InventoryService"]
        Order --> Repo["OrderRepository"]
        Order --> Outbox["OutboxWriter"]
        Relay["Outbox relay"]
        Consumer["OrderProjectionConsumer"]
    end
    Inventory -->|"SQL"| DB[("PostgreSQL: inventory,<br/>reservations, orders, outbox")]
    Repo --> DB
    Outbox --> DB
    Relay -->|"đọc bản ghi đã commit"| DB
    Relay -->|"produce"| Kafka["Kafka Testcontainers"]
    Kafka -->|"consume"| Consumer
    Consumer -->|"cập nhật"| ReadModel[("Read model")]
    Order -.->|"bước thanh toán riêng"| Payment["Payment HTTP client<br/>→ stub/sandbox"]
```

**Ranh giới quan trọng:** nếu InventoryService nằm ở một microservice và database khác, các thao tác không còn tự động thuộc một transaction PostgreSQL. Khi đó, các bất biến phải được thiết kế lại quanh reservation protocol, trạng thái trung gian, idempotency và compensation. Tên service không quyết định tính atomic; **ranh giới tài nguyên và transaction thực** mới quyết định.

## 4. Xác định bất biến theo từng trạng thái

### 4.1. Dữ liệu nền tảng của ví dụ

Giả sử các đối tượng có những trường tối thiểu sau:

| Nguồn | Trường quan trọng | Vai trò |
| --- | --- | --- |
| `inventory` | `sku`, `initial_total`, `available`, `reserved`, `sold` | Nguồn kiểm chứng số lượng hàng |
| `orders` | `id`, `idempotency_key`, `sku`, `quantity`, `status` | Trạng thái đặt hàng và khóa chống gửi lặp |
| `reservations` | `order_id`, `sku`, `quantity` | Liên hệ giữa đơn và lượng hàng đã giữ |
| `outbox_events` | `event_id`, `order_id`, `event_type`, `aggregate_version` | Ý định phát sự kiện được commit cùng dữ liệu nghiệp vụ |
| `order_read_model` | `order_id`, `version`, `status` | Trạng thái materialized/projection được consumer duy trì |
| Provider thanh toán | `providerReference`, trạng thái giao dịch | Thông tin phía ngoài, cần quy tắc reconciliation riêng |

Đây là **schema giả định để giải thích**, không phải schema bắt buộc của mọi hệ thống.

### 4.2. Những bất biến cần theo dõi

| Mã | Phát biểu | Nơi kiểm chứng | Điểm quan sát |
| --- | --- | --- | --- |
| **INV-01** | `available >= 0`, `reserved >= 0`, `sold >= 0` và tổng không đổi khi không có nhập/xuất kho ngoài quy trình | PostgreSQL `inventory` | Sau mỗi commit |
| **INV-02** | Một `idempotencyKey` cho cùng payload chỉ có một đơn nghiệp vụ, một reservation và một event tương ứng | `orders` + `reservations` + `outbox_events` | Sau retry request |
| **INV-03** | Nếu order ở trạng thái `RESERVED`, tồn tại reservation đúng `sku` và `quantity`; bản ghi outbox được tạo cùng commit | Các bảng giao dịch | Sau HTTP thành công và commit |
| **INV-04** | Với yêu cầu bị từ chối vì thiếu hàng, không được tạo reservation/order thành công và lượng tồn không đổi | API + PostgreSQL | Sau response từ chối |
| **INV-05** | Cùng một `eventId` được giao lại không làm consumer áp dụng tác dụng phụ nghiệp vụ hai lần | Consumer + read model/ledger đích | Sau khi xử lý retry |
| **INV-06** | Sau khi event version `v` đã xử lý thành công, read model không được lùi về phiên bản nhỏ hơn; cuối cùng phản ánh `v` hoặc phiên bản mới hơn | Kafka + read model | Sau hội tụ, có deadline |

Một “tính bất biến xuyên nhiều thành phần” có thể được tách thành **các bảo đảm cục bộ** và **quan hệ giữa những bảo đảm**. Ví dụ, `INV-03` đặt yêu cầu nguyên tử lên order/reservation/outbox trong cùng database. `INV-06` đặt yêu cầu cập nhật có thứ tự lên Kafka consumer và read model. Sự kết hợp của chúng tạo ra một hành trình nghiệp vụ có thể tin cậy.

### 4.3. Phân biệt quy tắc “luôn đúng” và “cuối cùng đúng”

Xét hai thời điểm:

```text
T0: HTTP POST /orders bắt đầu
T1: transaction DB commit (order + reservation + outbox)
T2: HTTP 201 được trả
T3: relay đọc outbox và publish lên Kafka
T4: consumer commit hiệu ứng lên read model

INV-01, INV-02, INV-03: kiểm chứng sau T1.
INV-06: chỉ được yêu cầu sau T4, hoặc cuối cùng đúng trong
        thời hạn hội tụ của test tính từ sự kiện đã commit.
```

Trong thực tế, `T2` có thể xảy ra trước `T3`/`T4`. Nếu service crash sau `T1` và trước khi gửi response, client có thể không biết request đã hoàn tất rồi gửi lại: vì thế `INV-02` là bảo đảm nghiệp vụ thiết yếu, không chỉ là tối ưu kỹ thuật.

**Không hứa “exactly once delivery” chỉ vì đã sử dụng Kafka.** Broker/consumer có thể nhận/giao lại theo cơ chế retry. Bất biến cần là **hiệu ứng nghiệp vụ idempotent**: ví dụ một event chỉ làm tăng quyền lợi một lần, dựa trên `eventId` có unique constraint hoặc bảng processed-events.

## 5. Từ bất biến đến kịch bản tích hợp

### Bước 1: Chọn hành trình nghiệp vụ và kết quả bên ngoài

Ví dụ:

> Khi khách hàng đặt 2 sản phẩm từ SKU đang có 3 đơn vị, API trả thành công; sau commit tồn khả dụng là 1, lượng giữ là 2, chỉ có một đơn và một sự kiện outbox.

Đây là một kịch bản quan sát được từ API đến database thật. Kịch bản bổ sung sẽ xác minh từ outbox qua Kafka đến projection.

### Bước 2: Liệt kê biến gây thay đổi quy tắc

Các biến điển hình:

- Số lượng đầu vào: dương, bằng 0, âm, vừa đủ, vượt quá tồn.
- Trạng thái tài nguyên: còn hàng, hết hàng, tồn thay đổi trước lúc commit.
- Khóa nghiệp vụ: request lần đầu, replay cùng key/cùng payload, tái sử dụng key với payload khác.
- Thời điểm: request đồng thời, timeout sau commit, relay trễ, consumer xử lý lại.
- Lỗi tích hợp: database constraint violation, transaction rollback, broker tạm thời không sẵn sàng, provider HTTP trả 5xx.

### Bước 3: Xác định điểm kiểm tra và nguồn sự thật

Không dừng ở `verify(repository.save(...))`. Nếu quan hệ tồn kho nằm trong PostgreSQL, dùng SQL hoặc repository thật đọc lại dữ liệu sau commit. Nếu mục tiêu là event đến Kafka, một bản ghi outbox **chưa đủ**: cần consumer thử nghiệm hoặc hiệu ứng downstream. Nếu mục tiêu là thanh toán thực, stub HTTP có thể xác minh request của ứng dụng nhưng **không chứng minh** provider đã chấp thuận.

### Bước 4: Thiết kế bộ kịch bản có sức phát hiện lỗi

| Kịch bản | Kích hoạt | Bất biến cần giữ | Assertion chính |
| --- | --- | --- | --- |
| **S1. Đặt hàng thành công** | Tồn 3, đặt 2 | INV-01, INV-03 | Đơn `RESERVED`, reservation 2, tồn khả dụng 1, outbox 1 |
| **S2. Thiếu hàng** | Tồn 1, đặt 2 | INV-01, INV-04 | Response từ chối, không tăng reservation; tổng tồn giữ nguyên |
| **S3. Replay request** | Hai request cùng key, cùng payload | INV-02 | Một order/reservation/outbox, không trừ tồn lần thứ hai |
| **S4. Key trùng nhưng payload khác** | Cùng key, thay SKU/quantity | Hợp đồng idempotency không bị phá | Bị từ chối theo mã lỗi đã quy ước; trạng thái cũ không đổi |
| **S5. Tranh chấp đồng thời** | Tồn 1, hai key khác cùng đặt 1 | INV-01 | Tối đa một request thành công; tồn không âm, không oversell |
| **S6. DB fail trước commit** | Tiêm lỗi lưu reservation hoặc outbox | INV-03 | Transaction rollback mọi ghi cùng nhóm; không có order `RESERVED` mồ côi |
| **S7. Relay publish trễ** | Outbox đã commit, Kafka tạm thời chưa có message | INV-03, INV-06 | DB đúng ngay; projection hội tụ sau khi relay hoạt động |
| **S8. Consumer nhận lặp** | Phát lại cùng `eventId` | INV-05 | Tác dụng phụ chỉ được áp dụng một lần |
| **S9. Sự kiện đảo thứ tự** | Version `v+1` đến trước `v` | INV-06 | Projection không bị lùi về trạng thái cũ |

Các mã response và tên trạng thái là **ví dụ hợp đồng**. Khi triển khai thật, thống nhất chúng với API/Domain của dự án thay vì sao chép máy móc.

## 6. Ví dụ kiểm thử HTTP → service → PostgreSQL với Spring Boot

Để cô lập phạm vi, giả sử:

- `POST /orders` trả `201 Created` nếu giữ hàng mới thành công, và `200 OK` khi replay nguyên vẹn cùng `idempotencyKey`.
- `InventoryService`, `OrderService`, repository và outbox writer sử dụng cùng PostgreSQL transaction.
- Các bảng có cấu trúc như phần 4; `orders.idempotency_key` và `outbox_events.event_id` có unique constraint thích hợp.
- Relay Kafka được **tắt bằng property test của ứng dụng** cho kịch bản chỉ kiểm tra transaction; cần một bộ test messaging riêng.
- Mỗi test tạo `sku` và `idempotencyKey` mới, dọn fixture theo khóa riêng khi kết thúc.

Mục đích của ví dụ là trình bày cách đặt **assertion xuyên bảng sau commit**. Đoạn code cần điều chỉnh endpoint, DTO, tên bảng/cột, property và migration theo repository thực tế.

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
import org.springframework.test.context.TestPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@TestPropertySource(properties = "app.outbox-relay.enabled=false")
class OrderReservationInvariantIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    @Test
    void replaySameCommandDoesNotReserveStockTwice() {
        String sku = "SKU-" + UUID.randomUUID();
        String requestKey = UUID.randomUUID().toString();

        jdbc.update("""
                insert into inventory
                  (sku, initial_total, available, reserved, sold)
                values (?, ?, ?, ?, ?)
                """, sku, 3, 3, 0, 0);

        try {
            Map<String, Object> command = Map.of(
                    "sku", sku,
                    "quantity", 2,
                    "idempotencyKey", requestKey);

            // Hai HTTP request thật đi qua Spring service và PostgreSQL.
            var created = http.postForEntity("/orders", command, Map.class);
            var replay = http.postForEntity("/orders", command, Map.class);

            assertThat(created.getStatusCode())
                    .isEqualTo(HttpStatus.CREATED);
            assertThat(replay.getStatusCode())
                    .isEqualTo(HttpStatus.OK);
            assertThat(created.getBody()).isNotNull();
            assertThat(replay.getBody()).isNotNull();
            assertThat(created.getBody().get("orderId"))
                    .isEqualTo(replay.getBody().get("orderId"));

            // INV-01: không âm và bảo toàn lượng tồn của SKU.
            Map<String, Object> stock = jdbc.queryForMap("""
                    select initial_total, available, reserved, sold
                    from inventory where sku = ?
                    """, sku);
            int initial = ((Number) stock.get("initial_total")).intValue();
            int available = ((Number) stock.get("available")).intValue();
            int reserved = ((Number) stock.get("reserved")).intValue();
            int sold = ((Number) stock.get("sold")).intValue();

            assertThat(available).isGreaterThanOrEqualTo(0);
            assertThat(reserved).isGreaterThanOrEqualTo(0);
            assertThat(sold).isGreaterThanOrEqualTo(0);
            assertThat(available + reserved + sold).isEqualTo(initial);
            assertThat(available).isEqualTo(1);
            assertThat(reserved).isEqualTo(2);

            // INV-02: replay không tạo thêm đơn, giữ hàng hoặc outbox.
            Integer orderCount = jdbc.queryForObject("""
                    select count(*) from orders where idempotency_key = ?
                    """, Integer.class, requestKey);
            Integer reservationCount = jdbc.queryForObject("""
                    select count(*) from reservations r
                    join orders o on o.id = r.order_id
                    where o.idempotency_key = ?
                      and r.sku = ? and r.quantity = 2
                    """, Integer.class, requestKey, sku);
            Integer outboxCount = jdbc.queryForObject("""
                    select count(*) from outbox_events e
                    join orders o on o.id = e.order_id
                    where o.idempotency_key = ?
                      and e.event_type = 'OrderReserved'
                    """, Integer.class, requestKey);

            assertThat(orderCount).isEqualTo(1);
            assertThat(reservationCount).isEqualTo(1);
            assertThat(outboxCount).isEqualTo(1);
        } finally {
            // Cleanup theo fixture; production schema có thể cần thứ tự
            // xóa khác nếu tồn tại thêm khóa ngoại hoặc downstream worker.
            jdbc.update("""
                    delete from outbox_events where order_id in
                    (select id from orders where sku = ?)
                    """, sku);
            jdbc.update("delete from reservations where sku = ?", sku);
            jdbc.update("delete from orders where sku = ?", sku);
            jdbc.update("delete from inventory where sku = ?", sku);
        }
    }
}
```

**Những điểm cần hiểu:**

- `@SpringBootTest(RANDOM_PORT)` khởi động HTTP server; response được trả từ luồng xử lý request thực. `@ServiceConnection` cung cấp thông tin PostgreSQL container cho Spring Boot (3.1+).
- Kiểm tra nhiều bảng bằng `JdbcTemplate` là quan sát **trạng thái thực trong database**, khác với xác minh một method của mock đã được gọi.
- Kiểm tra `created.orderId == replay.orderId` là phần hợp đồng trả về, còn đếm rows và kiểm tra lượng tồn mới chứng minh được tránh tác dụng phụ lặp.
- `@TestPropertySource` chỉ có hiệu lực nếu ứng dụng thực sự định nghĩa property `app.outbox-relay.enabled` và dùng nó để tắt worker. Đây là **tên property giả định**; khi áp dụng cần thay đúng cấu hình thực.
- Dữ liệu sinh bằng UUID giúp tránh trùng khóa nhưng vẫn cần cleanup. Nếu worker bất đồng bộ còn chạy, phải đảm bảo nó đã dừng hoặc hoàn thành trước khi xóa, hoặc dùng schema/database cô lập.
- Test này chứng minh **outbox row tồn tại sau commit**, chưa chứng minh message được publish/consume trên Kafka.

### Cẩn thận với `@Transactional` trên test HTTP

Khi test dùng HTTP server cổng ngẫu nhiên, giao dịch của request diễn ra trên thread/transaction phía server. Gắn `@Transactional` cho method JUnit không tự rollback dữ liệu đã được server commit. Vì vậy cleanup bằng transaction ở phía test hoặc cơ chế reset dữ liệu phải được thiết kế riêng; không được dựa vào rollback mặc định. Với test repository chạy đồng bộ trên cùng thread trong Spring TestContext, cơ chế rollback có thể khác.

## 7. Kiểm chứng khi có cạnh tranh đồng thời

Một bất biến như “không bán quá tồn” thường **chỉ bị phá khi hai request chạy cùng lúc**. Test tuần tự không đủ để phát hiện lỗi `read → check → write` thiếu khóa hoặc thiếu cập nhật có điều kiện.

Thiết kế kịch bản `S5`:

1. Seed một SKU có `available = 1`.
2. Tạo hai `idempotencyKey` **khác nhau**, mỗi request đặt 1 sản phẩm.
3. Dùng `CountDownLatch` hoặc một barrier để hai worker bắt đầu HTTP request gần đồng thời; chạy nhiều vòng với fixture mới nếu cần tăng cơ hội đụng độ.
4. Chờ cả hai response trong timeout có giới hạn; đối chiếu **đúng một thành công** và một bị từ chối do thiếu hàng/theo hợp đồng.
5. Quan sát database sau khi cả hai request kết thúc: `available == 0`, tổng `reserved == 1`, đúng một order thành công, không có giá trị âm hay reservation mồ côi.

Ví dụ thực thi đồng thời (đoạn minh họa nằm trong một test có `http`, `sku`, fixture và cleanup đã chuẩn bị):

```java
var start = new java.util.concurrent.CountDownLatch(1);
var executor = java.util.concurrent.Executors.newFixedThreadPool(2);
try {
    var requestA = executor.submit(() -> {
        start.await();
        return http.postForEntity("/orders",
                Map.of("sku", sku, "quantity", 1,
                       "idempotencyKey", UUID.randomUUID().toString()),
                Map.class);
    });
    var requestB = executor.submit(() -> {
        start.await();
        return http.postForEntity("/orders",
                Map.of("sku", sku, "quantity", 1,
                       "idempotencyKey", UUID.randomUUID().toString()),
                Map.class);
    });
    start.countDown();
    var a = requestA.get(10, java.util.concurrent.TimeUnit.SECONDS);
    var b = requestB.get(10, java.util.concurrent.TimeUnit.SECONDS);
    // Assert trạng thái HTTP theo hợp đồng: một thành công, một bị từ chối.
    // Sau đó truy vấn DB thật để assert tồn và reservation đúng một lần.
} finally {
    executor.shutdownNow();
}
```

**Lưu ý:** Đoạn minh họa tương thích Java 17. Với test có request còn chạy, nên thiết kế shutdown và thời hạn chờ kết thúc worker trong `finally` theo chiến lược của dự án. Dù hai request được phát gần nhau, test đồng thời không bảo đảm tái hiện mọi interleaving. Cần kết hợp chiến lược khóa/optimistic locking hoặc câu SQL cập nhật có điều kiện (ví dụ `UPDATE ... WHERE available >= ?`), ràng buộc DB và test chịu tải/concurrency chuyên biệt cho rủi ro quan trọng.

## 8. Kiểm chứng bất biến khi có messaging và eventual consistency

Phạm vi tiếp theo của ví dụ là:

```text
PostgreSQL transaction commit
    -> outbox relay đọc event
    -> Kafka broker nhận record
    -> consumer xử lý
    -> order_read_model phản ánh trạng thái cuối
```

Để kiểm chứng `INV-05`/`INV-06`, cần một bài integration test riêng với PostgreSQL/Kafka thật (có thể qua Testcontainers), bật relay và consumer thật hoặc consumer test đúng mục tiêu. Với mỗi sự kiện, dùng `eventId`, `aggregateId`, `aggregateVersion` để phân biệt:

- **Cùng event nhận lại:** không lặp tác dụng phụ nghiệp vụ.
- **Event đến trễ:** read model vẫn hội tụ trong deadline cho phép.
- **Event cũ sau event mới:** version trên projection không lùi về giá trị cũ.
- **Relay thất bại rồi chạy lại:** outbox row không bị mất; cuối cùng record vẫn tới broker nếu hệ thống phục hồi.

Kiểm chứng hội tụ nên dùng polling theo trạng thái, không dùng chờ cố định:

```java
// Trong test đã cấu hình relay, consumer và orderId/eventVersion.
await()
    .atMost(Duration.ofSeconds(15))
    .untilAsserted(() -> {
        Integer version = jdbc.queryForObject("""
                select version from order_read_model where order_id = ?
                """, Integer.class, orderId);
        assertThat(version).isGreaterThanOrEqualTo(eventVersion);
    });
```

Đoạn minh họa trên dùng Awaitility; cần import/fixture phù hợp và có bản ghi projection khi truy vấn. Trong ứng dụng thực, nếu projection có thể chưa tồn tại, nên để truy vấn trả `Optional`/danh sách trống rồi assert trong `untilAsserted` thay vì che mất nguyên nhân khi `queryForObject` không có row.

### Bảo đảm “xử lý một lần” là gì?

Messaging thường có tình huống **at-least-once delivery**. Nếu consumer xử lý event `OrderReserved` hai lần, ứng dụng phải khiến hiệu ứng của event **idempotent** (ví dụ nhờ unique constraint trên `processed_event_id` kết hợp transaction cập nhật dữ liệu đích). Test nên gửi cùng `eventId` ít nhất hai lần, rồi kiểm tra số hàng ledger/số lượng điểm thưởng/quyền lợi thực tế chỉ tăng một lần.

Không nên chỉ `verify(consumer.handle())` được gọi một lần: broker hoàn toàn có thể giao lại sự kiện và consumer có thể được gọi nhiều lần mà hệ thống vẫn đúng. **Điều phải bất biến là tác dụng phụ nghiệp vụ**, không nhất thiết là số lần một handler được kích hoạt.

## 9. Khi bất biến trải qua nhiều database hoặc hệ thống bên ngoài

Ví dụ một đơn hàng chỉ được `CONFIRMED` sau khi nhà cung cấp thanh toán thực sự chấp thuận. Payment provider có trạng thái riêng, đơn hàng ở database nội bộ và Kafka chuyển sự kiện. Không tồn tại transaction PostgreSQL đơn giản bao trùm tất cả.

Trong kiến trúc bất đồng bộ/Saga, cần nêu rõ các trạng thái trung gian hợp lệ như:

```text
PENDING_PAYMENT
    ├── provider chấp thuận --> PAYMENT_AUTHORIZED --> CONFIRMED
    ├── provider từ chối   --> PAYMENT_REJECTED
    └── kết quả chưa rõ    --> PAYMENT_UNKNOWN --> retry/reconcile
```

Thay vì đặt bất biến sai kiểu “mọi lúc order.status và provider.status phải giống nhau”, hãy viết quy tắc có tiền đề:

> Một đơn `CONFIRMED` phải có bằng chứng thanh toán hợp lệ liên kết đúng `orderId`; request thanh toán lặp không được tạo quá một hiệu ứng thu tiền theo hợp đồng; khi trạng thái provider chưa rõ, hệ thống không tự khẳng định đã thanh toán.

Để test quy tắc này:

- Dùng **HTTP stub** khi kiểm tra cách payment client tạo request, xử lý timeout, retry và kết quả bất định; giả lập riêng tình huống provider đã xử lý nhưng response bị mất.
- Dùng **sandbox/contract verification** khi cần xác minh provider thật chấp nhận cấu trúc request, khóa idempotency và trả về trạng thái đúng.
- Dùng **database thật** để kiểm chứng order, payment attempt và trạng thái reconciliation/compensation đã commit.
- Chỉ assert **giá trị đã được đồng bộ theo mốc được xác định**, không giả định hệ thống phân tán có atomic commit giữa provider và database.

Nếu failure sau khi provider đã chấp thuận mà trước khi ứng dụng lưu kết quả, hệ thống có thể tạm ở `PAYMENT_UNKNOWN`. Lúc này bất biến cần bảo vệ trước hết là **không xác nhận sai và không thu tiền trùng**, còn điều kiện tiến triển là sau reconcile phải về trạng thái nhất quán theo quyết định nghiệp vụ.

## 10. Chiến lược fixture, transaction và cô lập dữ liệu cho test bất biến

Các invariant test thường đọc nhiều bảng và chạy qua cả API lẫn worker, nên dữ liệu chuẩn bị cần có quy ước rõ:

| Nhu cầu | Thiết kế gợi ý | Lỗi có thể xảy ra nếu bỏ qua |
| --- | --- | --- |
| Dữ liệu riêng của mỗi test | `sku`, `requestKey`, `eventId`, `correlationId` duy nhất | Replay dữ liệu từ lần chạy trước tạo pass/fail sai |
| Ràng buộc từ DB | Migration thật, unique/foreign/check constraint đúng môi trường | Test pass dù dữ liệu mồ côi hoặc trùng lặp được lưu |
| Quan sát sau commit | Gọi HTTP trên server thật, đọc DB sau response hoặc dùng polling khi cần | Nhìn thấy trạng thái uncommitted hoặc tưởng rollback xảy ra |
| Bất đồng bộ | Event key riêng, consumer group/topic được cô lập phù hợp, deadline rõ | Đọc nhầm event, race condition, flaky |
| Cleanup | Xóa theo thứ tự khóa ngoại, truncate/schema riêng hoặc DB riêng theo test | Test phụ thuộc thứ tự, rò dữ liệu, xung đột khi chạy song song |
| Tiêm lỗi | Đặt lỗi tại đúng bước (transaction commit, outbox relay, broker, HTTP client) | Kịch bản lỗi không đi qua đường thực, không bắt được rollback/retry sai |
| Cạnh tranh | Barrier để phát request gần đồng thời, giới hạn timeout và theo dõi kết quả từng request | Bỏ sót race condition hoặc test treo CI |
| Quan sát | Log `requestKey`/`eventId`, HTTP status, bản ghi thay đổi, consumer offset khi phù hợp | Không xác định được ranh giới nào phá bất biến |

Trong CI, phân biệt **thất bại của bất biến** với **hỏng môi trường**: ví dụ container chưa chạy, migration chưa áp dụng, sandbox mất mạng. Cả hai đều cần báo cáo, nhưng quyết định sửa lỗi khác nhau. Tránh tăng timeout tùy tiện để che một lỗi hội tụ không được chẩn đoán.

## 11. Các lỗi tư duy thường gặp

| Sai lầm | Vì sao không đủ | Cách kiểm tra đúng hơn |
| --- | --- | --- |
| Kiểm tra mỗi `HTTP 201` rồi kết luận giữ hàng đúng | Server có thể trả thành công khi reservation không lưu hoặc lưu trùng | Đối chiếu order, reservation và inventory sau commit |
| Kiểm tra duy nhất một bản ghi order | Vẫn có thể giảm tồn hai lần hoặc phát hai event | Kiểm tra *quan hệ* giữa các nguồn dữ liệu |
| Dùng mock repository để kiểm tra unique constraint | Mock không thực thi ràng buộc SQL | Database thực với schema/migration tương ứng |
| Coi outbox row là event Kafka đã giao | Relay có thể lỗi hoặc publish chưa thành công | Broker/consumer test riêng, polling đến điểm nhận |
| Đòi read model cập nhật ngay sau HTTP response | Eventual consistency cho phép trễ hợp lệ | Xác định deadline và mốc kết thúc xử lý |
| Mong mọi handler chỉ được gọi một lần | Retry có thể gọi lại handler hợp lệ | Assert hiệu ứng nghiệp vụ idempotent |
| Dùng một khóa giống nhau cho mọi test | Dữ liệu các vòng chạy trộn lẫn | Định danh/correlation riêng và cleanup |
| Coi mock của payment provider là bằng chứng giao dịch thật | Stub chỉ thể hiện kỳ vọng của ứng dụng | Contract verification hoặc sandbox khi cần |
| Giữ một invariant mà không nêu giả thiết | Công thức bảo toàn sai khi có nhập hàng/điều chỉnh | Ghi rõ phạm vi thời gian, nghiệp vụ và dữ liệu áp dụng |
| Đo concurrency bằng hai request tuần tự | Không kích hoạt đường đua cập nhật tồn | Phát gần đồng thời, đọc lại DB và kiểm tra constraint |

## 12. Bài tập áp dụng: ví điểm thưởng sau thanh toán

**Bối cảnh:** Payment API phát `PaymentCaptured` lên Kafka; `LoyaltyConsumer` nhận sự kiện và ghi `points_ledger` vào PostgreSQL. Khách hàng được 10 điểm cho mỗi giao dịch thanh toán hợp lệ, nhưng sự kiện có thể bị phát/giao lại.

**Yêu cầu:** Phát biểu hai bất biến và thiết kế kịch bản tích hợp.

**Một lời giải mẫu:**

**Bất biến A — không thưởng trùng:**

```text
Với mỗi paymentId hợp lệ:
  count(points_ledger where payment_id = paymentId
        and reason = 'PAYMENT_REWARD') <= 1

Khi event đã được xử lý thành công:
  count(...) = 1
  sum(points for paymentId) = 10
```

**Bất biến B — không thưởng nếu không đủ điều kiện:**

```text
Với paymentId bị từ chối/hủy và chưa từng captured hợp lệ:
  count(points_ledger where payment_id = paymentId
        and reason = 'PAYMENT_REWARD') = 0
```

**Kịch bản kiểm thử:**

1. Chạy Kafka và PostgreSQL thật qua Testcontainers; bật consumer thật.
2. Gửi hai lần cùng `PaymentCaptured` với một `eventId` và `paymentId`; đợi consumer hoàn tất có deadline.
3. Truy vấn `points_ledger`; xác minh đúng một record và 10 điểm, kể cả khi message được xử lý lại.
4. Gửi sự kiện `PaymentRejected` cho một `paymentId` mới; xác minh không có điểm thưởng mới.
5. Gửi hai event `PaymentCaptured` có `eventId` khác nhau nhưng cùng `paymentId`. Nếu nghiệp vụ quy định mỗi giao dịch chỉ thưởng một lần, bất biến phải chặn trùng **theo paymentId**, không chỉ eventId.
6. Dọn dữ liệu test và reset consumer state theo mô hình cô lập của dự án.

**Câu hỏi nâng cao:** Nếu cùng một `paymentId` có sự kiện cập nhật phiên bản `v2` đến trước `v1`, bất biến nào bảo vệ trạng thái? Trả lời: cần quy tắc version/ordering để xử lý message cũ một cách có chủ đích, không được để projection áp dụng `v1` làm lùi trạng thái đã cập nhật bởi `v2`.

## 13. Checklist thiết kế bất biến trước khi viết test

- [ ] Quy tắc được viết thành mệnh đề có **đối tượng, tiền đề, điểm quan sát và nguồn dữ liệu** rõ ràng.
- [ ] Tôi đã ghi các giả thiết của mô hình (ví dụ không restock, transaction dùng chung DB, đơn vị số lượng).
- [ ] Tôi phân biệt ràng buộc cần đúng sau commit với điều kiện hội tụ của hệ thống bất đồng bộ.
- [ ] Tôi có kịch bản thành công, thất bại, replay, cạnh tranh và retry phù hợp với rủi ro.
- [ ] Assertions kiểm tra **quan hệ và tổng hợp trạng thái xuyên thành phần**, không chỉ method invocation.
- [ ] Nơi cần kiểm tra SQL/constraint, tôi chạy DB thật và migration thực.
- [ ] Nơi cần chứng minh delivery, tôi quan sát broker/consumer hoặc tác dụng phụ downstream thật.
- [ ] Tôi dùng `idempotencyKey`, `eventId` và `correlationId` đúng mục đích, không đánh đồng các khóa.
- [ ] Test bất đồng bộ sử dụng polling có deadline và điều kiện dừng có thể quan sát.
- [ ] Tôi xác định cleanup, transaction, thứ tự ghi và cách cô lập test chạy song song.
- [ ] Test bên ngoài dùng stub/sandbox đúng ranh giới và không suy diễn các bảo đảm chưa được kiểm chứng.
- [ ] Khi một invariant thất bại, báo cáo đủ thông tin để tìm được bước phá vỡ quy tắc.

## Ghi nhớ

Thiết kế integration test từ **bất biến nghiệp vụ** giúp kiểm chứng điều hệ thống thực sự phải bảo vệ: không bán quá hàng, không tạo tác dụng phụ trùng, không để dữ liệu giao dịch thiếu quan hệ, và cuối cùng đưa trạng thái bất đồng bộ về đúng kết quả. Hãy xác định rõ **khi nào** quy tắc phải đúng, **thành phần nào** là nguồn sự thật và **bằng chứng nào** chứng minh nó. Sau đó dùng JUnit, Spring TestContext, PostgreSQL/Kafka Testcontainers, fixture và transaction để biến quy tắc thành kịch bản kiểm thử tái lập được trong CI.
