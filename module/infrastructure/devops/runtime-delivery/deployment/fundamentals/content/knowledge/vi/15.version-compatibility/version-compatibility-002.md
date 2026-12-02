# Tương thích ngược và tương thích xuôi trong giao tiếp

Trong một hệ thống đang hoạt động, các thành phần hiếm khi được cập nhật cùng một thời điểm. API server có thể đã lên phiên bản mới trong khi mobile app của người dùng vẫn chạy phiên bản cũ; producer có thể phát event mới trong khi consumer còn đang xử lý backlog cũ; một service có thể được rollout theo từng nhóm replica khiến hai phiên bản cùng tồn tại trong vài phút hoặc vài giờ. Nếu thay đổi giao thức không có tính tương thích, việc triển khai từng phần có thể làm request thất bại, message không đọc được hoặc dữ liệu bị diễn giải sai.

**Tương thích ngược (backward compatibility)** và **tương thích xuôi (forward compatibility)** mô tả khả năng các phiên bản khác nhau tiếp tục giao tiếp khi hợp đồng API, message hoặc schema thay đổi. Cần nói rõ đang xét từ góc nhìn của client, server, producer hay consumer, vì cùng một thay đổi có thể tương thích theo một chiều nhưng không tương thích theo chiều còn lại.

## 1. Phân biệt hai hướng tương thích

Trong giao tiếp giữa các thành phần, có thể dùng cách diễn giải sau:

- **Tương thích ngược:** phiên bản mới của bên cung cấp vẫn hỗ trợ client hoặc consumer cũ. Ví dụ, API server mới vẫn chấp nhận request theo hợp đồng mà ứng dụng mobile phiên bản cũ đang gửi.
- **Tương thích xuôi:** bên tiêu thụ cũ vẫn có thể xử lý dữ liệu hoặc phản hồi được tạo theo phiên bản mới hơn. Ví dụ, consumer cũ bỏ qua field mới trong event mà producer vừa bổ sung.

Với schema serialization, cách gọi thường được diễn đạt theo khả năng đọc dữ liệu: schema mới có thể đọc dữ liệu được ghi theo schema cũ là backward compatibility; schema cũ có thể đọc dữ liệu được ghi theo schema mới là forward compatibility. Một hệ thống hỗ trợ cả hai chiều thường được gọi là full compatibility trong phạm vi quy tắc của định dạng hoặc registry đang dùng.

| Góc nhìn | Câu hỏi | Ví dụ |
|---|---|---|
| Backward compatibility | Bên cung cấp mới có tiếp tục phục vụ bên gọi cũ không? | Server mới vẫn hỗ trợ endpoint và field request cũ |
| Forward compatibility | Bên tiêu thụ cũ có xử lý được dữ liệu mới không? | Consumer cũ bỏ qua field event mới mà nó chưa biết |
| Full compatibility | Hai phiên bản có thể đọc dữ liệu của nhau theo quy tắc đã định không? | Schema cũ và mới đều đọc được dữ liệu của phía còn lại |

Thuật ngữ có thể khác nhau giữa API design, schema registry và tài liệu của từng nền tảng. Khi viết chính sách tương thích, hãy nêu rõ chiều đọc/ghi hoặc client/server thay vì chỉ ghi một từ `compatible`.

## 2. Vì sao cần tương thích trong quá trình triển khai?

Một hệ thống phân tán thường có nhiều phiên bản cùng tồn tại vì:

- Rolling update thay replica theo từng đợt; request có thể đi tới server cũ hoặc mới.
- Mobile app, desktop app và tích hợp đối tác không được cập nhật đồng thời với backend.
- Producer và consumer được triển khai bởi pipeline hoặc nhóm khác nhau.
- Queue có thể giữ message được tạo từ nhiều ngày trước.
- Job định kỳ hoặc consumer ít hoạt động có thể chỉ chạy sau khi phiên bản mới đã được phát hành.
- Client, proxy hoặc CDN có thể cache schema, metadata và cấu hình cũ.

