# Thay đổi cấu trúc thông điệp, sự kiện và dữ liệu tuần tự hóa

Trong hệ thống phân tán, các dịch vụ thường trao đổi dữ liệu qua HTTP API, message broker, event stream, file hoặc kho dữ liệu. Producer có thể phát hành phiên bản mới trước khi tất cả consumer được nâng cấp; message đã ghi vào queue có thể được đọc nhiều giờ hoặc nhiều ngày sau; dữ liệu lưu trữ có thể được giải tuần tự hóa bởi một phiên bản ứng dụng được triển khai trong tương lai. Vì vậy, thay đổi cấu trúc dữ liệu cần duy trì khả năng giao tiếp giữa các phiên bản trong suốt thời gian chuyển tiếp.

Tương thích phiên bản của message, event và dữ liệu tuần tự hóa là khả năng các thành phần ở những thời điểm phát hành khác nhau vẫn hiểu và xử lý dữ liệu theo hợp đồng đã thống nhất. Điều này đặc biệt quan trọng trong rolling deployment, canary, rollback, xử lý lại message và migration dữ liệu. Một thay đổi có thể vượt qua unit test nhưng vẫn làm consumer cũ lỗi khi gặp field mới, enum mới, kiểu dữ liệu đổi hoặc payload đã được lưu từ lâu.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, nội dung này nối quản lý artifact và rollout với hợp đồng dữ liệu giữa các phiên bản. Mục tiêu là thiết kế schema có thể tiến hóa, triển khai producer và consumer theo thứ tự an toàn, duy trì khả năng đọc dữ liệu cũ và có kế hoạch xử lý khi cần thay đổi không tương thích.

## 1. Message, event và dữ liệu tuần tự hóa

Ba khái niệm liên quan nhưng có phạm vi khác nhau:

- **Message:** đơn vị dữ liệu được gửi từ một thành phần đến thành phần khác, thường qua queue hoặc broker. Message có thể là lệnh, yêu cầu, phản hồi hoặc thông tin cần xử lý.
- **Event:** bản ghi mô tả một điều đã xảy ra trong miền nghiệp vụ, chẳng hạn OrderCreated, PaymentAuthorized hoặc UserEmailChanged. Event thường được xem là dữ liệu bất biến sau khi phát hành.
- **Dữ liệu tuần tự hóa (serialized data):** biểu diễn dữ liệu trong một định dạng có thể truyền hoặc lưu trữ, ví dụ JSON, Protocol Buffers, Avro, XML hoặc một định dạng nhị phân riêng.

Một message có thể mang một event, nhưng không phải message nào cũng là event. Ví dụ, GenerateInvoice là command yêu cầu thực hiện công việc; InvoiceGenerated là event ghi nhận kết quả đã xảy ra. Việc phân biệt giúp xác định ai sở hữu schema, ai có thể thay đổi dữ liệu và consumer nên phản ứng như thế nào.

Hợp đồng dữ liệu thường gồm:

1. Cấu trúc payload và kiểu của từng trường.
2. Trường bắt buộc, tùy chọn, nullable và giá trị mặc định.
3. Quy tắc định danh, thời gian, tiền tệ và đơn vị đo.
4. Ngữ nghĩa nghiệp vụ của từng trường.
5. Quy tắc encoding, serialization và schema version.
6. Envelope hoặc metadata để định tuyến, truy vết và xử lý trùng.
7. Chính sách tương thích giữa producer và consumer.

Một payload giải mã thành công chưa chắc có ý nghĩa nghiệp vụ đúng. Ví dụ, đổi trường amount từ đơn vị đồng sang đơn vị nghìn đồng vẫn là một con số hợp lệ nhưng có thể làm sai toàn bộ giao dịch. Tương thích cần bao gồm cả cấu trúc lẫn ngữ nghĩa.

## 2. Vì sao schema cần tương thích qua nhiều phiên bản?

Trong hệ thống triển khai liên tục, producer và consumer hiếm khi được nâng cấp cùng một thời điểm. Có thể tồn tại các tình huống:

- Producer mới gửi message cho consumer cũ.
- Consumer mới đọc message cũ còn nằm trong queue.
- Một consumer chạy nhiều replica với hai phiên bản trong rollout.
- Event được phát ra hôm nay nhưng được replay sau vài tuần.
- File đã lưu từ phiên bản cũ được đọc bởi ứng dụng mới.
- Rollback đưa code cũ trở lại trong khi dữ liệu mới đã được ghi.

Nếu schema mới chỉ tương thích với chính nó, quá trình rollout có thể tạo ra một khoảng thời gian mà các phiên bản không thể giao tiếp. Lỗi có thể xuất hiện muộn, khi message đến consumer chậm hoặc khi một quy trình replay được kích hoạt.

Ví dụ: phiên bản 1 phát event có trường customer_name; phiên bản 2 đổi tên thành display_name và xóa trường cũ. Producer phiên bản 2 gửi event mới, consumer phiên bản 1 vẫn đang chạy và chỉ đọc customer_name. Consumer cũ có thể bỏ qua dữ liệu, tạo giá trị rỗng hoặc thất bại tùy cách deserialize. Nếu event đã nằm trong queue, việc rollback producer cũng không làm các message mới biến mất.

Tương thích schema là điều kiện để triển khai độc lập producer và consumer mà không cần phát hành đồng bộ toàn bộ hệ thống.

## 3. Backward, forward và full compatibility

Các thuật ngữ này mô tả khả năng đọc giữa schema cũ và schema mới. Quy ước phổ biến:

- **Backward compatibility:** consumer/reader dùng schema mới có thể đọc dữ liệu được ghi bằng schema cũ.
- **Forward compatibility:** consumer/reader dùng schema cũ có thể đọc dữ liệu được ghi bằng schema mới.
- **Full compatibility:** cả hai chiều đều được hỗ trợ; schema cũ và mới có thể đọc dữ liệu của nhau theo quy tắc của định dạng và registry.
- **Breaking change:** thay đổi làm ít nhất một chiều đọc hoặc ngữ nghĩa bị phá vỡ.

| Quan hệ | Câu hỏi kiểm tra | Ví dụ thường gặp |
|---|---|---|
| Backward | Code mới có đọc được message cũ không? | Thêm field mới có default hợp lệ |
| Forward | Code cũ có đọc được message mới không? | Consumer cũ bỏ qua field không biết |
| Full | Cả code cũ và mới có đọc được dữ liệu do bên kia ghi không? | Thay đổi tùy định dạng, thường cần field tùy chọn và quy tắc mặc định |
| Không tương thích | Có phiên bản nào không thể parse hoặc hiểu dữ liệu không? | Đổi kiểu, xóa field bắt buộc hoặc đổi ngữ nghĩa |

Cách diễn giải cụ thể của một schema registry có thể xác định compatibility theo writer schema và reader schema, vì vậy phải đọc đúng quy ước của công cụ đang dùng. Không nên chỉ dựa vào tên chế độ để kết luận mọi thay đổi đều an toàn.

Tương thích cấu trúc cũng chưa đủ. Nếu status PAID đổi ý nghĩa từ “đã nhận yêu cầu thanh toán” sang “tiền đã được quyết toán”, consumer có thể parse thành công nhưng hiểu sai nghiệp vụ. Thay đổi ngữ nghĩa cũng cần được xem là thay đổi hợp đồng.

## 4. Các thay đổi schema thường an toàn và không an toàn

Một số thay đổi thường dễ tương thích hơn, nhưng luôn cần xét định dạng, reader và cách sử dụng:

| Thay đổi | Rủi ro | Cách xử lý |
|---|---|---|
| Thêm field tùy chọn | Consumer cũ có thể bỏ qua; consumer mới cần xử lý khi field vắng mặt | Xác định default/nullable và kiểm tra reader cũ |
| Thêm field bắt buộc | Dữ liệu cũ không có field đó | Thêm theo giai đoạn; hỗ trợ default hoặc backfill |
| Xóa field | Consumer cũ có thể vẫn cần field | Ngừng ghi trước, kiểm tra consumer, rồi mới ngừng đọc và xóa |
| Đổi tên field | Reader cũ và mới dùng tên khác nhau | Giai đoạn dual-write/dual-read hoặc version schema mới |
| Đổi kiểu dữ liệu | Có thể không parse hoặc mất độ chính xác | Thêm field mới, chuyển đổi có kiểm soát |
| Thêm giá trị enum | Consumer cũ có thể không nhận diện giá trị mới | Có giá trị fallback/unknown và xử lý rõ ràng |
| Đổi đơn vị hoặc ý nghĩa | Parse vẫn thành công nhưng nghiệp vụ sai | Đổi tên/phiên bản field và migration rõ ràng |
| Đổi định dạng serialization | Reader có thể không nhận diện wire format | Dùng content type/schema ID và lộ trình chuyển đổi |

