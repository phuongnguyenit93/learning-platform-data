# Thiết kế tình huống không có dữ liệu, dữ liệu trùng và dữ liệu biên

> **Chương:** Thiết kế tình huống  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Phạm vi:** Thiết kế integration test xác minh tương tác thực giữa API, service, database, messaging và phụ thuộc bên ngoài; sử dụng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để xây dựng bộ test ổn định trong CI.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **không có dữ liệu**, **dữ liệu không tồn tại**, **thiếu dữ liệu đầu vào** và **dữ liệu được tạo ra nhưng chưa xuất hiện vì xử lý bất đồng bộ**.
2. Thiết kế tình huống **dữ liệu trùng** theo mã nghiệp vụ, request retry, event replay và các thao tác đồng thời; xác định chính xác điều cần kiểm tra ở database và broker.
3. Áp dụng **phân tích giá trị biên** (*boundary value analysis*) cho input, trạng thái dữ liệu và điều kiện vận hành của hệ thống.
4. Chuyển yêu cầu thành bảng scenario có **Given–When–Then**, fixture, expected HTTP response và **postcondition** quan sát được.
5. Viết và ổn định test JUnit với Spring TestContext, Testcontainers, dữ liệu độc lập và cleanup phù hợp cho CI.

## 1. Vì sao ba nhóm tình huống này quan trọng trong integration test?

Một kiểm thử chỉ gửi request hợp lệ, nhận `201 Created` rồi kết thúc thường không phát hiện các lỗi ở điểm nối giữa các thành phần. Khi dữ liệu rỗng hoặc trùng, những ranh giới dễ gây lỗi nhất bắt đầu xuất hiện: controller biến đổi dữ liệu sai; service xử lý `null` không đúng; repository trả về danh sách rỗng; database từ chối `UNIQUE` hoặc `CHECK`; hai request cùng đọc trạng thái cũ; consumer nhận lại message và ghi trùng.

Ở **unit test**, ta có thể mock repository trả về `Optional.empty()` hoặc một exception. Ở **integration test**, cần chứng minh những gì thực sự xảy ra khi code chạy qua các lớp liên quan và phụ thuộc thật. Vì vậy, một scenario tốt thường có ba phần kết quả:

- **Giao diện:** HTTP status, error code, response body, message được publish hoặc không publish.
- **Trạng thái:** số bản ghi, giá trị còn lại, constraint được bảo toàn, transaction được commit/rollback đúng.
- **Tính ổn định khi lặp lại:** thực hiện lại request/event, chạy song song hoặc chạy nhiều lần vẫn bảo toàn quy tắc nghiệp vụ.

### Sơ đồ nơi cần đặt assertion

```mermaid
flowchart LR
    T[Test JUnit] --> A[HTTP API]
    A --> S[Application Service]
    S --> R[Repository]
    R --> DB[(PostgreSQL)]
    S --> P[Publisher]
    P --> K[(Kafka)]
    K --> C[Consumer]
    C --> B[(DB hệ thống nhận)]
    T -. Kiểm tra response .-> A
    T -. Kiểm tra state .-> DB
    T -. Kiểm tra eventual state .-> B
```

Chỉ kết luận hệ thống xử lý message đúng khi **consumer và kết quả phía nhận** thật sự nằm trong phạm vi được dựng. Kiểm tra event đã được publish vào Kafka không chứng minh bên nhận đã xử lý xong.

## 2. Ví dụ và hợp đồng nghiệp vụ dùng xuyên suốt

Giả sử một dịch vụ **Inventory Reservation** quản lý số lượng tồn kho và giữ hàng cho đơn. API giả định:

| API | Ý nghĩa |
|---|---|
| `POST /v1/reservations` | Giữ `quantity` đơn vị của `sku` cho `orderId`. |
| `GET /v1/reservations?orderId=...` | Trả về danh sách reservation của một đơn, `[]` nếu chưa có. |

Request mẫu:

```json
{
  "orderId": "ORD-1001",
  "sku": "SKU-42",
  "quantity": 2
}
```

**Quy ước nghiệp vụ trong bài** (cần xác nhận theo hợp đồng thật khi triển khai):

- `sku` phải tồn tại trong bảng `stock`; `quantity` là số nguyên dương.
- Chỉ tạo reservation khi tồn kho khả dụng **lớn hơn hoặc bằng** `quantity`.
- Tạo thành công lần đầu trả `201` với `{ "reservationId": "...", "status": "RESERVED" }`; tồn kho giảm đúng bằng `quantity`.
- Gửi lại **cùng `orderId` với cùng nội dung yêu cầu** trả `200` và **cùng `reservationId`**, không giảm tồn kho lần nữa (idempotency theo `orderId`).
- Dùng lại `orderId` nhưng đổi `sku` hoặc `quantity` trả `409` với `code=IDEMPOTENCY_CONFLICT`, không làm thay đổi trạng thái đã lưu.
- SKU không tồn tại trả `404` với `code=SKU_NOT_FOUND`; thiếu hàng trả `409` với `code=OUT_OF_STOCK`; số lượng `0` hoặc âm trả `400` với `code=INVALID_QUANTITY`.
- Truy vấn danh sách không có kết quả trả `200` kèm `[]`. Quy ước `404` cho **tài nguyên đơn lẻ không tồn tại** là một lựa chọn hợp lý khác và phải được phân biệt với danh sách rỗng.

