# Nhất quán cuối cùng và cách đặt điều kiện chờ có giới hạn

## 1. Vì sao một integration test có thể đỏ dù hệ thống chạy đúng?

Trong chương **Nhất quán phân tán** thuộc module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, chúng ta học thiết kế kiểm thử tích hợp để xác minh tương tác thực giữa API, service, database, messaging và các phụ thuộc bên ngoài. JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu giúp tạo bộ kiểm thử ổn định trong CI. Một trong những thách thức lớn nhất xuất hiện khi các thành phần **không cập nhật dữ liệu cùng một thời điểm**.

Giả sử API tạo đơn hàng thực hiện:

1. Ghi đơn hàng vào PostgreSQL trong transaction.
2. Ghi một outbox event cùng transaction.
3. Trả HTTP `201 Created` sau khi transaction commit.
4. Publisher sau đó đọc outbox và gửi message vào Kafka.
5. Consumer nhận message, cập nhật bảng `order_summaries` dùng cho truy vấn.

Ngay sau HTTP `201`, bản ghi ở bảng `orders` đã được commit nhưng `order_summaries` **có thể vẫn chưa tồn tại**. Nếu integration test đọc projection ngay lập tức và assert kết quả luôn có mặt, test có thể đỏ tùy scheduling, network/broker và tốc độ consumer, kể cả khi hệ thống đang hoạt động đúng hợp đồng eventual consistency.

Ngược lại, thay assertion bằng `Thread.sleep(5000)` cũng không đúng:

- Nếu projection cập nhật sau 30 ms, test luôn phí gần 5 giây.
- Nếu CI chậm hơn 5 giây, test lại flaky.
- Nếu event thất lạc hoàn toàn, test chỉ chờ mù rồi thất bại với rất ít bằng chứng.
- Nếu row xuất hiện nhưng sai tenant, số tiền hoặc trạng thái, test có thể xanh giả vì chỉ kiểm tra `exists`.

**Mục tiêu bài học:** hiểu eventual consistency và giới hạn của nó; chọn một **điều kiện hội tụ quan sát được**; chờ điều kiện ấy bằng polling có deadline hữu hạn; thiết kế integration test thực với JUnit/Spring/Testcontainers; phân biệt timeouts, duplicate, out-of-order, retry, transaction visibility và lỗi nghiệp vụ.

> **Nguyên tắc cốt lõi:** không đợi một khoảng thời gian tùy ý để *hy vọng* hệ thống đã đúng. Hãy đợi **một trạng thái cụ thể cần đạt**, kiểm tra lặp lại theo khoảng lấy mẫu hợp lý và **dừng chắc chắn** khi hết ngân sách thời gian.

## 2. Nhất quán mạnh, nhất quán cuối cùng và độ trễ quan sát

### 2.1. Ba kết quả có thể xảy ra sau khi ghi

Đối với câu lệnh API:

```http
POST /api/orders
Content-Type: application/json

{"customerId":"C-42","totalMinor":1999}
```

trả:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{"orderId":"5af7b5db-24f1-4444-8d10-8a9758a04db1"}
```

Việc nhận `201` có thể có ba ý nghĩa khác nhau tùy hợp đồng:

| Kiểu hợp đồng | Sau `201` được bảo đảm điều gì? | Có thể đòi hỏi điều gì ngay lập tức? |
| --- | --- | --- |
| Ghi/đọc trong một transaction đồng bộ | Dữ liệu chính đã commit trước response | Đọc từ nguồn nhất quán phù hợp sẽ thấy dữ liệu đã commit. |
| Command commit, projection async | Command và outbox đã commit; projection sẽ được xử lý sau | Query từ command store thấy bản ghi; read model có thể còn cũ. |
| Chấp nhận xử lý async, ví dụ HTTP `202 Accepted` | Yêu cầu đã được tiếp nhận theo chính sách | Cần trạng thái tác vụ riêng để biết hoàn tất; không tự suy đã commit đơn hàng. |

**HTTP 201 không tự đồng nghĩa “mọi read model đã nhất quán”**. Đây là quyết định contract API. Nếu ứng dụng hứa read-your-writes ngay sau response, phải cung cấp cách đọc thích hợp (ví dụ đọc command store, session consistency token hoặc đồng bộ projection cho luồng đó), không tự sửa test thành eventual nếu hợp đồng cần đồng bộ.

### 2.2. Định nghĩa thực dụng của eventual consistency

Trong một hệ thống có cập nhật không đồng bộ, **eventual consistency** nghĩa là các bản sao/read model có thể tạm thời khác nguồn dữ liệu chính, nhưng **sẽ hội tụ** về trạng thái phù hợp **nếu không có cập nhật mới liên tục và các điều kiện vận hành cần thiết được thỏa** (message được lưu/chuyển, consumer còn xử lý, retry thành công, không có lỗi không phục hồi).

Điều này **không** có nghĩa:

- Mọi lần đọc đều đúng ngay sau ghi.
- Dữ liệu chắc chắn hội tụ trong đúng 100 ms.
- Có thể bỏ qua event bị mất hay poison message.
- Một test đợi đủ lâu thì hệ thống chắc chắn đúng.
- Mọi intermediate state đều được phép gây side effect nghiệp vụ nguy hiểm.

Một hệ thống có yêu cầu **bounded staleness** (ví dụ 99,9% projection theo kịp trong 3 giây) phải định nghĩa và đo thêm SLO đó. Eventual consistency một mình **không đưa ra cận trên hữu hạn** cho thời gian hội tụ.

### 2.3. Safety và liveness: hai loại khẳng định khác nhau

- **Safety:** điều không được phép xảy ra, ví dụ không bao giờ trả đơn hàng tenant B cho tenant A; consumer không cập nhật đơn đã thanh toán quay về `NEW` do event cũ.
- **Liveness:** điều cuối cùng phải xảy ra nếu thành phần hoạt động, ví dụ order đã commit cuối cùng xuất hiện trong read model.

Một test polling đến khi thấy row đúng chủ yếu chứng minh **liveness trong cửa sổ quan sát**. Nó không chứng minh mọi intermediate state đều an toàn; cần test riêng cho không lộ dữ liệu, không double charge, không áp dụng event stale, không phát message trái phép.

Một test assert “không bao giờ có dữ liệu sai trong 2 giây” chỉ kiểm tra **cửa sổ 2 giây**, không thể suy ra tính chất vĩnh viễn của một hệ thống phân tán.

## 3. Xác định đúng ranh giới thời gian và commit

```mermaid
sequenceDiagram
    participant API as REST / Order service
    participant DB as PostgreSQL: orders + outbox
    participant PUB as Outbox publisher
    participant K as Kafka
    participant CON as Projection consumer
    participant READ as Read model
    participant TEST as Integration test
    TEST->>API: POST createOrder
    API->>DB: BEGIN; INSERT orders + outbox
    API->>DB: COMMIT
    DB-->>API: Commit thành công
    API-->>TEST: 201 + orderId
    Note over TEST,READ: Read model có thể chưa có order
    loop Poll cho tới deadline
        TEST->>READ: Query order_summary(orderId)
        READ-->>TEST: Not found / old state
    end
    PUB->>DB: Read committed outbox
    PUB->>K: Publish OrderStateChanged
    K-->>CON: Deliver event
    CON->>READ: UPSERT summary trong transaction
    READ-->>CON: Commit
    TEST->>READ: Poll lại
    READ-->>TEST: State đúng theo contract
```

Hãy đặt tên các mốc:

| Mốc | Ý nghĩa | Có thể quan sát bằng gì? |
| --- | --- | --- |
| `T0` | Test bắt đầu gửi command | Trước khi gọi HTTP/service. |
| `Tcommit` | Transaction command store và outbox commit | API/service trả thành công sau transaction boundary hoặc quan sát connection độc lập. |
| `Tpublish` | Publisher gửi message vào Kafka | Broker record, producer acknowledgment, outbox state. |
| `Tconsume` | Consumer nhận/process message | Consumer logs/metrics, test probe hoặc instrumented handler. |
| `Tproject` | Read model commit thay đổi | Query từ connection độc lập nhìn thấy row và đúng giá trị. |
| `Tobserve` | Test polling quan sát được state đúng | Awaitility condition pass. |

Thông thường `Tcommit <= Tpublish <= Tconsume <= Tproject <= Tobserve` theo một luồng thành công. Trong thực tế, retry, batch, parallelism và việc xử lý out-of-order có thể khiến thứ tự của **các sự kiện khác nhau** phức tạp; sơ đồ chỉ biểu diễn **một** message.

Độ trễ quan sát là `Tobserve - Tcommit`, gồm độ trễ publish, broker, consumer, database visibility **và khoảng polling**. Đừng coi thời gian polling là thời gian xử lý thuần của consumer.

### 3.1. Outbox không tự làm DB và Kafka trở thành một transaction

Ghi `orders` và `outbox_events` **trong một transaction PostgreSQL** ngăn trạng thái “đơn đã commit nhưng không có ý định publish event” trong mô hình này. Tuy nhiên, publisher gửi Kafka ở thời điểm khác; không có **atomic commit giữa PostgreSQL và Kafka** chỉ nhờ đặt tên “outbox”.

Một publisher có thể:

1. Gửi Kafka thành công.
2. Crash trước khi đánh dấu outbox `published_at`.
3. Khởi động lại và publish **cùng event lần nữa**.

Vì thế outbox thường hỗ trợ at-least-once delivery với nguy cơ duplicate, còn consumer phải idempotent. Một test chỉ thấy event xuất hiện một lần trong điều kiện bình thường không chứng minh không bao giờ có duplicate.

### 3.2. Một sự kiện được producer ACK chưa chắc projection đã commit

Kafka producer `send(...).get(...)` thành công có thể chứng minh broker đã chấp nhận record theo cấu hình acknowledgment; nó **không** chứng minh consumer đã đọc, xử lý và commit projection.

Tương tự, một consumer đã poll event **không** chứng minh DB projection đã commit. Kiểm thử cần chọn ranh giới quan sát sát nhất với hợp đồng nghiệp vụ: nếu API GET đọc `order_summaries`, hãy quan sát **API GET hoặc projection database** đó.

## 4. Test oracle: điều kiện hội tụ nào mới thực sự có ý nghĩa?

Một điều kiện chờ tốt phải là một **predicate cụ thể**, có thể quan sát lặp lại, tránh side effect và không phụ thuộc timing của thread. Ví dụ:

```text
Đơn hàng với orderId = X phải có trong order_summaries,
customerId = C-42,
totalMinor = 1999,
status = NEW,
version = 1,
và chỉ có đúng một row ứng với orderId.
```

Điều kiện yếu:

```java
await().until(() -> repository.count() > 0);
```

Vì test có thể xanh nhờ dữ liệu của test khác, customer khác hoặc đơn cũ. Điều kiện vẫn yếu hơn mong muốn:

```java
await().until(() -> repository.existsById(orderId));
```

Nó chỉ chứng minh **có row**, chưa chứng minh amount/status/tenant đúng. Nếu consumer insert row mặc định sai rồi sửa lại sau, test có thể pass quá sớm.

Điều kiện tốt:

```java
await()
        .atMost(Duration.ofSeconds(20))
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() -> {
            OrderSummary summary =
                    findSummary(orderId).orElseThrow();

            assertThat(summary.customerId())
                    .isEqualTo(customerId);
            assertThat(summary.totalMinor())
                    .isEqualTo(1999L);
            assertThat(summary.status())
                    .isEqualTo("NEW");
            assertThat(summary.version())
                    .isEqualTo(1L);
        });
