# Ứng xử khi backend chậm, không sẵn sàng hoặc vượt hạn mức

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích tác động của backend chậm, mất kết nối và rate limit đến đường export telemetry.
- Phân biệt lỗi tạm thời có thể retry với lỗi cấu hình hoặc dữ liệu cần sửa.
- Thiết kế exponential backoff, jitter, timeout và giới hạn thời gian retry.
- Cấu hình sending queue, retry và persistent storage trong OpenTelemetry Collector.
- Phân biệt hàng đợi ở SDK Java với hàng đợi export tại Collector.
- Tính dung lượng queue theo tốc độ nhận, tốc độ gửi và thời gian gián đoạn.
- Nhận biết backpressure, queue overflow, dropped data và nguy cơ duplicate.
- Theo dõi exporter, queue và receiver để phát hiện suy giảm trước khi mất dữ liệu.
- Kiểm thử hành vi của pipeline khi backend chậm, ngắt kết nối hoặc trả về 429.

## 1. Đường export có thể gặp những vấn đề gì?

Ứng dụng Java/Spring Boot tạo traces, metrics và logs rồi gửi qua OTLP đến OpenTelemetry Collector hoặc trực tiếp đến backend. Backend có thể phản hồi chậm, tạm thời không kết nối được, giới hạn tốc độ tiếp nhận hoặc từ chối dữ liệu do cấu hình và quyền truy cập.

Các tình huống này tác động khác nhau đến đường export:

| Tình huống | Biểu hiện | Rủi ro chính |
|---|---|---|
| Backend chậm | Request export kéo dài, timeout, queue tăng | Tăng độ trễ và tiêu thụ bộ nhớ |
| Backend tạm ngừng | Connection refused, unavailable hoặc gateway error | Dữ liệu chờ retry, queue có thể đầy |
| Rate limit | HTTP 429 hoặc lỗi quota tương ứng | Nếu retry quá nhanh sẽ làm quá tải nặng hơn |
| Backend quá tải | 502, 503, 504 hoặc RESOURCE_EXHAUSTED | Retry storm và backlog |
| Cấu hình sai | Endpoint, TLS, credential hoặc tenant sai | Retry không giải quyết được nguyên nhân |
| Payload không hợp lệ | Receiver từ chối dữ liệu | Dữ liệu có thể bị loại; cần sửa nguồn hoặc processor |

Độ tin cậy không chỉ phụ thuộc vào exporter. Dữ liệu có thể nằm trong queue của SDK, được nhận vào Collector, chờ trong sending queue, được retry hoặc bị từ chối ở từng chặng. Mỗi queue có giới hạn và vòng đời riêng.

~~~text
Java / Spring Boot
  SDK batch queue
       |
       | OTLP export
       v
Collector receiver
       |
       v
Processors / batch
       |
       v
Collector exporter queue
       |
       | retry / backoff
       v
Backend
~~~

Khi backend chậm, mục tiêu là giữ Collector hoạt động ổn định, hạn chế áp lực lên backend và bảo toàn telemetry trong giới hạn tài nguyên đã định. Không có queue hữu hạn nào có thể giữ dữ liệu vô hạn nếu tốc độ sinh dữ liệu liên tục lớn hơn tốc độ gửi đi.

## 2. Phân loại lỗi trước khi retry

Retry phù hợp với lỗi có khả năng tự hết sau một khoảng thời gian. Lỗi cấu hình, quyền truy cập hoặc payload thường cần sửa nguyên nhân thay vì gửi lại liên tục.

