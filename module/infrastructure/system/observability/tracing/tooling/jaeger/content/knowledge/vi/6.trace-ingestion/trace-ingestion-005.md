# Thiết lập timeout, nén, kích thước lô và giới hạn yêu cầu

## Mục tiêu

Jaeger v2 nhận trace qua OTLP receiver của OpenTelemetry Collector, xử lý span trong traces pipeline rồi ghi vào storage backend. Khi lưu lượng tăng, các request có thể lớn, exporter có thể hết thời gian chờ, receiver có thể từ chối payload vượt giới hạn và hàng đợi có thể đầy trước khi storage ghi kịp. Cấu hình timeout, nén, batching và request limits giúp kiểm soát những tình huống này.

Các tham số trên nằm ở nhiều lớp khác nhau:

- **OpenTelemetry SDK:** giữ span trong queue, gom span thành batch và đặt thời gian tối đa cho một lần export.
- **OTLP receiver của Jaeger:** giới hạn kích thước message/request và quản lý kết nối gRPC hoặc HTTP.
- **Collector processors:** giới hạn bộ nhớ và gom batch nếu pipeline sử dụng batch processor.
- **Jaeger storage exporter:** có thể dùng queue và batching theo byte trước khi ghi vào storage.
- **Storage backend:** có giới hạn kích thước bulk request, thời gian ghi và năng lực xử lý riêng.

Không có một giá trị `timeout` hay `batch_size` duy nhất điều khiển toàn bộ đường đi. Hãy xác định lớp nào đang tạo giới hạn trước khi thay đổi cấu hình.

Sau bài học, bạn có thể:

- Phân biệt timeout của SDK exporter, BatchSpanProcessor, gRPC keepalive và thời gian flush batch.
- Bật gzip và hiểu ảnh hưởng của nén tới băng thông, CPU và giới hạn payload.
- Cấu hình giới hạn message OTLP/gRPC và request body OTLP/HTTP.
- Chọn kích thước queue/batch phù hợp với lưu lượng và storage.
- Hiểu backpressure, retry và khác biệt giữa xác nhận enqueue với xác nhận ghi bền vững.
- Điều tra lỗi request quá lớn, timeout, queue đầy và span bị loại bỏ.

## Đường đi của một batch trace

```mermaid
flowchart LR
    A[Ứng dụng tạo span] --> B[SDK queue]
    B --> C[SDK BatchSpanProcessor]
    C -->|OTLP gRPC hoặc HTTP| D[Jaeger OTLP receiver]
    D --> E[Memory limiter / processors]
    E --> F[Jaeger storage exporter queue]
    F --> G[Storage backend]
```

Một span thường được đưa vào queue của SDK trước khi export. BatchSpanProcessor gom nhiều span thành một export request. Request được gửi qua OTLP tới receiver. Sau khi decode, dữ liệu đi qua processors rồi tới exporter ghi storage. Nếu exporter có queue, nó có thể nhận request trước khi storage hoàn tất thao tác ghi. Vì vậy, cần phân biệt:

- **Batch của SDK:** số span gửi trong một OTLP export request.
- **Batch processor của Collector:** gom các span nhận được thành batch mới ở phía Collector.
- **Batch của Jaeger storage exporter:** gộp các request theo kích thước byte trước khi ghi storage.
- **Queue:** số lượng hoặc tổng kích thước dữ liệu có thể chờ xử lý tại một điểm.

Các batch ở những lớp này có thể được cấu hình độc lập. Một batch lớn ở SDK có thể bị chia thành nhiều request nhỏ hơn ở Collector; nhiều request nhỏ có thể được gộp lại ở storage exporter. Hãy theo dõi kích thước thực tế ở từng lớp thay vì chỉ so sánh số lượng span.

## Timeout: hiểu đúng từng loại

### Timeout của OTLP exporter

OTLP exporter ở ứng dụng có giới hạn thời gian cho một lần export batch. Theo đặc tả OpenTelemetry, `OTEL_EXPORTER_OTLP_TIMEOUT` có mặc định 10 giây; đây là tổng thời gian dành cho batch export, bao gồm các lần request và khoảng chờ retry. Có thể đặt riêng cho traces bằng `OTEL_EXPORTER_OTLP_TRACES_TIMEOUT`.

Ví dụ:

```bash
export OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger:4318
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_TIMEOUT=10000
```

Giá trị thời gian trong biến môi trường này tính bằng milliseconds. Nếu dùng SDK có cấu hình riêng trong code, hãy kiểm tra cách SDK ưu tiên giá trị code và environment variables.

