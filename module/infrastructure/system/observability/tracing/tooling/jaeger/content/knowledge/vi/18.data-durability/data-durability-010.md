# Pipeline dead-letter để giữ span bị từ chối ở cấu hình hỗ trợ

Trong pipeline OpenTelemetry, một số span có thể bị từ chối vì dữ liệu không hợp lệ, không đáp ứng quy tắc kiểm tra hoặc không thể chuyển tiếp đến backend. Nếu thành phần xử lý loại bỏ span mà không lưu lại bản sao, người vận hành thường chỉ còn log lỗi hoặc counter về số dữ liệu bị drop. **Dead-letter pipeline (DLQ)** là một đường xử lý riêng để giữ lại dữ liệu bị từ chối cùng thông tin nguyên nhân, nhằm điều tra và phát lại sau khi khắc phục.

Với Jaeger v2, cần hiểu rõ giới hạn của khái niệm này: Jaeger dựa trên kiến trúc OpenTelemetry Collector, nhưng không có một DLQ tổng quát tự động bắt mọi span bị từ chối ở mọi receiver, processor và exporter. Khả năng chuyển dữ liệu lỗi sang DLQ phụ thuộc vào component, phiên bản và vị trí có thể phân loại lỗi. Khi Jaeger hoặc Collector không có component hỗ trợ route dữ liệu lỗi, có thể đặt một OpenTelemetry Collector Contrib gateway ở phía trước để xác thực, phân luồng và gửi dữ liệu cần cách ly sang một backend riêng.

DLQ không thay thế retry queue. Retry queue giữ dữ liệu để thử gửi lại khi lỗi có thể tạm thời; dead-letter pipeline giữ dữ liệu đã bị phân loại là không thể xử lý theo đường chính hoặc đã vượt chính sách retry. Hai cơ chế phục vụ mục đích khác nhau và có thể được dùng cùng nhau.

## Những loại lỗi nào có thể đưa vào dead-letter?

Trước khi thiết kế DLQ, hãy phân loại lỗi theo chặng xảy ra. Không phải mọi lỗi đều có thể chuyển thành một span DLQ.

| Tình huống | Ví dụ | Khả năng đưa vào DLQ |
| --- | --- | --- |
| Span đã decode nhưng không đạt validation | Thiếu resource attribute bắt buộc, giá trị attribute sai định dạng, span không thuộc schema được chấp nhận | Có thể route nếu validation component tạo được kết quả phân loại và giữ được span |
| Span bị policy từ chối | Tenant không được phép, service chưa được onboard, kích thước span vượt giới hạn nghiệp vụ | Có thể route trước bước filter/drop nếu component hỗ trợ |
| Processor cố ý filter | Loại health-check hoặc span không cần lưu | Chỉ vào DLQ nếu chính sách yêu cầu giữ bản sao; filter thông thường có thể drop mà không tạo bản ghi DLQ |
| Exporter gặp lỗi tạm thời | Backend timeout, network reset, 429 hoặc 503 | Ưu tiên retry và queue; chỉ chuyển DLQ sau khi hết retry nếu exporter hỗ trợ cơ chế này |
| Exporter gặp lỗi vĩnh viễn | Mapping conflict, quyền ghi bị từ chối, payload không tương thích | Có thể cần quarantine, nhưng phải có component bắt lỗi và route được item |
| Receiver không parse được request | Protobuf hỏng, HTTP body sai định dạng, gRPC decode failure | Thường không thể route thành span vì receiver chưa tạo được đối tượng span; cần log/request capture hoặc DLQ ở tầng transport nếu hệ thống hỗ trợ |
| Process bị crash hoặc mất node | Collector OOM, node mất điện | Không phải rejection có thể tự động route; cần persistent queue, replay từ nguồn hoặc cơ chế phục hồi khác |

Điểm quan trọng là **span có status ERROR không đồng nghĩa span bị từ chối**. Một span ghi nhận lỗi nghiệp vụ hoặc HTTP 500 vẫn là telemetry hợp lệ và thường cần được lưu trong Jaeger. Không route mọi span ERROR sang DLQ.

## DLQ khác gì retry queue và filter?

