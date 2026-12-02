# Quản lý thay đổi schema của sự kiện và thông điệp

## 1. Vì sao thay đổi schema cần được quản lý?

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro, đồng thời thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Khi các service giao tiếp qua event broker, queue hoặc message bus, thay đổi phiên bản còn tác động tới những thông điệp đã được ghi trước đó và những consumer chưa được cập nhật.

Một event có thể được producer phát ra hôm nay, nằm trong broker vài giờ, được consumer xử lý sau đó, được đưa vào dead-letter queue rồi replay nhiều ngày sau, hoặc được dùng để backfill dữ liệu trong một đợt migration. Vì vậy, schema của event và message là một hợp đồng tồn tại lâu hơn một lần deploy.

**Schema evolution** là quá trình thay đổi cấu trúc hoặc ý nghĩa dữ liệu theo thời gian mà vẫn duy trì khả năng giao tiếp giữa các producer, consumer và phiên bản đang hoạt động. Một thay đổi chỉ an toàn khi các bên liên quan hiểu được dữ liệu mới, dữ liệu cũ và cách xử lý những trường hợp chưa biết.

Bài học này tập trung vào cách quản lý schema của:

- Domain event được phát sau khi một nghiệp vụ xảy ra.
- Message trong queue dùng cho xử lý bất đồng bộ.
- Command message yêu cầu một service thực hiện hành động.
- Event được lưu lâu dài để replay, audit hoặc dựng lại read model.
- Message đi qua nhiều service, topic, partition hoặc vùng triển khai.

Sau bài học, người học có thể:

1. Giải thích producer/consumer compatibility và schema evolution.
2. Phân biệt backward, forward và full compatibility.
3. Đánh giá tác động của thêm, xóa, đổi tên, đổi kiểu và đổi ý nghĩa field.
4. Thiết kế schema cho JSON, Avro và Protocol Buffers.
5. Dùng schema registry, data contract và contract test để kiểm soát thay đổi.
6. Lập thứ tự triển khai producer/consumer phù hợp với từng thay đổi.
7. Xử lý event cũ, replay, backfill, retry và dead-letter queue.
8. Xác định khi nào cần event version mới hoặc migration nhiều giai đoạn.
9. Kết hợp schema evolution với progressive delivery và rollback.

## 2. Schema là hợp đồng giữa producer và consumer

Producer tạo và gửi message. Consumer đọc message và diễn giải dữ liệu để thực hiện một hành động hoặc cập nhật trạng thái. Hai thành phần có thể được triển khai ở thời điểm khác nhau, bởi các nhóm khác nhau và trên các cluster khác nhau.

Ví dụ một service Order phát event OrderPlaced:

~~~json
{
  "eventId": "evt-10001",
  "eventType": "OrderPlaced",
  "occurredAt": "2026-11-30T10:15:00Z",
  "data": {
    "orderId": "ord-501",
    "customerId": "cus-81",
    "totalAmount": 1250000
  }
}
~~~

Consumer có thể dùng event này để:

- Trừ tồn kho.
- Gửi thông báo cho khách hàng.
- Tạo hóa đơn.
- Cập nhật báo cáo.
- Đồng bộ sang hệ thống phân tích.

Một thay đổi ở schema có thể ảnh hưởng nhiều consumer dù producer chỉ sửa một service. Nếu producer bắt đầu gửi totalAmount dưới dạng chuỗi, consumer đang parse số nguyên có thể lỗi. Nếu producer bỏ customerId, consumer gửi email có thể không còn đủ dữ liệu. Nếu totalAmount đổi đơn vị từ đồng sang nghìn đồng nhưng tên field giữ nguyên, message vẫn parse được nhưng kết quả nghiệp vụ sai.

Do đó, cần phân biệt:

- **Structural compatibility:** consumer có thể parse và đọc cấu trúc message hay không.
- **Semantic compatibility:** ý nghĩa của field, đơn vị đo, quy tắc nghiệp vụ và thời điểm phát event có còn giống nhau hay không.
- **Operational compatibility:** consumer có thể xử lý message trong điều kiện retry, replay, tải cao và phiên bản hỗn hợp hay không.

Schema registry thường kiểm tra được một phần tương thích cấu trúc. Nó không thể tự chứng minh ý nghĩa nghiệp vụ vẫn đúng.

## 3. Các loại thay đổi schema

### 3.1. Thêm field

Thêm field tùy chọn thường là thay đổi ít rủi ro nhất nếu consumer cũ bỏ qua field không biết và consumer mới có thể đọc message cũ khi field chưa tồn tại.

Ví dụ thêm currency:

~~~json
{
  "orderId": "ord-501",
  "totalAmount": 1250000,
  "currency": "VND"
}
~~~

Cần quyết định:

- Field có bắt buộc ngay khi phát hành không?
- Giá trị mặc định có thực sự đúng về nghiệp vụ không?
- Consumer cũ có từ chối field lạ không?
- Consumer mới có xử lý được message không có field này không?
- Producer có thể phát message với field null, thiếu field hoặc giá trị rỗng không?

Nếu consumer mới cần currency, không nên ngay lập tức phát field bắt buộc và giả định mọi event cũ đều có. Có thể triển khai theo nhiều bước: thêm field tùy chọn, cập nhật consumer để đọc cả message cũ, sau đó producer mới ghi field; cuối cùng mới cân nhắc yêu cầu field trong hợp đồng.

### 3.2. Xóa field

Xóa field có thể phá vỡ consumer cũ đang đọc field đó. Trước khi xóa, cần tìm tất cả consumer, dashboard, pipeline, replay job và data lake sử dụng field.

Một trình tự an toàn:

1. Đánh dấu field sắp ngừng sử dụng trong tài liệu và schema.
2. Cập nhật consumer để không còn phụ thuộc field.
3. Theo dõi telemetry xác nhận không còn consumer đang đọc.
4. Ngừng producer ghi field nếu cần.
5. Chờ hết thời gian retention, replay và backfill có thể dùng schema cũ.
6. Chỉ sau đó mới xóa field trong một thay đổi schema được kiểm tra.