| Nhóm lỗi | Ví dụ | Cách xử lý thường dùng |
|---|---|---|
| Tạm thời | UNAVAILABLE, connection reset, HTTP 502/503/504 | Retry có backoff và giới hạn |
| Quá tải hoặc quota | HTTP 429, gRPC RESOURCE_EXHAUSTED | Giảm tốc độ, tôn trọng Retry-After nếu có, retry có backoff |
| Timeout | DEADLINE_EXCEEDED, request timeout | Retry có giới hạn; lưu ý kết quả nhận dữ liệu có thể không xác định |
| Xác thực/phân quyền | HTTP 401/403, credential hết hạn | Sửa credential hoặc quyền; không retry dồn dập |
| Cấu hình endpoint | DNS/host sai kéo dài, sai path hoặc port | Sửa endpoint, DNS hoặc cấu hình mạng |
| Payload không hợp lệ | Request sai schema hoặc dữ liệu không được hỗ trợ | Sửa instrumentation, SDK hoặc processor |
| Partial success | Receiver chấp nhận một phần và báo rejected count | Ghi nhận phần bị từ chối; không retry toàn bộ batch |

Việc phân loại retryable hay permanent còn phụ thuộc transport, exporter và phiên bản. Với OTLP, một số lỗi như HTTP 429/502/503/504 và gRPC UNAVAILABLE/DEADLINE_EXCEEDED/RESOURCE_EXHAUSTED thường được xem là có thể retry theo quy tắc giao thức. Hãy xác nhận hành vi của exporter đang sử dụng.

Không coi mọi HTTP 5xx hoặc mọi lỗi mạng là có thể phục hồi bằng retry vô hạn. Ví dụ, endpoint sai có thể liên tục trả lỗi; certificate hết hạn có thể tồn tại đến khi vận hành cập nhật; payload sai sẽ tiếp tục bị từ chối dù gửi lại bao nhiêu lần.

## 3. Exponential backoff và jitter

Nếu retry ngay sau mỗi lần thất bại, nhiều ứng dụng có thể cùng gửi lại đồng thời. Khi backend vừa phục hồi, các request dồn dập tạo thêm tải và khiến backend tiếp tục quá tải. Đây là retry storm.

Exponential backoff tăng dần thời gian chờ sau mỗi lần thất bại. Jitter thêm độ ngẫu nhiên để các client không cùng retry ở một thời điểm.

~~~text
Lần gửi đầu tiên
      |
      +---- thành công ----> tiếp tục
      |
      v
Thất bại tạm thời
      |
      v
Chờ ngắn + jitter
      |
      v
Retry
      |
      +---- thành công ----> tiếp tục
      |
      v
Thất bại tiếp
      |
      v
Chờ lâu hơn + jitter
      |
      v
Retry đến khi thành công hoặc hết retry budget
~~~

Một mô hình backoff cơ bản:

\[
t_n = \min(t_{\max}, t_0 \times m^n)
\]

Trong đó:

- t0 là khoảng chờ ban đầu.
- m là hệ số nhân lớn hơn 1.
- n là số lần retry đã thực hiện.
- tmax là khoảng chờ tối đa.

Jitter làm thay đổi thời gian chờ thực tế quanh giá trị backoff. Mục tiêu là phân tán tải retry, không phải tạo một lịch retry cố định giống nhau cho mọi instance.

### 3.1. Giới hạn retry

Retry cần giới hạn theo thời gian hoặc số lần thử. Nếu retry vô hạn, queue có thể giữ request cũ quá lâu, chiếm dung lượng và khiến dữ liệu mới không thể được tiếp nhận.

Các tham số thường gặp:

- initial_interval: khoảng chờ trước lần retry đầu.
- multiplier: hệ số tăng thời gian chờ.
- max_interval: giới hạn khoảng chờ giữa các lần retry.
- max_elapsed_time: tổng thời gian tối đa dành cho retry.

Exporter helper của Collector áp dụng backoff có jitter theo implementation; không phải phiên bản nào cũng cung cấp một trường cấu hình riêng cho jitter. Khi hết retry budget, dữ liệu có thể bị loại và exporter ghi nhận lỗi. Vì vậy, max_elapsed_time cần được chọn dựa trên thời gian outage mà hệ thống muốn hấp thụ và dung lượng queue thực tế.

### 3.2. Tôn trọng Retry-After

Một số backend hoặc proxy trả Retry-After khi áp dụng rate limit hoặc đang bảo trì. Đây là gợi ý thời gian client nên chờ trước khi thử lại.

