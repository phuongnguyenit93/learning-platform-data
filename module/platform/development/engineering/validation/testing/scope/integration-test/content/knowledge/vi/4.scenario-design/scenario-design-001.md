# Chuyển yêu cầu tương tác thành điều kiện đầu vào và kết quả quan sát

> **Chương:** Thiết kế tình huống  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — học thiết kế kiểm thử tích hợp nhằm xác minh tương tác thật giữa API, service, database, messaging và các phụ thuộc bên ngoài. Ví dụ sử dụng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để hướng đến bộ test ổn định trong CI.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Phân tích một mô tả tương tác giữa nhiều thành phần để xác định **đầu vào**, **tiền điều kiện**, **hành động kích hoạt**, **ranh giới tích hợp** và **kết quả quan sát được**.
2. Viết kịch bản Given–When–Then với giá trị cụ thể, trạng thái ban đầu và trạng thái cuối, bao gồm cả các hiệu ứng **phải xảy ra** và **không được xảy ra**.
3. Biến kịch bản thành các assertion ở đúng nơi: HTTP response, hàng dữ liệu đã commit, bản ghi outbox, message trên broker hoặc thay đổi tại consumer.
4. Thiết kế tình huống thành công, dữ liệu lỗi, ranh giới, retry, timeout, lặp lại và cạnh tranh; chỉ rõ giới hạn của từng test.
5. Chuẩn bị fixture, transaction và cơ chế đợi bất đồng bộ để kết quả đáng tin cậy trong CI.

## 2. Vì sao yêu cầu tương tác chưa phải một test case?

Xét yêu cầu: **“Khi khách hàng tạo đơn hàng, dịch vụ phải kiểm tra tồn kho, lưu đơn và thông báo cho hệ thống thanh toán.”** Câu này mô tả ý định nhưng vẫn thiếu câu trả lời cho các vấn đề quan trọng:

- Khách hàng gửi dữ liệu gì? Sản phẩm có tồn tại không, số lượng tồn là bao nhiêu?
- Kiểm tra tồn kho qua API bên ngoài hay trong database? Thao tác chỉ đọc tồn kho hay còn giữ chỗ?
- “Lưu đơn” có nghĩa là gọi `repository.save()`, flush SQL, hay **commit thành công**?
- “Thông báo” nghĩa là ghi outbox, broker xác nhận nhận message, hay consumer đã cập nhật payment?
- Nếu số lượng tồn không đủ, HTTP trả mã nào? Có phải không có đơn và không có event mới?
- Nếu yêu cầu được gửi hai lần hoặc hai request đến đồng thời, kết quả được phép là gì?

Một bài test chỉ gửi request rồi xác nhận `HTTP 201` có thể vẫn xanh khi đơn không được commit hoặc event mang sai `orderId`. Thiết kế tình huống đòi hỏi chuyển câu mô tả mơ hồ thành **các điều kiện và dấu hiệu có thể kiểm chứng độc lập**.

**Nguyên tắc:** Đừng đồng nhất một lần gọi thành công với hành vi nghiệp vụ đúng. Mỗi assertion phải gắn với một rủi ro hoặc yêu cầu cụ thể; mỗi kết luận phải giới hạn ở những thành phần thực sự được kiểm tra.

## 3. Bảy thành phần của một tình huống tích hợp

Có thể ghi một tình huống theo khung dưới đây:

| Thành phần | Câu hỏi thiết kế | Ví dụ |
|---|---|---|
| **(1) Yêu cầu / bất biến** | Điều gì phải đúng trong mọi kết quả hợp lệ? | Một request key chỉ sinh một đơn hàng; tồn kho không âm |
| **(2) Ranh giới** | Những thành phần thật nào tham gia test? | HTTP mapping → `OrderService` → PostgreSQL |
| **(3) Given** | Trạng thái, cấu hình, fixture và dependency ban đầu là gì? | SKU còn 5 sản phẩm; chưa có đơn mang request key này |
| **(4) When** | Chính xác hành động, payload, thời điểm nào kích hoạt? | `POST /orders`, SKU nói trên, `quantity=2`, request key duy nhất |
| **(5) Then — kết quả dương** | Những giá trị, hàng dữ liệu, event nào **phải có**? | `201`, `orderId`, một row đơn có `quantity=2`, tồn kho còn 3 |
| **(6) Then — kết quả âm** | Điều gì **không được** xảy ra? | Không có đơn thứ hai với cùng request key; không phát event khi thất bại |
| **(7) Thời điểm và oracle** | Quan sát ở đâu, sau commit hay sau bao lâu? | Đọc PostgreSQL sau request; chờ event tối đa 10 giây bằng consumer test |

