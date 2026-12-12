# Avro và chính sách tương thích trong Schema Registry

## 1. Mục tiêu và bối cảnh

Trong hệ thống Java/Spring dùng Kafka, producer và consumer thường được triển khai ở các thời điểm khác nhau. Producer mới có thể gửi message trong khi consumer cũ vẫn đang chạy; consumer mới cũng có thể đọc lại dữ liệu đã được ghi từ nhiều ngày hoặc nhiều phiên bản trước. Nếu cấu trúc message thay đổi mà không có quy tắc tương thích, lỗi có thể chỉ xuất hiện khi một service deserialize record thật.

**Apache Avro** là định dạng dữ liệu có schema, thường dùng để serialize message thành dạng nhị phân nhỏ gọn. **Schema Registry** lưu trữ và quản lý các phiên bản schema, cấp định danh schema và kiểm tra thay đổi theo chính sách tương thích. Trong hệ sinh thái Confluent, KafkaAvroSerializer/KafkaAvroDeserializer kết hợp với Schema Registry để producer và consumer trao đổi record Avro có version.

Bài thuộc chương **Đặc tả và lược đồ** của module **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING**. Module thực hành tự động hóa contract testing trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract, từ consumer interaction đến provider verification, sinh stub, cô lập dữ liệu, quản lý phiên bản hợp đồng và CI/CD.

Trọng tâm của bài là Avro writer schema và reader schema; Schema Registry subject, version và schema ID; các chế độ BACKWARD, FORWARD, FULL và biến thể TRANSITIVE; ảnh hưởng của add/remove field, default, union, enum và type promotion; cấu hình Java/Spring Kafka; kiểm tra compatibility trong CI và rollout producer/consumer an toàn.

Sau bài học, bạn có thể chọn compatibility policy dựa trên cách dữ liệu được đọc và replay, thay đổi Avro schema có kiểm soát, và hiểu rõ giới hạn của việc chỉ dựa vào một lần đăng ký schema thành công.

## 2. Avro schema mô tả cấu trúc dữ liệu như thế nào?

Avro schema thường được biểu diễn bằng JSON. Schema có thể mô tả primitive type, record, enum, array, map, union và logical type.

Ví dụ event OrderCreated:

~~~json
{
  "type": "record",
  "name": "OrderCreated",
  "namespace": "com.acme.events",
  "fields": [
    {"name": "eventId", "type": "string"},
    {"name": "orderId", "type": "string"},
    {"name": "status", "type": "string"},
    {
      "name": "occurredAt",
      "type": {
        "type": "long",
        "logicalType": "timestamp-millis"
      }
    },
    {
      "name": "note",
      "type": ["null", "string"],
      "default": null
    }
  ]
}
~~~

Một schema record có type=record, name và namespace để định danh kiểu Avro, fields là danh sách field và type, logicalType để diễn giải một primitive theo semantics cao hơn, và default là giá trị reader dùng khi writer schema không có field tương ứng.

Avro không phải JSON Schema. JSON là cách viết schema và có thể là dạng hiển thị payload, nhưng record Avro thường được serialize thành binary encoding. Không nên lấy JSON example rồi cho rằng byte stream trên Kafka cũng là JSON text.

## 3. Writer schema và reader schema

Khi producer serialize một record, nó dùng **writer schema**. Khi consumer deserialize, nó có thể dùng **reader schema** riêng của mình. Avro thực hiện schema resolution để chuyển dữ liệu được ghi theo writer schema thành cấu trúc mà reader schema mong đợi.

~~~text
Producer
  |
  | record + writer schema v1
  v
Avro serialization
  |
  v
Kafka record (bytes + schema identity)
  |
  v
Consumer
  |
  | writer schema v1 + reader schema v2
  v
Avro schema resolution
  |
  v
Object theo reader schema v2
~~~

Compatibility không chỉ hỏi hai file schema có giống nhau không. Nó hỏi một reader theo schema này có đọc được dữ liệu đã ghi theo schema kia hay không.

Ví dụ:

- Producer cũ ghi record theo v1.
- Consumer mới đọc record cũ bằng reader schema v2.
- Nếu v2 thêm một field mới mà không có default, reader không biết phải lấy giá trị nào khi record v1 không chứa field đó. Việc đọc có thể thất bại.

Ngược lại, nếu writer mới thêm một field mà reader cũ không biết, Avro có thể bỏ qua field thừa trong quá trình resolution. Hướng đọc dữ liệu quyết định loại compatibility cần có.

## 4. Subject, schema version và schema ID trong Schema Registry

Schema Registry quản lý schema theo **subject**. Một subject có thể có nhiều version. Mỗi schema được đăng ký sẽ có schema ID để serializer/deserializer tham chiếu.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Subject | Nhóm schema được version và kiểm tra compatibility cùng nhau | orders-value |
| Subject version | Thứ tự phiên bản schema trong subject | version 3 |
| Schema ID | Định danh schema được Registry cấp | 184 |
| Schema content | Nội dung Avro schema | OrderCreated v2 |
| Compatibility policy | Quy tắc Registry dùng khi kiểm tra schema mới | BACKWARD |

Không nhầm **schema ID** với **subject version**. ID là định danh schema trong Registry; version là thứ tự của schema dưới một subject. Một schema ID không phải số version mà consumer nên tự tăng.

Subject là ranh giới quan trọng: compatibility được kiểm tra theo subject. Nếu hai producer cùng dùng một subject, schema của chúng phải tuân theo cùng policy. Nếu chọn subject strategy khác nhau, phạm vi compatibility cũng thay đổi.

~~~text
Subject: orders-value
  version 1 -> schema ID 101 -> OrderCreated v1
  version 2 -> schema ID 184 -> OrderCreated v2
  version 3 -> schema ID 206 -> OrderCreated v3
~~~

Registry giữ lịch sử version và metadata. Producer serialize record theo schema được chọn; consumer dùng schema ID để lấy writer schema cần thiết cho việc deserialize.

## 5. Subject naming strategy ảnh hưởng phạm vi compatibility

Trong Confluent Kafka serializers, subject naming strategy quyết định schema được đăng ký dưới tên nào. Ba chiến lược thường gặp:

| Strategy | Subject điển hình | Khi phù hợp |
| --- | --- | --- |
| TopicNameStrategy | topic-key hoặc topic-value | Schema evolution được quản lý theo topic/key hoặc topic/value. |
| RecordNameStrategy | Fully qualified record name | Nhiều topic dùng cùng một record type và muốn chia sẻ subject theo record. |
| TopicRecordNameStrategy | topic-record-name | Muốn tách schema theo cả topic và record type. |

TopicNameStrategy thường là mặc định trong cấu hình Confluent serializer. Tên subject cụ thể còn phụ thuộc đang serialize key hay value.

Ví dụ:

~~~text
Topic: orders
Value subject theo TopicNameStrategy: orders-value
Record: com.acme.events.OrderCreated
Subject theo RecordNameStrategy: com.acme.events.OrderCreated
~~~

Nếu đổi naming strategy giữa các service hoặc giữa các môi trường, schema có thể được đăng ký vào subject khác. Khi đó policy compatibility của subject cũ không nhất thiết bảo vệ subject mới.

**Chọn strategy là quyết định governance**, không chỉ là một dòng cấu hình serializer. Cần thống nhất subject naming trong producer, consumer, schema registration và CI.

## 6. BACKWARD compatibility

**BACKWARD** có nghĩa reader dùng schema mới có thể đọc dữ liệu được ghi bằng schema trước đó. Nói theo chiều triển khai: consumer mới có thể đọc message cũ.

~~~text
Old producer -> writes v1
                     |
                     v
              stored Kafka record
                     |
                     v
New consumer (reader v2) reads old v1 data
~~~

Trong kiểm tra compatibility, schema mới đóng vai trò reader, schema trước đó là writer. Với Avro, một số thay đổi thường phù hợp với BACKWARD:

- Thêm field mới vào reader schema nếu field có default;
- Bỏ field khỏi reader schema: field cũ do writer ghi nhưng reader không còn khai báo có thể bị bỏ qua;
- Thay đổi type theo hướng reader có thể nhận promotion hợp lệ từ writer, ví dụ writer int và reader long.

Ví dụ v1:

~~~json
{
  "type": "record",
  "name": "StockChanged",
  "fields": [
    {"name": "sku", "type": "string"}
  ]
}
~~~

v2 thêm available với default:

~~~json
{
  "type": "record",
  "name": "StockChanged",
  "fields": [
    {"name": "sku", "type": "string"},
    {"name": "available", "type": "int", "default": 0}
  ]
}
~~~

Consumer v2 đọc record cũ không có available sẽ nhận giá trị default 0.

### BACKWARD không có nghĩa mọi phiên bản lịch sử đều đọc được

Trong chế độ không transitive, Registry thường kiểm tra schema mới với version trước gần nhất theo policy. Nếu topic giữ dữ liệu lâu và consumer mới phải đọc lại record từ nhiều version cũ, BACKWARD đơn thuần có thể chưa đủ. Khi đó cần cân nhắc BACKWARD_TRANSITIVE.

## 7. FORWARD compatibility

**FORWARD** có nghĩa reader dùng schema trước đó có thể đọc dữ liệu được ghi bằng schema mới. Nói theo chiều triển khai: consumer cũ có thể đọc message mới.

~~~text
New producer -> writes v2
                     |
                     v
                Kafka record
                     |
                     v
Old consumer (reader v1) reads new v2 data
~~~

Trong kiểm tra compatibility, schema trước đó đóng vai trò reader, schema mới là writer.

Ví dụ v1 có field sku. v2 thêm field source:

~~~json
{
  "type": "record",
  "name": "StockChanged",
  "fields": [
    {"name": "sku", "type": "string"},
    {"name": "source", "type": "string"}
  ]
}
~~~

Reader v1 không biết source. Avro có thể bỏ qua field thừa được writer ghi, nên old reader vẫn đọc được dữ liệu mới. Tuy nhiên, nếu thay đổi khiến writer mới bỏ một field mà old reader yêu cầu không có default, old reader có thể không đọc được.

FORWARD hữu ích khi cần triển khai producer mới trước consumer mới, nhưng phải kiểm tra chính xác mọi field mà reader cũ cần.

## 8. FULL compatibility

**FULL** yêu cầu cả hai chiều:

- Reader mới đọc được dữ liệu cũ (BACKWARD);
- Reader cũ đọc được dữ liệu mới (FORWARD).

~~~text
v1 writer data ---> v2 reader       PASS
v2 writer data ---> v1 reader       PASS
~~~

FULL phù hợp khi producer và consumer có thể được nâng cấp theo thứ tự khác nhau hoặc trong thời gian rollout có cả version cũ và mới cùng hoạt động.

Ví dụ thêm field optional với default thường có thể đáp ứng cả hai chiều:

~~~json
{
  "name": "source",
  "type": ["null", "string"],
  "default": null
}
~~~

Reader mới có default để đọc dữ liệu cũ thiếu field. Reader cũ có thể bỏ qua field mới khi đọc dữ liệu được writer mới ghi.

FULL không đảm bảo business semantics tương thích. Hai schema có thể tương thích về cấu trúc nhưng producer đổi ý nghĩa của amount từ đồng sang xu mà vẫn dùng long; Registry không tự hiểu sự thay đổi đơn vị đó.

## 9. Các chế độ TRANSITIVE

Ba policy có hậu tố TRANSITIVE:

- BACKWARD_TRANSITIVE;
- FORWARD_TRANSITIVE;
- FULL_TRANSITIVE.

Chúng mở rộng phạm vi kiểm tra từ version gần nhất sang **tất cả các version trước đó trong subject**.

| Policy | Phạm vi so sánh | Câu hỏi được bảo vệ |
| --- | --- | --- |
| BACKWARD | Version mới với version trước gần nhất | Consumer mới đọc dữ liệu của version trước ngay trước đó? |
| BACKWARD_TRANSITIVE | Version mới với mọi version cũ | Consumer mới đọc được dữ liệu lịch sử từ mọi version trước? |
| FORWARD | Version cũ gần nhất với writer mới | Consumer cũ ngay trước đó đọc được message mới? |
| FORWARD_TRANSITIVE | Mọi reader version cũ với writer mới | Các consumer version cũ còn liên quan đều đọc được message mới? |
| FULL | Cả hai chiều với version trước gần nhất | Rollout giữa hai version kề nhau có thể theo cả hai hướng? |
| FULL_TRANSITIVE | Cả hai chiều với mọi version trước | Giữ tương thích hai chiều với toàn bộ lịch sử subject? |