Đây là **hợp đồng minh họa có chủ đích**, không phải tiêu chuẩn HTTP áp dụng cho mọi dự án. Khi thiết kế test cho ứng dụng đang có, phải lấy status, payload và quy tắc idempotency từ đặc tả được các nhóm thống nhất, không ép hệ thống khác làm theo các giá trị của bài ví dụ.

Một schema quan hệ rút gọn:

```sql
CREATE TABLE stock (
    sku VARCHAR(100) PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);

CREATE TABLE reservations (
    reservation_id VARCHAR(100) PRIMARY KEY,
    order_id VARCHAR(100) NOT NULL UNIQUE,
    sku VARCHAR(100) NOT NULL REFERENCES stock(sku),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    status VARCHAR(20) NOT NULL
);
```

Khóa `UNIQUE(order_id)` giúp ngăn tạo hai reservation cho cùng đơn; nhưng chỉ có constraint **không đủ** để xác định response idempotent hoặc chống bán vượt tồn kho khi hai đơn khác nhau đến đồng thời. Code xử lý phải phối hợp đúng giữa kiểm tra request, transaction, cập nhật kho có điều kiện và việc trả kết quả.

## 3. Thiết kế tình huống không có dữ liệu

### 3.1. Phải phân biệt ít nhất bốn trạng thái

| Trạng thái | Ví dụ | Rủi ro cần phát hiện | Phép kiểm tra |
|---|---|---|---|
| **Tập kết quả rỗng** | `GET` reservations theo `orderId` chưa từng đặt | Map `null` thay vì danh sách rỗng, trả sai HTTP status, lỗi mapping JSON | `200` và `[]` theo hợp đồng; DB có `0` bản ghi phù hợp |
| **Thực thể đích không tồn tại** | `POST` giữ hàng cho SKU không có trong `stock` | Service dereference `null`, tự tạo SKU, trả `500` không chủ đích | `404 SKU_NOT_FOUND`; không tạo reservation hoặc thay đổi stock |
| **Input thiếu/rỗng** | `quantity` vắng mặt, `sku` là `""` | Binding/validation cho giá trị mặc định không an toàn, SQL sai hoặc lỗi `500` | `400` với mã validation phù hợp; DB không đổi |
| **Chưa thấy kết quả vì bất đồng bộ** | Order phát event, consumer chưa commit reservation | Test kết luận sai `empty` là thất bại dù đang chờ xử lý | Poll có timeout; kết luận thất bại sau deadline đã định và thu thập log |

Một danh sách rỗng là **kết quả nghiệp vụ hợp lệ** ở nhiều API. Nó không đồng nghĩa với dữ liệu đầu vào không hợp lệ hay resource đơn lẻ bị thiếu. Việc phân loại trước giúp tránh viết assertion sai như “không có bản ghi nào luôn là `404`”.

### 3.2. Thiết kế Given–When–Then cho tập rỗng

```gherkin
Scenario: Chưa có reservation của một order
  Given Inventory DB không có reservation mang orderId "ORD-EMPTY-1"
  When client gọi GET /v1/reservations?orderId=ORD-EMPTY-1
  Then HTTP status là 200
  And response body là []
  And không có bản ghi reservation của order đó được tạo thêm
```

Điểm quan trọng là **Given phải được kiểm soát**: test phải tạo schema/data riêng hoặc xóa chính xác bản ghi cùng `orderId` trước khi gọi. Chọn một ID hiếm gặp rồi *giả định* không có dữ liệu không đủ chắc chắn cho CI dùng chung database.

### 3.3. Khi SKU không tồn tại

```gherkin
Scenario: Yêu cầu giữ hàng với SKU không tồn tại
  Given không có SKU "SKU-MISSING-1" trong bảng stock
  When client gửi POST /v1/reservations với orderId mới,
       sku="SKU-MISSING-1", quantity=1
  Then HTTP status là 404 và code là SKU_NOT_FOUND
  And không có reservation cho orderId đó
  And không có stock nào bị thêm hoặc thay đổi
```

Đừng chỉ kiểm tra `404`. Lỗi phổ biến là repository lưu reservation trước rồi mới phát hiện không có stock, khiến request báo lỗi nhưng database vẫn còn dữ liệu dở dang. **Negative test phải có postcondition về trạng thái**, đặc biệt nếu flow qua nhiều repository hoặc message publisher.

## 4. Thiết kế tình huống dữ liệu trùng

Từ “trùng” có nhiều nghĩa; mỗi kiểu đòi hỏi một giả thiết và cách xác nhận riêng.