Không nên xóa field chỉ vì service consumer chính đã được cập nhật. Một job phân tích chạy hàng tuần hoặc một consumer cũ ở cluster khác có thể vẫn cần field đó.

### 3.3. Đổi tên field

Đổi tên thường tương đương với xóa field cũ và thêm field mới. Một số format hỗ trợ alias hoặc cơ chế mapping, nhưng không nên giả định mọi serializer và consumer đều hiểu giống nhau.

Có thể dùng giai đoạn chuyển tiếp:

- Producer phát cả field cũ và mới.
- Consumer đọc field mới, fallback sang field cũ.
- Telemetry theo dõi tỷ lệ message còn thiếu field mới.
- Khi mọi consumer đã chuyển, producer ngừng phát field cũ.
- Sau cửa sổ tương thích, schema mới loại field cũ.

Nếu cả hai field cùng xuất hiện, phải định nghĩa rõ field nào là nguồn sự thật và cách xử lý khi giá trị khác nhau.

### 3.4. Đổi kiểu dữ liệu

Đổi kiểu có thể gây lỗi parse, mất độ chính xác hoặc thay đổi cách diễn giải.

Ví dụ:

- amount: integer → string.
- customerId: integer → UUID string.
- createdAt: epoch milliseconds → ISO-8601 timestamp.
- items: object → array.
- price: số tiền theo đồng → số tiền theo đơn vị nhỏ nhất.

Không nên coi một kiểu mới “rộng hơn” là luôn tương thích. Một consumer cũ có thể không hiểu kiểu mới; một consumer mới có thể không parse được message cũ. Với tiền tệ, timestamp và số lượng, phải định nghĩa rõ đơn vị, timezone, precision và quy tắc làm tròn.

Nếu thay đổi kiểu không thể tương thích, tạo field mới hoặc event version mới, chuyển consumer theo lộ trình và ngừng field cũ sau khi hết thời gian hỗ trợ.

### 3.5. Thay đổi enum hoặc tập giá trị

Thêm một giá trị enum có thể phá consumer dùng switch exhaustive hoặc từ chối giá trị không biết. Ví dụ trạng thái đơn hàng thêm ON_HOLD; consumer cũ chỉ biết CREATED, PAID, CANCELLED có thể lỗi.

Consumer nên có nhánh xử lý unknown value phù hợp, chẳng hạn lưu trạng thái chưa nhận diện, log cảnh báo và không thực hiện side effect sai. Tuy nhiên, không nên âm thầm chuyển unknown value thành một trạng thái nghiệp vụ khác.

Trước khi producer phát giá trị mới, xác nhận consumer liên quan đã được cập nhật để hiểu hoặc xử lý an toàn giá trị đó.

### 3.6. Đổi ý nghĩa mà không đổi cấu trúc

Đây là loại thay đổi nguy hiểm vì schema validation có thể vẫn thành công.

Ví dụ totalAmount trước đây là tổng tiền gồm thuế, sau đó đổi thành chưa gồm thuế. Hoặc occurredAt trước đây là thời điểm nghiệp vụ xảy ra, sau đó đổi thành thời điểm message được publish.

Tên field, kiểu dữ liệu và tính bắt buộc không thay đổi, nhưng consumer nhận kết quả khác. Cần coi thay đổi semantics là thay đổi hợp đồng. Hãy dùng field mới hoặc event type/version mới, ghi rõ định nghĩa và chuyển consumer có kiểm soát.

## 4. Backward, forward và full compatibility

Các thuật ngữ mô tả khả năng đọc message giữa schema của producer (writer) và consumer (reader). Cần luôn nêu rõ chiều đọc để tránh nhầm lẫn.

### 4.1. Backward compatibility

Schema mới có thể đọc dữ liệu được ghi bằng schema cũ.

Nói cách khác, consumer mới có thể đọc message cũ. Điều này quan trọng khi consumer được deploy trước producer: consumer mới cần xử lý được dữ liệu đang tồn tại trong broker hoặc dữ liệu cũ được replay.

Ví dụ, consumer mới thêm field currency nhưng cung cấp mặc định hợp lệ khi đọc message cũ chưa có field đó. Trong một số format như Avro, default trong reader schema tham gia vào quá trình resolve field.

### 4.2. Forward compatibility

Schema cũ có thể đọc dữ liệu được ghi bằng schema mới.

Nói cách khác, consumer cũ có thể tiếp tục đọc message mới. Điều này quan trọng khi producer được cập nhật trước consumer hoặc khi message mới được gửi trong lúc một số consumer vẫn đang chạy phiên bản cũ.

Ví dụ, producer thêm một field tùy chọn và consumer cũ bỏ qua field không biết. Điều này chỉ an toàn nếu format, serializer, parser và logic consumer thực sự cho phép unknown field.

### 4.3. Full compatibility

Full compatibility yêu cầu cả hai chiều:

- Consumer mới đọc được message cũ.
- Consumer cũ đọc được message mới.

Đây là mục tiêu hữu ích khi producer và consumer được phát hành độc lập, có thời gian chạy phiên bản hỗn hợp hoặc có nhiều nhóm cùng quản lý.

Tuy nhiên, full compatibility về cấu trúc không bảo đảm semantics, thứ tự xử lý hay side effect vẫn đúng. Vẫn cần contract test và kiểm tra nghiệp vụ.

### 4.4. Bảng tổng hợp

| Chế độ | Câu hỏi | Kịch bản hỗ trợ |
|---|---|---|
| Backward | Schema mới đọc dữ liệu cũ được không? | Consumer mới được triển khai trước producer; replay event cũ |
| Forward | Schema cũ đọc dữ liệu mới được không? | Producer mới phát trước khi mọi consumer được cập nhật |
| Full | Cả consumer mới và cũ đều đọc được dữ liệu của phía còn lại không? | Producer/consumer triển khai độc lập, mixed-version |
| None | Không kiểm tra compatibility | Chỉ dùng khi có kiểm soát khác và chấp nhận rủi ro rõ ràng |