**Oracle kiểm thử (test oracle)** là nguồn căn cứ để quyết định PASS/FAIL. Oracle có thể là quy tắc nghiệp vụ, hợp đồng API, unique constraint, thay đổi trạng thái database hoặc sự kiện mà consumer thực sự đọc được. Không nên tự lấy output của cùng hàm đang được kiểm thử để tính toàn bộ expected value, vì lúc đó hai phía có thể cùng sai.

Một mẫu mô tả ngắn:

```text
ID: SC-ORDER-01
Yêu cầu: Tạo đơn thành công và lưu trạng thái đúng.
Ranh giới: API + service + PostgreSQL thật.
Given: SKU A có available=5; requestKey K chưa được sử dụng.
When: POST /orders với SKU A, quantity=2, requestKey=K.
Then(+): HTTP 201; orderId hợp lệ; đúng 1 order của K được commit;
         order.quantity=2; inventory.available=3.
Then(-): Không có order thứ hai của K.
Quan sát: HTTP body và SQL query từ kết nối đọc sau request.
```

Sơ đồ quy trình chuyển yêu cầu thành test:

```mermaid
flowchart TD
    A[Yêu cầu tương tác] --> B[Liệt kê thành phần và ranh giới]
    B --> C[Xác định bất biến và quy tắc nghiệp vụ]
    C --> D[Chọn Given và dữ liệu fixture]
    D --> E[Viết When với payload cụ thể]
    E --> F[Định nghĩa Then: có và không có]
    F --> G[Chọn điểm quan sát + thời điểm]
    G --> H[Test tự động + đối chiếu PASS/FAIL]
```

## 4. Ví dụ xuyên suốt: luồng tạo đơn hàng

### 4.1. Chốt hợp đồng của hệ thống minh họa

Để tránh biến giả định thành sự thật, trước hết quy ước hệ thống được dùng trong bài:

1. Client gửi `POST /orders` với `requestKey`, `sku`, `quantity` và `customerId`.
2. `OrderService` đọc và giữ số lượng tồn kho trong **PostgreSQL của ứng dụng**, thực hiện trong một transaction. Khi tạo đơn với `quantity=q`, số lượng khả dụng giảm đúng `q`.
3. Đơn mới có trạng thái `PENDING_PAYMENT`; server trả `HTTP 201`, `orderId`, `status` và `Location` trỏ đến tài nguyên đơn.
4. Trong **cùng transaction**, service ghi một row `OrderCreated` vào bảng outbox với `aggregate_id=orderId`. Một publisher độc lập sẽ chuyển sự kiện từ outbox lên Kafka sau khi commit.
5. `Payment Service` nhận `OrderCreated` và tạo payment `PENDING`; nghiệp vụ thanh toán hoàn thành sau đó, không nằm trong phản hồi tạo đơn.
6. `requestKey` xác định một thao tác tạo đơn. Gửi lại cùng key và cùng payload không tạo đơn hay giảm tồn kho thêm lần nữa. Key cũ với payload khác trả `409`.
7. Số lượng không hợp lệ trả `400`; sản phẩm không tồn tại trả `404`; số lượng vượt tồn kho trả `409`. Các request bị từ chối không tạo đơn/outbox row.

Các trường, mã lỗi, SLA và chính sách idempotency là **hợp đồng ví dụ để thực hành**, cần thay bằng quyết định thực tế của sản phẩm khi áp dụng.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Order API
    participant S as OrderService
    participant D as PostgreSQL
    participant O as Outbox publisher
    participant K as Kafka
    participant P as Payment Service
    C->>A: POST /orders (requestKey, sku, quantity)
    A->>S: createOrder(...)
    S->>D: transaction: kiểm tra + trừ tồn kho
    S->>D: insert order + outbox event
    D-->>S: COMMIT
    S-->>A: orderId, PENDING_PAYMENT
    A-->>C: 201 Created
    O->>D: đọc outbox đã commit
    O->>K: publish OrderCreated
    K-->>P: OrderCreated
    P->>P: tạo payment PENDING
```

**Phân định rõ mốc quan sát:** test API–database xác minh phần từ `POST /orders` đến **commit row đơn và outbox**. Test publisher–Kafka xác minh publish. Test consumer–database thanh toán xác minh xử lý sự kiện. Không được dùng bằng chứng `outbox row tồn tại` để kết luận Payment Service đã tạo payment.

### 4.2. Chuyển yêu cầu ban đầu thành Given–When–Then

```gherkin
Feature: Tạo đơn hàng có tồn kho và sự kiện tích hợp

Scenario: Tạo đơn mới thành công
  Given SKU "BOOK-123" tồn tại và có 5 sản phẩm khả dụng
    And chưa có đơn nào có requestKey "K-001"
  When client gửi POST /orders với requestKey "K-001"
    And payload chứa sku "BOOK-123" và quantity 2
  Then API trả 201 với orderId khác rỗng và status "PENDING_PAYMENT"
    And có đúng một đơn thuộc requestKey "K-001" trong PostgreSQL
    And đơn chứa sku "BOOK-123" và quantity 2
    And tồn kho "BOOK-123" còn 3
    And có đúng một outbox row "OrderCreated" gắn với orderId