| Kiểu trùng | Nguyên nhân | Kết quả mong đợi theo hợp đồng ví dụ | Bằng chứng |
|---|---|---|---|
| **Request retry giống hệt** | Client không nhận response, gửi lại cùng `orderId`, `sku`, `quantity` | Trả cùng reservation; không giữ thêm hàng | Hai response liên kết cùng `reservationId`; DB chỉ một hàng; tồn kho chỉ trừ một lần |
| **Trùng key, khác payload** | Cùng `orderId` nhưng thay `quantity`/`sku` | `409 IDEMPOTENCY_CONFLICT` | Record cũ không bị sửa, không thêm reservation |
| **Hai request đồng thời cùng key** | Hai worker/người dùng cùng gửi tại một thời điểm | Không có hai reservation; kết quả nhất quán theo hợp đồng | Đếm DB sau khi cả hai request hoàn tất; stock không giảm hai lần |
| **Hai đơn khác nhau cùng tranh tồn kho** | Cả hai thấy `available=1` trước khi ghi | Chỉ một đơn giữ được nếu mỗi đơn yêu cầu `1` | Một reservation; stock `0`, không âm; còn một request nhận lỗi phù hợp |
| **Message redelivery** | Kafka có thể gửi lại sau crash/rebalance/retry | Consumer không áp dụng hiệu ứng nghiệp vụ hai lần cho cùng `eventId` | Inbox/dedup store hoặc kết quả đích có đúng một hiệu ứng |
| **Trùng dữ liệu fixture** | Hai test dùng cùng SKU/order ID | Không được làm test flakey hoặc phụ thuộc thứ tự | ID/namespace riêng; cleanup lặp lại an toàn |

### 4.1. Idempotency không đơn thuần là `UNIQUE`

Với cùng `orderId`, ứng dụng phải quyết định xem request mới có tương đương request đã xử lý không. Một chiến lược có thể gồm:

1. Định danh lệnh bằng `orderId` hoặc `Idempotency-Key` có phạm vi rõ ràng.
2. Lưu fingerprint của các trường nghiệp vụ quan trọng (`sku`, `quantity`, tenant…) cùng kết quả đã xử lý.
3. Nếu gửi lại cùng key và cùng fingerprint, trả kết quả cũ mà không chạy lại side effect.
4. Nếu cùng key nhưng fingerprint khác, trả lỗi xung đột theo hợp đồng.
5. Dùng constraint hoặc lock/transaction để giải quyết race khi hai request cùng tạo mới.

**Thứ tự xử lý quyết định đúng sai:** kiểu “kiểm tra chưa có → trừ tồn kho → insert reservation” có thể gây trừ hai lần nếu không đồng bộ hai request. Có thể dùng cập nhật kho có điều kiện, ví dụ:

```sql
UPDATE stock
SET available = available - :quantity
WHERE sku = :sku AND available >= :quantity;
```

Ứng dụng chỉ tiến hành tạo reservation khi số hàng được cập nhật là `1`, và **toàn bộ cập nhật kho + reservation phải nằm trong transaction thích hợp** để lỗi insert có thể rollback thao tác trừ kho. Với request trùng, cần khóa/constraint và cách xử lý duplicate key nhất quán. SQL trên là một thành phần của giải pháp, không tự xử lý đầy đủ idempotency, transaction xuyên Kafka hay trả response chính xác.

### 4.2. Test đồng thời cần tạo race có chủ đích

Để kiểm tra trường hợp hai đơn khác nhau cùng mua đơn vị cuối cùng, không nên chỉ gọi hai request **tuần tự**. Test thực sự cần phát hai request gần đồng thời vào server chạy thật và dùng rào đồng bộ cho các client bắt đầu cùng lúc; sau đó kiểm tra:

- Cả hai request đã **kết thúc** và response tuân hợp đồng (ví dụ một `201`, một `409 OUT_OF_STOCK`).
- Database có đúng **một** reservation thành công.
- `stock.available = 0` và không xuất hiện giá trị âm.
- Không có lỗi `500` do vi phạm unique/lock bị rò ra thành lỗi nội bộ, trừ khi hợp đồng cố ý cho phép trường hợp đó.

Với bài test concurrency, có thể chạy `@SpringBootTest(webEnvironment = RANDOM_PORT)` và gửi HTTP thật bằng `HttpClient` hoặc `TestRestTemplate`; kiểm thử `MockMvc` tuần tự không tạo ra được điều kiện đua. Cần tránh làm test chính `@Transactional` nếu transaction rollback của bài test che giấu các commit/transaction do server xử lý.

### 4.3. Dữ liệu trùng trong messaging

Khi producer phát sự kiện `reservation.requested` với cùng `eventId` hai lần, consumer có thể nhận cả hai (đặc biệt với delivery at-least-once). Định nghĩa trước **idempotency key** của event và đảm bảo consumer lưu dấu đã xử lý một cách nguyên tử với cập nhật nghiệp vụ ở phạm vi transaction phù hợp.

```gherkin
Scenario: Consumer nhận trùng sự kiện giữ hàng
  Given có tồn kho cho SKU-42 và chưa có reservation của ORD-42
  When broker chuyển cùng eventId="EVT-42" hai lần đến consumer
  Then consumer đã hoàn tất xử lý hoặc xác nhận bỏ qua cả hai bản tin
  And có đúng một reservation của ORD-42
  And số tồn kho chỉ giảm một lần
```