Một số schema registry cung cấp chế độ BACKWARD_TRANSITIVE, FORWARD_TRANSITIVE hoặc FULL_TRANSITIVE. Khác biệt quan trọng là kiểm tra với schema gần nhất hay với toàn bộ lịch sử đã đăng ký. Hãy đọc định nghĩa của registry đang dùng; tên chế độ và mặc định có thể khác giữa sản phẩm.

### 4.5. Compatibility theo thời gian

Giả sử có ba phiên bản schema:

- V1: chỉ có orderId và amount.
- V2: thêm currency tùy chọn.
- V3: thêm taxAmount tùy chọn.

Một consumer V3 có thể đọc V1 nếu có cách xử lý field mới bị thiếu. Nhưng nếu V3 xóa amount hoặc đổi semantics của nó, replay V1 và rollback consumer có thể thất bại.

Nếu registry chỉ so V3 với V2, nó có thể không phát hiện một thay đổi làm hỏng V1. Với topic có retention dài hoặc consumer replay lịch sử, cần cân nhắc compatibility transitive và kiểm thử với các schema thực sự còn tồn tại trong dữ liệu.

## 5. Quy tắc thiết kế cho JSON, Avro và Protocol Buffers

Không có một quy tắc chung áp dụng y hệt cho mọi định dạng. Cơ chế resolve schema, xử lý field lạ, default và enum khác nhau.

### 5.1. JSON và JSON Schema

JSON linh hoạt, dễ đọc và thường được dùng cho REST event hoặc message. Tuy nhiên, consumer có thể parse JSON thành object rồi áp dụng validation nghiêm ngặt.

Ví dụ schema JSON đơn giản:

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["orderId", "amount"],
  "properties": {
    "orderId": {
      "type": "string"
    },
    "amount": {
      "type": "integer",
      "minimum": 0
    },
    "currency": {
      "type": "string",
      "default": "VND"
    }
  },
  "additionalProperties": true
}
~~~

Các điểm cần chú ý:

- Field tùy chọn nên không nằm trong required cho tới khi dữ liệu được bảo đảm.
- default trong JSON Schema chủ yếu là metadata cho validator/tool; không phải mọi validator tự động chèn giá trị mặc định vào payload.
- additionalProperties: false có thể khiến consumer hoặc validator từ chối field mới. Điều này làm thay đổi additive trở thành breaking đối với thành phần kiểm tra nghiêm ngặt.
- null khác với field bị thiếu. Nếu muốn chấp nhận null, schema phải cho phép rõ ràng.
- Thay đổi type, enum, required hoặc constraint có thể làm message cũ/mới không hợp lệ.
- Consumer nên xử lý unknown field có chủ đích và không dựa vào thứ tự property trong JSON.

Nếu dùng JSON Schema để kiểm tra compatibility, cần biết công cụ so sánh schema áp dụng quy tắc nào. Không tự suy ra rằng mọi thay đổi optional field đều được mọi registry chấp nhận.

### 5.2. Avro

Avro lưu schema riêng và dùng writer schema cùng reader schema để resolve dữ liệu. Cơ chế resolution cho phép một số thay đổi như thêm field có default trong reader schema hoặc bỏ qua field writer không còn được reader dùng.

Ví dụ schema Avro:

~~~json
{
  "type": "record",
  "name": "OrderPlaced",
  "namespace": "com.example.events",
  "fields": [
    {
      "name": "orderId",
      "type": "string"
    },
    {
      "name": "amount",
      "type": "long"
    },
    {
      "name": "currency",
      "type": "string",
      "default": "VND"
    }
  ]
}
~~~

Điểm quan trọng:

- Thêm field vào reader schema cần default nếu muốn đọc record cũ không có field đó.
- Reader có thể bỏ qua field trong writer schema mà reader không cần.
- Đổi tên field cần alias hoặc kế hoạch chuyển tiếp; không nên chỉ đổi tên trực tiếp.
- Thay đổi kiểu chỉ tương thích trong một số trường hợp promotion được Avro hỗ trợ; cần kiểm tra chính xác cặp kiểu.
- Default phải có kiểu và giá trị hợp lệ theo schema.
- Đổi namespace hoặc record name có thể ảnh hưởng resolution.

Cần kiểm thử cả chiều writer V1 → reader V2 và writer V2 → reader V1 nếu hệ thống yêu cầu full compatibility.

### 5.3. Protocol Buffers

Protocol Buffers (Protobuf) dùng field number trong wire format. Field number là định danh quan trọng của field; tên field chủ yếu phục vụ source code và JSON mapping.

Ví dụ:

~~~protobuf
syntax = "proto3";

message OrderPlaced {
  string order_id = 1;
  int64 amount_minor = 2;
  string currency = 3;

  reserved 4;
  reserved "legacy_note";
}
~~~

Quy tắc quan trọng:

- Không đổi field number của field đã phát hành.
- Không tái sử dụng field number đã xóa; dùng reserved.
- Nên reserve cả tên field đã xóa để tránh vô tình tái sử dụng trong JSON/text mapping.
- Thêm field mới với number mới thường là additive ở wire format, nhưng consumer cũ và logic nghiệp vụ vẫn phải xử lý phù hợp.
- Thay đổi field type hoặc wire type có thể gây lỗi hoặc diễn giải sai; không tự ý đổi kiểu.
- Thay đổi repeated, optional, oneof hoặc map cần kiểm tra semantics và generated code.
- Khi thêm enum value, consumer cũ phải xử lý unknown numeric value an toàn.
- Không dựa vào việc unknown fields được giữ nguyên qua mọi bước parse/serialize, đặc biệt khi message bị chuyển qua JSON hoặc runtime khác.

Trong proto3, scalar field có thể có semantics presence khác nhau tùy cách khai báo và phiên bản language feature. Nếu cần phân biệt “không gửi field” với “gửi giá trị mặc định”, hãy dùng presence rõ ràng như optional hoặc một cấu trúc phù hợp, rồi kiểm thử generated code của ngôn ngữ sử dụng.

### 5.4. So sánh nhanh