Không có quy tắc “thêm field luôn an toàn” áp dụng cho mọi consumer. Một consumer có thể dùng JSON parser nghiêm ngặt và từ chối thuộc tính lạ; một generated client có thể yêu cầu field mới; một hệ thống ký payload có thể coi mọi byte thay đổi là chữ ký không hợp lệ. Cần kiểm tra hành vi thật của thư viện và hợp đồng.

## 5. Quy tắc thiết kế field để schema dễ tiến hóa

Khi thiết kế schema mới, nên ưu tiên:

- Dùng tên field mô tả ý nghĩa nghiệp vụ, không gắn chặt vào tên biến nội bộ.
- Phân biệt field bắt buộc, tùy chọn và nullable.
- Định nghĩa default có ý nghĩa rõ ràng; không dùng giá trị giả như 0 hoặc chuỗi rỗng nếu chúng có thể bị hiểu là dữ liệu thật.
- Dùng kiểu dữ liệu đủ khả năng biểu diễn giá trị và phạm vi dự kiến.
- Xác định rõ đơn vị của tiền, thời gian, dung lượng và tỷ lệ.
- Không tái sử dụng field đã bỏ cho một mục đích khác.
- Dự trù cách xử lý giá trị enum hoặc field chưa biết.
- Giữ schema nhỏ, ổn định và tránh lồng ghép không cần thiết.
- Tách metadata vận chuyển khỏi dữ liệu nghiệp vụ.
- Ghi rõ ngữ nghĩa, constraint và ví dụ hợp lệ trong tài liệu schema.

Với field số tiền, nên xác định currency và cách biểu diễn decimal. Dùng floating-point cho tiền có thể tạo sai số nhị phân; thường nên dùng integer theo đơn vị nhỏ nhất hoặc decimal representation có scale được quy định. Với thời gian, ưu tiên timestamp có múi giờ hoặc quy ước UTC rõ ràng; không gửi chuỗi ngày giờ không có timezone nếu consumer có thể diễn giải khác nhau.

## 6. Thêm field mới theo cách tương thích

Giả sử event OrderCreated hiện có cấu trúc:

~~~json
{
  "event_id": "evt-901",
  "order_id": "ord-125",
  "customer_id": "cus-32",
  "total_amount": 1250000
}
~~~

Phiên bản mới muốn thêm currency và sales_channel. Một schema mở rộng có thể là:

~~~json
{
  "event_id": "evt-901",
  "order_id": "ord-125",
  "customer_id": "cus-32",
  "total_amount": 1250000,
  "currency": "VND",
  "sales_channel": "web"
}
~~~

Cần xác định cách consumer cũ xử lý thuộc tính lạ. Với JSON parser phổ biến, thuộc tính chưa biết thường được bỏ qua nếu không bật chế độ nghiêm ngặt, nhưng đây không phải bảo đảm của JSON hay mọi thư viện. Consumer mới phải có quy tắc khi đọc event cũ chưa có currency hoặc sales_channel.

Ví dụ, nếu tất cả event lịch sử đều dùng VND, có thể định nghĩa default VND trong lớp chuyển đổi của consumer mới. Chỉ dùng default khi miền nghiệp vụ bảo đảm điều đó đúng. Nếu dữ liệu cũ có thể thuộc nhiều loại tiền tệ, không được tự gán VND; phải lấy thông tin từ nguồn đáng tin cậy hoặc đánh dấu không xác định.

Trước khi phát hành producer mới, hãy xác nhận consumer mới có thể đọc cả event cũ lẫn mới và consumer cũ không bị lỗi khi nhận event mới.