Với integration test broker thật, hai lần publish hoặc replay phải thật sự đến consumer. Chỉ `await()` thấy một reservation ngay sau lần phát đầu tiên **không chứng minh** bản tin thứ hai đã được xử lý hoặc bỏ qua: hãy đợi bằng chứng cả hai message đã được tiêu thụ/ack (ví dụ instrumentation hoặc offset/group progress) trước khi chốt assertion cuối. Nếu cần chứng minh hành vi xuyên nhiều service, hãy chạy các service đó trong phạm vi test, không giả định producer hoặc consumer giả lập là dịch vụ thật.

## 5. Thiết kế dữ liệu biên (boundary value analysis)

**Giá trị biên** là những giá trị ngay sát điều kiện chấp nhận/từ chối hoặc điểm chuyển trạng thái. Integration test cần kiểm tra không chỉ validation ở controller mà cả việc service và DB thực hiện đúng quy tắc tại ranh giới.

### 5.1. Biên theo số lượng tồn kho

Với `available = 3`, `quantity` yêu cầu là số nguyên dương:

| `quantity` | Quan hệ với biên | Kỳ vọng | Trạng thái hậu kiểm |
|---:|---|---|---|
| `-1` | Dưới cận nhỏ nhất | `400 INVALID_QUANTITY` | Stock `3`, không có reservation |
| `0` | Ngay dưới cận hợp lệ `1` | `400 INVALID_QUANTITY` | Stock `3`, không có reservation |
| `1` | Cận nhỏ nhất hợp lệ | `201` | Stock `2`, đúng một reservation |
| `2` | Giá trị giữa miền hợp lệ | `201` | Stock `1`, đúng một reservation |
| `3` | **Bằng tồn kho** | `201` | Stock `0`, đúng một reservation |
| `4` | **Vượt tồn kho một đơn vị** | `409 OUT_OF_STOCK` | Stock `3`, không có reservation |

Mỗi dòng cần **fixture độc lập** bắt đầu từ tồn kho `3`. Nếu chạy `quantity=1` trước rồi chạy `quantity=3` trên cùng dữ liệu đã bị trừ, kết quả `3` sẽ trở thành lỗi hết hàng giả. Đây là vấn đề **cô lập fixture**, không phải lỗi của phép phân tích giá trị biên.

### 5.2. Biên ở schema và giao diện

Không phải mọi biên đều là số lượng. Các ví dụ cần xem xét tùy đặc tả thực:

| Đối tượng | Cận cần xác định | Scenario tích hợp đáng kiểm tra |
|---|---|---|
| Độ dài `orderId` | `minLength`, `maxLength` | Rỗng, 1 ký tự, đúng `max`, `max+1`; dữ liệu khi lưu không bị cắt âm thầm |
| `quantity` kiểu integer | Giá trị max được nghiệp vụ/DB cho phép | Không overflow khi parse/tính tổng; reject rõ ràng giá trị ngoài miền |
| `sku` với Unicode | Chuẩn hóa/collation và kiểu dữ liệu | Hai chuỗi trông giống nhau nhưng khác normalization có bị coi là trùng không? |
| Timestamp hết hiệu lực | Trước, đúng, sau thời điểm hết hạn | So sánh tại UTC/clock được kiểm soát, tránh phụ thuộc múi giờ CI |
| Pagination | `page=0`, `size=1`, `size=max`, `size=max+1` | Trả lỗi hoặc kết quả đúng theo hợp đồng; không lặp/bỏ sót record |
| Transaction/batch | 0, 1, tối đa `N`, `N+1` message/record | Xử lý đủ, rollback hợp lý; không ghi dở khi vượt giới hạn |
| Topic/message payload | Thiếu field, field `null`, kích thước tối đa | Deserialize/validate đúng; bản tin lỗi được xử lý theo chính sách đã định |

**Kỹ thuật ba điểm:** Với một biên `B`, xét `B-1`, `B`, `B+1`; bổ sung giá trị bình thường để kiểm tra đường đi chính. Với miền có **hai cận**, thực hiện tương tự quanh cả hai. Với timestamp, dùng đơn vị chính xác của hợp đồng (mili giây hoặc nano giây) thay vì tự giả định “trước/sau 1 giây” luôn là sát biên.

### 5.3. Biên transaction và chuyển trạng thái

Ranh giới không chỉ nằm ở payload. Ví dụ: sau khi service trừ stock nhưng **trước khi ghi reservation**, một exception xảy ra. Kết quả mong đợi thường là rollback cả hai thao tác. Nếu ứng dụng publish event trước khi commit, một consumer khác có thể nhận message dù transaction database đã rollback. Đặt scenario ngay tại **điểm chuyển trạng thái** này để kiểm tra chiến lược outbox/compensation nếu hệ thống có dùng.

## 6. Từ yêu cầu đến ma trận scenario có thể thực thi