Nếu exporter và transport hỗ trợ, hãy tôn trọng Retry-After thay vì tiếp tục gửi theo lịch nhanh hơn. Không phải mọi exporter đều xử lý header này giống nhau; cần kiểm tra tài liệu và log của phiên bản cụ thể.

## 4. Timeout và kết quả không xác định

Timeout giới hạn thời gian chờ một lần export. Nếu timeout quá ngắn, request bình thường có thể bị xem là thất bại và tạo retry không cần thiết. Nếu quá dài, worker bị giữ lâu, queue tăng và thời gian phục hồi kéo dài.

Timeout cần được đặt cùng với:

- Latency bình thường và latency cao điểm của backend.
- Thời gian mạng giữa Collector và backend.
- Batch size và kích thước payload.
- Số exporter consumers và mức concurrency.
- Retry budget và queue capacity.

Timeout có một đặc điểm quan trọng: client không luôn biết chắc backend đã xử lý request hay chưa. Có thể backend đã nhận và ghi dữ liệu, nhưng response bị mất trước khi đến client. Client thấy timeout rồi retry; backend có thể nhận cùng batch lần thứ hai.

Do đó, retry tăng khả năng giao nhận khi lỗi tạm thời nhưng có thể tạo duplicate. OTLP không bảo đảm exactly-once tổng quát cho mọi đường export.

## 5. Rate limit và cách giảm tốc độ gửi

Backend có thể giới hạn số request, byte hoặc telemetry items trong một khoảng thời gian. Khi vượt hạn mức, backend có thể trả HTTP 429 hoặc lỗi quota tương ứng ở gRPC.

Khi gặp rate limit:

1. Ghi nhận tỷ lệ 429 hoặc RESOURCE_EXHAUSTED.
2. Kiểm tra Retry-After nếu có.
3. Giảm tốc độ retry bằng backoff và jitter.
4. Kiểm tra số exporter consumers và tốc độ batch.
5. Xác định quota áp dụng theo tenant, token, project hay endpoint.
6. Giảm lượng telemetry nếu đang gửi vượt nhu cầu.
7. Phối hợp tăng quota hoặc năng lực backend khi tải thực sự cần thiết.

Tăng số consumers hoặc tăng batch concurrency trong lúc backend đang rate limit có thể làm tình trạng nặng hơn. Tăng throughput chỉ phù hợp khi backend còn khả năng tiếp nhận và nút thắt nằm ở phía Collector.

Không dùng filter hoặc sampling để che một lỗi quota mà không đánh giá yêu cầu quan sát. Có thể giảm telemetry ít giá trị, chuẩn hóa attributes, giảm cardinality hoặc điều chỉnh trace sampling; cần bảo đảm các tín hiệu phục vụ cảnh báo và điều tra vẫn được giữ.

## 6. Hàng đợi ở Java SDK và Collector

Đường export thường có ít nhất hai nơi giữ dữ liệu:

| Vị trí | Mục đích | Khi đầy hoặc hết khả năng giữ |
|---|---|---|
| SDK batch queue trong JVM | Tách việc tạo span/log khỏi export | Dữ liệu mới có thể bị drop theo chính sách processor |
| Collector sending queue | Tách receiver/pipeline khỏi tốc độ backend | Dữ liệu có thể bị từ chối hoặc mất khi queue đầy, tùy component và cấu hình |

### 6.1. Batch queue ở Java

Java SDK dùng BatchSpanProcessor để gom spans và gửi theo batch. Queue giúp thread nghiệp vụ không phải export từng span đồng bộ.

Ví dụ cấu hình qua environment variables cho Java agent:

~~~bash
OTEL_BSP_SCHEDULE_DELAY=5000
OTEL_BSP_MAX_QUEUE_SIZE=2048
OTEL_BSP_MAX_EXPORT_BATCH_SIZE=512
OTEL_BSP_EXPORT_TIMEOUT=30000
~~~

Các giá trị trên dùng đơn vị millisecond cho thời gian. Tên và khả năng cấu hình cần được kiểm tra theo phiên bản Java agent/SDK. BatchSpanProcessor chỉ quản lý spans; metrics và logs có cơ chế reader/processor riêng.