## 7. Đổi tên hoặc thay kiểu: dùng expand-and-contract

Đổi tên field trực tiếp thường không tương thích. Giả sử customer_name cần được thay bằng display_name. Một quy trình an toàn có thể gồm:

1. **Expand:** thêm display_name trong schema, giữ customer_name.
2. **Deploy readers:** cập nhật consumer để đọc display_name, đồng thời fallback sang customer_name nếu dữ liệu cũ chưa có field mới.
3. **Deploy writers:** producer bắt đầu ghi cả hai field trong giai đoạn chuyển tiếp, với cùng ý nghĩa và quy tắc chuẩn hóa.
4. **Observe:** theo dõi tỷ lệ event có display_name, xác minh mọi consumer đã đọc được field mới.
5. **Stop old writes:** ngừng ghi customer_name sau khi mọi consumer và quy trình replay đã sẵn sàng.
6. **Contract:** chỉ xóa field cũ khỏi schema khi hết thời hạn tương thích và không còn consumer cần nó.

Mẫu này được gọi là expand-and-contract. Nó áp dụng cho message, event, API và database schema. Các bước cần được triển khai theo thứ tự để không tạo khoảng trống tương thích.

Nếu không thể ghi cả hai field hoặc dữ liệu có thể mâu thuẫn, cần xác định một nguồn chuẩn và quy tắc ưu tiên. Không để hai field cùng tồn tại mà không định nghĩa field nào có thẩm quyền.

## 8. Enum và giá trị chưa biết

Enum thường được dùng cho trạng thái, loại sự kiện hoặc phương thức thanh toán. Khi producer thêm giá trị mới, consumer cũ có thể gặp một giá trị mà code không nhận diện.

Ví dụ, phiên bản mới thêm REFUNDED vào enum trạng thái đơn hàng. Consumer cũ chỉ biết PENDING, PAID và CANCELLED. Nếu consumer dùng switch không có nhánh mặc định, nó có thể crash hoặc bỏ qua event.

Cần thiết kế consumer có nhánh xử lý giá trị chưa biết:

- Parse giá trị chưa biết mà không làm hỏng toàn bộ message nếu định dạng hỗ trợ.
- Ghi log/metric để phát hiện enum mới.
- Chuyển sang trạng thái UNKNOWN chỉ khi nghiệp vụ cho phép và không làm sai quyết định quan trọng.
- Không tự suy diễn giá trị mới thành một trạng thái cũ có ý nghĩa khác.
- Với lệnh có tác động, từ chối an toàn hoặc đưa message vào vùng xử lý lỗi nếu không hiểu lệnh.
- Triển khai consumer hỗ trợ enum mới trước khi producer bắt đầu phát giá trị đó.

Cần phân biệt event thông báo và command. Một consumer có thể bỏ qua event mới không liên quan nếu hợp đồng cho phép; nhưng không nên bỏ qua command không hiểu vì như vậy có thể làm mất yêu cầu nghiệp vụ mà không báo lỗi.

## 9. Protocol Buffers và quy tắc field number

Protocol Buffers dùng field number trong wire format. Khi thay đổi .proto, cần giữ các field number đã phát hành ổn định.

Các quy tắc quan trọng:

- Không thay đổi field number của field đang tồn tại.
- Không tái sử dụng field number đã xóa.
- Đánh dấu field number và tên đã bỏ bằng reserved để tránh dùng lại.
- Không thay đổi wire type theo cách không tương thích.
- Ưu tiên thêm field mới với số mới.
- Consumer nên xử lý unknown fields theo hành vi của runtime protobuf.
- Kiểm tra tương thích giữa generated code của các phiên bản.

Ví dụ:

~~~protobuf
message OrderCreated {
  string event_id = 1;
  string order_id = 2;
  int64 total_amount_minor = 3;
  string currency = 4;

  reserved 5;
  reserved "legacy_customer_name";
}
~~~

Nếu field số 5 từng được phát hành rồi bị xóa, phải giữ nó trong danh sách reserved. Không dùng số 5 cho một ý nghĩa mới, vì message cũ có thể được giải mã thành một trường khác và tạo lỗi dữ liệu khó phát hiện.

