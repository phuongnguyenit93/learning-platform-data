# Chọn thứ tự triển khai khi nhiều thành phần thay đổi cùng lúc

## 1. Bài toán: nhiều thay đổi, một luồng tích hợp

Khi thay đổi một method độc lập, nhóm phát triển thường có thể sửa mã, chạy unit test và phát hành một lần. Nhưng khi cùng một yêu cầu nghiệp vụ làm thay đổi **API, service, database, message broker và dịch vụ bên ngoài**, thứ tự thực hiện trở thành một quyết định kỹ thuật quan trọng. Một thay đổi đúng ở từng repository vẫn có thể làm hệ thống hỏng khi phiên bản cũ và mới chạy chung.

Trong module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, ta học thiết kế kiểm thử tích hợp nhằm xác minh tương tác thực giữa API, service, database, messaging và phụ thuộc bên ngoài. Bài này tập trung vào **chiến lược tích hợp**: sắp xếp công việc, triển khai và kiểm chứng ra sao khi nhiều hợp đồng thay đổi đồng thời; sử dụng **JUnit 5**, **Spring TestContext**, **Testcontainers**, fixture, transaction và cô lập dữ liệu để tạo tín hiệu kiểm thử đáng tin trong CI.

Sau bài học, bạn có thể:

- Lập bản đồ thành phần và xác định chiều phụ thuộc giữa các thay đổi.
- Phân biệt **thứ tự viết mã**, **thứ tự chạy test** và **thứ tự phát hành**.
- Chọn thứ tự theo rủi ro hợp đồng, tính tương thích, khả năng đảo ngược và độ khó quan sát.
- Dùng cách tiếp cận **expand → migrate → contract**, **consumer sẵn sàng trước producer**, hoặc **version song song** tùy ranh giới.
- Thiết kế kiểm thử kết hợp phiên bản cũ/mới trước khi thay đổi một hệ thống đang phục vụ người dùng.
- Dừng triển khai theo tín hiệu thực tế và biết đường quay lui khi một bước thất bại.

Ý chính: **“Hoàn thành các component theo thứ tự nào?” và “Đưa các phiên bản vào môi trường chạy theo thứ tự nào?” là hai câu hỏi khác nhau.** Câu trả lời đúng phải được xác nhận bằng kiểm thử các trạng thái trung gian, không chỉ bằng một bài end-to-end chạy sau khi mọi thứ đã nâng cấp.

## 2. Tình huống xuyên suốt: thêm chính sách giữ hàng nhanh

Giả sử hệ thống bán hàng có luồng hiện tại:

```mermaid
flowchart LR
    C[Client] -->|POST /orders| API[Order API]
    API --> S[Order Service]
    S --> DB[(PostgreSQL: orders + outbox)]
    DB --> PUB[Outbox Publisher]
    PUB -->|order.created| K[(Kafka)]
    K --> CON[Reservation Consumer]
    CON -->|POST /reservations| INV[Inventory API]
```

Yêu cầu mới: một đơn hàng có thể chọn `reservationMode = EXPRESS` để ưu tiên giữ tồn kho; nếu không gửi trường này thì hành vi cũ `STANDARD` vẫn hoạt động.

Các phần phải thay đổi cùng lúc:

| Thành phần | Hành vi hiện tại | Hành vi mong muốn | Rủi ro khi lệch phiên bản |
| --- | --- | --- | --- |
| Client / Order API | Body có `sku`, `quantity` | Thêm `reservationMode` tùy chọn | Client cũ thiếu field; API cũ có thể từ chối field lạ |
| Order Service | Tạo đơn và outbox | Chuẩn hóa, kiểm tra và lưu mode | Giá trị mới bị mất giữa tầng API và database |
| PostgreSQL | Bảng `orders` chưa có mode | Bổ sung cột `reservation_mode` | Code mới đọc/ghi cột chưa tồn tại |
| Outbox / Kafka | Event `order.created` phiên bản 1 | Event có mode để consumer biết đường xử lý | Consumer cũ parse sai payload hoặc bỏ qua field quan trọng |
| Reservation Consumer | Không cần mode | Truyền mode sang Inventory | Consumer mới xử lý sai event cũ chưa có mode |
| Inventory API | Chỉ xử lý giữ hàng chuẩn | Chấp nhận mode mới trên request | Client mới gọi server cũ gây lỗi 400/422 |

Một cách làm dễ thất bại là merge tất cả code mới, thử từng service bằng mock rồi triển khai producer đầu tiên. Producer gửi event mới trong khi consumer chưa đọc được; hoặc application mới khởi động trước migration nên truy vấn database thất bại. Ngay cả khi tất cả service cuối cùng đều hoạt động với nhau, khoảng thời gian **phiên bản cũ và mới cùng tồn tại** đã có thể gây mất đơn.

Hãy coi mọi sự kết hợp phiên bản tồn tại trong lúc rollout là một trạng thái thực tế cần kiểm chứng.

## 3. Phân biệt ba loại thứ tự

