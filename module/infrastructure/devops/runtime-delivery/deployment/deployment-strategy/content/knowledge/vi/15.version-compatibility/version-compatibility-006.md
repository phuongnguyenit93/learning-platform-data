# Phân biệt thay đổi bổ sung với thay đổi phá vỡ hợp đồng

Trong quá trình phát hành, phiên bản cũ và phiên bản mới có thể cùng tồn tại: Rolling Update thay Pod theo từng đợt, Blue-Green giữ hai môi trường trong lúc chuyển traffic, Canary chỉ đưa một phần request tới bản mới, còn các client bên ngoài có thể tiếp tục dùng API cũ sau khi server đã cập nhật. Vì vậy, một thay đổi code chỉ an toàn khi các thành phần đang giao tiếp với nhau vẫn hiểu được hợp đồng dữ liệu và hành vi của nhau.

**Thay đổi bổ sung (additive change)** mở rộng hợp đồng theo cách các bên đang dùng vẫn tiếp tục hoạt động. **Thay đổi phá vỡ (breaking change)** làm một consumer, producer hoặc quy trình hiện tại không còn đáp ứng được hợp đồng. Khác biệt này không chỉ nằm ở việc thêm hay xóa field: thay đổi ý nghĩa, đơn vị, quyền truy cập, thứ tự xử lý hoặc hành vi lỗi cũng có thể phá vỡ hợp đồng dù cấu trúc JSON không đổi.

Bài học tập trung vào cách nhận diện thay đổi, kiểm tra tương thích giữa phiên bản cũ và mới, và sắp xếp phát hành để hỗ trợ rollback. Các ví dụ áp dụng cho API, database, event/message, cấu hình và workload trên Kubernetes hoặc cloud.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt additive change, breaking change và thay đổi có vẻ bổ sung nhưng vẫn gây lỗi consumer.
2. Giải thích backward compatibility và forward compatibility theo góc nhìn producer/consumer.
3. Đánh giá tương thích giữa API, database schema, event schema và cấu hình trong giai đoạn hai phiên bản cùng chạy.
4. Thiết kế quy trình expand-migrate-contract để thêm, chuyển và loại bỏ cấu trúc dữ liệu.
5. Chọn thứ tự phát hành producer, consumer và migration để giảm rủi ro.
6. Kết hợp kiểm thử contract, telemetry và feature flag với Rolling Update, Blue-Green, Canary hoặc Recreate.
7. Xác định điều kiện rollback an toàn khi dữ liệu đã được ghi theo phiên bản mới.

## 1. Hợp đồng phiên bản là gì?

### 1.1. Hợp đồng giữa producer và consumer

Producer là thành phần tạo hoặc cung cấp dữ liệu; consumer là thành phần nhận và sử dụng dữ liệu đó. Một hệ thống có thể có nhiều cặp producer/consumer:

- API server là producer response; web/mobile client là consumer.
- API client là producer request; API server là consumer.
- Service phát event là producer; worker hoặc analytics pipeline là consumer.
- Ứng dụng ghi database là producer dữ liệu; ứng dụng đọc database là consumer.
- Helm chart, ConfigMap hoặc secret/config service cung cấp cấu hình cho workload.

Hợp đồng bao gồm cấu trúc, kiểu dữ liệu, field bắt buộc/tùy chọn, giá trị hợp lệ, ý nghĩa nghiệp vụ, thứ tự xử lý, lỗi có thể trả về, quyền truy cập và các giả định về thời gian. Hai phiên bản có thể cùng dùng một schema nhưng vẫn không tương thích nếu diễn giải khác nhau.

### 1.2. Tương thích phải xét trong thời gian chuyển tiếp

Một lần phát hành hiếm khi thay mọi thành phần cùng một lúc. Ví dụ, Rolling Update có thể có Pod v1 và v2 cùng nhận traffic; Blue-Green có thể giữ Blue hoạt động sau khi Green nhận traffic; client mobile có thể cập nhật chậm hơn server nhiều tuần. Vì thế, không chỉ kiểm tra v2 chạy tốt với chính nó mà phải kiểm tra các tổ hợp có thể xuất hiện:

| Producer | Consumer | Câu hỏi cần trả lời |
| --- | --- | --- |
| Producer cũ | Consumer cũ | Hành vi hiện tại còn hoạt động không? |
| Producer mới | Consumer cũ | Consumer cũ có hiểu dữ liệu/hành vi mới không? |
| Producer cũ | Consumer mới | Consumer mới có chịu được dữ liệu cũ hoặc thiếu field mới không? |
| Producer mới | Consumer mới | Hai thành phần mới có phối hợp đúng không? |

Trong giai đoạn rollout, hai tổ hợp ở giữa thường là nguồn lỗi lớn nhất. Chúng tương ứng với khả năng tương thích ngược và xuôi tùy vai trò của producer/consumer.

### 1.3. Hợp đồng không chỉ là schema

Ví dụ API trả `amount: 100`. Schema có thể vẫn là integer nhưng ý nghĩa thay đổi từ “đồng” sang “nghìn đồng”. Client không báo lỗi parse nhưng hiển thị hoặc tính tiền sai. Các thay đổi ngữ nghĩa cũng có thể phá vỡ hợp đồng:

- Thời gian chuyển từ local time sang UTC nhưng field name giữ nguyên.
- Một endpoint trước đây trả kết quả cuối cùng nay trả trạng thái tạm thời.
- Một event trước đây phát sau khi commit nay phát trước khi commit.
- Một lỗi nghiệp vụ trước đây trả 409 nay trả 200 với trạng thái lỗi trong body.
- Một thao tác trước đây idempotent nay tạo side effect mỗi lần retry.
- Một field trước đây được phép null nay bị từ chối.

Khi review release, hãy hỏi “consumer đang dựa vào giả định nào?” thay vì chỉ hỏi “schema có thay đổi không?”.

## 2. Thay đổi bổ sung (additive change)

### 2.1. Đặc điểm

Một thay đổi thường được xem là additive khi nó bổ sung khả năng nhưng không làm mất hoặc thay đổi cách sử dụng hiện tại. Ví dụ:

- Thêm endpoint mới mà endpoint cũ vẫn hoạt động.
- Thêm field response tùy chọn và consumer cũ bỏ qua field chưa biết.
- Thêm field request tùy chọn mà server cũ có thể bỏ qua, đồng thời server mới vẫn xử lý request không có field đó.
- Thêm cột nullable vào database mà code cũ không cần đọc hoặc ghi cột đó.
- Thêm event type mới mà consumer cũ có thể bỏ qua an toàn.
- Thêm một giá trị cấu hình có default tương thích.

“Bổ sung” không tự động có nghĩa “an toàn”. Cần kiểm tra consumer có strict schema validation không, field có thực sự optional không, payload có vượt giới hạn không và hành vi mới có tạo side effect khác không.

### 2.2. Thêm field response tùy chọn

Response cũ:

```json
{
  "id": "order-1001",
  "status": "confirmed"
}
```

Response mới thêm `estimated_delivery_at`:

```json
{
  "id": "order-1001",
  "status": "confirmed",
  "estimated_delivery_at": "2026-12-02T09:00:00Z"
}
```

Thay đổi này thường tương thích nếu consumer cũ bỏ qua field không biết và consumer mới chấp nhận trường hợp field bị thiếu hoặc null. Nó có thể phá vỡ consumer nếu:

- Client dùng JSON Schema với `additionalProperties: false`.
- Deserializer được cấu hình từ chối unknown property.
- Code sinh tự động giả định response phải có đúng tập field cũ.
- Payload tăng kích thước vượt giới hạn gateway hoặc client.
- Client hiểu field mới theo một đơn vị hoặc timezone khác.

Khi thêm field response, hãy kiểm tra cả consumer cũ thực tế, không chỉ theo lý thuyết của JSON.

### 2.3. Thêm field request tùy chọn

Giả sử server mới hỗ trợ `delivery_note`:

```json
{
  "address_id": "addr-42",
  "delivery_note": "Gọi trước khi giao"
}
```

Để thay đổi an toàn trong rollout:

- Server mới phải xử lý request cũ không có `delivery_note`.
- Server cũ phải bỏ qua field mới nếu client mới có thể gửi request tới server cũ, hoặc client phải chờ tới khi toàn bộ server hỗ trợ field đó.
- Nếu server cũ từ chối unknown field, client mới không được gửi field trước khi routing bảo đảm chỉ tới server mới.
- Giá trị mặc định khi thiếu phải có ý nghĩa tương thích với hành vi cũ.

Một field được gọi là optional trong schema mới nhưng code mới lại yêu cầu nó có giá trị không rỗng vẫn có thể phá vỡ request cũ. Tính optional phải nhất quán từ schema tới validation và business logic.

### 2.4. Thêm endpoint hoặc event type mới

Thêm `GET /v2/reports` thường là additive nếu endpoint cũ vẫn giữ nguyên, quyền truy cập được kiểm tra và tài nguyên mới đủ capacity. Thêm event `OrderDeliveryEstimated` thường là additive nếu consumer cũ bỏ qua event type chưa biết và broker/schema registry cho phép.

Rủi ro xuất hiện khi:

- Consumer dùng `switch` exhaustive và crash với event type mới.
- API gateway chỉ allowlist các route cũ và trả lỗi cho endpoint mới.
- Quyền IAM hoặc network policy chưa cho phép truy cập endpoint mới.
- Event mới được phát với tốc độ làm consumer/broker quá tải.
- Một consumer coi mọi event không nhận diện là lỗi cần retry vô hạn.

### 2.5. Thêm cột database nullable

Schema cũ:

```sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    status VARCHAR(30) NOT NULL
);
```

Migration bổ sung:

```sql
ALTER TABLE orders
ADD COLUMN delivery_note VARCHAR(500) NULL;
```

Đây thường là thay đổi mở rộng vì code cũ vẫn đọc/ghi các cột cũ. Tuy nhiên, vẫn cần kiểm tra lock, thời gian migration, replication lag, dung lượng index và hành vi ORM. Một lệnh `ALTER TABLE` có thể gây lock hoặc scan lớn tùy database/phiên bản và kích thước bảng.

## 3. Thay đổi phá vỡ (breaking change)

### 3.1. Xóa hoặc đổi tên field

Response trước:

```json
{
  "id": "order-1001",
  "customer_name": "Nguyen An"
}
```

Response sau chỉ còn:

```json
{
  "id": "order-1001",
  "display_name": "Nguyen An"
}
```

Client đang đọc `customer_name` có thể nhận null hoặc lỗi. Cách chuyển an toàn là thêm `display_name`, duy trì `customer_name` trong giai đoạn chuyển tiếp, cập nhật consumer, đo việc sử dụng field cũ rồi mới ngừng phát field cũ sau thời hạn deprecation đã thông báo.