### Timeout của BatchSpanProcessor

BatchSpanProcessor có deadline riêng cho lần export và khoảng thời gian chờ trước khi gửi batch. Theo các biến môi trường chuẩn của OpenTelemetry:

| Biến | Mặc định theo đặc tả | Ý nghĩa |
|---|---:|---|
| `OTEL_BSP_SCHEDULE_DELAY` | 5.000 ms | Khoảng chờ trước khi phát batch kế tiếp |
| `OTEL_BSP_EXPORT_TIMEOUT` | 30.000 ms | Thời gian tối đa dành cho thao tác export của processor |
| `OTEL_BSP_MAX_QUEUE_SIZE` | 2.048 span | Số span tối đa chờ trong queue của processor |
| `OTEL_BSP_MAX_EXPORT_BATCH_SIZE` | 512 span | Số span tối đa trong một batch export |

Các giá trị trên là mặc định theo đặc tả; từng SDK có thể có khác biệt hoặc cách cấu hình bổ sung. `OTEL_BSP_MAX_EXPORT_BATCH_SIZE` phải nhỏ hơn hoặc bằng `OTEL_BSP_MAX_QUEUE_SIZE`. Nếu queue đầy, SDK có thể loại bỏ span mới thay vì chờ vô hạn; hãy theo dõi dropped spans và log exporter.

Ví dụ tăng queue và giữ batch ở mức vừa phải:

```bash
export OTEL_BSP_SCHEDULE_DELAY=2000
export OTEL_BSP_EXPORT_TIMEOUT=30000
export OTEL_BSP_MAX_QUEUE_SIZE=4096
export OTEL_BSP_MAX_EXPORT_BATCH_SIZE=512
```

Tăng queue giúp hấp thụ một đợt tăng lưu lượng ngắn, nhưng không giải quyết tình trạng storage chậm kéo dài. Queue lớn hơn cũng làm tăng bộ nhớ có thể giữ span chưa gửi.

### Keepalive của gRPC không phải timeout xử lý request

OTLP/gRPC receiver có cấu hình keepalive server parameters như `time`, `timeout`, `max_connection_idle`, `max_connection_age` và `max_connection_age_grace`. Các giá trị này điều khiển vòng đời kết nối và việc kiểm tra client còn hoạt động. Chúng không đặt deadline cho thao tác ghi một batch trace vào storage.

Ví dụ:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        keepalive:
          server_parameters:
            max_connection_idle: 5m
            max_connection_age: 30m
            max_connection_age_grace: 5s
            time: 2h
            timeout: 20s
```

Chỉ điều chỉnh keepalive khi có yêu cầu từ load balancer, proxy hoặc chính sách kết nối. Giá trị không tương thích giữa client và server có thể làm kết nối bị đóng thường xuyên hoặc bị từ chối ping quá dày. Trước khi tăng timeout, hãy kiểm tra client deadline, network idle timeout và log gRPC.

### Timeout khi flush batch

`timeout` của Collector batch processor và `flush_timeout` của Jaeger storage exporter batch có ý nghĩa khác: chúng quyết định chờ bao lâu để gom thêm dữ liệu trước khi gửi batch đi. Đây là độ trễ gom batch, không phải thời gian tối đa storage được phép ghi.

Nếu `flush_timeout` quá dài, lưu lượng thấp có thể chờ lâu mới được ghi. Nếu quá ngắn, batch nhỏ xuất hiện thường xuyên và tăng overhead. Hãy chọn khoảng thời gian dựa trên độ trễ chấp nhận được và kích thước batch thực tế.

## Nén OTLP

Nén giảm số byte truyền qua mạng, đặc biệt khi trace có nhiều attributes lặp lại hoặc payload lớn. Nén cũng tiêu tốn CPU ở cả phía client và receiver, nên không phải lúc nào cũng làm giảm tổng thời gian export.

Đặc tả OTLP exporter chuẩn hóa `gzip` là phương thức nén được hỗ trợ. Có thể bật gzip ở SDK bằng:

```bash
export OTEL_EXPORTER_OTLP_COMPRESSION=gzip
```

Hoặc chỉ bật cho traces:

```bash
export OTEL_EXPORTER_OTLP_TRACES_COMPRESSION=gzip
```

Khi dùng OTLP/HTTP, exporter gửi `Content-Encoding: gzip`; receiver giải nén payload trước khi chuyển dữ liệu vào pipeline. Với OTLP/gRPC, compression được thương lượng qua cơ chế của gRPC. Đảm bảo SDK và receiver cùng hỗ trợ phương thức đã chọn; gzip là lựa chọn tương thích rộng.

Nén không thay thế giới hạn kích thước request. HTTP receiver có thể áp giới hạn cho cả số byte nhận được và kích thước sau giải nén. Điều này ngăn một payload nén rất nhỏ nhưng giải nén thành dữ liệu quá lớn chiếm bộ nhớ. Đừng tăng giới hạn body chỉ vì bật gzip mà chưa đo kích thước sau giải nén.

Để đánh giá lợi ích, so sánh cùng một tập trace khi bật và tắt gzip. Ghi lại byte truyền, CPU của ứng dụng, CPU receiver, thời gian export và tỷ lệ lỗi. Nếu mạng là nút thắt, gzip thường có lợi; nếu CPU đã bão hòa và mạng còn dư, nén có thể làm throughput giảm.

## Giới hạn kích thước request ở OTLP receiver

### OTLP/gRPC

OTLP/gRPC gửi một Export request trong một gRPC message. Receiver có thể giới hạn kích thước tối đa bằng `max_recv_msg_size_mib`. Ví dụ đặt giới hạn 16 MiB:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        max_recv_msg_size_mib: 16
```