| Loại thứ tự | Câu hỏi cần trả lời | Ví dụ với `reservationMode` |
| --- | --- | --- |
| **Phát triển** | Viết hợp đồng, mã và fixture ở đâu trước để phát hiện sai giả định sớm? | Chốt JSON/event contract, viết test tương thích, sửa persistence/consumer rồi producer |
| **Kiểm thử** | Bắt đầu từ ranh giới nào để cô lập lỗi, khi nào mới chạy toàn luồng? | DB migration → API↔DB → event producer/consumer → HTTP adapter → toàn luồng |
| **Triển khai** | Version nào phải sẵn sàng trước để trong quá trình rollout không làm hỏng traffic cũ? | Mở rộng DB → Inventory hỗ trợ mode → consumer đọc được cũ/mới → producer phát field mới |

**Thứ tự phát triển không bắt buộc trùng thứ tự triển khai.** Hai nhóm có thể lập trình song song dựa trên hợp đồng đã chốt, nhưng khi rollout phải tuân thủ tính tương thích. Ngược lại, một bộ integration test có thể chạy nhiều ranh giới trước khi có phiên bản nào được phát hành.

Chú ý phân biệt **thứ tự runtime** và **thứ tự rollout**. Trong một request, API gọi service trước database; nhưng khi triển khai, schema mở rộng phải có trước lúc service mới đọc cột đó.

## 4. Lập bản đồ thay đổi và quan hệ phụ thuộc

Trước khi giao nhiệm vụ cho từng nhóm, lập một bảng gồm bốn thuộc tính:

1. **Hợp đồng thay đổi:** request/response HTTP, cột SQL, event schema, retry, transaction.
2. **Bên cung cấp và bên sử dụng:** ai tạo dữ liệu, ai đọc dữ liệu, phiên bản nào đang chạy.
3. **Tương thích:** phiên bản cũ có đọc được dữ liệu mới không? Phiên bản mới có đọc được dữ liệu cũ không?
4. **Khả năng đảo ngược:** có thể quay về binary cũ mà vẫn đọc được dữ liệu đã tạo bởi binary mới không?

Ví dụ bảng phụ thuộc:

| Thay đổi | Điều kiện tiên quyết để **bật hành vi mới** | Dấu hiệu đã sẵn sàng |
| --- | --- | --- |
| DB thêm cột | Migration mở rộng chạy thành công | Cột tồn tại; code cũ vẫn đọc/ghi như trước |
| API nhận field tùy chọn | Service xử lý default rõ ràng | Request cũ và mới đều được chấp nhận |
| Service ghi mode | DB đã có cột; event contract rõ ràng | Giá trị được lưu, outbox ghi đúng transaction |
| Consumer đọc mode | Có quy tắc default cho event cũ; HTTP adapter mới có thể xử lý | Consumer chạy được với event v1 và v2 |
| Inventory nhận mode | Hợp đồng HTTP thống nhất với bên sở hữu Inventory | Stub/contract test và môi trường tích hợp cùng đạt |
| Producer phát EXPRESS | Tất cả consumer liên quan và Inventory đã sẵn sàng | Ma trận phiên bản cùng kiểm thử thành công |

Biểu diễn quan hệ **A phải sẵn sàng trước khi bật B** thành một đồ thị. Không nhất thiết phải triển khai tuần tự toàn bộ thành phần; chỉ cần tuần tự những bước có quan hệ phụ thuộc bắt buộc.

```mermaid
flowchart TD
    DB[DB schema mở rộng] --> WR[Service ghi mode mới]
    HTTP[Inventory hỗ trợ mode] --> CS[Consumer có thể gửi mode]
    CS --> ON[Bật phát EXPRESS]
    WR --> ON
    TEST[Compatibility tests PASS] --> ON
    ON --> CL[Đo lường, backfill, thu hồi tương thích cũ]
```

Nếu đồ thị có vòng phụ thuộc, chẳng hạn producer mới cần consumer mới và consumer mới chỉ chạy được khi nhận event mới, cần **phá vòng bằng khả năng đọc cả hai phiên bản, một adapter trung gian hoặc channel/version song song**. Không giải quyết vòng phụ thuộc bằng cách hy vọng các service được deploy “cùng một lúc”: trong hệ phân tán vẫn có rolling restart, cache, consumer lag và request đang xử lý dở.

## 5. Quy tắc ưu tiên: rủi ro cao cần được kiểm chứng sớm

Không có một thứ tự cứng cho mọi hệ thống. Khi nhiều nhánh thay đổi, hãy ưu tiên **thiết kế và kiểm chứng sớm** những điểm có rủi ro lớn, dù thứ tự rollout cuối cùng có thể đặt chúng về sau.

Một bảng chấm điểm đơn giản:

| Yếu tố | Câu hỏi | Điểm 1 | Điểm 3 | Điểm 5 |
| --- | --- | --- | --- | --- |
| Ảnh hưởng | Nếu sai, tác động lan rộng đến đâu? | Một nhánh ít dùng | Một luồng nghiệp vụ | Mất tiền, đơn, dữ liệu hàng loạt |
| Độ bất định | Hợp đồng/giả định đã được chứng minh chưa? | Có contract test | Có tài liệu nhưng chưa thử | Hành vi provider chưa biết |
| Khó khôi phục | Nếu rollout lỗi, quay lui có dễ không? | Tắt flag, rollback binary | Cần phối hợp hai bên | Có migration phá dữ liệu hoặc side effect |
| Khó quan sát | Có phát hiện sai kịp thời không? | Metric/trace rõ | Có log nhưng nối thủ công | Lỗi âm thầm, phát hiện muộn |

Có thể dùng **tổng điểm** để xếp hạng thử nghiệm ban đầu; không xem đó là công thức định lượng khách quan. Với cùng tổng điểm, ưu tiên xử lý trước thay đổi **không thể đảo ngược** hoặc vi phạm bất biến nghiệp vụ. Thời lượng thực hiện, ràng buộc nguồn lực và cơ hội chạy song song cũng cần được cân nhắc.

Áp dụng cho ví dụ:

- **Migration và ràng buộc dữ liệu:** kiểm chứng sớm vì đổi schema sai sẽ làm cả luồng dừng, rollback khó nếu đã ghi dữ liệu mới.
- **Event compatibility:** kiểm chứng sớm vì phát message lỗi có thể nằm trong Kafka lâu và tiếp tục được xử lý khi consumer restart.
- **HTTP contract của Inventory:** kiểm chứng sớm vì có thể phụ thuộc lịch deploy của đội khác.
- **UI/API field binding:** thường dễ sửa hơn nhưng cần regression để đảm bảo client cũ vẫn dùng được.

Thứ tự ưu tiên **phát hiện rủi ro** vì thế có thể là: compatibility contract → database migration → consumer/HTTP adapter → producer/API → full flow, ngay cả khi nhiều nhánh code được phát triển đồng thời.

## 6. Chiến lược tương thích cho từng ranh giới

### 6.1. Database: expand → migrate → contract

Khi thêm `reservation_mode`, không nên sửa cột bắt buộc hoặc xóa cột cũ trong cùng lần phát hành app.

**Pha mở rộng (expand):** áp dụng migration bổ sung cột, cho phép code cũ vẫn hoạt động.

```sql
-- Ví dụ PostgreSQL: migration tương thích với code cũ.
ALTER TABLE orders
    ADD COLUMN reservation_mode VARCHAR(16);
```

**Pha chuyển đổi (migrate):** service mới hiểu `NULL` là `STANDARD`, bắt đầu ghi giá trị mode cho đơn mới. Backfill dữ liệu cũ có kiểm soát:

```sql
-- Ví dụ minh họa; DB lớn cần chia lô, đo lock/IO và khả năng retry.
UPDATE orders
SET reservation_mode = 'STANDARD'
WHERE reservation_mode IS NULL;
```

Nếu code cũ còn tiếp tục ghi bản ghi `NULL`, không vội thêm `NOT NULL`. Có thể bổ sung default ở database hoặc đợi chắc chắn tất cả writer đã nâng cấp. Cần đo trên dữ liệu thật trước khi chạy một lệnh backfill rất lớn vì có thể gây khóa, WAL tăng mạnh và ảnh hưởng latency.

**Pha thu gọn (contract):** chỉ khi không còn code cũ/consumer cũ yêu cầu dạng dữ liệu cũ, đặt ràng buộc mới và xóa đường fallback không cần thiết:

```sql
-- Chỉ làm sau khi mọi đường ghi đã đảm bảo reservation_mode không NULL.
ALTER TABLE orders
    ALTER COLUMN reservation_mode SET NOT NULL;
```

Thời điểm áp constraint là một **cổng kiểm chứng**, không phải việc làm ngay sau khi backfill. Kiểm tra trước xem mọi writer đã dùng phiên bản hỗ trợ field mới và không còn bản ghi `NULL`:

```sql
SELECT count(*) AS missing_mode
FROM orders
WHERE reservation_mode IS NULL;
```

Một migration phá tương thích như `DROP COLUMN`, `RENAME COLUMN` hoặc đổi kiểu không tương thích có thể làm rolling deployment hỏng. Nếu phải đổi tên, hãy thêm cột mới trước, đồng bộ dữ liệu có kiểm soát, đổi reader/writer rồi mới loại cột cũ. Các kỹ thuật dual-write cần test về tính nhất quán và xử lý retry; không tự động an toàn chỉ vì có hai lệnh `UPDATE`.

### 6.2. Event: consumer đọc được cả dữ liệu cũ và mới

Event cũ:

```json
{
  "eventId": "e-100",
  "eventType": "order.created",
  "orderId": "o-100",
  "sku": "BOOK-1",
  "quantity": 2
}
```

Event mới:

```json
{
  "eventId": "e-101",
  "eventType": "order.created",
  "orderId": "o-101",
  "sku": "BOOK-1",
  "quantity": 2,
  "reservationMode": "EXPRESS"
}
```