### 3.2. Đổi kiểu dữ liệu, định dạng hoặc đơn vị

Các ví dụ thường phá vỡ:

- `amount` từ integer sang string hoặc floating point.
- `created_at` từ epoch milliseconds sang ISO-8601 nhưng giữ nguyên field name.
- `price` từ VND sang USD hoặc từ đơn vị nhỏ nhất sang đơn vị lớn nhất.
- `is_active` boolean thành chuỗi trạng thái có nhiều giá trị.
- ID từ số tuần tự sang UUID nhưng consumer vẫn parse thành integer.

Nếu cần đổi biểu diễn, thêm field mới hoặc version mới, chuyển consumer trước và chỉ bỏ field cũ sau khi đã xác minh. Không âm thầm đổi đơn vị hoặc ý nghĩa dưới cùng một tên field.

### 3.3. Thêm giá trị enum có thể là breaking change

Giả sử API hiện có `status` gồm `pending`, `confirmed`, `cancelled`. Phiên bản mới thêm `partially_refunded`. Với consumer có logic:

```text
switch status:
  case pending: ...
  case confirmed: ...
  case cancelled: ...
  default: throw UnsupportedStatus
```

Giá trị enum mới làm consumer cũ lỗi dù schema vẫn là string. Với hệ thống phân tán, enum nên được xử lý theo hướng tolerant reader nếu phù hợp: consumer có nhánh unknown rõ ràng, log/metrics và fallback an toàn. Tuy nhiên, không phải trạng thái unknown nào cũng có thể xử lý như một trạng thái thông thường; cần xác định hành vi nghiệp vụ.

### 3.4. Siết validation hoặc thay đổi default

Một API trước đây chấp nhận `phone` vắng mặt, nay yêu cầu bắt buộc. Một database column nullable trở thành `NOT NULL`. Một config default trước đây là `false` đổi thành `true`. Những thay đổi này có thể làm request, record hoặc môi trường cũ không còn hợp lệ.

Ngay cả khi schema không đổi, siết giới hạn độ dài, định dạng, phạm vi số, rate limit hoặc quyền cũng có thể phá vỡ client hiện tại. Hãy phân tích dữ liệu đang tồn tại và consumer thực tế trước khi thay đổi validation.

### 3.5. Thay đổi hành vi và semantics

Ví dụ breaking change không thể phát hiện chỉ bằng schema diff:

- Endpoint trả kết quả chưa commit thay vì chỉ trả sau commit.
- Retry cùng idempotency key trước đây trả cùng kết quả, nay tạo giao dịch mới.
- API trước đây sắp xếp theo thời gian giảm dần, nay không bảo đảm thứ tự.
- Error code đổi từ `409 Conflict` sang `400 Bad Request` khiến client không retry/hiển thị đúng.
- Một event được phát trước khi transaction commit, khiến consumer đọc chưa thấy dữ liệu.
- Field `total` trước đây gồm thuế, nay không gồm thuế.

Contract test cần kiểm tra hành vi quan sát được, không chỉ JSON shape.

## 4. Backward compatibility và forward compatibility

### 4.1. Định nghĩa theo producer/consumer

Trong bài này:

- **Backward compatible:** producer/server phiên bản mới vẫn hỗ trợ consumer/client phiên bản cũ.
- **Forward compatible:** consumer/client phiên bản mới vẫn xử lý được dữ liệu hoặc hành vi từ producer/server phiên bản cũ.

Một thay đổi an toàn cho rollout thường cần cả hai hướng nếu phiên bản cũ và mới có thể giao tiếp chéo trong thời gian chuyển tiếp.

### 4.2. Ma trận ví dụ

| Tình huống | Backward compatibility | Forward compatibility |
| --- | --- | --- |
| Server mới thêm response field tùy chọn; client cũ bỏ qua unknown field | Thường đạt | Client mới phải chịu được field vắng mặt từ server cũ |
| Client mới gửi request field tùy chọn; server cũ bỏ qua unknown field | Server mới phải xử lý request cũ thiếu field | Server cũ phải chấp nhận request mới có field, hoặc client phải chưa gửi field |
| Server mới xóa response field cũ | Không đạt nếu client cũ còn dùng field | Client mới cần fallback khi server cũ chưa có field mới |
| Server mới thêm enum value | Client cũ phải có xử lý unknown value | Client mới phải xử lý giá trị cũ |
| Database thêm nullable column | Code cũ tiếp tục chạy nếu không bị ràng buộc mới | Code mới phải chịu record cũ có giá trị null |
| Database xóa column cũ | Code cũ không còn đọc/ghi được | Code mới không thể chạy với schema cũ nếu vẫn yêu cầu column mới |

Từ “backward” và “forward” đôi khi được dùng theo góc nhìn schema format hoặc protocol cụ thể. Khi làm việc với schema registry, Avro, Protobuf hoặc công cụ khác, hãy kiểm tra định nghĩa của chính công cụ. Trong release review, ghi rõ ai là producer, ai là consumer và chiều tương thích cần bảo đảm.

### 4.3. Tương thích cả hai chiều trong rolling window

Giả sử v1 và v2 cùng chạy trong Rolling Update. Nếu v2 gửi field mới cho v1 và v1 từ chối unknown field, hai phiên bản không tương thích dù v2 tự chạy tốt. Nếu v2 yêu cầu field mới nhưng request từ v1 không có field đó, chiều ngược lại cũng lỗi.