Nếu một server mới đột ngột yêu cầu field mà client cũ không gửi, request cũ có thể bị từ chối. Nếu producer mới phát một enum value mà consumer cũ không hiểu, consumer có thể crash hoặc đưa message vào dead-letter queue. Nếu server mới đổi ý nghĩa một field nhưng giữ nguyên tên và kiểu, giao tiếp vẫn hợp lệ về cú pháp nhưng kết quả nghiệp vụ có thể sai.

Tương thích giúp các thành phần có thể nâng cấp độc lập theo thứ tự có kiểm soát. Nó cũng tạo thời gian chuyển tiếp để kiểm thử, quan sát và rollback mà không buộc toàn bộ hệ thống phải dừng cùng lúc.

## 3. Tương thích ở nhiều lớp của hợp đồng giao tiếp

Một hợp đồng không chỉ là tên endpoint hoặc cấu trúc JSON. Cần xem xét ít nhất các lớp sau:

1. **Transport:** HTTP, gRPC, TCP, TLS, WebSocket hoặc giao thức message có còn tương thích không?
2. **Endpoint và routing:** hostname, path, port, method, service name và route có được giữ ổn định không?
3. **Cấu trúc dữ liệu:** field, kiểu dữ liệu, cardinality, encoding và schema version có thay đổi không?
4. **Ngữ nghĩa:** giá trị có còn cùng ý nghĩa, đơn vị đo, múi giờ, trạng thái và quy tắc nghiệp vụ không?
5. **Hành vi:** status code, retry behavior, ordering, idempotency, timeout và side effect có thay đổi không?
6. **Bảo mật:** authentication, authorization, token claims, certificate và yêu cầu TLS có còn phù hợp với client cũ không?
7. **Vận hành:** rate limit, pagination, quota, payload size và thời gian lưu message có thay đổi không?

Một thay đổi có thể giữ nguyên JSON schema nhưng vẫn phá vỡ consumer nếu đổi ý nghĩa `amount` từ đơn vị đồng sang đơn vị xu. Tương tự, thêm một field là thay đổi có vẻ nhỏ nhưng có thể phá client sinh code nếu client coi mọi field chưa biết là lỗi.

## 4. Những thay đổi thường tương thích và không tương thích trong REST/JSON API

Với API JSON, thay đổi mang tính bổ sung thường dễ tương thích hơn thay đổi xóa hoặc đổi nghĩa. Tuy nhiên, khả năng tương thích còn phụ thuộc cách client parse response và cách server validate request.

| Thay đổi | Mức độ thường gặp | Điều kiện và lưu ý |
|---|---|---|
| Thêm field response optional | Thường tương thích xuôi | Client cũ phải bỏ qua field chưa biết |
| Thêm endpoint mới | Thường tương thích ngược | Không thay đổi hành vi endpoint hiện có hoặc route chung |
| Thêm query parameter optional | Thường tương thích ngược | Server cũ/mới phải có quy tắc mặc định rõ ràng |
| Thêm giá trị enum | Có thể phá vỡ | Client sinh code có thể từ chối enum chưa biết hoặc không có nhánh xử lý mặc định |
| Thêm field request bắt buộc | Thường không tương thích ngược | Client cũ không gửi field mới sẽ bị từ chối |
| Xóa hoặc đổi tên field | Không tương thích nếu consumer còn dùng | Cần giai đoạn deprecation và chuyển đổi |
| Đổi kiểu dữ liệu | Thường không tương thích | Ví dụ string thành number hoặc integer thành object |
| Đổi ý nghĩa field | Phá vỡ ngữ nghĩa | Cú pháp có thể vẫn hợp lệ nhưng dữ liệu bị hiểu sai |
| Đổi status code hoặc error format | Có thể phá vỡ | Client có thể dựa vào mã và cấu trúc lỗi cũ |
| Siết validation hoặc giới hạn độ dài | Có thể phá vỡ | Request cũ từng hợp lệ có thể bị từ chối |