Một consumer mới phải xử lý được event cũ: `reservationMode` vắng mặt thì hiểu là `STANDARD`. Nhưng **consumer cũ có đọc được event mới hay không** phải được kiểm thử; một deserializer strict có thể từ chối field lạ. Việc chỉ thêm field trong JSON không bảo đảm tương thích.

Quy tắc rollout an toàn thường là:

1. Chốt schema/hợp đồng và test cả hai chiều tương thích cần thiết.
2. Nâng cấp consumer để chấp nhận v1/v2, nhưng vẫn vận hành hành vi cũ.
3. Xác nhận consumer đã triển khai ở tất cả nhóm nhận message; xem xét lag/replay và consumer không thuộc cùng nhóm sở hữu.
4. Nâng cấp producer, ban đầu vẫn phát dữ liệu tương thích; sau đó mới bật phát `EXPRESS`.

Nếu không thể bảo đảm consumer cũ đọc được schema mới, cân nhắc **event type/version hoặc topic mới** và bridge/migration có kế hoạch. Đừng đổi nghĩa của cùng một field mà không đổi contract. Hợp đồng tương thích phụ thuộc cả serialization format (JSON, Avro, Protobuf), schema registry, default và cấu hình deserializer.

### 6.3. HTTP: bên cung cấp năng lực trước bên gọi năng lực

Nếu Inventory API mới hiểu `reservationMode`, rollout thường cần bên Inventory sẵn sàng trước lúc Order Consumer gửi mode mới. HTTP contract test qua WireMock/MockWebServer giúp kiểm tra request path, body, header, timeout và error mapping; tuy nhiên **stub chỉ phản ánh giả định**. Đội sở hữu Inventory nên chạy test tương ứng trên implementation thật hoặc chia sẻ consumer-driven contract để tránh stub “xanh” nhưng API thật khác.

Trong giai đoạn chuyển tiếp:

- Consumer mới vẫn gửi request cũ cho đơn `STANDARD`.
- Đơn `EXPRESS` chỉ được đi vào luồng mới khi Inventory đã hỗ trợ và trạng thái feature flag cho phép.
- Nếu Inventory lỗi `5xx` hoặc timeout, xử lý retry/backoff và idempotency theo chính sách; không tự động chuyển lỗi kỹ thuật thành trạng thái `REJECTED` của khách hàng.

Với hệ thống ngoài không thể nâng cấp theo lịch của mình, cân nhắc adapter chuyển đổi, endpoint version mới hoặc giữ feature tắt. Thứ tự triển khai phải dựa vào **năng lực thực tế của provider**, không dựa vào ngày dự kiến.

### 6.4. API: yêu cầu cũ vẫn hợp lệ

Client cũ tiếp tục gửi:

```json
{"externalOrderId": "order-1", "sku": "BOOK-1", "quantity": 2}
```

Client mới có thể gửi:

```json
{
  "externalOrderId": "order-2",
  "sku": "BOOK-1",
  "quantity": 2,
  "reservationMode": "EXPRESS"
}
```

Ở API mới, default `STANDARD` cần được thực hiện rõ ràng trong validator/mapper/service, tránh mặc định chỉ dựa vào nullable Java field. Kiểm tra thêm giá trị không hợp lệ như `"SUPER_FAST"` phải trả lỗi hợp đồng (ví dụ 400), không âm thầm chuyển thành `STANDARD`.

Đối với client mới gọi vào một node API cũ trong rolling deployment, field lạ có thể gây lỗi hoặc bị bỏ qua. Vì vậy chỉ bật UI hay bên gửi mới khi mọi node API phục vụ traffic cần thiết đã hỗ trợ contract tương ứng, hoặc dùng route/version riêng.

## 7. Một kế hoạch thực thi có cổng kiểm chứng

Kế hoạch dưới đây cho phép **phát triển song song** nhưng giữ **rollout có thứ tự**. Mỗi pha có điều kiện vào, bằng chứng PASS và lựa chọn khi FAIL.

| Pha | Thao tác | Điều kiện PASS trước khi tiếp tục | Nếu FAIL |
| --- | --- | --- | --- |
| **0. Đo baseline** | Ghi nhận contract hiện tại, đặc biệt request cũ, event cũ, schema cũ | Test legacy xanh trên code hiện tại; có metric/log nền | Sửa baseline trước khi thêm tính năng |
| **1. Khóa hợp đồng** | Chốt default, enum, JSON schema, SQL migration, retry và idempotency | Review consumer/provider, fixture v1/v2, contract tests sẵn sàng | Không viết code theo giả định chưa thống nhất |
| **2. Expand DB** | Thêm cột tương thích, migration chạy trước app mới | Migration test với DB thật; app cũ vẫn đọc/ghi | Dừng migration/rollout; sửa script |
| **3. Nâng Inventory** | Provider nhận mode mới nhưng vẫn nhận request cũ | Test provider cả hai request; metrics không lỗi bất thường | Giữ client mới chưa bật |
| **4. Nâng consumer** | Consumer đọc được event cũ/mới, chưa bắt buộc field mới | Test replay v1/v2 qua broker; adapter HTTP đúng | Không bật producer event mới |
| **5. Nâng service/API** | Hỗ trợ mode, ghi DB/outbox trong transaction; mặc định vẫn `STANDARD` | API/DB/outbox integration tests xanh; request cũ vẫn chạy | Giữ feature flag tắt, rollback binary nếu an toàn |
| **6. Bật có kiểm soát** | Bật `EXPRESS` cho tỷ lệ nhỏ/tenant thử nghiệm | Full flow xanh; đo lỗi, độ trễ, backlog, trạng thái đơn | Tắt flag; xử lý/đối soát đơn chưa hoàn tất |
| **7. Contract cleanup** | Backfill, áp constraint, bỏ code fallback cũ khi đủ điều kiện | Không còn writer/consumer cũ; dữ liệu hợp lệ; kế hoạch khôi phục rõ | Hoãn cleanup, vẫn giữ tương thích |