| Đặc điểm | JSON / JSON Schema | Avro | Protobuf |
|---|---|---|---|
| Định danh field | Tên property | Tên field và schema resolution | Field number |
| Field mới | Tùy validator và consumer | Reader default quan trọng | Number mới; kiểm tra consumer |
| Xóa field | Consumer có thể cần field cũ | Reader/writer resolution có quy tắc riêng | Reserve number và tên |
| Đổi tên | Thường là remove + add | Alias có thể hỗ trợ | Wire number giữ nguyên; source/JSON name có tác động |
| Unknown field | Parser thường có thể giữ/loại tùy implementation | Theo schema resolution | Binary runtime thường có thể giữ, nhưng không dựa vào điều đó qua mọi chuyển đổi |
| Kiểm soát schema | JSON Schema validator/registry | Avro schema + registry | .proto, compiler và registry |

Chọn format theo nhu cầu hệ thống, nhưng mọi format đều cần quy trình versioning, compatibility check, test producer/consumer và quản lý replay.

## 6. Schema Registry và data contract

### 6.1. Schema Registry làm gì?

Schema Registry là nơi lưu và quản lý các schema đã đăng ký, phiên bản schema, subject hoặc phạm vi áp dụng, cùng quy tắc compatibility. Producer hoặc consumer có thể dùng schema ID để encode/decode message theo định dạng được hỗ trợ.

Một registry có thể giúp:

- Ngăn producer đăng ký schema phá vỡ compatibility đã chọn.
- Cấp ID cho schema và quản lý lịch sử.
- Cho consumer lấy schema phù hợp để giải mã message.
- Theo dõi schema đang được dùng bởi topic hoặc subject.
- Áp dụng quy trình review và quyền đăng ký schema.

Registry không tự bảo đảm:

- Producer phát event đúng thời điểm nghiệp vụ.
- Consumer xử lý semantics đúng.
- Không có duplicate event.
- Dữ liệu cũ đã được backfill.
- Mọi consumer đã nâng cấp.
- Không có message được ghi bởi một producer bỏ qua registry.
- Rollback an toàn với dữ liệu đã phát.

Do đó, registry là một lớp kiểm soát trong data contract, không phải toàn bộ giải pháp.

### 6.2. Subject và phạm vi compatibility

Một schema registry có thể gắn schema với subject theo topic, record name hoặc chiến lược đặt tên. Phạm vi subject ảnh hưởng tới việc những schema nào được so sánh với nhau.

Ví dụ, nếu hai event type khác nhau dùng chung một topic, dùng một subject chung có thể làm compatibility check quá chặt hoặc không phản ánh đúng hợp đồng từng event. Ngược lại, tạo subject quá nhỏ có thể bỏ sót tương tác giữa các event trong cùng domain.

Hãy xác định:

- Event type nào có schema riêng.
- Topic nào chứa nhiều event type.
- Producer nào có quyền đăng ký schema.
- Consumer nào được phép dùng schema version nào.
- Retention/replay window cần giữ schema trong bao lâu.
- Compatibility mode nào áp dụng cho subject.

### 6.3. Kiểm tra schema trong CI/CD

Pipeline nên kiểm tra schema trước khi artifact được phát hành:

1. Lint schema và kiểm tra quy ước naming.
2. So sánh với schema đang đăng ký theo compatibility mode.
3. Chạy test serialize/deserialize.
4. Chạy compatibility matrix giữa producer/consumer versions được hỗ trợ.
5. Chạy contract test cho các event quan trọng.
6. Kiểm tra migration, replay và default values.
7. Đóng gói schema version/ID cùng release metadata.
8. Chỉ cho phép publish sau khi các bước bắt buộc đạt.

Một thay đổi schema phá compatibility có thể được chấp nhận nếu tạo event type/version mới và có migration plan rõ ràng. Không nên tắt compatibility check để làm pipeline xanh mà không ghi nhận ngoại lệ và người phê duyệt.

### 6.4. Ví dụ policy khai báo

Đoạn YAML dưới đây là policy minh họa, không phải cấu hình chuẩn của một registry cụ thể:

~~~yaml
eventContract:
  subject: orders.OrderPlaced
  format: avro
  compatibility: BACKWARD_TRANSITIVE
  owners:
    producer: order-service
    consumers:
      - inventory-service
      - billing-service
      - analytics-pipeline
  retention:
    replayWindowDays: 30
  requiredChecks:
    - schemaLint
    - compatibilityCheck
    - producerConsumerContractTest
    - replayFixtureTest
~~~

Tên compatibility mode, subject và cấu hình retention phải được ánh xạ sang công cụ thật. Giữ danh sách consumer được biết và owner cập nhật để review không chỉ dựa vào registry.

## 7. Envelope, event type và schema version

### 7.1. Tách envelope khỏi payload

Envelope chứa metadata chung để định tuyến, truy vết và quản lý vòng đời event. Payload chứa dữ liệu nghiệp vụ riêng của event.

Một envelope có thể gồm:

~~~json
{
  "eventId": "evt-10001",
  "eventType": "OrderPlaced",
  "schemaVersion": 2,
  "occurredAt": "2026-11-30T10:15:00Z",
  "producer": "order-service",
  "aggregateId": "ord-501",
  "traceId": "trace-example",
  "data": {
    "orderId": "ord-501",
    "amountMinor": 1250000,
    "currency": "VND"
  }
}
~~~

Các trường metadata cần có semantics rõ ràng:

- eventId: định danh duy nhất của một event để deduplicate.
- eventType: loại sự kiện nghiệp vụ, không nên dùng tên class nội bộ dễ thay đổi.
- schemaVersion: phiên bản hợp đồng payload hoặc event theo quy ước đã thống nhất.
- occurredAt: thời điểm nghiệp vụ xảy ra, khác với thời điểm broker nhận message.
- producer: service phát event.
- aggregateId: định danh đối tượng nghiệp vụ nếu phù hợp.
- traceId: nối event với trace của luồng xử lý.
- data: payload theo schema của event type.

Không phải hệ thống nào cũng cần mọi field. Hãy giữ envelope ổn định và không đưa dữ liệu cá nhân hoặc bí mật vào metadata nếu không cần thiết.

