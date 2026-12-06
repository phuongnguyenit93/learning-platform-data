# Chi phí gom lô, nén, hàng đợi và thử lại

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích batching ở Java SDK và OpenTelemetry Collector làm giảm overhead như thế nào.
- Phân biệt batch processor với exporter sending queue.
- Đánh giá trade-off giữa batch size, độ trễ, bộ nhớ và throughput.
- Cấu hình gzip compression cho OTLP và ước tính lợi ích mạng so với chi phí CPU.
- Mô tả retry, exponential backoff, jitter và giới hạn thời gian thử lại.
- Tính dung lượng queue theo tốc độ telemetry, kích thước batch và thời gian backend gián đoạn.
- Phân biệt queue trong JVM, queue trong Collector và persistent queue trên đĩa.
- Nhận biết duplicate, queue overflow, dropped data và retry amplification.
- Lập kế hoạch benchmark để chọn cấu hình phù hợp với ứng dụng Java/Spring Boot.

## 1. Vì sao cần tối ưu đường export?

Ứng dụng Java/Spring Boot có thể tạo nhiều spans, metric datapoints và log records trong mỗi giây. Nếu export từng record riêng lẻ, hệ thống phải trả chi phí cho nhiều request mạng, mã hóa giao thức, scheduling và xử lý ở backend.

Các cơ chế thường dùng để giảm chi phí và tăng độ bền:

- **Batching:** gom nhiều telemetry records vào một lần export.
- **Compression:** nén payload trước khi truyền qua mạng.
- **Queue:** giữ các batch đang chờ gửi, tách tốc độ tạo telemetry khỏi tốc độ backend xử lý.
- **Retry:** gửi lại khi gặp lỗi tạm thời.

Các cơ chế này giải quyết những vấn đề khác nhau. Batching giảm số lần gửi; compression giảm byte truyền; queue hấp thụ chênh lệch tốc độ; retry giúp vượt qua lỗi tạm thời. Chúng cũng tiêu thụ tài nguyên và có thể làm tăng độ trễ.

~~~text
Java / Spring Boot
       |
       v
SDK batch processor / metric reader
       |
       | OTLP batch
       v
Collector receiver
       |
       v
memory_limiter -> batch processor
       |
       v
Exporter sending queue
       |
       +---- retry + backoff
       |
       v
Compression -> OTLP transport
       |
       v
Telemetry backend
~~~

Sơ đồ thể hiện các lớp khái niệm. Vị trí nén thực tế phụ thuộc exporter và transport; queue giữ request chờ exporter, còn batching tạo các lô dữ liệu trước khi gửi.

## 2. Batching là gì?

Batching gom nhiều telemetry records thành một request export. Ví dụ, thay vì gửi 100 spans bằng 100 request riêng, SDK hoặc Collector có thể gửi chúng trong một số batch nhỏ hơn.

Lợi ích:

- Giảm số request và overhead giao thức.
- Giảm số lần scheduling và syscall liên quan đến gửi dữ liệu.
- Tăng hiệu quả sử dụng kết nối mạng.
- Tạo payload có kích thước phù hợp hơn với backend.

Chi phí:

- Record đầu tiên phải chờ các record tiếp theo hoặc timeout flush.
- Bộ nhớ cần giữ dữ liệu trong lúc gom.
- Batch lớn làm tăng kích thước request và chi phí xử lý khi retry.
- Nếu một request bị từ chối, việc chẩn đoán có thể khó hơn vì nhiều records nằm trong cùng batch.

Batching không đồng nghĩa với queue. Batch processor quyết định nhóm records nào được gửi cùng nhau; sending queue quyết định batch đã tạo được lưu chờ export ra sao.

## 3. Batching trong Java SDK

Với traces, OpenTelemetry Java SDK thường dùng BatchSpanProcessor. Processor nhận span đã kết thúc, đưa vào queue nội bộ và export theo batch.

Các tham số quan trọng:

| Tham số | Ý nghĩa | Tác động |
|---|---|---|
| maxQueueSize | Số span tối đa chờ trong queue | Tăng khả năng hấp thụ burst nhưng dùng thêm heap |
| maxExportBatchSize | Số span tối đa trong một lần export | Batch lớn giảm request nhưng tăng payload |
| scheduleDelay | Khoảng thời gian tối đa giữa các lần flush theo lịch | Nhỏ giảm độ trễ, lớn có thể gom được batch lớn hơn |
| exportTimeout | Giới hạn thời gian chờ một lần export | Quá ngắn gây timeout; quá dài giữ worker lâu |

Ví dụ cấu hình Java agent bằng environment variables:

~~~bash
OTEL_BSP_MAX_QUEUE_SIZE=4096
OTEL_BSP_MAX_EXPORT_BATCH_SIZE=512
OTEL_BSP_SCHEDULE_DELAY=5000
OTEL_BSP_EXPORT_TIMEOUT=30000
~~~

Các giá trị thời gian ở ví dụ tính bằng millisecond. Đây là cấu hình minh họa; hãy kiểm tra phiên bản Java agent/SDK và giới hạn hợp lệ của từng thuộc tính trước khi triển khai.

Khi queue đầy, BatchSpanProcessor không thể giữ thêm vô hạn. Span mới có thể bị drop theo hành vi của processor. Vì vậy, tăng queue chỉ kéo dài thời gian chịu được exporter chậm; nó không giải quyết được tình trạng backend liên tục xử lý chậm hơn tốc độ sinh spans.

## 4. Batching metrics và logs trong Java

Mỗi tín hiệu có cơ chế export riêng:

- Traces dùng SpanProcessor, thường là BatchSpanProcessor.
- Metrics dùng MetricReader, thường là PeriodicMetricReader với chu kỳ export.
- Logs dùng LogRecordProcessor, có thể dùng BatchLogRecordProcessor.

Metrics thường được tổng hợp trong SDK trước khi export. PeriodicMetricReader thu thập và export metric data theo chu kỳ, vì vậy không nên hiểu OTEL_METRIC_EXPORT_INTERVAL như queue size của spans.

Với logs, batch processor giữ log records chờ export và có giới hạn queue, batch size, schedule delay và export timeout tương tự về mục đích. Tên thuộc tính cấu hình phụ thuộc phiên bản Java SDK/agent.

Không dùng một bộ tham số chung cho cả ba tín hiệu mà không đo. Log body có thể lớn hơn span nhiều lần; metric export thường có nhịp định kỳ và số datapoints khác hẳn số spans.

## 5. Batch processor trong Collector

Collector có batch processor để gom telemetry sau receiver và các processor đứng trước nó.

Ví dụ:

~~~yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
    spike_limit_mib: 256

  batch:
    timeout: 5s
    send_batch_size: 1024
    send_batch_max_size: 2048

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
~~~

Các trường có ý nghĩa:

- timeout: thời gian chờ trước khi flush batch ngay cả khi chưa đạt ngưỡng.
- send_batch_size: ngưỡng số datapoints/records kích hoạt việc gửi batch.
- send_batch_max_size: giới hạn trên của batch; khi được đặt, batch được chia để không vượt giới hạn này.

send_batch_size là ngưỡng kích hoạt flush, không phải hard maximum. Nếu cần giới hạn kích thước batch, dùng send_batch_max_size và kiểm tra semantics theo phiên bản Collector.

Batch processor không tự bảo đảm request nhỏ hơn giới hạn byte của backend. Một số span hoặc log record có attributes/body rất lớn có thể khiến batch đạt giới hạn byte dù số record thấp. Cần đo payload size thực tế và áp dụng giới hạn phù hợp ở nguồn hoặc processor.

## 6. Batch ở SDK và Collector có thể cộng dồn

Một ứng dụng có thể batch trước khi gửi đến Collector, sau đó Collector lại batch trước khi gửi backend.