| Cơ chế | Mục đích | Dữ liệu được giữ ở đâu? | Hành động tiếp theo |
| --- | --- | --- | --- |
| Retry | Thử lại khi lỗi có thể phục hồi | Bộ nhớ hoặc queue của exporter | Gửi lại đến cùng backend |
| Persistent sending queue | Giữ item qua một số lần restart | Storage trên đĩa/volume | Tiếp tục gửi khi backend phục hồi |
| Filter/drop | Chủ động loại telemetry theo policy | Thường không giữ bản sao | Ghi metric/log về số item bị loại |
| Dead-letter | Cách ly item không thể đi tiếp theo đường chính | Topic, queue hoặc storage riêng | Điều tra, sửa dữ liệu hoặc replay có kiểm soát |

Một item trong retry queue vẫn được xem là đang chờ xử lý. Một item trong DLQ đã được phân loại để không tiếp tục đi theo đường chính. Nếu retry hết thời hạn nhưng exporter không có cơ chế chuyển item thất bại sang nơi khác, dữ liệu có thể bị drop sau khi ghi log/metric; không nên giả định Collector tự động tạo DLQ.

## Vị trí đặt dead-letter trong pipeline Jaeger v2

DLQ hữu ích nhất khi được đặt tại ranh giới mà dữ liệu đã decode thành span và có đủ thông tin để phân loại. Ví dụ, một gateway nhận OTLP từ ứng dụng có thể:

1. Nhận và decode OTLP.
2. Kiểm tra resource, span attributes và quy tắc tenant.
3. Gắn lý do từ chối vào metadata của span hoặc envelope.
4. Route span hợp lệ đến Jaeger.
5. Route span bị từ chối đến một backend quarantine riêng.

~~~mermaid
flowchart TD
    A["Ứng dụng / OTLP"] --> B["Collector gateway: receiver"]
    B --> C["Validation / classification"]
    C --> D{"Span hợp lệ?"}
    D -->|"Có"| E["Đường chính"]
    E --> F["Jaeger v2 storage pipeline"]
    F --> G[("Trace storage")]
    D -->|"Không, đã decode"| H["Dead-letter route"]
    H --> I[("Kafka topic / quarantine storage")]
    I --> J["Điều tra và sửa nguyên nhân"]
    J --> K["Replay pipeline có kiểm soát"]
    K --> E
    B -. "Không parse được request" .-> L["Transport error log / source replay"]
~~~

Jaeger v2 tiếp tục là trace backend và Query service. Gateway thực hiện phân loại trước khi dữ liệu đi vào Jaeger, còn DLQ lưu span không được phép đi theo đường chính. Cách này cũng giúp DLQ không phụ thuộc vào việc Jaeger Query có thể đọc các span bị từ chối hay không.

### Component phải hỗ trợ route dữ liệu

Để route một span sang DLQ, pipeline cần một trong các khả năng:

- Processor hoặc connector có thể phân loại span và chuyển tiếp đến pipeline khác.
- Custom processor có thể trả kết quả lỗi đồng thời giữ được payload cần cách ly.
- Exporter/receiver cụ thể có cơ chế dead-letter được tài liệu hóa.
- Gateway có thể fork dữ liệu trước bước filter hoặc bước có khả năng từ chối.

Không phải mọi component của OpenTelemetry Collector đều cung cấp callback hoặc output riêng cho dữ liệu bị lỗi. Một processor trả lỗi có thể làm pipeline dừng hoặc trả lỗi ngược về upstream; điều đó không tự tạo bản sao DLQ.

Ngoài ra, Jaeger v2 chỉ có các receiver, processors, connectors và exporters được biên dịch vào distribution đang dùng. Một component có trong OpenTelemetry Collector Contrib không có nghĩa nó đã có sẵn trong image Jaeger. Hãy kiểm tra component catalog của đúng binary. Nếu thiếu routing connector hoặc Kafka exporter, triển khai một Collector Contrib gateway có các component đó, rồi forward trace hợp lệ sang Jaeger qua OTLP.

## Routing span bị phân loại sang Kafka DLQ

Một mẫu thường dùng là gắn attribute **dlq.reason** cho span đã decode nhưng không vượt qua validation, sau đó dùng routing connector để gửi span sang hai pipeline. Ví dụ dưới đây minh họa cách nối các pipeline trong một Collector distribution có routing connector và Kafka exporter:

~~~yaml
connectors:
  routing/dlq:
    table:
      - statement: route() where attributes["dlq.reason"] != nil
        pipelines: [traces/quarantine]
    default_pipelines: [traces/jaeger]