Scenario: Từ chối do thiếu tồn kho
  Given SKU "BOOK-123" chỉ còn 1 sản phẩm khả dụng
    And requestKey "K-002" chưa được sử dụng
  When client đặt 2 sản phẩm "BOOK-123" với requestKey "K-002"
  Then API trả 409 với mã lỗi "INSUFFICIENT_STOCK"
    And tồn kho vẫn là 1
    And không có đơn nào có requestKey "K-002"
    And không có outbox row "OrderCreated" cho request đó
```

Giá trị `BOOK-123` và `K-001` trong kịch bản là **dữ liệu minh họa dễ đọc**. Khi viết test chạy song song, cần sinh `sku` và `requestKey` duy nhất hoặc dùng schema/container cô lập, vì hard-code cùng khóa trên nhiều test có thể khiến test phụ thuộc nhau.

## 5. Thiết kế tiền điều kiện (Given) từ đồ thị phụ thuộc

Điều kiện đầu vào của một integration test bao gồm nhiều hơn request body. Phải biết những thứ **đã tồn tại** trước hành động:

| Phụ thuộc | Dữ liệu / cấu hình Given | Cách chuẩn bị | Bằng chứng chuẩn bị đúng |
|---|---|---|---|
| API và Spring context | Route, validation và security đúng cấu hình test | `@SpringBootTest`, `@AutoConfigureMockMvc` hoặc `RANDOM_PORT` | Context khởi động; request đến đúng controller |
| PostgreSQL | Migration đã chạy; SKU tồn tại; tồn kho=5; không có requestKey K | Testcontainers, SQL fixture hoặc repository | Query trước test trả đúng trạng thái |
| Transaction | Unique constraint cho request key; ràng buộc cập nhật tồn kho | Migration schema thực | DB áp dụng constraint, không chỉ mock |
| Broker | Topic, serializer, consumer group/offset kiểm soát | Kafka Testcontainers trong test broker | Consumer có thể nhận message test |
| HTTP bên ngoài | Trạng thái hoặc phản hồi đã chỉ định | WireMock / HTTP stub | Stub nhận đúng URL, header và payload |
| Đồng hồ | Mốc thời gian và múi giờ rõ ràng khi có expiry | Inject `Clock` cố định | Thời gian expected độc lập máy chạy |

### 5.1. Phân biệt tiền điều kiện và kết quả

“Sản phẩm tồn tại và có tồn kho 5” là **Given**. “Sau đặt hàng tồn kho còn 3” là **Then**. Nếu test tự tạo sẵn một đơn rồi đọc lại chính đơn đó mà không chứng minh request làm thay đổi nó, test không xác minh được hành vi tạo đơn.

Một cách tránh nhầm lẫn là đọc trước **trạng thái nền** rồi kiểm tra chênh lệch sau thao tác:

```text
Given: inventory.available = 5, count(order where requestKey=K) = 0
When:  POST /orders(quantity=2, requestKey=K)
Then:  inventory.available = 3, count(order where requestKey=K) = 1
```

Nếu test dùng database chung, không nên assert `count(orders) = 1` trên cả bảng. Phải lọc theo khóa test sở hữu để tránh những row hợp lệ của test khác.

### 5.2. Phân hoạch dữ liệu đầu vào

Với trường `quantity` và quy tắc `1 <= quantity <= available`, tạo các lớp tương đương và giá trị biên:

| Lớp | Given | When | Then |
|---|---|---|---|
| Giá trị âm | `available=5` | `quantity=-1` | `400`, không thay đổi dữ liệu |
| Giá trị bằng không | `available=5` | `quantity=0` | `400`, không thay đổi dữ liệu |
| Nhỏ nhất hợp lệ | `available=5` | `quantity=1` | `201`, tồn kho còn 4 |
| Bằng số lượng còn lại | `available=5` | `quantity=5` | `201`, tồn kho còn 0 |
| Vượt số lượng còn lại | `available=5` | `quantity=6` | `409`, tồn kho còn 5 |
| Mã SKU không tồn tại | Không có SKU đã chọn | `quantity=1` | `404`, không tạo đơn |

Các case khác có thể là `quantity=null`, JSON sai kiểu, `requestKey` thiếu, khách hàng không hợp lệ. Nên đặt phần lớn validation thuần trong unit test hoặc slice test; dùng một số case trọng yếu ở integration test để chứng minh API mapping, transaction và database hoạt động như hợp đồng.

## 6. Thiết kế kết quả quan sát được (Then)

Một tình huống tích hợp thường có **nhiều nơi phải quan sát**. Hãy viết assertion ứng với kết quả thật, không dùng mock verification làm bằng chứng thay thế cho commit hoặc delivery.

| Mốc | Oracle / nơi quan sát | Assertion mẫu | Không thể suy ra chỉ từ mốc đó |
|---|---|---|---|
| Phản hồi API | HTTP status/header/JSON | `201`, `$.orderId` có giá trị, `$.status=PENDING_PAYMENT` | Database đã commit |
| Đơn hàng đã lưu | PostgreSQL thật | Row có request key, SKU, số lượng và trạng thái đúng | Kafka đã nhận message |
| Tồn kho đã trừ | PostgreSQL thật | Giá trị giảm từ 5 xuống 3, không âm | Service thanh toán đã chạy |
| Outbox bền vững | Row outbox đã commit | `OrderCreated.aggregate_id == orderId`, payload đúng | Publisher đã chuyển message thành công |
| Broker đã nhận | Consumer test đọc Kafka | Đúng topic/key, event ID, payload trong timeout | Business handler đã áp dụng side effect |
| Downstream đã xử lý | Payment database hoặc API | Payment `PENDING` cho `orderId`, không có trùng theo `eventId` | Thanh toán đã hoàn tất |

### 6.1. Kết quả dương và kết quả âm

Khi một thao tác bị từ chối, chỉ kiểm tra HTTP `4xx` là thiếu. Cần thêm **negative assertion**: không có row đơn, tồn kho không đổi và không có outbox event. Khi thao tác thành công, xác minh **đúng một hiệu ứng nghiệp vụ**, không chỉ “có ít nhất một row”.

Ví dụ:

```sql
-- Positive assertion: đúng một đơn của request đang kiểm thử.
select count(*) from orders where request_key = :requestKey;

