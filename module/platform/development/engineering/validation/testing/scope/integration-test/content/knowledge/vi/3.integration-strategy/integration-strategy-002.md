# Tích hợp tăng dần theo dependency và khả năng nghiệp vụ

Trong một hệ thống có API, service, database, message broker và dịch vụ bên ngoài, các thành phần có thể chạy tốt khi kiểm thử riêng nhưng vẫn lỗi khi ghép lại: câu SQL không tương thích database, service gọi sai hợp đồng HTTP, sự kiện gửi trước khi transaction commit hoặc consumer xử lý trùng. Nếu chờ tới khi mọi thành phần “xong hết” rồi mới nối toàn bộ hệ thống, nhóm phát triển phải chẩn đoán quá nhiều nguyên nhân cùng lúc.

**Tích hợp tăng dần** (*incremental integration*) là cách đưa từng nhóm thành phần vào một đường chạy thực, kiểm chứng ranh giới vừa nối và giữ đường chạy đã kiểm chứng ổn định trước khi mở rộng tiếp. Hai nguyên tắc hữu ích là:

1. **Theo dependency:** kết nối từ những thành phần hoặc hợp đồng mà các thành phần khác phụ thuộc vào, sao cho mỗi bước có nền tảng tương đối ổn định.
2. **Theo khả năng nghiệp vụ:** chọn những luồng có giá trị hoặc rủi ro cao (tạo đơn, giữ hàng, thanh toán), hoàn thiện từng lát cắt có kết quả quan sát được, thay vì chỉ “lắp xong” các lớp kỹ thuật.

Bài thuộc chương **Chiến lược tích hợp** của học phần `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Mục tiêu là thiết kế thứ tự tích hợp và kiểm thử tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành tư duy tổ chức JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để bộ integration test đủ ổn định trong CI.

## 1. Vì sao phải có chiến lược tăng dần?

Giả sử một team phát triển dịch vụ đặt hàng. API nhận yêu cầu, service tạo đơn trong PostgreSQL, gọi dịch vụ thanh toán và xuất bản sự kiện cho kho hàng. Mỗi thành phần đã có unit test. Đến cuối sprint, team bật tất cả kết nối cùng một lúc và nhận lỗi: đơn bị tạo trùng, payment báo thành công nhưng DB rollback, broker nhận bản tin thiếu field và kho không xử lý được.

Ở cách tích hợp đồng loạt (*big-bang integration*), một lần test đỏ có nhiều nguyên nhân có thể xảy ra. Ở cách tăng dần, team có thể đã xác minh API → service → DB trong một bước, HTTP payment trong bước khác và publish/consume trong bước sau. Phạm vi tìm lỗi nhỏ hơn và việc sửa có thể gắn với thay đổi vừa xuất hiện.

| Tiêu chí | Tích hợp đồng loạt | Tích hợp tăng dần |
|---|---|---|
| Thời điểm thấy lỗi giữa các thành phần | Thường muộn | Ngay khi một ranh giới được kết nối |
| Khả năng khoanh vùng lỗi | Khó vì nhiều thành phần thay đổi đồng thời | Tốt hơn khi mỗi bước có trạng thái kiểm chứng rõ |
| Giá trị nghiệp vụ trong giai đoạn xây dựng | Dễ chỉ có “các thành phần đã xong” | Có thể có luồng nhỏ chạy xuyên suốt sớm |
| Công sức ban đầu | Ít phải lập kế hoạch đường tích hợp | Cần lập bản đồ phụ thuộc, định nghĩa contract và fixture |
| Rủi ro trượt CI | Dễ bùng nổ ở đợt ghép cuối | Được phát hiện và xử lý theo từng đợt |

Tăng dần không tự bảo đảm chất lượng. Nếu mỗi đợt chỉ thêm một mock mà không kiểm tra ranh giới thật, suite có thể rất xanh trong khi lỗi tương tác vẫn chưa được phát hiện.

## 2. Hai trục lựa chọn: dependency và khả năng nghiệp vụ

### 2.1. Dependency là quan hệ “muốn chạy đúng thì cần gì?”

Một dependency có thể là:

- **Thực thi:** `CheckoutService` gọi `OrderRepository` và `PaymentGateway`.
- **Dữ liệu:** đơn hàng cần bảng `orders`, constraint và migration.
- **Hợp đồng:** producer tạo sự kiện theo schema mà consumer hiểu.
- **Hạ tầng:** publish/consume cần broker, topic/queue và cấu hình kết nối.
- **Thời gian:** phát sự kiện sau khi đơn đã commit hoặc khi outbox đã được ghi bền vững.

Một đồ thị phụ thuộc cho biết các điểm chặn kỹ thuật; nó không nhất thiết nói luồng nào nên được ưu tiên về mặt nghiệp vụ.

```mermaid
flowchart LR
    HTTP["Order API"] --> APP["Checkout application service"]
    APP --> ORD["OrderRepository"]
    ORD --> DB[("PostgreSQL")]
    APP --> PAY["Payment gateway port"]
    PAY --> EXT["External payment HTTP"]
    APP --> OUT["Outbox writer"]
    OUT --> DB
    OUT --> PUB["Outbox publisher"]
    PUB --> MQ[("Message broker")]
    MQ --> CON["Inventory consumer"]
    CON --> INV["Inventory database"]