Trước khi phát hành, lập bảng consumer/provider và xác minh mọi cặp có thể xuất hiện trong rollout, gồm client cũ ngoài cluster, worker nền, cron job, mobile app và integration partner.

## 5. Tương thích API

### 5.1. Nguyên tắc thay đổi an toàn

- Thêm endpoint mới thay vì đổi nghĩa endpoint hiện có.
- Thêm field response theo hướng optional và kiểm tra client strict parsing.
- Thêm field request với default tương thích; không bắt buộc client cũ gửi ngay.
- Duy trì field cũ trong giai đoạn deprecation.
- Không đổi kiểu, đơn vị, timezone hoặc semantics dưới cùng tên field.
- Consumer nên có xử lý unknown enum/field phù hợp với nghiệp vụ.
- Dùng versioning khi không thể duy trì hợp đồng cũ.

### 5.2. Deprecation theo giai đoạn

Ví dụ chuyển từ `customer_name` sang `display_name`:

1. Server bổ sung `display_name`, vẫn trả `customer_name`.
2. Client mới đọc `display_name`, có fallback về `customer_name` trong thời gian chuyển tiếp.
3. Theo dõi client version, log hoặc telemetry cho biết còn ai đọc field cũ.
4. Thông báo deprecation, thời hạn và hướng chuyển đổi cho consumer bên ngoài.
5. Chỉ ngừng trả `customer_name` sau khi usage đạt điều kiện đã định và các consumer quan trọng xác nhận.

Không thể chỉ nhìn traffic server để biết một client có sử dụng field cũ hay không nếu không có telemetry phù hợp. Với client mobile hoặc đối tác bên ngoài, thời gian nâng cấp có thể kéo dài hơn vòng đời deploy server.

### 5.3. Versioning API

Có thể dùng version trong path (`/v1`, `/v2`), header hoặc media type. Versioning hữu ích khi có breaking change không thể chuyển đổi additive. Cần xác định:

- Thời gian hỗ trợ song song các version.
- Chính sách deprecation và sunset.
- Auth, rate limit, metrics và owner theo version.
- Cách migrate consumer và đối tác.
- Cách ngừng version cũ khi hết thời hạn.

Không tạo version mới cho mọi thay đổi nhỏ; additive change thường có thể giữ cùng version nếu consumer compatibility được bảo đảm.

## 6. Tương thích database schema

### 6.1. Vì sao database cần chiến lược riêng?

Database thường được nhiều phiên bản ứng dụng cùng đọc/ghi. Trong Rolling Update, Pod cũ có thể còn chạy sau khi migration đã áp dụng. Trong Blue-Green, Blue và Green có thể cùng truy cập một database. Nếu schema chỉ tương thích với code mới, rollback workload về code cũ có thể thất bại.

Migration database cũng có thể kéo dài, lock bảng hoặc gây replication lag. Vì vậy, phải tách migration khỏi việc deploy ứng dụng và thiết kế để schema trung gian hỗ trợ cả code cũ lẫn code mới.

### 6.2. Mô hình expand-migrate-contract

```mermaid
flowchart LR
    A[Schema cũ + App v1] --> B[EXPAND: thêm field/cột mới]
    B --> C[App v1 và v2 cùng chạy được]
    C --> D[MIGRATE: backfill và chuyển consumer]
    D --> E[Xác minh không còn đọc/ghi field cũ]
    E --> F[CONTRACT: xóa field cũ ở release sau]
```

**Expand:** thêm cột/table/index hoặc cấu trúc mới mà ứng dụng cũ vẫn hoạt động.

**Migrate:** triển khai code có khả năng đọc/ghi cấu trúc mới, backfill dữ liệu, chuyển consumer và theo dõi độ đầy đủ.

**Contract:** chỉ xóa cấu trúc cũ sau khi mọi code path, worker, report, integration và rollback window không còn phụ thuộc.

### 6.3. Ví dụ đổi tên cột

Không nên rename trực tiếp `customer_name` thành `display_name` trong lúc code v1 còn chạy. Có thể làm theo các bước:

**Bước 1 — Expand:** thêm cột mới:

```sql
ALTER TABLE customers
ADD COLUMN display_name VARCHAR(200) NULL;
```

**Bước 2 — Dual-read/dual-write có kiểm soát:** code v2 đọc `display_name` nếu có, fallback về `customer_name`; khi ghi, cập nhật cả hai cột trong giai đoạn chuyển tiếp nếu cần.

**Bước 3 — Backfill:** chuyển dữ liệu cũ theo batch có giới hạn tải:

```sql
UPDATE customers
SET display_name = customer_name
WHERE display_name IS NULL;
```

Với bảng lớn, không chạy một câu lệnh không giới hạn trong giờ cao điểm nếu có nguy cơ lock, transaction dài hoặc replication lag. Dùng batch/cursor, theo dõi tiến độ và có thể tiếp tục an toàn sau khi gián đoạn.

**Bước 4 — Migrate consumers:** deploy các service, report và worker sang cột mới; theo dõi truy vấn còn đọc `customer_name`.

**Bước 5 — Contract:** ở một release sau, sau khi hết rollback window và xác nhận không còn consumer cũ, mới xóa cột cũ.

### 6.4. Các migration có vẻ additive nhưng có thể phá vỡ