Ví dụ, thêm `deliveryNote` dạng optional vào response thường an toàn nếu client cũ bỏ qua field lạ. Nhưng thêm `deliveryNote` bắt buộc vào request tạo đơn sẽ phá các client chưa được cập nhật. Một thay đổi được xem là additive ở schema chưa chắc an toàn nếu code consumer không tuân thủ nguyên tắc bỏ qua field chưa biết.

## 5. Thiết kế field để hỗ trợ thay đổi

Khi thiết kế schema JSON hoặc API contract, nên chuẩn bị cho việc mở rộng:

- Thêm field mới dưới dạng optional trước khi yêu cầu consumer gửi giá trị.
- Đặt default có ý nghĩa rõ ràng cho consumer khi field vắng mặt.
- Phân biệt field bị thiếu, `null`, chuỗi rỗng và giá trị mặc định nếu nghiệp vụ xem chúng khác nhau.
- Không đổi kiểu hoặc đơn vị của field hiện tại tại chỗ.
- Không tái sử dụng tên field cũ cho ý nghĩa mới.
- Consumer nên bỏ qua field không biết khi hợp đồng cho phép.
- Với enum, có nhánh xử lý giá trị không xác định hoặc trạng thái `UNKNOWN` phù hợp.
- Giữ nguyên quy tắc pagination, sort, filter và error response nếu không có kế hoạch versioning.

Ví dụ response cũ:

```json
{
  "orderId": "ORD-1042",
  "status": "CONFIRMED",
  "total": 250000
}
```

Response mới bổ sung field:

```json
{
  "orderId": "ORD-1042",
  "status": "CONFIRMED",
  "total": 250000,
  "currency": "VND"
}
```

Client cũ có thể tiếp tục hoạt động nếu bỏ qua `currency` và đã hiểu đơn vị của `total` theo hợp đồng cũ. Nếu trước đó `total` không có đơn vị rõ ràng, chỉ thêm `currency` có thể chưa đủ để bảo đảm ngữ nghĩa tương thích; cần xác định default và cách diễn giải dữ liệu cũ.

## 6. Enum, giá trị chưa biết và trạng thái tương lai

Enum thường được xem là tập giá trị cố định, nhưng trong hệ thống phân tán, producer có thể phát giá trị mới trước khi mọi consumer được cập nhật.

Ví dụ `OrderStatus` hiện có `PENDING`, `CONFIRMED`, `CANCELLED`. Phiên bản mới thêm `ON_HOLD`. Consumer cũ có thể:

- Từ chối parse và làm message thất bại.
- Map giá trị lạ thành `null` rồi gây lỗi ở bước sau.
- Rơi vào nhánh `default` nhưng xử lý sai như `CANCELLED`.
- Giữ giá trị chưa biết và bỏ qua hành động phụ thuộc trạng thái nếu thiết kế hỗ trợ.

Consumer nên có chiến lược rõ cho giá trị chưa biết. Không nên map mọi giá trị lạ sang một trạng thái nghiệp vụ có ý nghĩa khác, vì điều đó có thể gây sai dữ liệu. Nếu consumer không thể xử lý an toàn, hãy ghi nhận lỗi có kiểm soát, cách ly message và cảnh báo thay vì crash toàn bộ worker.

Với API, tài liệu cần nói client có thể gặp enum value mới. Với protobuf, enum nên có giá trị zero/`UNSPECIFIED` phù hợp và consumer phải xử lý unknown numeric value theo ngôn ngữ/runtime. Với code sinh tự động, cần kiểm tra cách thư viện biểu diễn giá trị chưa biết.

## 7. Tương thích trong Protobuf và gRPC

Protocol Buffers sử dụng field number để mã hóa dữ liệu. Khi thay đổi message schema, field number là một phần của hợp đồng wire format và phải được quản lý cẩn thận.

Các nguyên tắc quan trọng:

- Có thể thêm field mới với field number chưa từng dùng; field cũ thường bỏ qua field mới nếu runtime hỗ trợ unknown fields theo cách chuẩn.
- Không đổi field number của field đã phát hành.
- Không tái sử dụng field number hoặc tên đã xóa; dùng `reserved` để ngăn tái sử dụng ngoài ý muốn.
- Tránh thay đổi kiểu wire-incompatible; một số kiểu có cùng wire type nhưng vẫn có thể thay đổi ngữ nghĩa hoặc cách parse.
- Khi xóa field, đánh dấu số và tên đã dùng là reserved trong schema.
- Thêm enum value cần kiểm tra consumer cũ và cách runtime xử lý giá trị chưa biết.
- Thay đổi RPC method, package hoặc service name cần được đánh giá như thay đổi contract riêng.

Ví dụ Protobuf:

```protobuf
message Order {
  string order_id = 1;
  string status = 2;
  int64 total_minor = 3;
  string currency = 4;

  reserved 5;
  reserved "legacy_note";
}
```

Field `currency` được thêm bằng số 4. Nếu sau này field 5 bị xóa, schema nên giữ số 5 trong `reserved` thay vì dùng lại cho một field khác. Việc giữ số field giúp dữ liệu đã serialize không bị diễn giải nhầm khi các phiên bản schema khác nhau cùng tồn tại.

gRPC còn có hợp đồng về service/method, deadline, metadata, status code và streaming. Thêm RPC method thường ít ảnh hưởng client cũ nếu server mới vẫn phục vụ method cũ. Xóa method hoặc đổi message theo cách không tương thích có thể làm client cũ thất bại khi gọi server mới.

## 8. Tương thích schema trong hệ thống event và message

Với event-driven architecture, producer và consumer có vòng đời độc lập. Message có thể nằm trong queue lâu hơn thời gian rollout, nên consumer mới cần hiểu message cũ và producer mới cần cân nhắc consumer cũ.

Một số nguyên tắc:

- Thêm field optional thay vì thêm field bắt buộc ngay lập tức.
- Giữ nguyên ý nghĩa và kiểu của field đã phát hành.
- Không xóa hoặc đổi tên field khi còn consumer sử dụng.
- Đưa schema version hoặc event type version vào metadata khi cần phân biệt format.
- Consumer phải chịu được field chưa biết nếu định dạng cho phép.
- Producer không phát giá trị enum mới trước khi consumer hỗ trợ hoặc có cơ chế fallback.
- Kiểm tra backlog cũ, dead-letter queue và khả năng replay trước khi kết thúc chuyển đổi.
- Dùng idempotency và deduplication khi consumer có side effect.

Ví dụ event cũ:

```json
{
  "eventType": "OrderCreated",
  "eventVersion": 1,
  "orderId": "ORD-1042",
  "customerId": "CUS-88"
}
```

Event mới có thể thêm field `sourceChannel` optional:

```json
{
  "eventType": "OrderCreated",
  "eventVersion": 1,
  "orderId": "ORD-1042",
  "customerId": "CUS-88",
  "sourceChannel": "MOBILE"
}
```

Nếu consumer cũ bỏ qua field chưa biết, nó vẫn xử lý được event mới. Nhưng nếu `sourceChannel` làm thay đổi cách tính phí hoặc phân quyền, consumer cũ có thể không thực hiện đúng nghiệp vụ dù vẫn parse thành công. Tương thích cú pháp cần đi cùng tương thích ngữ nghĩa.

## 9. Các chế độ tương thích của schema registry

Schema registry có thể kiểm tra schema mới trước khi producer sử dụng. Một số registry hỗ trợ các chế độ như `BACKWARD`, `FORWARD` và `FULL`:

| Chế độ | Khả năng thường được kiểm tra | Ý nghĩa triển khai |
|---|---|---|
| BACKWARD | Consumer/schema mới đọc được dữ liệu theo schema trước đó | Có thể nâng consumer trước producer khi dữ liệu cũ vẫn còn |
| FORWARD | Consumer/schema cũ đọc được dữ liệu theo schema mới | Có thể producer mới phát dữ liệu mà consumer cũ vẫn đọc được |
| FULL | Cả hai chiều backward và forward | Hữu ích khi nhiều phiên bản producer/consumer cùng tồn tại |
| NONE | Không áp dụng kiểm tra tương thích tự động | Rủi ro cao hơn; cần quy trình review và test riêng |

Tên và chi tiết kiểm tra có thể khác theo registry, serializer và chế độ transitive. Một số chế độ so schema mới với phiên bản gần nhất; chế độ transitive kiểm tra với nhiều phiên bản trước đó. Cần đọc đúng quy tắc của registry đang dùng, đặc biệt khi queue có thể lưu dữ liệu từ nhiều phiên bản cũ.

Registry chỉ kiểm tra các quy tắc schema mà nó hiểu. Nó không thể tự phát hiện mọi thay đổi ngữ nghĩa, ví dụ field `amount` đổi đơn vị hoặc `status=ON_HOLD` bị consumer xử lý như trạng thái đã hủy. Contract test và kiểm thử nghiệp vụ vẫn cần thiết.

## 10. Thứ tự triển khai producer và consumer

Khi thay đổi schema, thứ tự triển khai cần bảo đảm mọi thành phần đang hoạt động đều hiểu dữ liệu mà thành phần khác có thể phát.

Một quy trình phổ biến khi thêm field optional:

1. Cập nhật consumer để hiểu field mới nhưng vẫn xử lý message cũ.
2. Triển khai consumer mới và xác nhận backlog cũ vẫn được xử lý.
3. Cập nhật producer để phát field mới.
4. Quan sát tỷ lệ message mới, lỗi parse, dead-letter và kết quả nghiệp vụ.
5. Chỉ ngừng hỗ trợ dữ liệu cũ sau khi mọi producer/consumer đã chuyển và backlog cũ đã hết hoặc có thể xử lý riêng.

Với API request, có thể triển khai server mới hỗ trợ cả field cũ và mới trước khi cập nhật client để gửi field mới. Khi client đã chuyển, server mới có thể đánh dấu field cũ deprecated và loại bỏ trong một release sau theo chính sách versioning.

Không phải mọi thay đổi đều có thứ tự consumer trước producer. Nếu thay đổi chỉ được consumer mới đọc nhưng producer cũ không phát, có thể cần triển khai producer trước hoặc dùng một bước adapter. Hãy xác định chiều tương thích cụ thể và lập ma trận các phiên bản có thể cùng tồn tại.

## 11. Deprecation và loại bỏ hợp đồng cũ

Deprecation là giai đoạn thông báo một endpoint, field hoặc message format sẽ ngừng được hỗ trợ trong tương lai. Deprecation không đồng nghĩa với việc đã xóa; nó tạo thời gian để consumer chuyển đổi.

Một quy trình deprecation tốt nên:

- Xác định chính xác endpoint, field, enum value hoặc schema version sắp ngừng hỗ trợ.
- Công bố phiên bản thay thế và hướng dẫn chuyển đổi.
- Thông báo thời điểm dự kiến ngừng hỗ trợ và chính sách gia hạn nếu có.
- Thu thập telemetry để biết consumer nào còn sử dụng contract cũ.
- Cung cấp test hoặc môi trường thử nghiệm cho consumer.
- Ngừng phát dữ liệu cũ trước, sau đó mới xóa khả năng đọc nếu mô hình giao tiếp yêu cầu.
- Giữ log và tài liệu về thời điểm kết thúc hỗ trợ.

Với API public, server có thể dùng header hoặc tài liệu để thông báo deprecation/sunset theo chính sách đã công bố. Với message nội bộ, có thể dùng schema registry, consumer inventory và metric theo schema version. Không nên xóa field chỉ vì nhóm phát triển chính đã chuyển; còn có thể tồn tại consumer batch, báo cáo hoặc tích hợp đối tác ít hoạt động.

## 12. Versioning API và schema

