# Dữ liệu bị gửi lặp và giới hạn của bảo đảm đúng một lần

Trong pipeline OpenTelemetry, cùng một telemetry record có thể xuất hiện nhiều lần ở backend dù ứng dụng chỉ tạo nó một lần. Một nguyên nhân phổ biến là exporter gửi batch đến backend, backend đã tiếp nhận nhưng phản hồi bị mất trên đường về. Exporter không biết dữ liệu đã được nhận nên thử gửi lại. Nguyên nhân khác là ứng dụng vừa dùng Java Agent tự động instrumentation vừa tạo instrumentation thủ công trùng thao tác, hoặc cùng một nguồn telemetry đi qua hai đường export.

Cần phân biệt **retry** với **duplicate**. Retry là hành động gửi lại sau một lần gửi thất bại hoặc không nhận được xác nhận; duplicate là kết quả quan sát được khi cùng một dữ liệu xuất hiện nhiều lần ở nơi nhận. Retry có thể tạo duplicate, nhưng không phải mọi retry đều tạo duplicate. Ngược lại, duplicate có thể xuất hiện mà không có retry.

OpenTelemetry API, SDK, OTLP và Collector hỗ trợ truyền, xếp hàng và thử lại dữ liệu, nhưng không cung cấp một giao dịch exactly-once xuyên suốt từ ứng dụng đến mọi backend. Bài này giải thích các nguồn gây trùng, giới hạn của delivery guarantees, cách nhận diện theo từng signal và cách thiết kế pipeline có khả năng phục hồi mà vẫn kiểm soát duplicate.

## 1. Phân biệt delivery attempt, retry và duplicate

Một lần export là một delivery attempt. Khi exporter gặp lỗi có thể phục hồi hoặc không nhận được phản hồi trong thời hạn quy định, nó có thể thử lại theo retry policy. Nếu lần gửi trước thực tế đã được backend tiếp nhận, lần retry có thể khiến backend nhìn thấy cùng dữ liệu lần thứ hai.

~~~text
Application / SDK
      |
      | Export batch A
      v
Collector / Backend
      |
      | Backend accepts batch A
      |
      X Response is lost
      |
Exporter times out
      |
      | Retry batch A
      v
Backend receives batch A again
      |
      v
Duplicate may be visible
~~~

Điểm mấu chốt là exporter không thể luôn phân biệt hai tình huống:

- Backend chưa nhận dữ liệu vì request bị mất trước khi đến nơi.
- Backend đã nhận dữ liệu nhưng response bị mất trước khi đến exporter.

Từ góc nhìn exporter, cả hai đều có thể biểu hiện như timeout hoặc lỗi kết nối. Nếu không retry, tình huống thứ nhất có thể làm mất dữ liệu. Nếu retry, tình huống thứ hai có thể tạo duplicate.

### 1.1. Retry không tự động đồng nghĩa với duplicate

Nếu request bị mất trước khi backend tiếp nhận, retry có thể là lần đầu backend nhìn thấy batch. Nếu backend đã nhận và xử lý request, retry có thể tạo lần tiếp nhận thứ hai. Kết quả phụ thuộc thời điểm lỗi, hợp đồng xác nhận của receiver và khả năng deduplicate của backend.

Vì vậy, không thể kết luận rằng bật retry luôn gây duplicate, cũng không thể kết luận rằng tắt retry sẽ bảo đảm dữ liệu đúng một lần.

### 1.2. Duplicate có thể được tạo trước cả exporter

Một span có thể bị tạo hai lần ngay trong ứng dụng nếu:

- Java Agent tự động instrument một HTTP/JDBC operation.
- Developer đồng thời tạo manual span bao quanh đúng operation đó và đặt tên/ý nghĩa như một span kỹ thuật trùng lặp.
- Hai logging integration cùng phát một log record.
- Ứng dụng khởi tạo hai SDK/exporter pipeline cùng thu thập một nguồn telemetry.

Đây là duplicate ở giai đoạn tạo dữ liệu. Retry ở exporter là duplicate ở giai đoạn truyền dữ liệu. Cách xử lý hai loại này khác nhau.

## 2. Nhìn toàn bộ đường đi của telemetry

Để tìm nguồn duplicate, cần theo dõi dữ liệu từ nơi tạo đến backend:

~~~text
Spring Boot application
   |
   +-- Java Agent instrumentation
   +-- Manual instrumentation
   |
   v
SDK processors / exporters
   |
   | OTLP
   v
Collector receiver
   |
   v
Collector processors
   |
   v
Exporter sending queue / retry
   |
   v