### Vì sao transitive quan trọng với Kafka?

Kafka thường giữ message theo retention policy. Consumer có thể khởi động lại từ offset cũ, replay toàn topic, khôi phục từ snapshot, tạo consumer group mới đọc từ earliest hoặc chạy backfill cho dữ liệu lịch sử.

Nếu chỉ tương thích với version liền trước, consumer mới vẫn có thể thất bại khi gặp message từ version xa hơn. Với dữ liệu cần replay lâu dài, hãy chọn policy dựa trên phạm vi lịch sử thực sự cần đọc.

## 10. Ma trận rollout producer/consumer

Compatibility policy có thể gợi ý thứ tự rollout:

| Policy | Thứ tự rollout thường dùng | Lý do |
| --- | --- | --- |
| BACKWARD | Consumer mới trước, producer mới sau | Consumer mới đọc được dữ liệu cũ; tránh producer mới phát data mà consumer cũ không đọc được. |
| FORWARD | Producer mới trước, consumer mới sau | Consumer cũ vẫn đọc được dữ liệu mới trong thời gian chuyển tiếp. |
| FULL | Có thể triển khai theo một trong hai thứ tự | Cả reader cũ và mới đọc được data của writer cũ và mới trong phạm vi policy. |

Đây là hướng dẫn rollout dựa trên khả năng đọc dữ liệu, không thay thế kiểm tra deployment topology, retention và consumer lag. Nếu có nhiều service/consumer groups hoặc replay từ lịch sử xa, cần đánh giá đầy đủ versions đang chạy.

### Ví dụ BACKWARD

~~~text
Bước 1: Deploy consumer v2 (đọc v1 và v2)
Bước 2: Xác nhận mọi consumer instance đã chạy v2
Bước 3: Deploy producer v2
~~~

### Ví dụ FORWARD

~~~text
Bước 1: Deploy producer v2
Bước 2: Consumer v1 vẫn đọc được message v2
Bước 3: Deploy consumer v2
~~~

### Ví dụ FULL

Vì cả consumer cũ và mới có thể đọc dữ liệu do producer cũ và mới tạo, rollout linh hoạt hơn. Tuy vậy, nếu thay đổi semantics nghiệp vụ hoặc external side effects, vẫn cần migration plan.

## 11. Bảng tóm tắt hướng đọc

| Writer schema | Reader schema | Ý nghĩa | Policy liên quan |
| --- | --- | --- | --- |
| v1 | v2 | Consumer mới đọc record cũ | BACKWARD |
| v2 | v1 | Consumer cũ đọc record mới | FORWARD |
| v1 | v2 | Consumer mới đọc record cũ | BACKWARD |
| v2 | v1 | Consumer cũ đọc record mới | FORWARD |
| v1 và v2 | v2 và v1 | Kiểm tra cả hai chiều | FULL |

Hãy luôn diễn đạt compatibility bằng writer/reader thay vì chỉ nói schema mới tương thích. Cụm schema mới tương thích không rõ đang nói reader mới hay writer mới.

## 12. Thêm field: default là chìa khóa của BACKWARD

Avro reader schema cần giá trị cho field mà writer schema không có. Nếu reader khai báo field mới mà không có default, resolution có thể thất bại khi đọc record cũ.

### Thêm field không có default

v1:

~~~json
{
  "type": "record",
  "name": "Order",
  "fields": [
    {"name": "orderId", "type": "string"}
  ]
}
~~~

v2:

~~~json
{
  "type": "record",
  "name": "Order",
  "fields": [
    {"name": "orderId", "type": "string"},
    {"name": "priority", "type": "string"}
  ]
}
~~~

Kết quả thường gặp:

- BACKWARD: không tương thích, vì reader v2 cần priority nhưng writer v1 không ghi field đó và reader không có default;
- FORWARD: có thể tương thích, vì reader v1 bỏ qua field priority mà writer v2 thêm;
- FULL: không tương thích vì BACKWARD không đạt.

### Thêm field có default

~~~json
{
  "name": "priority",
  "type": "string",
  "default": "NORMAL"
}
~~~

Reader v2 có thể đọc record v1 và dùng NORMAL. Reader v1 cũng có thể bỏ qua field priority do writer v2 gửi. Đây thường là thay đổi tương thích hai chiều.

Default không phải giá trị producer tự động gửi trong mọi record mới. Trong Avro, default chủ yếu được dùng khi reader schema cần field mà writer schema không cung cấp.

## 13. Xóa field: xét default trong reader cũ

Giả sử v1 có:

~~~json
{"name": "legacyCode", "type": "string", "default": ""}
~~~

v2 xóa legacyCode.

- Reader v2 đọc dữ liệu v1: field writer thừa có thể bị bỏ qua; chiều BACKWARD thường đạt.
- Reader v1 đọc dữ liệu v2: writer mới không có legacyCode, nhưng reader v1 có default nên có thể dùng default; chiều FORWARD thường đạt.

Nếu legacyCode không có default trong reader v1, consumer cũ có thể thất bại khi đọc record do writer v2 tạo. Khi đó xóa field có thể BACKWARD nhưng không FORWARD.

Trước khi xóa field, ngoài Registry compatibility còn phải kiểm tra consumer có dùng field đó trong business logic hay không. Một field có default rỗng về mặt Avro nhưng không có nghĩa nghiệp vụ chấp nhận giá trị rỗng.

## 14. Đổi tên field và aliases

Avro matching field chủ yếu dựa trên tên. Đổi tên field trực tiếp có thể khiến reader không tìm thấy field tương ứng.

Một cách hỗ trợ migration là khai báo alias trong reader schema mới:

~~~json
{
  "type": "record",
  "name": "StockChanged",
  "fields": [
    {"name": "sku", "type": "string"},
    {
      "name": "available",
      "type": "int",
      "aliases": ["quantityAvailable"]
    }
  ]
}
~~~

Alias cho biết field mới có thể được nhận diện từ tên cũ trong schema resolution theo quy tắc Avro. Cần kiểm tra khả năng hỗ trợ của toolchain, generated classes và Registry compatibility checker đang dùng.

Không đổi tên đồng thời ở producer, consumer và schema mà không thử đọc dữ liệu đã ghi. Test phải dùng writer schema cũ và reader schema mới để chứng minh dữ liệu cũ được resolve đúng.

## 15. Type promotion trong Avro