### 7.2. Schema ID khác event version

Một schema registry có thể cấp schema ID cho từng schema được đăng ký. Schema ID phục vụ việc tìm schema để giải mã; nó không nhất thiết là version nghiệp vụ của event.

Ví dụ, cùng một event type có thể có schema ID mới khi thêm field tùy chọn. Nhưng điều đó không bắt buộc event semantics đã chuyển sang một major version. Ngược lại, một thay đổi semantics phá hợp đồng có thể cần event type hoặc version mới dù cấu trúc JSON trông tương tự.

Cần phân biệt:

- **Schema ID:** định danh schema trong registry.
- **Schema revision/version:** thứ tự thay đổi schema theo registry.
- **Event type:** loại sự kiện nghiệp vụ.
- **Event contract version:** phiên bản semantics/hợp đồng mà consumer hiểu.

Quy ước phải được tài liệu hóa để producer và consumer không nhầm schema ID với version của event.

### 7.3. Khi nào cần event version mới?

Có thể giữ cùng event type và schema evolution khi thay đổi additive, semantics không đổi và consumer được thiết kế tương thích.

Cân nhắc event version mới khi:

- Thay đổi ý nghĩa field.
- Đổi đơn vị hoặc quy tắc tính toán.
- Thay đổi aggregate boundary hoặc ý nghĩa event.
- Xóa hoặc đổi tên field mà không thể có giai đoạn tương thích.
- Thay đổi cấu trúc khiến consumer cũ không thể xử lý an toàn.
- Cần một lộ trình chuyển đổi rõ ràng giữa hai hợp đồng.

Tránh tăng version cho mọi field bổ sung nhỏ nếu schema registry và compatibility policy đã quản lý được. Ngược lại, không giữ version cũ chỉ để tránh thay đổi topic khi semantics đã khác.

## 8. Trình tự triển khai producer và consumer

Trình tự triển khai phải dựa trên chiều compatibility và cách hệ thống xử lý dữ liệu cũ/mới. Không có quy tắc “consumer luôn trước” hoặc “producer luôn trước” cho mọi thay đổi.

### 8.1. Thêm field tùy chọn: consumer-first

Giả sử producer V1 gửi:

~~~json
{
  "orderId": "ord-501",
  "amount": 1250000
}
~~~

Producer V2 sẽ thêm currency. Consumer mới cần hỗ trợ cả message cũ thiếu field và message mới có field.

Trình tự:

1. Đăng ký schema mới và xác nhận backward compatibility theo policy.
2. Deploy consumer V2 có thể đọc cả message cũ và message mới.
3. Xác nhận consumer V2 chạy ổn với dữ liệu hiện tại.
4. Deploy producer V2 bắt đầu ghi currency.
5. Theo dõi tỷ lệ message có field mới và lỗi consumer.
6. Sau khi hết thời gian hỗ trợ, cân nhắc yêu cầu field hoặc dọn logic fallback.

Đây là consumer-first vì consumer mới cần sẵn sàng trước khi producer bắt đầu phát field mới. Nếu producer phát trước, consumer cũ có thể từ chối hoặc xử lý sai message.

### 8.2. Ngừng sử dụng field: consumer và producer theo nhiều giai đoạn

Giả sử muốn loại bỏ customerName vì consumer sẽ tra cứu thông tin từ một service khác.

Trình tự:

1. Consumer được cập nhật để không còn phụ thuộc customerName.
2. Theo dõi logs/telemetry và xác nhận mọi consumer đã chuyển.
3. Producer ngừng ghi customerName, nhưng schema có thể vẫn cho phép field.
4. Chờ hết retention/replay/backfill window và kiểm tra các consumer cũ.
5. Xóa field khỏi schema trong thay đổi riêng nếu policy cho phép.

Không xóa field trước khi mọi consumer, kể cả batch job và data pipeline, đã ngừng phụ thuộc.

### 8.3. Producer-first khi forward compatibility đã được chứng minh

Có trường hợp producer cần phát một field mới trước khi consumer được deploy. Điều này chỉ an toàn nếu consumer cũ có thể đọc message mới và bỏ qua field đó, hoặc có một routing/compatibility layer phù hợp.

Ví dụ, producer thêm một field optional mà tất cả consumer cũ đều bỏ qua unknown field. Khi đó có thể phát producer trước, rồi cập nhật consumer để sử dụng field mới.

Phải chứng minh bằng test với binary/schema consumer cũ. Không giả định mọi parser đều tolerant.

### 8.4. Thay đổi phá compatibility

Nếu thay đổi không thể tương thích hai chiều, không phát trực tiếp schema mới lên cùng contract mà consumer cũ đang dùng.

Các lựa chọn:

- Tạo event type/version mới.
- Tạo topic mới cho contract mới.
- Dùng adapter hoặc translator giữa schema cũ và mới.
- Dual-read trong consumer để hiểu hai dạng.
- Dual-publish có kiểm soát nếu cần, kèm event ID và deduplication.
- Chạy migration/replay để chuyển dữ liệu lịch sử nếu nghiệp vụ yêu cầu.

Dual-publish có thể tạo duplicate hoặc sai thứ tự nếu hai topic không đồng bộ. Cần xác định nguồn sự thật, idempotency, partition key và quy trình dừng publish bản cũ.

## 9. Replay, retention, backfill và dead-letter queue

### 9.1. Message cũ có thể quay lại sau khi schema đã thay đổi

Event broker thường giữ message theo retention policy. Consumer có thể reset offset để replay; batch job có thể đọc lại object storage; dead-letter queue có thể được redrive sau khi sửa lỗi. Vì vậy, schema cũ cần được hỗ trợ lâu hơn thời điểm producer ngừng phát nó.

Cần quản lý:

- Thời gian retention của topic.
- Thời gian lưu DLQ.
- Kho lưu event/archive.
- Thời gian có thể backfill hoặc replay.
- Các consumer group còn dùng dữ liệu cũ.
- Schema registry retention và khả năng lấy lại schema ID.