exporters:
  otlp/jaeger:
    endpoint: jaeger:4317
    tls:
      insecure: true

  kafka/dlq:
    brokers: ["kafka:9092"]
    topic: otel-traces-dlq
    encoding: otlp_proto

service:
  pipelines:
    traces/intake:
      receivers: [otlp]
      exporters: [routing/dlq]

    traces/jaeger:
      receivers: [routing/dlq]
      exporters: [otlp/jaeger]

    traces/quarantine:
      receivers: [routing/dlq]
      exporters: [kafka/dlq]
~~~

Đây là ví dụ kiến trúc cho Collector Contrib có routing connector và Kafka exporter. Nó giả định một validation stage chạy trước routing đã gắn **dlq.reason** cho span cần cách ly; phần validation đó có thể là custom processor hoặc component phù hợp với quy tắc của hệ thống. Không có processor validation chung nào tự động gắn attribute này cho mọi lỗi.

Trong ví dụ, routing connector chỉ route span đã được đánh dấu sang **traces/quarantine**; các span còn lại đi vào **traces/jaeger**. Cần kiểm tra cú pháp OTTL, tên pipeline, exporter encoding và khả năng của đúng phiên bản Collector đang triển khai trước khi dùng. Nếu Jaeger image không có các component này, đặt routing ở gateway riêng.

### Vì sao phải đánh dấu bằng lý do từ chối?

Không nên dùng **status.code == ERROR** làm điều kiện DLQ. Status ERROR mô tả kết quả của thao tác được instrument; nó không mô tả lỗi của pipeline.

Nên dùng một thuộc tính hoặc envelope riêng, ví dụ:

| Trường | Ví dụ | Mục đích |
| --- | --- | --- |
| **dlq.reason** | **missing_service_name** | Lý do span bị từ chối |
| **dlq.stage** | **resource_validation** | Thành phần phát hiện lỗi |
| **dlq.timestamp** | Thời điểm bị cách ly | Tính thời gian chờ trong DLQ |
| **dlq.policy_version** | **trace-policy-v4** | Biết quy tắc nào đã áp dụng |
| **service.name** | **checkout-api** | Nguồn phát span |
| **trace_id / span_id** | ID của span | Đối chiếu log và phát lại |

Nếu backend DLQ hỗ trợ envelope riêng, nên lưu metadata vận hành ở envelope thay vì sửa nội dung span gốc. Nếu buộc phải gắn attribute vào span, cần ghi rõ đây là metadata do gateway thêm và loại bỏ nó trước khi replay vào Jaeger nếu không muốn thuộc tính DLQ xuất hiện trong trace chính.

## Bảo toàn dữ liệu khi ghi vào DLQ

Một dead-letter record cần đủ thông tin để người vận hành hiểu vì sao span bị cách ly và có thể quyết định sửa hoặc bỏ nó.

Nên lưu:

- Payload OTLP hoặc biểu diễn span đã decode, giữ nguyên trace ID, span ID, parent span ID, timestamps, events, links, resource và scope attributes.
- Lý do từ chối và tên component tạo ra lý do.
- Thời điểm nhận, thời điểm cách ly và phiên bản pipeline/configuration.
- Nguồn phát hoặc tenant theo định danh được phép lưu.
- Số lần replay và trạng thái xử lý DLQ.
- Correlation ID hoặc request ID cần thiết để đối chiếu log, nếu chính sách dữ liệu cho phép.

Không lưu token, mật khẩu, header xác thực hoặc payload nghiệp vụ nhạy cảm chỉ để thuận tiện điều tra. Trace vốn có thể chứa thông tin cá nhân hoặc dữ liệu khách hàng; DLQ cũng cần mã hóa, kiểm soát truy cập, audit và retention.

### Ghi nguyên payload hay span đã decode?

Hai cách có mục đích khác nhau:

- **Span đã decode** thuận tiện cho routing, lọc, tìm kiếm và replay vào OTLP. Cách này chỉ áp dụng khi receiver đã parse được request.
- **Raw request bytes** hữu ích khi receiver không parse được payload, nhưng không thể xử lý như span cho đến khi sửa lỗi encoding/schema và decode thành công. Lưu raw bytes cần cơ chế capture ở proxy hoặc receiver chuyên biệt; Collector pipeline thông thường không tự xuất mọi request lỗi thành record DLQ.