Backend ingestion
   |
   v
Storage / query layer
~~~

Một record có thể bị nhân đôi tại bất kỳ điểm nào:

| Vị trí | Nguyên nhân thường gặp | Dấu hiệu |
|---|---|---|
| Application | Agent và manual instrumentation tạo span trùng | Có hai span tương tự trong cùng request |
| SDK | Hai exporter hoặc hai SDK pipeline cùng gửi | Backend có bản sao đến từ hai đường ingest |
| Network/export | Retry sau timeout hoặc mất response | Cùng identity được gửi nhiều lần trong khoảng gần nhau |
| Collector | Hai pipeline hoặc hai Collector cùng nhận một nguồn | Duplicate có thể đến từ hai collector instance/path |
| Fan-out | Cùng pipeline gửi đến nhiều backend | Cùng dữ liệu xuất hiện ở các backend khác nhau theo thiết kế |
| Backend | Retry ingestion hoặc write path lặp | Backend có thể lưu cùng record nhiều lần |
| Query/dashboard | Join, union hoặc query mở rộng dữ liệu | Bản ghi hiển thị lặp dù storage không có duplicate |

Fan-out đến hai backend là hành vi có chủ đích, không phải duplicate nếu mỗi backend là một đích riêng. Duplicate xuất hiện khi cùng một backend nhận cùng dữ liệu qua nhiều nhánh hoặc khi một nhánh gửi lại dữ liệu đã được tiếp nhận.

### 2.1. Phân biệt duplicate ở storage với duplicate ở query

Trước khi sửa exporter, kiểm tra backend có thực sự lưu nhiều record hay giao diện/query đang ghép dữ liệu từ nhiều nguồn. Một dashboard có thể truy vấn hai tenant, hai data source hoặc hai index chồng lấn và hiển thị cùng một record nhiều lần.

Hãy lấy một trace ID/span ID hoặc một log event cụ thể rồi kiểm tra trực tiếp dữ liệu ở backend. Nếu storage chỉ có một record, vấn đề nằm ở query hoặc visualization. Nếu storage có nhiều record cùng identity, cần kiểm tra đường tạo và đường export.

## 3. Các mô hình delivery guarantee

Ba khái niệm thường dùng để mô tả cách gửi dữ liệu:

| Mô hình | Ý nghĩa | Đánh đổi |
|---|---|---|
| At-most-once | Một record được gửi tối đa một lần; có thể mất nếu lần gửi thất bại | Giảm duplicate, chấp nhận mất dữ liệu |
| At-least-once | Tiếp tục gửi lại đến khi có xác nhận hoặc hết chính sách retry; có thể nhận nhiều lần | Giảm nguy cơ mất do lỗi tạm thời, cần xử lý duplicate |
| Exactly-once | Mỗi record có hiệu lực đúng một lần ở nơi nhận | Cần identity ổn định và phối hợp dedup/transaction ở nơi nhận |

Trong hệ thống phân tán, xác nhận có thể bị mất sau khi bên nhận đã xử lý dữ liệu. Vì thế, chỉ dùng retry và acknowledgment không đủ để bảo đảm exactly-once ở mọi failure mode.

Bảng trên mô tả các semantics ở mức khái niệm. Một exporter cấu hình retry có giới hạn thời gian có thể dừng trước khi backend xác nhận; vì vậy không nên gọi toàn bộ pipeline là at-least-once nếu vẫn có failure mode khiến batch bị loại hoặc mất. Tương tự, phản hồi thành công cho biết receiver đã chấp nhận request theo hợp đồng của nó; việc dữ liệu đã được ghi bền vững vào storage còn phụ thuộc backend.

### 3.1. OTLP không phải giao dịch exactly-once

OTLP định nghĩa cách gửi và phản hồi cho telemetry. Exporter có thể retry khi gặp lỗi có thể phục hồi; Collector có thể dùng queue để giữ batch chờ gửi. Những cơ chế này cải thiện khả năng giao dữ liệu qua sự cố tạm thời.

Tuy nhiên, OTLP không cung cấp một transaction ID toàn cục kèm cơ chế commit/rollback xuyên ứng dụng, Collector, network và backend. Nó cũng không buộc mọi backend phải lưu duy nhất một record cho mỗi Trace ID, Span ID hoặc log event.

Một response OTLP thành công không tự định nghĩa cùng một mức durability cho mọi backend. Receiver có thể xác nhận sau khi tiếp nhận vào buffer hoặc sau khi chuyển cho tầng lưu trữ; cần đọc hợp đồng ingest của backend trước khi diễn giải acknowledgment là dữ liệu đã được commit bền vững.

