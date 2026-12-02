# Đảm bảo producer và consumer khác phiên bản hiểu cùng hợp đồng dữ liệu

> **Chương:** Hàng đợi và tác vụ nền  
> **Học phần:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

Trong hệ thống xử lý bất đồng bộ, producer và consumer thường được triển khai ở các thời điểm khác nhau. Producer phiên bản mới có thể phát message trong khi consumer cũ vẫn đang chạy; message được giữ trong queue có thể chỉ được đọc nhiều giờ hoặc nhiều ngày sau khi phát hành. Vì vậy, một message không chỉ cần hợp lệ với code đang chạy tại thời điểm publish. Nó còn phải có thể được đọc bởi mọi consumer có khả năng nhận message trong suốt vòng đời lưu trữ và replay.

Hợp đồng dữ liệu (message contract) xác định cấu trúc, kiểu, ý nghĩa, quy tắc bắt buộc và cách diễn giải message giữa producer với consumer. Bảo đảm tương thích cần kiểm tra cả schema lẫn semantics. Một thay đổi có thể vẫn parse được nhưng làm consumer hiểu sai đơn vị tiền, trạng thái đơn hàng hoặc ý nghĩa timestamp.

Sau bài học, người học có thể:

- Phân biệt backward, forward và full compatibility của message schema.
- Đánh giá tương thích giữa producer/consumer ở nhiều phiên bản.
- Thay đổi field, kiểu dữ liệu, enum và semantics theo cách an toàn.
- Chọn thứ tự rollout consumer và producer để các phiên bản cùng tồn tại.
- Sử dụng schema registry, version hóa schema và kiểm tra compatibility trong CI.
- Thiết kế event envelope, xử lý field/enum chưa biết và message cũ.
- Kiểm soát retry, DLQ, replay và rollback khi hợp đồng thay đổi.
- Kiểm thử contract trước Rolling Update, Blue-Green hoặc Canary.

## 1. Hợp đồng message gồm những gì?

Một message thường có hai lớp:

1. **Envelope/metadata:** định danh event, loại event, thời điểm, producer, correlation/causation ID, schema version và thông tin định tuyến.
2. **Payload:** dữ liệu nghiệp vụ mà consumer cần xử lý, ví dụ đơn hàng được tạo, thanh toán hoàn tất hoặc tồn kho thay đổi.

Ví dụ message đơn hàng:

```json
{
  "event_id": "evt-01JABC123",
  "event_type": "orders.created",
  "schema_version": 2,
  "occurred_at": "2026-11-30T14:20:00Z",
  "producer": "orders-api",
  "correlation_id": "req-8f42",
  "payload": {
    "order_id": "ord-2048",
    "customer_id": "cus-120",
    "total_minor": 1250000,
    "currency": "VND",
    "customer_locale": "vi-VN"
  }
}
```

Ví dụ chỉ minh họa cấu trúc. Contract thực tế cần xác định field nào bắt buộc, giá trị nào được phép, encoding, quy tắc null, đơn vị đo, timezone, enum, giới hạn kích thước và semantics của từng field.

### 1.1. Cấu trúc không phải toàn bộ hợp đồng

Một JSON payload có thể parse thành công nhưng vẫn sai nghiệp vụ:

- Producer gửi `total: 1250` theo đơn vị đồng, consumer hiểu là nghìn đồng.
- Producer đổi `occurred_at` từ UTC sang giờ địa phương nhưng vẫn dùng cùng field.
- Producer đổi `status: "paid"` để có nghĩa “đã gửi yêu cầu thanh toán”, trong khi consumer hiểu “đã được xác nhận thanh toán”.
- Producer đổi `customer_id` từ ID nội bộ sang ID của hệ thống CRM nhưng giữ nguyên tên field.
- Consumer mới giả định event luôn đến đúng thứ tự, trong khi broker chỉ bảo đảm thứ tự trong cùng partition.

Do đó, contract phải mô tả cả **schema** và **ý nghĩa nghiệp vụ**. Kiểm tra schema tự động không thể phát hiện mọi thay đổi semantics.

### 1.2. Hợp đồng nên có chủ sở hữu

Với mỗi event type hoặc topic, cần xác định:

- Team sở hữu producer và contract.
- Consumer được hỗ trợ và cách đăng ký consumer mới.
- Schema source of truth và nơi review thay đổi.
- Chính sách compatibility và thời gian hỗ trợ schema cũ.
- Retention của queue/topic và thời hạn có thể replay.
- Quy trình deprecate field/event và thông báo cho consumer.

Không để producer tự thay payload theo nhu cầu nội bộ mà không kiểm tra tác động tới consumer khác.

## 2. Backward, forward và full compatibility

Các thuật ngữ compatibility mô tả việc reader và writer ở những phiên bản khác nhau có thể trao đổi dữ liệu hay không. Cần ghi rõ hướng kiểm tra vì một số công cụ schema registry dùng cách diễn đạt theo góc nhìn schema mới và schema cũ.

### 2.1. Backward compatibility

Schema/consumer mới có thể đọc message được ghi theo schema cũ.