-- Kiểm tra trạng thái và nội dung đơn.
select id, sku, quantity, status
from orders where request_key = :requestKey;

-- Negative assertion cho request bị từ chối:
-- count(*) phải bằng 0 với requestKey riêng của test.
select count(*) from orders where request_key = :rejectedKey;
```

Các query chỉ có giá trị khi biến đầu vào là khóa test kiểm soát và schema phản ánh hợp đồng đã nêu.

### 6.2. Phân biệt các thời điểm của giao dịch

Khi service ghi đơn, thứ tự có thể là `save` → `flush` → **commit**. Kiểm tra mock `repository.save()` chỉ chứng minh một lời gọi; ngay cả SQL đã flush vẫn có thể rollback. Với yêu cầu “đơn tồn tại bền vững”, cần quan sát từ transaction đọc độc lập **sau** khi transaction tạo đơn hoàn tất. Với lỗi, cần xác nhận không có dữ liệu đã commit một phần.

`@Transactional` đặt trên test có thể khiến phần thao tác trong test-managed transaction bị rollback sau test. Đó là tiện ích cô lập cho một số repository test, nhưng không phù hợp nếu mục tiêu là chứng minh commit/after-commit. Request qua server thực hoặc consumer bất đồng bộ thường chạy transaction ở thread/process khác và không tự bị rollback bởi test.

### 6.3. Phân biệt các thời điểm bất đồng bộ

Với luồng outbox → Kafka → consumer, nên khai báo rõ mốc mà mỗi test bảo đảm:

- **Outbox persisted:** Có row event đã commit cùng đơn, không bị rơi mất nếu process crash ngay sau commit.
- **Published to broker:** Producer đã gửi và consumer test đọc được event trên broker theo cấu hình đã chọn.
- **Processed downstream:** Consumer cập nhật trạng thái payment đúng, kể cả khi event được giao lại.

Đừng viết “message phải đến ngay lập tức”. Dùng điều kiện đo được, chẳng hạn “trong tối đa 10 giây sau khi commit, consumer test đọc được event có `requestKey=K`”. Giới hạn 10 giây ở đây là **ngưỡng của test minh họa**, cần chọn theo hành vi hệ thống và ngân sách CI thật. Có timeout hữu hạn và điều kiện polling rõ ràng giúp tránh sleep cố định và giảm flaky test.

## 7. Lập ma trận tình huống theo lỗi tương tác

Sau khi viết happy path, mở rộng theo các rủi ro ở ranh giới giữa thành phần:

| ID | Given và When | Then / bất biến quan sát | Test phù hợp |
|---|---|---|---|
| SD-01 | Tồn kho 5, đặt 2, request key mới | `201`; một đơn, tồn kho 3, một outbox row cùng `orderId` | API + service + PostgreSQL |
| SD-02 | Tồn kho 1, đặt 2 | `409`; 0 đơn/outbox mới; tồn kho giữ 1 | API + DB |
| SD-03 | Đặt với `quantity=0` | `400`; 0 side effect bền vững | API + validation + DB |
| SD-04 | Cùng key và cùng payload gửi lại | Trả cùng đơn; không trừ thêm tồn kho; không có thêm hiệu ứng logic `OrderCreated` | API + DB |
| SD-05 | Cùng key nhưng payload khác | `409`; đơn ban đầu không thay đổi | API + DB |
| SD-06 | Hai request đồng thời tranh 1 đơn vị cuối | Không bán quá tồn; tổng số lượng commit không vượt khả dụng | Hai client + PostgreSQL transaction/locking |
| SD-07 | DB báo lỗi trước commit | Không commit đơn hoặc outbox một phần; API trả lỗi phù hợp | Service + DB, fault injection kiểm soát |
| SD-08 | Publisher tạm mất kết nối broker | Outbox đã commit còn có thể retry; không mất ý định phát sự kiện | Outbox publisher + broker lỗi/tái kết nối |
| SD-09 | Một event bị giao hai lần cho consumer | Một hiệu ứng tạo payment theo `eventId`; trạng thái nhất quán | Kafka consumer + payment DB |
| SD-10 | HTTP dependency trả `503` hoặc timeout | Áp dụng retry/fallback theo hợp đồng; không tạo side effect sai | HTTP client + stub + DB khi cần |
| SD-11 | Payload event thiếu field bắt buộc | Consumer xử lý theo chính sách lỗi (reject/DLQ); không tạo payment sai | Contract + consumer integration |

**Không cần gom tất cả vào một E2E test.** Mỗi dòng nên chạy trong **ranh giới nhỏ nhất vẫn phát hiện được lỗi mục tiêu**. Ví dụ SD-06 đòi hỏi database thật có cơ chế đồng thời; SD-11 cần xác minh schema/consumer, không cần trình duyệt.

### 7.1. Tình huống cạnh tranh: expected value phải là bất biến

Nếu chỉ còn 1 sản phẩm và hai request khác nhau cùng đặt 1 sản phẩm, không thể khẳng định trước request A hay B thắng khi chạy song song. Expected value đúng là:

```text
Số lượng đơn được commit thành công <= 1
Tồn kho sau cùng >= 0
Tổng quantity của đơn thành công + tồn kho sau cùng = 1
Không có outbox event cho đơn bị từ chối
```

Nếu yêu cầu nghiệp vụ bắt buộc đúng một request thành công, có thể assert `successCount == 1` khi cả hai request hợp lệ và hệ thống luôn tiếp nhận được ít nhất một request. Cần xem xét timeout và chính sách retry trước khi quyết định oracle. Dùng `CountDownLatch`/barrier để tăng khả năng chồng lấn thời điểm xử lý; **không dùng `Thread.sleep` để giả định đã tái hiện race condition**.

### 7.2. Retry và idempotency

Đầu vào của test idempotency không chỉ là cùng payload, mà còn là **cùng định danh yêu cầu**. Mỗi lần gửi lại phải quan sát `orderId` nhất quán, số hàng đơn không đổi, tồn kho không giảm tiếp và event logic không bị tạo thêm. Nếu broker sử dụng at-least-once delivery, có thể có nhiều lần chuyển phát vật lý; tiêu chí hợp lý thường là **một hiệu ứng nghiệp vụ** và consumer xử lý trùng an toàn, không mặc định rằng broker chỉ gửi đúng một message.

## 8. Hiện thực một kịch bản bằng JUnit, Spring TestContext và Testcontainers

Ví dụ sau chuyển **SD-01** thành test tự động. Giả định ứng dụng Spring Boot có các bảng đã được tạo bằng migration:

```text
inventory(sku VARCHAR PRIMARY KEY, available INTEGER NOT NULL)
orders(id UUID PRIMARY KEY, request_key VARCHAR UNIQUE,
       sku VARCHAR, quantity INTEGER, status VARCHAR)