- Thêm `NOT NULL` column không có default tương thích làm insert từ code cũ thất bại.
- Thêm default có thể làm dữ liệu cũ được hiểu sai về nghiệp vụ.
- Thêm index có thể làm tăng I/O, lock hoặc thời gian migration tùy database.
- Đổi kiểu numeric có thể làm mất precision hoặc thay đổi rounding.
- Thêm constraint có thể thất bại do dữ liệu cũ không thỏa điều kiện.
- Đổi collation/encoding có thể thay đổi sort hoặc uniqueness.
- Rename table/column trực tiếp làm query của phiên bản cũ lỗi.

Migration cần kiểm thử trên dữ liệu có kích thước và phân bố gần production, đánh giá lock/rollback và cách chạy lại an toàn.

## 7. Tương thích event, message và schema registry

### 7.1. Consumer thường cập nhật chậm hơn producer

Event có thể được lưu trong broker nhiều giờ hoặc nhiều ngày trước khi consumer đọc. Sau khi producer phát event schema mới, một consumer cũ có thể đọc message mới muộn hơn thời điểm deploy. Vì vậy, giữ compatibility không chỉ trong khoảng thời gian rollout mà có thể trong suốt retention của message và vòng đời consumer.

### 7.2. Thay đổi event an toàn

Ví dụ event mới thêm field tùy chọn:

```json
{
  "event_type": "OrderConfirmed",
  "event_version": 1,
  "order_id": "order-1001",
  "confirmed_at": "2026-11-30T10:00:00Z",
  "delivery_window": null
}
```

Consumer cũ phải bỏ qua field mới nếu không sử dụng. Consumer mới phải chịu được event cũ không có `delivery_window`. Cần kiểm tra schema registry compatibility mode, serializer/deserializer và cách consumer xử lý field unknown/missing.

### 7.3. Thay đổi phá vỡ trong event

- Đổi tên hoặc xóa field đang được consumer dùng.
- Đổi kiểu field hoặc đơn vị.
- Đổi event type mà không duy trì consumer mapping.
- Thay semantics của event (ví dụ `OrderPaid` từ “đã capture” sang “đã authorize”).
- Thay ordering/partition key khiến consumer xử lý sai thứ tự.
- Thêm enum value nhưng consumer cũ crash với unknown value.

### 7.4. Protobuf và field number

Với Protocol Buffers, field number là một phần của wire contract. Không tái sử dụng field number hoặc tên của field đã xóa cho ý nghĩa mới. Hãy reserve field number/name đã ngừng dùng theo quy tắc Protobuf và giữ kiểu/semantics tương thích. Thêm field mới với số mới thường an toàn hơn rename/reuse, nhưng vẫn cần đánh giá presence, default và consumer generated code.

## 8. Tương thích cấu hình và client

### 8.1. Config cũng là contract

Thay đổi tên environment variable, kiểu giá trị, default hoặc cấu trúc YAML có thể làm workload cũ không khởi động. Ví dụ, đổi `PAYMENT_TIMEOUT_MS` sang `PAYMENT_TIMEOUT` nhưng không giữ alias khiến phiên bản cũ hoặc chart cũ mất cấu hình.

Trong giai đoạn chuyển tiếp:

- Chấp nhận cả key cũ và key mới nếu cần.
- Xác định precedence nếu cả hai cùng có mặt.
- Phát cảnh báo khi còn dùng key cũ.
- Cập nhật chart, manifest, secret và automation.
- Chỉ xóa alias cũ sau khi toàn bộ consumer đã chuyển.

### 8.2. Client mobile và desktop

Client cài đặt trên thiết bị người dùng không được cập nhật đồng thời với server. Server mới cần tiếp tục hỗ trợ các version client còn nằm trong chính sách hỗ trợ. Nếu client mới yêu cầu API hoặc field mới, chỉ bật khi server có thể phục vụ; nếu server mới gửi field/enum mới, client cũ phải xử lý được hoặc server cần giới hạn exposure theo client version.

### 8.3. Feature flag không tự tạo compatibility

Flag có thể giữ hành vi mới ở trạng thái OFF trong khi deploy code, nhưng cả hai nhánh vẫn phải compile, khởi động và không phá schema. Nếu code v2 yêu cầu cột mới ngay cả khi flag OFF, schema phải được expand trước. Nếu nhánh OFF không còn tương thích với dữ liệu mới, tắt flag không bảo đảm rollback an toàn.

## 9. Tác động của compatibility tới deployment strategy

| Chiến lược | Giai đoạn cần tương thích | Rủi ro nếu contract bị phá vỡ | Cách giảm rủi ro |
| --- | --- | --- | --- |
| Recreate | Client bên ngoài, worker và dữ liệu vẫn có thể dùng contract cũ; rollback cần code cũ chạy với schema hiện tại | Downtime và rollback không khởi động nếu schema đã thay đổi | Chuẩn bị migration tương thích, backup/restore và kiểm tra client cũ |
| Rolling Update | Pod cũ và mới có thể chạy đồng thời, trao đổi API/event và dùng chung database | Request/event đi chéo version; lỗi chỉ xuất hiện khi hai phiên bản cùng tồn tại | Bảo đảm backward/forward compatibility, contract test và expand-migrate-contract |
| Blue-Green | Blue và Green cùng tồn tại; Blue có thể cần chạy lại sau cutover | Green ghi dữ liệu mà Blue không đọc được; rollback route thất bại | Giữ schema tương thích với cả hai slot trong rollback window |
| Canary | Stable và Canary cùng nhận request; một phần user/tenant dùng phiên bản mới | Chỉ nhóm Canary gặp lỗi contract hoặc dữ liệu mới làm Stable lỗi sau đó | Giới hạn scope, kiểm thử chéo version, theo dõi dữ liệu và rollback plan |