Do đó, thiết kế thực tế nên giả định delivery có thể lặp trong một số failure mode, rồi kiểm soát duplicate bằng identity, deduplication và semantics của từng signal.

### 3.2. Vì sao tắt retry không giải quyết đầy đủ?

Tắt retry có thể giảm duplicate do exporter gửi lại sau timeout, nhưng sẽ làm tăng nguy cơ mất telemetry khi request thực sự chưa đến backend. Mất kết nối ngắn, restart backend hoặc packet loss đều có thể làm batch không được tiếp nhận.

Lựa chọn at-most-once chỉ phù hợp khi hệ thống chấp nhận mất dữ liệu và ưu tiên tránh ghi lặp. Với telemetry dùng để chẩn đoán sự cố, retry có giới hạn thường hữu ích hơn, nhưng cần theo dõi và hiểu duplicate risk.

### 3.3. Exactly-once là thuộc tính của cả luồng

Muốn có exactly-once effect, hệ thống thường cần:

- Identity ổn định cho mỗi sự kiện hoặc record.
- Nơi nhận có khả năng deduplicate theo identity.
- Quy tắc lưu identity và kết quả xử lý một cách nguyên tử.
- Thời hạn lưu dedup state đủ dài so với retry/replay window.
- Hành vi rõ ràng khi backend restart, failover hoặc nhận lại batch.
- Cơ chế xử lý ordering và cập nhật record đã tồn tại.

Ngay cả khi backend deduplicate, phạm vi bảo đảm có thể chỉ áp dụng cho một loại dữ liệu, một cửa sổ thời gian hoặc một API ingest cụ thể. Không suy rộng thành exactly-once cho toàn bộ OpenTelemetry pipeline.

## 4. Nhận diện duplicate theo từng signal

Không có một khóa dedup chung phù hợp cho traces, metrics và logs. Mỗi signal có identity và semantics khác nhau.

### 4.1. Traces: Trace ID và Span ID

Một span được nhận diện bởi cặp Trace ID và Span ID trong phạm vi trace model. Khi exporter retry cùng batch, span giữ nguyên ID nếu dữ liệu được gửi lại nguyên trạng.

Nếu backend hỗ trợ dedup theo identity này, nó có thể loại bản sao. Tuy nhiên, không phải backend nào cũng bảo đảm hành vi đó, và cùng span ID được gửi với nội dung khác nhau có thể bị xử lý khác nhau.

Khi điều tra:

- So sánh Trace ID và Span ID.
- So sánh Resource và Instrumentation Scope.
- So sánh span name, start/end time, parent và attributes.
- Kiểm tra các span có được tạo bởi hai instrumentation scope khác nhau không.
- Kiểm tra cùng trace có được gửi qua nhiều endpoint hoặc collector path không.

Nếu có hai span khác Span ID nhưng cùng tên và cùng khoảng thời gian, có thể đó là hai span thực sự được tạo ra chứ không phải retry cùng một span.

### 4.2. Metrics: identity của datapoint và phép tổng hợp

Metric stream được phân biệt bởi Resource, Instrumentation Scope, metric name, loại metric và attributes của stream. Mỗi datapoint trong stream có thời điểm bắt đầu, thời điểm đo và giá trị hoặc cấu trúc aggregation tương ứng. Duplicate của cùng một datapoint có thể làm sai phép tổng hợp, đặc biệt với Sum hoặc Counter nếu backend cộng các điểm nhận được như các đóng góp độc lập.

Cần phân biệt:

- Cùng một datapoint bị gửi lại.
- Hai datapoint hợp lệ có cùng giá trị nhưng thuộc hai thời điểm khác nhau.
- Hai process cùng phát metric với Resource identity khác nhau.
- Cumulative stream và delta stream được chuyển đổi hoặc ghi nhận không nhất quán.

Không deduplicate metrics chỉ bằng metric name và value. Hai datapoints có cùng value có thể là hai phép đo hợp lệ. Cần xét cả Resource, Scope, attributes, temporality, start time và timestamp theo semantics của metric.

### 4.3. Logs: record identity không phải lúc nào cũng có sẵn

Log record có thể chứa timestamp, observed time, body, severity, attributes và trace/span correlation. Nhưng không phải log nào cũng có một event ID duy nhất và ổn định.

Hai log record có cùng body và timestamp có thể là:

- Một record được retry.
- Hai lần ghi log hợp lệ trong cùng một mili giây.
- Hai process cùng phát một message.
- Một log được thu thập từ hai agent.