Giới hạn này áp dụng cho message mà gRPC server chấp nhận. Nếu batch từ SDK vượt quá giới hạn, receiver từ chối request; phía client có thể thấy lỗi kiểu `RESOURCE_EXHAUSTED` hoặc thông báo message quá lớn. Tăng giá trị cần đi kèm giới hạn bộ nhớ và đánh giá số request đồng thời.

### OTLP/HTTP

OTLP/HTTP receiver có thể giới hạn body của một request bằng `max_request_body_size`, đơn vị byte. Ví dụ đặt 20 MiB:

```yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 0.0.0.0:4318
        max_request_body_size: 20971520
```

Trong cấu hình OpenTelemetry Collector hiện hành, giá trị mặc định của trường này là 20 MiB. Receiver áp giới hạn lên bytes nhận được và cả body sau giải nén đối với request có compression. Khi request vượt giới hạn, client có thể nhận HTTP `413 Payload Too Large`.

Các giới hạn và mặc định chính xác phụ thuộc phiên bản OTLP receiver được đóng gói trong Jaeger binary. Hãy kiểm tra schema/tài liệu của đúng phiên bản Jaeger đang chạy trước khi áp dụng các trường mới hơn.

### Kích thước batch ở client và giới hạn receiver phải khớp

Một batch gồm 512 span có thể nhỏ hoặc lớn tùy số lượng attributes, events, links và độ dài giá trị. Do đó, không thể suy ra kích thước request chỉ từ số span. Khi SDK gửi batch lớn hơn giới hạn receiver, tăng `max_recv_msg_size_mib` hoặc `max_request_body_size` có thể khắc phục lỗi, nhưng hãy cân nhắc giảm batch client nếu payload lớn không cần thiết.

Không đặt receiver limit quá cao chỉ để mọi request đều được chấp nhận. Một số client gửi request lớn đồng thời có thể làm tăng mạnh memory footprint. Ước lượng bộ nhớ cần dựa trên số request đồng thời, kích thước sau giải nén, bản sao dữ liệu trong processors và queue ở exporter.

## Kích thước lô và queue trong Collector

### Batch processor chuẩn

Batch processor của OpenTelemetry Collector gom các span nhận được thành batch trước khi chuyển sang exporter. Ví dụ:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  batch:
    timeout: 1s
    send_batch_size: 512
    send_batch_max_size: 1024