Việc đổi tên field trong .proto thường không làm thay đổi wire format nếu field number và type giữ nguyên, nhưng có thể ảnh hưởng source API, JSON mapping hoặc generated code. Cần kiểm tra cả binary compatibility lẫn JSON representation nếu hệ thống sử dụng cả hai.

## 10. Avro, schema registry và reader/writer schema

Avro thường lưu dữ liệu cùng schema hoặc tham chiếu đến schema được quản lý trong registry. Khi đọc, hệ thống có thể dùng writer schema của dữ liệu và reader schema của ứng dụng hiện tại để giải quyết khác biệt.

Một số quy tắc thường gặp:

- Thêm field mới có default trong reader schema có thể cho phép reader mới đọc dữ liệu cũ không có field đó.
- Xóa field khỏi reader schema có thể cho phép reader bỏ qua field có trong writer schema cũ.
- Đổi kiểu chỉ tương thích khi Avro hỗ trợ promotion phù hợp và dữ liệu nằm trong phạm vi hợp lệ.
- Union type cần được xử lý đúng ở cả writer và reader schema.
- Default phải hợp lệ với schema và có ngữ nghĩa rõ ràng.

Schema registry có thể áp dụng các chế độ như BACKWARD, FORWARD, FULL hoặc các biến thể có so sánh với nhiều phiên bản trước. Chế độ cụ thể quyết định registry kiểm tra schema mới với phiên bản nào và theo hướng nào. Cần cấu hình policy theo nhu cầu lưu trữ và thời gian sống của message.

Registry giúp phát hiện thay đổi cấu trúc không tương thích trước khi producer phát hành, nhưng không tự kiểm chứng ngữ nghĩa nghiệp vụ. Thay đổi đơn vị tiền, ý nghĩa trạng thái hoặc quy tắc tính toán vẫn cần review và test riêng.

## 11. Versioning của event và envelope

Không phải mọi field thay đổi đều cần tạo một event type mới. Có thể tiến hóa schema theo cách tương thích trong cùng event type. Khi thay đổi lớn làm đổi ngữ nghĩa hoặc không thể đọc tương thích, nên cân nhắc versioning rõ ràng.

Một event envelope có thể chứa:

~~~json
{
  "event_id": "evt-901",
  "event_type": "OrderCreated",
  "schema_version": 2,
  "occurred_at": "2026-12-02T08:30:00Z",
  "producer": "order-service",
  "correlation_id": "corr-77",
  "payload": {
    "order_id": "ord-125",
    "total_amount_minor": 1250000,
    "currency": "VND"
  }
}
~~~

Envelope nên phân biệt metadata vận chuyển với payload nghiệp vụ. Các trường thường hữu ích gồm:

- Event ID duy nhất để chống xử lý trùng.
- Event type hoặc subject.
- Schema ID/version.
- Thời điểm sự kiện xảy ra, theo chuẩn timezone thống nhất.
- Producer/source.
- Correlation ID và causation ID để truy vết luồng xử lý.
- Tenant hoặc partition key nếu kiến trúc yêu cầu.

Version trong envelope chỉ hữu ích nếu consumer biết cách xử lý từng version. Cần định nghĩa rõ khi gặp version mới hơn: parse bằng schema registry, dùng adapter, chuyển sang dead-letter queue hoặc từ chối có kiểm soát. Không nên mặc định rằng consumer có thể xử lý mọi version chỉ vì payload vẫn là JSON.

## 12. Chọn chiến lược versioning

Có một số chiến lược phổ biến:

| Chiến lược | Cách thực hiện | Khi phù hợp |
|---|---|---|
| Additive evolution | Thêm field tùy chọn, giữ field cũ | Thay đổi nhỏ và tương thích |
| Explicit schema version | Gắn version hoặc schema ID vào message | Cần chọn reader/adapter theo version |
| New event type | Phát event type mới khi ngữ nghĩa thay đổi lớn | Consumer cần phân biệt rõ hành vi |
| Versioned topic/stream | Tạo topic hoặc stream mới cho hợp đồng mới | Cần tách consumer và retention theo version |
| Upcasting | Chuyển event cũ sang biểu diễn nội bộ mới khi đọc | Lưu trữ event dài hạn và cần một mô hình nội bộ thống nhất |
| Dual-read/dual-write | Đọc hoặc ghi cả schema cũ và mới trong giai đoạn chuyển đổi | Migration cần thời gian và nhiều producer/consumer |