Nếu dùng Kafka topic cho span đã decode, **otlp_proto** giúp giữ biểu diễn OTLP tương thích để consumer có thể đọc lại. Nếu dùng envelope riêng, cần version schema và quy định cách lưu payload cùng metadata lỗi.

## Xử lý lỗi exporter: retry trước, dead-letter sau khi có khả năng phân loại

Khi Jaeger storage exporter không ghi được backend, nguyên nhân có thể là tạm thời hoặc vĩnh viễn:

| Nhóm lỗi | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| Tạm thời | Timeout, network reset, 429, 503 | Retry có backoff và queue có giới hạn |
| Hạ tầng kéo dài | Backend mất kết nối, cluster quá tải | Persistent queue nếu exporter hỗ trợ; cảnh báo queue và disk |
| Cấu hình | Endpoint sai, TLS hoặc credential lỗi | Sửa cấu hình và tiếp tục retry nếu dữ liệu còn được giữ |
| Dữ liệu vĩnh viễn không hợp lệ | Mapping conflict, document không tương thích | Cách ly item nếu component có thể xác định và route item lỗi |
| Queue đầy | Backend chậm lâu hơn khả năng buffer | Back-pressure, giảm ingest hoặc tăng năng lực; tránh âm thầm drop |

Retry queue không tự động là DLQ. Với một exporter hỗ trợ **retry_on_failure** và **sending_queue**, có thể giữ item trong queue trong một khoảng thời gian. Khi hết retry, hành vi cụ thể phụ thuộc exporter và phiên bản; một số cấu hình sẽ trả lỗi hoặc drop item sau khi ghi telemetry. Chỉ gọi đó là DLQ khi có nơi nhận riêng, có payload được lưu và có thể đọc/replay.

Ví dụ cấu hình retry/persistent queue cho một OTLP exporter hỗ trợ exporter-helper:

~~~yaml
extensions:
  file_storage/trace_queue:
    directory: /var/lib/otelcol/trace-queue

exporters:
  otlp/jaeger:
    endpoint: jaeger:4317
    sending_queue:
      enabled: true
      storage: file_storage/trace_queue
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      max_interval: 30s
      max_elapsed_time: 10m

service:
  extensions: [file_storage/trace_queue]
~~~

Đây là ví dụ về queue bền vững để retry, không phải DLQ. Cần đặt extension trong service, mount directory trên volume bền vững và xác minh exporter thực tế hỗ trợ sending queue. Item đã vào persistent queue có thể được phục hồi qua restart; span còn trong batch processor hoặc buffer trước queue vẫn có thể mất.

## Giữ span bị filter mà không làm mất bằng chứng

Filter processor thường được dùng để loại span không cần thiết, chẳng hạn health-check hoặc telemetry ngoài phạm vi. Nếu muốn giữ những span bị loại để kiểm tra policy:

1. Xác định điều kiện filter trước khi triển khai.
2. Route hoặc fork span sang quarantine trước khi filter/drop.
3. Ghi lý do và phiên bản policy.
4. Chỉ gửi bản sao hợp lệ vào Jaeger trace storage.
5. Định kỳ xem xét DLQ để điều chỉnh policy hoặc xác nhận các span đó có thể xóa.

Nếu filter đã drop span và không tạo output riêng, DLQ phía sau filter không thể khôi phục dữ liệu. Cần đặt điểm fork trước bước drop. Không route toàn bộ health-check hoặc span có status ERROR vào DLQ nếu đó là telemetry hợp lệ mà đội vận hành vẫn cần quan sát.

## Redrive: phát lại span sau khi sửa nguyên nhân

DLQ chỉ hữu ích khi có quy trình xử lý và replay. Redrive là thao tác đọc record từ DLQ, kiểm tra lại điều kiện, sửa metadata nếu cần và gửi lại vào pipeline chính.

Một quy trình an toàn:

1. Lấy một mẫu DLQ và nhóm theo **dlq.reason**, service, phiên bản pipeline và thời điểm.
2. Xác định nguyên nhân gốc: instrumentation, schema, policy, backend hay cấu hình.
3. Sửa nguyên nhân và thử với một số record trong môi trường staging.
4. Kiểm tra payload vẫn có trace ID/span ID và timestamp gốc.
5. Phát lại theo batch nhỏ, giới hạn tốc độ và theo dõi kết quả.
6. Ghi trạng thái replay, số lần thử và kết quả thành công/thất bại.
7. Record tiếp tục lỗi phải quay lại quarantine hoặc giữ trạng thái thất bại có thể điều tra; không tạo vòng lặp replay vô hạn.