```

`send_batch_size` là ngưỡng kích hoạt việc gửi batch; nó không phải giới hạn cứng. `send_batch_max_size` mới đặt số span tối đa trong batch. `timeout` buộc flush khi không đủ span để đạt ngưỡng. Đặt memory limiter trước batch processor để kiểm soát áp lực bộ nhớ sớm trong pipeline.

Batch processor hữu ích khi muốn gom các span từ nhiều request trước khi ghi. Tuy nhiên, nó có tác động tới ngữ nghĩa xác nhận ghi dữ liệu. Trong direct OTLP ingest cần bảo đảm lỗi storage được trả lại client sau khi ghi thất bại, không ghép batch processor với cấu hình Jaeger storage exporter `queue.wait_for_result: true`. Với chế độ chờ kết quả ghi của Jaeger exporter, dùng batching tích hợp trong exporter queue theo hướng dẫn bên dưới.

### Queue và batch của Jaeger storage exporter

`jaeger_storage_exporter` có thể dùng queue để làm phẳng biến động lưu lượng và gom request trước khi ghi storage. Queue hỗ trợ đo kích thước theo số item hoặc byte. Với trace payload, đo theo byte giúp giới hạn gần với dung lượng thực cần xử lý.

Ví dụ cấu hình queue có chờ kết quả ghi và batch theo byte:

```yaml
exporters:
  jaeger_storage_exporter:
    trace_storage: primary
    queue:
      wait_for_result: true
      sizer: bytes
      num_consumers: 4
      queue_size: 104857600
      batch:
        sizer: bytes
        flush_timeout: 200ms
        min_size: 1048576
        max_size: 4194304
```

Trong ví dụ:

- `wait_for_result: true` giữ request chờ kết quả xử lý ghi thay vì xác nhận ngay khi enqueue.
- `sizer: bytes` khiến queue được định cỡ theo byte.
- `num_consumers` điều khiển số worker lấy dữ liệu khỏi queue để ghi.
- `queue_size` đặt dung lượng queue theo byte khi dùng byte sizer.
- `batch.min_size` là mục tiêu gom dữ liệu tối thiểu trước khi flush.
- `batch.max_size` giới hạn kích thước batch được gom.
- `batch.flush_timeout` giới hạn thời gian chờ thêm dữ liệu khi lưu lượng thấp.

Các giá trị ví dụ chỉ để minh họa. Hãy căn chỉnh `max_size` theo giới hạn bulk request của backend, kích thước span thực tế và bộ nhớ dành cho queue. Một batch lớn tăng hiệu quả ghi nhưng cũng làm tăng bộ nhớ, thời gian chờ và khả năng một batch bị từ chối vì quá lớn.

Jaeger v2 cảnh báo rằng queue không có `wait_for_result: true` có thể xác nhận span ngay khi chúng được enqueue, trước khi storage ghi xong. Nếu storage lỗi hoặc tiến trình dừng, dữ liệu đã được xác nhận ở queue có thể chưa bền vững. Với direct ingest cần phản hồi lỗi ghi về SDK, hãy thiết kế queue, retry và pipeline theo hướng dẫn durability của Jaeger; không chỉ bật queue để mong có bảo đảm không mất dữ liệu.

## Retry và backpressure

Khi receiver hoặc storage không theo kịp, hệ thống cần truyền tín hiệu backpressure về phía gửi. OTLP exporter có thể retry lỗi tạm thời theo exponential backoff có jitter, nhưng retry vẫn nằm trong tổng export timeout. Khi hết thời gian, exporter trả lỗi và SDK có thể tiếp tục giữ batch trong queue cho tới khi queue đầy hoặc retry budget kết thúc.

Đối với direct OTLP ingest, Jaeger có thể trả lỗi từ storage về receiver để client biết batch chưa được ghi thành công. Trong chế độ này, client retry là nơi giữ trách nhiệm retry; không tự ý thêm retry dài ở Jaeger storage exporter nếu nó khiến request của client bị giữ quá lâu. Cấu hình cụ thể cần theo hướng dẫn Data Durability của Jaeger và loại storage backend.

Nếu queue đầy, việc enqueue có thể bị từ chối hoặc block tùy cấu hình. Queue lớn hơn chỉ hấp thụ được đợt tăng tải ngắn. Khi tốc độ ingest trung bình cao hơn tốc độ ghi storage, queue sẽ đầy dù tăng kích thước. Lúc đó cần giảm dữ liệu, tăng năng lực storage, tăng số worker phù hợp hoặc đưa một message broker bền vững vào giữa pipeline.

## Ví dụ cấu hình và client end-to-end

Ví dụ dưới đây tập trung vào receiver limits và storage exporter queue. Giả sử backend trace tên `primary` đã được khai báo trong `jaeger_storage` extension. Cấu hình này dùng exporter queue chờ kết quả ghi, vì vậy traces pipeline không thêm batch processor.

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        max_recv_msg_size_mib: 16
        keepalive:
          server_parameters:
            max_connection_idle: 5m
            max_connection_age: 30m
            max_connection_age_grace: 5s
            time: 2h
            timeout: 20s
      http:
        endpoint: 0.0.0.0:4318
        max_request_body_size: 20971520

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024

exporters:
  jaeger_storage_exporter:
    trace_storage: primary
    queue:
      wait_for_result: true
      sizer: bytes
      num_consumers: 4
      queue_size: 104857600
      batch:
        sizer: bytes
        flush_timeout: 200ms
        min_size: 1048576
        max_size: 4194304

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter]
      exporters: [jaeger_storage_exporter]
```