Ví dụ: consumer v2 đọc được message v1 dù v1 chưa có field `customer_locale`. Consumer v2 cần có default hoặc logic fallback khi field đó vắng mặt.

### 2.2. Forward compatibility

Consumer cũ có thể đọc message được ghi theo schema mới.

Ví dụ: consumer v1 đọc message v2 có thêm field `customer_locale`. Điều này chỉ an toàn nếu parser và logic của consumer cũ chấp nhận field chưa biết hoặc serializer/format có quy tắc bỏ qua unknown field.

### 2.3. Full compatibility

Hai hướng đều đạt: consumer mới đọc được message cũ và consumer cũ đọc được message mới. Đây là mục tiêu hữu ích khi producer/consumer được rollout độc lập và có khoảng thời gian nhiều phiên bản cùng chạy.

### 2.4. Compatibility theo phiên bản liền kề và transitive

Một thay đổi có thể tương thích với schema ngay trước nó nhưng không tương thích với một schema cũ hơn vẫn còn message trong queue.

- **Non-transitive:** kiểm tra schema mới với phiên bản trước đó gần nhất.
- **Transitive:** kiểm tra schema mới với toàn bộ các phiên bản cũ trong phạm vi được giữ lại.

Nếu topic giữ message 30 ngày và consumer có thể replay từ 30 ngày trước, chỉ kiểm tra phiên bản liền kề là chưa đủ. Compatibility policy phải bao phủ thời gian retention, consumer còn được hỗ trợ và khả năng replay.

### 2.5. Bảng tương thích reader/writer

| Writer phát message | Reader xử lý | Câu hỏi kiểm tra |
|---|---|---|
| Producer v1 | Consumer v1 | Baseline hiện tại có hoạt động? |
| Producer v1 | Consumer v2 | Consumer mới có đọc message cũ và xử lý field vắng mặt? |
| Producer v2 | Consumer v1 | Consumer cũ có bỏ qua field mới và hiểu semantics không? |
| Producer v2 | Consumer v2 | Hai phiên bản mới có cùng contract? |
| Producer v2 | Consumer v1 replay message cũ | Consumer cũ có còn được phép replay trong thời gian lưu trữ? |

Một deployment chỉ an toàn khi mọi cặp writer/reader có thể thực sự gặp nhau đều tương thích, hoặc được tách bằng topic/version/routing rõ ràng.

## 3. Những thay đổi schema thường an toàn và rủi ro

### 3.1. Thêm field tùy chọn

Thêm field mới thường là thay đổi dễ tương thích nhất nếu:

- Consumer cũ bỏ qua field chưa biết.
- Consumer mới chấp nhận message cũ không có field.
- Field có semantics và default/fallback được định nghĩa.
- Producer chỉ bắt đầu gửi field sau khi consumer cần nó đã được triển khai.

Ví dụ thêm `customer_locale` dạng string tùy chọn. Consumer mới có thể fallback sang locale mặc định khi field vắng mặt. Consumer cũ cần bỏ qua field đó mà không lỗi parse.

### 3.2. Thêm field bắt buộc

Field mới bắt buộc có thể làm consumer mới từ chối message cũ chưa chứa field. Nếu producer cũ vẫn chạy hoặc queue còn message cũ, rollout sẽ gặp lỗi.

Cách an toàn:

1. Thêm field ở trạng thái optional hoặc có default rõ ràng.
2. Deploy consumer có khả năng xử lý cả message có và không có field.
3. Cập nhật producer để luôn gửi field.
4. Quan sát tỷ lệ message thiếu field trong toàn bộ thời gian cần hỗ trợ.
5. Chỉ siết thành required khi không còn writer cũ và message cũ không còn trong phạm vi xử lý, hoặc consumer vẫn có đường xử lý dữ liệu cũ.

### 3.3. Xóa field

Xóa field khỏi producer có thể làm consumer cũ lỗi nếu nó vẫn yêu cầu field đó. Xóa field khỏi schema mới cũng có thể làm mất khả năng đọc message cũ nếu consumer mới không còn hỗ trợ.

Quy trình:

- Đánh dấu field deprecated và ngừng sử dụng ở consumer.
- Cập nhật mọi consumer trước khi producer ngừng phát field.
- Theo dõi telemetry để xác nhận không còn consumer phụ thuộc.
- Giữ logic đọc message cũ trong thời gian retention/replay cần thiết.
- Chỉ xóa khỏi contract sau khi hết thời hạn hỗ trợ hoặc đã có migration topic/version.

### 3.4. Đổi tên field

Đổi tên field thường tương đương xóa field cũ và thêm field mới. Không nên đổi tên trực tiếp trong một release khi producer và consumer có thể khác phiên bản.

Ví dụ `customer_name` thành `display_name`:

1. Thêm `display_name` nhưng vẫn giữ `customer_name`.
2. Producer phát cả hai field trong giai đoạn chuyển tiếp, với một nguồn dữ liệu chuẩn.
3. Consumer mới ưu tiên field mới, fallback sang field cũ.
4. Nâng cấp toàn bộ consumer và kiểm tra replay.
5. Ngừng phát field cũ sau khi không còn reader cũ.
6. Ngừng đọc field cũ sau thời gian hỗ trợ và retention phù hợp.