Pha 3 và 4 có thể triển khai theo thứ tự khác nhau nếu cả hai đều **tiếp tục tương thích với hành vi cũ** và feature mới chưa được bật. Điều bắt buộc là trước pha 6, Inventory và consumer đều sẵn sàng. Nếu tổ chức kiểm soát cả producer/consumer trong một deploy, vẫn cần chứng minh an toàn khi các instance được restart không đồng thời.

### Ma trận phiên bản cần kiểm chứng

Ký hiệu: `P1/P2` là producer cũ/mới, `C1/C2` là consumer cũ/mới, `I1/I2` là Inventory cũ/mới.

| Tổ hợp trong thời gian chuyển tiếp | Mong đợi | Điều kiện |
| --- | --- | --- |
| P1 → C1 → I1 | Hoạt động như baseline | Không đổi behavior cũ |
| P1 → C2 → I1 | Hoạt động với default `STANDARD` | C2 đọc được event không có mode |
| P1 → C2 → I2 | Hoạt động như cũ | I2 vẫn hỗ trợ request cũ |
| P2 (`STANDARD`) → C2 → I2 | Hoạt động | Contract v2 hoặc event tương thích |
| P2 (`EXPRESS`) → C2 → I2 | Hoạt động và giữ hàng nhanh | Bật feature sau khi cả C2/I2 sẵn sàng |
| P2 (`EXPRESS`) → C1 → I1 | **Không được phép xảy ra** trừ khi đã chứng minh tương thích | Feature gate và thứ tự rollout ngăn tổ hợp này |

Không cần test mọi tổ hợp tưởng tượng nếu kiến trúc bảo đảm tổ hợp đó không thể xảy ra. Tuy nhiên phải chứng minh bằng cấu hình rollout, traffic routing, consumer group và cờ tính năng; một bảng viết trên giấy không đủ.

## 8. Biến kế hoạch thành bài kiểm thử tích hợp

### 8.1. Kiểm thử migration thực và tính tương thích

JUnit + Spring TestContext + PostgreSQL Testcontainers nên chạy đúng migration production thay vì tạo schema bằng SQL tùy ý trong test. Hai thử nghiệm quan trọng:

- **Old-data → new-reader:** một hàng tạo theo schema/hành vi cũ (không có mode) vẫn được new service đọc thành `STANDARD`.
- **New-writer → new-reader:** đơn `EXPRESS` được lưu và truy vấn lại chính xác, không trộn với `STANDARD`.

Ví dụ bộ khung cấu hình môi trường:

```java
@Testcontainers
@SpringBootTest
class ReservationModePersistenceIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    OrderRepository orders;

    // Các test cụ thể phải tạo fixture và truy vấn theo schema dự án.
}
```

Mã minh họa giả định dự án có Spring Boot, JUnit 5, Testcontainers PostgreSQL, database driver và migration tool. Annotation/import tùy phiên bản. Nếu dùng Spring Boot với Testcontainers integration được hỗ trợ, có thể cấu hình `@ServiceConnection` thay cho `@DynamicPropertySource`; cần chọn một cơ chế và áp dụng nhất quán.

Điều cần đo không chỉ là app mới đọc được schema mới. Với migration expand, cần chạy được **phiên bản binary cũ trên schema đã mở rộng** trong một bài compatibility test riêng hoặc môi trường kiểm chứng tương đương. Nếu quy trình không thể boot phiên bản cũ cùng source test, sử dụng artefact/container của release cũ ở pipeline tương thích.

### 8.2. Kiểm thử transaction của service và outbox

Một bất biến then chốt là: **không được có đơn `EXPRESS` đã commit mà thiếu outbox event tương ứng**. Nếu application dùng transaction cho hai bảng, test cần chứng minh:

1. Gọi service tạo đơn và chờ transaction của application hoàn tất.
2. Truy vấn từ kết nối/transaction độc lập: đơn và outbox cùng tồn tại, có cùng `orderId` và mode.
3. Gây lỗi có kiểm soát khi ghi outbox: không còn đơn đã commit.

Không đặt transaction bao quanh toàn test HTTP rồi hiểu rằng rollback của test xác minh rollback của service. HTTP handler thường xử lý transaction ở thread khác. Tương tự, `saveAndFlush()` trong một test `@DataJpaTest` chứng minh SQL đã được flush nhưng **không tự chứng minh commit**.