Không xóa schema cũ khỏi registry chỉ vì producer hiện tại đã dùng schema mới. Nếu message cũ vẫn tồn tại, consumer cần schema để giải mã.

### 9.2. Replay cần idempotency

Replay có thể gửi cùng event tới consumer nhiều lần. Consumer cần có cơ chế xử lý lặp an toàn:

- Lưu eventId đã xử lý hoặc khóa idempotency tương đương.
- Dùng transaction hoặc inbox pattern để tránh ghi dữ liệu nhiều lần.
- Với side effect ngoài database, dùng idempotency key ở API đích hoặc outbox/inbox.
- Giữ nguyên event ID khi replay cùng một event; nếu tạo event mới từ quá trình backfill, định nghĩa ID và nguồn gốc riêng.

Không nên tạo ID mới mỗi lần replay một event cũ nếu consumer dùng ID để deduplicate.

### 9.3. Upcaster và adapter

Khi consumer cần xử lý nhiều schema cũ, có thể dùng upcaster để chuyển payload cũ sang model nội bộ mới trước khi xử lý nghiệp vụ.

Ví dụ:

- V1 có amount.
- V2 có amountMinor và currency.
- Upcaster V1 có thể ánh xạ amount sang amountMinor và gán currency theo quy tắc đã xác nhận.

Không được tự đặt default nếu không biết semantics lịch sử. Nếu dữ liệu V1 không ghi currency, chỉ có thể gán VND khi hợp đồng cũ thực sự bảo đảm amount luôn là VND.

Upcaster nên có version, test fixture cho từng schema cũ và metric về số event được chuyển đổi. Với thay đổi semantics không thể suy ra, cần xử lý riêng hoặc yêu cầu backfill có nguồn dữ liệu xác thực.

### 9.4. Dead-letter queue

DLQ lưu message không thể xử lý sau số lần retry hoặc theo chính sách lỗi. Khi redrive:

1. Xác định lỗi do schema, dữ liệu, dependency hay business validation.
2. Ghi nhận schema ID/version của message.
3. Xác nhận consumer mới hỗ trợ schema đó.
4. Sửa dữ liệu hoặc adapter nếu cần và có kiểm soát.
5. Replay với giới hạn tốc độ.
6. Theo dõi duplicate, ordering và side effect.
7. Ghi lại số message thành công/thất bại sau redrive.

Không redrive toàn bộ DLQ ngay sau deploy nếu chưa biết nguyên nhân lỗi và sức chịu tải của consumer.

## 10. Partition key, ordering và semantics của message

Schema thay đổi có thể làm thay đổi partitioning hoặc thứ tự xử lý nếu key hoặc serialization của key thay đổi.

Ví dụ, trước đây partition key là orderId, sau đó đổi sang customerId. Các event của cùng một order có thể đi tới partition khác nhau so với trước, làm thay đổi bảo đảm ordering. Với hệ thống cần thứ tự theo aggregate, điều này có thể gây trạng thái sai.

Cần kiểm tra:

- Key có thay đổi kiểu hoặc cách serialize không?
- Các event cùng aggregate có còn vào cùng partition không?
- Consumer có giả định thứ tự theo key không?
- Repartition hoặc tăng partition count có ảnh hưởng ordering không?
- Retry/replay có giữ partition key và sequence không?
- Có event đến trễ hoặc trùng không?

Schema payload và message key là hai hợp đồng liên quan nhưng khác nhau. Đừng chỉ validate payload rồi bỏ qua key.

## 11. Event schema không thay thế data contract

Một data contract mô tả nhiều hơn cấu trúc field. Nó có thể bao gồm:

- Owner producer và consumer.
- Mục đích và semantics của event.
- Tần suất và độ trễ phát hành.
- Schema format và compatibility mode.
- Quy tắc nullability, đơn vị, timezone và enum.
- Partition key, ordering và delivery semantics.
- Retention, replay và DLQ.
- Quyền truy cập, dữ liệu nhạy cảm và chính sách lưu trữ.
- SLA/SLO cho publish và consume.
- Quy trình deprecation và thông báo breaking change.

Ví dụ, occurredAt cần nói rõ đây là thời điểm nghiệp vụ xảy ra hay thời điểm service publish event. amountMinor cần ghi đơn vị là đơn vị tiền nhỏ nhất của currency. customerId cần mô tả phạm vi duy nhất và cách xử lý dữ liệu đã xóa.

Một schema hợp lệ về cú pháp nhưng không có semantics rõ ràng vẫn là một contract yếu.

### 11.1. Quy tắc quản lý dữ liệu nhạy cảm

Không thêm email, số điện thoại, token hoặc thông tin cá nhân vào event chỉ vì consumer thấy tiện. Event có thể được lưu trong broker, archive, DLQ và data lake lâu hơn dữ liệu nguồn.

Trước khi thêm field nhạy cảm:

- Xác định mục đích và consumer thực sự cần.
- Kiểm tra quyền truy cập topic và archive.
- Định nghĩa retention, masking hoặc encryption.
- Xác định cách xử lý khi người dùng yêu cầu xóa dữ liệu.
- Tránh đưa secret hoặc credential vào event.
- Ghi data classification vào contract.

Schema compatibility không thể thay thế privacy review hoặc access control.

## 12. Quy trình thay đổi schema trong CI/CD

Một quy trình phát hành schema có thể gồm:

~~~mermaid
flowchart TD
    A["Đề xuất thay đổi schema"] --> B["Review semantics và data contract"]
    B --> C["Lint và validate schema"]
    C --> D["Compatibility check với lịch sử"]
    D --> E["Contract test producer/consumer"]
    E --> F["Test replay với fixture cũ"]
    F --> G{"Có breaking change?"}
    G -->|Không| H["Deploy consumer tương thích"]
    H --> I["Deploy producer theo thứ tự phù hợp"]
    I --> J["Quan sát metric và DLQ"]
    G -->|Có| K["Tạo version/topic hoặc adapter"]
    K --> L["Migration và dual-read/publish có kiểm soát"]
    L --> J
    J --> M["Deprecate schema cũ sau retention window"]