```

Ở ví dụ này, mũi tên thể hiện thành phần **phụ thuộc hoặc tương tác với** thành phần phía sau; không nhất thiết biểu diễn thứ tự thời gian. Trong triển khai dùng outbox, `Outbox publisher` đọc dữ liệu outbox đã commit và đưa lên broker; service không cần trực tiếp publish bản tin trước khi transaction lưu đơn hoàn tất.

Phân biệt hai loại phụ thuộc:

| Loại | Ý nghĩa | Cách xử lý trước khi tích hợp |
|---|---|---|
| **Bắt buộc để bảo toàn hành vi** | Thiếu thì không thể chứng minh kết quả mong muốn | Dựng implementation thật hoặc thiết lập một contract có thể xác minh |
| **Có thể thay thế có kiểm soát** | Không nằm trong mục tiêu test hiện tại | Dùng stub/fake tại ranh giới, ghi rõ giới hạn kiểm chứng |

Ví dụ, để chứng minh PostgreSQL ghi đơn đúng constraint, phải dùng database tương thích production; payment provider có thể được thay bằng HTTP stub nếu bài test không kiểm hợp đồng provider thực tế. Để kiểm tra publish/consume, broker cần được đưa vào đường chạy thật.

### 2.2. Khả năng nghiệp vụ là kết quả mà người sử dụng quan sát được

Một khả năng nghiệp vụ (*business capability*) có thể là:

- Tạo đơn hàng với một sản phẩm và nhận mã đơn.
- Gửi lại cùng idempotency key mà không tạo đơn trùng.
- Nhận từ chối thanh toán và giữ trạng thái đơn nhất quán.
- Gửi yêu cầu giữ hàng và nhận trạng thái đã giữ hoặc không đủ hàng.
- Hủy đơn, phát sự kiện và hoàn trả số lượng dự trữ.

Những khả năng này có thể đi xuyên qua nhiều lớp. Do đó, “đã tích hợp repository” là một mốc kỹ thuật, còn “người dùng tạo được đơn và đọc lại được đơn” mới là một mốc có ý nghĩa nghiệp vụ.

Một lát cắt dọc (*vertical slice*) nhỏ vẫn có thể có API, service và database thật. Khi chưa có payment thực, có thể dùng một HTTP stub đáp ứng hợp đồng đã thống nhất để dựng luồng trước, sau đó mở rộng khả năng theo rủi ro.

### 2.3. Kết hợp hai trục như thế nào?

Dependency xác định **điều kiện cần** để một lát cắt hoạt động; khả năng nghiệp vụ xác định **thứ đáng ưu tiên**. Không nhất thiết xây xong toàn bộ database layer rồi toàn bộ service layer rồi toàn bộ controller layer.

Một quy tắc thực hành:

1. Chọn một kết quả nghiệp vụ có giá trị và phạm vi nhỏ.
2. Vẽ đường đi tối thiểu qua các dependency cần thiết để đạt kết quả đó.
3. Đánh dấu ranh giới nào phải dùng thành phần thật để bắt lỗi mục tiêu.
4. Tích hợp đường đi đó, chạy test có assertion quan sát được.
5. Mở rộng một dependency hoặc một tình huống nghiệp vụ tiếp theo; giữ các bước trước không bị regression.

## 3. Chọn thứ tự tích hợp: không chỉ là sắp xếp đồ thị

### 3.1. Đồ thị phụ thuộc và thứ tự topo

Với đồ thị không có chu trình (DAG), có thể dùng **topological ordering** để tìm thứ tự mà dependency cần thiết được chuẩn bị trước thành phần sử dụng nó.

Ví dụ:

```text
PostgreSQL + migration
         ↓
    OrderRepository
         ↓
    CheckoutService
         ↓
       Order API