### 8.3. Kiểm thử đọc event cũ và mới qua Kafka

Test bằng broker thực trong Testcontainers để bảo đảm serialization, topic, key, consumer listener và offset có ý nghĩa. Mẫu assertion tập trung vào **kết quả nghiệp vụ**:

```java
// Giả sử đã publish fixture event v1 vào Kafka test và
// consumer chạy trong Spring context của bộ integration test.
await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() ->
        assertThat(loadReservationMode(orderId))
            .isEqualTo(ReservationMode.STANDARD)
    );
```

Sau đó publish event v2 có `EXPRESS` và kiểm tra mode được truyền sang adapter HTTP. Dùng `eventId` và `orderId` riêng cho từng test, topic hoặc consumer group cô lập, đồng thời đợi consumer subscription/assignment sẵn sàng trước khi gửi. Tránh `Thread.sleep()` cố định vì thời gian xử lý và startup broker thay đổi trên CI.

Khi cần kiểm tra old-consumer + new-producer, không thể chỉ khởi động consumer mới trong test. Phải chạy chính consumer binary cũ hoặc kiểm tra contract/codec tương đương đã được đóng băng từ release cũ.

### 8.4. Kiểm thử HTTP adapter với stub và hợp đồng provider

WireMock/MockWebServer có thể phản hồi như Inventory:

```json
{
  "reservationId": "res-123",
  "status": "RESERVED",
  "mode": "EXPRESS"
}
```

Với test adapter của consumer mới, cấu hình Spring property `inventory.base-url` trỏ đến server giả lập trên cổng ngẫu nhiên. Kích hoạt xử lý event v2 và kiểm tra:

- HTTP client thực dùng đúng method, path, JSON mode và idempotency key.
- Response 200 hợp lệ mới đưa đơn vào trạng thái thành công.
- Error 409 nghiệp vụ, 503 tạm thời và timeout được phân loại theo hợp đồng.
- Replay cùng `eventId` không gây **hai hiệu ứng nghiệp vụ**. Chỉ đếm số request HTTP không đủ để chứng minh idempotency khi hệ thống dùng retry.

Stub test giúp developer kiểm soát lỗi, nhưng không chứng minh provider thật có cùng contract. Đội Inventory cần chạy test contract/provider trên implementation của họ trước khi Order team bật feature.

### 8.5. Kiểm thử HTTP API và full flow

Một mẫu tương thích ở tầng API:

```java
@Test
void requestWithoutModeStillBehavesAsStandard() {
    String id = "it-" + UUID.randomUUID();

    ResponseEntity<OrderResponse> response = http.post()
        .uri("/orders")
        .body(Map.of(
            "externalOrderId", id,
            "sku", "BOOK-1",
            "quantity", 2
        ))
        .retrieve()
        .toEntity(OrderResponse.class);

    assertThat(response.getStatusCode())
        .isEqualTo(HttpStatus.ACCEPTED);

    UUID orderId = Objects.requireNonNull(response.getBody()).orderId();

    await().atMost(Duration.ofSeconds(15))
        .untilAsserted(() ->
            assertThat(loadModeFromDatabase(orderId))
                .isEqualTo("STANDARD"));
}
```

`http`, `OrderResponse`, `loadModeFromDatabase` và endpoint là giả định của hệ thống minh họa, không phải API dựng sẵn của Spring. Trong một test chạy HTTP thực qua `RANDOM_PORT`, hãy cấu hình `http` bằng `RestClient` hay `TestRestTemplate` trỏ đến cổng ứng dụng; database và phụ thuộc messaging cần được cô lập cho suite.

Full flow chỉ giữ một vài hành trình đại diện: request `STANDARD` với client cũ; request `EXPRESS` với client mới; Inventory 503 rồi hồi phục; replay event. Mỗi test kiểm tra business outcome sau khi đi qua DB, outbox, Kafka, HTTP stub. Những chi tiết thuần serialization hoặc persistence đã được kiểm tra ở ranh giới nhỏ hơn.

## 9. Chiến lược test khi nhiều nhóm code song song

Một nhóm phụ trách database, một nhóm phụ trách Order API, một nhóm phụ trách consumer, và một nhóm khác sở hữu Inventory có thể phát triển song song **sau khi thống nhất contract**. Để tránh phải đợi tất cả nhánh merge mới phát hiện sai, dùng những “điểm giao” sau:

| Thời điểm | Nhóm chịu trách nhiệm | Bằng chứng tự động |
| --- | --- | --- |
| Thống nhất contract | API, service, Inventory, messaging | JSON examples, schema versions, quy tắc default và error |
| Khi đổi schema | Database/Order service | Migration trên PostgreSQL Testcontainers; đọc old/new |
| Khi đổi payload | Producer/Consumer | Contract tests với event fixtures v1/v2; broker integration test |
| Khi đổi HTTP client | Consumer/Inventory | HTTP stub tests; provider-side verification |
| Trước merge | Từng nhóm | Unit + targeted integration + contract liên quan |
| Sau merge / trước release | Nhóm tích hợp | Bộ integration CI gồm các tổ hợp phiên bản thực tế |
| Trước và sau bật feature | Release/on-call | Smoke, metric, trace, backlog và error budget theo ngưỡng đã thống nhất |