~~~

### 12.1. Các bước review

1. Ghi mục đích thay đổi và consumer bị ảnh hưởng.
2. Phân loại thay đổi: additive, removal, rename, type, enum hay semantic.
3. Xác định backward/forward/full compatibility cần thiết.
4. Kiểm tra với schema mới nhất và lịch sử còn được replay.
5. Viết fixture cho message cũ và mới.
6. Chạy producer/consumer contract test.
7. Kiểm tra key, ordering, retention, DLQ và replay.
8. Xác định thứ tự deploy và rollback/roll-forward.
9. Gắn schema version/ID vào release record.
10. Theo dõi metric sau phát hành và ghi nhận deprecation date.

### 12.2. Chỉ số sau phát hành

| Nhóm | Chỉ số | Ý nghĩa |
|---|---|---|
| Producer | Publish success, serialization error | Producer có tạo message hợp lệ không? |
| Consumer | Deserialization error, schema resolution error | Consumer có đọc được schema mới/cũ không? |
| Broker | Lag, throughput, retention usage | Message có được xử lý kịp không? |
| Retry/DLQ | Retry count, DLQ rate, redrive success | Có message bị lỗi lặp không? |
| Business | Event-to-state consistency, duplicate side effect | Consumer có tạo trạng thái đúng không? |
| Contract | Schema version distribution | Producer nào còn phát schema cũ? |

Metric cần được phân đoạn theo topic, event type, schema ID/version, producer release và consumer group. Tránh dùng label có cardinality quá cao như event ID.

## 13. Ví dụ migration: thêm currency vào OrderPlaced

### 13.1. Trạng thái ban đầu

V1:

~~~json
{
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "data": {
    "orderId": "ord-501",
    "amount": 1250000
  }
}
~~~

Trong contract V1, amount luôn tính bằng VND. Consumer billing và analytics đang dựa vào quy tắc này.

### 13.2. Mục tiêu

V2 hỗ trợ nhiều currency. Thêm currency và chuẩn hóa field amount thành amountMinor, với semantics là số nguyên theo đơn vị tiền nhỏ nhất của currency.

Vì amount và amountMinor không có cùng semantics trên mọi currency, không đổi tên hoặc đổi nghĩa trực tiếp mà không có migration.

### 13.3. Lộ trình an toàn

**Giai đoạn 1 — Chuẩn bị consumer**

- Cập nhật consumer để đọc V1 và V2.
- Nếu V2 chưa có currency trong một số event chuyển tiếp, fallback chỉ được dùng khi nguồn dữ liệu bảo đảm VND.
- Thêm contract test với fixture V1 và V2.
- Deploy consumer trước.

**Giai đoạn 2 — Producer phát schema chuyển tiếp**

- Producer tiếp tục phát V1 hoặc phát payload chuyển tiếp có cả field cũ và field mới.
- Ghi currency: "VND" và amountMinor với giá trị đã xác minh.
- Không phát dữ liệu đa tiền tệ cho tới khi consumer và downstream hỗ trợ.
- Theo dõi consumer xử lý được event mới.

**Giai đoạn 3 — Mở rộng producer**

- Bật phát V2 cho một ring producer hoặc một tập tenant phù hợp.
- Xác minh currency và amount theo nghiệp vụ.
- Kiểm tra downstream report, invoice và reconciliation.
- Mở rộng khi guardrail đạt.

**Giai đoạn 4 — Deprecate V1**

- Xác nhận không còn consumer phụ thuộc amount.
- Chờ hết retention/replay window hoặc bảo đảm upcaster V1.
- Ngừng phát field cũ hoặc chuyển sang event contract V2 riêng.
- Chỉ xóa logic tương thích cũ khi đã kiểm chứng.

### 13.4. Ví dụ V2

~~~json
{
  "eventType": "OrderPlaced",
  "schemaVersion": 2,
  "data": {
    "orderId": "ord-501",
    "amountMinor": 1250000,
    "currency": "VND"
  }
}
~~~

Ví dụ này dùng cùng con số khi currency là VND và đơn vị nhỏ nhất là đồng. Với currency có đơn vị nhỏ nhất khác, consumer phải dùng currency metadata để diễn giải đúng. Không được hardcode giả định mọi currency có cùng số chữ số thập phân.

## 14. Rollback khi schema mới đã được phát ra

Rollback application không tự xóa message mới khỏi broker. Nếu producer V2 đã phát event V2, consumer rollback về V1 có thể không đọc được event đó.

Trước khi rollback, cần trả lời:

- Producer có thể ngừng phát schema mới ngay không?
- Consumer cũ có đọc được message mới không?
- Message mới có còn trong topic, DLQ hoặc archive không?
- Database/read model đã cập nhật theo semantics mới chưa?
- Có thể roll forward consumer để hỗ trợ cả hai schema không?
- Có cần adapter/upcaster để chuyển message mới về model cũ không?
- Có side effect nào đã xảy ra và không thể hoàn tác không?

### 14.1. Quy tắc rollback

- Nếu schema mới backward compatible và consumer cũ có thể đọc message mới theo forward compatibility đã kiểm chứng, có thể rollback producer hoặc consumer theo runbook.
- Nếu consumer cũ không đọc được message mới, không đưa consumer cũ trở lại trước khi xử lý message mới; ưu tiên roll forward consumer tương thích hoặc dùng adapter.
- Nếu semantics đã thay đổi hoặc dữ liệu mới không thể diễn giải theo V1, rollback binary có thể không an toàn; cần roll forward hoặc phục hồi dữ liệu theo nghiệp vụ.
- Giữ schema cũ trong registry cho tới khi không còn message cần giải mã.
- Không xóa topic hoặc reset offset để che lỗi schema.

Một rollback an toàn cần bao gồm code, schema, message tồn đọng, consumer offsets, DLQ và dữ liệu đã ghi.

## 15. Bài thực hành: thêm field và thay đổi semantics của event

### Mục tiêu

Mô phỏng thay đổi schema của OrderPlaced từ V1 sang V2. Người học phải xác định compatibility, triển khai producer/consumer theo thứ tự, kiểm thử message cũ/mới và diễn tập rollback.