Versioning giúp biểu đạt thay đổi không tương thích, nhưng không thay thế việc thiết kế thay đổi tương thích khi có thể.

Các cách thường gặp:

- **URI versioning:** `/v1/orders`, `/v2/orders`. Dễ quan sát và routing, nhưng có thể tạo nhiều route phải duy trì.
- **Header/media type versioning:** client chỉ định phiên bản qua header hoặc content negotiation. URL ổn định hơn nhưng cần công cụ và log hiển thị rõ version.
- **Schema/event version:** metadata message chứa `eventVersion` hoặc subject/schema version. Hữu ích khi producer và consumer phát hành độc lập.
- **Package/protocol version:** version của SDK, protobuf package hoặc contract artifact được quản lý cùng pipeline.

Nên tạo major version mới khi thay đổi không thể giữ tương thích trong hợp đồng đã công bố. Các thay đổi additive và an toàn thường có thể nằm trong cùng major version. Cần định nghĩa chính sách versioning rõ để client biết thời gian hỗ trợ, cách nâng cấp và cách xử lý server hỗ trợ nhiều phiên bản cùng lúc.

Không nên tăng version cho mọi thay đổi nhỏ nếu hợp đồng vẫn tương thích, vì điều đó làm tăng chi phí duy trì. Ngược lại, không nên giấu một breaking change dưới cùng version chỉ vì endpoint hoặc message name không đổi.

## 13. Contract testing và kiểm tra tương thích tự động

Contract test xác minh một bên cung cấp và một bên tiêu thụ cùng hiểu một hợp đồng cụ thể. Nó giúp phát hiện thay đổi phá vỡ trước khi deploy.

Các loại kiểm tra hữu ích:

- **Provider contract test:** xác nhận server mới vẫn đáp ứng các request và response mà client đang phụ thuộc.
- **Consumer-driven contract test:** consumer mô tả phần contract nó cần; provider chạy test để bảo đảm vẫn đáp ứng các kỳ vọng đó.
- **Schema compatibility check:** registry hoặc CI kiểm tra schema mới theo backward/forward/full policy.
- **Serialization round-trip:** kiểm tra serialize/deserialize giữa các phiên bản library hoặc schema.
- **Golden payload test:** lưu payload đại diện của các phiên bản trước và xác minh consumer mới vẫn xử lý đúng.
- **Compatibility matrix test:** chạy tổ hợp producer/consumer cũ-mới có thể cùng tồn tại trong rollout.
- **Semantic test:** xác minh đơn vị, trạng thái, default, ordering và kết quả nghiệp vụ không bị thay đổi ngoài ý muốn.

Contract test không cần kiểm thử toàn bộ hệ thống ở mọi lần build. Nên tập trung vào các hợp đồng quan trọng, consumer có vòng đời độc lập và thay đổi có khả năng phá vỡ. Kết quả test cần chỉ ra consumer nào bị ảnh hưởng và field/behavior nào không còn tương thích.

## 14. Ví dụ: thêm trạng thái mới vào API và event

Giả sử hệ thống đặt hàng hiện có các trạng thái `PENDING`, `CONFIRMED`, `CANCELLED`. Phiên bản mới cần thêm `ON_HOLD` khi đơn hàng chờ xác minh.

Nếu producer bắt đầu phát `ON_HOLD` trước khi consumer cũ được cập nhật, consumer có thể xử lý sai hoặc từ chối message. Một kế hoạch an toàn gồm:

1. Kiểm kê tất cả consumer: API client, worker, báo cáo, notification service và tích hợp đối tác.
2. Cập nhật consumer để nhận giá trị chưa biết theo cách an toàn; nếu không thể xử lý nghiệp vụ, ghi nhận trạng thái pending/unknown và không suy diễn thành `CANCELLED`.
3. Triển khai consumer mới và kiểm tra payload cũ.
4. Cập nhật API server/producer để có thể phát `ON_HOLD`, nhưng chưa bật luồng tạo trạng thái này.
5. Chạy contract test và thử nghiệm với payload chứa giá trị mới.
6. Bật tính năng theo nhóm nhỏ, theo dõi lỗi parse, dead-letter và kết quả nghiệp vụ.
7. Cập nhật các client còn lại và tài liệu API.
8. Chỉ loại bỏ fallback cũ sau khi xác nhận mọi consumer đã hỗ trợ và backlog đã được xử lý.