Mỗi case nên có **ID**, fixture độc lập, hành động, expected response và bằng chứng từ state. Ma trận tối thiểu cho hợp đồng giữ hàng:

| ID | Given (fixture) | When | Then (giao diện) | Then (dữ liệu) |
|---|---|---|---|---|
| `EMPTY-01` | Không có reservation của `ORD-A` | `GET ...?orderId=ORD-A` | `200 []` | Vẫn `0` reservation |
| `EMPTY-02` | Không có SKU-X | `POST` quantity `1` | `404 SKU_NOT_FOUND` | Không ghi reservation/stock |
| `EMPTY-03` | SKU-X tồn tại, request thiếu `quantity` | `POST` payload thiếu field | `400` code validation | Stock không đổi |
| `DUP-01` | Stock `3`, chưa có đơn A | Gửi đơn A `quantity=2` hai lần | `201` rồi `200`, cùng ID | Một reservation; stock `1` |
| `DUP-02` | Đơn A đã giữ `2` | Gửi lại A nhưng `quantity=1` | `409 IDEMPOTENCY_CONFLICT` | Giữ nguyên reservation và stock |
| `DUP-03` | Stock `1`, chưa có đơn A/B | Gửi A và B đồng thời, mỗi đơn `1` | Một thành công, một hết hàng | Một reservation; stock `0` |
| `BOUND-01` | Stock `3` | Gửi quantity `0` | `400 INVALID_QUANTITY` | Stock `3`, `0` reservation |
| `BOUND-02` | Stock `3` | Gửi quantity `3` | `201` | Stock `0`, một reservation |
| `BOUND-03` | Stock `3` | Gửi quantity `4` | `409 OUT_OF_STOCK` | Stock `3`, `0` reservation |
| `EVENT-01` | Stock đủ, chưa có reservation | Replay cùng event ID hai lần | Theo hợp đồng sự kiện | Chỉ một side effect sau hai lần tiêu thụ |

Không cần kiểm thử tổ hợp của **mọi** cột và **mọi** giá trị (sẽ tạo số lượng test rất lớn). Chọn case theo các quy tắc dễ hỏng: validation, unique, race, transaction, mapping và thông điệp. Dùng parameterized test cho nhiều giá trị giống một kiểu kết quả; tách test khi mỗi trường hợp cần fixture hoặc luồng xử lý khác.

## 7. Thực hành JUnit + Spring TestContext + Testcontainers

Đoạn mã dưới đây là **mẫu minh họa cho Spring Boot** có sẵn controller/service/repository, endpoint và schema ở mục 2; không phải project tự chạy nếu thiếu ứng dụng, migration và dependency. Giả định migration tạo hai bảng `stock` và `reservations`, `ObjectMapper` được Spring Boot cấu hình, test có các dependency JUnit Jupiter, Spring Boot Test, Spring JDBC và Testcontainers PostgreSQL. Mục đích là kiểm tra **HTTP → service → DB thật** với fixture rõ ràng.

```java
import java.util.UUID;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.test.web.servlet.MvcResult;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
class InventoryEdgeCasesIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry props) {
        props.add("spring.datasource.url", postgres::getJdbcUrl);
        props.add("spring.datasource.username", postgres::getUsername);
        props.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper json;

    // JUnit mặc định tạo instance mới cho mỗi test method.
    private final String id = UUID.randomUUID().toString();
    private final String sku = "SKU-IT-" + id;
    private final String orderId = "ORD-IT-" + id;

    @BeforeEach
    void seedStock() {
        jdbc.update("insert into stock(sku, available) values (?, ?)", sku, 3);
    }

    @AfterEach
    void cleanup() {
        jdbc.update("delete from reservations where order_id = ?", orderId);
        jdbc.update("delete from stock where sku = ?", sku);
    }

    private ResultActions reserve(int quantity) throws Exception {
        return mvc.perform(post("/v1/reservations")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"orderId":"%s","sku":"%s","quantity":%d}
                    """.formatted(orderId, sku, quantity)));
    }

    private int stockAvailable() {
        return jdbc.queryForObject(
                "select available from stock where sku = ?", Integer.class, sku);
    }

    private int reservationCount() {
        return jdbc.queryForObject("""
                select count(*) from reservations where order_id = ?
                """, Integer.class, orderId);
    }

    @Test
    void emptyCollectionIs200AndEmptyArray() throws Exception {
        mvc.perform(get("/v1/reservations").param("orderId", orderId))
           .andExpect(status().isOk())
           .andExpect(content().json("[]"));
        assertEquals(0, reservationCount());
    }

    @Test
    void unknownSkuDoesNotCreateReservation() throws Exception {
        jdbc.update("delete from stock where sku = ?", sku);
        reserve(1).andExpect(status().isNotFound())
                  .andExpect(jsonPath("$.code").value("SKU_NOT_FOUND"));
        assertEquals(0, reservationCount());
    }

    @ParameterizedTest
    @ValueSource(ints = {-1, 0})
    void nonPositiveQuantityRejectedWithoutSideEffects(int quantity)
            throws Exception {
        reserve(quantity).andExpect(status().isBadRequest())
                         .andExpect(jsonPath("$.code")
                                 .value("INVALID_QUANTITY"));
        assertEquals(3, stockAvailable());
        assertEquals(0, reservationCount());
    }

    @Test
    void exactStockBoundarySucceeds() throws Exception {
        reserve(3).andExpect(status().isCreated())
                  .andExpect(jsonPath("$.status").value("RESERVED"));
        assertEquals(0, stockAvailable());
        assertEquals(1, reservationCount());
    }

    @Test
    void justOverStockBoundaryFailsWithoutSideEffects() throws Exception {
        reserve(4).andExpect(status().isConflict())
                  .andExpect(jsonPath("$.code").value("OUT_OF_STOCK"));
        assertEquals(3, stockAvailable());
        assertEquals(0, reservationCount());
    }

    @Test
    void identicalRetryReusesReservationAndStock() throws Exception {
        MvcResult first = reserve(2)
                .andExpect(status().isCreated()).andReturn();
        String firstReservationId = json.readTree(
                first.getResponse().getContentAsString())
                .path("reservationId").asText();
        assertFalse(firstReservationId.isBlank());

        reserve(2).andExpect(status().isOk())
                  .andExpect(jsonPath("$.reservationId")
                          .value(firstReservationId));
        assertEquals(1, reservationCount());
        assertEquals(1, stockAvailable());
    }

    @Test
    void sameOrderIdWithDifferentQuantityIsConflict() throws Exception {
        reserve(2).andExpect(status().isCreated());
        reserve(1).andExpect(status().isConflict())
                  .andExpect(jsonPath("$.code")
                          .value("IDEMPOTENCY_CONFLICT"));
        assertEquals(1, reservationCount());
        assertEquals(1, stockAvailable());
    }
}
```