~~~text
Span được kết thúc trong JVM
        |
        v
BatchSpanProcessor
  queue + batch 512
        |
        v
OTLP request đến Collector
        |
        v
Collector receiver
        |
        v
batch processor
  gom tối đa theo cấu hình
        |
        v
Exporter queue
        |
        v
Backend
~~~

Hai tầng batching có thể giảm overhead ở hai chặng khác nhau, nhưng cũng cộng thêm thời gian chờ và bộ nhớ.

Không nhất thiết phải đặt batch size lớn ở cả SDK lẫn Collector. Nếu SDK đã gửi batch lớn, Collector có thể chỉ cần gom thêm khi có nhiều upstream instances hoặc khi backend cần batch lớn hơn. Hãy đo từng chặng trước khi tăng các ngưỡng.

## 7. Trade-off giữa batch size và latency

Batch nhỏ:

- Flush nhanh hơn khi traffic thấp.
- Dùng ít bộ nhớ cho mỗi batch.
- Tạo nhiều request hơn và tăng overhead mạng/backend.

Batch lớn:

- Giảm số request trên cùng lượng telemetry.
- Thường cải thiện throughput khi backend xử lý batch hiệu quả.
- Có thể tăng latency chờ gom, bộ nhớ, payload size và chi phí retry.

| Điều kiện | Cấu hình thường nên thử trước |
|---|---|
| Traffic thấp, cần telemetry xuất hiện nhanh | Batch nhỏ hơn và timeout ngắn |
| Traffic cao, backend xử lý batch tốt | Batch vừa/lớn và timeout vừa phải |
| Backend giới hạn kích thước request | Giới hạn batch max và payload bytes |
| Log records có body lớn | Batch theo kích thước thực tế, giảm body không cần thiết |
| Nhiều ứng dụng gửi về một gateway | Đo tổng throughput và batch tại gateway |

Không có một batch size tối ưu cho mọi tín hiệu và backend. Cần đo p50/p95 export latency, request rate, payload bytes, CPU và memory khi thay đổi từng tham số.

## 8. Compression giảm byte truyền như thế nào?

Compression nén payload trước khi gửi qua transport. OTLP hỗ trợ gzip compression cho các exporter/receiver tương thích.

Ví dụ cấu hình Collector OTLP exporter:

~~~yaml
exporters:
  otlp/backend:
    endpoint: backend.example:4317
    compression: gzip
    timeout: 10s
~~~

Với Java exporter, có thể cấu hình:

~~~bash
OTEL_EXPORTER_OTLP_COMPRESSION=gzip
~~~

Tên biến và phạm vi áp dụng cần kiểm tra theo exporter đang dùng. Có thể có cấu hình riêng cho traces, metrics hoặc logs nếu ứng dụng cần các endpoint khác nhau.

Compression có lợi khi payload có nhiều chuỗi lặp lại như tên service, attribute keys, route template, status và log message có cấu trúc. Payload chứa nhiều giá trị entropy cao hoặc dữ liệu đã nén có thể giảm ít hơn.

## 9. Compression có chi phí CPU

Compression không miễn phí. CPU phải thực hiện nén ở phía gửi và giải nén ở phía nhận. Với payload nhỏ hoặc mạng nội bộ tốc độ cao, thời gian CPU có thể lớn hơn phần thời gian mạng tiết kiệm được.

Một mô hình đơn giản:

\[
S = \frac{B_{compressed}}{B_{raw}}
\]

Trong đó:

- Braw là số byte payload trước nén.
- Bcompressed là số byte sau nén.
- S là tỷ lệ kích thước sau nén; S càng nhỏ thì giảm byte càng nhiều.

Ví dụ, payload thô 10 MB được nén còn 3 MB:

\[
S = \frac{3}{10} = 0.3
\]

Lượng byte giảm khoảng 70%. Tuy nhiên, kết quả thực tế phụ thuộc cấu trúc telemetry, mức độ lặp lại, batch size và thuật toán.

Khi đánh giá compression, đo:

- CPU time của Collector và ứng dụng.
- Bytes gửi qua mạng.
- Export latency.
- Throughput records/giây.
- Tỷ lệ nén theo từng tín hiệu.
- CPU và latency phía backend khi giải nén.

Nếu CPU đã là bottleneck, bật gzip có thể làm giảm throughput dù tiết kiệm băng thông.

## 10. Vì sao batch và compression ảnh hưởng lẫn nhau?

Compression thường hiệu quả hơn khi payload có đủ dữ liệu lặp lại. Batch lớn có thể tăng khả năng tìm mẫu lặp trong cùng payload và giảm overhead cố định của mỗi request.

Nhưng batch lớn cũng:

- Tốn RAM hơn trong lúc gom.
- Chờ lâu hơn khi traffic thấp.
- Tạo payload lớn hơn và tốn thời gian nén lâu hơn.
- Khi retry, phải gửi lại một request lớn hơn nếu kết quả lần trước không xác định.

Do đó, không nên tối ưu batch size và compression độc lập. Thử các tổ hợp batch size/timeout và compression để tìm điểm cân bằng.

## 11. Exporter sending queue khác batch processor

Batch processor tạo batch từ telemetry. Sending queue của exporter giữ các batch hoặc export requests đang chờ worker gửi đến backend.

| Thành phần | Chức năng | Đơn vị khái niệm |
|---|---|---|
| Batch processor | Gom nhiều records thành một batch | Records/datapoints trong batch |
| Sending queue | Giữ các request chờ exporter gửi | Queue items; đơn vị thực tế tùy exporter helper/version |
| Retry | Thử gửi lại request lỗi tạm thời | Lần thử và thời gian chờ |
| Persistent storage | Giữ queue qua restart | Dung lượng storage |

Ví dụ:

~~~yaml
exporters:
  otlp/backend:
    endpoint: backend.example:4317
    sending_queue:
      enabled: true
      num_consumers: 8
      queue_size: 4000
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      multiplier: 1.5
      max_interval: 30s
      max_elapsed_time: 300s
~~~

queue_size trong cấu hình exporter helper thường giới hạn số queue items/requests, không mặc nhiên là số spans hoặc số byte. Đơn vị và các tùy chọn queue sizer có thể thay đổi theo phiên bản. Hãy xác minh schema của exporter đang dùng trước khi suy ra dung lượng bộ nhớ từ con số queue_size.

Queue có nhiều consumers có thể tăng throughput khi backend và mạng còn năng lực. Nếu backend đang rate limit hoặc quá tải, tăng consumers có thể làm tăng concurrency và khiến lỗi nhiều hơn.

## 12. Retry và exponential backoff

Retry giúp vượt qua lỗi tạm thời như connection reset, timeout, HTTP 502/503/504 hoặc gRPC UNAVAILABLE. Không nên retry vô hạn các lỗi cấu hình, xác thực hoặc payload không hợp lệ.

Exponential backoff tăng dần thời gian chờ:

\[
t_n = \min(t_{max}, t_0 \times m^n)
\]

Trong đó t0 là thời gian chờ ban đầu, m là hệ số tăng và tmax là giới hạn tối đa.

Jitter thêm độ ngẫu nhiên để nhiều Collector instances không retry cùng lúc. Exporter helper của Collector có hành vi backoff theo implementation; không phải phiên bản nào cũng expose một trường cấu hình jitter riêng.

Ví dụ retry:

~~~yaml
retry_on_failure:
  enabled: true
  initial_interval: 1s
  multiplier: 1.5
  max_interval: 30s
  max_elapsed_time: 300s
~~~

max_elapsed_time giới hạn tổng thời gian retry. Khi hết retry budget, batch có thể bị loại và exporter ghi nhận lỗi. Chọn thời gian này dựa trên outage mục tiêu và khả năng queue, không đặt vô hạn chỉ để tránh thấy lỗi.

## 13. Retry có thể gây duplicate