Queue trong JVM thường là bộ nhớ tiến trình. Khi JVM bị kill hoặc container bị thay thế, dữ liệu chưa export có thể mất. Tăng queue chỉ kéo dài thời gian chịu được outage và tiêu thụ thêm heap; nó không tạo lưu trữ bền vững.

### 6.2. Sending queue ở Collector

Collector exporter helper có thể dùng sending queue để giữ request chờ gửi đến backend. Worker trong queue thực hiện export và retry theo cấu hình.

Ví dụ:

~~~yaml
extensions:
  file_storage:
    directory: /var/lib/otelcol/storage

processors:
  batch:
    timeout: 5s
    send_batch_size: 1024

exporters:
  otlp/backend:
    endpoint: backend.example:4317
    timeout: 10s
    sending_queue:
      enabled: true
      num_consumers: 10
      queue_size: 5000
      storage: file_storage
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      multiplier: 1.5
      max_interval: 30s
      max_elapsed_time: 300s

service:
  extensions: [file_storage]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/backend]
~~~

Đây là cấu hình khung; cần xác nhận exporter và phiên bản Collector hỗ trợ các trường queue/storage tương ứng. Extension file_storage phải được bật trong service.extensions, thư mục phải tồn tại hoặc được phép tạo và tiến trình Collector phải có quyền đọc/ghi.

Queue được cấu hình theo exporter. Nếu một pipeline gửi đến nhiều exporter, mỗi exporter có thể có queue và trạng thái retry riêng. Không giả định một queue bảo vệ đồng thời tất cả các đích.

### 6.3. In-memory và persistent queue

In-memory queue lưu request trong RAM. Nó hấp thụ đỉnh tải ngắn nhưng mất dữ liệu đang chờ khi tiến trình bị dừng đột ngột hoặc node mất điện.

Persistent queue dùng storage extension như file_storage để lưu trạng thái queue trên đĩa. Nó tăng khả năng phục hồi qua restart, nhưng cần quản lý:

- Volume bền vững và dung lượng đĩa.
- Quyền truy cập của tiến trình Collector.
- Disk I/O và độ trễ ghi.
- Chính sách backup, mã hóa và retention.
- Hành vi khi storage đầy hoặc bị lỗi.

Persistent queue không bảo đảm exactly-once. Nếu backend đã nhận batch nhưng Collector chưa ghi nhận response trước khi restart, batch có thể được gửi lại khi phục hồi.

## 7. Backpressure khi downstream không theo kịp

Backpressure là cách hệ thống báo cho upstream giảm tốc độ hoặc tạm ngừng gửi khi downstream không thể xử lý thêm dữ liệu.

Trong pipeline telemetry, backpressure có thể xuất hiện khi:

- Memory limiter từ chối dữ liệu vì Collector gần chạm giới hạn bộ nhớ.
- Exporter queue đầy và không thể nhận thêm request.
- Receiver không thể xử lý thêm request trong điều kiện tài nguyên hiện tại.
- Backend trả lỗi quá tải và retry khiến backlog tăng.

Nếu receiver có thể trả lỗi về client, SDK/exporter phía ứng dụng có thể retry và giữ dữ liệu trong queue của nó. Cơ chế cụ thể phụ thuộc receiver, transport và pipeline; không phải mọi đường gửi đều truyền backpressure giống nhau.

~~~text
Ứng dụng gửi 100 batch/phút
          |
          v
Collector chỉ gửi được 60 batch/phút
          |
          v
Backlog tăng 40 batch/phút
          |
          +---- queue còn chỗ: tiếp tục tích lũy
          |
          +---- queue đầy: từ chối / drop theo cấu hình
~~~

Backpressure có thể chuyển áp lực ngược về ứng dụng, nhưng không loại bỏ giới hạn tài nguyên. Nếu ứng dụng tiếp tục tạo telemetry nhanh hơn khả năng toàn pipeline xử lý trong thời gian dài, queue cuối cùng sẽ đầy.

## 8. Ước tính dung lượng queue

