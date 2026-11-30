# Truyền context qua message headers

Khi producer đẩy một message vào broker, context đang hoạt động trong bộ nhớ của producer không tự xuất hiện trong consumer. Nếu không truyền metadata cùng message, Datadog có thể thấy hai dịch vụ đều hoạt động nhưng không nối được quan hệ phát sinh giữa chúng. Logs của consumer cũng có thể thuộc một trace mới, khiến việc tìm nguyên nhân và tính đường đi của dữ liệu khó hơn.

Bài học thuộc chương **Luồng dữ liệu**, hướng dẫn truyền context qua message headers để hỗ trợ APM và Data Streams Monitoring (DSM), đồng thời giữ rõ ID nghiệp vụ. Ví dụ chính dùng mô hình producer–broker–consumer và cách nghĩ về Kafka; các transport như RabbitMQ, SQS hoặc Pub/Sub cần carrier và integration tương ứng. Các tên queue, message và ID trong bài là dữ liệu minh họa, không phải kết quả đã chạy trên một hệ thống thật.

## 1. Hiểu context cần vượt qua ranh giới nào

```mermaid
flowchart LR
    A[Request hoặc công việc nguồn] --> B[Producer tạo message]
    B -->|Inject context vào carrier| C[Broker lưu và chuyển message]
    C -->|Message cùng metadata| D[Consumer extract context]
    D --> E[Xử lý, ghi log và gọi downstream]
    E -->|Inject context của bước mới| F[Message tiếp theo nếu có]
```

Ranh giới quan trọng là **context trong tiến trình** chuyển thành **metadata đi cùng message**, rồi được khôi phục thành context có phạm vi xử lý tại consumer. Trace context không được truyền bằng cách dùng chung thread, dùng cùng tên service hay đặt hai ứng dụng trong cùng cluster.

Có thể message chờ lâu, consumer ở ngôn ngữ khác, broker phát lại hoặc nhiều consumer nhận cùng một sự kiện. Hợp đồng propagation phải chịu được những điều đó, thay vì chỉ hoạt động trong ví dụ gửi và nhận ngay lập tức.

Một cạnh trên topology hoặc một log có cùng event ID mới là một phần bằng chứng. Cần nghiệm thu cả carrier được giữ nguyên qua transport, extraction đúng và cách consumer tạo span/checkpoint mới.

## 2. Tách ba lớp context

| Lớp | Mục đích | Cách quản lý |
| --- | --- | --- |
| Trace context | Nối quan hệ giữa spans/traces và truyền thông tin tracing liên quan | Propagator/instrumentation tương thích |
| DSM pathway context | Theo dõi đường dữ liệu và các checkpoint phục vụ DSM | Datadog SDK/DSM instrumentation |
| ID nghiệp vụ | Nhận diện event, workflow, causation và xử lý lặp an toàn | Hợp đồng event của ứng dụng |

Trace ID không thay event ID. Một event có thể được giao lại nhiều lần, mỗi lần có span xử lý riêng. Một workflow cũng có thể kéo dài qua nhiều trace theo thiết kế mà vẫn cần một correlation ID nghiệp vụ ổn định.

Pathway context không phải tên khác của `traceparent`. Chỉ chèn W3C Trace Context không tự tạo đầy đủ checkpoint DSM. Ngược lại, thấy topology DSM không chứng minh mọi log và APM trace đã được nối theo request.

Baggage là một cơ chế truyền thuộc tính ứng dụng riêng, không phải chỗ bắt buộc chứa toàn bộ event metadata. Chọn từng thuộc tính theo nhu cầu, tính tương thích và ranh giới dữ liệu.

## 3. Ưu tiên instrumentation được hỗ trợ

Trước khi viết inject/extract thủ công, kiểm tra tổ hợp engine, client library, ngôn ngữ, tracer và phiên bản Agent. Broker được hỗ trợ không có nghĩa mọi wrapper, SDK thay thế hoặc cơ chế callback đều được instrument giống nhau.