Avro cho phép một số promotion khi đọc, ví dụ:

- int có thể được promote lên long, float hoặc double;
- long có thể được promote lên float hoặc double;
- float có thể được promote lên double;
- string và bytes có quy tắc promotion qua lại theo Avro specification.

Ví dụ đổi field từ int sang long:

~~~json
// v1
{"name": "quantity", "type": "int"}

// v2
{"name": "quantity", "type": "long"}
~~~

Reader long có thể đọc dữ liệu writer int nhờ promotion, nên chiều BACKWARD thường đạt. Reader int không thể đọc dữ liệu writer long theo promotion ngược lại; chiều FORWARD không đạt.

| Thay đổi writer -> reader | Hướng đọc | Kết quả thường gặp |
| --- | --- | --- |
| int -> long | Reader long đọc writer int | Được promotion |
| long -> int | Reader int đọc writer long | Không được promotion |
| float -> double | Reader double đọc writer float | Được promotion |
| double -> float | Reader float đọc writer double | Không được promotion |

Đừng chỉ dựa vào Java type. Avro type resolution được xác định bởi schema và Avro specification, không phải việc Java compiler có ép kiểu được hay không.

## 16. Union và field optional

Union cho phép một field có nhiều type. Một pattern thường gặp:

~~~json
{
  "name": "note",
  "type": ["null", "string"],
  "default": null
}
~~~

Ý nghĩa: note có thể là null hoặc string; default là null để reader mới đọc record cũ không có field note.

Trong Avro, default của union phải phù hợp với **branch đầu tiên** của union theo quy tắc Avro. Vì vậy pattern ["null", "string"] với default null là cách phổ biến. Đừng tự đổi thành ["string", "null"] mà giữ default null nếu không kiểm tra quy tắc này.

### Optional trong schema không đồng nghĩa business optional

Một field có union null/string có thể được deserialize, nhưng consumer vẫn có thể yêu cầu note không null cho một event type cụ thể. Schema kiểm tra type; business validation cần kiểm tra invariant.

## 17. Thay đổi union có thể ảnh hưởng consumer cũ

Union có thể được mở rộng để writer gửi thêm một branch. Reader mới có thể hỗ trợ branch cũ và branch mới, nhưng reader cũ có thể không biết cách đọc branch mới nếu writer thực sự gửi giá trị thuộc branch đó.

Ví dụ:

~~~json
// v1
{"name": "reference", "type": ["string", "long"]}

// v2
{"name": "reference", "type": ["string", "long", "null"]}
~~~

Thêm branch null có thể ảnh hưởng theo cách khác với việc thêm field optional. Cần kiểm tra cả hai hướng reader/writer và giá trị thực tế mà producer phát ra.

Nếu một branch mới được thêm nhưng producer chưa bao giờ phát branch đó, một số test có thể pass; khi producer bắt đầu gửi, old reader vẫn có thể thất bại. Compatibility policy phải xét schema resolution, còn test runtime phải xét giá trị thực.

## 18. Enum và symbol mới

Avro enum có danh sách symbol:

~~~json
{
  "type": "enum",
  "name": "OrderStatus",
  "symbols": ["PENDING", "CONFIRMED", "CANCELLED"]
}
~~~

Nếu producer mới thêm PROCESSING, reader cũ có thể không nhận ra symbol này. Một số phiên bản Avro hỗ trợ enum default để reader ánh xạ symbol không biết tới một giá trị dự phòng, nhưng cần bảo đảm toolchain và generated code hỗ trợ đúng.

Ví dụ schema mới:

~~~json
{
  "type": "enum",
  "name": "OrderStatus",
  "symbols": ["PENDING", "CONFIRMED", "CANCELLED", "PROCESSING"]
}
~~~

Không kết luận thêm enum symbol luôn an toàn. Nếu consumer dùng switch trên Java enum và không có fallback, giá trị mới có thể làm logic lỗi hoặc rơi vào nhánh không mong đợi.

Khi thêm symbol, kiểm tra compatibility mode của subject, xác định old readers có enum default phù hợp không, thêm behavior handling ở consumer, test dữ liệu thực mang symbol mới và rollout consumer/producer theo hướng tương thích.

## 19. Logical types và thay đổi semantics

Avro logical types gắn semantics lên primitive type, ví dụ date trên int, time-millis trên int, timestamp-millis/timestamp-micros trên long, decimal trên bytes hoặc fixed với precision/scale.

Hai schema có cùng primitive underlying type nhưng logical meaning khác có thể vượt qua một số kiểm tra cấu trúc mà vẫn làm consumer hiểu sai.

~~~json
{
  "type": "long",
  "logicalType": "timestamp-millis"
}
~~~

Nếu producer bắt đầu ghi timestamp-micros nhưng consumer vẫn diễn giải là milliseconds, giá trị thời gian có thể lệch theo hệ số một nghìn. Đây là drift về semantics, không chỉ về type.

Decimal cần đặc biệt chú ý precision và scale. Đổi scale từ 2 sang 4 có thể làm giá trị tiền được diễn giải khác dù vẫn là bytes/decimal. Registry compatibility không thay thế kiểm tra business units và serialization behavior.

## 20. Confluent wire format và schema ID

Với Confluent Avro serializer, Kafka record value thường có framing:

~~~text
+----------------+-------------------------+----------------------+
| Magic byte     | Schema ID               | Avro binary payload  |
| 1 byte         | 4 bytes (big-endian)    | variable length      |
+----------------+-------------------------+----------------------+
~~~

Magic byte thường là 0 trong wire format hiện hành của serializer. Schema ID giúp deserializer lấy writer schema từ Schema Registry; phần còn lại là Avro binary data.

Điều cần nhớ:

- Kafka broker lưu bytes; nó không tự hiểu subject/version từ JSON schema file.
- Schema ID trong message không phải subject version.
- Consumer cần truy cập Registry tương ứng để resolve schema ID.
- Nếu consumer không lấy được writer schema, deserialize có thể thất bại dù bytes vẫn nằm trong topic.
- Không tự bóc bytes theo giả định JSON text khi record được serialize bằng Avro.

Schema Registry và Kafka broker là hai thành phần khác nhau: broker lưu message, Registry lưu schema và metadata để serializer/deserializer diễn giải message.

## 21. Cấu hình KafkaAvroSerializer trong Spring Boot

Một cấu hình Spring Boot dùng Confluent serializer có thể như sau:

~~~yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    properties:
      schema.registry.url: http://localhost:8081
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: io.confluent.kafka.serializers.KafkaAvroSerializer
    consumer:
      group-id: order-projection
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: io.confluent.kafka.serializers.KafkaAvroDeserializer
      properties:
        specific.avro.reader: true
~~~

Đây là cấu hình minh họa. Project cần dependency Confluent serializer/deserializer phù hợp với Kafka client/Spring Kafka version và Schema Registry URL của môi trường.

### SpecificRecord và GenericRecord

- **SpecificRecord**: class Java được generate từ Avro schema, có type cụ thể.
- **GenericRecord**: record linh hoạt, thao tác field theo schema runtime.

Với specific reader, consumer thường dùng generated class:

~~~java
@KafkaListener(topics = "orders.v1", groupId = "order-projection")
public void onOrderCreated(OrderCreated event) {
    projection.apply(event.getOrderId(), event.getStatus());
}
~~~

Class OrderCreated cần được generate từ Avro schema và có trên classpath. Nếu dùng GenericRecord, listener nhận GenericRecord và đọc field theo schema.

### Đừng nhầm Registry URL với Kafka bootstrap server

| Cấu hình | Vai trò |
| --- | --- |
| bootstrap-servers | Kết nối Kafka broker để publish/consume record |
| schema.registry.url | Kết nối Schema Registry để register/lookup schema |

Một cluster có thể truy cập được Kafka nhưng không truy cập được Registry; khi đó serialize/deserialize vẫn có thể thất bại.

## 22. Producer gửi SpecificRecord

~~~java
@Service
public class OrderEventPublisher {
    private final KafkaTemplate<String, OrderCreated> kafkaTemplate;