### 3.5. Đổi kiểu dữ liệu

Đổi kiểu như integer sang string, timestamp sang integer hoặc object sang array có thể phá vỡ parser và logic cũ.

Nếu cần thay đổi:

- Thêm field mới với tên và semantics rõ ràng.
- Hỗ trợ cả kiểu cũ và mới trong consumer bridge.
- Chuyển producer sang field mới sau khi reader sẵn sàng.
- Kiểm tra overflow, precision, null, encoding và timezone.
- Không tái sử dụng cùng tên field với kiểu mới nếu consumer cũ có thể nhận message đó.

### 3.6. Enum và giá trị mới

Thêm một enum value có thể làm consumer cũ lỗi nếu code dùng switch exhaustive hoặc reject giá trị chưa biết.

Consumer nên có nhánh xử lý unknown value an toàn, ví dụ đưa event vào quarantine hoặc dùng trạng thái `UNRECOGNIZED` nếu format/library hỗ trợ. Không tự động map mọi giá trị mới sang một trạng thái nghiệp vụ cũ nếu điều đó có thể gây hành động sai.

### 3.7. Bảng thay đổi field

| Thay đổi | Rủi ro | Cách triển khai khuyến nghị |
|---|---|---|
| Thêm optional field | Thấp đến trung bình | Consumer bỏ qua unknown; consumer mới có fallback |
| Thêm required field | Cao | Optional trước, consumer bridge, producer sau, siết validation cuối |
| Xóa field | Cao | Deprecate, ngừng reader, chờ retention/replay rồi mới xóa |
| Đổi tên field | Cao | Add new + dual emit + dual read/fallback, rồi retire old |
| Đổi kiểu field | Cao | Thêm field mới, chuyển đổi có version và test precision |
| Thêm enum value | Trung bình đến cao | Reader xử lý unknown rõ ràng và không tạo side effect sai |
| Đổi ý nghĩa field | Rất cao | Field/event mới hoặc major version mới; không đổi semantics âm thầm |
| Thay nested object/union | Tùy format | Kiểm tra unknown fields, discriminator và generated code |

## 4. Thay đổi semantics và thiết kế event bền vững

Schema compatibility không bảo đảm semantic compatibility. Trước khi thay đổi, mô tả rõ:

- Field biểu diễn điều gì và đơn vị là gì.
- Thời điểm event được phát: trước hay sau commit nghiệp vụ.
- Event mô tả sự kiện đã xảy ra hay trạng thái hiện tại.
- Có thể phát nhiều event cho cùng entity không.
- Thứ tự giữa event được bảo đảm ở phạm vi nào.
- Consumer có thể xử lý duplicate như thế nào.
- Event có phải immutable fact hay snapshot có thể thay đổi.

### 4.1. Event fact và state snapshot

- **Event fact:** mô tả điều đã xảy ra, ví dụ `order.created`, `payment.captured`. Không thay đổi ý nghĩa lịch sử khi trạng thái hiện tại đổi.
- **State snapshot:** mô tả trạng thái tại một thời điểm, ví dụ `order.snapshot.v3`. Consumer cần biết snapshot version và cách xử lý snapshot cũ/mới.

Không đổi `order.created` thành message chứa trạng thái cập nhật mới nhất nếu consumer đang hiểu đây là sự kiện chỉ xảy ra một lần.

### 4.2. Không tái sử dụng tên event với ý nghĩa mới

Nếu `payment.completed` trước đây có nghĩa “provider xác nhận capture” nhưng nay được dùng cho “đã gửi yêu cầu capture”, consumer có thể kích hoạt nghiệp vụ quá sớm. Tạo event type mới hoặc version mới có semantics rõ ràng.

### 4.3. Thời gian và đơn vị

Chuẩn hóa:

- Timestamp có timezone rõ ràng, thường dùng UTC RFC 3339/ISO 8601.
- Đơn vị tiền được chỉ rõ, ví dụ minor unit cùng currency, tránh số thực không rõ precision.
- Duration ghi đơn vị (ms, s) hoặc dùng kiểu/field có quy ước cố định.
- ID có namespace nếu nhiều hệ thống có thể tạo cùng giá trị.
- Null, missing và empty string có semantics riêng; không xem chúng tương đương.

### 4.4. Envelope ổn định, payload có version

Giữ envelope nhất quán để routing, tracing và observability không phải thay đổi theo mỗi payload version. Ví dụ:

```json
{
  "id": "evt-123",
  "type": "orders.created",
  "source": "orders-api",
  "subject": "orders/ord-2048",
  "time": "2026-11-30T14:20:00Z",
  "datacontenttype": "application/json",
  "dataschema": "https://schemas.example.test/orders-created/2",
  "data": {
    "order_id": "ord-2048",
    "total_minor": 1250000,
    "currency": "VND"
  }
}
```