Nếu cần dedup logs, nên có event ID ổn định do nguồn tạo hoặc metadata nguồn đủ tin cậy. Không dùng body text đơn lẻ làm khóa vì hai sự kiện khác nhau có thể có nội dung giống nhau.

### 4.4. Không đưa identity duy nhất vào metric labels để dedup

Trace ID, Span ID, request ID và message ID có cardinality rất cao. Đưa chúng vào metric attributes sẽ làm tăng số time series và chi phí lưu trữ.

Dùng trace/log để điều tra từng record. Metrics nên theo dõi số lượng duplicate, retry hoặc export failure bằng dimensions có tập giá trị giới hạn như signal, exporter, backend, service và outcome.

## 5. Những nguyên nhân gây gửi lặp thường gặp

### 5.1. Backend đã nhận batch nhưng response bị mất

Đây là tình huống ambiguous acknowledgment:

1. Exporter gửi batch.
2. Backend ghi hoặc tiếp nhận batch.
3. Response không đến exporter do timeout, connection reset hoặc proxy.
4. Exporter coi lần gửi chưa được xác nhận.
5. Exporter retry batch.
6. Backend nhận lại dữ liệu.

Không thể suy ra backend chưa ghi dữ liệu chỉ từ lỗi timeout phía client.

### 5.2. Ứng dụng gửi trực tiếp và gửi qua Collector

Một service có thể cấu hình exporter gửi trực tiếp đến backend, đồng thời gửi cùng signal đến Collector. Nếu Collector cũng forward đến cùng backend, backend nhận hai bản.

Hãy chọn một đường export rõ ràng cho mỗi signal, trừ khi có chủ đích nhân bản dữ liệu. Kiểm tra biến môi trường OTEL_EXPORTER_OTLP_ENDPOINT, cấu hình signal-specific endpoint, SDK exporters và Collector pipeline.

### 5.3. Hai instrumentation cùng mô tả một operation

Java Agent có thể tự động tạo HTTP server/client, JDBC hoặc messaging spans. Nếu manual instrumentation cũng tạo span cùng ranh giới kỹ thuật và cùng mục đích, trace có thể trông như có hai operation trùng nhau.

Cách khắc phục là phân biệt ranh giới:

- Auto span mô tả lời gọi thư viện hoặc framework.
- Business span mô tả một bước domain có ý nghĩa.
- Không tạo manual span chỉ để lặp lại operation mà agent đã instrument.

### 5.4. Nhiều Collector cùng nhận một nguồn

Có thể xảy ra khi ứng dụng gửi đồng thời đến sidecar và gateway, hoặc một agent forward dữ liệu đến hai gateway mà cả hai cùng xuất đến một backend. Kiểm tra DNS, load balancer, service discovery, exporter list và topology forwarding.

Load balancing đến nhiều Collector replica không tự tạo duplicate nếu mỗi request chỉ được route đến một replica. Nhưng nếu ứng dụng có hai exporter độc lập hoặc một request được mirror/fan-out, dữ liệu có thể đến nhiều lần.

### 5.5. Replay sau restart hoặc khôi phục queue

Persistent queue có thể giữ batch qua restart và tiếp tục gửi khi Collector khởi động lại. Nếu backend đã nhận batch trước khi Collector ghi nhận trạng thái hoàn tất bền vững, batch có thể được replay. Persistent queue giảm nguy cơ mất dữ liệu, nhưng không tự biến export thành exactly-once.

## 6. Retry policy: phục hồi có giới hạn

Retry nên được bật cho lỗi có thể phục hồi, với backoff và thời hạn tối đa. Mục tiêu là chịu được sự cố ngắn mà không giữ batch vô hạn.

Ví dụ cấu hình exporter:

~~~yaml
exporters:
  otlp/traces:
    endpoint: tempo:4317
    timeout: 10s
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      max_interval: 30s
      max_elapsed_time: 5m
~~~

Đây là ví dụ minh họa; trường và default cần đối chiếu với phiên bản Collector đang dùng.

### 6.1. Exponential backoff

Exponential backoff tăng khoảng chờ giữa các lần retry, thường có giới hạn trên và jitter tùy implementation. Cơ chế này tránh để hàng trăm exporter retry đồng loạt liên tục khi backend đang quá tải.

Không đặt retry interval quá ngắn nếu backend cần thời gian phục hồi. Retry dồn dập có thể làm sự cố nặng hơn và tăng queue pressure.

### 6.2. Retryable và permanent errors

Không phải lỗi nào cũng nên retry:

| Lỗi | Hướng xử lý thường gặp |
|---|---|
| Connection reset hoặc timeout | Có thể retry theo policy |
| Backend tạm thời quá tải / 5xx | Có thể retry với backoff |
| Rate limit / 429 | Tuân theo retry policy và hướng dẫn của backend |
| Authentication 401/403 | Sửa credential/quyền; retry liên tục không giải quyết nguyên nhân |
| Sai endpoint hoặc path | Sửa cấu hình |
| TLS certificate không hợp lệ | Sửa trust/certificate |
| Payload không hợp lệ | Sửa dữ liệu hoặc schema; retry có thể tiếp tục thất bại |

Collector và exporter có thể phân loại lỗi khác nhau theo protocol, status code và phiên bản. Theo dõi log exporter để xác nhận lỗi nào đang được retry và lỗi nào bị loại bỏ.

### 6.3. Giới hạn retry đồng nghĩa có thể mất batch

Khi vượt max_elapsed_time, exporter có thể ngừng retry batch đó. Nếu không có persistent queue hoặc một cơ chế phục hồi khác, telemetry có thể bị mất.

Vì vậy cần xác định rõ:

- Bao lâu backend có thể gián đoạn mà vẫn muốn giữ dữ liệu?
- Queue có đủ dung lượng cho khoảng thời gian đó không?
- Batch nào bị loại khi retry hết hạn?
- Ai nhận cảnh báo khi exporter không thể giao dữ liệu?
- Có cần replay từ nguồn hoặc buffer bền vững khác không?

## 7. Queue, backpressure và lưu trữ bền vững

Sending queue tách nhịp nhận telemetry khỏi nhịp exporter gửi đến backend. Queue có thể hấp thụ gián đoạn ngắn, nhưng dung lượng hữu hạn. Khi backend chậm hơn tốc độ nhận, queue sẽ tăng cho đến khi đầy.

~~~text
Incoming telemetry rate > Backend export rate
                 |
                 v
          Queue grows
                 |
        +--------+--------+
        |                 |
   Backend recovers   Queue reaches limit
        |                 |
        v                 v
   Queue drains      Backpressure / drop
~~~

### 7.1. Queue trong bộ nhớ

Queue trong bộ nhớ dễ triển khai và có độ trễ thấp. Tuy nhiên, dữ liệu chưa export có thể mất khi Collector process bị kill, node mất điện hoặc container restart.

Dùng queue memory khi chấp nhận mất một phần dữ liệu trong sự cố nghiêm trọng, hoặc khi ứng dụng có thể tái tạo telemetry theo cơ chế khác. Không coi queue memory là durable storage.

### 7.2. Persistent queue

Một số exporter helper hỗ trợ lưu queue qua storage extension. Ví dụ cấu hình dùng file_storage:

~~~yaml
extensions:
  file_storage:
    directory: /var/lib/otelcol/storage

exporters:
  otlp/traces:
    endpoint: tempo:4317
    sending_queue:
      enabled: true
      storage: file_storage
    retry_on_failure:
      enabled: true
      max_elapsed_time: 5m

service:
  extensions: [file_storage]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/traces]
~~~

Ví dụ phụ thuộc component và phiên bản Collector. Thư mục storage phải nằm trên volume bền vững, có quyền đọc/ghi phù hợp và dung lượng được giám sát. Nếu thư mục nằm trong filesystem tạm của container, dữ liệu vẫn có thể mất khi container bị thay thế.

Persistent queue cải thiện khả năng tiếp tục gửi sau restart, nhưng vẫn có thể replay batch và tạo duplicate nếu kết quả gửi trước đó chưa được ghi nhận bền vững.

### 7.3. Backpressure và queue full

Khi queue đầy, exporter có thể từ chối thêm dữ liệu hoặc làm pipeline backpressure tùy cách các component và receiver xử lý. Ứng dụng có thể nhận lỗi export, Collector có thể ghi nhận refused data hoặc drop theo giới hạn.

Không giải quyết queue full chỉ bằng cách tăng queue size. Nếu backend luôn ingest chậm hơn tốc độ nhận, queue lớn hơn chỉ trì hoãn thời điểm đầy và tăng tài nguyên tiêu thụ.

Hãy kiểm tra tốc độ nhận/xuất, latency backend, batch size, số consumer, queue capacity, memory và disk I/O trước khi điều chỉnh.

### 7.4. Sizing queue theo outage budget

Có thể ước lượng dung lượng cần thiết từ tốc độ dữ liệu trung bình và thời gian gián đoạn cần hấp thụ:

\[
Q \approx R \times T
\]

Trong đó:

- \(Q\): lượng dữ liệu cần buffer.
- \(R\): tốc độ dữ liệu vào mỗi giây.
- \(T\): thời gian backend có thể gián đoạn.

Đây là ước lượng ban đầu. Cần cộng thêm headroom cho peak traffic, kích thước record, serialization overhead, batch và disk usage. Queue size trong Collector có thể tính theo request, batch hoặc sizer được cấu hình; không mặc định bằng số spans.

## 8. Deduplication và idempotency ở nơi nhận

Nếu backend hỗ trợ idempotency key hoặc deduplication, có thể dùng identity ổn định để nhận biết lần gửi lặp. Cơ chế này phải nằm ở nơi có thể kiểm tra identity và lưu trạng thái xử lý một cách đáng tin cậy.

### 8.1. Idempotency key

Idempotency key là định danh ổn định cho một operation hoặc event. Khi nhận cùng key nhiều lần, backend có thể trả lại kết quả đã xử lý hoặc bỏ qua lần ghi lặp theo hợp đồng của API.

Với telemetry, không có một idempotency key chung được bảo đảm bởi mọi backend. Có thể dùng identity tự nhiên của signal nếu backend hỗ trợ:

- Traces: Trace ID + Span ID.
- Metrics: Resource + Scope + metric identity + datapoint attributes + thời gian/temporality.
- Logs: event ID do nguồn tạo, nếu có; nếu không cần xây dựng key theo semantics của hệ thống.

Không tự ghép các trường rồi giả định backend sẽ deduplicate. Phải xác minh API ingest và chính sách lưu trữ thực tế.

### 8.2. Deduplication window

Deduplication thường cần lưu identity đã thấy trong một khoảng thời gian. Window quá ngắn có thể bỏ sót retry đến muộn hoặc replay sau outage. Window quá dài làm tăng dung lượng state và có thể loại nhầm một sự kiện mới nếu key không được thiết kế đúng.

Chọn window dựa trên:

- Thời hạn retry tối đa của exporter.
- Thời gian queue có thể tồn tại.
- Khoảng thời gian replay sau restart.
- Độ trễ của message/batch.
- Chính sách retention của backend.

### 8.3. Idempotent write khác với dedup mọi signal

Một write idempotent có thể cập nhật cùng một entity về cùng một trạng thái mà không tạo hiệu ứng phụ mới. Tuy nhiên, telemetry thường là dữ liệu append hoặc time-series; ghi cùng một datapoint lần thứ hai có thể được backend xử lý theo quy tắc khác nhau.

Đừng áp dụng upsert hoặc dedup chung cho mọi signal nếu chưa hiểu semantics của trace, metric và log. Một phép dedup sai có thể xóa dữ liệu hợp lệ.

## 9. Giảm duplicate từ phía Java/Spring Boot

Ứng dụng nên tạo một telemetry record cho mỗi thao tác được instrument và dùng một đường export có chủ đích.

### 9.1. Tránh instrumentation trùng

Khi Java Agent đã instrument HTTP server/client, JDBC hoặc messaging, hãy tạo manual spans cho bước nghiệp vụ riêng. Ví dụ:

~~~text
HTTP server span
   |
   +-- checkout.place-order (business span)
          |
          +-- HTTP client span (auto)
          |
          +-- JDBC client span (auto)
~~~

Cấu trúc này giúp trace có cả góc nhìn domain và kỹ thuật mà không tạo hai span cùng mô tả một HTTP client call.

### 9.2. Dùng một SDK/export pipeline nhất quán

Nếu Spring Boot starter hoặc Java Agent đã quản lý OpenTelemetry SDK, hãy dùng cùng instance đó cho manual instrumentation. Không khởi tạo provider/exporter thứ hai để gửi lại cùng dữ liệu.

Kiểm tra các biến môi trường và cấu hình signal-specific exporter. Đặc biệt, xác nhận ứng dụng không vừa gửi trực tiếp đến backend vừa gửi đến Collector rồi Collector lại forward về cùng backend.

### 9.3. Không retry business operation chỉ vì export telemetry lỗi

Export telemetry nên tách khỏi kết quả nghiệp vụ. Nếu gửi telemetry thất bại, không tự động chạy lại đơn hàng, thanh toán hoặc request chỉ để tạo lại telemetry. Điều đó có thể gây side effect nghiệp vụ và tạo thêm trace/log mới.

SDK batch processor và exporter có cơ chế riêng để xử lý telemetry. Hãy để application business flow theo hợp đồng nghiệp vụ, đồng thời theo dõi lỗi export độc lập.