    public OrderEventPublisher(
            KafkaTemplate<String, OrderCreated> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public CompletableFuture<SendResult<String, OrderCreated>> publish(
            OrderCreated event) {
        return kafkaTemplate.send(
            "orders.v1",
            event.getOrderId(),
            event
        );
    }
}
~~~

Key dùng orderId có thể hỗ trợ ordering theo aggregate trên Kafka, tùy partitioner và topic configuration. Value là SpecificRecord được KafkaAvroSerializer serialize theo schema.

Producer có thể tự đăng ký schema nếu auto.register.schemas được bật. Trong môi trường production, nhiều tổ chức tắt auto-registration ở runtime và chỉ cho CI/release pipeline đăng ký schema sau khi compatibility check thành công. Khi đó serializer phải dùng schema đã được đăng ký theo cấu hình tương ứng.

## 23. Subject compatibility policy được cấu hình ở đâu?

Compatibility có thể được cấu hình ở mức global hoặc override theo subject, tùy cách quản trị Registry. Một subject có thể dùng policy riêng nếu vòng đời/schema của nó khác các subject khác.

Ví dụ policy mong muốn:

~~~text
Subject: orders-value
Compatibility: BACKWARD_TRANSITIVE
~~~

Ý nghĩa: schema mới phải đọc được dữ liệu từ mọi version trước của subject.

Không nên dựa vào default ngầm của một Registry khác môi trường. Hãy khai báo/kiểm tra policy thực tế cho subject và đưa policy vào governance/configuration được version hóa.

Ví dụ:

| Subject | Policy | Lý do |
| --- | --- | --- |
| orders-value | BACKWARD_TRANSITIVE | Consumer mới cần replay lịch sử order. |
| audit-value | FULL_TRANSITIVE | Nhiều consumer cũ/mới đọc dữ liệu lưu lâu dài. |
| metrics-value | BACKWARD | Dữ liệu ngắn hạn, consumer mới chỉ đọc version gần nhất theo thiết kế. |

Đây chỉ là ví dụ lựa chọn; không nên copy policy theo tên topic mà không xem retention, replay và rollout.

## 24. Đăng ký schema mới và kiểm tra compatibility

Quy trình an toàn trước khi publish producer mới:

1. Lấy subject name theo naming strategy thực tế.
2. Đọc compatibility policy đang áp dụng cho subject.
3. Đưa schema đề xuất vào compatibility check với Registry.
4. Nếu pass, đăng ký schema version mới theo release process.
5. Generate/update Java classes từ schema.
6. Chạy serialization/deserialization tests.
7. Chạy producer/consumer contract tests.
8. Phát hành producer và consumer theo rollout order phù hợp.

Không chỉ gọi API register rồi coi đó là kiểm tra tương thích. Nếu policy là NONE hoặc schema được đăng ký vào subject khác, registration có thể thành công mà không bảo vệ consumer mong muốn.

### Subject naming strategy phải giống production

Nếu production serializer dùng TopicNameStrategy nhưng CI kiểm tra dưới RecordNameStrategy, CI có thể validate nhầm subject. Cùng một schema content nhưng compatibility history có thể khác giữa subjects.

## 25. Kiểm thử writer/reader resolution bằng Avro

Một kiểm thử schema evolution nên encode record bằng writer schema cũ rồi decode bằng reader schema mới. Đây là cách trực tiếp kiểm tra hướng BACKWARD.

~~~java
Schema writerSchema = new Schema.Parser().parse(oldSchemaJson);
Schema readerSchema = new Schema.Parser().parse(newSchemaJson);

GenericRecord oldRecord = new GenericData.Record(writerSchema);
oldRecord.put("sku", "SKU-123");

ByteArrayOutputStream output = new ByteArrayOutputStream();
BinaryEncoder encoder =
    EncoderFactory.get().binaryEncoder(output, null);
new GenericDatumWriter<GenericRecord>(writerSchema)
    .write(oldRecord, encoder);
encoder.flush();

BinaryDecoder decoder = DecoderFactory.get()
    .binaryDecoder(output.toByteArray(), null);
GenericRecord resolved = new GenericDatumReader<GenericRecord>(
    writerSchema,
    readerSchema
).read(null, decoder);

assertEquals("SKU-123", resolved.get("sku").toString());
assertEquals("NORMAL", resolved.get("priority").toString());
~~~

Ví dụ giả định readerSchema có field priority với default NORMAL. Cần bảo đảm hai schema JSON tương ứng với fixture đang kiểm tra. Code minh họa Avro resolution ở cấp library; nó không kiểm tra Schema Registry subject policy hoặc Kafka serializer framing.

Để kiểm tra chiều FORWARD, đảo vai trò: writer schema là schema mới, reader schema là schema cũ, encode record mới có field/value mới, decode bằng reader cũ và xác minh record cũ nhận được các field nó hỗ trợ.

## 26. Kiểm tra compatibility qua Schema Registry trong CI

Một CI job có thể:

~~~text
Checkout proposed Avro schema
        |
        v
Resolve subject name + compatibility mode
        |
        v
Check proposed schema against Registry history
        |
        +-- incompatible --> fail build
        |
        +-- compatible --> register/publish approved version
                              |
                              v
                     Generate SpecificRecord classes
                              |
                              v
                     Run serialization tests
                              |
                              v
                     Run consumer/provider tests
~~~

Tách bước **compatibility check** khỏi **register schema** nếu quy trình yêu cầu review/approval trước khi thay đổi Registry. Đừng để mọi developer build local có thể đăng ký schema lên subject production.

CI cần ghim Schema Registry endpoint/environment, subject naming strategy, compatibility mode, schema content và references, Avro compiler/plugin version, Confluent serializer/deserializer version và Java/Spring Kafka dependency versions.

Nếu các version này trôi tự do, cùng một schema có thể được kiểm tra bằng toolchain khác nhau ở local và CI.

## 27. Ma trận compatibility thực tế

Bảng sau là hướng dẫn phổ biến cho thay đổi record Avro; kết quả cuối cùng vẫn phải được xác nhận bằng Avro resolver và Registry version đang dùng:

| Thay đổi | BACKWARD | FORWARD | FULL | Ghi chú |
| --- | --- | --- | --- | --- |
| Thêm field có default | Thường đạt | Thường đạt | Thường đạt | Reader mới dùng default khi đọc record cũ; reader cũ bỏ qua field mới. |
| Thêm field không có default | Không đạt | Thường đạt | Không đạt | Reader mới không có giá trị cho field vắng mặt trong record cũ. |
| Xóa field cũ có default trong schema cũ | Thường đạt | Thường đạt | Thường đạt | Reader cũ dùng default khi writer mới bỏ field. |
| Xóa field cũ không có default | Thường đạt | Không đạt | Không đạt | Reader cũ yêu cầu field mà writer mới không gửi. |
| int đổi thành long | Thường đạt | Không đạt | Không đạt | Reader long promote writer int; không promote ngược. |
| long đổi thành int | Không đạt | Thường đạt | Không đạt | Reader int không đọc writer long. |
| Thêm enum symbol | Thường đạt | Có điều kiện | Có điều kiện | Old reader cần enum default để xử lý symbol mới không biết. |
| Thêm union branch | Thường đạt khi reader mới hỗ trợ branch cũ | Có điều kiện | Có điều kiện | Old reader có thể không đọc branch mới nếu writer phát nó. |
| Đổi tên field | Có điều kiện | Có điều kiện | Có điều kiện | Cân nhắc aliases và toolchain. |
| Đổi logical type nhưng giữ primitive | Có thể pass cấu trúc | Có thể pass cấu trúc | Có thể pass cấu trúc | Semantics vẫn có thể bị phá vỡ. |

Không dùng bảng này thay cho Registry check. Union, enum, aliases, default và logical types có chi tiết resolution; luôn kiểm tra schema cụ thể bằng cùng version toolchain với môi trường phát hành.

## 28. Transitive compatibility và dữ liệu replay lâu dài

Giả sử subject đã có ba version:

~~~text
v1: orderId, status
v2: orderId, status, priority (default NORMAL)
v3: orderId, status, priority, channel (default WEB)
~~~

Nếu v3 chỉ được so với v2, có thể pass BACKWARD nhưng vẫn có tình huống không đọc được record v1 nếu các thay đổi giữa v1 và v2/v3 không giữ tương thích xuyên suốt.

Ví dụ v2 có thể đã đổi type/semantics theo cách mà v3 chỉ tương thích với v2. Một consumer mới đọc từ earliest sẽ gặp record v1 và có thể fail.

BACKWARD_TRANSITIVE buộc schema mới được kiểm tra với mọi version trước. Điều này phù hợp hơn khi Kafka retention dài, consumer mới có thể tạo group mới đọc từ earliest, có replay/backfill, dữ liệu được archive rồi nạp lại hoặc nhiều phiên bản producer đã ghi dữ liệu trong cùng topic.

Transitive compatibility có thể hạn chế tốc độ tiến hóa schema, nhưng đó là sự đánh đổi có chủ đích để bảo vệ lịch sử dữ liệu.

## 29. Schema Registry không thay thế message contract testing

Schema Registry kiểm tra schema evolution theo Avro resolution. Nó không tự biết mọi business behavior của consumer.

Ví dụ schema vẫn có field amount kiểu long, nhưng producer đổi semantics từ đồng sang xu. Type vẫn là long và schema có thể tương thích, nhưng consumer tính tiền sai.

| Công cụ/tầng | Bảo vệ điều gì |
| --- | --- |
| Schema Registry compatibility | Writer/reader schema evolution theo Avro rules |
| Avro serialization tests | Serializer/deserializer tạo và đọc bytes đúng |
| Spring Kafka integration tests | Topic, headers, key, serializer và listener wiring |
| Pact message contracts | Message content/metadata mà consumer cần |
| Spring Cloud Contract messaging | Producer/consumer message behavior theo SCC DSL |
| Business tests | Semantics như đơn vị tiền, state transition, idempotency |

Schema Registry không xác minh destination/topic, consumer group, retry, DLQ hoặc business side effects. Những behavior đó cần test ở tầng phù hợp.

## 30. Kiểm thử producer và consumer Java/Spring

Producer test cần xác minh message được publish tới đúng topic, key/headers đúng nếu contract yêu cầu, value được serialize bằng schema mong muốn, schema subject/version đúng và consumer tương thích có thể đọc bytes đã tạo.

Consumer test cần xác minh deserializer lấy được writer schema, reader schema/SpecificRecord phù hợp, listener nhận đúng field/type/default, event được xử lý đúng và message lỗi được xử lý theo retry/DLQ policy.

~~~java
@KafkaListener(topics = "orders.v1")
public void consume(OrderCreated event) {
    orderProjection.apply(
        event.getOrderId(),
        event.getStatus()
    );
}
~~~

Một unit test gọi trực tiếp consume(event) chỉ kiểm tra business method. Để kiểm tra Avro boundary, cần gửi bytes/record qua KafkaAvroSerializer và KafkaAvroDeserializer hoặc một integration test dùng Kafka và Schema Registry phù hợp.

## 31. Kiểm thử với Schema Registry thật hay mock?

| Mức | Thành phần | Phát hiện |
| --- | --- | --- |
| Unit schema resolution | Avro Parser/GenericDatumReader | Reader/writer compatibility cơ bản |
| Registry client test | MockSchemaRegistryClient hoặc fake registry phù hợp | Serializer/subject logic trong phạm vi mock |
| Registry integration test | Schema Registry instance riêng cho test | Subject, registration, compatibility API và schema ID |
| Kafka integration test | Kafka + Schema Registry trong test environment | End-to-end serialization, transport và listener |

Mock registry hữu ích để test nhanh nhưng không chứng minh cấu hình REST, authentication, subject naming hay policy trên Registry thật. Khi release phụ thuộc Schema Registry, cần integration test ở pipeline với service phù hợp.

Không dùng Registry production để thử schema chưa được review. Dùng ephemeral/test subject hoặc môi trường registry riêng.

## 32. Lỗi thường gặp khi dùng Avro và Schema Registry

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Schema registration bị reject | Schema mới vi phạm compatibility policy | Xác định hướng reader/writer và thay đổi field. |
| Consumer báo missing required field | Reader mới thêm field không có default | Thêm default hoặc lập migration phù hợp. |
| Old consumer lỗi với enum mới | Reader cũ không nhận symbol | Thêm fallback/default nếu hỗ trợ hoặc rollout consumer trước. |
| Consumer không resolve schema ID | Registry URL/auth/network sai | Kiểm tra Registry connectivity và credentials. |
| Schema pass ở local nhưng fail CI | Subject naming hoặc policy khác | Đồng bộ strategy và policy. |
| Record đọc sai timestamp | Logical type/unit khác nhau | Kiểm tra primitive, logicalType và unit semantics. |
| Schema version tăng nhưng ID không như dự đoán | Nhầm schema ID với subject version | Đọc metadata Registry theo subject. |
| Record không vào SpecificRecord | Thiếu generated class hoặc specific reader config | Kiểm tra code generation và deserializer property. |
| Consumer replay lịch sử bị lỗi | Policy chỉ backward với version gần nhất | Cân nhắc BACKWARD_TRANSITIVE và test mọi version cũ. |
| Producer mới phát field nhưng old reader lỗi | Thay đổi không FORWARD-compatible | Rollout theo policy hoặc giữ producer behavior cũ. |
| Registry cho pass nhưng nghiệp vụ sai | Schema compatibility không kiểm tra semantics | Thêm business invariant tests. |
| Schema đúng nhưng message sai topic | Registry không kiểm tra destination | Thêm Spring Kafka/SCC messaging tests. |

## 33. Governance: ai được đăng ký schema?

Một quy trình quản trị schema nên quy định owner của subject, ai được tạo version mới, compatibility policy theo subject, naming strategy, schema review và approval, cách quản lý references nếu schema dùng chung, quy trình rollback, retention/replay policy, cách xử lý breaking changes và cách theo dõi consumer versions đang dùng schema.

Không nên để producer tự động đăng ký bất kỳ schema nào vào Registry production mà không qua compatibility gate. Một schema mới có thể hợp lệ về cú pháp nhưng phá consumer đang chạy.

### Schema deletion và cleanup

Xóa schema version/subject là thao tác governance, không phải cách khắc phục compatibility fail. Dữ liệu Kafka cũ có thể vẫn chứa schema ID trỏ tới schema đã đăng ký; xóa schema không đúng cách có thể làm consumer không resolve được writer schema. Chỉ cleanup khi hiểu rõ soft delete, hard delete, references và retention của Registry.

## 34. Chiến lược breaking change

Nếu schema mới không tương thích theo policy đang áp dụng:

1. Xác định consumer nào còn đọc version cũ;
2. Xác định dữ liệu cũ có cần replay không;
3. Thử mở rộng schema theo cách tương thích trước;
4. Nếu không thể, tạo version/event type/topic mới theo convention;
5. Triển khai consumer hỗ trợ version mới;
6. Chuyển producer theo rollout plan;
7. Theo dõi lag, DLQ và error rate;
8. Ngừng version cũ sau khi hết support window.

Ví dụ:

~~~text
orders.v1 -> OrderCreatedV1
orders.v2 -> OrderCreatedV2
~~~

Không phải lúc nào cũng cần topic mới. Có thể dùng cùng topic và schema version nếu consumer có thể dispatch an toàn, nhưng phải đánh giá ordering, retention, replay và nhiều consumer groups.

## 35. Ví dụ thực hành: thêm field deliveryMethod

Schema v1:

~~~json
{
  "type": "record",
  "name": "OrderCreated",
  "namespace": "com.acme.events",
  "fields": [
    {"name": "orderId", "type": "string"},
    {"name": "status", "type": "string"}
  ]
}
~~~

Schema v2:

~~~json
{
  "type": "record",
  "name": "OrderCreated",
  "namespace": "com.acme.events",
  "fields": [
    {"name": "orderId", "type": "string"},
    {"name": "status", "type": "string"},
    {
      "name": "deliveryMethod",
      "type": ["null", "string"],
      "default": null
    }
  ]
}
~~~

Phân tích:

- Consumer v2 đọc record v1: deliveryMethod được đặt null từ default.
- Consumer v1 đọc record v2: field mới có thể được bỏ qua.
- Thay đổi thường phù hợp FULL compatibility.
- Nếu consumer mới cần deliveryMethod khác null cho mọi event, schema default null không đảm bảo business rule; cần validation/test riêng.

CI nên kiểm tra schema v2 với đúng subject, chạy writer v1 -> reader v2, writer v2 -> reader v1, serialize/deserialize bằng serializer thật, và kiểm tra consumer behavior khi deliveryMethod null.

## 36. Bài tập phân tích compatibility

Một subject payments-value đang có schema v1:

~~~json
{
  "type": "record",
  "name": "PaymentAuthorized",
  "fields": [
    {"name": "paymentId", "type": "string"},
    {"name": "amount", "type": "long"},
    {"name": "currency", "type": "string"}
  ]
}
~~~

Team đề xuất v2:

~~~json
{
  "type": "record",
  "name": "PaymentAuthorized",
  "fields": [
    {"name": "paymentId", "type": "string"},
    {"name": "amount", "type": "long"},
    {"name": "currency", "type": "string"},
    {"name": "merchantCategory", "type": "string"}
  ]
}
~~~

### Nhiệm vụ A

Phân tích BACKWARD, FORWARD và FULL.

**Đáp án định hướng:** BACKWARD không đạt vì reader v2 cần merchantCategory nhưng writer v1 không có field và v2 không khai báo default. FORWARD thường đạt vì reader v1 bỏ qua field thừa do writer v2 gửi. FULL không đạt vì một chiều không đạt.

### Nhiệm vụ B

Sửa v2 để hướng tới FULL:

~~~json
{
  "name": "merchantCategory",
  "type": ["null", "string"],
  "default": null
}
~~~

Reader v2 có thể đọc v1 và old reader v1 có thể bỏ qua field mới. Tuy nhiên, consumer cần merchantCategory bắt buộc cho business logic phải xử lý null hoặc đợi migration.

### Nhiệm vụ C

Nếu Kafka giữ message v1 trong 90 ngày và consumer mới replay từ earliest, chọn BACKWARD hay BACKWARD_TRANSITIVE?

**Đáp án:** BACKWARD_TRANSITIVE nếu phải đọc mọi schema version còn có trong retention, không chỉ version ngay trước đó.

### Nhiệm vụ D

Nếu producer cần deploy trước consumer nhưng vẫn phải bảo đảm consumer cũ đọc được record mới, policy nào phù hợp?

**Đáp án:** FORWARD hoặc FULL theo yêu cầu tổng thể. FORWARD bảo vệ chiều old reader/new writer; vẫn cần đánh giá new consumer đọc old data nếu rollout và replay có thể xảy ra.

### Câu hỏi tự kiểm tra

1. Writer schema và reader schema khác nhau ở đâu?
2. Vì sao thêm field không default thường không BACKWARD-compatible?
3. Tại sao thêm field có default thường hỗ trợ FULL?
4. BACKWARD_TRANSITIVE bảo vệ điều gì hơn BACKWARD?
5. Schema ID có phải subject version không?
6. Subject naming strategy ảnh hưởng compatibility như thế nào?
7. Registry pass có chứng minh semantics của amount đúng không?
8. Vì sao test gọi trực tiếp listener không kiểm tra Avro serialization?

**Đáp án:** (1) Writer mô tả bytes đã ghi; reader mô tả object consumer muốn nhận. (2) Reader mới không biết giá trị cho field thiếu trong record cũ. (3) Reader mới có default và reader cũ bỏ qua field mới. (4) Khả năng đọc mọi version trước, hữu ích cho replay. (5) Không. (6) Nó quyết định subject chứa lịch sử/policy được kiểm tra. (7) Không. (8) Nó bỏ qua serializer, wire format, schema ID và deserializer.

## 37. Checklist trước khi publish Avro schema

- [ ] Avro schema parse và compile thành công.
- [ ] Record name/namespace và field names ổn định.
- [ ] Writer/reader direction được ghi rõ khi đánh giá compatibility.
- [ ] Subject name theo đúng naming strategy production.
- [ ] Compatibility policy được xác định ở đúng subject.
- [ ] Đã quyết định non-transitive hay transitive theo retention/replay.
- [ ] Field mới có default nếu consumer mới phải đọc record cũ.
- [ ] Union default phù hợp branch đầu tiên.
- [ ] Enum symbols mới có strategy cho old readers.
- [ ] Type promotion được kiểm tra theo Avro rules.
- [ ] Logical type, precision, scale và unit semantics không bị đổi ngầm.
- [ ] Aliases được thử bằng writer schema cũ và reader schema mới.
- [ ] Schema Registry compatibility check chạy trên đúng subject.
- [ ] Schema ID không bị nhầm với subject version.
- [ ] Producer/consumer dùng cùng Registry environment phù hợp.
- [ ] Kafka serializer/deserializer versions được pin.
- [ ] SpecificRecord classes được generate từ schema đã duyệt.
- [ ] Test writer v1 -> reader v2 và writer v2 -> reader v1 theo policy.
- [ ] Kafka integration test xác minh bytes, topic, key và headers cần thiết.
- [ ] Consumer replay/history được kiểm tra nếu có yêu cầu.
- [ ] Business invariants được kiểm tra ngoài schema compatibility.
- [ ] Rollout order phù hợp với BACKWARD/FORWARD/FULL.
- [ ] CI không tự đăng ký schema vào production khi chưa qua approval.
- [ ] Secrets/credentials không nằm trong schema hoặc test artifacts.
- [ ] Có kế hoạch migration và retire schema/topic cũ.

## 38. Tổng kết

**Avro compatibility là bài toán writer/reader resolution được quản lý theo subject và version trong Schema Registry.** BACKWARD bảo vệ reader mới với dữ liệu cũ; FORWARD bảo vệ reader cũ với dữ liệu mới; FULL bảo vệ cả hai chiều. Các policy TRANSITIVE mở rộng kiểm tra tới mọi version trước, đặc biệt hữu ích khi Kafka giữ dữ liệu lâu hoặc consumer có thể replay lịch sử.

~~~text
Avro schema change
      |
      v
Resolve subject + compatibility policy
      |
      v
Check new schema against Registry history
      |
      +-- incompatible --> revise / migrate / version
      |
      +-- compatible
             |
             v
       Register approved schema version
             |
             v
       Generate SpecificRecord classes
             |
             v
       Test writer/reader + Spring Kafka
             |
             v
       Roll out producer/consumer in safe order
~~~

Ba nguyên tắc cần nhớ:

1. **Luôn xác định chiều đọc.** Compatibility chỉ rõ reader mới hay cũ đang đọc dữ liệu do writer nào tạo.
2. **Chọn policy theo vòng đời dữ liệu.** Nếu consumer có thể replay nhiều version cũ, cần cân nhắc TRANSITIVE.
3. **Schema compatibility không thay thế business contract.** Registry không tự kiểm tra topic routing, idempotency, currency semantics, ordering hoặc side effects.

Khi kết hợp subject governance, Avro resolution tests, Schema Registry compatibility checks và Spring Kafka integration tests, nhóm có thể tiến hóa message schema an toàn hơn, giữ consumer tương thích và phát hiện breaking changes trước khi producer mới phát dữ liệu vào hệ thống.