Đây là ví dụ theo phong cách CloudEvents; chỉ dùng các thuộc tính theo spec/implementation thực tế của hệ thống. Tránh nhét schema version ở nhiều nơi với giá trị mâu thuẫn. Nếu registry trả schema ID trong message header, payload không nhất thiết phải lặp lại toàn bộ schema URL.

## 5. Schema registry và format dữ liệu

Schema registry quản lý schema, version, compatibility policy và ID để producer/consumer tham chiếu. Nó giúp kiểm tra thay đổi trước khi publish, nhưng không tự bảo đảm semantics hoặc thứ tự rollout đúng.

### 5.1. JSON Schema

JSON dễ quan sát và linh hoạt, nhưng cần quy định rõ cách xử lý field chưa biết, `required`, `additionalProperties`, `null` và default.

Ví dụ schema v1:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://schemas.example.test/orders-created/1",
  "type": "object",
  "properties": {
    "order_id": { "type": "string" },
    "total_minor": { "type": "integer", "minimum": 0 },
    "currency": { "type": "string", "minLength": 3, "maxLength": 3 }
  },
  "required": ["order_id", "total_minor", "currency"],
  "additionalProperties": true
}
```

Nếu đặt `additionalProperties: false`, consumer/schema validator có thể reject message có field mới. Điều này có thể là chủ đích để bảo vệ contract chặt, nhưng cần phối hợp versioning hoặc cập nhật consumer trước khi producer gửi field mới.

### 5.2. Avro

Avro dùng schema writer và reader để giải mã. Default của field trong reader schema có vai trò khi đọc message được ghi bằng writer schema cũ không có field đó. Default phải được định nghĩa trong reader schema và tuân quy tắc Avro; không nên hiểu default là producer tự động gửi giá trị.

Khi đổi schema, kiểm tra writer schema/reader schema resolution, union và logical type. Dùng schema registry hỗ trợ compatibility test để phát hiện thay đổi không an toàn.

### 5.3. Protocol Buffers

Với Protobuf:

- Không tái sử dụng field number đã xóa; reserve số và tên nếu phù hợp.
- Thêm field mới bằng field number mới.
- Không đổi wire type hoặc semantics của field đang dùng một cách phá vỡ.
- Kiểm tra enum value mới và cách generated code ở từng ngôn ngữ biểu diễn unknown value.
- Kiểm tra `oneof`, presence và khác biệt giữa proto2/proto3 hoặc editions.

Ví dụ:

```protobuf
syntax = "proto3";

