# Partial success, dữ liệu bị từ chối và giới hạn bảo đảm giao nhận

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích partial success trong OTLP và phân biệt nó với lỗi truyền tải toàn bộ request.
- Nhận biết trường đếm dữ liệu bị từ chối cho traces, metrics và logs.
- Xử lý response partial success mà không gửi lại toàn bộ batch gây trùng dữ liệu.
- Phân biệt dữ liệu được receiver chấp nhận với dữ liệu đã được lưu bền vững ở backend.
- Mô tả retry, exponential backoff, timeout, queue và nguy cơ mất hoặc lặp telemetry.
- Cấu hình retry và sending queue trong OpenTelemetry Collector ở mức phù hợp.
- Thiết kế cảnh báo và quy trình chẩn đoán dữ liệu bị từ chối.
- Đánh giá giới hạn của bảo đảm giao nhận trong pipeline OTLP từ Java/Spring Boot đến backend.

## 1. Vì sao OTLP cần biểu diễn partial success?

OTLP là giao thức truyền telemetry giữa SDK, agent, OpenTelemetry Collector và các hệ thống nhận dữ liệu. Một request export có thể chứa nhiều span, metric datapoint hoặc log record. Receiver có thể xử lý được phần lớn dữ liệu nhưng phải từ chối một phần do giới hạn tài nguyên, dữ liệu không hợp lệ, quota hoặc chính sách tiếp nhận.

Nếu receiver chỉ trả về thành công hoặc thất bại cho toàn bộ request, client khó biết một phần dữ liệu đã được chấp nhận hay chưa. OTLP cung cấp cấu trúc partial success để receiver thông báo rằng request đã được xử lý một phần và cho biết số lượng phần tử bị từ chối.

Partial success là kết quả của một lần export. Nó không có nghĩa toàn bộ request thất bại, cũng không có nghĩa tất cả dữ liệu đã được lưu. Client cần đọc response đúng cách để tránh gửi lại những phần dữ liệu mà receiver đã chấp nhận.

~~~text
SDK / Java agent
      |
      | Export request: nhiều telemetry items
      v
OTLP receiver
      |
      +--> chấp nhận một phần
      |
      +--> từ chối một phần
      |
      v
OTLP response: partial_success
      |
      +--> số lượng bị từ chối
      +--> thông điệp mô tả
~~~

Trong ứng dụng Java/Spring Boot, exporter thường gửi telemetry theo batch. Một response partial success có thể phản ánh nhiều span hoặc datapoint trong cùng một lần export, chứ không nhất thiết tương ứng với một request nghiệp vụ duy nhất.

## 2. Partial success trong ba tín hiệu

OTLP có response riêng cho traces, metrics và logs. Mỗi response dùng một trường đếm tương ứng với loại dữ liệu bị từ chối.

| Tín hiệu | Response field | Số lượng được đếm |
|---|---|---|
| Traces | rejected_spans | Số span bị từ chối |
| Metrics | rejected_data_points | Số metric datapoint bị từ chối |
| Logs | rejected_log_records | Số log record bị từ chối |

Trường error_message có thể cung cấp mô tả dễ đọc về lý do hoặc tình trạng partial success. Đây là thông tin chẩn đoán cho con người; client không nên phân tích chuỗi này để quyết định logic retry hoặc phân loại lỗi máy móc.

### 2.1. Traces

Response của trace export có trường partial_success. Trường con rejected_spans cho biết số span bị receiver từ chối trong request.

Ví dụ response theo protobuf JSON:

~~~json
{
  "partialSuccess": {
    "rejectedSpans": 3,
    "errorMessage": "Some spans were rejected by the receiver"
  }
}
~~~

Nếu request có 100 span và receiver báo rejectedSpans bằng 3, có 3 span không được chấp nhận trong lần export đó. Response không nhất thiết chỉ ra chính xác span ID nào bị từ chối. Vì vậy, client không thể mặc định tạo lại đúng ba span đó để gửi lại.

### 2.2. Metrics

Metrics response dùng rejected_data_points. Đơn vị đếm là datapoint, không phải số metric instrument hay số time series.