**Contract fixture là tài sản chung**: phiên bản JSON cũ/mới, headers, error examples, schema và giả định default phải được review như code. Nhưng đừng chỉ snapshot raw JSON mà bỏ qua ý nghĩa nghiệp vụ: test phải kiểm tra field nào thực sự ảnh hưởng đến giữ hàng.

Một thứ tự kiểm thử có hiệu quả chi phí:

```mermaid
flowchart TD
    U[Unit tests và static checks] --> C[Contract/schema checks]
    C --> DB[DB/migration integration]
    DB --> B[Boundary integration: API, Kafka, HTTP]
    B --> V[Compatibility matrix: old/new]
    V --> E[Full-flow integration]
    E --> R[Release smoke + metrics]
```

Có thể chạy các nhánh test độc lập **song song trong CI**; mũi tên trên thể hiện thứ tự tăng chi phí và điều kiện tin cậy, không bắt buộc một pipeline phải serialize mọi job. Nếu thay đổi chỉ liên quan API validation mà không đụng Kafka, bộ test trọng tâm có thể nhỏ hơn; vẫn giữ một regression gate đủ bao phủ luồng cốt lõi.

### Testcontainers, fixture và tính lặp lại

- PostgreSQL và Kafka nên dùng container throwaway hoặc môi trường cô lập theo suite, tránh dùng database/topic của developer khác.
- Khi chạy nhiều test song song, tạo `externalOrderId`, `eventId` và consumer group độc lập. Không `TRUNCATE` bảng chung trong lúc test khác chạy.
- Với HTTP test qua server thật hoặc Kafka listener, `@Transactional` trên thread JUnit **không rollback** transaction đã commit ở thread server/consumer. Dùng cleanup theo business key hoặc hạ tầng disposable.
- Chờ readiness có điều kiện và dùng Awaitility polling kết quả; không đợi cố định `Thread.sleep(5000)`.
- Tắt hoặc chủ động kiểm soát những background publisher/listener không thuộc mục tiêu test để không có race condition ngoài dự kiến.
- Lưu `orderId`, `eventId`, topic, offset, trạng thái outbox và request journal của HTTP stub khi test lỗi; những dữ kiện này chỉ ra ranh giới hỏng.

## 10. Lập kế hoạch phát hành với khả năng quay lui

Triển khai nhiều thành phần không kết thúc lúc CI xanh. Cần có **go/no-go criteria** tại mỗi pha, cả kế hoạch dừng và quay lui khi một thành phần lỗi.

**Trước khi bật `EXPRESS`:**

1. Migration expand chạy xong, ứng dụng cũ hoạt động bình thường.
2. Inventory thực đã nhận được request mode mới theo contract, có telemetry phục vụ kiểm tra.
3. Consumer có thể đọc event v1 và v2; không còn consumer cũ không tương thích nhận event mới.
4. Producer mới có feature flag để **ngưng phát hành vi mới** mà không phải rollback schema.
5. CI PASS với tổ hợp phiên bản cần tồn tại trong rollout; có correlation ID xuyên API → outbox → Kafka → Inventory.

**Trong rollout:** bật mode mới cho một nhóm nhỏ; theo dõi tỷ lệ request lỗi, thời gian xử lý đến `CONFIRMED`/`REJECTED`, Kafka consumer lag, số event chờ outbox, số lần retry HTTP, lượng duplicate và số đơn kẹt ở trạng thái trung gian. Ngưỡng dừng phải thống nhất trước, ví dụ cảnh báo khi đơn kẹt hoặc lỗi tăng ngoài biên độ chấp nhận, chứ không tùy tiện chọn ngưỡng sau khi đã xảy ra sự cố.

**Khi xảy ra lỗi:** ưu tiên **tắt feature mới**, dừng tạo dữ liệu kiểu mới và khôi phục đường xử lý đang được kiểm chứng. Nếu cần rollback binary, kiểm tra binary cũ có đọc được dữ liệu/schema/event đã phát ra không. Tránh rollback migration mang tính phá hủy dữ liệu hoặc “xóa hết event lỗi” khi chưa đối soát side effect. Với những đơn đang ở trạng thái trung gian, có thể cần replay, retry, xử lý bằng tool điều hành hoặc bù trừ theo quy trình nghiệp vụ.

**Sau khi ổn định:** mới backfill dữ liệu và thu hồi hỗ trợ cũ. Vẫn giữ các regression/compatibility test cần thiết cho giai đoạn replay message cũ hoặc rollback trong cửa sổ hỗ trợ.

## 11. Những sai lầm làm thứ tự triển khai trở nên nguy hiểm