Không nên tạo version mới cho mọi lần thêm field nhỏ nếu có thể duy trì tương thích. Quá nhiều version làm tăng số nhánh code, test matrix và gánh nặng vận hành. Ngược lại, không nên cố giữ cùng một event type khi ngữ nghĩa đã thay đổi đến mức consumer cũ sẽ diễn giải sai.

Một quy tắc hữu ích: thay đổi cấu trúc nhỏ và có cách fallback rõ ràng có thể tiến hóa schema; thay đổi ý nghĩa nghiệp vụ hoặc semantics của event thường cần version hoặc event type mới.

## 13. Consumer phải xử lý dữ liệu cũ và dữ liệu chưa biết

Consumer cần được thiết kế cho việc nhận payload không hoàn toàn giống schema hiện tại. Một số nguyên tắc:

- Chỉ yêu cầu các field thực sự cần cho xử lý.
- Xác định default và fallback cho field vắng mặt.
- Xử lý unknown fields theo policy của parser.
- Kiểm tra kiểu, phạm vi và invariant nghiệp vụ sau deserialize.
- Phân biệt lỗi parse, lỗi validation và lỗi nghiệp vụ.
- Đưa message không thể xử lý vào dead-letter queue hoặc vùng quarantine với lý do rõ.
- Giữ raw payload và metadata đủ để điều tra/replay theo chính sách dữ liệu.
- Không bỏ qua lỗi bắt buộc rồi báo xử lý thành công.

Mô hình tolerant reader giúp consumer chịu được field mới không ảnh hưởng đến nó. Tuy nhiên, “bỏ qua mọi thứ không hiểu” có thể nguy hiểm với command hoặc event có ý nghĩa quan trọng. Tính khoan dung cần được giới hạn bởi hợp đồng: bỏ qua field mở rộng không ảnh hưởng xử lý, nhưng từ chối giá trị làm thay đổi kết quả nghiệp vụ mà consumer không hiểu.

## 14. Rolling deployment khi producer và consumer khác phiên bản

Trong rollout, nhiều phiên bản có thể cùng chạy. Cần xác định ma trận tương thích giữa producer và consumer:

| Producer | Consumer | Câu hỏi cần xác minh |
|---|---|---|
| Cũ | Cũ | Luồng hiện tại có tiếp tục hoạt động không? |
| Cũ | Mới | Consumer mới có đọc dữ liệu lịch sử và message cũ không? |
| Mới | Cũ | Consumer cũ có chịu được message mới không? |
| Mới | Mới | Hợp đồng mới có hoạt động đúng không? |

Thứ tự triển khai thường an toàn hơn khi consumer được nâng cấp trước producer:

1. Mở rộng schema để hỗ trợ cả dạng cũ và mới.
2. Triển khai consumer mới có thể đọc cả hai dạng.
3. Theo dõi consumer mới xử lý message cũ đúng.
4. Triển khai producer mới bắt đầu ghi field/event mới.
5. Theo dõi tỷ lệ message mới, lỗi deserialize và dead-letter.
6. Chờ queue cũ được tiêu thụ hoặc xác định retention/replay window.
7. Ngừng ghi field cũ khi không còn consumer hoặc quy trình cần nó.
8. Loại bỏ code tương thích cũ trong một lần phát hành riêng.

Thứ tự này không phải luôn đúng cho mọi thay đổi. Nếu producer và consumer có quan hệ phụ thuộc đặc biệt, cần lập ma trận tương thích cụ thể. Nguyên tắc là không để producer phát dữ liệu mà mọi consumer đang chạy đều không thể xử lý.

## 15. Replay, retention và dữ liệu lịch sử

Event stream và queue có thể giữ dữ liệu lâu hơn vòng đời của một phiên bản ứng dụng. Một consumer mới có thể được chạy lại từ offset cũ, hoặc nhóm vận hành có thể replay message sau khi sửa lỗi. Do đó, schema cũ vẫn có thể xuất hiện ngay cả khi producer đã ngừng phát nó.