Giả sử Collector gửi một batch đến backend. Backend đã nhận và ghi dữ liệu nhưng response bị mất trên đường về. Collector thấy timeout và retry batch.

Backend có thể nhận batch lần thứ hai. Vì vậy, retry không bảo đảm exactly-once cho toàn bộ đường export.

~~~text
Collector                 Backend
    |                        |
    |------ batch A -------->|
    |                        | ghi nhận A
    |<--- response bị mất ---X
    |                        |
    |------ retry A -------->|
    |                        | có thể nhận A lần nữa
~~~

Khi đánh giá duplicate:

- Không giả định timeout nghĩa là backend chưa nhận dữ liệu.
- Kiểm tra backend có deduplicate theo trace/span ID hoặc cơ chế riêng không.
- Không dùng metric đếm sự kiện export làm số liệu nghiệp vụ chính xác nếu có retry/duplicate.
- Với dữ liệu nghiệp vụ, dùng nguồn sự thật riêng và semantics idempotency của ứng dụng.

## 14. Queue trong JVM và chi phí bộ nhớ

BatchSpanProcessor giữ spans trong queue nội bộ của JVM trước khi export. Queue này thường nằm trong heap tiến trình.

Ước tính bộ nhớ thô:

\[
M \approx Q \times \bar{s}
\]

Trong đó:

- Q là số span tối đa chờ trong queue.
- s̄ là kích thước trung bình của một span trong bộ nhớ.

Đây chỉ là ước tính đơn giản. Object overhead, strings, attributes, events và cấu trúc nội bộ có thể làm footprint lớn hơn kích thước OTLP payload.

Tăng OTEL_BSP_MAX_QUEUE_SIZE có thể giúp hấp thụ outage ngắn, nhưng cũng làm tăng heap và GC pressure. Nếu queue đầy liên tục, cần xử lý tốc độ export hoặc giảm telemetry thay vì chỉ tiếp tục tăng queue.

Queue trong JVM không bền vững qua process crash. Khi container bị kill hoặc JVM dừng đột ngột, spans chưa export có thể mất.

## 15. Queue trong Collector và persistent storage

Collector exporter sending queue có thể giữ request trong RAM hoặc dùng storage extension để lưu bền vững hơn.

Ví dụ:

~~~yaml
extensions:
  file_storage:
    directory: /var/lib/otelcol/storage

exporters:
  otlp/backend:
    endpoint: backend.example:4317
    sending_queue:
      enabled: true
      queue_size: 4000
      storage: file_storage
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      max_interval: 30s
      max_elapsed_time: 300s

service:
  extensions: [file_storage]
~~~

Đây là ví dụ khung; cần bật đúng storage extension trong service, kiểm tra quyền đọc/ghi và cấu hình volume bền vững. Không lưu queue trên filesystem tạm nếu kỳ vọng dữ liệu tồn tại sau khi Pod bị thay thế.

Persistent queue tăng khả năng phục hồi sau restart nhưng có chi phí:

- Disk capacity và I/O.
- Latency ghi/đọc queue.
- Quản lý volume, permission và lifecycle.
- Rủi ro storage đầy hoặc hỏng.
- Bảo vệ dữ liệu telemetry trên đĩa.

Persistent queue cũng không bảo đảm exactly-once. Nếu backend đã nhận batch nhưng Collector chưa ghi nhận response trước khi restart, batch có thể được gửi lại sau phục hồi.

## 16. Tính dung lượng queue theo outage

Dung lượng queue nên dựa trên chênh lệch giữa tốc độ nhận và tốc độ export.

Nếu:

- Rin là tốc độ dữ liệu đi vào queue.
- Rout là tốc độ dữ liệu được export thành công.
- T là thời gian backend chậm hoặc ngừng.

Backlog tăng gần đúng:

\[
B = \max(0, R_{in} - R_{out}) \times T
\]

Ví dụ Collector nhận 12 MB telemetry mỗi phút nhưng chỉ export được 4 MB mỗi phút trong 15 phút:

\[
B = (12 - 4) \times 15 = 120\ MB
\]

Queue cần giữ ít nhất phần backlog ước tính cộng thêm khoảng dự phòng cho burst và biến động kích thước payload.

Khi backend ngừng hoàn toàn, Rout xấp xỉ 0:

\[
B \approx R_{in} \times T
\]

Nếu backend phục hồi nhưng chỉ export được bằng tốc độ nhận, backlog không giảm. Để queue xả hết, throughput export phải lớn hơn throughput mới đi vào.

### 16.1. Từ byte sang queue items

Nếu queue đếm request/batch, cần ước tính kích thước batch trung bình:

\[
Q \approx \frac{B}{\bar{b}}
\]

Trong đó b̄ là kích thước trung bình của một queue item. Ví dụ backlog 120 MB và batch trung bình 300 KB tương ứng khoảng 400 queue items.

Không lấy kích thước trung bình của một span để tính trực tiếp queue items nếu queue thực tế chứa export requests gồm nhiều spans. Hãy đo kích thước request sau batching.

## 17. Backpressure và queue overflow

Khi downstream không theo kịp, queue tăng. Khi queue đầy, exporter không thể nhận thêm request. Tùy pipeline và component, dữ liệu có thể bị từ chối về upstream, bị drop hoặc làm phát sinh enqueue failures.

~~~text
Tốc độ nhận > tốc độ gửi
          |
          v
Queue tăng
          |
          +---- còn dung lượng ---> tiếp tục tích lũy
          |
          v
Queue đầy
          |
          +---- upstream nhận lỗi/backpressure nếu được hỗ trợ
          |
          +---- enqueue failure / dropped telemetry
~~~

Backpressure có thể giúp upstream giảm tốc độ nếu client và transport xử lý lỗi phù hợp. Tuy nhiên, nếu ứng dụng tiếp tục tạo telemetry nhanh hơn khả năng export trong thời gian dài, mọi queue hữu hạn cuối cùng sẽ đầy.

Theo dõi queue utilization, enqueue failures, receiver refused data và dropped telemetry. Không chỉ nhìn số exporter retry vì queue có thể đang đầy trước khi retry thành công.

## 18. Compression và queue tương tác với nhau

Compression thường diễn ra khi exporter chuẩn bị gửi request, trong khi queue có thể giữ dữ liệu ở dạng nội bộ trước hoặc trong quá trình export tùy implementation.

Do đó, không giả định bật gzip sẽ làm giảm tương ứng dung lượng in-memory queue. Queue size có thể đếm request items chứ không phải byte nén. Persistent storage cũng có cách serialize riêng.

Khi capacity planning:

- Đo heap usage khi queue tăng.
- Đo disk usage nếu dùng persistent queue.
- Đo byte trên wire khi bật gzip.
- Đo CPU encode/compress/decompress.
- Đo latency từ lúc nhận đến lúc export.

Nếu mục tiêu chính là giảm RAM, compression mạng có thể không giúp nhiều. Nếu mục tiêu là giảm bandwidth hoặc chi phí ingest theo byte, gzip có thể hữu ích dù queue RAM gần như không đổi.

## 19. Tối ưu theo tín hiệu

Traces, metrics và logs có kích thước, tần suất và semantics khác nhau.

| Tín hiệu | Nguồn chi phí thường lớn | Hướng tối ưu |
|---|---|---|
| Traces | Số span, attributes, events và sampling | Giảm attributes dư thừa, sampling có mục tiêu, batch hợp lý |
| Metrics | Cardinality, số datapoints và export interval | Giới hạn dimensions, tránh ID động, chọn chu kỳ phù hợp |
| Logs | Body lớn, stack trace, volume và severity thấp | Structured logging, giảm body, sampling/retention theo chính sách |

Không áp dụng cùng một batch size hoặc queue capacity cho mọi tín hiệu nếu nhu cầu khác nhau. Một log record có stack trace có thể lớn hơn nhiều spans; metric export theo chu kỳ có thể tạo burst datapoints.