## 10. Graceful shutdown và flush dữ liệu

Khi ứng dụng hoặc Collector dừng, các batch còn trong buffer cần được flush theo thời gian shutdown cho phép.

Với OpenTelemetry SDK trong Java, các provider như SdkTracerProvider, SdkMeterProvider và SdkLoggerProvider có lifecycle forceFlush/shutdown tương ứng. Nếu tự quản lý SDK, cần gọi các thao tác này trên provider theo thứ tự và trong giới hạn thời gian của ứng dụng. Nếu Java Agent hoặc Spring Boot integration sở hữu SDK, dùng lifecycle hook được integration hỗ trợ thay vì tạo provider mới.

Ở phía Collector:

- Dùng termination grace period đủ để queue có thời gian drain.
- Tránh kill -9 hoặc dừng process ngay khi queue còn dữ liệu.
- Nếu dùng persistent queue, mount storage bền vững và kiểm tra trạng thái sau restart.
- Đảm bảo orchestrator không thay thế Pod trước khi Collector có cơ hội shutdown theo cấu hình.

Flush thành công ở SDK chỉ xác nhận dữ liệu đã được chuyển qua bước export mà SDK kiểm soát. Nó không tự chứng minh backend đã lưu bền vững toàn bộ dữ liệu.

## 11. Theo dõi duplicate và export reliability

Nên theo dõi cả tình trạng exporter lẫn chất lượng dữ liệu ở backend.

Các chỉ số cần quan sát:

- Số spans, metric points và log records được nhận.
- Số records exporter gửi thành công hoặc thất bại.
- Queue size và queue capacity.
- Số lần retry và thời gian export.
- Số records bị refused hoặc dropped.
- Backend ingest errors và throttling.
- Duplicate rate nếu backend có thể đo identity lặp.
- Disk usage của persistent queue.
- Thời gian shutdown/drain.

Tên internal metric của Collector có thể thay đổi theo phiên bản và distribution. Hãy kiểm tra metric thực tế được expose thay vì hard-code dashboard dựa trên tên từ một bản phát hành khác.

### 11.1. Tạo tín hiệu duplicate có cardinality thấp

Nếu backend có thể phát hiện duplicate, tổng hợp số lượng theo signal, service, exporter hoặc backend. Không tạo metric label theo Trace ID, Span ID, request ID hoặc event ID.

Một metric dạng tổng hợp như số duplicate theo signal và outcome giúp phát hiện xu hướng mà không tạo một time series cho mỗi record.

### 11.2. Đối chiếu identity ở nhiều tầng

Khi duplicate tăng, so sánh:

1. Số record ứng dụng tạo ra.
2. Số record SDK export.
3. Số record Collector nhận.
4. Số batch exporter gửi và retry.
5. Số record backend lưu.
6. Số record query trả về.

Chênh lệch giữa hai tầng liên tiếp giúp khoanh vùng nơi dữ liệu bị nhân đôi hoặc mất. Nếu không có metric identity ở mọi tầng, dùng một trace hoặc event thử nghiệm có ID ổn định để kiểm tra đường đi.

## 12. Kiểm thử failure mode và duplicate

Không thể chứng minh exactly-once chỉ bằng một lần gửi thành công. Cần mô phỏng lỗi ở những thời điểm khác nhau.

### 12.1. Mất request trước khi backend nhận

- Chặn hoặc reset kết nối trước khi request đến backend.
- Xác nhận exporter retry theo policy.
- Kiểm tra backend chỉ nhận một bản nếu lần đầu chưa được tiếp nhận.
- Xác nhận queue không mất batch khi lỗi còn trong retry window.

### 12.2. Backend nhận nhưng response bị mất

Đây là test quan trọng để đánh giá duplicate:

1. Cho backend tiếp nhận batch.
2. Làm mất response hoặc reset kết nối sau khi backend đã xử lý.
3. Quan sát exporter retry.
4. Kiểm tra backend có deduplicate cùng identity hay lưu hai bản.
5. Ghi lại hành vi thực tế và giới hạn của backend.

Nếu không thể điều khiển response ở tầng backend, có thể dùng proxy thử nghiệm để mô phỏng lỗi sau khi forward request. Test phải xác nhận proxy thực sự forward request trước khi cắt response.

### 12.3. Restart Collector khi queue còn dữ liệu