### Đọc đúng mức độ chứng minh của ví dụ

- Test dùng **PostgreSQL thật** qua Testcontainers; `@SpringBootTest` nạp Spring context và `MockMvc` đi qua servlet layer, service và repository. Đây là **integration test các thành phần trong một ứng dụng**; `MockMvc` không mở HTTP port trên mạng.
- `@DynamicPropertySource` trỏ datasource vào container, tránh dùng nhầm DB của developer/CI. Migration/schema phải được ứng dụng nạp thành công.
- Mỗi test có `sku` và `orderId` riêng; `@BeforeEach` tạo stock đúng số lượng ban đầu. Test `unknownSku` cố ý xóa record fixture để đặt trạng thái SKU vắng mặt.
- `@AfterEach` chỉ xóa dữ liệu được tạo bởi test, theo thứ tự reservation rồi stock do có foreign key. Với schema thực có thêm bảng liên quan, phải mở rộng cleanup hoặc dùng schema/database cô lập.
- Không gắn `@Transactional` trên test vì mục tiêu ở đây gồm xác nhận **trạng thái lưu thực** sau request; rollback của test có thể che lỗi commit hoặc không dọn được hiệu ứng ở tiến trình/consumer khác. Phân biệt rõ transaction của ứng dụng với transaction quản lý bởi Spring TestContext.
- Các kết quả `200`, `201`, `400`, `404`, `409` ở đây dựa trên **hợp đồng giả định**, cần điều chỉnh theo API thật.

### Nâng cao: test input thiếu `quantity`

Trường `quantity` nếu khai báo là Java primitive `int` có thể bị deserializer gán giá trị mặc định `0` khi field vắng mặt tùy cấu hình, khiến code không phân biệt **thiếu field** với **người dùng gửi 0**. Nếu nghiệp vụ cần phân biệt, dùng kiểu có thể `null` trong DTO và validation phù hợp (ví dụ `Integer` cùng `@NotNull`, `@Min(1)`), rồi test cả hai payload:

```json
{"orderId":"ORD-X","sku":"SKU-X"}
```

```json
{"orderId":"ORD-X","sku":"SKU-X","quantity":0}
```

Hai input có thể cùng trả `400` nhưng cần có mã lỗi phù hợp với hợp đồng, đồng thời **không được ghi reservation hay trừ tồn kho**. Kiểm tra qua controller + binding + service thật giúp phát hiện lỗi mà mock service đơn lẻ không thể hiện được.

## 8. Kiểm thử biên ở messaging và database

### 8.1. Bộ test phía publisher/consumer

Nếu nghiệp vụ dùng Kafka, hãy phân loại ranh giới cần kiểm tra:

| Tình huống | Producer test với Kafka thật | Consumer integration test với Kafka thật |
|---|---|---|
| Không có bản ghi để publish | Không phát sự kiện ngoài ý muốn | Không nhận gì khi topic trống; startup không tạo side effect |
| Event thiếu field bắt buộc | Bị từ chối trước publish hoặc có thông báo lỗi rõ | Reject/chuyển DLQ/không commit theo chính sách đã định; không ghi dữ liệu sai |
| Cùng event ID hai lần | Kiểm tra semantics publish khi retry | Chứng minh xử lý idempotent sau **cả hai** event |
| Payload tại kích thước giới hạn | Serialize/headers đúng, xử lý lỗi giới hạn broker | Deserialize/validation đúng và xử lý lỗi phù hợp |
| Event đến sai thứ tự | Có trace và key cần thiết để quan sát ordering | Xử lý version/sequence hoặc từ chối hợp lệ theo nghiệp vụ |