## 20. Benchmark và chọn cấu hình

Để chọn batch, compression, queue và retry, hãy tạo workload gần với production:

1. Đo baseline khi không thay đổi cấu hình.
2. Ghi nhận records/giây, payload bytes, CPU, memory và export latency.
3. Thử batch size nhỏ, vừa và lớn.
4. Thử timeout flush khác nhau.
5. So sánh gzip bật/tắt trên cùng workload.
6. Mô phỏng backend chậm và unavailable.
7. Quan sát queue peak, queue drain rate và dropped data.
8. Khởi động lại Collector khi persistent queue có backlog.
9. So sánh số record gửi ở nguồn với số record backend nhận.
10. Chọn cấu hình đạt SLO latency và loss trong giới hạn tài nguyên.

Các chỉ số nên đo:

- CPU và heap của JVM.
- CPU, memory và disk I/O của Collector.
- OTLP request rate và payload bytes.
- Compression ratio.
- Export success/failure và retry count.
- Queue size, capacity và enqueue failures.
- p50/p95/p99 export latency.
- Telemetry dropped/refused.
- Backend ingest rate và quota response.

Thay đổi từng nhóm tham số một cách có kiểm soát để biết nguyên nhân cải thiện hoặc suy giảm. Benchmark cần bao gồm cả traffic thấp và burst; timeout batching thường thể hiện rõ tác động khi traffic thấp.

## 21. Ví dụ cấu hình tổng hợp

Ví dụ dưới đây minh họa một Collector gateway nhận OTLP, áp dụng memory limiter và batch, sau đó dùng exporter queue, retry và gzip:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
    spike_limit_mib: 256

  batch:
    timeout: 5s
    send_batch_size: 1024
    send_batch_max_size: 2048

exporters:
  otlp/backend:
    endpoint: backend.example:4317
    compression: gzip
    timeout: 10s
    sending_queue:
      enabled: true
      num_consumers: 8
      queue_size: 4000
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      multiplier: 1.5
      max_interval: 30s
      max_elapsed_time: 300s

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
~~~

Các giá trị là điểm bắt đầu cho thử nghiệm, không phải cấu hình production phổ quát. Hãy kiểm tra component schema theo Collector distribution/version, tài nguyên container, giới hạn payload backend, throughput và yêu cầu latency. Nếu cần queue tồn tại qua restart, bổ sung storage extension và persistent volume theo thiết kế riêng.

## 22. Những lỗi thường gặp

| Biểu hiện | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Export request quá nhiều | Batch quá nhỏ hoặc timeout quá ngắn | Tăng batch có kiểm soát và đo latency |
| Telemetry xuất hiện trễ | Timeout batching lớn hoặc queue backlog | Giảm timeout hoặc tăng năng lực export |
| CPU tăng mạnh khi bật gzip | Nén tốn CPU hơn phần bandwidth tiết kiệm | Đo compression ratio; thử tắt hoặc dùng mức phù hợp |
| Queue đầy dù retry bật | Backend chậm lâu hơn retry budget/capacity | Tính lại queue và xử lý throughput downstream |
| Heap tăng khi backend down | SDK/Collector in-memory queue tăng | Giới hạn queue, dùng persistent storage phù hợp hoặc giảm telemetry |
| Collector restart làm mất backlog | Queue chỉ nằm trong RAM | Dùng persistent queue với volume bền vững |
| Backend nhận duplicate | Timeout sau khi backend đã nhận request | Hiểu at-least-once behavior và kiểm tra deduplication |
| Tăng consumers làm 429 tăng | Backend giới hạn concurrency/rate | Giảm consumers và tôn trọng rate limit |
| Batch vượt giới hạn backend | Chỉ đặt send_batch_size mà không đặt max/byte cap | Dùng send_batch_max_size và kiểm tra giới hạn payload |
| queue_size không tương ứng dung lượng dự kiến | Nhầm queue items với spans hoặc bytes | Xác minh queue sizer và đo kích thước request |
| Metrics/logs có độ trễ khác traces | Cơ chế reader/processor và chu kỳ export khác nhau | Điều chỉnh theo từng tín hiệu |
| Không thấy dữ liệu sau shutdown | SDK không flush hoặc grace period quá ngắn | Đặt shutdown timeout và lifecycle flush phù hợp |