~~~json
{
  "partialSuccess": {
    "rejectedDataPoints": 5,
    "errorMessage": "Some metric data points were rejected"
  }
}
~~~

Một metric có thể có nhiều datapoint theo resource, scope, attributes hoặc khoảng thời gian. Nếu một số datapoint bị từ chối, không được hiểu rằng toàn bộ metric instrument đã bị loại.

### 2.3. Logs

Logs response dùng rejected_log_records để đếm log record bị từ chối.

~~~json
{
  "partialSuccess": {
    "rejectedLogRecords": 2,
    "errorMessage": "Some log records were rejected"
  }
}
~~~

Log record có thể bị từ chối do dữ liệu không hợp lệ, giới hạn kích thước hoặc chính sách tiếp nhận. Không nên gửi lại nguyên batch chỉ vì một vài record bị từ chối; các record còn lại có thể đã được chấp nhận.

## 3. Phân biệt partial success và lỗi toàn bộ request

Hai kết quả này có semantics khác nhau:

| Kết quả | Ý nghĩa | Hành động tổng quát |
|---|---|---|
| Response thành công đầy đủ | Receiver chấp nhận request theo hợp đồng export | Hoàn tất lần export |
| Response partial success | Receiver xử lý một phần và từ chối một phần | Ghi nhận số lượng bị từ chối; không retry toàn request |
| RPC/HTTP error | Request không được xử lý thành công theo response giao thức | Áp dụng phân loại retryable/non-retryable |
| Timeout hoặc mất kết nối | Client không biết chắc receiver đã xử lý đến đâu | Retry có thể cần thiết nhưng có nguy cơ tạo bản ghi trùng |

Partial success là một response hợp lệ của OTLP. Với OTLP/HTTP, nó có thể đi cùng HTTP status thành công và phần body response chứa partial_success. Với OTLP/gRPC, RPC có thể hoàn tất thành công nhưng response message chứa partial_success.

Lỗi toàn bộ request được biểu diễn bằng lỗi giao thức, chẳng hạn HTTP error status hoặc gRPC status khác OK. Client phân loại lỗi đó theo chính sách retry của exporter.

Không coi mọi response HTTP 200 là bằng chứng rằng mọi item đều được chấp nhận. Khi response có body, cần giải mã partial_success theo giao thức. Tương tự, gRPC status OK không đồng nghĩa response không có partial success.

## 4. Vì sao không retry toàn bộ request partial success?

Khi receiver trả partial success, một phần dữ liệu đã được chấp nhận. Nếu client gửi lại nguyên request, các item đã được chấp nhận có thể được ghi thêm lần nữa.

Ví dụ:

~~~text
Batch gửi đi: A, B, C, D, E

Receiver:
  chấp nhận: A, B, D
  từ chối:   C, E

Response:
  partial_success
  rejected = 2

Nếu client gửi lại cả batch:
  A, B, D có nguy cơ xuất hiện trùng
  C, E có thể vẫn bị từ chối
~~~

OTLP exporter phải xem partial success là kết quả đã được xử lý, không retry lại toàn bộ request chỉ vì rejected count lớn hơn 0. Response chỉ cho biết số lượng bị từ chối, không cung cấp danh sách định danh đủ để client chọn chính xác item cần gửi lại.

Việc retry toàn batch có thể:

- Tạo span trùng trong trace backend.
- Làm sai số đếm hoặc aggregation nếu backend xử lý duplicate.
- Ghi lại log record đã được nhận.
- Tăng tải cho receiver đang có giới hạn hoặc đang từ chối dữ liệu.
- Làm khó điều tra vì cùng một telemetry item có thể xuất hiện nhiều lần.

Nếu cần phục hồi dữ liệu bị từ chối, phải xử lý nguyên nhân ở receiver hoặc thiết kế cơ chế lưu và phát lại có khả năng xác định item bị lỗi. Không tự suy ra danh sách item bị từ chối chỉ từ rejected count.

## 5. error_message dùng để làm gì?