Queue cần được tính theo tốc độ nhận, tốc độ gửi và thời gian outage mà hệ thống muốn hấp thụ.

Nếu:

- Rin là tốc độ telemetry đến queue.
- Rout là tốc độ telemetry được gửi đi.
- T là thời gian backend chậm hoặc ngừng.

Khi Rin lớn hơn Rout, backlog tăng gần đúng:

\[
B = (R_{in} - R_{out}) \times T
\]

Ví dụ, Collector nhận trung bình 800 batch/phút nhưng chỉ export được 500 batch/phút trong 20 phút:

\[
B = (800 - 500) \times 20 = 6000\ \text{batch}
\]

Queue cần chứa ít nhất phần backlog này cộng thêm khoảng dự phòng. Nếu queue đếm theo request/batch, không được nhầm 6.000 batch với 6.000 span. Một batch có thể chứa số span khác nhau và kích thước byte khác nhau.

Khi backend ngừng hoàn toàn, Rout xấp xỉ 0:

\[
B \approx R_{in} \times T
\]

Nếu backend phục hồi nhưng chỉ gửi được đúng bằng tốc độ đến, backlog không giảm. Muốn queue xả hết, Rout phải lớn hơn Rin trong một khoảng thời gian.

### 8.1. Ước tính thời gian queue đầy

Nếu queue có capacity C và đang chứa B0, tốc độ backlog tăng dương là Rin - Rout, thời gian gần đúng đến khi đầy:

\[
T_{full} = \frac{C - B_0}{R_{in} - R_{out}}
\]

Đây là ước tính khi tốc độ tương đối ổn định. Trong thực tế, kích thước batch, burst, retry, số consumers và quota có thể làm tốc độ thay đổi.

### 8.2. Queue theo request, item hoặc byte

Queue có thể được cấu hình theo số request, số telemetry items hoặc byte tùy exporter helper và phiên bản. Cần biết rõ đơn vị đang dùng:

- Queue theo request dễ cấu hình nhưng mỗi request có thể có kích thước rất khác nhau.
- Queue theo item gần hơn với số span/datapoint/log record nhưng chưa phản ánh chính xác kích thước payload.
- Queue theo byte giúp kiểm soát bộ nhớ hoặc dung lượng storage theo kích thước dữ liệu, nếu component hỗ trợ.

Không chọn queue_size chỉ dựa trên một con số mẫu. Đo kích thước batch và throughput trong điều kiện gần production.

## 9. Batch size, số consumers và throughput

Batch processor gom telemetry trước exporter. Batch lớn có thể giảm overhead mạng và tăng hiệu quả, nhưng cũng làm tăng bộ nhớ mỗi request, thời gian chờ và kích thước retry khi lỗi.

Số consumers điều khiển số worker lấy request từ queue để gửi. Tăng consumers có thể cải thiện throughput khi backend và mạng còn dư năng lực. Nếu backend đang rate limit, tăng consumers có thể làm tăng số request đồng thời và khiến 429 xuất hiện nhiều hơn.

Khi điều chỉnh:

1. Đo throughput hiện tại và latency export.
2. Kiểm tra backend đang giới hạn theo request rate, byte rate hay concurrency.
3. Điều chỉnh batch size trong giới hạn payload của backend.
4. Thay đổi số consumers từng bước.
5. Theo dõi queue utilization, retry và dropped data.
6. Giữ đủ CPU, memory và network capacity cho Collector.

Không tăng đồng thời batch size, queue capacity và consumers mà không đo tác động. Nhiều thay đổi cùng lúc khiến khó xác định nguyên nhân khi pipeline mất ổn định.

## 10. Partial success không phải lỗi retry toàn batch

OTLP receiver có thể trả partial success: request được xử lý một phần và response cho biết số spans, datapoints hoặc log records bị từ chối.

Partial success là response hợp lệ, khác với lỗi transport hoặc lỗi tạm thời của toàn request. Client không nên retry toàn bộ batch chỉ vì rejected count lớn hơn 0, vì phần đã được chấp nhận có thể bị gửi trùng.