### Tránh duplicate khi replay

Một span có thể đã được ghi thành công vào Jaeger nhưng acknowledgement bị mất trước khi gateway nhận được phản hồi. Gateway có thể xem lần gửi là thất bại và replay lại. Vì vậy, hệ thống phải chấp nhận khả năng at-least-once delivery và xử lý duplicate theo semantics của backend hoặc pipeline.

Không giả định mọi storage exporter bảo đảm exactly-once. Khi replay, giữ nguyên trace ID/span ID và timestamps để hỗ trợ nhận diện; tránh tạo span ID mới cho cùng một thao tác. Kiểm tra hành vi ghi trùng của backend và có thể dùng trạng thái replay/idempotency key ở lớp điều phối DLQ.

### Replay không được bỏ qua sampling hoặc validation

Trước khi đưa span trở lại Jaeger:

- Chạy lại validation theo phiên bản policy hiện tại.
- Xác nhận resource và semantic attributes đã được sửa.
- Kiểm tra sampling và filter để biết span có bị loại lần nữa hay không.
- Không vô tình gắn metadata quarantine vào trace chính.
- Giữ dấu vết rằng span đến từ replay để phân biệt khi điều tra.

Nếu lỗi đến từ receiver không parse được raw OTLP, cần sửa encoding/schema hoặc client trước rồi mới decode và replay. Không thể phát lại raw bytes vào pipeline traces như thể chúng đã là span hợp lệ.

## Quản lý dung lượng và vòng đời DLQ

DLQ không thể giữ dữ liệu vô hạn. Cần đặt giới hạn dung lượng, retention, cảnh báo và quy trình xử lý record cũ.

| Thuộc tính | Câu hỏi thiết kế |
| --- | --- |
| Capacity | Bao nhiêu record hoặc GB có thể được giữ? |
| Retention | Record ở DLQ được giữ bao lâu trước khi xóa hoặc archive? |
| Throughput | Tốc độ ghi DLQ tối đa và tốc độ replay là bao nhiêu? |
| Partition/key | Có cần giữ thứ tự theo tenant, service hoặc trace ID không? |
| Consumer | Ai/ứng dụng nào chịu trách nhiệm phân loại và replay? |
| Back-pressure | Khi DLQ đầy, gateway block, reject hay drop? |
| Monitoring | Ai nhận cảnh báo khi DLQ tăng hoặc không được xử lý? |
| Access control | Ai được đọc payload và phát lại dữ liệu? |

Kafka topic có thể dùng retention theo thời gian/size và replication factor. Object storage có thể phù hợp với archive payload lớn. Một queue có acknowledgement và consumer offset phù hợp có thể dùng cho workflow xử lý record. Chọn backend theo throughput, khả năng replay, thứ tự, bảo mật và mục tiêu phục hồi.

DLQ tăng liên tục thường cho thấy nguyên nhân gốc chưa được khắc phục. Chỉ tăng retention hoặc dung lượng sẽ trì hoãn sự cố và làm chi phí tăng.

## Theo dõi dead-letter pipeline

Nên theo dõi ít nhất:

- Số span được route vào DLQ theo **dlq.reason**.
- Tỷ lệ DLQ trên tổng span nhận.
- Số record đang chờ, tuổi record cũ nhất và tốc độ tăng.
- Số lần replay, số replay thành công và thất bại.
- Lỗi ghi Kafka/quarantine storage, retry và queue full.
- Dung lượng topic/volume và thời gian còn lại trước khi đầy.
- Số span bị drop ở filter hoặc exporter mà không được route.

Các metric cụ thể phụ thuộc connector, exporter và backend. Nếu component không expose metric DLQ, bổ sung telemetry ở gateway/consumer hoặc quan sát queue/topic trực tiếp. Đừng chỉ đếm log lỗi vì log sampling hoặc rate limit có thể làm mất dấu quy mô thực tế.