error_message là thông tin chẩn đoán có thể giải thích lý do receiver từ chối một phần dữ liệu. Ví dụ:

- Một số span không hợp lệ.
- Datapoint không đáp ứng giới hạn hoặc quy tắc của backend.
- Receiver đã áp dụng quota hoặc giới hạn kích thước.
- Một số log record không được hỗ trợ.

Thông điệp này dành cho người vận hành và có thể thay đổi theo receiver, phiên bản hoặc cấu hình. Không nên:

- Parse chuỗi để quyết định có retry hay không.
- Dựa vào một cụm từ cố định để bỏ qua lỗi.
- Ghi nguyên văn thông điệp vào metric label.
- Giả định thông điệp luôn có mặt hoặc luôn chỉ rõ từng item.

Hãy dùng rejected count và loại response để nhận biết partial success; dùng error_message làm ngữ cảnh hỗ trợ chẩn đoán. Nếu receiver cung cấp thêm log hoặc metric nội bộ, dùng các tín hiệu đó để tìm nguyên nhân cụ thể.

## 6. Vì sao receiver từ chối một phần dữ liệu?

Nguyên nhân có thể đến từ nhiều tầng:

| Nhóm nguyên nhân | Ví dụ | Hướng xử lý |
|---|---|---|
| Dữ liệu không hợp lệ | Field sai kiểu, giá trị hoặc cấu trúc không hợp lệ | Kiểm tra SDK, instrumentation và payload OTLP |
| Giới hạn kích thước | Request hoặc item vượt giới hạn receiver | Giảm kích thước batch, giới hạn attributes hoặc tăng giới hạn có kiểm soát |
| Quota | Tenant hoặc project vượt quota | Kiểm tra quota và mức sử dụng |
| Cardinality | Quá nhiều metric series hoặc label values | Chuẩn hóa attributes và giảm cardinality |
| Chính sách tiếp nhận | Backend từ chối loại dữ liệu hoặc resource không được phép | Kiểm tra cấu hình receiver và backend |
| Phiên bản/schema | Dữ liệu dùng trường hoặc semantics không tương thích | Kiểm tra phiên bản SDK, Collector và backend |
| Áp lực tài nguyên | Hệ thống không đủ khả năng xử lý toàn bộ dữ liệu | Kiểm tra queue, CPU, memory và throughput |

Không phải mọi trường hợp partial success đều được giải quyết bằng tăng batch size hoặc bật retry. Nếu nguyên nhân là cardinality hoặc dữ liệu không hợp lệ, retry chỉ gửi lại dữ liệu lỗi và có thể làm tình hình nặng hơn.

## 7. Retry khi gặp lỗi giao thức

Retry được dùng khi client nhận lỗi có thể tạm thời, ví dụ receiver chưa sẵn sàng, quá tải hoặc request timeout. Exporter cần phân biệt lỗi tạm thời với lỗi cấu hình hoặc payload không thể xử lý.

Các tình huống thường có thể retry theo chính sách OTLP/exporter:

| Transport | Ví dụ lỗi có thể retry |
|---|---|
| HTTP | 429, 502, 503, 504 |
| gRPC | UNAVAILABLE, DEADLINE_EXCEEDED, RESOURCE_EXHAUSTED |

Danh sách và hành vi cụ thể phụ thuộc phiên bản exporter và cấu hình retry. Với HTTP, nếu receiver gửi Retry-After, client nên tôn trọng thời gian được yêu cầu theo quy tắc giao thức.

Các lỗi như request sai định dạng, endpoint không tồn tại, xác thực thất bại hoặc không đủ quyền thường không thể giải quyết bằng cách gửi lại liên tục. Cần sửa payload, endpoint, credential hoặc policy.

### 7.1. Exponential backoff và jitter

Retry liên tục theo chu kỳ cố định có thể khiến nhiều ứng dụng cùng gửi lại một lúc, tạo retry storm. Exponential backoff tăng khoảng chờ sau mỗi lần thất bại; jitter thêm độ ngẫu nhiên để phân tán thời điểm retry.

~~~text
Lần gửi 1: thất bại
       |
       v