- Tạo outage ở backend để queue tích lũy batch.
- Restart Collector theo cách triển khai bình thường.
- Xác nhận persistent queue còn dữ liệu sau restart.
- Khôi phục backend và quan sát queue drain.
- Kiểm tra duplicate nếu batch trước restart có trạng thái acknowledgment chưa rõ.

### 12.4. Test duplicate do cấu hình ứng dụng

Gửi một request qua service có Java Agent và manual instrumentation. Kiểm tra trace xem có span trùng ranh giới không. Tắt từng nguồn instrumentation trong môi trường test để xác định nguồn phát bản ghi.

### 12.5. Kiểm tra từng signal riêng

Trace, metric và log có semantics khác nhau. Không dùng kết quả dedup của trace để kết luận metrics hoặc logs cũng được deduplicate. Test riêng từng loại record và xác nhận backend behavior.

## 13. Runbook khi backend xuất hiện dữ liệu lặp

Khi phát hiện duplicate, xử lý theo thứ tự:

1. **Chọn một mẫu cụ thể:** lấy Trace ID/Span ID, metric identity hoặc log event ID.
2. **Xác minh ở storage:** loại trừ duplicate chỉ do dashboard/query.
3. **So sánh record:** xác định dữ liệu giống hoàn toàn hay chỉ giống tên/body/value.
4. **Kiểm tra nguồn tạo:** Java Agent, manual instrumentation, logging bridge và SDK provider.
5. **Kiểm tra đường export:** direct exporter, Collector receiver, pipeline và fan-out.
6. **Kiểm tra retry:** timeout, connection reset, 429/5xx, retry window và queue replay.
7. **Kiểm tra topology:** sidecar, agent, gateway, load balancer và nhiều backend route.
8. **Xác nhận dedup policy:** backend có hỗ trợ idempotency hoặc dedup cho signal đó không?
9. **Điều chỉnh một nguyên nhân:** sửa nguồn tạo, đường export hoặc dedup policy.
10. **Chạy lại failure test:** xác nhận duplicate giảm mà không làm mất telemetry ngoài dự kiến.

Không tắt retry hàng loạt chỉ để làm dashboard hết duplicate. Trước hết cần biết duplicate xuất phát từ đâu và hệ thống chấp nhận mức mất dữ liệu nào.

## 14. Checklist thiết kế export reliability

- [ ] Phân biệt retry attempt với duplicate record.
- [ ] Xác định nguồn duplicate ở application, SDK, network, Collector, backend hoặc query.
- [ ] Chọn delivery semantics phù hợp với mức chấp nhận mất dữ liệu.
- [ ] Không giả định OTLP/Collector cung cấp exactly-once end-to-end.
- [ ] Cấu hình retry có backoff và thời hạn tối đa.
- [ ] Theo dõi lỗi permanent như authentication, TLS và endpoint sai.
- [ ] Sizing sending queue theo lưu lượng và outage budget.
- [ ] Dùng persistent storage nếu cần phục hồi queue qua restart.
- [ ] Hiểu persistent queue có thể replay và vẫn có duplicate.
- [ ] Kiểm tra idempotency/dedup theo từng backend và từng signal.
- [ ] Dùng Trace ID + Span ID để điều tra trace duplicate.
- [ ] Xét Resource, Scope, attributes, timestamp và temporality khi phân tích metric duplicate.
- [ ] Dùng event identity phù hợp cho logs khi cần dedup.
- [ ] Không đưa ID duy nhất vào metric dimensions.
- [ ] Tránh gửi trực tiếp và qua Collector đến cùng backend ngoài chủ đích.
- [ ] Tránh auto instrumentation và manual instrumentation trùng operation.
- [ ] Flush/shutdown SDK và Collector trong thời gian graceful shutdown.
- [ ] Theo dõi queue, retry, export failure, refused/dropped records và backend ingest.
- [ ] Kiểm thử mất request, mất response sau ingest, restart và replay.
- [ ] Ghi rõ giới hạn delivery guarantee trong tài liệu vận hành.

## Kết luận

Dữ liệu bị gửi lặp là hệ quả có thể xảy ra khi hệ thống phải cân bằng giữa mất dữ liệu và retry trong môi trường có lỗi mạng hoặc backend. OTLP và Collector cung cấp batching, queue và retry để tăng khả năng phục hồi, nhưng không thể bảo đảm exactly-once xuyên ứng dụng, Collector và backend. Cách thiết kế phù hợp là tìm đúng nguồn duplicate, dùng identity ổn định theo từng signal, tận dụng dedup/idempotency khi backend hỗ trợ, giới hạn retry, bảo vệ queue và kiểm thử các tình huống acknowledgment không rõ ràng.