| Sai lầm | Vì sao thất bại | Cách xử lý |
| --- | --- | --- |
| Deploy producer event mới trước consumer | Consumer cũ không đọc được payload; backlog/DLQ tăng | Nâng consumer tương thích trước hoặc dùng version song song |
| Đổi schema DB và code trong một release không có giai đoạn expand | Binary cũ và mới không thể cùng chạy | Migration tương thích, backfill, cuối cùng mới contract |
| Nhầm “merge đồng thời” với “deploy đồng thời” | Rolling restart và request in-flight tạo trạng thái hỗn hợp | Test ma trận phiên bản, feature gate |
| Dùng mock Java rồi khẳng định SQL/Kafka đã đúng | Bỏ qua schema, serializer, transaction, broker | Testcontainers cho ranh giới được kiểm chứng |
| Stub Inventory cho response mong muốn nhưng không kiểm tra provider | Stub mô phỏng giả định sai | Provider-side contract verification |
| Chỉ test happy path khi tất cả service đã lên v2 | Bỏ sót old/new và replay sau rollback | Kiểm thử trạng thái trung gian bắt buộc |
| Đọc dữ liệu trong cùng transaction test rồi cho rằng đã commit | Persistence context che lỗi commit | Truy vấn độc lập sau commit |
| Chờ message bằng sleep cố định | CI không ổn định do startup/latency | Awaitility + tín hiệu readiness |
| Rollback code nhưng đã xóa cột/bỏ event schema cũ | Binary cũ không còn đọc được dữ liệu mới | Hoãn contract cleanup; tính trước rollback window |
| Gắn idempotency key mới ở mỗi retry | Tạo nhiều lần giữ hàng | Dùng khóa ổn định theo thao tác nghiệp vụ và test replay |

## 12. Bài tập áp dụng: chọn thứ tự khi có ba đội cùng thay đổi

**Bối cảnh:** đội A thêm `reservationMode` vào API và bảng `orders`; đội B thêm field đó vào `order.created` và `ReservationConsumer`; đội C thêm hỗ trợ mode trong Inventory API. Tất cả muốn phát hành trong cùng tuần, nhưng Inventory chỉ deploy vào cuối tuần.

Hãy thực hiện các bước:

1. Vẽ đồ thị phụ thuộc các thay đổi và gắn cạnh `A phải sẵn sàng trước khi bật B`.
2. Chọn thứ tự viết contract, viết test, merge và deploy của ba đội; phân biệt rõ ba loại thứ tự.
3. Thiết kế hai fixture event: v1 không có `reservationMode` và v2 có `EXPRESS`. Ghi trạng thái phải đạt của consumer mới.
4. Xác định yêu cầu để đội A có thể deploy trước đội C **mà vẫn an toàn**.
5. Đề xuất ba cổng CI cần đạt trước lúc bật `EXPRESS`, trong đó có ít nhất một integration test trên PostgreSQL hoặc Kafka Testcontainers.
6. Giả sử sau rollout, consumer lag tăng và Inventory trả 503: chọn hành động dừng, rollback hay retry, đồng thời nêu dữ liệu quan sát cần có trước quyết định.

**Gợi ý lời giải:** có thể phát hành migration mở rộng và mã API/consumer đọc được cả hai phiên bản sớm; giữ tính năng `EXPRESS` tắt, tiếp tục đường `STANDARD`; đợi Inventory chứng minh contract mới, sau đó mở flag theo từng nhóm. Đừng cho phép producer phát một mode mà các consumer/Inventory hiện đang chạy chưa xử lý an toàn.

### Checklist đánh giá phương án

- [ ] Có bảng component/contract và xác định được producer, consumer, provider.
- [ ] Có quyết định tương thích với client cũ, event cũ và hàng DB cũ.
- [ ] Thứ tự triển khai dựa vào dependency thật, kể cả các bước rollback.
- [ ] Có kiểm thử riêng cho migration, transaction/outbox, Kafka và HTTP contract.
- [ ] Có test các tổ hợp phiên bản bắt buộc tồn tại khi rollout.
- [ ] Fixture và test isolation đủ để chạy CI lặp lại, không phụ thuộc test khác.
- [ ] Có tín hiệu readiness, polling điều kiện và log chẩn đoán khi bất đồng bộ.
- [ ] Có cơ chế tắt feature và kế hoạch xử lý dữ liệu đã tạo trước khi rollback.

## 13. Kết luận

Khi nhiều thành phần thay đổi đồng thời, thứ tự triển khai tốt không chỉ là một danh sách repository cần merge. Đó là **chuỗi trạng thái tương thích** được chứng minh bằng contract test, integration test và tín hiệu vận hành. Hãy xác định phụ thuộc, khóa hợp đồng, mở rộng schema và khả năng đọc dữ liệu trước, bật producer/hành vi mới sau khi consumer và phụ thuộc bên ngoài đã sẵn sàng, và trì hoãn thay đổi phá tương thích cho tới khi hoàn tất chuyển đổi. JUnit, Spring TestContext, Testcontainers, fixture, transaction và kiểm soát dữ liệu test cung cấp bằng chứng kỹ thuật để từng bước tiến lên mà vẫn giữ được hệ thống có thể vận hành và khôi phục.