### 9.1. Recreate không loại bỏ mọi compatibility requirement

Recreate dừng Pod cũ trước khi tạo Pod mới trong Deployment đó, nên giảm thời gian hai phiên bản cùng chạy trong workload. Tuy nhiên, client mobile, worker ở Deployment khác, event trong queue và job nền vẫn có thể dùng contract cũ. Rollback cũng cần phiên bản cũ đọc được dữ liệu hiện tại. Vì vậy, Recreate không phải lý do để thực hiện migration phá vỡ ngay lập tức.

### 9.2. Rolling Update cần tương thích hai chiều

Trong thời gian rollout, Service có thể đưa request tới Pod cũ hoặc mới. Nếu v2 chỉ tương thích với v2, lỗi có thể xuất hiện ngẫu nhiên tùy backend được chọn. Test staging với cả hai phiên bản cùng chạy và mô phỏng request/event chéo.

### 9.3. Blue-Green cần tương thích trong rollback window

Blue có thể được giữ lại để rollback. Nếu Green ghi dữ liệu mới, Blue phải đọc được dữ liệu đó hoặc có phương án forward-fix/restore. Đừng xóa cột cũ, đổi semantics hoặc phát message mà Blue không hiểu trước khi hết thời gian rollback.

### 9.4. Canary cần phân tích theo cohort và dữ liệu dùng chung

Canary có thể chỉ nhận 1–5% traffic nhưng vẫn ghi vào database chung. Một giao dịch do Canary tạo có thể được worker Stable xử lý. Do đó, giới hạn traffic không đồng nghĩa giới hạn tác động dữ liệu. Phải kiểm tra consumer downstream và dữ liệu dùng chung giữa các cohort.

## 10. Quy trình phát hành tương thích

### 10.1. Trước khi thay đổi

1. Liệt kê producer/consumer và các version đang được hỗ trợ.
2. Xác định contract thay đổi ở API, database, event, config và semantics.
3. Phân loại additive hay breaking, xác định chiều compatibility cần giữ.
4. Kiểm tra consumer cũ và mới bằng contract/integration test.
5. Lập migration expand-migrate-contract nếu có schema change.
6. Xác định thời gian client/partner có thể còn dùng version cũ.
7. Ghi rõ rollback window và điều kiện dữ liệu cho phép rollback.

### 10.2. Trong rollout

- Deploy phần mở rộng trước: field/cột/event mới có thể được bỏ qua an toàn.
- Giữ consumer chấp nhận dữ liệu cũ và mới.
- Chỉ bật producer phát dữ liệu mới sau khi consumer cần thiết đã hỗ trợ.
- Mở Canary hoặc cohort nhỏ, theo dõi lỗi theo version và loại request.
- Không thực hiện contract migration trong khi còn consumer/rollback phụ thuộc cấu trúc cũ.

### 10.3. Sau rollout

- Xác minh không còn request/event/query sử dụng field cũ.
- Theo dõi consumer lag, retry, dead-letter và lỗi parse.
- Đối soát dữ liệu sau backfill và dual-write.
- Đợi hết rollback window đã định trước khi contract.
- Gỡ code path cũ, schema cũ, alias config và flag sau khi xác nhận không còn consumer.
- Lưu schema version, migration ID, image digest và bằng chứng kiểm thử.

## 11. Kiểm thử contract và quan sát compatibility

### 11.1. Contract test

Contract test xác nhận producer đáp ứng kỳ vọng consumer. Có thể kiểm tra:

- Field bắt buộc, optional, nullable và kiểu dữ liệu.
- Giá trị enum, format, đơn vị và semantics.
- Status code, error code, timeout và idempotency.
- Thứ tự event và key partition.
- Quyền truy cập và behavior khi field thiếu/unknown.

Consumer-driven contract test hữu ích khi nhiều service do các nhóm khác nhau quản lý. Consumer công bố kỳ vọng; producer chạy kiểm tra trước khi release. Contract test không thay thế integration/load/security test nhưng giúp phát hiện thay đổi phá vỡ sớm.

### 11.2. Kiểm thử ma trận phiên bản

Tạo test matrix cho các cặp có thể cùng tồn tại:

| Producer | Consumer | Test cần có |
| --- | --- | --- |
| v1 | v1 | Baseline hiện tại |
| v2 | v1 | Server/producer mới với consumer cũ |
| v1 | v2 | Consumer mới với dữ liệu/server cũ |
| v2 | v2 | Tương tác giữa các thành phần mới |

Với database, bổ sung schema cũ/mới và dữ liệu đã backfill/chưa backfill. Với event, kiểm tra message lưu từ trước và message mới. Với client mobile, kiểm tra các version còn được hỗ trợ.

### 11.3. Telemetry phát hiện lỗi compatibility

Theo dõi:

- API 4xx/5xx, parse/deserialization error và unknown enum.
- Consumer lag, retry, dead-letter và schema validation failure.
- Database error như unknown column, constraint violation, null violation.
- Log query còn tham chiếu cột cũ.
- Tỷ lệ request theo client version và backend version.
- Sự khác biệt kết quả nghiệp vụ giữa Stable và Canary.

Gắn `service_version`, `schema_version`, `client_version` hoặc `event_type` vào metrics/logs phù hợp. Tránh đưa user ID, token hoặc dữ liệu nhạy cảm vào metric label.

## 12. Rollback và giới hạn của việc quay về phiên bản cũ

### 12.1. Rollback code không rollback schema