## 23. Quy trình tối ưu chi phí

Khi chi phí ingest hoặc tài nguyên export tăng:

1. Xác định tín hiệu và service tạo phần lớn volume.
2. Đo số records, payload bytes và cardinality.
3. Loại attributes, events hoặc log fields không phục vụ câu hỏi vận hành.
4. Kiểm tra sampling và metric dimensions.
5. Đo batch size và timeout ở SDK/Collector.
6. Bật gzip nếu bandwidth hoặc ingest bytes là nút thắt và CPU còn dư.
7. Tính queue theo outage mục tiêu và tốc độ backlog.
8. Đặt retry budget để tránh giữ batch quá lâu.
9. Theo dõi queue drain khi backend phục hồi.
10. Kiểm tra dropped data, duplicate và latency sau mỗi thay đổi.

Không dùng queue lớn để che một backend thường xuyên thiếu năng lực. Không dùng gzip để giải quyết cardinality hoặc volume records quá cao. Tối ưu cần bắt đầu từ nguyên nhân tạo telemetry, sau đó mới điều chỉnh cách gom và truyền.

## 24. Nguyên tắc áp dụng cho Java/Spring Boot

BatchSpanProcessor và các processor/reader tương ứng của metrics, logs giúp ứng dụng gom telemetry trước khi gửi. Collector batch processor có thể gom thêm cho traffic từ nhiều upstream instances. Exporter sending queue tách pipeline khỏi tốc độ backend, còn retry giúp vượt qua lỗi tạm thời. Gzip giảm byte trên mạng nhưng tiêu tốn CPU.

Chọn batch size và timeout dựa trên yêu cầu latency và throughput; giới hạn queue theo tài nguyên; tính capacity theo tốc độ nhận, tốc độ gửi và thời gian outage; dùng backoff có jitter và retry budget. Theo dõi queue, retry, enqueue failures, compression ratio và dropped telemetry. Benchmark cả tải bình thường, burst và backend outage trước khi áp dụng cấu hình production.

## Tài liệu tham khảo

- [OpenTelemetry Collector — Resiliency](https://opentelemetry.io/docs/collector/resiliency/)
- [OpenTelemetry Collector — Batch Processor](https://github.com/open-telemetry/opentelemetry-collector/tree/main/processor/batchprocessor)
- [OpenTelemetry Collector Exporter Helper — Queues, retries and timeouts](https://github.com/open-telemetry/opentelemetry-collector/blob/main/exporter/exporterhelper/README.md)
- [OpenTelemetry Protocol — OTLP Specification](https://opentelemetry.io/docs/specs/otlp/)
- [OpenTelemetry Java — Configuration](https://opentelemetry.io/docs/languages/java/configuration/)
- [OpenTelemetry Java — Exporters](https://opentelemetry.io/docs/languages/java/exporters/)

## Kết luận

Batching giảm số request bằng cách gom telemetry; compression giảm byte truyền nhưng tiêu tốn CPU; queue hấp thụ chênh lệch tốc độ; retry giúp vượt qua lỗi tạm thời nhưng có thể tạo duplicate và kéo dài backlog. SDK queue, Collector batch processor và exporter sending queue có vai trò riêng, không thể thay thế lẫn nhau. Hãy chọn batch size, timeout, compression, queue capacity và retry budget dựa trên số đo thực tế. Theo dõi CPU, memory, network, queue và dropped data trong cả điều kiện bình thường lẫn backend outage để cân bằng chi phí với độ trễ và độ tin cậy.