```

Mẫu trên minh họa Awaitility + AssertJ với helper `findSummary` và imports ở phần sau. `untilAsserted` thử lại assertion cho tới khi tất cả cùng đúng hoặc hết hạn. Nếu query có thể chưa thấy row, `orElseThrow()` làm iteration thất bại tạm thời; cần đảm bảo exception retry thực sự là tình trạng “chưa hội tụ”, **không phải lỗi DB/config nghiêm trọng** bị nuốt mãi.

### 4.1. Điều kiện phải được neo vào identity duy nhất

Tránh query bằng status chung như “ít nhất một order PAID”. Hãy dùng:

- `orderId`/`eventId` duy nhất được tạo ở chính test.
- Tenant/customer ID phù hợp.
- Phiên bản aggregate (`version`) hoặc timestamp monotonic theo contract.
- Giá trị nghiệp vụ chính xác (amount, status, owner).
- Cardinality và absence của duplicate side effects nếu đó là yêu cầu.

Một event đến muộn từ lần chạy trước có thể làm một điều kiện quá rộng pass giả. UUID riêng và database/schema isolation giúp tránh điều đó.

### 4.2. Quan sát API hay database?

| Đích quan sát | Chứng minh | Giới hạn |
| --- | --- | --- |
| Query `order_summaries` bằng JDBC | Consumer đã commit dữ liệu projection có thể đọc được từ DB | Chưa chứng minh API GET đọc đúng projection/cache. |
| Gọi HTTP `GET /api/orders/{id}` | Đường reader/controller trả state mong muốn | Có thể trả từ nguồn khác/cache; phải hiểu kiến trúc. |
| Consume Kafka record bằng test consumer | Event được broker phát ra và test consumer nhận | Chưa chứng minh production consumer/projection xử lý. |
| Query outbox `published_at` | Publisher đã cập nhật marker trong DB | Chưa chắc business consumer đã commit. |
| Đọc mock service request journal | Có outbound request tới stub | Không chứng minh remote provider thật đã xử lý. |

Nếu yêu cầu là “người dùng nhìn thấy order qua API GET”, integration test tốt nhất chờ **GET API trả đúng representation** và, khi có ích để chẩn đoán, quan sát thêm PostgreSQL/Kafka. Không chờ mỗi `published_at` rồi suy reader chắc chắn đã đúng.

### 4.3. Điều kiện kiểm thử phải phù hợp mô hình nghiệp vụ

Đơn hàng có thể đi `NEW → PAID → SHIPPED`. Nếu projection cập nhật nhanh, test đợi chính xác `NEW` **sau khi đã phát event PAID** có thể bị miss trạng thái trung gian hợp lệ. Khi contract chỉ đòi đạt tối thiểu version 2 và `PAID`, dùng predicate cho final state; khi cần kiểm tra chuỗi chuyển trạng thái, phải instrument/quan sát **event history** thay vì polling một bảng current state để bắt từng khoảnh khắc.

## 5. Vì sao `Thread.sleep` là anti-pattern trong eventual-consistency test?

Ví dụ không nên làm:

```java
orderService.createOrder(command);

Thread.sleep(3_000);

OrderSummary result = projectionRepository.findById(orderId)
        .orElseThrow();
assertThat(result.status()).isEqualTo("NEW");
```

Vấn đề:

1. **Không dựa vào điều kiện:** test ngủ 3 giây dù row đã đúng sau 25 ms.
2. **Đặt ngưỡng ngẫu nhiên:** không có căn cứ vì sao 3 giây đủ ở mọi runner.
3. **Flaky khi chậm:** database/container/JIT/Kafka rebalancing làm test đôi khi vượt mốc.
4. **Khó chẩn đoán:** test không nêu đã quan sát trạng thái gì trong thời gian chờ.
5. **Che lỗi:** tăng sleep lên 30 giây có thể giấu một consumer liên tục bị retry.

**Đợi điều kiện với deadline** giải quyết được phần lớn vấn đề:

```java
await("projection for " + orderId)
        .atMost(Duration.ofSeconds(20))
        .pollDelay(Duration.ZERO)
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() ->
                assertThat(loadSummary(orderId))
                        .hasValueSatisfying(summary ->
                                assertThat(summary.status())
                                        .isEqualTo("NEW")));
```

Test có thể hoàn tất sớm ngay khi điều kiện đúng, nhưng sẽ báo lỗi nếu deadline hết. Nó **không bảo đảm** hệ thống hội tụ trong 20 giây ở production; 20 giây chỉ là ngân sách quan sát của bài test trong môi trường CI này.

### 5.1. Awaitility là công cụ, không phải định nghĩa tính đúng

Awaitility giúp lặp lại assertion với timeout:

| Thành phần | Ý nghĩa | Điều dễ hiểu sai |
| --- | --- | --- |
| `atMost(20s)` | Deadline cho phép chờ điều kiện | Không phải thời gian trễ tối đa được chứng minh cho mọi vận hành. |
| `pollInterval(200ms)` | Tần suất đọc trạng thái | Không phải tốc độ consumer được cam kết. |
| `pollDelay(ZERO)` | Có thể kiểm tra lần đầu ngay | Không làm cho dữ liệu trở nên đồng bộ. |
| `untilAsserted(...)` | Chạy lại assertion cho tới khi pass | Không biến assertion yếu thành đúng. |
| `until(supplier, matcher)` | Chờ giá trị thỏa matcher | Supplier phải đọc trạng thái cần quan sát, không tạo side effect. |
| `failFast(...)` nếu dùng | Dừng khi có bằng chứng lỗi không thể phục hồi | Phải phân biệt lỗi terminal với trạng thái đang xử lý bình thường. |

Với test case bình thường, polling khoảng 100–500 ms và deadline vài giây tới vài chục giây có thể là điểm khởi đầu **minh họa**, không phải quy tắc chung. Chọn thông số theo SLO, môi trường CI, chi phí DB, consumer startup và mức độ rủi ro. Không đặt polling mỗi 1 ms khiến hàng trăm test bắn nhiều query vào database.

### 5.2. Chỉ retry trạng thái tạm thời, không nuốt mọi exception

Một assertion `findSummary(id).orElseThrow()` có thể thất bại tạm thời trước khi projector insert row. Nhưng nếu query gặp:

- Sai tên bảng vì migration không chạy.
- PostgreSQL bị shutdown.
- Không có quyền SELECT.
- Mapping schema/column sai.

thì kéo dài polling mà không báo nguyên nhân là **lỗi setup, không phải eventual consistency**. Tốt hơn là helper trả `Optional.empty()` khi **không có row**, còn các lỗi SQL/config khác phải nổi lên và được báo rõ:

```java
Optional<OrderSummary> findSummary(UUID id) {
    List<OrderSummary> rows = jdbc.query(
            "select order_id, customer_id, total_minor, status, version "
                    + "from order_summaries where order_id = ?",
            (rs, index) -> new OrderSummary(
                    rs.getObject("order_id", UUID.class),
                    rs.getObject("customer_id", UUID.class),
                    rs.getLong("total_minor"),
                    rs.getString("status"),
                    rs.getLong("version")),
            id);
    return rows.stream().findFirst();
}
```

Ví dụ minh họa dùng `JdbcTemplate` và một record `OrderSummary` được khai báo ở phần sau; query trả list rỗng khi row chưa tồn tại. Lỗi kết nối/SQL vẫn được Spring JDBC ném lên, giúp tách lỗi hạ tầng khỏi trạng thái **đang chờ**.

### 5.3. Tránh loop tự viết không có deadline

Không dùng:

```java
while (projectionRepository.findById(orderId).isEmpty()) {
    // Busy-wait vô hạn, tiêu CPU và có thể làm CI treo.
}
```

Nếu không dùng Awaitility, vẫn có thể viết polling với monotonic clock, deadline, interval và interruption handling cẩn thận. Nhưng tự viết dễ sai hơn về timeout, exception, ngủ giữa poll và chẩn đoán. Với Java integration tests, Awaitility thường rõ và gọn hơn.

## 6. Ví dụ xuyên suốt: command store, transactional outbox và projection

Ta mô hình hóa một ứng dụng quản lý order:

```mermaid
flowchart TB
    HTTP["POST /api/orders"] --> CMD["OrderApplicationService"]
    CMD --> TX["PostgreSQL transaction"]
    TX --> ORD[("orders")]
    TX --> OUT[("outbox_events")]
    OUT --> PUB["Outbox publisher"]
    PUB --> KAF[("Kafka topic: order.events")]
    KAF --> CON["OrderProjector consumer"]
    CON --> PTX["Independent DB transaction"]
    PTX --> DEDUP[("processed_events")]
    PTX --> PROJ[("order_summaries")]
    GET["GET /api/order-summaries/{id}"] --> PROJ
```

Để giữ ví dụ tập trung, **cả command tables và projection tables nằm trong một PostgreSQL Testcontainers** nhưng cập nhật qua **hai transaction độc lập**: command commit trước, consumer commit sau. Đây vẫn là một đường eventual consistency hợp lệ, dù cùng database engine. Nếu production dùng hai database riêng, test có thể cấp hai containers/datasources; điều quan trọng là **không có transaction đồng bộ bao trùm command và projection**.

### 6.1. Schema PostgreSQL minh họa

```sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    customer_id UUID NOT NULL,
    status VARCHAR(20) NOT NULL,
    total_minor BIGINT NOT NULL CHECK (total_minor >= 0),
    version BIGINT NOT NULL CHECK (version >= 1)
);

CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_id UUID NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type VARCHAR(100) NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ
);

CREATE INDEX idx_outbox_unpublished
    ON outbox_events (created_at, event_id)
    WHERE published_at IS NULL;