Lệnh Kubernetes:

```bash
kubectl -n production rollout history deployment/orders-api
kubectl -n production rollout undo deployment/orders-api
kubectl -n production rollout status deployment/orders-api --timeout=300s
```

Các lệnh trên thay Pod template về revision trước. Chúng không tự đảo migration, khôi phục cột đã xóa, hoàn tác event đã phát hoặc sửa dữ liệu đã ghi theo semantics mới. Trước rollback, xác minh phiên bản cũ có thể chạy với schema và dữ liệu hiện tại.

### 12.2. Khi nào không nên rollback trực tiếp?

Không nên quay về code cũ ngay nếu:

- Database đã xóa hoặc đổi kiểu field cũ mà code cũ cần.
- Dữ liệu mới không thể được code cũ diễn giải đúng.
- Event mới đã được phát và consumer cũ không hiểu.
- Side effect bên ngoài đã thực hiện không thể đảo ngược.
- Migration đã thay đổi quyền, constraint hoặc thứ tự giao dịch.

Trong trường hợp đó, có thể cần forward-fix, adapter/translation layer, migration phục hồi hoặc restore từ backup theo quyết định dữ liệu. Đánh giá RPO và tác động trước khi restore vì restore có thể làm mất giao dịch hợp lệ sau thời điểm backup.

### 12.3. Rollback plan phải ghi rõ compatibility

Một rollback plan tốt nêu:

- Phiên bản/artifact có thể quay lại.
- Schema tối thiểu mà phiên bản đó yêu cầu.
- Event/config/client version mà nó hiểu.
- Dữ liệu nào đã được ghi bởi bản mới và cách xử lý.
- Có thể rollback ngay hay phải forward-fix.
- Ai quyết định và thời gian phục hồi dự kiến.

## 13. Tình huống vận hành

### Tình huống A — Thêm field response nhưng client cũ lỗi

Server v2 thêm `delivery_window` vào response. Một mobile client cũ dùng deserializer strict và từ chối unknown field.

**Phân tích:** thay đổi có vẻ additive ở JSON nhưng không tương thích với consumer thực tế. Có thể cấu hình client tolerant, route theo client version hoặc dùng API versioning. Trước khi mở rộng, kiểm tra tỷ lệ client cũ và telemetry parse error.

### Tình huống B — Thêm enum value làm worker crash

Producer phát `OrderPartiallyRefunded`, nhưng worker cũ chỉ biết ba status cũ và ném exception với giá trị không nhận diện.

**Phân tích:** thêm enum value là breaking đối với consumer exhaustive. Cập nhật worker để xử lý unknown value hoặc deploy consumer hỗ trợ trước khi producer phát giá trị mới. Theo dõi dead-letter và retry.

### Tình huống C — Rolling Update đổi cột database quá sớm

Migration rename `customer_name` thành `display_name` trước khi toàn bộ Pod v1 được thay. Pod cũ bắt đầu lỗi query.

**Phân tích:** migration phá vỡ hợp đồng khi hai version cùng chạy. Dùng expand-migrate-contract: thêm cột mới, dual-read/write có kiểm soát, backfill, chuyển consumer rồi mới xóa cột cũ ở release sau.

### Tình huống D — Blue-Green rollback không đọc được dữ liệu

Green ghi `amount_minor` theo đơn vị nhỏ nhất; Blue chỉ đọc `amount` theo đơn vị lớn nhất. Sau cutover, nhóm đổi Service selector về Blue và số tiền hiển thị sai.

**Phân tích:** route rollback thành công nhưng data contract không tương thích. Phải có field mới với semantics rõ, adapter hoặc migration tương thích; không thay đơn vị dưới cùng tên field.

### Tình huống E — Canary nhỏ nhưng ảnh hưởng toàn hệ thống

Canary chỉ nhận 2% request nhưng phát event schema mới vào topic dùng chung. Consumer Stable không parse được event và backlog tăng.

**Phân tích:** tỷ lệ request nhỏ không giới hạn phạm vi tác động của event shared. Dừng producer phát schema mới, kiểm tra consumer và dead-letter; phát hành consumer tương thích trước rồi mở lại Canary.

## 14. Runbook review compatibility trước release

| Bước | Việc cần làm | Bằng chứng cần có |
| --- | --- | --- |
| 1. Inventory | Liệt kê producer, consumer, client và version đang hoạt động | Dependency/consumer map |
| 2. Diff contract | So sánh API/schema/event/config và semantics | Contract diff được review |
| 3. Classify | Đánh dấu additive, breaking hoặc chưa xác định | Compatibility decision và lý do |
| 4. Test matrix | Chạy old/new producer-consumer combinations | Contract/integration test results |
| 5. Data plan | Thiết kế expand, backfill, dual-read/write, contract | Migration plan và rollback constraints |
| 6. Release order | Chọn consumer-first/producer-later hoặc sequence phù hợp | Release sequence đã duyệt |
| 7. Observe | Theo dõi lỗi parse, DB, event lag và client version | Dashboard/alert theo version |
| 8. Promote | Mở rộng traffic/feature khi gate đạt | Approval và evidence |
| 9. Contract | Chỉ xóa field cũ sau khi không còn consumer | Usage evidence và owner sign-off |
| 10. Close | Lưu version, migration, artifact và rollback decision | Release record hoàn chỉnh |

## 15. Checklist tương thích phiên bản

### Trước release