```

Đó là trật tự hợp lý để dựng nền tảng persistence, nhưng **không nên đợi đến cuối mới chạy test HTTP → service → DB**. Ngay khi đường đi hoàn chỉnh tối thiểu tồn tại, phải kiểm thử toàn đường đi đó.

Hệ thống thực thường có tương tác qua lại, chẳng hạn service A phát sự kiện cho B, B gọi ngược A. Đây là **chu trình ở cấp hệ thống**, không thể ép toàn bộ vào thứ tự topo đơn giản. Khi gặp chu trình:

- Xác định rõ contract tại mỗi ranh giới (OpenAPI, event schema, DTO).
- Chia các bước thành đơn vị nhỏ dựa trên port/interface hoặc event contract.
- Dùng stub cho dependency chưa sẵn sàng, nhưng lên lịch thay stub bằng tương tác thật.
- Kiểm tra tránh callback đồng bộ vòng lặp, circular Spring bean dependency và transaction kéo dài qua mạng.

Có thể phân nhóm các thành phần phụ thuộc vòng thành một cụm rồi hoạch định cách kiểm chứng riêng từng contract và cả cụm. **Không dùng thứ tự topo như một lý do để trì hoãn kiểm thử tích hợp thực tế.**

### 3.2. Ma trận chọn lát cắt theo rủi ro

Đối với nhiều khả năng nghiệp vụ đang chờ tích hợp, nên cùng team đánh giá:

| Câu hỏi | Gợi ý mức ưu tiên cao |
|---|---|
| Nếu lỗi xảy ra, ảnh hưởng tới ai? | Mất tiền, mất đơn, lộ dữ liệu, lệch tồn kho |
| Ranh giới nào mới hoặc chưa từng chạy thật? | Cổng thanh toán mới, broker mới, migration phức tạp |
| Khả năng phát hiện lỗi bằng unit test có đủ không? | Không đủ khi cần constraint, transaction, HTTP hoặc broker thật |
| Có nhiều nhóm cùng phụ thuộc contract này không? | Event schema có nhiều consumer, public API |
| Kết quả có đủ nhỏ để hoàn thiện và chứng minh không? | Có một đầu ra cụ thể, có thể quan sát và kiểm tra |

**Mức ưu tiên ≠ số lượng dependency.** Một luồng “thanh toán thất bại không được đánh dấu đã trả tiền” có thể cần được kiểm sớm hơn tính năng xem danh sách đơn, dù đường đi của nó phức tạp hơn.

Không cần chấm điểm giả chính xác. Khi phải lập lịch, một bảng có mức **cao / vừa / thấp**, kèm lý do và người chịu trách nhiệm cho mỗi ranh giới, thường đủ để ra quyết định.

## 4. Một lộ trình tích hợp mẫu cho dịch vụ đặt hàng

Giả sử phạm vi release đầu tiên là tạo đơn, thanh toán và đặt giữ hàng. Các đợt sau đây minh họa cách đi từ nền tảng kỹ thuật đến giá trị nghiệp vụ:

| Đợt | Khả năng đạt được | Dependency thật mới được kết nối | Assertion bắt buộc | Những gì chưa chứng minh |
|---|---|---|---|---|
| **0 — Nền tảng** | Ứng dụng có thể khởi động với database test | PostgreSQL Testcontainers, schema migration, datasource | Context khởi động; migration/constraint hợp lệ | HTTP, nghiệp vụ đặt hàng |
| **1 — Tạo đơn** | `POST /orders` tạo đơn và `GET /orders/{id}` đọc lại | Controller, service, repository, PostgreSQL | HTTP status/body; record đã commit và đọc được | Payment, message broker |
| **2 — Xử lý thanh toán** | Đơn được cập nhật đúng khi payment chấp nhận/từ chối/timeout | HTTP client thật với payment stub qua socket | URL/body/header, số lần retry, trạng thái persisted | Tương thích thật với provider sandbox |
| **3 — Phát sự kiện** | Đơn đã commit sinh `OrderCreated` đúng schema | Outbox + publisher, broker container | Event đến broker sau commit, không có event của giao dịch rollback | Consumer xử lý nghiệp vụ kho |
| **4 — Giữ hàng** | Consumer đặt giữ tồn kho theo event | Consumer, inventory persistence, broker | Có bản ghi giữ hàng; xử lý duplicate và retry | Cấu hình triển khai production |
| **5 — Luồng xuyên dịch vụ** | Có thể tạo đơn, nhận kết quả thanh toán, giữ hàng | Toàn tuyến cần thiết trong môi trường kiểm thử | Trạng thái cuối, correlation ID, hành vi khi một khâu lỗi | Đặc điểm tải production và mọi tình huống bên ngoài |

Đợt 0 là điều kiện kỹ thuật, không cần biến nó thành một dự án riêng kéo dài nhiều tuần. Có thể hoàn thành nó ngay trong cùng thay đổi với đợt 1. Các đợt trong bảng cũng không nhất thiết tương ứng mỗi đợt một sprint; chúng là các **checkpoint có kết quả kiểm chứng được**.

### 4.1. Đợt 1: đường đi tối thiểu API → service → PostgreSQL

```mermaid
sequenceDiagram
    participant C as Client/Test
    participant API as OrderController
    participant S as OrderService
    participant DB as PostgreSQL
    C->>API: POST /orders
    API->>S: createOrder(command)
    S->>DB: INSERT order + items
    DB-->>S: Commit thành công
    S-->>API: orderId, CREATED
    API-->>C: HTTP 201 + orderId
    C->>API: GET /orders/{id}
    API->>DB: Đọc order đã lưu
    DB-->>API: Order
    API-->>C: HTTP 200 + trạng thái CREATED