outbox_events(id UUID PRIMARY KEY, aggregate_id UUID,
              event_type VARCHAR, payload JSONB)
```

Endpoint minh họa nhận JSON `requestKey`, `sku`, `quantity`, trả `201` cùng `orderId`, `status=PENDING_PAYMENT`. Khi commit thành công, service trừ tồn kho, ghi đơn và outbox trong **cùng transaction**. Các trường, SQL và annotation cần điều chỉnh theo ứng dụng thật; đoạn test không thể chạy độc lập nếu chưa có các controller, entity và migration tương ứng.

Ví dụ áp dụng cho Java 17+, JUnit Jupiter, Spring Boot 3.1+ với `@ServiceConnection`, Spring Boot Test, JDBC và Testcontainers PostgreSQL/JUnit Jupiter. Container cần môi trường CI cho phép chạy Docker hoặc container runtime tương thích.

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.Map;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@AutoConfigureMockMvc
@Testcontainers
class CreateOrderScenarioIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper json;

    @Test
    void newOrderCommitsOrderInventoryAndOutboxTogether() throws Exception {
        // Given: dữ liệu thuộc riêng test; không phụ thuộc thứ tự hay ID có sẵn.
        String sku = "IT-" + UUID.randomUUID();
        String requestKey = "REQ-" + UUID.randomUUID();
        jdbc.update("insert into inventory (sku, available) values (?, ?)",
            sku, 5);

        Integer before = jdbc.queryForObject(
            "select available from inventory where sku = ?",
            Integer.class, sku);
        assertThat(before).isEqualTo(5);

        // When: thực hiện request qua Spring MVC tới service và PostgreSQL.
        String body = """
            {"requestKey":"%s","sku":"%s","quantity":2}
            """.formatted(requestKey, sku);
        MvcResult response = mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(body))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.orderId").isNotEmpty())
            .andExpect(jsonPath("$.status").value("PENDING_PAYMENT"))
            .andReturn();

        String orderId = json.readTree(response.getResponse()
            .getContentAsString()).path("orderId").asText();

        // Then: dữ liệu thật đã ghi, kiểm chứng theo key riêng của test.
        Integer count = jdbc.queryForObject(
            "select count(*) from orders where request_key = ?",
            Integer.class, requestKey);
        assertThat(count).isEqualTo(1);

        Map<String, Object> saved = jdbc.queryForMap(
            "select cast(id as varchar) as order_id, sku, quantity, status " +
                "from orders where request_key = ?", requestKey);
        assertThat(saved.get("order_id")).isEqualTo(orderId);
        assertThat(saved.get("sku")).isEqualTo(sku);
        assertThat(((Number) saved.get("quantity")).intValue()).isEqualTo(2);
        assertThat(saved.get("status")).isEqualTo("PENDING_PAYMENT");

        Integer stock = jdbc.queryForObject(
            "select available from inventory where sku = ?",
            Integer.class, sku);
        assertThat(stock).isEqualTo(3);

        Integer events = jdbc.queryForObject(
            "select count(*) from outbox_events " +
                "where aggregate_id = cast(? as uuid) " +
                "and event_type = 'OrderCreated'",
            Integer.class, orderId);
        assertThat(events).isEqualTo(1);

        String payload = jdbc.queryForObject(
            "select cast(payload as text) from outbox_events " +
                "where aggregate_id = cast(? as uuid) " +
                "and event_type = 'OrderCreated'",
            String.class, orderId);
        JsonNode event = json.readTree(payload);
        assertThat(event.path("orderId").asText()).isEqualTo(orderId);
    }
}
```