message OrderCreated {
  string order_id = 1;
  int64 total_minor = 2;
  string currency = 3;
  string customer_locale = 4;
}
```

Khi xóa field, không dùng lại tag number `4` cho một ý nghĩa khác. Có thể đánh dấu `reserved 4;` và `reserved "customer_locale";` để ngăn tái sử dụng ngoài ý muốn.

### 5.4. Chọn compatibility mode

| Policy | Ý nghĩa thực tế | Khi cân nhắc |
|---|---|---|
| Backward | Reader mới đọc được message theo schema cũ | Consumer được nâng cấp trước producer |
| Forward | Reader cũ đọc được message theo schema mới | Producer có thể được nâng cấp trước consumer |
| Full | Cả hai hướng | Producer/consumer rollout độc lập, nhiều phiên bản cùng tồn tại |
| Backward transitive | Reader mới tương thích với mọi schema cũ trong phạm vi | Queue có retention/replay dài |
| Full transitive | Hai hướng với toàn bộ schema cũ | Cần hỗ trợ nhiều thế hệ consumer/producer |

Tên mode và quy tắc chính xác tùy registry/format. Đọc định nghĩa của công cụ đang dùng và xác minh bằng test writer/reader thực tế; không chỉ dựa vào tên `BACKWARD` hoặc `FULL`.

## 6. Version hóa schema và event

Không cần tăng major version cho mọi lần thêm field tương thích. Cần phân biệt:

- **Schema version:** version của cấu trúc payload trong registry.
- **Event type:** loại sự kiện nghiệp vụ như `orders.created`.
- **Event version:** version semantics/payload mà consumer dùng để diễn giải.
- **Application version:** version binary của producer hoặc consumer.

Bốn version này có thể khác nhau. Một producer application mới có thể vẫn phát event schema v1; một consumer application mới có thể đọc nhiều schema cũ.

### 6.1. Version trong payload hay header?

Có thể đặt schema ID/version trong broker header, envelope hoặc registry metadata. Chọn một nguồn chuẩn và bảo đảm consumer có thể lấy được trước khi deserialize.

Nếu dùng header:

- Header phải được giữ qua retry, DLQ và replay.
- Bridge/republish worker phải copy schema metadata đúng.
- Consumer cần có fallback rõ ràng nếu message cũ thiếu header.

Nếu dùng field trong envelope:

- Envelope phải được giữ ổn định qua các phiên bản.
- Version phải được kiểm tra trước khi parse payload theo schema cụ thể.

### 6.2. Khi nào cần topic/event version mới?

Cân nhắc topic mới hoặc event type/version mới khi:

- Thay đổi semantics phá vỡ consumer cũ.
- Thay đổi cấu trúc không thể duy trì compatibility trong thời gian chuyển tiếp.
- Cần chuyển consumer theo nhóm và quan sát riêng.
- Cần giữ song song hợp đồng cũ và mới trong một thời gian dài.

Không tạo topic mới cho mọi thay đổi nhỏ vì sẽ tăng số topic, ACL, subscription, dashboard và quy trình deprecation. Chỉ tách khi có ranh giới contract thực sự.

## 7. Thứ tự rollout producer và consumer

Thứ tự triển khai là yếu tố quyết định khi các phiên bản cùng tồn tại.

### 7.1. Thay đổi additive: triển khai consumer trước

Ví dụ producer sắp thêm field `customer_locale`:

1. **Consumer v2:** deploy trước, đọc được message cũ không có field và bỏ qua/hiểu field mới khi xuất hiện.
2. **Xác minh:** mọi consumer group liên quan đã chạy version tương thích; kiểm tra lag, DLQ và deserialization error.
3. **Producer v2:** bắt đầu gửi field mới; không đổi semantics field cũ.
4. **Quan sát:** kiểm tra consumer cũ còn tồn tại hay không và payload mới được xử lý đúng.
5. **Tăng yêu cầu:** chỉ sau khi toàn bộ consumer cần field đã được nâng cấp mới cân nhắc yêu cầu field ở consumer/contract.

Đây là thứ tự phổ biến khi consumer mới có thể đọc message cũ. Nếu consumer cũ không bỏ qua field mới hoặc validator reject unknown field, cần dùng topic/version riêng hoặc cập nhật consumer trước khi producer phát field.

### 7.2. Producer trước consumer chỉ khi forward compatibility đã được chứng minh

Có thể nâng producer trước nếu consumer cũ đã được kiểm chứng đọc được schema mới và semantics không đổi. Ví dụ thêm optional field mà mọi consumer cũ bỏ qua unknown fields.

Không giả định mọi JSON parser, generated client hoặc strict schema validator đều bỏ qua field lạ. Chạy contract test với binary consumer cũ thực tế.

### 7.3. Thay đổi phá vỡ: tạo giai đoạn bridge

Khi cần đổi `customer_name` thành object `customer`:

1. Phát schema v2 song song hoặc thêm field mới vào schema hiện tại theo cách tương thích.
2. Deploy consumer bridge hiểu cả v1 và v2.
3. Xác minh mọi consumer group có khả năng đọc cả hai.
4. Deploy producer chuyển sang phát v2 hoặc dual-publish có kiểm soát.
5. Theo dõi consumer lag, DLQ, semantic mismatch và kết quả nghiệp vụ.
6. Ngừng phát v1 sau khi mọi consumer đã chuyển.
7. Giữ khả năng đọc v1 trong thời gian retention/replay hoặc migrate message cũ.
8. Chỉ retire contract v1 sau khi không còn message/consumer cần nó.

### 7.4. Ma trận rollout

| Thay đổi | Thứ tự khuyến nghị | Điều kiện |
|---|---|---|
| Thêm optional field | Consumer tolerant trước, producer sau | Consumer v2 đọc message cũ; consumer v1 bỏ qua field mới |
| Producer đổi giá trị enum | Consumer hỗ trợ unknown value trước | Unknown value không gây hành động nghiệp vụ sai |
| Rename field | Consumer bridge trước, producer dual emit sau | Có fallback và nguồn dữ liệu chuẩn |
| Đổi kiểu dữ liệu | Consumer bridge hoặc topic v2 trước | Parser xử lý cả kiểu cũ/mới, không mất precision |
| Thay semantics | Event type/topic version mới | Consumer được chuyển có chủ đích, không dùng semantics lẫn lộn |
| Xóa field cũ | Producer ngừng gửi sau, consumer ngừng đọc cuối | Hết retention/replay và không còn consumer cũ |

## 8. Consumer phải xử lý message chưa biết như thế nào?

### 8.1. Field chưa biết

Nếu format và parser hỗ trợ unknown fields, consumer có thể bỏ qua field chưa biết khi field đó không ảnh hưởng logic của nó. Tuy nhiên:

- Không bỏ qua field bắt buộc cho quyết định nghiệp vụ.
- Không reject toàn bộ message chỉ vì có field bổ sung nếu contract cho phép.
- Không serialize lại message rồi làm mất unknown field nếu consumer đóng vai trò proxy/bridge cần giữ nguyên dữ liệu.
- Log schema version và field issue mà không ghi payload nhạy cảm.

### 8.2. Enum chưa biết

Với enum mới, chọn hành vi theo nghiệp vụ:

- Nếu có thể bỏ qua an toàn, ghi metric và tiếp tục.
- Nếu cần xử lý sau, đưa vào quarantine/DLQ có reason rõ ràng.
- Nếu giá trị mới có thể thay đổi tiền, quyền truy cập hoặc trạng thái giao dịch, fail closed cho message đó và báo lỗi thay vì đoán.

Không map mọi enum chưa biết về `SUCCESS`, `ACTIVE` hoặc một trạng thái mặc định có side effect.

### 8.3. Version không được hỗ trợ

Consumer nên kiểm tra version trước khi xử lý. Nếu version vượt phạm vi hỗ trợ:

1. Không deserialize bằng schema sai.
2. Ghi nhận event ID, schema ID/version, topic/partition/offset và consumer version.
3. Đưa message vào quarantine/DLQ theo policy, giữ metadata cần thiết.
4. Alert owner contract và giữ khả năng replay sau khi consumer được nâng cấp.

Nếu lỗi chỉ là thiếu field optional, có thể xử lý bằng default/fallback. Nếu schema không tương thích, không retry vô hạn vì sẽ gây poison-message loop.

### 8.4. Message cũ và replay

Queue retention và DLQ có thể lưu message lâu hơn thời gian rollout. Consumer mới phải biết xử lý schema cũ; nếu không, replay sau vài tuần có thể lỗi dù traffic hiện tại đã ổn.

Giữ schema cũ trong registry ít nhất bằng thời gian cần replay, hoặc duy trì adapter/upcaster để chuyển message cũ sang model nội bộ mới. Không xóa schema cũ chỉ vì producer hiện tại đã ngừng phát nó.

## 9. Retry, DLQ và poison message trong lúc nâng cấp

### 9.1. Phân loại lỗi

| Loại lỗi | Ví dụ | Hành động |
|---|---|---|
| Transient | Timeout database, network reset | Retry có backoff và jitter |
| Throttling | Rate limit, dependency quá tải | Retry theo Retry-After/backoff, giới hạn concurrency |
| Schema incompatible | Field required thiếu, kiểu không đúng | Quarantine/DLQ, alert contract owner; không retry vô hạn |
| Unsupported version | Consumer không hiểu event version mới | Giữ message, nâng cấp consumer hoặc route sang handler phù hợp |
| Business invalid | Currency/status không hợp lệ | DLQ/quarantine và điều tra producer/data quality |
| Duplicate | Event được giao lại | Idempotency/deduplication |

### 9.2. Không để rollout tạo DLQ storm

Trong rollout, theo dõi DLQ rate theo schema ID, event type, producer version và consumer version. Nếu lỗi tăng sau khi producer mới bắt đầu phát:

- Dừng promotion producer hoặc giảm routing sang phiên bản mới.
- Giữ message lỗi để phân tích; không purge DLQ.
- Xác định lỗi parse, semantics hay dependency.
- Sửa consumer hoặc rollback producer nếu message mới vẫn tương thích với producer cũ.
- Replay có kiểm soát sau khi fix, dùng idempotency để tránh xử lý trùng.

Không replay toàn bộ DLQ ngay lập tức vào consumer vừa phục hồi. Tăng tốc độ theo batch và theo dõi backlog, dependency, duplicate side effect.

### 9.3. Offset và commit

Với consumer dùng offset/ack, chỉ commit sau khi xử lý thành công theo semantics của hệ thống. Nếu ghi database xong nhưng crash trước khi commit offset, message có thể được giao lại; consumer cần idempotent. Nếu commit offset trước khi side effect hoàn tất, message có thể bị mất khỏi luồng xử lý dù nghiệp vụ chưa commit.

Khi thay version consumer, không reset offset tùy tiện. Rollback consumer cần biết offset đã commit, message đang in-flight và DLQ/retry state để tránh bỏ sót hoặc xử lý lặp ngoài kiểm soát.

## 10. Contract testing trong CI/CD

Compatibility phải được kiểm tra trước khi phát hành producer hoặc consumer mới.

### 10.1. Kiểm tra schema

- Validate schema mới với registry compatibility policy.
- Kiểm tra schema ID/version và subject/topic mapping.
- Kiểm tra field required, default, enum, union, nullability và unknown fields.
- Kiểm tra transitive compatibility với các schema còn trong retention/replay window.

### 10.2. Kiểm tra writer/reader thực tế

Chạy bộ test ma trận:

- Serialize message bằng producer/schema cũ, deserialize bằng consumer mới.
- Serialize bằng producer/schema mới, deserialize bằng consumer cũ nếu cần hỗ trợ forward compatibility.
- Kiểm tra payload cũ lưu trong fixture và message DLQ được replay.
- Kiểm tra generated code của các ngôn ngữ đang dùng.
- Kiểm tra semantics: đơn vị, timezone, enum, ordering, duplicate và side effect.

### 10.3. Consumer-driven contract

Consumer có thể công bố các field và semantics mà nó phụ thuộc. Producer chạy test để xác minh payload phát ra đáp ứng các expectation đó.

Consumer-driven contract hữu ích khi nhiều team phát triển độc lập, nhưng cần quản trị version và tránh contract quá chặt vào chi tiết không cần thiết. Nếu consumer chỉ cần `order_id` và `total_minor`, không nên bắt producer giữ các field nội bộ không liên quan.

### 10.4. Ví dụ CI gate

```text
1. Build producer/consumer artifact
2. Validate schema against registry policy
3. Run old-writer -> new-reader tests
4. Run new-writer -> old-reader tests where required
5. Replay retained fixtures and DLQ samples
6. Run semantic and idempotency tests
7. Publish artifact only when all required gates pass
```

CI gate không thay thế quan sát production. Một schema có thể hợp lệ nhưng dữ liệu thật chứa giá trị chưa được test hoặc consumer có một code path ít gặp.

## 11. Liên hệ với Rolling Update, Blue-Green và Canary

### 11.1. Rolling Update

Producer và consumer replica cũ/mới cùng tồn tại. Trong giai đoạn này:

- Producer mới chỉ phát contract mà consumer cũ còn có thể nhận, hoặc đợi consumer mới sẵn sàng.
- Consumer mới phải đọc được message cũ trong queue.
- Không giả định toàn bộ consumer group đổi version cùng lúc.
- Kiểm tra partition assignment/rebalance, in-flight message và offset khi Pod thay thế.

### 11.2. Blue-Green

Blue và green có thể cùng kết nối broker. Nếu cả hai consumer group cùng xử lý một topic, mỗi group có thể nhận toàn bộ message và tạo side effect trùng. Cần xác định rõ:

- Green chạy shadow/read-only hay active consumer?
- Dùng consumer group riêng để kiểm thử hay thay thế group blue?
- Ai sở hữu offset và side effect?
- Khi cutover, xử lý message đang in-flight và lag của hai nhóm ra sao?

Không chạy đồng thời blue và green như hai consumer active cùng xử lý một nghiệp vụ nếu chưa có cơ chế phân vùng hoặc idempotency phù hợp.

### 11.3. Canary

Canary producer có thể phát một tỷ lệ message theo schema mới; consumer phải hiểu message đó trước khi tỷ lệ tăng. Canary consumer có thể đọc một phần partition/message hoặc chạy shadow để so sánh, nhưng không được tạo side effect trùng.

Metric cần tách theo producer version, consumer version, schema version và event type. Một tỷ lệ lỗi nhỏ có thể bị che bởi volume lớn của message cũ.

### 11.4. Recreate

Recreate dừng consumer/producer cũ trước khi chạy bản mới. Queue vẫn có thể tích message trong thời gian downtime. Consumer mới phải đọc được message đã lưu bởi producer cũ. Producer mới có thể phát message mới mà các consumer khác trong hệ thống vẫn chưa nâng cấp, nên compatibility vẫn cần được giữ.

## 12. Rollback khi contract mới đã được phát ra

Rollback binary không xóa message đã publish. Nếu producer v2 đã phát message có field hoặc semantics mới, quay lại producer v1 không làm các message đó biến mất khỏi queue.

Trước khi rollback consumer:

- Xác định queue/topic còn message schema mới không.
- Kiểm tra consumer cũ có đọc được chúng hay không.
- Nếu không, giữ consumer bridge hoặc route message mới sang handler tương thích.
- Không xóa schema registry entry hoặc message DLQ cần replay.
- Kiểm tra offset, in-flight và side effect đã commit.

Trước khi rollback producer:

- Dừng phát message mới theo contract lỗi.
- Xác định message v2 đã được publish và consumer nào đã xử lý.
- Nếu semantics sai, tạo compensating event có định danh và quan hệ với event gốc; không sửa lịch sử bằng cách phát lại event cũ với ý nghĩa khác.
- Đối soát dữ liệu và idempotency trước replay.

Nếu contract mới không thể tương thích ngược, phương án an toàn có thể là roll-forward consumer để hiểu cả hai schema, thay vì rollback về consumer không đọc được message đã lưu.

## 13. Ví dụ hoàn chỉnh: thêm locale vào `orders.created`

Giả sử topic `orders.events` có producer v1 và hai consumer: `billing-worker` v1, `notification-worker` v1. Release mới muốn thêm `customer_locale` để notification chọn ngôn ngữ.

### 13.1. Schema v1

```json
{
  "order_id": "ord-2048",
  "customer_id": "cus-120",
  "total_minor": 1250000,
  "currency": "VND"
}
```

### 13.2. Schema v2 additive

```json
{
  "order_id": "ord-2048",
  "customer_id": "cus-120",
  "total_minor": 1250000,
  "currency": "VND",
  "customer_locale": "vi-VN"
}
```

### 13.3. Trình tự release

1. Đăng ký schema v2 và chạy compatibility check với v1.
2. Deploy `notification-worker` v2: đọc được cả message v1/v2; nếu thiếu locale thì dùng locale mặc định theo profile.
3. Deploy `billing-worker` nếu cần thay đổi parser; nếu nó bỏ qua unknown field an toàn và semantics không đổi, có thể chưa cần release ngay nhưng phải chứng minh bằng test.
4. Chờ các consumer group liên quan ổn định, kiểm tra lag và deserialize error.
5. Deploy `orders-api` v2 để phát `customer_locale`.
6. Theo dõi tỷ lệ message có locale, notification language, DLQ và consumer lag.
7. Chỉ cân nhắc yêu cầu field ở consumer sau khi mọi producer và message cũ trong retention đã được xử lý theo policy.

### 13.4. Nếu consumer cũ không đọc được schema v2

Nếu `billing-worker` v1 dùng strict validator và reject field lạ:

- Không bật producer v2 trên topic hiện tại trước khi nâng cấp billing worker.
- Có thể phát event v2 sang topic/version riêng rồi bridge consumer, hoặc nâng consumer trước.
- Nếu dùng dual-publish, đảm bảo mỗi nghiệp vụ chỉ tạo side effect một lần; dùng event ID/idempotency key chung và có chiến lược cutover rõ.
- Giữ message v1 trong thời gian rollback/replay cần thiết.

## 14. Bài thực hành: rollout producer và consumer khác phiên bản

Thực hiện trong môi trường staging với broker và dữ liệu giả lập. Không thay schema production khi chưa có release plan.

1. **Tạo contract v1.** Định nghĩa event `orders.created` gồm ID, total, currency và timestamp; ghi rõ semantics.
2. **Tạo producer/consumer v1.** Publish message v1 và xác minh consumer xử lý đúng.
3. **Tạo consumer v2.** Thêm hỗ trợ optional field `customer_locale`, vẫn đọc được fixture v1.
4. **Kiểm tra consumer v1.** Thử message v2 để xác định parser có bỏ qua field mới hay reject.
5. **Đăng ký schema v2.** Chạy backward/forward/full và transitive compatibility check theo policy đã chọn.
6. **Rollout consumer trước.** Chạy Rolling Update consumer v2; xác minh không có deserialize error, lag hoặc DLQ tăng.
7. **Rollout producer.** Bắt đầu phát field mới ở staging; kiểm tra consumer v1/v2 theo ma trận tương thích.
8. **Thử enum mới.** Phát giá trị chưa biết và xác minh consumer xử lý theo policy, không tạo side effect sai.
9. **Thử message cũ.** Replay fixture v1 và message DLQ sau khi consumer v2 đã deploy.
10. **Diễn tập rollback.** Đưa producer về v1 sau khi đã phát v2; xác minh consumer vẫn đọc queue có cả hai schema.
11. **Kiểm tra deprecation.** Ngừng phát một field cũ trong staging; xác minh consumer, replay và dashboard không còn phụ thuộc.
12. **Báo cáo.** Ghi schema version, compatibility result, thứ tự rollout, lag, DLQ, replay và side effect.

Bảng kết quả:

| Chỉ số | Kết quả |
|---|---|
| Topic/event type | … |
| Producer version/schema version | … |
| Consumer group/version | … |
| Compatibility policy và kết quả | … |
| Old-writer → new-reader | … |
| New-writer → old-reader | … |
| Field/enum chưa biết được xử lý thế nào | … |
| Deserialize error theo schema version | … |
| Consumer lag trước/sau rollout | … |
| DLQ count và reason | … |
| Replay message cũ | … |
| In-flight/duplicate side effect | … |
| Kết quả rollback producer/consumer | … |
| Field/event cũ đủ điều kiện deprecate chưa | … |

**Tiêu chí hoàn thành:** người học chứng minh consumer mới đọc được message cũ; xác minh consumer cũ đọc được message mới nếu policy yêu cầu; triển khai đúng thứ tự producer/consumer; xử lý unknown field/enum; replay được message cũ; và rollback binary mà không làm message đã publish trở thành không thể đọc.

## 15. Checklist trước khi thay đổi message contract

- [ ] Event/topic có owner, schema source of truth và consumer inventory.
- [ ] Contract mô tả schema lẫn semantics, đơn vị, timezone, ordering và duplicate behavior.
- [ ] Đã xác định backward/forward/full và transitive policy theo retention/replay window.
- [ ] Schema mới đã được registry/CI kiểm tra với các phiên bản cần hỗ trợ.
- [ ] Consumer mới đọc được message cũ và xử lý field vắng mặt.
- [ ] Consumer cũ bỏ qua field mới hoặc producer chờ consumer upgrade trước khi phát.
- [ ] Rename/type/semantic change có bridge hoặc event/topic version mới.
- [ ] Enum và unknown field có hành vi rõ ràng, không đoán trạng thái nghiệp vụ.
- [ ] Schema ID/version được giữ qua retry, DLQ và replay.
- [ ] Consumer có idempotency và commit offset/ack sau xử lý theo semantics.
- [ ] Rollout có thứ tự, bake time, health gate và khả năng pause.
- [ ] Dashboard theo dõi deserialize error, lag, DLQ, schema version và producer/consumer version.
- [ ] Rollback plan xét đến message mới đã nằm trong queue, không chỉ binary.
- [ ] Schema cũ được giữ trong thời gian còn message/consumer cần đọc.
- [ ] Deprecation chỉ hoàn tất khi mọi reader/writer và replay path đã được xử lý.

**Nguyên tắc vận hành:** producer và consumer có thể chạy khác phiên bản trong cùng một thời gian dài. Hãy thiết kế contract để các phiên bản cần hỗ trợ cùng đọc được message, nâng cấp consumer trước khi producer phát cấu trúc mới khi cần, giữ schema cũ cho message đang lưu/replay và kiểm tra cả semantics lẫn cú pháp trước mỗi release.