Chờ ngắn + jitter
       |
       v
Lần gửi 2: thất bại
       |
       v
Chờ lâu hơn + jitter
       |
       v
Lần gửi 3: thất bại
       |
       v
Tiếp tục đến giới hạn retry/time
~~~

Retry cần có giới hạn thời gian, giới hạn queue và chính sách khi hết thời gian. Không giữ dữ liệu vô hạn trong heap để chờ backend hồi phục.

### 7.2. Timeout và kết quả không xác định

Timeout không luôn chứng minh receiver chưa nhận dữ liệu. Có thể receiver đã xử lý request nhưng response bị mất trên đường về. Client thấy timeout và retry; receiver có thể nhận cùng telemetry lần thứ hai.

Đây là một nguyên nhân khiến duplicate có thể xuất hiện ngay cả khi client retry đúng cách. OTLP không cung cấp bảo đảm exactly-once tổng quát cho việc export telemetry.

## 8. Giới hạn bảo đảm giao nhận

Không nên hiểu OTLP là một giao thức bảo đảm mọi telemetry được lưu đúng một lần. Kết quả thực tế phụ thuộc SDK, exporter, Collector, queue, mạng và backend.

| Cơ chế | Có thể giúp | Không bảo đảm |
|---|---|---|
| Retry | Phục hồi một số lỗi tạm thời | Không tạo duplicate |
| Exponential backoff | Giảm áp lực khi receiver quá tải | Không loại bỏ mất dữ liệu |
| In-memory queue | Tách tốc độ sinh dữ liệu khỏi export trong thời gian ngắn | Không sống sót qua process crash |
| Persistent queue | Giữ dữ liệu đang chờ qua một số lần restart | Không bảo đảm exactly-once hoặc tránh hỏng/mất storage |
| Export success response | Xác nhận receiver chấp nhận request theo giao thức | Không chứng minh backend đã ghi bền vững |
| Partial success response | Cho biết có dữ liệu bị từ chối | Không chỉ ra chính xác item nào để gửi lại |

### 8.1. At-most-once và at-least-once trong thực tế

Một pipeline không retry có thể tránh một số duplicate do gửi lại, nhưng có thể mất dữ liệu khi gặp lỗi tạm thời. Đây là hành vi gần với at-most-once ở ranh giới đó.

Một pipeline retry đến khi thành công có thể giảm khả năng mất dữ liệu khi lỗi tạm thời, nhưng nếu response bị mất sau khi receiver đã chấp nhận request, dữ liệu có thể được gửi lại và tạo duplicate. Đây là đặc điểm thường gặp của at-least-once delivery.

Đây là cách mô tả hành vi của pipeline, không phải cam kết exactly-once được OTLP đưa ra. Queue giới hạn, timeout, shutdown, partial success và lỗi backend đều có thể làm dữ liệu mất hoặc lặp.

### 8.2. Chấp nhận không đồng nghĩa lưu bền vững

Một Collector có thể trả response thành công ngay khi receiver đã nhận dữ liệu vào bộ nhớ hoặc queue. Backend phía sau có thể vẫn đang xử lý hoặc chưa ghi xuống storage bền vững.

Vì vậy, cần phân biệt:

1. SDK đã tạo telemetry.
2. Exporter đã gửi request.
3. Receiver đã chấp nhận request hoặc một phần request.
4. Collector đã chuyển dữ liệu đến exporter tiếp theo.
5. Backend đã nhận và lưu dữ liệu.
6. Dữ liệu còn tồn tại theo retention policy.

Một trạng thái thành công ở bước trước không tự động chứng minh tất cả bước sau đã hoàn tất.

## 9. Queue và retry trong OpenTelemetry Collector

Collector có thể sử dụng sending queue và retry để tách việc nhận telemetry khỏi việc gửi đến backend. Khi exporter gửi thất bại tạm thời, queue giữ request để thử lại theo cấu hình.

Một cấu hình minh họa:

~~~yaml
extensions:
  file_storage:
    directory: /var/lib/otelcol/storage