Nếu receiver từ chối một phần dữ liệu:

- Ghi nhận rejected count theo tín hiệu.
- Kiểm tra error message và log của receiver.
- Tìm nguyên nhân như quota, dữ liệu không hợp lệ hoặc giới hạn kích thước.
- Sửa nguyên nhân ở nguồn hoặc cấu hình.
- Không giả định response chỉ ra ID của từng item bị từ chối.

Không nhầm partial success với HTTP 429 hoặc gRPC RESOURCE_EXHAUSTED. Rate limit thường yêu cầu giảm tốc độ và retry theo chính sách; partial success cho biết một phần request đã được xử lý.

## 11. Khi nào nên giảm telemetry?

Nếu backend thường xuyên chậm hoặc vượt hạn mức, tăng queue chỉ trì hoãn thời điểm queue đầy. Cần xem lại lượng telemetry đang tạo và mức giá trị của từng tín hiệu.

Các hướng giảm tải:

- Giảm trace sampling khi yêu cầu nghiệp vụ cho phép.
- Giữ trace lỗi hoặc latency cao bằng tail sampling nếu kiến trúc đáp ứng điều kiện.
- Loại span nhiễu có chủ đích như health check thành công tần suất cao.
- Giảm attributes cardinality cao.
- Tránh log lặp trong vòng lặp hoặc retry.
- Điều chỉnh metric dimensions và tránh ID động.
- Giảm batch hoặc export frequency nếu backend bị giới hạn theo request rate.
- Tách backend hoặc tenant nếu một nhóm dữ liệu gây ảnh hưởng các nhóm khác.

Khi giảm telemetry, xác định dữ liệu nào bị mất và ảnh hưởng đến dashboard, alert, SLO và điều tra sự cố. Không giảm sampling của mọi trace nếu cần giữ đầy đủ một nhóm thao tác quan trọng.

## 12. Theo dõi exporter và queue

Để phát hiện backend chậm trước khi queue đầy, cần theo dõi các nhóm chỉ số sau:

| Nhóm | Điều cần quan sát |
|---|---|
| Export attempts | Số request export và tốc độ gửi |
| Export failures | Lỗi theo transport, status và exporter |
| Retry | Số lần retry, thời gian retry và lỗi kéo dài |
| Queue | Queue size, capacity và utilization |
| Enqueue | Số lần enqueue thất bại hoặc dữ liệu bị từ chối |
| Latency | Thời gian export và thời gian chờ queue |
| Backend | 429, 5xx, RESOURCE_EXHAUSTED, quota và service latency |
| Tài nguyên Collector | Memory, CPU, disk I/O và file descriptor |

Tên metric nội bộ của Collector thay đổi theo phiên bản và distribution. Hãy bật telemetry nội bộ và kiểm tra tên thực tế của exporter helper, queue và receiver trước khi viết dashboard. Không hard-code tên metric từ một phiên bản khác mà chưa xác minh.

Các cảnh báo hữu ích:

- Queue utilization vượt ngưỡng trong nhiều phút.
- Queue tăng liên tục dù exporter vẫn gửi.
- Enqueue failures khác 0.
- Export failures hoặc retry rate vượt baseline.
- HTTP 429/RESOURCE_EXHAUSTED tăng đột biến.
- Không có export success trong một khoảng thời gian trong khi receiver vẫn nhận dữ liệu.
- Persistent storage gần đầy.
- Collector memory tiến gần limit.

Kết hợp cảnh báo với thời gian kéo dài và xu hướng backlog. Một vài lỗi retry ngắn không nhất thiết cần paging; queue tăng liên tục và không có khả năng xả mới là dấu hiệu rủi ro dữ liệu rõ hơn.

## 13. Shutdown và phục hồi

Khi ứng dụng hoặc Collector dừng, telemetry có thể còn trong SDK queue, batch processor hoặc Collector sending queue.

Với Java/Spring Boot:

- Cho SDK đủ thời gian flush khi shutdown.
- Gọi shutdown/close đúng lifecycle nếu ứng dụng tự quản lý SDK.
- Đặt termination grace period phù hợp với thời gian export.
- Tránh kill tiến trình đột ngột trong quy trình deploy bình thường.
- Kiểm tra log export trong giai đoạn shutdown.

Với Collector:

- Dùng persistent queue nếu cần giữ request qua restart.
- Dùng volume bền vững cho file_storage.
- Cấp đủ thời gian để queue/storage hoàn tất thao tác shutdown.
- Kiểm tra quyền và dung lượng đĩa.
- Thử phục hồi queue trong staging trước khi dùng production.

Flush thành công chỉ xác nhận SDK đã hoàn tất bước export theo hợp đồng của nó. Nó không chứng minh backend đã lưu bền vững toàn bộ dữ liệu. Persistent queue tăng khả năng phục hồi nhưng vẫn có thể tạo duplicate khi trạng thái response không xác định.

## 14. Quy trình xử lý backend chậm hoặc không sẵn sàng

Khi exporter bắt đầu timeout hoặc queue tăng, thực hiện theo thứ tự:

1. Xác định backend chậm, mất kết nối hay đang rate limit.
2. Phân loại lỗi retryable và permanent theo transport/exporter.
3. Kiểm tra endpoint, DNS, TLS, credential và quota.
4. Xem latency, status code và Retry-After nếu có.
5. Kiểm tra queue size, capacity, consumers và tốc độ backlog tăng.
6. Xác nhận retry có backoff, jitter và giới hạn thời gian.
7. Nếu queue gần đầy, đánh giá giảm telemetry hoặc điều chỉnh capacity an toàn.
8. Không tăng concurrency khi backend đang rate limit.
9. Kiểm tra receiver có trả backpressure hoặc refused data về upstream không.
10. Khi backend phục hồi, xác nhận tốc độ drain lớn hơn tốc độ nhận để backlog giảm.
11. Kiểm tra duplicate hoặc dropped telemetry sau outage.
12. Ghi nhận thời gian phục hồi và điều chỉnh retry budget/queue dựa trên số liệu thực tế.

## 15. Kiểm thử độ tin cậy bằng fault injection

Không nên chỉ kiểm tra đường export trong điều kiện backend luôn khỏe. Hãy thử các tình huống lỗi có kiểm soát trong môi trường staging:

| Thử nghiệm | Cách tạo tình huống | Kết quả cần quan sát |
|---|---|---|
| Backend chậm | Thêm latency hoặc giới hạn throughput | Export latency và queue tăng có kiểm soát |
| Backend unavailable | Tạm dừng receiver hoặc chặn kết nối | Retry theo backoff, Collector không restart vô ích |
| Rate limit | Cấu hình backend/proxy trả 429 | Client giảm tốc độ và tôn trọng Retry-After nếu hỗ trợ |
| Gateway error | Cho proxy trả 502/503/504 | Retry có giới hạn và queue không vượt capacity |
| Credential sai | Dùng credential hết hạn trong môi trường test | Phát hiện lỗi permanent, không retry storm |
| Queue đầy | Giảm capacity hoặc giữ backend ngừng đủ lâu | Enqueue failure/refused data được quan sát |
| Collector restart | Restart khi có dữ liệu chờ trong persistent queue | Queue được phục hồi theo khả năng storage |
| Response bị mất | Ngắt kết nối sau khi backend có thể đã nhận request | Xác định nguy cơ duplicate khi retry |

Kiểm thử cần xác minh cả dữ liệu được giữ và dữ liệu bị mất. Đếm số request gửi thành công không đủ; hãy so sánh canary hoặc fixture ở nguồn với số liệu có thể truy vấn ở backend.

## 16. Các lỗi thường gặp