## Chẩn đoán khi span bị từ chối nhưng không thấy trong DLQ

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Span bị filter nhưng DLQ trống | Route đặt sau filter/drop | Đưa nhánh quarantine lên trước bước loại bỏ |
| Span validation fail nhưng không có record | Validation component chỉ trả lỗi, không phát output DLQ | Kiểm tra component có hỗ trợ error routing hay cần custom processor/gateway |
| OTLP request malformed không có span trong DLQ | Receiver không decode được request | Kiểm tra transport log, source replay hoặc raw request capture chuyên biệt |
| DLQ có span nhưng thiếu lý do | Không gắn metadata trước routing | Bổ sung **dlq.reason**, **dlq.stage** và policy version |
| Span ERROR bị gửi nhầm DLQ | Dùng status ERROR làm điều kiện từ chối | Phân biệt lỗi nghiệp vụ với lỗi pipeline/validation |
| Exporter timeout nhưng DLQ không tăng | Retry queue đang giữ item hoặc exporter không hỗ trợ dead-letter | Kiểm tra retry, queue và semantics khi hết retry |
| DLQ tăng nhưng không replay được | Payload/schema hoặc consumer không tương thích | Kiểm tra encoding, version và quy trình decode |
| Replay tạo nhiều bản sao | Delivery at-least-once và thiếu kiểm soát duplicate | Giữ trace/span ID, theo dõi replay state và idempotency |
| DLQ đầy | Consumer dừng hoặc tốc độ lỗi vượt khả năng xử lý | Cảnh báo capacity, xử lý nguyên nhân và điều chỉnh back-pressure |

## Thực hành kiểm chứng trong môi trường thử nghiệm

Có thể thử nghiệm một pipeline DLQ có routing connector và Kafka exporter trong Collector Contrib:

1. Tạo một span hợp lệ không có **dlq.reason**; xác nhận span đi đến Jaeger.
2. Tạo một span thử nghiệm đã được validation stage gắn **dlq.reason=missing_service_name**; xác nhận span được route đến topic quarantine.
3. Kiểm tra record DLQ giữ nguyên trace ID, span ID, timestamp và attributes gốc.
4. Tạo một span có status ERROR nhưng không có **dlq.reason**; xác nhận nó vẫn đi vào Jaeger.
5. Tắt Kafka tạm thời; quan sát exporter retry/queue và cách pipeline phản ứng.
6. Khởi động lại gateway khi persistent queue đã có item; xác nhận item trong queue được phục hồi theo cấu hình.
7. Sửa validation rule, replay một record DLQ và xác nhận trace xuất hiện trong Jaeger.
8. Replay lại cùng record để quan sát duplicate handling.
9. Tạo lỗi không parse được OTLP request; xác nhận lỗi này không tự xuất hiện dưới dạng span DLQ nếu chưa có transport capture chuyên biệt.

Kết quả thử nghiệm phải phân biệt rõ dữ liệu được route sang DLQ, dữ liệu nằm trong retry queue và dữ liệu bị receiver từ chối trước khi decode.

## Thực hành tốt

- Xác định rõ lỗi nào cần quarantine và lỗi nào chỉ cần retry hoặc filter.
- Không coi span status ERROR là span bị từ chối.
- Chỉ thiết kế DLQ cho component và phiên bản thực sự hỗ trợ route/capture dữ liệu lỗi.
- Đặt validation và routing trước bước filter/drop nếu cần giữ bản sao.
- Dùng gateway Collector Contrib riêng nếu Jaeger v2 distribution thiếu routing connector hoặc exporter cần thiết.
- Phân biệt lỗi receiver parse request với lỗi của span đã decode.
- Lưu payload cùng lý do, stage, timestamp và policy version.
- Không giả định retry queue là DLQ hoặc OTLP success là storage commit.
- Bảo vệ DLQ bằng authentication, encryption, RBAC, audit và retention.
- Giới hạn capacity, tốc độ replay và số lần thử để tránh vòng lặp hoặc làm quá tải Jaeger.
- Giữ trace ID/span ID gốc khi replay và chấp nhận khả năng duplicate.
- Theo dõi tỷ lệ DLQ, tuổi record cũ nhất, replay success/failure và dung lượng.
- Kiểm thử cả trường hợp span hợp lệ, validation rejection, exporter outage, receiver parse failure và restart.

## Tài liệu tham khảo

- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [OpenTelemetry Collector – Resiliency](https://opentelemetry.io/docs/collector/resiliency/)
- [OpenTelemetry Collector Contrib – Routing Connector](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/connector/routingconnector)
- [OpenTelemetry Collector Contrib – Kafka Exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/exporter/kafkaexporter)
- [OpenTelemetry Protocol – OTLP specification](https://opentelemetry.io/docs/specs/otlp/)