```

**Điều kiện hoàn tất:** API trả kết quả đúng, record được commit, schema được migration và bài test có thể chạy từ trạng thái database sạch trong CI. Đường đi này cần được giữ làm regression test khi thêm payment và messaging.

Ở giai đoạn này có thể dùng adapter tạm cho những hệ thống chưa tích hợp, nhưng adapter phải được tiêm tại ranh giới rõ ràng (`PaymentGateway` / `EventPublisher`), không rải điều kiện “test mode” khắp logic nghiệp vụ.

### 4.2. Đợt 2: kết nối HTTP payment mà không phụ thuộc provider thật

Thêm implementation HTTP client thật tới một HTTP stub (ví dụ WireMock). Kiểm tra tối thiểu:

- Request có correlation/idempotency key và body theo contract.
- Thành công, từ chối, HTTP `503`, timeout đều được map sang trạng thái nghiệp vụ có chủ đích.
- Retry có giới hạn và không lặp vô hạn tạo giao dịch trùng.
- Khi DB persist thất bại, thiết kế đã xác định được cách xử lý chênh lệch giữa thanh toán và đơn hàng (nếu yêu cầu nhất quán, cần cơ chế bù hoặc trạng thái chờ xử lý).

Test với stub xác minh hành vi HTTP của ứng dụng, **chưa** xác minh provider thật chấp nhận mọi field. Bổ sung contract check hoặc sandbox test có kiểm soát trước khi release.

### 4.3. Đợt 3: nối messaging ở ranh giới transaction

Nếu publish `OrderCreated` ngay trước lúc commit DB mà commit sau đó thất bại, consumer có thể nhận sự kiện của đơn không tồn tại. Nếu publish sau commit bằng lời gọi mạng đơn giản, có thể có khoảng trống: DB đã commit nhưng broker chưa nhận message do mất mạng.

Cách thường dùng để giảm rủi ro mất sự kiện là **transactional outbox**: ghi bản ghi đơn và bản ghi outbox trong cùng transaction database; một publisher đọc outbox đã commit rồi phát lên broker.

```mermaid
sequenceDiagram
    participant API as Checkout API
    participant DB as PostgreSQL
    participant P as Outbox publisher
    participant MQ as Broker
    API->>DB: BEGIN, INSERT order + outbox row
    alt DB commit thành công
        DB-->>API: COMMIT
        P->>DB: Đọc outbox đã commit
        DB-->>P: Event pending
        P->>MQ: Publish OrderCreated
        MQ-->>P: Ack
        P->>DB: Đánh dấu đã phát
    else DB rollback
        DB-->>API: ROLLBACK
        Note over P,MQ: Không có outbox row đã commit để phát
    end