**Phạm vi bằng chứng:** test này chạy `MockMvc` (không mở HTTP socket), Spring context, service, truy vấn và transaction với **PostgreSQL thật**. Nó chứng minh row đơn, tồn kho và outbox xuất hiện sau khi request hoàn tất, với giả định service không giữ một transaction chưa commit ngoài request. Nó **chưa kiểm chứng Kafka**: thêm một integration test riêng khi mục tiêu là producer/broker/consumer.

**Lưu ý về dữ liệu và transaction:** không gắn `@Transactional` lên test minh họa nếu mục tiêu là quan sát commit thật. Test tự tạo SKU và request key duy nhất; trong suite lớn nên dọn đúng dữ liệu test sở hữu sau khi chạy hoặc dùng database/schema riêng cho từng nhóm test. Nếu tách publisher đọc outbox bất đồng bộ và xóa row ngay khi publish, cần đặt tiêu chí quan sát phù hợp (ví dụ trạng thái outbox lưu lịch sử, hoặc vô hiệu publisher trong test phạm vi API–database). Không nên kiểm tra một row có thể bị job khác xóa trước khi assertion chạy.

### 8.1. Bổ sung case lỗi cùng ranh giới

Với SD-02, test tương tự có thể dựng `inventory.available=1`, gửi `quantity=2`, assert `409`, rồi truy vấn:

```java
// Mã rút gọn bên trong class test, sử dụng requestKey/sku riêng.
Integer orderRows = jdbc.queryForObject(
    "select count(*) from orders where request_key = ?",
    Integer.class, requestKey);
Integer remaining = jdbc.queryForObject(
    "select available from inventory where sku = ?",
    Integer.class, sku);
assertThat(orderRows).isZero();
assertThat(remaining).isEqualTo(1);
```

Để chứng minh không tạo outbox event trong case lỗi, cần một **correlation field phù hợp** trong event/row outbox hoặc một khóa truy vấn gắn với requestKey. Không nên chỉ đếm tổng outbox của database dùng chung. Nếu không có correlation key để quan sát, đó là một hạn chế thiết kế kiểm thử cần xử lý rõ, thay vì viết assertion thiếu chắc chắn.

### 8.2. Khi có HTTP dependency bên ngoài

Giả sử `OrderService` gọi `Inventory Gateway` qua HTTP thay cho đọc bảng `inventory`. Một fixture test có thể khai báo response do WireMock dựng:

```java
// Trích đoạn minh họa, giả định đã khởi tạo WireMockServer và
// cấu hình base URL của InventoryClient trỏ đến server test.
wireMock.stubFor(get(urlEqualTo("/stock/BOOK-123"))
    .willReturn(aResponse()
        .withStatus(200)
        .withHeader("Content-Type", "application/json")
        .withBody("{\"available\":5}")));

// Sau POST /orders: ngoài response và database, kiểm tra client
// thật gửi đúng URL tới stub HTTP.
wireMock.verify(1, getRequestedFor(urlEqualTo("/stock/BOOK-123")));
```

Đây là **mã trích đoạn**, không phải test hoàn chỉnh; WireMock cần lifecycle và cấu hình dynamic property chính xác. Nếu muốn kiểm tra hết retry/timeout, lập Given cho từng `503`, `429`, độ trễ hoặc response sai schema, rồi định nghĩa cả HTTP status của ứng dụng lẫn việc **không tạo đơn** khi dependency thất bại. Stub kiểm chứng cách **client** xử lý giao thức; một contract test hoặc kiểm thử provider riêng mới kiểm tra khả năng tương thích với service thật.

### 8.3. Khi có Kafka và xử lý bất đồng bộ

Để kiểm chứng SD-08/SD-09, dùng broker Testcontainers thật; consumer group và offset riêng cho test; publish/subscribe có `eventId` hoặc `requestKey` để lọc. Ví dụ oracle cho việc nhận sự kiện:

```java
// Pseudocode: pollMatchingEvent là helper của dự án, không phải API
// sẵn có của Kafka/Awaitility. Đăng ký consumer trước khi publish.
await().atMost(Duration.ofSeconds(10)).untilAsserted(() -> {
    var event = pollMatchingEvent(requestKey);
    assertThat(event).isNotNull();
    assertThat(event.type()).isEqualTo("OrderCreated");
    assertThat(event.orderId()).isEqualTo(orderId);
});
```

Không dùng `Thread.sleep(5000)` rồi kết luận message đã tới; CI và broker có thể xử lý với độ trễ khác nhau. Helper polling phải giữ offset, không âm thầm bỏ những message cần đọc. Nếu test yêu cầu consumer xử lý, sau khi đọc message còn phải kiểm tra kết quả ở payment database/API hoặc một dấu hiệu side effect có nghĩa nghiệp vụ.

## 9. Cô lập dữ liệu để kết quả quan sát đáng tin cậy

Các assertion tốt vẫn có thể báo sai khi fixture không độc lập. Với kiểm thử tích hợp, cần làm rõ:

| Rủi ro | Cách kiểm soát |
|---|---|
| Dữ liệu từ test khác làm tăng `count(*)` | Dùng `requestKey`, `sku`, `eventId` duy nhất; truy vấn theo khóa sở hữu |
| Chạy lại test đụng unique constraint | Seed mỗi lần bằng ID mới hoặc database/schema cô lập |
| Một test dọn sạch data của test song song | Dọn theo khóa riêng, không `TRUNCATE` bảng dùng chung khi parallel |
| Assertion trước khi transaction commit | Chờ request hoàn tất, quan sát từ transaction độc lập theo mục tiêu |
| `@Transactional` test rollback che giấu lỗi commit | Thiết kế test commit thật cho kịch bản persistence/after-commit |
| Consumer đọc message từ test trước | Consumer group/offset và correlation ID kiểm soát |
| Retry hoặc async làm test flaky | Chờ theo điều kiện, timeout hữu hạn, diagnostics có correlation ID |
| Dữ liệu phụ thuộc ngày giờ | Inject `Clock`, chọn timezone rõ ràng và kiểm tra expiry ở mốc cố định |
| H2 có SQL khác PostgreSQL | Dùng Testcontainers cùng loại database với production khi dialect/constraint/locking quan trọng |

Không nên lấy số lượng test PASS trên một máy làm bằng chứng đủ. Một test integration tốt cần tái lập trong CI: container image có phiên bản, migration được chạy, dependency ngoài phạm vi được kiểm soát, dữ liệu có ownership và mỗi thất bại chỉ ra được **hành vi nào không đạt**.

## 10. Truy vết từ yêu cầu đến assertion

Một bảng truy vết ngắn giúp phát hiện các yêu cầu chưa có bằng chứng:

| Mã yêu cầu | Tình huống | Điểm quan sát | Assertion tối thiểu |
|---|---|---|---|
| R-01: tạo đơn hợp lệ | SD-01 | API + PostgreSQL | `201`, row đơn đúng, tồn kho giảm chính xác |
| R-02: không tạo đơn thiếu hàng | SD-02 | API + PostgreSQL | `409`, 0 row mới, tồn kho không đổi |
| R-03: không tạo trùng khi retry | SD-04/SD-05 | API + PostgreSQL | Cùng `orderId` khi retry hợp lệ; key khác payload bị từ chối |
| R-04: giao dịch nguyên tử | SD-07 | PostgreSQL | Không commit một phần đơn/outbox khi xảy ra lỗi |
| R-05: bảo đảm ý định phát event | SD-01 | PostgreSQL outbox | Row event đã commit có `aggregate_id` và payload đúng |
| R-06: chuyển sự kiện thành công | SD-08 | Kafka consumer test | Đọc đúng event trong timeout có giới hạn |
| R-07: xử lý trùng an toàn | SD-09 | Payment database | Một payment effect cho cùng `eventId` |