exporters:
  otlp:
    endpoint: backend.example:4317
    sending_queue:
      enabled: true
      storage: file_storage
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 300s

service:
  extensions: [file_storage]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp]
~~~

Ví dụ cần được điều chỉnh theo phiên bản Collector và exporter đang dùng. Extension file_storage cần quyền ghi và dung lượng đĩa phù hợp. Trong container, thư mục lưu trữ cần nằm trên volume có vòng đời đủ dài; lưu trên filesystem tạm sẽ không bảo vệ dữ liệu qua việc thay container.

### 9.1. In-memory queue và persistent queue

In-memory queue lưu request trong bộ nhớ của Collector. Nó hữu ích khi backend chậm trong thời gian ngắn, nhưng dữ liệu đang chờ có thể mất khi process bị kill, máy bị mất điện hoặc container bị thay thế.

Persistent queue dùng storage extension để lưu trạng thái queue trên đĩa. Nó giúp phục hồi dữ liệu đang chờ qua một số lần restart, nhưng cần quản lý:

- Dung lượng volume và ngưỡng cảnh báo.
- Quyền đọc/ghi của tiến trình Collector.
- Tốc độ I/O và khả năng phục hồi filesystem.
- Chính sách backup, encryption và retention.
- Hành vi khi queue đầy hoặc storage lỗi.

Persistent queue không biến pipeline thành exactly-once. Khi trạng thái export không rõ ràng, retry vẫn có thể gửi lại dữ liệu đã được backend chấp nhận trước đó.

### 9.2. Queue đầy

Khi queue đạt giới hạn, Collector không thể tiếp tục giữ mọi request. Tùy receiver, exporter và cấu hình, dữ liệu mới có thể bị từ chối hoặc bị loại khi enqueue thất bại. Hãy theo dõi queue size, capacity và số lần enqueue thất bại.

Tăng queue có thể hấp thụ đỉnh tải ngắn, nhưng không giải quyết tình trạng backend có throughput thấp hơn tốc độ sinh telemetry trong thời gian dài. Cần xử lý nguyên nhân gốc như tăng năng lực backend, giảm lượng telemetry, giảm cardinality hoặc điều chỉnh sampling.

## 10. Partial success ở giữa pipeline Collector

Collector có thể là receiver của SDK và đồng thời là exporter đến backend. Vì vậy, có thể xảy ra hai lần tiếp nhận khác nhau:

~~~text
Java SDK
   |
   | OTLP export
   v
Collector receiver
   |
   | processors / batch / queue
   v
Collector exporter
   |
   | OTLP export
   v
Backend receiver
~~~

SDK nhận partial success từ Collector receiver nếu Collector từ chối một phần dữ liệu tại đầu vào. Ở chặng tiếp theo, Collector exporter có thể nhận lỗi hoặc partial success từ backend.

Mỗi chặng có response và chính sách xử lý riêng. Một response thành công từ Collector về phía SDK không chứng minh backend cuối cùng đã lưu tất cả dữ liệu. Cần giám sát cả receiver, processor, exporter và backend.

Nếu Collector nhận dữ liệu rồi backend từ chối một phần, exporter của Collector cần ghi nhận partial success theo khả năng của phiên bản. Dữ liệu đã bị backend từ chối không tự xuất hiện trở lại trong queue chỉ vì Collector ghi log lỗi. Không giả định Collector có thể xác định từng span hoặc datapoint bị từ chối để gửi riêng.

## 11. Bảo toàn dữ liệu khi shutdown

Khi JVM hoặc Collector dừng, telemetry có thể còn nằm trong batch processor hoặc sending queue.

Với Java/Spring Boot:

- Cấu hình shutdown hook và thời gian dừng đủ để SDK flush.
- Gọi shutdown/close đúng lifecycle nếu ứng dụng tự quản lý SDK.
- Đặt termination grace period của container phù hợp với thời gian flush.
- Không kill -9 tiến trình như cách shutdown bình thường.
- Theo dõi lỗi export trong giai đoạn shutdown.

Với Collector:

- Dùng persistent queue khi yêu cầu vận hành cần giữ dữ liệu qua restart.
- Cấp đủ thời gian shutdown để queue và storage được flush theo khả năng extension.
- Bảo đảm volume vẫn còn khi pod hoặc container được thay thế.
- Kiểm thử khôi phục queue sau restart trong môi trường staging.

Flush thành công vẫn không phải bằng chứng rằng mọi dữ liệu đã được lưu bền vững ở backend; cần xác minh ở hệ thống nhận cuối cùng nếu có yêu cầu lưu trữ quan trọng.

## 12. Theo dõi exporter và pipeline

Để phát hiện dữ liệu bị từ chối hoặc mất, cần quan sát chính đường telemetry:

- Số lượng telemetry được gửi và gửi thành công.
- Số lần export thất bại và retry.
- Số lượng request hoặc item bị từ chối.
- Kích thước queue và tỷ lệ sử dụng queue.
- Số lần enqueue thất bại.
- Thời gian export và timeout.
- CPU, memory, disk I/O và dung lượng persistent queue.
- Log cảnh báo partial success từ exporter hoặc Collector.

Tên metric nội bộ có thể thay đổi theo phiên bản SDK, Collector và exporter. Hãy dùng telemetry nội bộ mà bản triển khai cung cấp và kiểm tra danh sách metric thực tế thay vì hard-code dashboard theo tên của một phiên bản khác.

Không chỉ theo dõi backend có nhận traces hay không. Nếu không có trace mới, nguyên nhân có thể nằm ở sampling, exporter, queue, Collector hoặc backend. Theo dõi từng chặng giúp khoanh vùng chính xác hơn.

## 13. Quy trình xử lý partial success

Khi phát hiện partial success, có thể thực hiện theo thứ tự:

1. Xác định tín hiệu bị ảnh hưởng: traces, metrics hay logs.
2. Đọc rejected_spans, rejected_data_points hoặc rejected_log_records.
3. Ghi nhận error_message để hỗ trợ chẩn đoán, không dùng chuỗi này làm logic máy móc.
4. Không retry toàn bộ request partial success.
5. Kiểm tra log và metric của receiver để xác định lý do từ chối.
6. Kiểm tra kích thước batch, quota, cardinality, schema và dữ liệu attributes.
7. Sửa nguyên nhân ở SDK, instrumentation, Collector hoặc backend.
8. Kiểm tra một batch mới để xác nhận tỷ lệ bị từ chối giảm.
9. Theo dõi duplicate và dropped telemetry trong quá trình thay đổi.

Nếu dữ liệu bị từ chối là quan trọng, cần xác định liệu hệ thống nguồn còn lưu bản gốc hay không. Telemetry exporter không nên được coi là kho lưu trữ nghiệp vụ. Không thiết kế ứng dụng phụ thuộc vào việc có thể replay chính xác mọi span/log đã bị từ chối.

## 14. Tình huống minh họa

Một ứng dụng Spring Boot gửi batch 200 span đến Collector. Collector nhận 200 span, nhưng một số span không đáp ứng giới hạn tiếp nhận. Collector trả response partial success với rejected_spans bằng 4.

Hành vi đúng:

- Exporter ghi nhận 4 span bị từ chối.
- Batch đó được xem là đã có kết quả partial success.
- Exporter không gửi lại toàn bộ 200 span.
- Nhóm vận hành kiểm tra nguyên nhân từ chối và sửa dữ liệu hoặc cấu hình.
- Những batch mới sau thay đổi được theo dõi để xác nhận kết quả.

Hành vi không phù hợp là retry nguyên batch 200 span. Điều đó có thể tạo thêm bản sao của 196 span đã được chấp nhận mà vẫn không khắc phục được 4 span lỗi.

Một tình huống khác: Collector gửi batch đến backend nhưng nhận HTTP 503. Đây là lỗi tạm thời có thể retry theo chính sách exporter. Queue giữ request, backoff tăng dần và exporter thử lại trong giới hạn thời gian. Nếu backend đã xử lý request nhưng response 503 được tạo hoặc truyền về trong một tình huống không rõ ràng, lần retry có thể tạo duplicate. Đây là rủi ro cần được chấp nhận và giám sát.