```

Outbox thường cung cấp cơ sở cho **at-least-once delivery**. Publisher có thể phát lại sự kiện khi mất ack hoặc chết giữa publish và đánh dấu, vì vậy consumer cần idempotency. Không nên hứa “exactly once” chỉ vì đã có outbox; hiệu quả end-to-end còn phụ thuộc broker, transaction của consumer và xử lý bản tin lặp.

**Điều kiện hoàn tất:** với transaction thành công, sự kiện hợp lệ cuối cùng đến broker; với rollback, không có outbox record đã commit; trong trường hợp publish bị gián đoạn, hệ thống có cơ chế retry và không làm sai dữ liệu nghiệp vụ.

### 4.4. Đợt 4–5: đưa consumer thật vào khả năng giữ hàng

Bắt đầu bằng một sự kiện đúng schema được publish qua broker thật và kiểm tra consumer tạo một reservation. Sau đó mở rộng trường hợp:

1. Sự kiện được gửi hai lần: không tạo hai reservation.
2. Hàng không đủ: chuyển trạng thái nghiệp vụ phù hợp, không âm tồn kho.
3. Consumer khởi động lại: xử lý theo quy tắc ack/retry đã thống nhất.
4. Dịch vụ downstream lỗi: có đường retry, dead-letter hoặc xử lý bù rõ ràng.

Khi chuỗi hoàn chỉnh, viết một số **end-to-end test có chủ đích** chứng minh luồng tạo đơn → thanh toán → giữ hàng. Đừng sao chép toàn bộ tổ hợp case của mỗi lớp lên end-to-end suite; các edge case nên nằm chủ yếu ở lớp tích hợp gần ranh giới gây lỗi.

## 5. Kết hợp các phương pháp top-down, bottom-up và vertical slice

| Phương pháp | Bắt đầu từ đâu? | Lợi thế | Giới hạn |
|---|---|---|---|
| **Bottom-up** | Hạ tầng / repository / adapter cấp thấp | Bắt lỗi migration, SQL, kết nối sớm; nền tảng ổn định | Có thể chưa có luồng nghiệp vụ quan sát được |
| **Top-down** | API hoặc entry point của người dùng | Xác thực contract và hành vi từ phía client sớm | Cần stub cho adapter còn thiếu, dễ quá tin vào mock |
| **Sandwich / hybrid** | Hai phía cùng tiến rồi nối ở service | Song song được giữa API và hạ tầng | Tốn công quản lý contract và điểm ghép |
| **Vertical slice** | Một khả năng nghiệp vụ nhỏ xuyên các lớp | Có giá trị end-to-end sớm, rõ acceptance criteria | Cần chọn lát cắt đủ nhỏ và chuẩn bị dependency vừa đủ |

Với ứng dụng Spring Boot nhiều dependency, cách phù hợp thường là **hybrid theo vertical slice**: chuẩn bị những dependency nền tảng cần thiết, rồi đưa một capability nhỏ qua API → service → persistence; các nhánh payment và messaging được nối vào theo rủi ro. Đây là lựa chọn theo bối cảnh, không phải luật cố định.

### 5.1. Contract trước implementation ở những chỗ phải chờ nhóm khác

Khi team Payment và team Checkout làm việc song song, thống nhất contract trước:

```yaml
# Minh họa một event contract tối giản, không phải schema hoàn chỉnh.
eventType: OrderCreated
schemaVersion: 1
eventId: "uuid"
orderId: "uuid"
occurredAt: "2026-01-01T00:00:00Z"
items:
  - sku: "book-01"
    quantity: 2
```

Trước khi tích hợp broker, producer test có thể kiểm serializer tạo đúng fields; consumer test có thể dùng fixture theo contract này. Khi kết nối thật, chạy test publish/consume để chứng minh cả hai đọc cùng định dạng. Cần quy ước thêm quy tắc tương thích schema khi thêm, đổi hoặc bỏ field.

Contract test không thay thế integration test. Nó kiểm **điều hai phía cam kết nói với nhau**; integration test kiểm **chúng thật sự nói chuyện được trong môi trường đang dựng**.

## 6. Thiết kế kiểm thử cho từng đợt với JUnit và Spring TestContext

### 6.1. Ví dụ test đợt 1 với PostgreSQL Testcontainers

Đoạn sau minh họa kiểm thử một khả năng nhỏ: tạo đơn qua Spring MVC, sau đó đọc dữ liệu đã lưu từ PostgreSQL. Nó giả định ứng dụng có `POST /orders` nhận `customerId` và `sku`, trả `id`; có bean `OrderRepository`; service ở giai đoạn này chưa cần payment/broker thật. Tên domain và cấu hình được điều chỉnh theo ứng dụng cụ thể.

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import java.util.UUID;

import com.jayway.jsonpath.JsonPath;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
class CreateOrderSliceIT {

    @Container
    static final PostgreSQLContainer<?> db =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withDatabaseName("checkout_it");

    @DynamicPropertySource
    static void dbProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", db::getJdbcUrl);
        registry.add("spring.datasource.username", db::getUsername);
        registry.add("spring.datasource.password", db::getPassword);
    }

    @Autowired MockMvc mvc;
    @Autowired OrderRepository orders;

    @BeforeEach
    void cleanup() {
        // Chỉ minh họa khi bảng order không có dữ liệu phụ thuộc.
        // Schema thực tế cần cleanup hoặc isolation phù hợp.
        orders.deleteAll();
    }

    @Test
    void createsOrderThroughApiAndPersistsIt() throws Exception {
        String customerId = "it-" + UUID.randomUUID();
        String body = """
            {"customerId":"%s","sku":"book-01","quantity":1}
            """.formatted(customerId);

        var result = mvc.perform(post("/orders")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(body))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.id").isNotEmpty())
                .andReturn();

        String id = JsonPath.read(
                result.getResponse().getContentAsString(), "$.id");

        // Kiểm kết quả sau khi request đã xử lý, bằng repository thật.
        assertThat(orders.findById(UUID.fromString(id))).isPresent();
    }
}
```

**Các điểm cần hiểu:**