Thiết lập ứng dụng gửi OTLP/HTTP với gzip và deadline 10 giây:

```bash
export OTEL_SERVICE_NAME=checkout
export OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger:4318
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
export OTEL_EXPORTER_OTLP_COMPRESSION=gzip
export OTEL_EXPORTER_OTLP_TIMEOUT=10000
export OTEL_BSP_SCHEDULE_DELAY=2000
export OTEL_BSP_EXPORT_TIMEOUT=30000
export OTEL_BSP_MAX_QUEUE_SIZE=2048
export OTEL_BSP_MAX_EXPORT_BATCH_SIZE=512
```

Đây là ví dụ để hiểu cách phối hợp các lớp, không phải cấu hình production dùng chung cho mọi tải. Giới hạn 16 MiB gRPC, 20 MiB HTTP và queue 100 MiB cần được điều chỉnh theo kích thước payload, số request đồng thời, memory limit và năng lực backend. Khi ứng dụng chạy ngoài Docker network, thay hostname `jaeger` bằng endpoint có thể phân giải từ môi trường đó.

## Quy trình tuning có kiểm soát

1. **Đo baseline:** ghi lại số span/giây, kích thước request p50/p95/p99, CPU, memory, export latency, queue usage và storage write latency.
2. **Bắt đầu với batch SDK vừa phải:** dùng giá trị mặc định theo SDK/đặc tả, quan sát dropped spans và kích thước request thực tế.
3. **Bật gzip nếu phù hợp:** so sánh byte mạng và CPU trước/sau.
4. **Đặt receiver limit có headroom:** đủ cho request lớn nhất dự kiến sau giải nén, nhưng vẫn nằm trong ngân sách bộ nhớ.
5. **Điều chỉnh batch ở đúng lớp:** tăng SDK batch nếu overhead request cao; dùng exporter queue batching nếu muốn gom các request trước storage; chỉ dùng Collector batch processor khi ngữ nghĩa pipeline cho phép.
6. **Điều chỉnh timeout:** bảo đảm deadline của SDK processor và exporter đủ cho network, receiver và phản hồi ghi; tránh đặt timeout quá dài khiến request treo và queue tích tụ.
7. **Tăng queue sau khi đo:** tính dung lượng queue theo byte và thời gian có thể chịu outage; queue không thay thế storage hoặc broker bền vững.
8. **Thử lỗi có kiểm soát:** tạo payload lớn, làm storage chậm, ngắt kết nối ngắn và quan sát retry, backpressure, dropped spans.
9. **Chỉ thay đổi một nhóm tham số mỗi lần:** lưu cấu hình, kết quả đo và quyết định rollback nếu latency, memory hoặc loss rate xấu đi.

## Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| gRPC `RESOURCE_EXHAUSTED` hoặc message too large | OTLP Export request vượt `max_recv_msg_size_mib` | Giảm SDK batch hoặc tăng giới hạn receiver có kiểm soát |
| HTTP `413 Payload Too Large` | Body vượt `max_request_body_size` | Kiểm tra kích thước sau giải nén, giảm batch hoặc tăng giới hạn |
| Export timeout | SDK deadline ngắn, network chậm, receiver/storage quá tải hoặc retry kéo dài | Đo thời gian từng chặng, xem SDK queue và Jaeger exporter/storage latency |
| Queue SDK đầy | Export chậm hơn tốc độ tạo span hoặc backend không khả dụng | Xem exporter errors, tăng năng lực xử lý hoặc điều chỉnh sampling/queue |
| Storage exporter queue đầy | Storage ghi chậm kéo dài hoặc queue sizing không phù hợp | Kiểm tra write latency, số consumer, queue usage và backend limits |
| CPU tăng mạnh sau khi bật gzip | Chi phí nén/giải nén lớn hơn lợi ích băng thông | So sánh CPU và network, giảm compression hoặc tối ưu batch |
| Nhiều request nhỏ và storage ghi kém hiệu quả | Batch quá nhỏ hoặc flush quá nhanh | Tăng `flush_timeout`/`min_size` nếu latency cho phép |
| Request bị từ chối sau khi tăng batch | Batch vượt giới hạn receiver hoặc backend | Căn chỉnh client, receiver và backend max request/bulk size |
| Trace mất sau khi queue đã nhận | Queue xác nhận enqueue trước khi storage ghi xong hoặc tiến trình dừng | Kiểm tra `wait_for_result`, retry và delivery guarantees |