| Biểu hiện | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Queue tăng không giảm | Backend throughput thấp hơn tốc độ telemetry đến | Tăng năng lực backend hoặc giảm lượng telemetry có chủ đích |
| Retry storm sau backend recovery | Backoff thiếu jitter hoặc nhiều client retry cùng lúc | Bật jitter và giới hạn retry |
| Queue đầy dù retry bật | Outage kéo dài hoặc capacity quá thấp | Tính lại queue theo thời gian outage và throughput |
| Dữ liệu mất khi Collector restart | Chỉ dùng in-memory queue | Cân nhắc persistent queue và volume bền vững |
| Dữ liệu trùng sau timeout | Backend đã nhận request nhưng response bị mất | Hiểu giới hạn at-least-once và kiểm tra khả năng deduplicate của backend |
| 429 tăng khi tăng consumers | Backend giới hạn concurrency hoặc request rate | Giảm concurrency, tôn trọng Retry-After và kiểm tra quota |
| Credential sai tạo nhiều retry | Lỗi permanent bị coi như lỗi tạm thời ở một tầng | Sửa credential và kiểm tra phân loại lỗi exporter |
| SDK drop spans khi Collector down | Batch queue JVM đầy hoặc export không phục hồi kịp | Điều chỉnh queue/timeouts trong giới hạn heap và theo dõi drop |
| Flush khi shutdown không hoàn tất | Grace period ngắn hoặc backend quá chậm | Điều chỉnh shutdown timeout và queue strategy |
| Export success nhưng backend thiếu dữ liệu | Partial success hoặc chặng downstream khác bị lỗi | Kiểm tra rejected count và từng chặng pipeline |

## 17. Nguyên tắc thiết kế đường export tin cậy

Một cấu hình tin cậy cần kết hợp nhiều lớp:

- Timeout đủ dài cho latency bình thường nhưng có giới hạn.
- Retry chỉ cho lỗi có thể phục hồi.
- Exponential backoff và jitter để tránh retry storm.
- Tôn trọng Retry-After khi transport và exporter hỗ trợ.
- Queue có capacity được tính theo burst và thời gian outage mục tiêu.
- Persistent queue khi cần giữ request qua restart và chấp nhận chi phí storage.
- Backpressure để upstream biết downstream đang quá tải khi cơ chế cho phép.
- Sampling, filter và cardinality control để giảm telemetry ít giá trị.
- Monitoring cho exporter failures, queue, enqueue failures và backend status.
- Canary và fault injection để kiểm tra đường đi thực tế.

Không đặt kỳ vọng exactly-once lên OTLP. Retry có thể gây duplicate khi response bị mất; queue hữu hạn có thể đầy; persistent storage có thể gặp lỗi; backend có thể chấp nhận request nhưng chưa lưu bền vững. Hãy xác định rõ giới hạn mất dữ liệu và duplicate mà hệ thống có thể chấp nhận.

## Tài liệu tham khảo

- [OpenTelemetry Protocol — OTLP specification](https://opentelemetry.io/docs/specs/otlp/)
- [OpenTelemetry Collector — Resiliency](https://opentelemetry.io/docs/collector/resiliency/)
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry Collector Exporter Helper — Queuing, retries and timeouts](https://github.com/open-telemetry/opentelemetry-collector/blob/main/exporter/exporterhelper/README.md)
- [OpenTelemetry Collector Contrib — File Storage Extension](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/extension/storage/filestorage)
- [OpenTelemetry Java — Configuration](https://opentelemetry.io/docs/languages/java/configuration/)
- [OpenTelemetry Java — Exporters](https://opentelemetry.io/docs/languages/java/exporters/)

## Kết luận

Khi backend chậm, mất kết nối hoặc vượt hạn mức, đường export cần phân loại lỗi, retry có backoff và jitter, dùng timeout hợp lý và giữ dữ liệu trong queue có giới hạn. Queue ở Java SDK bảo vệ giai đoạn tạo telemetry; sending queue ở Collector tách pipeline khỏi tốc độ backend; persistent storage tăng khả năng phục hồi qua restart nhưng không bảo đảm exactly-once. Tính capacity theo tốc độ đến, tốc độ gửi và thời gian outage; theo dõi queue, retry, enqueue failure và backend status. Khi backend rate limit, giảm tốc độ thay vì tăng concurrency; khi backend phục hồi, xác nhận queue thực sự được xả và kiểm tra nguy cơ mất hoặc lặp dữ liệu.