- `@SpringBootTest` khởi tạo Spring application context; `@AutoConfigureMockMvc` chạy qua stack Spring MVC trong cùng process, không kiểm tra TCP network của ứng dụng.
- `@Testcontainers` và `@Container` dùng một PostgreSQL container cho lớp test; `@DynamicPropertySource` truyền JDBC URL động vào Spring TestContext.
- Test đọc entity từ DB thật để chứng minh thêm một phần đường tích hợp, ngoài mã HTTP.
- Không gắn `@Transactional` vào test này nếu mục tiêu là kiểm hành vi commit và đọc dữ liệu sau khi API xử lý; ở một số cấu hình rollback của test có thể che lỗi commit.
- Ví dụ giả định `OrderRepository` dùng ID `UUID`, schema đã migration, ứng dụng có JSON contract và các adapter chưa cần thiết được cấu hình phù hợp. Cần PostgreSQL JDBC driver và dependencies Spring Test, JUnit Jupiter, Testcontainers trong test runtime; code là khung học tập, không thể chạy độc lập khi thiếu domain ứng dụng.

Một assertion `findById` đủ minh họa persistence, nhưng bài test thực tế nên kiểm thêm customer ID, item, trạng thái, constraint và transaction theo acceptance criteria.

### 6.2. Một test đợt 2 nên kiểm ranh giới HTTP, không chỉ mock method

Khi Payment API trả `503`, mục tiêu không phải chứng minh `PaymentGateway` được gọi đúng một lần, mà là kiểm HTTP client tạo đúng request, retry trong giới hạn và trạng thái đơn nhất quán.

Ví dụ dạng Given–When–Then:

```gherkin
Given HTTP payment stub trả 503 hai lần rồi 200
  And một đơn PENDING_PAYMENT đã được lưu trong PostgreSQL
When  checkout service yêu cầu xử lý payment
Then  stub nhận request đúng đường dẫn, header idempotency và body
  And số lần gọi không vượt chính sách retry
  And trạng thái đơn phản ánh kết quả cuối đúng contract
```

Có thể dùng WireMock/MockWebServer cho HTTP stub, song song PostgreSQL container nếu phải quan sát transaction và trạng thái đã commit. Không gọi provider thật ở mỗi PR; vẫn phải có một cơ chế kiểm chứng hợp đồng với sandbox/provider khi thích hợp.

### 6.3. Đợt 3–4 cần assertion bất đồng bộ có giới hạn thời gian

Một test consumer thành công phải quan sát **trạng thái được xử lý**, không chỉ xác minh producer gọi `send`:

```java
// Minh họa, yêu cầu Awaitility và fixture riêng cho orderId.
publishOrderCreated(orderId);

await()
    .atMost(Duration.ofSeconds(15))
    .untilAsserted(() ->
        assertThat(reservationRepository.findByOrderId(orderId))
            .isPresent()
    );
```

Không dùng `Thread.sleep(5000)` rồi kiểm ngay: nó vừa chậm khi xử lý nhanh, vừa dễ flaky khi CI chậm. Timeout cần dựa trên kết quả đo của môi trường CI; khi hết hạn, log phải chỉ ra `orderId`, `eventId`, consumer group và exception liên quan.

Để kiểm duplicate event, publish **cùng event ID** hai lần và xác nhận chỉ một side effect nghiệp vụ. Để kiểm rollback, cố ý cho transaction ghi đơn thất bại và bảo đảm không có event tương ứng được phát từ outbox đã commit.

## 7. Fixture và cô lập dữ liệu khi mỗi đợt mở rộng

Tăng dần chỉ phát huy tác dụng nếu test cũ tiếp tục chạy đáng tin. Khi đưa thêm broker, consumer hoặc payment, dữ liệu dùng chung có thể khiến bài test ở đợt 1 bắt đầu phụ thuộc thứ tự chạy.

| Nguồn nhiễu | Giải pháp phù hợp |
|---|---|
| Hai test dùng cùng order ID hoặc idempotency key | Dùng UUID/correlation ID riêng theo bài test |
| Test A để lại order, test B đếm toàn bảng | Cleanup có thứ tự hoặc database/schema riêng; assertion theo dữ liệu test sở hữu |
| Consumer vẫn chạy khi test kết thúc | Chờ điều kiện cuối, cô lập topic/consumer group hoặc correlation ID |
| Rollback của test không hoàn tác publish | Cleanup side effect riêng; tránh giả định rollback DB hủy được event |
| Migration/test data khác biệt giữa local và CI | Cùng engine/version database, migration chuẩn và setup tái lập được |
| Các lớp test chạy song song giẫm lên static fixture | Không dùng trạng thái mutable global; giới hạn song song nếu chưa cô lập đủ |

**Chọn ranh giới transaction đúng:** request gửi tới server với `RANDOM_PORT` hoặc consumer chạy ở thread/transaction khác sẽ không tự tham gia rollback của test method. Ngay cả với `MockMvc`, cần xem transaction propagation cụ thể; không dùng `@Transactional` trên test một cách máy móc khi muốn quan sát commit thật.

Ưu tiên fixture đơn giản, biểu đạt mục đích nghiệp vụ:

```text
Given:
  customer = unique(testRunId)
  item = book-01 (stock = 3)
  idempotencyKey = unique(testRunId)
When:
  POST /orders, quantity = 2
Then:
  đúng một order được lưu
  status = CREATED
  item quantity = 2
```

Với test broker, fixture nên có cả `eventId` và `correlationId` để truy vết qua producer, consumer và database. Mỗi đợt mở rộng phải xác minh dữ liệu cũ có thể dọn sạch, không phụ thuộc side effect của test khác.

## 8. Cổng chất lượng sau mỗi bước tích hợp

Không nên chờ tới đợt cuối mới có định nghĩa “xong”. Mỗi bước nên có một **integration gate** gồm những câu hỏi:

1. **Hợp đồng:** request/response hoặc event schema ở ranh giới mới có được kiểm tra không?
2. **Hành vi:** test có assert kết quả nghiệp vụ quan sát được (HTTP, state đã commit, event xử lý xong) không?
3. **Đường lỗi:** có ít nhất một tình huống lỗi quan trọng tại ranh giới mới (timeout, constraint, retry, duplicate, rollback) không?
4. **Cô lập:** chạy riêng, chạy lại, chạy cùng suite có ổn định không?
5. **Chẩn đoán:** khi test đỏ, có đủ order ID, request ID, event ID và log để khoanh vùng không?
6. **CI:** dependency có khởi tạo tự động, không cần sửa tay, không dùng dữ liệu production hoặc bí mật thật không?

Một đợt được xem là hoàn thành khi các tiêu chí **liên quan đến chính đợt đó** được thỏa mãn. Không phải mọi đợt đều cần bật Kafka, chạy payment sandbox hay khởi động toàn bộ microservices.

### 8.1. Đặt test vào CI theo tốc độ phản hồi

Ví dụ một cấu trúc phù hợp cho nhiều nhóm:

| Tầng CI | Khi chạy | Nội dung | Mục đích |
|---|---|---|---|
| **Fast feedback** | Mỗi lần push/PR | Unit, slice, contract adapter ít tốn tài nguyên | Bắt lỗi nhanh trong code và API |
| **Integration gate** | Mỗi PR hoặc PR nhạy cảm | PostgreSQL Testcontainers; broker test của luồng quan trọng | Chặn lỗi tương tác và regression các lát cắt đã tích hợp |
| **Expanded integration** | Theo lịch / trước release | Kết hợp đa service, failure injection, retry/duplicate | Phát hiện lỗi phối hợp và tình huống khó |
| **Deployment smoke** | Sau deploy | Một số luồng cốt lõi qua cấu hình triển khai thực | Phát hiện lỗi environment và đường kết nối |

Tùy tính quan trọng của luồng, nhóm có thể đưa broker test vào mọi PR, nhưng cần đo thời gian startup, p95 suite duration, flaky rate và tần suất rerun. Nếu CI chậm, thu nhỏ context, tận dụng cache Spring TestContext và fixture, tối ưu số container và phạm vi test trước khi hy sinh ranh giới thật đang cần kiểm chứng.

Có thể gắn JUnit 5 tags như `@Tag("integration")` và `@Tag("external-contract")`, rồi cấu hình Maven/Gradle/CI để chọn nhóm phù hợp. Bản thân annotation không tự điều phối pipeline.

## 9. Những sai lầm thường gặp khi tích hợp tăng dần

| Sai lầm | Vì sao nguy hiểm | Cách sửa |
|---|---|---|
| Hoàn thành từng package kỹ thuật rồi đợi cuối mới nối API đến DB | Không có luồng chạy xuyên lớp, lỗi chỉ xuất hiện cuối | Chọn vertical slice nhỏ và đưa vào CI sớm |
| Mọi dependency đều mock đến ngày release | Test xác minh giả định của nhóm thay vì giao thức thực | Thay mock bằng DB/broker/HTTP stub ở ranh giới có rủi ro |
| Dựng tất cả service và broker cho mọi test | Suite chậm, lỗi khó khoanh vùng | Mỗi đợt dùng đúng dependency liên quan; vài test xuyên hệ thống quan trọng |
| Chọn thứ tự theo sơ đồ kiến trúc mà bỏ qua rủi ro nghiệp vụ | Luồng thanh toán/idempotency có thể bị phát hiện lỗi quá muộn | Ưu tiên theo hậu quả lỗi, độ bất định và khả năng giao hàng |
| Không version event contract | Producer và consumer phát triển lệch, dữ liệu sai âm thầm | Contract test/schema version, chính sách tương thích |
| Dùng test `@Transactional` để suy ra publish sau commit là an toàn | Rollback/transaction của test không tương đương đời thật | Test giao dịch commit/rollback thật và side effect ngoài DB |
| Dùng sleep cố định cho consumer | Flaky khi CI chậm và tốn thời gian khi chạy nhanh | Poll trạng thái cuối với timeout hữu hạn |
| Thay đổi thứ tự các đợt nhưng không giữ regression test | Lỗi cũ xuất hiện lại khi nối thêm dependency | Giữ các integration gate theo capability qua mỗi bước |