**Tiêu chí hoàn tất kịch bản** không phải “có một test được viết” mà là: điều kiện đầu vào có thể dựng lại, hành động được chỉ rõ, expected value lấy từ yêu cầu và dữ liệu độc lập, điểm quan sát nằm trong ranh giới, có bằng chứng PASS/FAIL đáng tin cậy. Trường hợp không thể quan sát (chẳng hạn không có `eventId`) phải được ghi thành khoảng trống kiểm thử hoặc nhu cầu cải thiện observability.

## 11. Bài tập thực hành

**Đề bài:** Một service tiếp nhận `POST /payments` với `paymentKey`, `orderId` và `amount`. Sau khi xác minh đơn tồn tại qua HTTP Order API, service lưu payment trong PostgreSQL và phát `PaymentRequested`. Khi Order API trả `404` hoặc timeout, service không được tạo payment. Khi nhận lại cùng `paymentKey`, không tạo thêm payment thứ hai.

Hãy tự thiết kế ít nhất bốn tình huống cho: (a) đơn hợp lệ; (b) đơn không tồn tại; (c) timeout từ Order API; (d) gửi lại cùng key. Với mỗi tình huống, ghi `Given`, `When`, `Then(+)`, `Then(-)`, điểm quan sát và fixture cần tạo.

### Đáp án tham khảo

| Case | Given | When | Kết quả quan sát cần đạt |
|---|---|---|---|
| P-01 | Order stub trả `200` với đơn hợp lệ, chưa có payment key K | POST payment K | API trả kết quả thành công theo hợp đồng; 1 payment row đúng số tiền; outbox event gắn `paymentId` đã commit |
| P-02 | Order stub trả `404`, chưa có payment K | POST payment K | API trả mã lỗi nghiệp vụ đã thống nhất; không có payment row/outbox mới |
| P-03 | Order stub timeout ở giới hạn đã cấu hình | POST payment K | API trả lỗi/fallback phù hợp trong timeout hữu hạn; không lưu payment; retry giới hạn theo cấu hình |
| P-04 | Đã có payment của K và payload giống hệt | Gửi lại POST với K | Trả về cùng `paymentId`; tổng payment của K vẫn bằng 1; không có hiệu ứng tạo mới |

**Câu hỏi nâng cao:** Nếu payment được commit nhưng publisher chết trước khi gửi `PaymentRequested`, bạn sẽ đặt assertion ở đâu? Hãy tách hai mục tiêu: (1) có **outbox row đã commit** cùng payment (nguyên tử trong database) và (2) khi publisher hoạt động lại, **broker nhận event**. Một bài test chỉ gọi `KafkaTemplate.send()` rồi `verify()` mock không chứng minh được cả hai.

### Checklist tự đánh giá

- [ ] Có giá trị đầu vào và trạng thái Given cụ thể, không chỉ “hệ thống đã sẵn sàng”.
- [ ] Đã xác định các thành phần thật trong ranh giới tích hợp và phần được stub/mock.
- [ ] Then chứa kết quả nghiệp vụ quan sát được, cả điều phải có lẫn điều không được xảy ra.
- [ ] Assertion kiểm tra trạng thái sau commit khi yêu cầu nói về lưu bền vững.
- [ ] Với messaging/async, chỉ rõ mốc outbox, broker hay consumer và timeout tương ứng.
- [ ] Fixture, khóa định danh và dọn dữ liệu bảo đảm test độc lập, an toàn khi chạy CI.
- [ ] Các case thành công, sai dữ liệu, ranh giới, lỗi phụ thuộc và retry quan trọng đã được ánh xạ thành tình huống.
- [ ] Có bảng nối yêu cầu → tình huống → oracle → assertion để dễ bảo trì.

## 12. Tổng kết

Thiết kế một tình huống kiểm thử tích hợp là quá trình chuyển **yêu cầu tương tác** thành **một thí nghiệm có điều kiện ban đầu, hành động và kết quả đo được**. Hãy bắt đầu từ bất biến nghiệp vụ, dựng dữ liệu có kiểm soát, chọn đúng ranh giới và oracle, rồi quan sát cả đầu ra tức thời lẫn trạng thái bền vững và tác động bất đồng bộ. Khi tách rõ “đã gọi”, “đã commit”, “đã publish” và “đã xử lý”, bộ test sẽ phát hiện đúng loại lỗi giữa API, service, database, messaging và hệ thống bên ngoài, đồng thời ổn định hơn khi chạy trên CI.