Cần xác định:

- Thời gian lưu message/event.
- Thời điểm sớm nhất có thể replay.
- Các schema/version còn cần hỗ trợ.
- Chính sách lưu schema và serializer metadata.
- Cách chuyển event cũ sang mô hình nội bộ hiện tại.
- Cách xử lý event bị lỗi hoặc không còn được hỗ trợ.
- Khả năng tái tạo dữ liệu đã xử lý và tránh side effect trùng.

Upcaster là lớp chuyển đổi event cũ sang cấu trúc nội bộ mới khi đọc. Ví dụ, event cũ dùng customer_name, upcaster có thể ánh xạ sang display_name. Upcaster nên là hàm xác định, có test với fixture lịch sử và không thay đổi raw event đã lưu.

Không nên xóa schema registry version hoặc dependency giải mã chỉ vì producer đã phát hành phiên bản mới. Hãy giữ schema và decoder đủ lâu để đọc hết dữ liệu còn tồn tại theo retention và replay policy.

## 16. Contract testing và kiểm tra schema trong CI/CD

Contract testing giúp xác minh producer và consumer cùng tuân thủ hợp đồng dữ liệu. Có thể thực hiện ở nhiều cấp:

- **Schema validation:** payload tuân theo JSON Schema, Protobuf, Avro hoặc schema đã khai báo.
- **Compatibility check:** so sánh schema mới với các phiên bản được hỗ trợ.
- **Producer test:** xác minh producer tạo đúng event type, field, type và semantics.
- **Consumer test:** chạy consumer với fixture từ các phiên bản schema cũ và mới.
- **Consumer-driven contract:** consumer công bố những phần của hợp đồng mà nó thực sự phụ thuộc; producer kiểm tra không phá vỡ chúng.
- **Integration test:** gửi message qua broker thật hoặc môi trường kiểm thử để xác minh serialization, routing, retry và acknowledgement.
- **Replay test:** chạy một tập event lịch sử qua consumer mới để kiểm tra khả năng đọc.

Một pipeline có thể thực hiện:

1. Lint và validate schema.
2. Kiểm tra compatibility với registry hoặc tập schema chuẩn.
3. Sinh code nếu dùng generated client.
4. Chạy unit test với payload cũ/mới.
5. Chạy contract test producer-consumer.
6. Quét artifact và dependency.
7. Chỉ phát hành khi các hợp đồng quan trọng đạt.

Không chỉ kiểm tra schema syntax. Cần test giá trị biên, field vắng mặt, null, enum chưa biết, timestamp, số thập phân, payload lớn và dữ liệu lịch sử thực tế đã được làm sạch phù hợp.

## 17. Xử lý message không tương thích và dead-letter queue

Khi consumer không thể parse hoặc validate message, cần có chính sách rõ ràng. Retry một message lỗi schema vô hạn thường không giải quyết được vấn đề và có thể chặn các message khác trong partition hoặc queue.

Một quy trình xử lý:

1. Phân loại lỗi: serialization, schema version không hỗ trợ, validation hay lỗi nghiệp vụ.
2. Ghi nhận event ID, schema ID/version, producer và lý do lỗi.
3. Retry chỉ với lỗi tạm thời như timeout hoặc dependency không sẵn sàng.
4. Chuyển message không thể xử lý vào dead-letter queue/quarantine theo policy.
5. Giữ raw payload và metadata có kiểm soát để điều tra.
6. Sửa consumer hoặc tạo adapter/upcaster.
7. Replay có giới hạn, theo dõi idempotency và kết quả.
8. Đối soát số message đã xử lý, bị bỏ qua hoặc còn tồn đọng.

DLQ không phải nơi lưu trữ vô thời hạn. Cần retention, quyền truy cập, cảnh báo và quy trình xử lý. Khi replay, tránh đưa message lỗi trở lại queue chính với tốc độ không kiểm soát.

## 18. Ví dụ: đổi cấu trúc event thanh toán

Giả sử event cũ PaymentCaptured chứa:

~~~json
{
  "event_type": "PaymentCaptured",
  "schema_version": 1,
  "payment_id": "pay-410",
  "amount": 1250000
}
~~~