Nếu consumer cũ không thể được làm tương thích, có thể cần event version mới hoặc route/topic riêng. Khi đó phải xác định consumer nào nhận version nào và cách chuyển backlog, tránh phát đồng thời hai dạng mà không có deduplication.

## 15. Checklist đánh giá một thay đổi giao tiếp

Trước khi phát hành thay đổi API, schema hoặc message, hãy xác nhận:

- [ ] Đã xác định producer, consumer, client, server và owner của từng contract.
- [ ] Đã nêu rõ đang cần backward compatibility, forward compatibility hay cả hai.
- [ ] Đã kiểm tra field thêm/xóa/đổi tên, kiểu dữ liệu, nullability, default và enum.
- [ ] Đã đánh giá thay đổi ngữ nghĩa, đơn vị đo, status code, error format và retry behavior.
- [ ] Consumer cũ có thể đọc dữ liệu mới theo đúng cách hay không?
- [ ] Consumer mới có thể đọc dữ liệu cũ và backlog cũ hay không?
- [ ] Đã xác định thứ tự triển khai producer/consumer và các tổ hợp phiên bản cùng tồn tại.
- [ ] Đã chạy schema compatibility check, contract test và payload regression test phù hợp.
- [ ] Đã xác định deprecation period và cách đo consumer còn dùng contract cũ.
- [ ] Đã có kế hoạch versioning nếu thay đổi không thể tương thích.
- [ ] Đã theo dõi lỗi parse, unknown enum, dead-letter, latency và kết quả nghiệp vụ sau rollout.
- [ ] Đã xác định thời điểm an toàn để ngừng hỗ trợ contract cũ.

## 16. Những sai lầm thường gặp

- **Cho rằng thêm field luôn an toàn:** client sinh code hoặc consumer strict parser có thể từ chối field chưa biết.
- **Thêm field request bắt buộc ngay lập tức:** client cũ chưa gửi field sẽ bị lỗi.
- **Thêm enum value mà không kiểm tra consumer:** nhánh xử lý mặc định có thể crash hoặc diễn giải sai trạng thái.
- **Đổi ý nghĩa nhưng giữ tên field:** dữ liệu hợp lệ về cú pháp nhưng sai về nghiệp vụ.
- **Triển khai producer trước consumer:** message mới tới consumer cũ và bị từ chối hoặc xử lý sai.
- **Chỉ test schema mới với dữ liệu mới:** bỏ qua backlog và payload được tạo từ phiên bản cũ.
- **Xóa field sau khi client chính đã chuyển:** consumer ít hoạt động hoặc đối tác vẫn có thể phụ thuộc.
- **Tái sử dụng protobuf field number:** dữ liệu wire cũ có thể bị giải mã thành field khác.
- **Coi schema registry là đủ:** registry không phát hiện mọi thay đổi ngữ nghĩa hoặc hành vi runtime.
- **Tạo version mới nhưng không có chính sách hỗ trợ:** client không biết thời điểm và cách chuyển đổi.

Tương thích ngược và tương thích xuôi giúp các thành phần giao tiếp được trong giai đoạn nhiều phiên bản cùng tồn tại. Hãy xác định chiều tương thích theo vai trò đọc/ghi, giữ hợp đồng cũ trong thời gian chuyển tiếp, kiểm thử cả payload cũ lẫn mới và chỉ loại bỏ contract sau khi đã biết consumer nào còn sử dụng. Khi một thay đổi không thể tương thích, cần versioning, migration và thứ tự rollout rõ ràng để tránh biến việc nâng cấp độc lập thành sự cố dây chuyền.