Khi điều tra, so sánh số span được SDK tạo, số span receiver nhận, số span exporter gửi và số span query được từ storage. Chênh lệch đầu tiên xác định chặng cần tập trung. Metrics cụ thể phụ thuộc phiên bản và component; kiểm tra telemetry endpoint và tài liệu của bản Jaeger đang chạy.

## Bài thực hành

### Bài 1: giới hạn kích thước request

1. Chạy Jaeger v2 với OTLP receiver và storage backend thử nghiệm.
2. Gửi batch nhỏ để xác nhận luồng bình thường.
3. Tăng số span hoặc attributes để tạo request lớn hơn.
4. Đặt `max_recv_msg_size_mib` hoặc `max_request_body_size` thấp có chủ đích trong local.
5. Gửi lại và ghi nhận lỗi client cùng log receiver.
6. Điều chỉnh batch client hoặc receiver limit rồi xác nhận trace được lưu.

### Bài 2: so sánh nén

1. Gửi cùng một workload với compression `none`.
2. Lặp lại với `gzip`.
3. So sánh byte truyền, CPU client/receiver và export latency.
4. Chọn cấu hình phù hợp với nút thắt của môi trường.

### Bài 3: quan sát batch và backpressure

1. Ghi baseline với batch nhỏ và queue vừa phải.
2. Tăng `flush_timeout` và `min_size` trong exporter queue.
3. Quan sát storage write size, latency và queue usage.
4. Làm storage chậm trong môi trường thử nghiệm và quan sát queue tăng.
5. Khôi phục storage, xác nhận queue giảm và trace mới tiếp tục được ghi.
6. Kiểm tra chế độ xác nhận queue và bảo đảm cấu hình phù hợp với delivery guarantee mong muốn.

## Checklist trước khi triển khai

- [ ] Đã phân biệt timeout của SDK exporter, BatchSpanProcessor và gRPC keepalive.
- [ ] Compression được bật ở client bằng phương thức receiver hỗ trợ.
- [ ] Giới hạn gRPC và HTTP đủ cho payload dự kiến sau giải nén.
- [ ] Batch SDK không vượt giới hạn receiver và phù hợp với memory budget.
- [ ] Phân biệt `send_batch_size` với `send_batch_max_size` nếu dùng batch processor.
- [ ] Exporter queue được định cỡ theo byte khi cần kiểm soát payload storage.
- [ ] `wait_for_result` và việc dùng/không dùng batch processor phù hợp với delivery guarantee.
- [ ] Timeout và retry không giữ request quá lâu hoặc tạo retry storm.
- [ ] Đã đo CPU, memory, queue, export latency, storage latency và dropped spans.
- [ ] Đã thử payload lớn, storage chậm và lỗi kết nối trong môi trường có thể phục hồi.

## Nguyên tắc ghi nhớ

Timeout của SDK quyết định thời gian client chờ export; keepalive quản lý kết nối gRPC; flush timeout quyết định thời gian gom batch. Compression giảm byte truyền nhưng tiêu tốn CPU. Request limits bảo vệ receiver khỏi payload quá lớn; batch và queue điều tiết cách dữ liệu đi tới storage. Hãy đo ở từng lớp và cấu hình đồng bộ để tránh lỗi payload bị từ chối, queue đầy hoặc span được xác nhận trước khi ghi bền vững.

## Tài liệu tham khảo

- [Jaeger v2 Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — cấu hình pipeline và queue của `jaeger_storage_exporter`.
- [Jaeger Data Durability](https://www.jaegertracing.io/docs/2.23/deployment/delivery-guarantees/) — `wait_for_result`, batching, retry và bảo đảm ghi dữ liệu.
- [OpenTelemetry OTLP Receiver](https://github.com/open-telemetry/opentelemetry-collector/tree/main/receiver/otlpreceiver) — gRPC message size, HTTP request body size và receiver options.
- [OpenTelemetry SDK Environment Variables](https://opentelemetry.io/docs/specs/otel/configuration/sdk-environment-variables/) — BatchSpanProcessor queue, batch và timeout.
- [OpenTelemetry OTLP Exporter Specification](https://opentelemetry.io/docs/specs/otel/protocol/exporter/) — endpoint, compression, timeout và retry.