CREATE TABLE order_summaries (
    order_id UUID PRIMARY KEY,
    customer_id UUID NOT NULL,
    status VARCHAR(20) NOT NULL,
    total_minor BIGINT NOT NULL,
    version BIGINT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
```

Đây là **schema cho bài học**, không phải schema có sẵn của người học. Trong dự án thực, nên chạy migration Flyway/Liquibase đúng version ứng dụng ở integration test; không tự cho Hibernate tạo một schema khác với production rồi kết luận đường outbox thực đã đúng.

Thiết kế này tách:

- `orders`: nguồn dữ liệu quyết định trạng thái nghiệp vụ.
- `outbox_events`: ý định phát event đã commit cùng order.
- `order_summaries`: projection phục vụ truy vấn, có thể tạm chậm hơn.
- `processed_events`: dấu vết idempotency theo event ID và consumer.

### 6.2. Event contract: identity, version và full-state payload

Ta dùng event **mang trạng thái đầy đủ** của order ở version cụ thể:

```java
import java.util.UUID;

public record OrderStateChanged(
        UUID eventId,
        UUID orderId,
        UUID customerId,
        String status,
        long totalMinor,
        long version) {
}
```

`eventId` là identity duy nhất của **sự kiện**, còn `orderId` xác định **aggregate**. Hai event khác nhau có thể cùng `orderId` nhưng version khác; một event có thể được gửi **nhiều lần** với cùng `eventId`.

`version` là monotonic aggregate version do command side quản lý. Vì payload có **full state**, projector có thể giữ bản có version cao nhất mà không cần áp dụng từng thay đổi delta theo thứ tự; với **delta events** (ví dụ “cộng thêm 10”), không thể tùy tiện bỏ qua version 1 nếu version 2 đến trước. Khi đó cần bảo đảm ordering, buffering/replay hoặc thiết kế dữ liệu khác.

### 6.3. Command transaction ghi cả order và outbox

Ví dụ một service Spring JDBC:

```java
import java.util.UUID;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderApplicationService {

    private final JdbcTemplate jdbc;
    private final ObjectMapper mapper;

    public OrderApplicationService(
            JdbcTemplate jdbc, ObjectMapper mapper) {
        this.jdbc = jdbc;
        this.mapper = mapper;
    }

    @Transactional
    public UUID createOrder(UUID orderId, UUID customerId,
                            long totalMinor) {
        if (totalMinor < 0) {
            throw new IllegalArgumentException(
                    "totalMinor must be non-negative");
        }

        jdbc.update("""
                INSERT INTO orders(
                    id, customer_id, status, total_minor, version)
                VALUES (?, ?, 'NEW', ?, 1)
                """, orderId, customerId, totalMinor);

        OrderStateChanged event = new OrderStateChanged(
                UUID.randomUUID(), orderId, customerId,
                "NEW", totalMinor, 1L);
        try {
            String payload = mapper.writeValueAsString(event);
            jdbc.update("""
                    INSERT INTO outbox_events(
                        event_id, aggregate_id, aggregate_version,
                        event_type, payload)
                    VALUES (?, ?, ?, 'OrderStateChanged', CAST(? AS jsonb))
                    """,
                    event.eventId(), orderId, event.version(), payload);
        } catch (JsonProcessingException e) {
            throw new IllegalStateException(
                    "Cannot serialize outbox event", e);
        }
        return orderId;
    }
}
```

Trong mô hình này, cả hai lệnh INSERT chạy trong **cùng Spring-managed PostgreSQL transaction**, miễn là service được gọi qua Spring proxy và cùng `DataSource`/transaction manager. Nếu serialize lỗi hoặc ghi outbox thất bại, runtime exception khiến transaction rollback theo mặc định; không được trả success rồi quên event.

**Tính đúng chỉ ở command side:** sau khi `createOrder` trả về và transaction commit, `orders` và `outbox_events` đã tồn tại nhưng `order_summaries` **chưa chắc đã có row**. Đây chính là khoảng thời gian eventual consistency mà bài test cần quan sát có giới hạn.

Không đặt `@Transactional` lên test method khi muốn command commit thực và consumer ở transaction khác đọc được. Test-managed transaction rollback thường có thể khiến consumer **không bao giờ nhìn thấy** dữ liệu outbox chưa commit.

### 6.4. Outbox publisher: gửi event đã commit và chấp nhận khả năng lặp

Một publisher tối giản có thể chọn các outbox rows chưa publish, gửi Kafka rồi đánh dấu chúng. Ví dụ dưới đây **minh họa logic** và chưa có batching/backoff/lease/observability production đầy đủ:

```java
import java.util.List;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OutboxPublisher {

    private final JdbcTemplate jdbc;
    private final KafkaTemplate<String, String> kafka;

    record PendingEvent(
            UUID eventId, UUID aggregateId, String payload) {}

    public OutboxPublisher(
            JdbcTemplate jdbc,
            KafkaTemplate<String, String> kafka) {
        this.jdbc = jdbc;
        this.kafka = kafka;
    }

    @Transactional
    public void publishAvailable() {
        List<PendingEvent> pending = jdbc.query("""
                SELECT event_id, aggregate_id,
                       payload::text AS payload
                FROM outbox_events
                WHERE published_at IS NULL
                ORDER BY created_at, event_id
                LIMIT 25
                FOR UPDATE SKIP LOCKED
                """,
                (rs, rowNum) -> new PendingEvent(
                        rs.getObject("event_id", UUID.class),
                        rs.getObject("aggregate_id", UUID.class),
                        rs.getString("payload")));

        for (PendingEvent event : pending) {
            try {
                kafka.send(
                        "order.events",
                        event.aggregateId().toString(),
                        event.payload()
                ).get(10, TimeUnit.SECONDS);
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException(
                        "Interrupted publishing outbox", interrupted);
            } catch (Exception failure) {
                throw new IllegalStateException(
                        "Kafka publish failed", failure);
            }

            jdbc.update("""
                    UPDATE outbox_events
                    SET published_at = now()
                    WHERE event_id = ?
                      AND published_at IS NULL
                    """, event.eventId());
        }
    }
}
```

**Vì sao phải ghi rõ giới hạn?** Đoạn này giữ PostgreSQL transaction/row locks trong lúc chờ network Kafka. Nó dễ hiểu cho bài học và test nhỏ nhưng **không phải** thiết kế tối ưu cho lưu lượng cao: cần cân nhắc publisher lease/claim, retry/backoff, lock duration, batch sizing, parallelism và recovery. Việc `kafka.send(...).get()` thành công chỉ nói broker đã phản hồi producer theo cấu hình; transaction đánh dấu `published_at` vẫn có thể rollback hoặc crash sau khi broker nhận event.

Khi crash xảy ra ở khoảng “Kafka đã nhận, DB chưa commit marker”, outbox row có thể được publish lại. Vì vậy **chống lặp ở consumer** là bắt buộc nếu muốn không nhân đôi tác dụng phụ.

Đối với integration test, có thể gọi `outboxPublisher.publishAvailable()` **sau khi command transaction commit**, thay vì đợi một cron/scheduler chạy ở thời điểm khó đoán. Điều đó kiểm chứng code gửi Kafka thật nhưng **không chứng minh scheduler production tự kích hoạt đúng**; scheduler cần test riêng nếu có rủi ro.

### 6.5. Consumer: upsert idempotent và không đi ngược version

Ví dụ một projector dùng `JdbcTemplate` và transaction độc lập:

```java
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderProjector {

    private final JdbcTemplate jdbc;

    public OrderProjector(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void apply(OrderStateChanged event) {
        int inserted = jdbc.update("""
                INSERT INTO processed_events(
                    consumer_name, event_id)
                VALUES ('order-projector', ?)
                ON CONFLICT DO NOTHING
                """, event.eventId());

        if (inserted == 0) {
            return; // Cùng eventId đã xử lý thành công.
        }

        jdbc.update("""
                INSERT INTO order_summaries(
                    order_id, customer_id, status,
                    total_minor, version, updated_at)
                VALUES (?, ?, ?, ?, ?, now())
                ON CONFLICT (order_id)
                DO UPDATE SET
                    customer_id = EXCLUDED.customer_id,
                    status = EXCLUDED.status,
                    total_minor = EXCLUDED.total_minor,
                    version = EXCLUDED.version,
                    updated_at = now()
                WHERE order_summaries.version < EXCLUDED.version
                """,
                event.orderId(),
                event.customerId(),
                event.status(),
                event.totalMinor(),
                event.version());
    }
}
```

Hai thao tác **đánh dấu event đã xử lý** và **cập nhật projection** nằm trong cùng transaction DB. Nếu upsert lỗi, transaction rollback cả `processed_events`; message có thể được retry theo chính sách consumer. Với event **cùng `eventId`**, lần xử lý sau thấy khóa unique đã tồn tại và không làm lại side effect.

Điều kiện:

```sql
WHERE order_summaries.version < EXCLUDED.version
```

ngăn event version cũ ghi đè state mới. Ví dụ version 2 của một order đã được áp dụng rồi version 1 mới đến, row vẫn giữ version 2. Điều này **chỉ đúng** với event mang **full-state snapshot** ở version tương ứng; nếu message là delta “tăng 10”, bỏ qua version cũ có thể làm sai tổng. Khi xử lý delta, cần lưu trữ/đảm bảo ordering hoặc thiết kế khác.

**Cần kiểm chứng thêm:** xác thực schema event, không cho một event không được tin cậy tự gán customer/tenant trái chính sách, xử lý conflict nếu hai event khác `eventId` nhưng cùng version và payload khác nhau, cùng với cách ghi nhận/reconcile divergence. Version guard tránh thoái lui nhưng **không tự chứng minh** mọi trạng thái mới nhất đều đã được nhận.

### 6.6. Kafka listener gọi projector qua Spring bean thực

Ví dụ nếu event JSON được Kafka consumer deserialize thành `String`:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.core.JsonProcessingException;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
public class OrderEventsListener {

    private final ObjectMapper mapper;
    private final OrderProjector projector;

    public OrderEventsListener(
            ObjectMapper mapper,
            OrderProjector projector) {
        this.mapper = mapper;
        this.projector = projector;
    }

    @KafkaListener(
            topics = "order.events",
            groupId = "order-projector")
    public void consume(String payload)
            throws JsonProcessingException {
        OrderStateChanged event = mapper.readValue(
                payload, OrderStateChanged.class);
        projector.apply(event);
    }
}
```

Ở đây Kafka listener chạy trên thread/container của Spring Kafka, còn projector là một Spring bean riêng có `@Transactional`, vì vậy method `apply` được gọi qua proxy và transaction projection được commit khi method trả thành công. Kafka acknowledgment/offset commit và database transaction **không tự atomically commit cùng nhau**. Nếu DB commit xong nhưng Kafka offset chưa commit rồi consumer crash, event sẽ được giao lại; idempotency xử lý duplicate.

Trong thực tế, thời điểm offset commit phụ thuộc `AckMode`, consumer group, error handler, retry/DLT và Spring Kafka configuration. Không tự khẳng định “listener trả về nghĩa là Kafka và PostgreSQL commit nguyên tử”. Test fault/restart cần kiểm tra riêng trường hợp DB thành công nhưng offset còn cũ.

### 6.7. Bốn bất biến quan trọng cần bảo vệ

| Bất biến | Điều kiện mong muốn | Dữ liệu test cần có |
| --- | --- | --- |
| Atomic command/outbox | Khi order commit, event tương ứng tồn tại trong outbox | Order mới, eventId/aggregateId và payload đã commit. |
| Eventual projection | Sau publish/consume, summary đạt state cuối chính xác | orderId, customerId, amount, status, version duy nhất. |
| Idempotent processing | Xử lý lại cùng eventId không nhân đôi side effect | Gửi/call apply cùng event hai lần; check processed log và projection. |
| Monotonic projection | Version thấp hơn không làm state lùi | Event version 2 trước version 1. |

Một test chỉ có `assertThat(summary).isNotNull()` không bảo vệ cả bốn bất biến. Hãy chọn assertion đúng cho từng bài test, gồm cả **negative conditions** và identity chính xác.

## 7. JUnit 5 + Spring Boot + Testcontainers: chờ projection qua Kafka thật

Bộ test tiếp theo dùng:

- PostgreSQL Testcontainers: tạo schema/migration, command/outbox/projection và idempotency records thật.
- Kafka Testcontainers: topic và broker thật, network client producer/consumer thật.
- Spring TestContext: khởi tạo `OrderApplicationService`, `OutboxPublisher`, `OrderEventsListener` và `OrderProjector` thành bean thực.
- Awaitility: chờ **điều kiện dữ liệu cụ thể** thay cho sleep.
- JUnit Jupiter/AssertJ: kiểm tra kết quả và giới hạn rõ.

### 7.1. Chuẩn bị dependency và cấu hình test

Giả định dự án dùng Spring Boot 3.x, Spring JDBC, Spring Kafka, PostgreSQL driver, Jackson, JUnit 5, AssertJ, Awaitility và Testcontainers modules PostgreSQL/Kafka tương thích. Ví dụ dùng Kafka module API `org.testcontainers.kafka.KafkaContainer` với image `apache/kafka-native:3.8.0`; tùy phiên bản Testcontainers, class/module hoặc image được hỗ trợ có thể khác. **Phải dùng chính phiên bản dependencies và Kafka image đã được CI của dự án xác nhận**.

Nếu dùng Flyway, migration phải tạo **bốn bảng ở mục 6.1**. Đừng để Hibernate tự sinh schema chỉ cho test rồi tuyên bố migration production đúng.

Test giả định Kafka topic `order.events` được tạo trước khi producer/listener sử dụng, ví dụ khai báo một bean `NewTopic` qua `KafkaAdmin`:

```java
import org.apache.kafka.clients.admin.NewTopic;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.config.TopicBuilder;

@Configuration(proxyBeanMethods = false)
class OrderTopicsConfig {

    @Bean
    NewTopic orderEventsTopic() {
        return TopicBuilder.name("order.events")
                .partitions(1)
                .replicas(1)
                .build();
    }
}
```

Đây là cấu hình minh họa cho **test broker một instance**. Production thường có nhiều partitions/replicas và chính sách quản lý topic riêng; test không chứng minh ordering giữa các partitions. Đối với cùng order, publisher dùng `orderId` làm key để các events có cơ hội được gán cùng partition, nhưng điều đó không tự ngăn version out-of-order do retry/nguồn khác.

Với bài test tạo group mới, `auto-offset-reset=earliest` giúp consumer bắt các events được publish trước khi group có committed offset. Trong môi trường shared production, không nên tự đổi offset reset hoặc group ID mà không hiểu ảnh hưởng.

### 7.2. Integration test harness: hai container và dynamic properties

```java
import java.time.Duration;
import java.util.List;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.kafka.KafkaContainer;
import org.testcontainers.utility.DockerImageName;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

@SpringBootTest(properties = {
        "spring.kafka.consumer.auto-offset-reset=earliest",
        "spring.kafka.producer.key-serializer="
            + "org.apache.kafka.common.serialization.StringSerializer",
        "spring.kafka.producer.value-serializer="
            + "org.apache.kafka.common.serialization.StringSerializer",
        "spring.kafka.consumer.key-deserializer="
            + "org.apache.kafka.common.serialization.StringDeserializer",
        "spring.kafka.consumer.value-deserializer="
            + "org.apache.kafka.common.serialization.StringDeserializer"
})
@Testcontainers
class OrderProjectionIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static final KafkaContainer kafka = new KafkaContainer(
            DockerImageName.parse("apache/kafka-native:3.8.0"));

    @DynamicPropertySource
    static void infrastructure(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url",
                postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
                postgres::getUsername);
        registry.add("spring.datasource.password",
                postgres::getPassword);
        registry.add("spring.kafka.bootstrap-servers",
                kafka::getBootstrapServers);
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired OrderApplicationService commands;
    @Autowired OutboxPublisher outboxPublisher;
    @Autowired OrderProjector projector;

    record OrderSummary(
            UUID orderId,
            UUID customerId,
            String status,
            long totalMinor,
            long version) {
    }

    List<OrderSummary> summaries(UUID orderId) {
        return jdbc.query("""
                SELECT order_id, customer_id, status,
                       total_minor, version
                FROM order_summaries
                WHERE order_id = ?
                """,
                (rs, index) -> new OrderSummary(
                        rs.getObject("order_id", UUID.class),
                        rs.getObject("customer_id", UUID.class),
                        rs.getString("status"),
                        rs.getLong("total_minor"),
                        rs.getLong("version")),
                orderId);
    }

    // Các @Test ở các mục tiếp theo thuộc class này.
}
```

**Giả định rõ:** application của project thực đã import/scan các beans ở mục 6, có migration, datasource và Kafka topic phù hợp; nếu dùng `@SpringBootTest` trên một ứng dụng còn yêu cầu Redis/HTTP service khác ở startup, phải cấp thêm dependency theo phạm vi hoặc cấu hình context test hẹp phù hợp. Snippet harness **không phải một ứng dụng chạy độc lập khi thiếu các beans**.

Với Testcontainers, `@Container` static giúp container sống trong class; test methods phải dùng dữ liệu identity mới hoặc cleanup có chủ đích. Test không gắn `@Transactional` lên test class/method để consumer Kafka đọc được transaction commit từ service.

### 7.3. Test chính: command commit rồi read model cuối cùng hội tụ

```java
@Test
void committedOrderEventuallyAppearsInProjection() {
    UUID orderId = UUID.randomUUID();
    UUID customerId = UUID.randomUUID();

    // Khi method @Transactional trả về, command transaction
    // đã commit, vì test không nằm trong một outer transaction.
    commands.createOrder(orderId, customerId, 1999L);

    Long commandRows = jdbc.queryForObject("""
            SELECT count(*)
            FROM orders
            WHERE id = ? AND customer_id = ?
                  AND total_minor = 1999 AND version = 1
            """, Long.class, orderId, customerId);
    assertThat(commandRows).isEqualTo(1L);

    Long outboxRows = jdbc.queryForObject("""
            SELECT count(*)
            FROM outbox_events
            WHERE aggregate_id = ?
              AND aggregate_version = 1
              AND event_type = 'OrderStateChanged'
            """, Long.class, orderId);
    assertThat(outboxRows).isEqualTo(1L);

    // Gọi publisher thật sau commit: producer gửi Kafka thật.
    // Không đợi scheduler trong bài test này.
    outboxPublisher.publishAvailable();

    await("projection of order " + orderId)
            .atMost(Duration.ofSeconds(20))
            .pollDelay(Duration.ZERO)
            .pollInterval(Duration.ofMillis(200))
            .untilAsserted(() -> {
                assertThat(summaries(orderId))
                        .containsExactly(new OrderSummary(
                                orderId, customerId,
                                "NEW", 1999L, 1L));
            });
}
```

**Bằng chứng thu được:**

1. Command side đã commit `orders` và `outbox_events` cho identity riêng.
2. Publisher thật đọc outbox, gửi `order.events` qua Kafka broker thật.
3. Consumer nhận JSON event và gọi projector bean thật.
4. Projection transaction commit thành công và **một query JDBC mới** nhìn thấy row chính xác.
5. Test kết thúc ngay khi điều kiện đúng, hoặc thất bại sau tối đa 20 giây.

Điều chưa chứng minh: publisher scheduler tự chạy theo thời gian production; recovery sau crash; không có data loss trong mọi failure mode; throughput/SLO production; Kafka cluster nhiều brokers; HTTP endpoint trả đúng representation.

**Tại sao không assert “projection rỗng” ngay sau command?** Consumer có thể cập nhật rất nhanh nếu publisher/scheduler đang chạy; trong hệ thống eventual consistency, **có thể hội tụ tức thì**, nên một assertion “chắc chắn chưa có row” là race-condition test sai. Muốn thử trạng thái trước xử lý, phải **kiểm soát/gate publisher hoặc consumer** có chủ đích, không dựa vào may mắn timing.

### 7.4. Đọc projection qua API nếu contract dành cho HTTP consumer

Nếu người dùng đọc projection qua:

```http
GET /api/order-summaries/{orderId}
```

và đó là hợp đồng cần bảo vệ, có thể dùng `MockMvc` hoặc HTTP client thật trong condition:

```java
await("GET summary " + orderId)
        .atMost(Duration.ofSeconds(20))
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() ->
                mvc.perform(get(
                            "/api/order-summaries/{id}", orderId))
                        .andExpect(status().isOk())
                        .andExpect(jsonPath("$.orderId")
                                .value(orderId.toString()))
                        .andExpect(jsonPath("$.status")
                                .value("NEW"))
                        .andExpect(jsonPath("$.totalMinor")
                                .value(1999)));
```

Đoạn này giả định ứng dụng đã có endpoint GET thực, imports MockMvc/`get`/matchers thích hợp và chính sách xác thực được thiết lập. Nếu endpoint đôi lúc trả `404` cho tới khi projection tồn tại, `untilAsserted` sẽ retry assertion đó trong deadline.

Tuy nhiên, nếu API trả `401` do thiếu Bearer token hoặc `500` vì schema sai, không nên che mãi lỗi ấy như một trạng thái “đang chờ”. Một thiết kế chắc hơn là condition **chỉ coi 404 hay version cũ là tạm thời**, còn 401/403/5xx fail-fast khi không nằm trong scenario có chủ đích. Đừng bỏ security filter hoặc dùng mock user ngoài ý muốn chỉ để Awaitility pass.

### 7.5. Không dùng `@Transactional` trên test async xuyên hai thread

Mẫu dễ mắc:

```java
@Transactional
@Test
void wrongAsyncTest() {
    commands.createOrder(orderId, customerId, 1999L);

    await().atMost(Duration.ofSeconds(20))
            .untilAsserted(() -> {
                assertThat(summaries(orderId)).hasSize(1);
            });
}
```

Khi Spring TestContext bắt đầu một transaction cho test method, `commands.createOrder` có thể **tham gia transaction đó** thay vì commit khi nó trả về. Publisher chạy ở transaction/thread khác không thấy outbox chưa commit; consumer không có event. Test sẽ timeout dù logic production đúng. Thậm chí row đọc từ cùng test transaction có thể xuất hiện rồi bị rollback ở cuối, làm kết luận sai về commit.

**Cách đúng khi test luồng async sau commit:** không có outer test transaction, gọi service qua Spring proxy, để command transaction commit, rồi quan sát bằng kết nối/transaction độc lập. Nếu dùng `TestTransaction`, phải quản lý việc kết thúc/commit trước khi đợi một cách tường minh, và có cleanup vì dữ liệu đã commit không tự rollback.

## 8. Kiểm thử duplicate và out-of-order: hội tụ chưa đủ để gọi là an toàn

Eventual consistency không chỉ là “cuối cùng thấy row”; hệ thống còn phải ứng xử đúng với **giao hàng lặp** và **thứ tự đến khác thứ tự tạo**.

### 8.1. Unit của projection trên PostgreSQL thật: duplicate event

Với một event identity cố định:

```java
@Test
void duplicateEventDoesNotDuplicateProjectionOrSideEffects() {
    UUID orderId = UUID.randomUUID();
    UUID customerId = UUID.randomUUID();
    UUID eventId = UUID.randomUUID();

    OrderStateChanged event = new OrderStateChanged(
            eventId, orderId, customerId,
            "NEW", 1999L, 1L);

    projector.apply(event);
    projector.apply(event);

    assertThat(summaries(orderId))
            .containsExactly(new OrderSummary(
                    orderId, customerId, "NEW", 1999L, 1L));

    Long processed = jdbc.queryForObject("""
            SELECT count(*)
            FROM processed_events
            WHERE consumer_name = 'order-projector'
              AND event_id = ?
            """, Long.class, eventId);
    assertThat(processed).isEqualTo(1L);
}
```

Test này **gọi projector bean thật hai lần**, để database xác nhận unique dedup và upsert hoạt động; không cần đợi Kafka cho trường hợp này, vì đang kiểm tra **idempotency của handler**. Mỗi lần `apply` là một transaction độc lập khi gọi qua Spring proxy từ test không có outer transaction.

Để kiểm tra **Kafka duplicate delivery end-to-end**, gửi cùng payload/eventId hai lần qua KafkaTemplate thật, rồi **đợi có bằng chứng consumer đã nhận/xử lý cả hai delivery attempts** (ví dụ test probe/latch được instrument trong listener hoặc consumer progress phù hợp), sau đó mới assert projection vẫn một row và side effects không nhân đôi. **Không** publish hai lần rồi kiểm tra row ngay: consumer có thể chưa xử lý lần thứ hai, khiến test xanh giả.

### 8.2. Out-of-order: version 2 đến trước version 1

```java
@Test
void olderEventCannotOverwriteNewerProjection() {
    UUID orderId = UUID.randomUUID();
    UUID customerId = UUID.randomUUID();

    OrderStateChanged newer = new OrderStateChanged(
            UUID.randomUUID(), orderId, customerId,
            "PAID", 1999L, 2L);
    OrderStateChanged older = new OrderStateChanged(
            UUID.randomUUID(), orderId, customerId,
            "NEW", 1999L, 1L);

    projector.apply(newer);
    projector.apply(older);

    assertThat(summaries(orderId))
            .containsExactly(new OrderSummary(
                    orderId, customerId, "PAID", 1999L, 2L));
}
```

Vì event có **full snapshot**, điều kiện PostgreSQL `WHERE order_summaries.version < EXCLUDED.version` giữ version cao nhất. Test nên thử thêm trường hợp **cùng version nhưng khác payload** để quyết định policy: reject/quarantine với cảnh báo divergence, thay vì im lặng coi hai sự kiện mâu thuẫn là tương đương.

**Lưu ý Kafka ordering:** Kafka chỉ bảo đảm thứ tự records theo **một partition** theo các điều kiện của producer/broker/consumer; không có global order giữa partitions. Dùng aggregate ID làm key thường là một phần của thiết kế giữ thứ tự theo aggregate, nhưng retry, đa producer, reprocessing hoặc tích hợp nguồn ngoài vẫn cần kiểm tra version/idempotency.

### 8.3. Bản ghi dedup và projection phải commit cùng nhau

Nếu ghi `processed_events` vào transaction A rồi cập nhật summary ở transaction B, có thể xảy ra:

1. Đánh dấu event đã xử lý thành công.
2. Crash trước khi cập nhật summary.
3. Redelivery thấy event đã xử lý và bỏ qua.
4. Projection **không bao giờ hội tụ** dù broker giao lại.

Đó là lỗi nghiêm trọng. Đặt dedup insert và upsert cùng PostgreSQL transaction như `OrderProjector.apply`, sau đó test fault injection cho trường hợp lỗi upsert: cả processed marker và summary phải rollback. Nếu projection dùng database khác hoặc có HTTP side effect ngoài DB transaction, cần idempotency/compensation riêng, không thể chỉ dùng một local transaction để bao trùm tất cả.

## 9. Kiểm thử trạng thái chưa hội tụ mà không dựa vào timing may rủi

Đôi khi cần chứng minh API **có thể trả dữ liệu cũ trong khoảng lag** mà vẫn đúng contract, hoặc muốn thử timeout/fallback khi downstream tạm dừng. Không dùng `Thread.sleep` để giữ consumer “đủ chậm”; cần điều khiển một **ranh giới rõ ràng**.

### 9.1. Controlled gate: tạm dừng projector trước khi cho xử lý

Một test harness có thể dùng:

- Test-only pause/resume hook ở publisher/consumer.
- `CountDownLatch` chặn đúng bước trước commit projection.
- Mock/controlled scheduler cho **trigger**, nhưng vẫn giữ DB/Kafka thật khi cần.
- Tạm dừng Kafka listener container theo API quản lý listener lifecycle, sau đó resume có chủ đích.

Thứ tự kiểm chứng:

```text
Given: Consumer bị giữ tại một gate do test kiểm soát.
When:  Command được commit và event đã được publish.
Then:  Read model có thể chưa có order theo contract.
When:  Test release gate/tiếp tục consumer.
Then:  Chờ bounded condition cho tới khi row đạt version 1.
```

Điều kiện trước-release phải được neo vào **bằng chứng gate đã có hiệu lực** chứ không chỉ “ngay sau create thì chắc chưa có row”. Nếu consumer được cho chạy từ trước khi gate nắm quyền điều khiển, assertion “chưa có” vẫn race.

### 9.2. Lỗi infrastructure thật khác lỗi tạm thời chưa có projection

Khi muốn kiểm tra Kafka down hoặc consumer không chạy:

1. Giữ command DB hoạt động, outbox có event đã commit.
2. Dừng/gián đoạn broker hoặc consumer bằng cơ chế test xác định.
3. Chứng minh API command không tự báo thành công về projection nếu chưa có.
4. Thử chờ với deadline và kỳ vọng timeout (hoặc fallback) theo contract.
5. Khôi phục broker/consumer, cho publisher retry và chờ hội tụ.

Với timeout case, **test đang mong chờ không hội tụ trong một cửa sổ cụ thể**, nên phải điều khiển dependency và xác minh nó thực sự bị gián đoạn trước khi bắt đầu deadline. Không dùng một timeout giả ngắn 1 ms rồi kết luận hệ thống không nhất quán.

### 9.3. Dừng một phép chờ khác với dừng hệ thống

Khi `await.atMost(20s)` ném `ConditionTimeoutException`, điều duy nhất chắc chắn là **predicate không được quan sát đúng trong khoảng đó**. Có thể consumer sẽ hội tụ ở giây 21; có thể event bị poison, Kafka mất kết nối, projector lỗi SQL hoặc condition test sai.

Timeout của **test** không tự chứng minh event đã mất hoặc hệ thống vi phạm eventual consistency theo nghĩa lý thuyết. Nó chứng minh hệ thống **không đáp ứng deadline của bài test/tiêu chí vận hành đã định** tại lần chạy đó. Muốn gọi đó là vi phạm SLO, cần xác định deadline chính thức và phép đo đủ đại diện.

## 10. Chẩn đoán timeout: đừng chỉ tăng `atMost`

Một failure sau 20 giây nên cung cấp đủ dấu vết để biết bottleneck nằm ở đâu:

| Kiểm tra | Câu hỏi | Cách quan sát |
| --- | --- | --- |
| Command row | Đơn có commit không? | `SELECT` từ connection độc lập theo orderId. |
| Outbox row | Event có được ghi cùng order không? | `event_id`, `aggregate_id`, `aggregate_version`, payload. |
| Publish marker | Publisher đã đánh dấu gửi chưa? | `published_at` và publisher logs. |
| Kafka record | Broker có nhận event không? | Test consumer độc lập/offset/producer ACK theo scope. |
| Consumer group | Có listener được assign partition và đọc offset? | Group lag/assignment/rebalance logs. |
| Deserialization | Consumer có parse JSON/schema event không? | Exception chain, DLT/poison event logs. |
| Projection transaction | SQL upsert/constraint/lock có thành công? | PostgreSQL errors, transaction commit, SQLState. |
| Dedup marker | Event có bị coi trùng sai không? | `processed_events` theo consumer/event ID. |
| Projection row | Có row, status/version/tenant đúng không? | `SELECT` không cache từ DB theo orderId. |
| Test predicate | Assertion đang đợi điều gì? | Expected/last observed state, deadline/poll interval. |

### 10.1. Chụp bằng chứng khi Awaitility timeout

Ví dụ kết hợp Awaitility với snapshot an toàn:

```java
import org.awaitility.core.ConditionTimeoutException;

try {
    await("order projection " + orderId)
            .atMost(Duration.ofSeconds(20))
            .pollInterval(Duration.ofMillis(200))
            .untilAsserted(() -> {
                assertThat(summaries(orderId))
                        .containsExactly(expectedSummary);
            });
} catch (ConditionTimeoutException timeout) {
    Long outboxPending = jdbc.queryForObject("""
            SELECT count(*)
            FROM outbox_events
            WHERE aggregate_id = ?
              AND published_at IS NULL
            """, Long.class, orderId);

    List<OrderSummary> lastSeen = summaries(orderId);

    throw new AssertionError(
            "Projection did not converge; orderId=" + orderId
                    + ", unpublishedOutbox=" + outboxPending
                    + ", lastSeen=" + lastSeen,
            timeout);
}
```

Đoạn này giả định `expectedSummary` và helper `summaries` có trong test. Chỉ lưu **test data giả** và metadata phù hợp; không ghi raw message chứa PII, API key hoặc bearer token production. Với lỗi SQL/schema hoặc broker, cần giữ nguyên root cause thay vì nuốt exception bằng `ignoreExceptions()` quá rộng.

### 10.2. Hiện tượng thường gặp và nguyên nhân ưu tiên

| Hiện tượng | Khả năng lớn | Hướng khắc phục |
| --- | --- | --- |
| `orders` không có row | Command rollback/không commit, test sai transaction boundary | Kiểm tra service proxy, `@Transactional` trên test, validation/constraint. |
| `orders` có, outbox không có | Ghi hai bảng không cùng transaction hoặc event insert lỗi | Bảo vệ atomic command/outbox, test rollback. |
| Outbox tồn tại, `published_at` null | Publisher chưa chạy, crash hoặc Kafka lỗi | Trigger/schedule, retry, producer error logs. |
| `published_at` có, Kafka không thấy record | Sai topic/bootstrap/ACL, test consumer group hoặc cách đánh dấu publish | Kiểm tra producer ACK, broker offsets/topic. |
| Kafka có event, projection không có | Listener chưa assign, deserialization/handler lỗi, transaction rollback | Consumer logs, DLT, version/schema, DB exceptions. |
| Projection có row nhưng sai amount | Mapper sai schema hoặc payload cũ | Assert event JSON và projector mapping, không chỉ exists. |
| Projection ở version thấp | Consumer lag/out-of-order event hoặc event version mới không đến | So aggregate version và Kafka offsets. |
| State đi từ PAID về NEW | Stale event ghi đè | Version guard/ordering/idempotency. |
| Test chỉ fail khi chạy nhiều bài | Shared broker group/DB IDs/topic, race/tài nguyên CI | Unique IDs, isolation, listener readiness. |
| Poll lặp mãi trả cùng state cũ | Cache/transaction snapshot, chưa commit hoặc listener hỏng | JDBC fresh reads, transaction isolation, handler health. |

**Đừng xem tăng `atMost(20s)` thành 120 giây là fix** nếu outbox publisher hoàn toàn không chạy. Tăng deadline chỉ hợp lý sau khi có bằng chứng hệ thống hoạt động đúng và ngân sách trước đó không phản ánh môi trường/test SLO.

## 11. Chọn deadline, poll interval và tiêu chí “đủ nhanh”

Không có một con số `atMost` đúng cho mọi integration test. Hãy phân biệt:

1. **Functional correctness:** điều kiện đạt đúng trong cửa sổ test hợp lý.
2. **Test infrastructure timeout:** không để suite treo vĩnh viễn khi Kafka/DB/consumer hỏng.
3. **Product SLO:** thời gian hội tụ cam kết theo percentile và điều kiện tải đã định nghĩa.
4. **Service startup budget:** broker, container, listener group rebalancing và warmup có thể làm request đầu chậm hơn.

### 11.1. Một mô hình thời gian để lập ngân sách

Với một event:

\[
T_{\text{observed}}
\approx T_{\text{publisher wait}}
+ T_{\text{Kafka dispatch}}
+ T_{\text{consumer wait}}
+ T_{\text{handler + DB commit}}
+ T_{\text{poll sampling}}.
\]

Nếu Kafka/consumer đã được khởi động trước khi bắt đầu đo, không cộng lại container startup vào latency của event; nếu test chủ động bắt đầu gửi trước khi listener ready, startup/rebalance có thể thực sự nằm trong thời gian chờ. Ghi rõ **mốc bắt đầu đo** để tránh so các kết quả không tương đương.

Ví dụ minh họa (không phải SLO bắt buộc):

| Thuộc tính | Giá trị test ví dụ | Lý do |
| --- | --- | --- |
| Poll delay | `Duration.ZERO` | Cho phép hoàn tất ngay khi projection đã sẵn sàng. |
| Poll interval | 200 ms | Ít query hơn busy-wait, độ trễ quan sát tăng tối đa gần một poll interval trong điều kiện lý tưởng. |
| Deadline | 20 s | Có biên cho CI container scheduling và consumer readiness, nhưng vẫn fail hữu hạn. |
| Assertion | Đúng orderId/customerId/amount/status/version | Ngăn false positive do dữ liệu cũ/sai. |
| Failure diagnostics | Last observed row, outbox pending, Kafka/consumer logs | Biết chính xác chặng nào chưa hội tụ. |

Không chọn deadline bằng cách chạy một lần local thấy 500 ms rồi đặt 550 ms cho CI. Nên xem phân bố thời gian qua nhiều runs, tải CI, trạng thái warm/cold và mức độ quan trọng của phép thử.

### 11.2. Test timeout và SLO khác nhau

Giả sử sản phẩm đặt mục tiêu:

```text
99.9% order projections được cập nhật trong 3 giây
sau khi command transaction commit,
đo trong điều kiện vận hành đã định nghĩa.
```

Một JUnit test chạy một lần với `atMost(20s)` **không chứng minh SLO 3 giây**. Nó chỉ chứng minh lần kiểm thử này đã hội tụ không muộn hơn deadline 20 giây (với sai số quan sát do polling). Muốn kiểm tra SLO cần đo các mốc event/commit/projection với telemetry, số lượng mẫu, các mức tải và tiêu chí percentile được định nghĩa, thường trong load/performance test hoặc monitoring.

Ngược lại, đặt `atMost(3s)` cho một test local cũng **không chứng minh** p99.9 khi không có phân bố mẫu đại diện. Có thể có một **performance gate** riêng cho môi trường ổn định và một **correctness gate** chờ đến 20 giây, hai gate trả lời câu hỏi khác nhau.

### 11.3. Đo thời gian bằng clock phù hợp

Để đo duration trên một JVM, ưu tiên monotonic clock như `System.nanoTime()`/`Duration` thay vì trừ `Instant.now()` nếu NTP điều chỉnh wall clock. Khi đo xuyên nhiều service, không trừ timestamps hai máy một cách ngây thơ nếu đồng hồ chưa đồng bộ; dùng distributed tracing/event time metrics và thiết kế xử lý clock skew.

Ví dụ đo riêng thời gian chờ từ sau command commit:

```java
long started = System.nanoTime();

await("projection " + orderId)
        .atMost(Duration.ofSeconds(20))
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() ->
                assertThat(summaries(orderId))
                        .containsExactly(expectedSummary));

Duration observed = Duration.ofNanos(
        System.nanoTime() - started);
```

Đây là **thời gian test quan sát**, không phải độ trễ chính xác từ `Tcommit` nếu có độ trễ trước `started`, và còn bao gồm sampling. Có thể log histogram trong môi trường test phù hợp nhưng không thêm assertion millisecond chặt chỉ dựa trên một máy CI biến động.

### 11.4. Polling đặt tải lên hệ thống đang được kiểm tra

Với 100 test đồng thời, mỗi test poll mỗi 10 ms, hệ thống có thể nhận hàng nghìn query/s chỉ từ test, làm chậm chính consumer và khiến failure do test-generated load. Chọn polling interval hợp lý; nếu nhiều test cần theo dõi cùng loại event, có thể dùng tín hiệu nhận biết/latch/probe phù hợp để giảm query. Tuy nhiên, **tín hiệu báo listener chạy không tự thay assertion DB commit đúng**.

## 12. Đợi điều kiện tích cực khác với chứng minh điều kiện tiêu cực

### 12.1. Positive liveness condition

```java
await()
        .atMost(Duration.ofSeconds(20))
        .untilAsserted(() ->
                assertThat(summaries(orderId))
                        .containsExactly(expectedSummary));
```

Pass khi điều kiện đã đúng ít nhất một lần. Nếu row sau đó bị ghi đè sai bởi event trễ, bài test này **chưa phát hiện** trừ khi lần poll đó trùng thời điểm sai.

### 12.2. Safety condition cần quan sát theo cách khác

Ví dụ yêu cầu **order version không bao giờ lùi**. Ta có thể chạy hai events cố tình out-of-order rồi assert state cuối, như `olderEventCannotOverwriteNewerProjection`. Vì test kiểm soát thời điểm gọi `apply`, nó cung cấp bằng chứng tốt hơn “ngủ 1 giây rồi không thấy lùi”.

Nếu muốn chứng minh trạng thái **duy trì** trong một cửa sổ, Awaitility hỗ trợ các dạng như `during(...)`/`atLeast(...)` tùy phiên bản. Nhưng mọi kiểm tra hữu hạn vẫn chỉ quan sát trong cửa sổ đã chọn; không thể chứng minh “không bao giờ xảy ra” trên mọi lịch chạy phân tán chỉ bằng một test. Kết hợp invariant từ schema/transaction/logic version guard, property-based tests và fault injection sẽ mạnh hơn.

### 12.3. “Chưa có row” ngay sau create không phải một invariant

Ngay sau commit, projector **có thể** đã kịp insert. Vì vậy:

```java
commands.createOrder(...);
assertThat(summaries(orderId)).isEmpty();
```

là một assertion **không đúng contract** trong hệ eventually consistent. Nó đôi khi pass ở CI chậm nhưng fail trên máy nhanh, ngược với những gì người viết nghĩ. Muốn kiểm thử chưa hội tụ, khóa/điều khiển consumer trước khi publish, xác nhận gate được áp dụng rồi mới assert trạng thái trước-release.

### 12.4. Assertion tiêu cực phải có mốc quan sát rõ

Ví dụ yêu cầu “không phát thông báo thanh toán lần thứ hai trong 5 giây” có thể cần thu nhận **toàn bộ event deliveries** trong khoảng đó, thay vì query cuối cùng một bảng vẫn chỉ có một row (điều này không phát hiện thông báo trùng đã gửi và mất). Với side effects bên ngoài như email/payments, cần fake provider có request journal hoặc test probe giữ lịch sử, vì final state có thể không thể hiện số lần action đã xảy ra.

## 13. CQRS, read replica và cache: điều kiện chờ phải đặt đúng nơi

Không phải eventual consistency nào cũng dùng Kafka. Ba ví dụ thường gặp:

### 13.1. CQRS read model

Write side lưu order, read side cập nhật theo event; test chờ read model có version/fields mong muốn. Đây là ví dụ xuyên suốt của bài.

### 13.2. Database read replica

Write transaction commit trên primary, replica apply WAL sau. Query primary thấy row nhưng query read replica có thể tạm chưa thấy. Test phải:

- Ghi qua primary connection.
- Chọn **đúng read replica endpoint/datasource** làm đích quan sát.
- Chờ row/version xuất hiện trên replica.
- Không gọi query primary rồi tuyên bố “replication lag đã được kiểm thử”.
- Phân biệt snapshot transaction/long-running transaction với replication delay thực.

Với PostgreSQL replication, những khái niệm như WAL LSN/replay LSN có thể giúp đo progress, nhưng cách đo phụ thuộc cấu hình môi trường. Một PostgreSQLContainer đơn lẻ **không tạo ra read replica**; muốn test replica thực phải dựng cơ chế replication phù hợp, hoặc giới hạn kết luận ở projection DB async.

### 13.3. Cache invalidation

Sau cập nhật DB, Redis/local cache có thể vẫn giữ phiên bản cũ tới khi invalidation event được xử lý. Test phải:

1. Làm ấm cache bằng cách đọc giá trị **cũ**.
2. Cập nhật source of truth và commit.
3. Chờ API đọc từ cache trả giá trị **mới** qua đường đọc thực.
4. Kiểm tra thêm TTL/invalidation/retry nếu contract yêu cầu.

Nếu chỉ query database sau update, bạn chưa kiểm tra eventual consistency của cache. Nếu luôn dùng key chưa từng có cache entry, test có thể xanh dù cơ chế invalidation hoàn toàn hỏng.

### 13.4. External HTTP service và workflow saga

Một saga có thể đi qua payment, inventory và shipment với trạng thái `PENDING → CONFIRMED` hoặc `COMPENSATING → CANCELLED`. Test cần condition dựa trên **workflow state/side effects** và mỗi bước có deadline/terminal failure tương ứng; không dùng một `Thread.sleep` lớn rồi chỉ kiểm tra status string.

Khi một bên ngoài thực sự xử lý rồi response timeout, cần idempotency key, reconciliation hoặc compensation phù hợp. Một predicate đọc status CONFIRMED có thể bỏ sót việc khách đã bị charge hai lần; cần request journal/provider test hoặc DB ledger assertion để bảo vệ invariant.

## 14. Thiết kế condition theo state machine và terminal failure

Không phải tất cả trạng thái khác `SUCCESS` đều nên retry. Ví dụ một background job có:

```text
RECEIVED -> PENDING -> RUNNING -> SUCCEEDED
                       \-> RETRYING -> RUNNING
                       \-> FAILED_PERMANENTLY
```

Khi `FAILED_PERMANENTLY` xuất hiện, tiếp tục đợi `SUCCEEDED` tới hết 20 giây chỉ làm mất thời gian và khó chẩn đoán. Có thể dùng fail-fast condition:

```java
await("job " + jobId)
        .atMost(Duration.ofSeconds(20))
        .failFast("job reached terminal failure", () -> {
            return loadJobState(jobId)
                    .filter(state ->
                            state.status().equals(
                                    "FAILED_PERMANENTLY"))
                    .isPresent();
        })
        .untilAsserted(() -> {
            assertThat(loadJobState(jobId))
                    .hasValueSatisfying(state ->
                            assertThat(state.status())
                                    .isEqualTo("SUCCEEDED"));
        });
```

Đoạn này là **minh họa** giả định dùng phiên bản Awaitility hỗ trợ `failFast(String, Callable<Boolean>)`, helper `loadJobState` trả `Optional<JobState>`. Trong dự án thực cần import các type tương ứng.

Phân loại:

- **Transient:** row chưa có, version thấp hơn, trạng thái PENDING/RETRYING còn hợp lệ.
- **Terminal:** trạng thái FAILED_PERMANENTLY, DLQ/DLT đã xác nhận, rollback business đã hoàn tất theo policy.
- **Infrastructure/config error:** SQL grammar sai, database không connect, thiếu topic/security ACL — cần fail sớm, không lặp polling vô ích.

**Không** fail-fast chỉ vì một attempt consumer gặp lỗi tạm thời nhưng vẫn có retry hợp lệ; phải dựa vào state machine và chính sách thực. Tương tự, không coi mọi SQL exception là transient.

### 14.1. Polling query phải không có side effect

Tránh:

```java
await().untilAsserted(() -> {
    // Sai mục tiêu: hành động thay đổi state lặp lại mỗi poll.
    orderService.createOrder(command);
    assertThat(projection(...)).isPresent();
});
```

Awaitility có thể gọi condition **nhiều lần**. Nếu condition chứa POST, publish Kafka, tăng counter, gửi email hoặc thao tác chuyển trạng thái, test sẽ gây duplicate side effects và có thể tự làm lệch hệ thống.

**Đúng:** thực hiện command **một lần**, sau đó polling chỉ đọc trạng thái idempotent:

```java
UUID id = orderService.createOrder(command);
await().atMost(Duration.ofSeconds(20))
        .untilAsserted(() ->
                assertThat(readProjection(id))
                        .hasValueSatisfying(this::assertCorrect));
```

Nếu query read có side effect như cập nhật “last accessed” hoặc ack message, dùng một observation API khác hoặc nêu rõ vì sao nó phù hợp; polling tác động lên chính luồng đang kiểm tra là nguồn race/flakiness khó phát hiện.

## 15. Giao hàng ít nhất một lần, đúng một lần và những hiểu nhầm phổ biến

### 15.1. At-least-once không có nghĩa duplicate là bug của Kafka

Với publisher và consumer chịu crash, giao hàng ít nhất một lần thường đi kèm **redelivery**. Nó là lựa chọn kỹ thuật để không âm thầm bỏ event; application phải đảm bảo việc áp dụng event/side effect lặp lại không phá tính đúng.

Ví dụ outbox publisher gửi xong rồi crash trước `published_at` là một tình huống **có thể xảy ra**, không phải vì Kafka “lỗi logic”. Kiểm thử nên chủ động inject failure vào ranh giới ấy và xác nhận recovery.

### 15.2. “Exactly once” phải có phạm vi được định nghĩa

Kafka có các khả năng transaction/idempotent producer và exactly-once processing **trong những ranh giới nhất định**. Chúng không tự biến một side effect PostgreSQL, HTTP payment hoặc email thành exactly-once end-to-end. Nếu ứng dụng tiêu thụ Kafka rồi ghi PostgreSQL bằng transaction độc lập, vẫn phải nghĩ tới:

- DB commit thành công nhưng Kafka offset chưa commit.
- Consumer rebalancing sau xử lý.
- Message retry sau process crash.
- Publisher replay outbox.
- Side effect ngoài DB không có transaction chung.

Với bài học, **idempotent consumer bằng event ID và transaction** là một kỹ thuật cụ thể để bảo vệ projection. Nó không đủ cho mọi side effect; một thanh toán bên ngoài cần idempotency key ở provider, ledger hoặc cơ chế reconciliation.

### 15.3. Chỉ kiểm tra final row chưa chứng minh mọi side effect

Nếu consumer gửi email hai lần nhưng row projection vẫn chỉ có một bản ghi, test `summaries(orderId).size() == 1` vẫn xanh. Khi business yêu cầu “chỉ gửi một email”, cần fake SMTP/outbound HTTP provider **ghi nhận số request**, hoặc bảng dispatch ledger với unique key; test duplicate delivery rồi assert số side effects quan sát được.

## 16. Cô lập dữ liệu khi nhiều integration tests chạy song song

Khi test dùng Kafka và PostgreSQL chung, các nguồn nhiễm bẩn:

- Test A/B cùng topic, consumer group và các UUID không duy nhất.
- Consumer của lần chạy trước vẫn xử lý event trễ trong khi test sau bắt đầu.
- Publisher chọn outbox row của bài khác vì `WHERE published_at IS NULL` không giới hạn test.
- Cleanup xóa row trước khi Kafka consumer đã xử lý xong.
- Parallel tests dùng cùng resource name, consumer offsets hoặc database schema.
- Một test inject poison message rồi không dọn retry topic/DLT, làm suite sau thất bại.

### 16.1. Chiến lược isolation theo độ rộng

| Chiến lược | Ưu điểm | Lưu ý |
| --- | --- | --- |
| UUID event/order/customer riêng mỗi test | Đơn giản, giúp assertion lọc đúng dữ liệu | Không đủ nếu test thay global broker config hoặc fail toàn listener. |
| Database/schema riêng cho class/test path | Giảm ảnh hưởng fixture | Cần Flyway và datasource nhất quán, lifecycle cleanup rõ. |
| Topic/group riêng cho test class | Cô lập offsets/consumer progress | Có thể yêu cầu cấu hình động topic/group trong app; quản lý số lượng topic. |
| Container riêng cho suite/class | Môi trường có tính sở hữu rõ | Tốn thời gian khởi động/tài nguyên, đặc biệt CI song song. |
| Test probe/conditional gate riêng | Kiểm soát concurrency để tái hiện race | Không để hook test lọt vào production behavior. |

Không chọn isolation theo một câu “dùng Testcontainers là sạch”: **một container tĩnh dùng chung nhiều test vẫn có state**. Cần xác định ai sở hữu DB/topic/consumer group, khi nào cleanup và những tests nào được phép chạy song song.

### 16.2. Cleanup sau commit và consumer lag

Vì test async không có outer `@Transactional` rollback, dữ liệu fixture đã commit. Các cách cleanup:

- Tạo database/schema/container riêng rồi để test harness sở hữu lifecycle của chúng.
- Xóa theo orderId/eventId khi chắc chắn publisher/consumer không còn xử lý cùng key.
- Trong suite dùng chung, chờ consumer đạt trạng thái hoàn tất hoặc teardown có cơ chế stop listener trước khi cleanup.
- Không `TRUNCATE` toàn bảng trong khi test khác có thể còn chạy; không xóa outbox chưa publish để “cho suite sạch”.

Nếu cleanup thất bại, test nên báo rõ, không được che bằng `catch (Exception ignored)`. Teardown sai có thể tạo flaky giả ở các bài test sau.

### 16.3. Consumer readiness và auto-offset-reset

Một race thường gặp:

1. Test publish event vào Kafka.
2. Listener group chưa subscribe/assign partition.
3. Nếu group chưa có offset và cấu hình là `latest`, consumer bắt đầu ở cuối log.
4. Event vừa publish không được thấy bởi group này.
5. Awaitility timeout, dù code projector đúng.

Với test group mới, `auto-offset-reset=earliest` có thể giúp nhận event đã ghi trước assignment. Nhưng đây **không thay thế** việc kiểm soát consumer readiness và topic initialization khi mục tiêu test đòi điều đó; không đổi group/offset policy production mà thiếu thiết kế.

Một cách nâng độ xác định là await listener assignment với test hook/framework utility trước khi phát event, và dùng group ID riêng theo suite để tránh offset còn sót. Nếu dùng broker shared, các events cũ cần được lọc bằng ID/tenant và schema isolation.

## 17. Khi nào dùng await, latch, virtual time hay polling API?

| Bài toán | Công cụ thích hợp | Lý do |
| --- | --- | --- |
| DB projection cập nhật từ Kafka trong transaction khác | Awaitility + JDBC/API read | Quan sát **trạng thái đã commit** qua ranh giới thật. |
| Test logic retry delay thuần Java | Fake clock/virtual scheduler | Nhanh, không phụ thuộc wall-clock timing. |
| Cần giữ consumer tại điểm trước commit để tạo race xác định | `CountDownLatch`/test gate có timeout | Điều khiển thứ tự sự kiện thay vì dùng sleep. |
| Reactive `Mono`/`Flux` với time-based operators | Reactor `StepVerifier.withVirtualTime` cho pipeline phù hợp | Kiểm tra thời gian ảo ở tầng reactive; không giả lập Kafka/DB thật tự chạy nhanh. |
| Chờ HTTP read model GET trả đúng JSON | Awaitility + MockMvc/WebTestClient/real HTTP client | Kiểm tra contract quan sát của API, kể cả cache/serialization. |
| Cần đo SLO hội tụ p99 dưới tải | Telemetry/load test | Nhiều mẫu và mốc thời gian rõ, không chỉ một JUnit functional test. |

**Virtual time không tự tăng tốc database, Kafka broker hoặc HTTP service thực.** Nếu test đang đợi một consumer chạy thread thật và kết nối thật, `StepVerifier.withVirtualTime` không thay thế việc hội tụ vật lý. Ngược lại, với một pure Reactor pipeline chỉ dùng `delayElement`/`retryWhen` trên schedulers có thể được virtualize, kiểm tra thời gian ảo giúp test nhanh và ít flaky.

### 17.1. Gate/latch phải có deadline

Ví dụ test instrument một listener bằng `CountDownLatch` để biết nó đã tới checkpoint:

```java
CountDownLatch entered = new CountDownLatch(1);
CountDownLatch release = new CountDownLatch(1);

// Test hook trong handler, không phải logic production:
entered.countDown();
if (!release.await(5, TimeUnit.SECONDS)) {
    throw new IllegalStateException("test gate expired");
}

// Trong JUnit:
assertThat(entered.await(5, TimeUnit.SECONDS)).isTrue();
try {
    // Assert state khi handler đã thực sự dừng tại gate.
} finally {
    release.countDown();
}
```

Đây là **các snippet ở hai điểm khác nhau** (handler hook và test method), không phải một đoạn Java được đặt nguyên trong cùng method. `finally` bảo đảm release khi assertion fail, tránh treo consumer và làm hỏng suite. Dùng gate chỉ trong test environment, tránh để production handler phụ thuộc vào latch.

### 17.2. Test mất event khác test chậm hội tụ

Nếu muốn phát hiện event thực sự không được xử lý:

- Kiểm tra outbox pending/error/retry metadata.
- Quan sát Kafka offsets/consumer lag và DLT/poison message.
- Dừng/restart consumer có chủ đích, xác minh recovery.
- Dùng deadline như failure detection của test, **không** gọi timeout là chứng cứ mất event vĩnh viễn.

Khi xây hệ thống vận hành, cần alarm dựa trên outbox age, consumer lag, projection version gap và dead-letter count. Functional test không thể chứng minh hệ thống tự phục hồi trước mọi outage.

## 18. Những anti-pattern làm eventual-consistency test xanh hoặc đỏ giả

1. **`Thread.sleep(5000)` thay cho await condition.** Lãng phí thời gian, flaky và không có bằng chứng trạng thái.
2. **Poll vô hạn không deadline.** Có thể treo CI khi consumer/broker chết.
3. **Chỉ assert row tồn tại.** Projection có thể sai amount/status/tenant/version.
4. **Dùng ID chung hoặc `count() > 0`.** Test pass nhờ dữ liệu bài khác.
5. **Tạo command trong mỗi poll.** Polling làm phát sinh duplicate side effects.
6. **Đánh dấu `@Transactional` trên test rồi chờ Kafka consumer khác thread.** Consumer có thể không thấy outbox chưa commit.
7. **Chỉ assert Kafka producer ACK.** Chưa chứng minh consumer/projection commit.
8. **Đợi outbox `published_at` rồi coi API GET đã nhất quán.** Sai ranh giới cần quan sát.
9. **Ngủ cố định rồi assert projection chưa có.** Consumer có thể đã xử lý hợp lệ từ trước.
10. **Cho một query lỗi SQL retry mãi như row chưa tồn tại.** Che migration/config error.
11. **Bỏ qua duplicate message.** Crash sau Kafka ACK trước outbox marker có thể publish lặp.
12. **Bỏ qua out-of-order.** Event version cũ có thể ghi đè state mới nếu thiếu guard.
13. **Bỏ processed marker vào transaction riêng với projection.** Crash làm sự kiện không còn được xử lý dù projection chưa được ghi.
14. **Gửi duplicate hai lần rồi check DB ngay.** Consumer có thể chưa xử lý attempt thứ hai, test xanh giả.
15. **Coi test `atMost(20s)` pass là chứng minh p99 production <= 20s.** Cần đo SLO với mẫu/tải đại diện.
16. **Dùng virtual time để “đợi” broker/database thật.** Scheduler ảo không điều khiển các external processes.
17. **Chia sẻ topic/group/database state giữa các test song song không cô lập.** Dễ nhiễm offsets/events/fixtures.
18. **Tăng timeout liên tục thay vì xem logs/outbox/lag.** Có thể che publisher chết hoặc schema sai.
19. **Chỉ test happy path hội tụ.** Bỏ sót poison event, broker outage, consumer restart hoặc duplicate side effects.
20. **Tuyên bố exactly-once end-to-end khi chỉ có transaction nội bộ Kafka.** DB/HTTP side effects vẫn cần idempotency hoặc giao thức riêng.

## 19. Bài tập tình huống

### Tình huống A — Local xanh, CI đỏ với `sleep(1000)`

Test tạo order, `Thread.sleep(1000)` rồi query read model. Local mất 40 ms để xử lý, CI có lúc mất 1,8 giây.

**Định hướng:** thay sleep bằng Awaitility deadline có căn cứ (ví dụ 20 giây cho functional integration test), poll khoảng 200 ms, assert đúng order ID/customer/amount/status/version. Log last observed state khi timeout. Không kết luận cần tăng timeout production từ một lần CI.

### Tình huống B — Test đợi nhưng không bao giờ hội tụ

`@Transactional` đặt trên JUnit test method, command service ghi outbox nhưng chưa commit; Kafka publisher chạy thread khác và chỉ nhìn thấy dữ liệu committed.

**Định hướng:** bỏ outer test transaction, gọi service qua Spring proxy, đảm bảo commit trước khi đợi. Dùng UUID fixtures riêng và cleanup sau commit. Kiểm tra order/outbox qua connection độc lập.

### Tình huống C — Chỉ kiểm tra `existsById`

Consumer insert row sai `totalMinor=199900` thay vì `1999`, nhưng test pass vì row tồn tại.

**Định hướng:** condition phải assert đầy đủ các field nghiệp vụ và cardinality. Dùng record equality/JSON assertions cụ thể; dữ liệu đối chứng đủ để phát hiện mapping/units sai.

### Tình huống D — Duplicate Kafka event gây email gửi hai lần

Projection dùng UPSERT theo order ID nên chỉ có một row, nhưng handler gửi email ở mỗi delivery. Test chỉ assert `count(order_summaries)=1`.

**Định hướng:** ngoài projection, cần idempotency cho side effect email và test probe/mock SMTP server lưu request journal; giao cùng event hai lần, **đợi xử lý cả hai attempts**, assert đúng một email thực sự được gửi.

### Tình huống E — Event PAID đến trước NEW

Hai snapshot events của cùng order tới theo thứ tự version 2 trước version 1. Consumer update không có điều kiện version, nên final state bị lùi về NEW.

**Định hướng:** dùng `UPSERT ... WHERE order_summaries.version < EXCLUDED.version` với full-state events, test cố ý gọi projector v2 rồi v1 và assert PAID/version2. Nếu event là delta, không áp dụng giải pháp skip version một cách máy móc.

### Tình huống F — Publisher gửi Kafka thành công rồi crash

Broker ACK `OrderStateChanged` nhưng publisher chưa commit `published_at`; sau restart nó phát lại.

**Định hướng:** mô phỏng crash/retry, gửi cùng `eventId` hai lần, thiết kế processed marker cùng transaction projection. Test outbox replay và duplicate side effects; không ngộ nhận outbox = exactly-once delivery.

### Tình huống G — Kafka có event nhưng API GET mãi 404

Publisher báo success, nhưng consumer deserialization fail vì trường `total_minor` đã đổi thành `totalMinor` trong schema message mà converter chưa cập nhật.

**Định hướng:** kiểm tra event payload/schema version, consumer exception và DLT. Đừng tăng Awaitility timeout; sửa serialization/compatibility và thêm contract test versioned event.

### Tình huống H — Hai test gây nhiễm nhau

Test A và B đều dùng `orderId=1`, Kafka topic/group chung; một event trễ của A khiến test B thấy projection và pass.

**Định hướng:** UUID và correlation ID riêng cho mỗi test, query theo aggregate ID, độc lập schema/topic/group theo rủi ro; không so `count()>0` trên dữ liệu dùng chung.

### Tình huống I — Muốn bảo đảm trạng thái chưa có trong 500 ms đầu

Người viết assert projection rỗng ngay sau create và thấy flaky.

**Định hướng:** eventual consistency **cho phép cập nhật ngay**; trạng thái rỗng không phải invariant. Nếu nghiệp vụ cần kiểm tra UI hiển thị PENDING trước khi consumer chạy, dùng test gate/tạm dừng consumer có chủ đích để chứng minh precondition, rồi release và await final state.

### Tình huống J — Test chờ trong 20 giây pass, nhưng sản phẩm cam kết 3 giây

Một test pass sau 12 giây, nhóm gọi là “đạt eventual consistency”.

**Định hướng:** correctness test có thể đạt điều kiện trước deadline 20 giây, nhưng **không đạt mục tiêu vận hành nếu SLO định nghĩa 3 giây**. Tách functional CI gate khỏi latency/SLO test và telemetry; đo từ commit tới projection với nhiều mẫu và tải đại diện.

### Tình huống K — Dữ liệu mới trong DB nhưng cache vẫn cũ

Test update order rồi chờ SQL query trên primary thấy status PAID, nhưng API GET trả NEW từ Redis.

**Định hướng:** đã quan sát sai ranh giới. Nếu contract là người dùng đọc API qua cache, polling phải gọi API GET với cùng cache path, seed cache cũ từ trước, chờ invalidation/refresh và test TTL/retry theo yêu cầu.

### Tình huống L — Kafka topic có message nhưng consumer không nhận

Test gửi event trước khi consumer group mới assign partition và `auto-offset-reset=latest`. Producer ACK, consumer bắt đầu đọc từ cuối topic.

**Định hướng:** trong test có group mới, cấu hình `earliest` hoặc chờ listener assignment trước khi publish; kiểm tra đúng topic/group/offset, tránh shared consumer state và xác nhận test đã thực sự dùng Kafka broker của Testcontainers.

### Bài thực hành tổng hợp: một suite có bằng chứng theo từng ranh giới

Thiết kế một suite với PostgreSQL và Kafka Testcontainers:

1. **Command/outbox atomic:** tạo order qua Spring service thật; sau commit query hai bảng, assert row/event đúng ID, version, payload. Cho insert outbox lỗi có chủ đích và kiểm tra cả order rollback trong test riêng.
2. **Eventual projection:** gọi publisher thật, chờ Awaitility đến khi summary có đúng customer, amount, status, version và cardinality trong deadline.
3. **Đường HTTP read model:** gọi GET API thật sau command; chờ response có JSON cuối, không chỉ check DB.
4. **Duplicate:** áp cùng `eventId` hai lần qua projector thật; assert một processed marker và một projection. Mở rộng lên Kafka duplicate delivery với test probe/offset evidence cho lần thứ hai.
5. **Out-of-order:** gửi version2 trước version1, assert projection giữ version2 và thông tin đúng.
6. **Crash/retry:** mô phỏng publisher crash sau Kafka ACK trước DB marker; sau restart phát lại, consumer không nhân đôi side effects.
7. **Terminal failure:** inject poison event; quan sát DLT/failure record và fail-fast thay vì chờ 20 giây vô nghĩa.
8. **Controlled pause:** giữ consumer tại gate, assert pre-release state theo contract; release và bounded await final state.
9. **Isolation:** chạy hai tests song song với UUID riêng, kiểm tra không nhiễm state; nếu test thao tác Kafka consumer group toàn cục, tách resource owner.
10. **SLO ngoài functional CI:** mô tả phép đo `Tproject - Tcommit` cho 1.000+ events dưới tải đại diện, báo percentile thay vì suy SLO từ một test.

Mỗi test cần ghi **Given – When – Then**, ranh giới transaction, identity fixture, predicate, poll interval, deadline, bằng chứng failure và **điều chưa được chứng minh**. Không đưa test được thiết kế để chạy lâu vào mọi PR nếu chỉ một phần nhỏ đã cần thiết cho merge gate.

## 20. Checklist trước khi đưa eventual-consistency integration test vào CI

- [ ] Hợp đồng ghi/đọc đã nói rõ **nguồn nào đồng bộ, nguồn nào eventual**.
- [ ] Đã xác định boundary `Tcommit`, publish, consume, projection commit và observation.
- [ ] Test chờ **predicate trên dữ liệu thật**; không dùng sleep cố định/busy-wait vô hạn.
- [ ] Predicate lọc đúng order/event/customer/tenant ID riêng và assert field nghiệp vụ, version, cardinality.
- [ ] Awaitility có `atMost` hữu hạn, poll interval hợp lý, và không đặt tải polling vô ích lên DB.
- [ ] Condition chỉ đọc trạng thái; không gọi lại command/publish trong mỗi poll.
- [ ] Chỉ coi “chưa có row/version cũ” là transient khi phù hợp; lỗi schema/DB/security không bị nuốt.
- [ ] Test không mang outer `@Transactional` nếu consumer độc lập cần thấy dữ liệu đã commit.
- [ ] Command/outbox được kiểm tra atomic bằng transaction và schema/migration thật.
- [ ] Kafka producer ACK, outbox published marker và projection commit không bị đánh đồng.
- [ ] Outbox/consumer có chính sách at-least-once, idempotency và retry hợp lý.
- [ ] Test duplicate có bằng chứng attempt thứ hai đã xử lý trước khi assert side effects.
- [ ] Test out-of-order không cho version cũ ghi đè state mới; hiểu giới hạn của full-state versus delta events.
- [ ] Dùng Spring bean/consumer/publisher thật trong test tích hợp, không mock chính boundary cần chứng minh.
- [ ] PostgreSQL/Kafka Testcontainers có topic, serializers/deserializers, group ID và lifecycle rõ.
- [ ] Có chiến lược consumer readiness và offset reset phù hợp test group mới.
- [ ] Database/topic/group/IDs được cô lập, không phụ thuộc test order hoặc state còn sót.
- [ ] Test cleanup không xóa dữ liệu khi consumer vẫn xử lý, không truncate bảng dùng chung.
- [ ] Nếu cần chứng minh trạng thái chưa hội tụ, có gate/pause trước publish/consume, không dựa vào may rủi.
- [ ] Timeout được báo cùng last observed state, outbox pending, Kafka/consumer logs và nguyên nhân có thể tái hiện.
- [ ] Deadline test được phân biệt với SLO/latency percentile production.
- [ ] Read model được quan sát qua API khi contract dành cho người dùng cần như vậy; không chỉ query source DB.
- [ ] Nếu có cache/read replica/saga, test chờ đúng đích quan sát và side effects liên quan.
- [ ] CI không in raw token/PII/payment data trong failure logs; artifacts có quyền và retention phù hợp.
- [ ] JUnit report chứng minh đúng integration tests thực sự đã chạy; build xanh với 0 test không phải bằng chứng.
- [ ] Test nêu rõ **giới hạn**: không chứng minh mọi lịch chạy, mọi outage hay exactly-once end-to-end.

## Kết luận

**Nhất quán cuối cùng** cho phép một read model, cache hoặc replica tạm thời đi sau nguồn dữ liệu đã commit; tính đúng không được đo bằng việc mọi lần đọc phải thấy trạng thái mới ngay lập tức. Trong integration test, ta cần xác định ranh giới commit, event publish, consumer processing và projection commit; sau đó dùng **điều kiện hội tụ cụ thể với deadline hữu hạn** thay vì `Thread.sleep`. JUnit + Awaitility + Spring TestContext + PostgreSQL/Kafka Testcontainers có thể xác minh đường command/outbox → Kafka → read model thực, đồng thời bảo vệ đúng identity, dữ liệu, version và transaction visibility. Các bài test duplicate, out-of-order, fault/retry, terminal failure và cô lập CI là cần thiết để tránh hệ thống “có vẻ hội tụ” nhưng vẫn sai nghiệp vụ. Cuối cùng, **test timeout** chỉ chứng minh một predicate chưa được quan sát đúng trong ngân sách đã định; nó không tự chứng minh sự kiện vĩnh viễn bị mất, và một test xanh không thay thế việc đo SLO hội tụ trong production. Khi chọn đúng điều kiện, đúng ranh giới và đúng bằng chứng, kiểm thử hệ thống phân tán sẽ vừa ổn định hơn vừa đáng tin cậy hơn.