### Chuẩn bị

- Một producer Order V1.
- Một consumer Billing V1.
- Một broker hoặc queue thử nghiệm.
- Một schema registry hoặc bộ validator trong CI.
- Fixture message V1 và V2.
- Một DLQ hoặc cơ chế lưu message lỗi.
- Dashboard/log ghi schema version, producer release và consumer group.
- Một môi trường có thể replay message cũ.

### Nhiệm vụ

1. Ghi lại schema V1 và liệt kê consumer đang sử dụng từng field.
2. Đề xuất thêm field tùy chọn currency; xác định default có hợp lệ hay không.
3. Chọn compatibility mode và giải thích chiều đọc cần bảo vệ.
4. Chạy compatibility check với schema V1.
5. Cập nhật consumer để đọc message thiếu hoặc có currency; chạy fixture test.
6. Deploy consumer mới và xác minh xử lý event V1.
7. Cập nhật producer để phát currency; bắt đầu với một nhóm thử nghiệm.
8. Xác minh consumer xử lý event V2, theo dõi deserialize error, lag và DLQ.
9. Thử một consumer cũ với message V2 để kiểm tra forward compatibility.
10. Thử thêm một enum value mới và quan sát cách consumer xử lý unknown value.
11. Replay fixture V1 qua consumer mới; xác nhận kết quả nghiệp vụ.
12. Diễn tập rollback producer trong khi message V2 vẫn còn trong broker.
13. Viết kế hoạch deprecation field cũ và thời điểm có thể xóa schema V1.

### Bảng ghi kết quả

| Kiểm thử | Schema writer | Schema reader | Kết quả | Ghi chú |
|---|---|---|---|---|
| Consumer mới đọc event cũ | V1 | V2 |  |  |
| Consumer cũ đọc event mới | V2 | V1 |  |  |
| Consumer mới đọc event mới | V2 | V2 |  |  |
| Replay fixture lịch sử | V1 | Consumer hiện tại |  |  |
| Unknown enum value | V2 | Consumer cũ |  |  |
| Rollback producer, message V2 còn tồn tại | V2 | Consumer rollback |  |  |

### Câu hỏi phân tích

- Thêm field tùy chọn có luôn backward và forward compatible không? Điều gì phụ thuộc parser hoặc registry?
- Vì sao default trong JSON Schema không nhất thiết tự chèn giá trị vào payload?
- Avro reader cần default trong tình huống nào?
- Vì sao Protobuf không được tái sử dụng field number đã xóa?
- Nếu một consumer cũ từ chối unknown enum value, thứ tự deploy cần thay đổi ra sao?
- Vì sao replay yêu cầu giữ schema cũ lâu hơn thời điểm producer ngừng phát?
- Nếu đổi semantics amount mà giữ kiểu integer, registry có phát hiện được không?
- Rollback producer có đủ khi message V2 vẫn còn trong broker không?
- Khi nào cần event version mới hoặc topic mới?

### Tiêu chí hoàn thành

- Có danh sách producer/consumer và field dependency.
- Phân loại được thay đổi schema và compatibility mode.
- Có test writer/reader cho dữ liệu cũ và mới.
- Có thứ tự deploy consumer/producer dựa trên compatibility.
- Replay và DLQ được kiểm tra với schema lịch sử.
- Có event ID/idempotency để bảo vệ xử lý lặp.
- Rollback được diễn tập khi message mới còn tồn tại.
- Có kế hoạch deprecation và thời điểm xóa schema cũ dựa trên retention.

## 16. Checklist trước khi phát hành schema mới

- [ ] Xác định owner producer và toàn bộ consumer đã biết.
- [ ] Ghi semantics, đơn vị, timezone, nullability và enum values.
- [ ] Phân loại thay đổi: add, remove, rename, type, enum hoặc semantic.
- [ ] Chọn backward/forward/full compatibility phù hợp.
- [ ] Kiểm tra schema mới với schema gần nhất và lịch sử cần replay.
- [ ] JSON Schema không vô tình từ chối unknown fields hoặc null.
- [ ] Avro reader defaults/aliases đã được kiểm tra.
- [ ] Protobuf field number cũ không bị đổi hoặc tái sử dụng.
- [ ] Producer và consumer contract tests chạy với fixture cũ/mới.
- [ ] Message key, partitioning và ordering không bị thay đổi ngoài dự kiến.
- [ ] Consumer đã sẵn sàng trước khi producer phát dạng mới nếu cần.
- [ ] Retention, DLQ, archive và replay còn lấy được schema cũ.
- [ ] Event ID và idempotency bảo vệ replay/retry.
- [ ] Có telemetry theo event type, schema version, producer và consumer group.
- [ ] Có kế hoạch pause, rollback hoặc roll forward.
- [ ] Có thời hạn deprecation và điều kiện xóa schema cũ.
- [ ] Data privacy, access control và retention đã được xem xét.

## 17. Tự đánh giá

Người học hoàn thành bài khi có thể đánh giá một thay đổi schema theo góc nhìn của cả writer và reader, xác định dữ liệu cũ/mới có thể được đọc theo chiều nào và chọn thứ tự triển khai phù hợp. Người học phải hiểu rằng schema validation không phát hiện mọi thay đổi semantics, registry không thay thế contract test và rollback application không xóa message đã phát ra.

**Sai lầm cần tránh:** xóa field trước khi mọi consumer ngừng dùng; đổi kiểu hoặc đơn vị mà giữ tên field; giả định unknown field luôn được chấp nhận; tái sử dụng Protobuf field number; xóa schema cũ khi message còn retention; replay mà không có idempotency; hoặc rollback consumer cũ trong khi broker còn message mới không tương thích.

Kết quả cuối cùng là một quy trình schema evolution có data contract, compatibility mode, test writer/reader, thứ tự triển khai, replay plan và runbook rollback. Nhờ đó, producer và consumer có thể được phát hành độc lập mà vẫn xử lý đúng các message tồn tại qua nhiều phiên bản.