## 10. Bài tập thiết kế: thêm tính năng hoàn tiền

**Tình huống:** Hệ thống đã tạo và thanh toán đơn. Team cần thêm “hủy đơn và hoàn tiền”, đồng thời khôi phục tồn kho. Có ba ranh giới mới: `Refund API`, payment refund HTTP, và event `OrderCancelled` tiêu thụ bởi inventory service.

Hãy phân tích theo hai trục:

**A. Dependency:** refund command cần order ở trạng thái hợp lệ, transaction cập nhật DB; HTTP refund endpoint cần hợp đồng idempotency; event cần schema và cơ chế phát an toàn sau commit.

**B. Khả năng nghiệp vụ:** ưu tiên một lát cắt “hủy đơn chưa thanh toán” (chỉ đổi state DB), sau đó “hủy đơn đã thanh toán và nhận refund accepted”, rồi “hủy đơn phát event hoàn tồn kho”, cuối cùng là “refund timeout/retry và event duplicate”.

Một lộ trình mẫu:

| Bước | Chứng minh điều gì? | Kiểm thử cốt lõi |
|---|---|---|
| 1 | Hủy đơn chưa thanh toán đổi trạng thái đúng và không gọi refund | API + service + PostgreSQL Testcontainers |
| 2 | Refund request có idempotency key, status update đúng theo HTTP response | HTTP stub + DB, assert số lần retry |
| 3 | `OrderCancelled` chỉ phát khi state transition đã commit | PostgreSQL + outbox + broker |
| 4 | Hai event giống nhau chỉ hoàn tồn kho một lần | Broker + inventory DB + idempotent consumer |
| 5 | Một hành trình hủy đơn đã thanh toán hoạt động xuyên dịch vụ | Một số end-to-end integration test có dữ liệu cô lập |

**Câu hỏi tự kiểm tra:** Nếu payment trả timeout sau khi provider đã hoàn tiền nhưng ứng dụng chưa nhận response, trạng thái nào được lưu? Cần truy vấn trạng thái provider hay retry với idempotency key ra sao? Nếu outbox phát trùng event, consumer khôi phục tồn kho một hay hai lần? Những câu hỏi này quyết định chính xác test nào phải dùng dependency thật và test nào có thể dùng stub.

## 11. Checklist lập kế hoạch tích hợp tăng dần

- [ ] Đã liệt kê khả năng nghiệp vụ cần chứng minh, kèm đầu vào và kết quả quan sát được.
- [ ] Đã vẽ dependency/contract quan trọng, phân biệt ranh giới bắt buộc thật và có thể stub.
- [ ] Đã ưu tiên luồng theo rủi ro và giá trị nghiệp vụ, không chỉ theo vị trí trong kiến trúc.
- [ ] Mỗi đợt có một vertical slice đủ nhỏ, có tiêu chí hoàn tất cụ thể.
- [ ] Có kiểm tra contract ở ranh giới mới và test hành vi xuyên các thành phần đã nối.
- [ ] Database/broker phù hợp được kiểm bằng Testcontainers ở những đợt có rủi ro về hành vi thật.
- [ ] Fixture và dữ liệu được cô lập; test có thể chạy riêng và song song khi hạ tầng cho phép.
- [ ] Transaction, commit, retry, timeout và duplicate event được xét ở các đợt liên quan.
- [ ] Các test của đợt trước được giữ để phát hiện regression sau khi thêm dependency.
- [ ] CI có tầng phản hồi nhanh và tầng tích hợp phù hợp; đo thời gian và tính ổn định.
- [ ] Khi hoàn tất, có ít nhất một test cho đường đi nghiệp vụ quan trọng xuyên các thành phần thật.

## Kết luận

**Tích hợp theo dependency** giúp xác định điều kiện kỹ thuật để các thành phần nói chuyện đúng; **tích hợp theo khả năng nghiệp vụ** giúp chọn đường đi nào đáng hoàn thiện trước. Một chiến lược hiệu quả kết hợp cả hai: chọn lát cắt nghiệp vụ nhỏ, chuẩn bị dependency tối thiểu, nối ranh giới thật theo rủi ro, kiểm chứng kết quả có thể quan sát được và giữ test ổn định trong CI khi hệ thống mở rộng. Nhờ vậy, sai sót về API, database, transaction, messaging và dịch vụ ngoài xuất hiện sớm, được khoanh vùng tốt hơn và ít tích lũy thành lỗi tích hợp cuối kỳ.