- [ ] Đã liệt kê producer, consumer, worker, client và integration partner.
- [ ] Đã xác định thay đổi cấu trúc, kiểu dữ liệu, semantics, validation và quyền.
- [ ] Đã phân loại additive/breaking theo consumer thực tế.
- [ ] Đã kiểm tra backward và forward compatibility cho giai đoạn chuyển tiếp.
- [ ] Đã chạy contract test và ma trận phiên bản cũ/mới.
- [ ] Database migration theo expand-migrate-contract khi cần.
- [ ] Event schema, enum, Protobuf field number và retention đã được đánh giá.
- [ ] Rollback plan xác nhận code cũ đọc được dữ liệu hiện tại.

### Trong release

- [ ] Deploy phần mở rộng trước khi producer phát dữ liệu mới.
- [ ] Consumer cũ/mới có thể xử lý dữ liệu trong cửa sổ rollout.
- [ ] Canary/Blue-Green/rolling metrics được tách theo version.
- [ ] Không chạy contract migration khi còn consumer hoặc rollback phụ thuộc field cũ.
- [ ] Theo dõi parse error, DB error, queue lag và client version.

### Sau release

- [ ] Backfill và dual-write được đối soát.
- [ ] Không còn consumer sử dụng field/schema/config cũ.
- [ ] Hết rollback window và có owner phê duyệt trước contract.
- [ ] Xóa code path/field cũ theo kế hoạch.
- [ ] Lưu migration ID, schema version, artifact digest và kết quả kiểm thử.

## 16. Bài tập thực hành

### Bài tập 1 — Phân loại thay đổi API

Với mỗi thay đổi, xác định additive hay breaking và nêu điều kiện để thay đổi được xem là an toàn:

1. Thêm field response tùy chọn `estimated_delivery_at`.
2. Xóa field response `customer_name`.
3. Thêm enum `partially_refunded`.
4. Đổi `amount` từ VND sang USD nhưng giữ tên field.
5. Thêm endpoint `GET /v2/reports` mà endpoint cũ vẫn giữ nguyên.

**Gợi ý:** 1 thường additive nếu consumer cũ bỏ qua unknown field và consumer mới chịu được field thiếu; 2 breaking; 3 có thể breaking với consumer exhaustive; 4 breaking về semantics; 5 thường additive nếu auth, quota và routing tương thích.

### Bài tập 2 — Chọn thứ tự phát hành

Worker v2 cần field `delivery_window` trong event, producer hiện tại chưa phát field này. Hãy đề xuất thứ tự deploy để không làm worker lỗi khi Rolling Update.

**Gợi ý:** deploy worker có khả năng xử lý cả event cũ và event mới trước; xác minh consumer đã hoạt động; sau đó producer mới bắt đầu phát field. Consumer mới phải có default/fallback khi field vắng mặt.

### Bài tập 3 — Thiết kế migration đổi tên cột

Ứng dụng muốn đổi `customer_name` thành `display_name` trong bảng lớn đang phục vụ production. Hãy lập các bước expand, migrate và contract, nêu cách backfill và điều kiện xóa cột cũ.

**Gợi ý:** thêm cột nullable, deploy code đọc/ghi tương thích, backfill theo batch, chuyển mọi consumer, đo usage cột cũ, hết rollback window rồi mới xóa. Kiểm tra lock, replication lag và khả năng chạy lại migration.

### Bài tập 4 — Đánh giá rollback Blue-Green

Green đã nhận traffic và ghi dữ liệu theo schema mới. Blue còn chạy nhưng không hiểu giá trị enum mới. Có nên chỉ đổi Service selector về Blue không? Cần chuẩn bị gì?

**Gợi ý:** không nếu Blue có thể lỗi khi đọc dữ liệu/event mới. Cần giữ schema/enum tương thích, adapter hoặc forward-fix; đối soát dữ liệu và xác định rollback constraint trước cutover.

### Bài tập 5 — Xử lý Canary phát event mới

Canary 1% phát event type mới vào topic chung. Consumer Stable bắt đầu retry và backlog tăng. Hãy nêu hành động containment và thứ tự phát hành lại.

**Gợi ý:** dừng producer phát event mới hoặc đưa Canary về Stable, kiểm tra backlog/dead-letter; deploy consumer tolerant với event mới trước, kiểm thử ma trận, sau đó bật producer theo tỷ lệ nhỏ và quan sát.

## Ghi nhớ

- Additive change mở rộng hợp đồng nhưng chỉ an toàn khi consumer cũ và mới xử lý được field/value mới hoặc thiếu.
- Breaking change gồm xóa/đổi tên, đổi kiểu/đơn vị/semantics, siết validation, enum mới với consumer strict và thay đổi hành vi.
- Backward compatibility bảo vệ consumer cũ trước producer mới; forward compatibility giúp consumer mới xử lý dữ liệu từ producer cũ.
- Rolling Update và Blue-Green cần tương thích trong thời gian hai version cùng tồn tại; Canary nhỏ vẫn có thể tác động dữ liệu hoặc event dùng chung.
- Database nên dùng expand-migrate-contract; không rename/drop column trước khi mọi consumer cũ đã chuyển.
- Contract test cần kiểm tra cấu trúc lẫn hành vi; theo dõi version, parse error, queue lag và usage của field cũ.
- Rollback code không tự rollback schema, event, dữ liệu hoặc side effect; phiên bản cũ phải đọc được trạng thái dữ liệu hiện tại.
- Chỉ thực hiện contract/removal sau khi hết rollback window, không còn consumer cũ và có bằng chứng xác minh.