## 15. Chẩn đoán các biểu hiện thường gặp

| Biểu hiện | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Export trả thành công nhưng thiếu một số span | Response partial success | Kiểm tra rejected_spans và log receiver |
| Metrics có datapoint bị thiếu | Cardinality, quota hoặc datapoint không hợp lệ | Kiểm tra rejected_data_points và giới hạn backend |
| Logs bị thiếu nhưng HTTP status là 200 | Partial success trong response body | Kiểm tra rejected_log_records |
| Telemetry xuất hiện trùng sau sự cố mạng | Retry sau timeout khi receiver có thể đã chấp nhận dữ liệu | Kiểm tra retry, timeout và khả năng duplicate |
| Dữ liệu mất sau restart Collector | Chỉ dùng in-memory queue hoặc volume không bền vững | Kiểm tra sending_queue và storage extension |
| Queue tăng liên tục | Backend chậm hơn tốc độ sinh telemetry | Kiểm tra throughput, retry và năng lực backend |
| Queue đầy và dữ liệu bị từ chối | Capacity quá thấp hoặc outage kéo dài | Kiểm tra enqueue failures, dung lượng và thời gian outage |
| Retry không khắc phục lỗi | Lỗi cấu hình, payload hoặc quyền truy cập không retryable | Sửa endpoint, credential, schema hoặc policy |
| Collector báo thành công nhưng backend thiếu dữ liệu | Thành công chỉ ở chặng SDK đến Collector | Kiểm tra exporter và backend ở chặng tiếp theo |

## 16. Nguyên tắc bảo đảm giao nhận

Khi thiết kế pipeline OTLP, cần đặt kỳ vọng rõ:

- Partial success là kết quả hợp lệ và phải được xử lý riêng.
- Không retry nguyên request partial success.
- Retry chỉ dành cho lỗi có thể tạm thời theo chính sách exporter.
- Dùng backoff, jitter, timeout và giới hạn retry để tránh retry storm.
- Queue giúp hấp thụ tải nhưng có giới hạn dung lượng và vòng đời.
- Persistent queue tăng khả năng phục hồi sau restart nhưng không bảo đảm exactly-once.
- Timeout có thể dẫn đến kết quả không xác định và duplicate khi retry.
- Receiver chấp nhận dữ liệu không đồng nghĩa backend đã lưu bền vững.
- Mỗi chặng trong pipeline cần được giám sát độc lập.

Đối với dữ liệu nghiệp vụ cần bảo đảm giao nhận nghiêm ngặt, hãy dùng cơ chế lưu trữ và giao nhận của hệ thống nghiệp vụ. Telemetry phục vụ quan sát và không thay thế event log, transactional outbox hoặc message broker có hợp đồng lưu trữ riêng.

## Tài liệu tham khảo

- [OpenTelemetry Protocol — OTLP specification](https://opentelemetry.io/docs/specs/otlp/)
- [OTLP Export response and partial success](https://opentelemetry.io/docs/specs/otlp/#otlphttp)
- [OpenTelemetry Collector — Resiliency](https://opentelemetry.io/docs/collector/resiliency/)
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry Java — Exporters](https://opentelemetry.io/docs/languages/java/exporters/)

## Kết luận

Partial success cho biết receiver đã chấp nhận một phần request OTLP và từ chối một phần, với rejected count riêng cho spans, metric datapoints và log records. Đây là response hợp lệ, không phải lỗi truyền tải toàn bộ request; exporter không nên retry nguyên batch vì có thể tạo duplicate cho dữ liệu đã được nhận. Retry có ích với lỗi tạm thời nhưng timeout, queue giới hạn, shutdown và nhiều chặng export khiến OTLP không bảo đảm exactly-once. Hãy giám sát rejected counts, retry, queue và lỗi exporter ở từng chặng; dùng persistent queue khi cần tăng khả năng phục hồi và xác minh dữ liệu ở backend cuối cùng khi yêu cầu vận hành đòi hỏi.