Với Datadog, trace propagation thường được SDK thực hiện khi automatic instrumentation hỗ trợ đường gọi. Kafka DSM dùng message headers để truyền context; khả năng hỗ trợ phụ thuộc thư viện và phiên bản tương ứng. [Datadog: Trace Context Propagation](https://docs.datadoghq.com/tracing/trace_collection/trace_context_propagation/), [DSM for Kafka](https://docs.datadoghq.com/data_streams/setup/technologies/kafka/).

Ghi một ma trận trước khi triển khai:

```text
Producer: ngôn ngữ / tracer / client library / version
Transport: broker và message format
Consumer: ngôn ngữ / tracer / client library / version
Trace propagation format inject/extract:
DSM: có auto checkpoint hay phải instrument thủ công
Các bridge, connector hoặc relay ở giữa:
```

Một thư viện ghi message qua API khác với API mà integration hook vào có thể không được bao phủ. Nghiệm thu bằng một message thực trong lab, không chỉ xem process có nạp tracer.

Không thêm manual producer/consumer span và checkpoint cùng lúc với auto instrumentation mà chưa biết phần nào đã có. Duplicate instrumentation có thể làm timeline rối, tăng volume telemetry và đếm công việc không đúng.

## 4. Carrier là nơi chứa metadata, không phải format chung cho mọi broker

Carrier có thể là Kafka headers, AMQP properties/headers, SQS message attributes hoặc Pub/Sub attributes. Chúng khác nhau về kiểu giá trị, tên field, khả năng lặp key và giới hạn kích thước.

| Transport | Điểm cần kiểm tra |
| --- | --- |
| Kafka | Header value là byte array, có thể có nhiều header cùng key |
| RabbitMQ/AMQP | Kiểu giá trị trong header/property và đường client đọc được |
| SQS | Message attributes khác system attributes; có giới hạn số lượng |
| Pub/Sub | Cách ánh xạ attributes của SDK và consumer |
| Bridge/connector | Metadata nào được giữ, đổi tên hoặc bỏ đi |

Kafka Header API có thao tác thêm, lấy tất cả, lấy header cuối và xóa theo key; carrier không đơn giản luôn là dictionary một giá trị. [Apache Kafka: Headers API](https://kafka.apache.org/40/javadoc/org/apache/kafka/common/header/Headers.html).

SQS có message attributes riêng khỏi body và system attributes. Integration có thể đóng gói context theo cách riêng để phù hợp transport, nên không copy nguyên mapping Kafka sang SQS. [AWS: SQS message metadata](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-message-metadata.html).

Tên “headers” trong bài chỉ vai trò carrier. Khi áp dụng, dùng adapter chính thức hoặc tự viết getter/setter đúng kiểu của SDK được chọn.

## 5. Trace Context cần cùng format ở hai phía

Một bên inject format mà bên kia không extract được thì message vẫn được xử lý nhưng tracing có thể bị đứt. Chọn format ở cấp producer/consumer và kiểm tra các hop trung gian. Đừng dựa vào mặc định được nhớ từ một phiên bản cũ.

W3C Trace Context sử dụng các field như `traceparent` và `tracestate` cho metadata tracing chuẩn hóa. Ví dụ giá trị giả định để nhận diện hình dạng:

```text
traceparent: 00-0123456789abcdef0123456789abcdef-0123456789abcdef-01
```

Giá trị này không được dùng cố định cho mọi message. Propagator phải tạo/cập nhật nó từ span context thực theo quy tắc hợp lệ. `tracestate` có quy tắc và thông tin vendor riêng; không sửa bằng phép nối chuỗi tùy ý. [W3C: Trace Context](https://www.w3.org/TR/trace-context/).

Datadog cũng hỗ trợ các format propagation khác. Không tự chuyển một trace ID từ hex sang một số thập phân rồi bỏ phần bit hoặc metadata liên quan để “tương thích”. Dùng SDK/propagator và cấu hình được hỗ trợ theo ngôn ngữ.

Nếu inject nhiều format cho giai đoạn chuyển đổi, chúng cần biểu diễn context nhất quán. Hai bộ header mang hai context khác nhau có thể dẫn tới lựa chọn parent/link khác dự kiến; ghi rõ precedence và nghiệm thu theo phiên bản.

## 6. Producer: inject sau khi có context cho lần gửi

Quy trình khái niệm cho một message:

```text
producer_scope = bắt đầu bước tạo/gửi theo instrumentation đã chọn
try:
    message = tạo body và ID nghiệp vụ
    headers = tạo carrier riêng, giữ các header ứng dụng được phép
    propagator.inject(context_của_bước_gửi, headers, setter_phù_hợp)
    nếu DSM do mình instrument thủ công:
        ghi produce checkpoint bằng API DSM được hỗ trợ
        để API đưa pathway context vào carrier
    gửi message bằng client
    ghi trạng thái gửi theo kết quả client/broker
finally:
    đóng scope theo vòng đời được instrumentation quy định
```

Đây là pseudocode, không phải API cụ thể có thể chạy nguyên văn. Với client gửi bất đồng bộ, thời điểm hoàn tất producer span có thể gắn với callback/ack theo integration, không phải chỉ lúc hàm trả về. Không giữ span gửi mở cho tới khi consumer hoàn tất để giả lập quan hệ.

Carrier phải thuộc message tương ứng; tránh dùng một map mutable toàn cục rồi tái sử dụng giữa nhiều lần gửi đồng thời. Metadata từ message trước có thể làm những workflow độc lập bị nối nhầm.

Giữ app header và tracing header theo hợp đồng rõ ràng. Không xóa toàn bộ headers để inject một field mới, cũng không append nhiều bản trace header cũ mỗi lần retry mà không hiểu quy tắc setter của integration.

## 7. Consumer: extract trước khi xử lý và khép phạm vi sau đó

Pseudocode xử lý một message:

```text
remote_context = extract_hợp_lệ_từ_message_hoặc_context_rỗng
processing_scope = bắt đầu bước consumer theo quan hệ parent/link đã chọn
try:
    activate context của bước xử lý này
    nếu DSM do mình instrument thủ công:
        ghi consume checkpoint bằng carrier của message này
    xử lý nghiệp vụ
    ghi logs trong context hiện tại
    nếu phát message tiếp:
        inject từ bước phát mới, không dùng context cũ bằng tay
    settle/ack theo hợp đồng xử lý nghiệp vụ
finally:
    khép processing scope và khôi phục context trước đó
```

Không mặc định lấy context đang có trên thread worker làm parent khi message không có header. Thread pool có thể đang còn context của công việc khác nếu phạm vi chưa được dọn đúng. Base context và ambient context phải được xử lý có chủ ý theo instrumentation.

Header thiếu hoặc không hợp lệ thường nên làm mất liên kết telemetry theo chính sách đã thiết kế, không tự khiến business handler bỏ message hợp lệ. Phân biệt lỗi parse propagation với lỗi schema hoặc auth của message; chúng không có cùng cách xử lý.

Scope cần khép ở cả nhánh thành công, exception và hủy tác vụ. Một context rò sang message sau nguy hiểm hơn một trace tách, vì nó tạo quan hệ sai trông có vẻ hợp lệ.

## 8. Async context là ranh giới thứ hai sau carrier

Extract header đúng chưa đủ nếu consumer chuyển công việc sang executor, future, coroutine hoặc reactive pipeline rồi context không đi theo. Khi ấy receive span có thể nối được producer nhưng logs và downstream của phần xử lý lại rơi sang trace khác.

Tách hai việc:

1. **Carrier propagation:** message mang context từ process này sang process khác.
2. **In-process propagation:** context của message được giữ đúng trong các tác vụ xử lý liên quan.

Dùng cơ chế capture/restore hoặc instrumentation async được hỗ trợ. Không copy thủ công một trace ID vào biến global hay logger dùng chung để giải quyết mất context. Tại mỗi task cần biết context nào đang active và khi nào phải khôi phục.

Nếu một worker xử lý nhiều message đồng thời, mỗi message cần phạm vi độc lập. Một lần `activate` bên ngoài cả vòng poll có thể vô tình gán mọi message vào một parent, đặc biệt khi batch chứa nhiều nguồn.

Nghiệm thu bằng message có nguồn độc lập chạy xen kẽ, không chỉ một message tuần tự. Kiểm tra log và downstream của A không mang context B sau khi A chậm hoặc ném exception.

## 9. Trace context và ID nghiệp vụ cần hợp đồng riêng

Một bộ metadata ứng dụng giả định:

```text
event_id: evt-lab-0007
correlation_id: workflow-lab-0003
causation_id: evt-lab-0006
schema_version: 2
```

Đây là tên do ứng dụng tự quy ước, không phải header Datadog bắt buộc. Chúng có thể nằm trong envelope/body hoặc carrier theo hợp đồng event. Nếu một field cần tồn tại bền vững để kiểm tra nghiệp vụ, không phụ thuộc vào việc tracing có được bật hay không.

Event ID nhận diện sự kiện logic. Broker delivery ID, Kafka offset hoặc receipt handle có phạm vi và vòng đời riêng; chúng không tự thay event ID ở mọi transport. Correlation ID nối workflow; causation ID có thể chỉ sự kiện trực tiếp tạo ra sự kiện mới.

Idempotency phải dựa trên hợp đồng nghiệp vụ và lưu trữ/trạng thái phù hợp. Trace ID không phải khóa chống xử lý lặp đáng tin cho mọi lần giao/redrive. Tắt sampling hoặc đổi tracing không được làm đổi tính đúng của xử lý message.

Không tự tạo một metric series cho mỗi event/correlation ID. Dùng log/trace hoặc kho nghiệp vụ để tra cứu định danh chi tiết, và giữ tag metric ở mức có số giá trị kiểm soát.

## 10. DSM cần pathway context và checkpoint

Data Streams Monitoring theo dõi luồng qua queue và service. Ở nhánh manual instrumentation, API produce checkpoint đưa context vào carrier; consume checkpoint đọc context của message để nối đường và chuẩn bị cho bước produce tiếp. [Datadog: Manual DSM instrumentation](https://docs.datadoghq.com/data_streams/manual_instrumentation/).

Không tự chế một header mang tên “pathway” rồi coi DSM sẽ nhận. Pathway context là dữ liệu do SDK/API quản lý; coi nó là opaque và dùng carrier adapter đúng. Không decode rồi sửa timestamp/hash theo suy đoán.

Với thư viện được auto instrument, kiểm tra cấu hình bật DSM và phiên bản hỗ trợ thay vì thêm checkpoint lặp. Với thư viện/transport chưa tự động được hỗ trợ, triển khai API manual theo ngôn ngữ, ghi produce/consume ở đúng ranh giới và nghiệm thu topology cùng metrics.

Broker metrics như lag hoặc throughput có thể xuất hiện dù context xuyên message bị mất. Chúng hữu ích nhưng không thay bằng chứng rằng đường producer→consumer đã được DSM nối đúng. APM nối được cũng chưa tự nghiệm thu DSM; cần kiểm tra riêng từng mục tiêu.

## 11. Bridge và connector dễ làm mất metadata

Message có thể qua relay HTTP→queue, connector, stream processor hoặc một service chuyển tiếp. Mỗi thành phần cần một hợp đồng rõ: giữ carrier được phép khi chuyển tiếp nguyên message, hay extract rồi tạo context cho một bước xử lý và message đầu ra mới.

Đừng chỉ kiểm tra producer đầu và consumer cuối. Chụp cấu trúc tên/kiểu header an toàn ở từng ranh giới trong lab để tìm chỗ mất. Giá trị nhạy cảm hoặc toàn bộ baggage không cần được in ra log để biết một header đã tồn tại hay chưa.

Các lỗi thường gặp gồm serializer chỉ copy body/key, wrapper tạo record mới không copy headers, gateway allowlist bỏ field, mapping String/Binary sai và consumer không yêu cầu các message attributes cần đọc.

Khi service thực sự xử lý rồi phát sự kiện mới, dùng instrumentation của bước gửi mới từ processing context hiện hành. Copy nguyên trace header cũ có thể làm mất bước trung gian hoặc gán quan hệ không đúng. Với passthrough thật, giữ carrier theo integration và trust boundary đã thống nhất.

## 12. Encoding, chữ hoa/thường và header trùng cần được quy định

Một carrier text và carrier byte array cần chuyển đổi đúng encoding cho các field text. Không gọi `toString()` trên byte array rồi gửi tên đối tượng thay vì nội dung. Với dữ liệu opaque do SDK sinh, dùng getter/setter mà API yêu cầu.

Quy tắc header của HTTP không tự áp nguyên cho mọi broker. Một transport có thể phân biệt casing hoặc cho nhiều giá trị cùng key; adapter cần tuân thủ integration. Đừng normalize toàn bộ tên và giá trị bằng lowercase nếu giá trị phải giữ nguyên.

Khi trùng key, cần biết extractor dùng giá trị nào hoặc có coi dữ liệu không hợp lệ. Setter phải có hành vi có chủ ý khi inject lại. Không chỉ dùng `add` vô hạn trong một record được tái sử dụng qua retry.

Nếu một allowlist chỉ giữ `traceparent` nhưng loại `tracestate`, baggage hoặc DSM carrier cần thiết, kết quả có thể chỉ nối một phần tính năng. Danh sách giữ/bỏ cần dựa trên propagator và chính sách dữ liệu, không dựa trên header tình cờ thấy ở một lần thử.

## 13. Retry, redelivery và re-publish không có cùng vòng đời

| Tình huống | Cách nghĩ về context | Điều cần giữ riêng |
| --- | --- | --- |
| Broker giao lại cùng message | Message vẫn mang creation context đã lưu | Mỗi lần xử lý là một attempt/span mới |
| Client thử gửi lại sau lỗi | Theo semantics của client/instrumentation | Tránh tái dùng carrier mutable sai |
| Consumer publish sang retry queue | Có bước produce mới theo processing context | Event ID/attempt và chính sách idempotency |
| DLQ redrive/replay sau lâu | Có thể cần trace mới và link theo khả năng hỗ trợ | Không sửa lịch sử như chưa từng thất bại |

Không tái dùng span ID xử lý cũ cho mọi lần giao. Quan hệ và sampling của trace còn theo thư viện, nhưng các attempt phải có thể phân biệt trong log/telemetry phù hợp.

Retry không tự an toàn vì context còn nguyên. Thao tác nghiệp vụ đã có thể hoàn tất trước timeout/ack loss. Event ID, idempotency và trạng thái kết quả cần được kiểm tra độc lập với việc trace có nối hay không.

Replay qua thời gian dài có thể ra ngoài thời gian giữ trace ban đầu. Giữ correlation nghiệp vụ bền vững, và chọn continuation hoặc link/new trace theo mục tiêu cùng integration. Không hứa mọi workflow nhiều ngày sẽ luôn hiển thị thành một cây duy nhất trong UI.

## 14. Fan-out: một nguồn, nhiều nhánh

Một message có thể được nhiều subscription hoặc consumer group độc lập xử lý. Các nhánh cùng bắt nguồn từ creation context không có nghĩa chúng chạy nối tiếp hoặc consumer đầu là parent của consumer sau.

```mermaid
flowchart LR
    P[Producer của sự kiện] --> B[Topic hoặc exchange]
    B --> C1[Consumer thanh toán]
    B --> C2[Consumer phân tích]
    B --> C3[Consumer thông báo]
```

Mỗi nhánh cần extract từ message mà mình nhận, tạo phạm vi xử lý riêng và có service identity đúng. Nhiều consumer cùng đọc không phải lý do sửa một header dùng chung thành context của nhánh cuối.

Theo dõi kết quả từng nhánh và mục tiêu nghiệp vụ phù hợp. Producer ack thành công không chứng minh mọi consumer đã hoàn tất; một nhánh lỗi cũng không tự nói các nhánh khác thất bại.

Khi tính throughput hoặc end-to-end latency DSM, xác định đường/nhánh đang đọc. Fan-out làm số lượt xử lý ở các nhánh có thể lớn hơn số event được tạo, nên không cộng chúng rồi gắn nhãn số event duy nhất.

## 15. Batch và fan-in cần quan hệ nhiều nguồn

Một batch receive có thể chứa message từ nhiều trace. Không chọn context của message đầu làm parent cho mọi message còn lại chỉ để có một trace liền mạch. Nếu xử lý từng message độc lập, giữ carrier và phạm vi riêng theo message.

Một bước xử lý thực sự gom nhiều message không thể có nhiều parent trong mô hình span một parent. Span links là cơ chế có thể biểu diễn liên hệ với nhiều creation context; lựa chọn parent/link còn tùy instrumentation, ambient context và cách xử lý. [OpenTelemetry: messaging span conventions](https://opentelemetry.io/docs/specs/semconv/messaging/messaging-spans/).

Batch send cũng cần hiểu context nào đại diện mỗi message và span nào đại diện thao tác gửi chung. Đừng dùng một ID nghiệp vụ cho toàn batch nếu hợp đồng yêu cầu từng event độc lập.

Giới hạn số link và metadata theo thư viện, kích thước batch và chi phí. Nếu không giữ mọi liên hệ chi tiết, ghi mức bao phủ. Không biến một mảng hàng nghìn trace ID thành baggage hay metric tag để né giới hạn mô hình.

## 16. Baggage là metadata đi cùng workflow, không phải kho dữ liệu

Baggage độc lập với Trace Context và được dùng để truyền các thuộc tính ứng dụng. Nó có thể đi qua nhiều hop, nên mỗi key cần mục đích, giới hạn kích thước và chính sách giữ/bỏ. [W3C: Baggage](https://www.w3.org/TR/baggage/).

Ví dụ một thuộc tính có số giá trị hữu hạn như nhóm workload có thể hữu ích trong phạm vi nội bộ được phép. Không đưa mật khẩu, token, email, nội dung đơn hàng hoặc ID khách hàng thật vào baggage chỉ để thuận tìm kiếm.

Baggage không mặc nhiên thành span tag hay log field theo mọi SDK, và việc được truyền không có nghĩa nên biến nó thành metric dimension. Chỉ thêm các field quan sát cần thiết bằng mapping được kiểm soát.

Ở ranh giới không tin cậy hoặc ra ngoài tổ chức, có thể cần loại baggage/context theo chính sách. Kiểm tra kích thước, số key và giá trị không hợp lệ. Dữ liệu tracing không phải bằng chứng danh tính hay quyền truy cập nghiệp vụ; không dùng một header tenant/baggage chưa được xác thực để quyết định authorization.

## 17. Giới hạn transport và hợp đồng envelope

Headers có giới hạn về số lượng, kích thước và kiểu. Context thêm vào vẫn chiếm tài nguyên truyền/lưu; việc body nhỏ không bảo đảm message nằm trong giới hạn nếu metadata quá lớn.

Đừng hardcode một bộ đầy đủ header của transport này sang transport khác. Ví dụ integration SQS có thể gói thông tin Datadog trong một attribute dành cho carrier, khác cách Kafka lưu từng header. Consumer cần đọc đúng cấu trúc và yêu cầu attributes tương ứng theo SDK. [Datadog: propagation qua message queues](https://docs.datadoghq.com/tracing/trace_collection/trace_context_propagation/#additional-use-cases).

Nếu transport không có headers hoặc bridge không giữ được metadata, cần một envelope được quản lý phiên bản và sự hỗ trợ instrumentation phù hợp. Thay body là thay hợp đồng event: consumer cũ, signature, schema và downstream đều có thể bị ảnh hưởng. Không tự nhét context vào payload production để khắc phục tracing mà chưa xem tương thích.

Thiết kế fallback khi thiếu context phải giữ tính đúng message. Telemetry nên cho biết nguồn nào mất propagation; nó không nên trở thành lý do âm thầm bỏ dữ liệu nghiệp vụ.

## 18. Sampling và retention không được nhầm với propagation

Sampling context có thể đi cùng trace để các thành phần có thông tin liên quan; nó không bảo đảm mọi span sẽ được ingest, giữ hoặc hiển thị. Collector/export và retention cũng ảnh hưởng khả năng tìm trace.

Một log consumer có trace ID đúng nhưng trace producer không còn tìm thấy có thể do lưu trữ hoặc sampling, không chỉ do header bị mất. Một trace tách ngay khi consume lại hướng tới extraction/format/scope, nhưng vẫn cần kiểm tra carrier thực tế.

DSM có mục tiêu và pipeline dữ liệu riêng. Không suy từ một trace đã bị bỏ rằng pathway metrics chắc chắn cũng không tồn tại, hoặc từ DSM topology rằng mọi span APM phải có. Nghiệm thu từng loại telemetry bằng tiêu chí riêng.

Đừng đánh giá tỷ lệ xử lý thành công bằng cách đếm những trace đang nhìn thấy khi không có cơ sở về độ bao phủ. Dùng metric nghiệp vụ/broker phù hợp và ghi rõ count, sampling cùng trường hợp redelivery.

## 19. Nghiệm thu carrier theo từng ranh giới

Một bảng kiểm chứng có thể gồm:

| Điểm kiểm tra | Bằng chứng cần lấy | Điều tránh làm |
| --- | --- | --- |
| Trước gửi | Có carrier từ context thật của bước gửi | Gán traceparent cố định |
| Sau serialize/bridge | Tên, kiểu và các field cần thiết còn tồn tại | Chỉ kiểm body/key |
| Khi consumer nhận | Extractor thấy đúng carrier trên message đó | Lấy từ thread context cũ |
| Trong handler | Log/downstream thuộc đúng phạm vi | Dùng global context |
| Message tiếp theo | Bước produce mới nối đúng quan hệ | Copy mù toàn bộ header cũ |
| Sau xử lý lỗi | Context được khép/restore | Rò sang message kế tiếp |

Trong lab, có thể ghi sự hiện diện, kiểu hoặc độ dài header và ID tương quan được phép. Không cần log toàn bộ nội dung headers ở production. Một payload dump có thể làm lộ baggage và metadata nội bộ.

Lưu phiên bản tracer/client cùng cấu hình inject/extract. Hành vi hoạt động ở một cặp phiên bản cần được xem lại khi đổi thư viện, wrapper, connector hoặc format message.

## 20. Tình huống: consumer có dữ liệu nhưng topology bị đứt

Giả sử producer và consumer đều có metrics, APM của mỗi service cũng có request/spans nhưng không thấy quan hệ xuyên topic. Một bridge ở giữa tạo record mới chỉ từ key và body, bỏ headers.

Cách khoanh vấn đề: xác nhận producer đã inject, kiểm tra carrier trước/sau bridge, rồi xác nhận consumer đang extract từ record nhận thực. Nếu header mất đúng tại bridge, sửa mapping ở phạm vi được phép và nghiệm thu lại. Không tăng sampling để chữa metadata chưa tới consumer.

Nếu APM đã nối mà DSM vẫn đứt, kiểm tra DSM enablement/checkpoint và pathway carrier riêng. Nếu DSM nối mà logs rơi trace khác, kiểm tra injection log và scope async trong consumer. Tách triệu chứng theo từng lớp thay vì gọi chung “context không chạy”.

Sau sửa, thử message có header lẫn thiếu header, retry và hai workflow xen kẽ. Một message happy path thành công chưa chứng minh bridge không rò context hoặc làm mất metadata ở batch khác.

## 21. Tình huống: mọi message bỗng thuộc cùng trace

Một producer tạo header map ngoài vòng lặp, inject một lần rồi dùng lại cho mọi event. Hoặc consumer activate context của message đầu bên ngoài vòng xử lý batch. Dữ liệu nhìn như một trace lớn nhưng quan hệ sai.

Kiểm tra lifecycle carrier và scope. Mỗi message độc lập cần context từ bước tạo/gửi đúng; mỗi processing attempt cần phạm vi mà instrumentation định nghĩa. Không dùng cùng span ID để đánh dấu mọi lần thực thi.

Thử hai event nguồn độc lập A/B cùng lúc, cho A chậm và B hoàn tất trước. Sau đó cho A lỗi rồi xử lý C trên cùng worker. Logs và downstream của B/C phải giữ quan hệ đúng, không thừa hưởng context A chỉ vì tái dùng thread hoặc map.

Sửa lỗi cần khôi phục ownership context, không phải chỉ đặt tên span khác. Nếu carrier được sửa sau khi client đã serialize hoặc headers đã read-only, injection cũng có thể không có hiệu lực; đặt hook ở đúng ranh giới gửi được hỗ trợ.

## 22. Thực hành trong một pipeline lab

Chuẩn bị một producer, topic/queue thử và consumer được phép instrument. Dùng dữ liệu giả, số message giới hạn và không reset offset, redrive DLQ hoặc purge queue thật để lấy mẫu.

### Bước 1: Lập hợp đồng

Ghi transport/client/version, format tracing, nguồn DSM checkpoint, app IDs, header được giữ qua bridge và giới hạn kích thước. Chọn auto hoặc manual cho từng phần, tránh hai lớp cùng ghi lặp.

### Bước 2: Gửi một event đơn

Dùng tracer context thực. Quan sát carrier tại ranh giới được phép, nhận ở consumer và xác nhận span/log/downstream. Kiểm tra DSM topology/pathway riêng nếu đó là mục tiêu lab.

### Bước 3: Thử thiếu và sai context

Một message lab thiếu header hoặc có giá trị không hợp lệ cần được xử lý theo chính sách telemetry dự kiến, không nối nhầm message trước. Kiểm tra business payload vẫn theo validation và authorization riêng.

### Bước 4: Thử concurrency và async

Gửi hai workflow độc lập, chuyển xử lý qua worker như ứng dụng thực. Gây một exception có kiểm soát trên dữ liệu thử, rồi xử lý message tiếp. Xác nhận context được restore ở mọi nhánh.

### Bước 5: Thử retry, fan-out hoặc batch

Chọn đúng một mẫu đang dùng thực tế. Phân biệt event logic và delivery attempt; kiểm tra quan hệ parent/link theo instrumentation, header không phình dần và checkpoint không bị ghi lặp.

### Bước 6: Kết thúc và ghi giới hạn

Dừng producer thử, xác nhận không còn tác vụ ngoài kế hoạch, tắt debug bổ sung và thu hồi cấu hình lab không cần. Lưu kết quả theo trace, DSM và nghiệp vụ riêng. Phần chưa được nguồn hỗ trợ phải được ghi rõ thay vì vẽ thêm quan hệ bằng tay.

## 23. Mẫu bàn giao hợp đồng propagation

```text
Pipeline:
  Producer -> broker/bridge -> consumer:
  Transport/client/tracer/Agent version:

Context:
  Trace formats inject/extract và precedence:
  DSM auto/manual, produce/consume checkpoint:
  Event/correlation/causation IDs thuộc hợp đồng nghiệp vụ:

Carrier:
  Nơi lưu metadata, kiểu/encoding, duplicate key policy:
  Bridge preserve/transform, giới hạn kích thước:
  Baggage allowlist và trust boundaries:

Scope:
  Vòng đời producer/consumer span:
  Async capture/restore, batch/fan-out/link semantics:
  Retry/redelivery/replay và idempotency:

Bằng chứng:
  Message đơn, thiếu/sai header, hai workflow xen kẽ:
  APM/logs, DSM và business outcome:
  Sampling/retention, phần chưa nghiệm thu:

Vận hành:
  Owner, cách kiểm tra sau upgrade và cách thu hồi:
```

Truyền context đạt yêu cầu khi metadata đúng đi cùng đúng message, consumer tạo được phạm vi xử lý phù hợp và context không rò sang công việc khác. Trace context, DSM pathway và ID nghiệp vụ có vai trò riêng; kiểm chứng từng lớp giúp nối dữ liệu quan sát mà vẫn giữ đúng hành vi của pipeline.