Phiên bản mới cần hỗ trợ nhiều loại tiền và phân biệt số tiền trước/sau phí. Thay đổi trực tiếp amount từ integer sang object có thể làm consumer cũ lỗi. Một cách chuyển đổi an toàn hơn:

**Giai đoạn 1 — mở rộng:** thêm amount_minor và currency, giữ amount cũ. Consumer mới đọc field mới nếu có; nếu không, dùng adapter từ schema v1 theo quy tắc đã xác định.

**Giai đoạn 2 — cập nhật consumer:** triển khai consumer hỗ trợ cả schema v1 và v2. Chạy replay test trên event cũ và xác minh kết quả.

**Giai đoạn 3 — cập nhật producer:** bắt đầu ghi amount_minor và currency, đồng thời duy trì amount cũ trong thời gian tương thích nếu ngữ nghĩa cho phép. Nếu amount không thể biểu diễn cùng ngữ nghĩa, cần phát event version/type mới thay vì ghi hai giá trị dễ gây hiểu nhầm.

**Giai đoạn 4 — quan sát:** theo dõi tỷ lệ event v1/v2, lỗi deserialize, DLQ, số consumer cũ và kết quả đối soát.

**Giai đoạn 5 — thu hẹp:** sau khi hết retention/replay window và mọi consumer đã chuyển đổi, ngừng ghi field cũ. Việc loại bỏ field cũ được thực hiện trong một lần thay đổi schema riêng.

Trong suốt quá trình, event ID phải giữ ổn định cho cùng một sự kiện logic; consumer cần idempotency để replay hoặc retry không tạo giao dịch trùng. Dữ liệu tiền phải có đơn vị và currency rõ ràng, không chỉ đổi tên trường.

## 19. Checklist trước khi thay đổi schema

Về hợp đồng:

- [ ] Xác định producer, consumer, broker, file store và các reader lịch sử.
- [ ] Ghi rõ schema, field, type, required/optional/nullability và default.
- [ ] Xác định backward, forward hoặc full compatibility cần đạt.
- [ ] Đánh giá thay đổi ngữ nghĩa, đơn vị đo và quy tắc nghiệp vụ.
- [ ] Có schema version hoặc schema ID khi cần.
- [ ] Không tái sử dụng field number/tag đã phát hành.
- [ ] Có cách xử lý unknown field, enum và version mới.

Về triển khai:

- [ ] Consumer mới đọc được dữ liệu cũ.
- [ ] Consumer cũ chịu được dữ liệu mới hoặc producer chưa phát dữ liệu mới.
- [ ] Thứ tự rollout producer/consumer được xác định.
- [ ] Có giai đoạn dual-read/dual-write nếu cần.
- [ ] Có kế hoạch migration/backfill hoặc upcasting.
- [ ] Replay window và retention được tính đến.
- [ ] DLQ, retry và idempotency đã được kiểm thử.

Về xác minh:

- [ ] Schema compatibility check chạy trong CI.
- [ ] Contract test có fixture từ nhiều phiên bản.
- [ ] Integration test xác minh serialization và broker.
- [ ] Replay test kiểm tra dữ liệu lịch sử.
- [ ] Metric theo dõi lỗi parse, unknown enum và DLQ.
- [ ] Có phương án rollback hoặc forward-fix cho từng giai đoạn.
- [ ] Chỉ xóa field/schema cũ khi không còn consumer hoặc dữ liệu cần nó.

## Kết luận

Cấu trúc message, event và dữ liệu tuần tự hóa là hợp đồng giữa các thành phần có thể được triển khai ở những thời điểm khác nhau. Muốn thay đổi an toàn, cần hiểu backward và forward compatibility, thiết kế field có thể tiến hóa, giữ nguyên định danh wire format, quản lý version và triển khai producer-consumer theo thứ tự. Contract test, schema registry, replay test, upcasting, idempotency và dead-letter handling giúp phát hiện hoặc xử lý dữ liệu không tương thích. Khi tính cả message đang tồn tại và dữ liệu lịch sử, nhóm có thể rollout, rollback và nâng cấp từng dịch vụ mà không làm đứt gãy luồng dữ liệu.