Không phải ứng dụng nào cũng phải xử lý toàn bộ trường hợp theo một cách giống nhau. Với message lỗi, việc retry/DLQ/commit offset là quyết định kiến trúc phải được viết thành expected behavior **trước** khi test. Test cần quan sát được bằng chứng hai message đã được nhận, hoặc thời hạn cuối cùng và trạng thái thất bại được ghi rõ.

### 8.2. Database constraint là lớp bảo vệ cuối

Trong flow đồng thời, kiểm tra hợp lệ ở service là cần thiết nhưng chưa đủ: `UNIQUE(order_id)` ngăn duplicate, `CHECK(available >= 0)` ngăn tồn kho âm, `CHECK(quantity > 0)` ngăn dữ liệu sai lọt vào DB. Integration test nên chứng minh **lỗi ràng buộc không làm lộ trạng thái dở dang** và được ánh xạ thành response nghiệp vụ đúng. Không dùng việc bắt chung mọi database exception rồi trả `409` vì lỗi kết nối DB hoặc lỗi migration không có cùng ý nghĩa với duplicate business key.

Nếu muốn test isolation thực khi hai transaction cùng sửa tồn kho, sử dụng request chạy qua web server hoặc nhiều thread/connection thật, thêm quan sát cuối ở database. Chạy một thread trên mock repository hoặc chỉ assert gọi `save()` không thể chứng minh tránh lost update/oversell.

## 9. Fixture, transaction và cách chống flaky trong CI

### 9.1. Chuẩn bị state có thể tái tạo

Một fixture tốt ghi được những điều kiện cần, ví dụ: `stock.available = 3`, **không có** reservation với `orderId` đã chọn, các event cũ của test khác không thể làm thay đổi stock. Sử dụng ID duy nhất theo test/run, test data factory hoặc SQL setup rõ ràng; tránh phụ thuộc seed/staging có sẵn.

Với database dùng chung container, unique ID giúp giảm va chạm nhưng **không thay thế** cô lập transaction, schema hoặc việc cleanup. Đặc biệt khi chạy song song, cùng một topic/consumer group hoặc cùng một SKU cố định vẫn có thể làm kết quả thay đổi dù order ID khác nhau.

### 9.2. Rollback không xóa side effect xuyên tiến trình

`@Transactional` ở method JUnit có thể rollback một số thao tác của test trên cùng transaction do Spring TestContext quản lý; nó không tự rollback request tới HTTP server chạy riêng, consumer Kafka đã commit hoặc database của service khác. Nếu ứng dụng tạo event **trước khi** transaction dữ liệu hoàn thành, cleanup database cũng không thể thu hồi message đã publish. Test phải thiết kế cleanup/isolation cho từng phụ thuộc nằm trong phạm vi kiểm thử.

### 9.3. Chờ bất đồng bộ dựa trên điều kiện

Với scenario chạy qua Kafka hoặc queue, xác định điều kiện cuối và thời hạn hợp lý:

```java
await().atMost(Duration.ofSeconds(15))
       .pollInterval(Duration.ofMillis(200))
       .untilAsserted(() -> assertEquals(1, reservationCount()));
```

Đây là mẫu dùng **Awaitility** khi `reservationCount()` thực sự đọc trạng thái consumer ghi trong môi trường test. Đừng dùng `Thread.sleep(5000)` thay cho điều kiện hội tụ. Tuy nhiên, một lần assert đếm `1` chưa đủ để kết luận **không có side effect trùng trong tương lai**: với test replay cần chờ cả hai thông điệp xử lý xong rồi mới kiểm tra cuối. Nếu timeout, lưu lại correlation ID, event ID, topic/offset và tình trạng consumer để chẩn đoán.

### 9.4. Tránh test theo thứ tự ngẫu nhiên

Những dấu hiệu test có khả năng flaky:

- Một test chỉ xanh nếu test tạo dữ liệu trước đó đã chạy.
- Đổi thứ tự thực thi thì test `empty` bỗng có kết quả.
- Chạy song song khiến stock giảm bất thường do dùng chung SKU.
- Test duplicate xanh khi chạy riêng nhưng đỏ vì consumer cũ chưa hoàn tất.
- CI thỉnh thoảng timeout do dùng `sleep` cố định hoặc database/network chung quá tải.

Giải pháp là fixture cô lập, cleanup có thể chạy lại, polling theo điều kiện và deadline rõ ràng. Nếu hệ thống yêu cầu chạy trên môi trường dùng chung, nên dùng namespace/tenant/test-run riêng hoặc cấp phát tài nguyên tách biệt; không chọn tăng timeout làm cách che mọi nguyên nhân.

## 10. Quy trình thiết kế một scenario có chất lượng

Áp dụng sáu câu hỏi sau cho mỗi tình huống trước khi viết mã:

1. **Điều kiện nào đang ở biên?** Dữ liệu rỗng, duplicate business key, at-least-once event hay cận số lượng?
2. **Giới hạn SUT là gì?** Chỉ HTTP→service→DB, hay cả Kafka consumer và một service khác?
3. **Fixture ban đầu nào là bắt buộc?** Bao nhiêu dòng stock, reservation, event/inbox, trạng thái khác cần vắng mặt?
4. **Điểm kích hoạt ra sao?** Một request, gửi lại tuần tự, hai request đồng thời hay replay hai message?
5. **Điều gì chứng minh thành công/thất bại?** HTTP/event, record count, stock, transaction, trạng thái bên nhận, không có side effect?
6. **Chạy lại có độc lập không?** Dữ liệu duy nhất, cleanup hoặc reset, offset/topic và timeout có được kiểm soát?

Đặt tên test theo **quy tắc nghiệp vụ và kết quả**, ví dụ `identicalRetryDoesNotReduceStockTwice`, `missingSkuDoesNotPersistReservation`, `exactAvailableQuantityIsAccepted`, `concurrentLastUnitIsNotOversold`. Tên nói lên mục đích hơn các tên chung như `testEdgeCase1` hoặc `testValidation`.

## 11. Bài tập tự thực hành

**Bối cảnh:** Service `Wallet` quản lý số dư, nhận lệnh `POST /transfers` với `transferId`, tài khoản nguồn/đích và số tiền đơn vị nhỏ nhất là số nguyên (ví dụ đồng). Hợp đồng quy định số tiền phải từ `1` đến `10_000_000`; chuyển lần đầu thành công ghi hai ledger entries; cùng `transferId` và payload gửi lại là idempotent; thiếu tài khoản đích phải trả lỗi; service publish `transfer.completed` qua Kafka.

Hãy tự thiết kế **ít nhất bảy** scenario, bao phủ ba nhóm:

- **Không có dữ liệu:** tài khoản đích không tồn tại; truy vấn lịch sử chuyển tiền của tài khoản mới không có giao dịch.
- **Dữ liệu trùng:** gửi lại đúng một lệnh; dùng lại `transferId` với số tiền khác; nhận trùng `transfer.completed` ở consumer.
- **Dữ liệu biên:** `amount=0`, `1`, `10_000_000`, `10_000_001`; số dư bằng đúng số tiền cần chuyển; hai lệnh khác nhau đồng thời tranh số dư cuối cùng.

Với mỗi scenario, ghi `Given`, `When`, response/event và ít nhất một assertion về **ledger, balance hoặc dedup store**; xác định rõ điều kiện nào kiểm tra bằng unit test, component integration test và bài nào đòi hỏi system integration test.

**Gợi ý đánh giá:** Với chuyển khoản thành công, không chỉ kiểm tra status `201` mà phải đảm bảo **tổng tiền được bảo toàn** giữa hai tài khoản và có đúng số ledger entries theo hợp đồng. Với duplicate, không được trừ tiền lần hai. Với thiếu tài khoản, không để phát sinh ledger một phía hoặc event hoàn tất sai. Với hai lệnh đồng thời, không cho phép số dư âm hoặc ghi một phần giao dịch.

## 12. Checklist trước khi đưa test vào CI

- [ ] Scenario phân biệt rõ **danh sách rỗng**, **thực thể không tồn tại**, **input vắng mặt** và **bất đồng bộ chưa hội tụ**.
- [ ] Có case retry cùng payload, same key/different payload, duplicate event và race nếu nghiệp vụ có rủi ro tương ứng.
- [ ] Biên dưới, biên trên và giá trị ngay sát biên được kiểm tra với **fixture độc lập**.
- [ ] Negative test kiểm tra **database/broker không có side effect ngoài ý muốn**, không dừng ở HTTP status.
- [ ] Constraint, lock và transaction được quan sát qua database thật khi cần chứng minh tính nhất quán.
- [ ] Hợp đồng status/error/idempotency đã được xác định trước; không hardcode giả định trái API thật.
- [ ] Fixture, ID, namespace và cleanup đủ độc lập khi CI chạy song song.
- [ ] Với Kafka/queue, đợi bằng chứng message đã được xử lý trước khi kết luận về duplicate.
- [ ] Timeout/polling rõ ràng; có log hoặc correlation ID để điều tra khi thất bại.
- [ ] Test được đặt ở đúng phạm vi SUT; chỉ tuyên bố kiểm thử xuyên hệ thống khi các hệ thống tham gia thật sự chạy.

**Ghi nhớ:** Một scenario integration test đáng tin cậy phải trả lời được cả ba câu hỏi: **“Phản hồi có đúng không?”, “Trạng thái thật đã đúng chưa?” và “Khi chạy lại hoặc chạy đồng thời, bất biến nghiệp vụ có còn được bảo toàn không?”** Ba nhóm tình huống không có dữ liệu, dữ liệu trùng và dữ liệu biên là cách thực tế để tìm ra các lỗi chỉ xuất hiện tại ranh giới giữa API, service, database và messaging.
