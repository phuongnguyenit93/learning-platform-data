# `batch` processor và đánh đổi kích thước lô với độ trễ

OpenTelemetry Collector thường nhận telemetry từ nhiều ứng dụng Java/Spring Boot rồi chuyển tiếp tới một hoặc nhiều backend. Nếu gửi từng span, metric data point hoặc log record ngay khi nhận được, hệ thống có thể phải xử lý rất nhiều request nhỏ. `batch` processor gom các phần tử thành lô trước khi chuyển tiếp, giúp giảm overhead của request và tận dụng hiệu quả hơn mạng cũng như exporter.

Gom lô luôn có đánh đổi. Lô lớn thường giảm số lần gửi và cải thiện thông lượng, nhưng có thể làm dữ liệu phải chờ lâu hơn, tăng bộ nhớ sử dụng và tạo payload lớn. Lô nhỏ thường giảm thời gian chờ, nhưng tăng số lần export và overhead. `timeout`, `send_batch_size` và `send_batch_max_size` là ba tham số chính để điều chỉnh sự cân bằng đó.

## 1. Batch processor làm gì?

`batch` processor nhận telemetry từ receiver hoặc processor đứng trước, giữ tạm các phần tử trong bộ nhớ rồi gửi chúng thành một batch tới processor tiếp theo hoặc exporter. Batch có thể được gửi khi đạt ngưỡng số lượng hoặc khi hết thời gian chờ.

```mermaid
flowchart LR
    A[OTLP receiver] --> B[Memory limiter]
    B --> C[Transform / filter]
    C --> D[Batch processor]
    D --> E[Exporter]
    E --> F[Backend]
```

Collector hỗ trợ batching cho ba tín hiệu:

- **Traces:** gom span đã nhận.
- **Metrics:** gom metric data point đã nhận.
- **Logs:** gom log record đã nhận.

Batch processor không tạo thêm span, không tính lại metric aggregation và không loại bỏ duplicate. Nó đóng gói dữ liệu đã nhận thành lô để chuyển tiếp. Với metrics, aggregation như Sum hoặc Histogram thường đã được thực hiện ở SDK trước khi Collector nhận dữ liệu; batch processor chỉ gom các metric data point để vận chuyển.

## 2. Ba tham số chính

### `send_batch_size`: ngưỡng kích hoạt gửi

`send_batch_size` xác định số phần tử trong batch để kích hoạt việc gửi. Khi batch đạt ngưỡng, processor có thể flush batch hiện tại.

Đây là ngưỡng kích hoạt, không phải giới hạn cứng. Batch có thể lớn hơn giá trị này nếu dữ liệu được nhận dồn hoặc điều kiện gửi khiến batch chưa được chia theo giới hạn khác.

### `send_batch_max_size`: giới hạn cứng của batch

`send_batch_max_size` giới hạn số phần tử tối đa trong một batch được gửi. Khi được cấu hình, processor chia batch để không vượt giới hạn này. Giá trị cần lớn hơn hoặc bằng `send_batch_size`.

Nếu chỉ đặt `send_batch_size`, không nên hiểu rằng batch chắc chắn không bao giờ vượt con số đó. Khi backend hoặc gateway có giới hạn payload, hãy cấu hình `send_batch_max_size` và kiểm tra kích thước payload thực tế.

### `timeout`: thời gian chờ trước khi flush

`timeout` là khoảng thời gian processor chờ trước khi gửi batch chưa đạt ngưỡng. Tham số này đặc biệt quan trọng với lưu lượng thấp hoặc không đều. Nếu chỉ có vài span trong một khoảng dài, timeout giúp chúng không phải chờ mãi để đủ `send_batch_size`.

| Tham số | Vai trò | Tác động chính |
|---|---|---|
| `send_batch_size` | Ngưỡng số phần tử để kích hoạt gửi | Ảnh hưởng độ đầy của batch và số lần export |
| `send_batch_max_size` | Số phần tử tối đa mỗi batch | Giới hạn kích thước batch theo số phần tử |
| `timeout` | Thời gian chờ trước khi gửi batch chưa đủ ngưỡng | Giới hạn thời gian chờ do batching tạo ra |

Các giá trị này đếm phần tử telemetry, không phải byte. Kích thước payload theo byte còn phụ thuộc số attributes, events, links, kích thước log body, Resource và cách mã hóa OTLP.

## 3. Cấu hình cơ bản

Một cấu hình đơn giản có thể dùng chung `batch` processor cho cả ba signal:

```yaml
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
    limit_mib: 512
  batch:
    send_batch_size: 512
    send_batch_max_size: 1024
    timeout: 1s

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true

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
```

Đây là cấu hình minh họa, không phải bộ giá trị tối ưu cho mọi hệ thống. `insecure: true` chỉ phù hợp với môi trường thử nghiệm có kiểm soát; production cần TLS và xác thực theo yêu cầu backend. Một batch processor được tham chiếu trong nhiều pipeline có thể được dùng cho nhiều signal, nhưng mỗi signal có tải và yêu cầu độ trễ riêng. Khi cần tuning khác nhau, khai báo các instance có tên riêng.

## 4. Kích thước batch ảnh hưởng thông lượng như thế nào?

Mỗi lần export có overhead cố định: tạo request, mã hóa dữ liệu, xử lý network protocol, xác thực và xử lý phía receiver. Nếu gửi từng phần tử, overhead này lặp lại rất nhiều lần. Gom nhiều phần tử vào một request giúp phân bổ overhead trên nhiều span, metric point hoặc log record.

Ví dụ, nếu ứng dụng tạo 5.000 span mỗi giây:

- Batch trung bình 50 span cần khoảng 100 lần gửi mỗi giây.
- Batch trung bình 500 span cần khoảng 10 lần gửi mỗi giây.

Đây chỉ là phép tính minh họa dựa trên batch đầy đủ và một luồng dữ liệu đều. Trong thực tế, timeout, nhiều exporter, nhiều pipeline, kích thước phần tử và mức độ song song ảnh hưởng số lần gửi.

Batch lớn có thể tăng throughput khi exporter/backend xử lý hiệu quả request lớn. Nhưng nếu batch quá lớn, payload có thể vượt giới hạn gRPC/HTTP, gateway hoặc backend; thời gian serialize và xử lý một request cũng tăng. Vì vậy, tăng batch size không đồng nghĩa throughput luôn tăng.

## 5. Kích thước batch ảnh hưởng độ trễ như thế nào?

Mỗi phần tử có thể phải chờ các phần tử khác để batch đạt ngưỡng. Nếu lưu lượng cao, batch thường đầy nhanh. Nếu lưu lượng thấp, batch có thể phải chờ đến timeout.

Giả sử `send_batch_size` là 500:

- Với 1.000 phần tử/giây, một batch có thể đạt ngưỡng trong khoảng nửa giây nếu lưu lượng đều.
- Với 50 phần tử/giây, batch cần khoảng 10 giây để đủ 500 phần tử; timeout ngắn hơn sẽ gửi batch chưa đầy.

Ước lượng đơn giản thời gian lấp đầy batch là:

\[
T_{fill} \approx \frac{N}{\lambda}
\]

Trong đó `N` là ngưỡng số phần tử và `λ` là tốc độ phần tử đến mỗi giây. Đây chỉ là ước lượng trung bình; burst, nhiều partition, nhiều instance và timeout làm thời gian thực tế thay đổi.

Độ trễ do batch không phải toàn bộ end-to-end latency. Tổng thời gian từ ứng dụng tới backend còn gồm batch processor trong SDK ứng dụng, network, queue/retry của exporter, Collector processors, exporter của Collector và ingest phía backend. Cần phân biệt batch ở SDK với batch processor ở Collector khi đo độ trễ.

## 6. Vai trò của `timeout`

`timeout` đặt giới hạn thời gian batch chưa đầy được giữ lại trước khi flush. Timeout nhỏ hơn giúp telemetry ít phải chờ, nhất là ở lưu lượng thấp. Timeout lớn hơn cho batch có cơ hội đầy hơn, giảm số lần export nhưng làm tăng độ trễ quan sát.

| Kiểu workload | Hướng điều chỉnh timeout | Lý do |
|---|---|---|
| Request tương tác, cần trace xuất nhanh | Thấp hơn | Giảm thời gian chờ của span sau khi request kết thúc |
| Dịch vụ lưu lượng đều, cao | Có thể tăng vừa phải | Batch thường đầy nhanh, timeout ít khi là yếu tố quyết định |
| Worker chạy theo đợt hoặc lưu lượng thấp | Đặt đủ ngắn | Tránh giữ dữ liệu lâu khi không đủ batch size |
| Log pipeline cần giảm độ trễ cảnh báo | Thấp hơn | Log mới được chuyển tới backend sớm hơn |
| Metrics có chu kỳ collection riêng | Cân nhắc cùng chu kỳ metric | Tránh thêm thời gian chờ không cần thiết sau collection |

Không đặt timeout bằng 0 hoặc giá trị cực nhỏ chỉ để “real-time” nếu chưa đo chi phí. Batch gần như không có cơ hội gom dữ liệu có thể làm số lần export tăng mạnh. Nếu cần độ trễ rất thấp, cân nhắc cả batching trong SDK ứng dụng và cấu hình backend thay vì chỉ thay đổi Collector.

## 7. `send_batch_size` không phải hard limit

Một nhầm lẫn phổ biến là nghĩ `send_batch_size: 500` bảo đảm mọi request export chứa tối đa 500 span. Tham số này chỉ là ngưỡng kích hoạt gửi. Để đặt giới hạn cứng theo số phần tử, cần cấu hình `send_batch_max_size`.

Ví dụ:

```yaml
processors:
  batch:
    send_batch_size: 500
    send_batch_max_size: 800
    timeout: 1s
```

Trong cấu hình này, batch được kích hoạt khi đạt ngưỡng 500 phần tử; giới hạn mỗi batch là 800 phần tử. Khi dữ liệu cần gửi lớn hơn giới hạn, processor chia thành các batch không vượt ngưỡng tối đa.

`send_batch_max_size` vẫn không phải giới hạn byte. Nếu một span có hàng trăm attributes, events và links, payload của nó có thể lớn hơn nhiều span thông thường. Cần kết hợp giới hạn kích thước phần tử, attribute cardinality, payload limit của transport và giới hạn của backend.

## 8. Chọn batch size theo signal

Traces, metrics và logs thường có profile khác nhau. Một giá trị dùng chung có thể không tối ưu cho cả ba.

| Signal | Đặc điểm dữ liệu | Mối quan tâm khi chọn batch |
|---|---|---|
| Traces | Span có attributes, events, links; kích thước thay đổi theo request | Độ trễ trace, payload lớn và tốc độ span |
| Metrics | Data point có Resource/attributes và được SDK aggregation trước | Số data point, chu kỳ collection và temporality |
| Logs | Body và attributes có kích thước biến động mạnh | Tốc độ log, độ trễ cảnh báo, payload và dữ liệu nhạy cảm |

Có thể khai báo processor riêng:

```yaml
processors:
  batch/traces:
    send_batch_size: 512
    send_batch_max_size: 1024
    timeout: 1s
  batch/metrics:
    send_batch_size: 256
    send_batch_max_size: 512
    timeout: 5s
  batch/logs:
    send_batch_size: 512
    send_batch_max_size: 1024
    timeout: 500ms

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch/traces]
      exporters: [otlp/traces_backend]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch/metrics]
      exporters: [otlp/metrics_backend]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch/logs]
      exporters: [otlp/logs_backend]
```

Ví dụ chỉ thể hiện cách tách cấu hình; các receiver, processor `memory_limiter` và exporter phải được khai báo đầy đủ ở top-level trong cấu hình triển khai. Các giá trị cần được hiệu chỉnh bằng tải thực tế, không sao chép nguyên xi sang production.

## 9. Batching và bộ nhớ Collector

Batch processor giữ dữ liệu chưa gửi trong bộ nhớ. Batch size lớn hơn, nhiều pipeline hơn và nhiều nhóm metadata hơn có thể làm tăng lượng dữ liệu được giữ đồng thời. Khi backend chậm, exporter có thể không tiêu thụ batch nhanh bằng tốc độ receiver đưa dữ liệu vào; áp lực bộ nhớ tiếp tục tăng.

Một quy tắc vận hành phổ biến là đặt `memory_limiter` sớm trong pipeline, trước các processor có thể giữ hoặc biến đổi nhiều dữ liệu:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
    spike_limit_mib: 256
  batch:
    send_batch_size: 512
    send_batch_max_size: 1024
    timeout: 1s

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
```

Các giới hạn bộ nhớ trong ví dụ phải phù hợp với container memory limit và dung lượng còn lại cho runtime, queue, exporter và các component khác. `memory_limiter` có thể từ chối dữ liệu khi vượt ngưỡng để bảo vệ Collector; nó không làm cho dữ liệu bị từ chối tự động được lưu bền vững.

Batch processor không phải persistent queue. Nếu Collector process bị dừng đột ngột, dữ liệu còn trong batch chưa được export có thể mất. Nếu cần khả năng chịu lỗi qua restart, cần xem xét sending queue bền vững của exporter hoặc kiến trúc buffer phù hợp, đồng thời đánh giá duplicate/retry semantics.

## 10. Quan hệ với exporter sending queue và retry

Batch processor và sending queue của exporter giải quyết hai việc khác nhau:

- Batch processor gom phần tử telemetry thành lô trước khi chuyển tiếp.
- Sending queue giữ request/batch chờ exporter gửi tới backend và có thể hỗ trợ retry hoặc lưu trữ bền vững tùy cấu hình.

```mermaid
flowchart LR
    A[Receiver] --> B[Batch processor]
    B --> C[Exporter helper / sending queue]
    C --> D[Backend]
    D -->|Thành công| E[Queue xác nhận]
    D -->|Lỗi tạm thời| C
```

Nếu batch processor tạo batch quá lớn so với khả năng gửi của exporter, queue có thể giữ các request lớn và tiêu tốn bộ nhớ. Nếu batch quá nhỏ, queue chứa nhiều request hơn và tăng overhead. Cần điều chỉnh batch size cùng queue capacity, retry, timeout và throughput của backend.

Retry không phải lúc nào cũng an toàn theo kiểu “gửi lại là chắc chắn chỉ có một bản”. Khi kết nối đứt sau khi backend đã nhận dữ liệu nhưng trước khi client nhận phản hồi, retry có thể tạo duplicate tùy semantics của backend. Batch processor không giải quyết idempotency hoặc deduplication.

## 11. Batch processor và thứ tự các processor khác

Thứ tự processor trong pipeline có ý nghĩa. `memory_limiter` thường đứng đầu để bảo vệ Collector. Các processor cần lọc, chuẩn hóa hoặc làm giàu dữ liệu nên chạy trước batch nếu cần xử lý dữ liệu ở dạng chưa gom. Batch thường được đặt gần cuối trước exporter.

Với traces, nếu dùng `tail_sampling`, processor đó cần nhận trace data để gom các span theo trace ID và ra quyết định; `batch` nên đứng sau tail sampling để tránh thay đổi cách tail sampling quan sát dữ liệu. Với attributes/redaction/filter, đặt đúng vị trí theo mục tiêu chính sách và bảo đảm dữ liệu nhạy cảm được loại bỏ trước khi rời khỏi Collector.

Ví dụ:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  attributes/redact:
    actions:
      - key: user.email
        action: delete
  batch:
    send_batch_size: 512
    timeout: 1s

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, attributes/redact, batch]
      exporters: [otlp/backend]
```

Đây là ví dụ minh họa thứ tự; trong cấu hình thật, khai báo đầy đủ các component và xác minh processor tương ứng có hỗ trợ signal. Không đặt batch trước processor cần ra quyết định dựa trên các span liên quan nếu batching làm thay đổi ngữ cảnh mà processor cần.

## 12. Batching theo metadata

Batch processor có thể chia dữ liệu thành các batch theo client metadata khi cấu hình `metadata_keys`. Điều này hữu ích khi cần giữ dữ liệu của các tenant hoặc nhóm client tách biệt trong từng batch, chẳng hạn để exporter/gateway áp dụng routing hoặc header phù hợp.

Ví dụ:

```yaml
processors:
  batch/by_tenant:
    metadata_keys:
      - tenant-id
    metadata_cardinality_limit: 100
    send_batch_size: 256
    send_batch_max_size: 512
    timeout: 1s
```

Metadata dùng để phân nhóm phải được truyền qua cơ chế client metadata mà receiver hỗ trợ; nó không tự động lấy từ mọi Resource attribute hoặc span attribute có cùng tên. Cần xác minh ứng dụng/gateway gửi metadata đúng cách và receiver chuyển tiếp metadata tới processor.

Mỗi tổ hợp metadata có thể tạo một nhóm batching riêng. Nếu số tenant hoặc giá trị metadata không giới hạn, số nhóm và bộ nhớ giữ batch có thể tăng mạnh. `metadata_cardinality_limit` giới hạn số tổ hợp metadata được xử lý theo cơ chế của processor; khi vượt giới hạn, hành vi phụ thuộc cấu hình/phiên bản và cần được kiểm tra. Không dùng metadata có giá trị ngẫu nhiên hoặc ID request để phân nhóm batch.

Batch theo metadata không thay thế authorization. Không tin giá trị tenant do client tự khai báo nếu chưa được xác thực ở gateway hoặc lớp nhận.

## 13. Lưu lượng thấp, lưu lượng cao và burst

### Lưu lượng thấp

Khi ít phần tử tới, batch hiếm khi đạt `send_batch_size`. `timeout` quyết định thời gian dữ liệu được giữ trước khi flush. Nếu timeout quá dài, trace hoặc log có thể xuất hiện muộn dù ứng dụng đã hoàn tất request.

### Lưu lượng cao

Khi nhiều phần tử tới liên tục, batch thường đạt ngưỡng nhanh. Tăng `send_batch_size` có thể giảm số request export nhưng cần theo dõi payload, thời gian serialize, giới hạn transport và khả năng ingest.

### Burst traffic

Khi dữ liệu tới theo đợt, Collector có thể nhận nhiều phần tử trong thời gian ngắn rồi gần như không có dữ liệu. Batch size và timeout cần cân bằng giữa khả năng hấp thụ burst và thời gian chờ sau burst. Queue exporter, memory limiter và năng lực backend quyết định hệ thống có theo kịp hay không.

| Profile | Rủi ro chính | Hướng tuning ban đầu |
|---|---|---|
| Low volume | Batch không đầy, dữ liệu chờ | Giảm timeout; không cần tăng size |
| Steady high volume | Nhiều request export nhỏ | Tăng ngưỡng có kiểm soát và đo payload |
| Burst | Bộ nhớ/queue tăng đột ngột | Giữ max size, theo dõi memory và queue, kiểm tra năng lực backend |
| Log volume lớn | Payload lớn và dữ liệu nhạy cảm | Kiểm tra body/attributes, redaction trước export và giới hạn batch |
| Trace có nhiều events/links | Một span có kích thước lớn | Kiểm soát instrumentation payload; batch count không giới hạn byte |

## 14. Quan sát hiệu quả batching

Không nên tune chỉ dựa trên một con số batch size. Cần quan sát:

- Tốc độ phần tử nhận theo từng signal.
- Số phần tử trung bình và phân vị của batch được gửi.
- Thời gian từ khi receiver nhận tới khi exporter gửi.
- Export request rate và payload size.
- Export latency, timeout, retry và lỗi backend.
- Queue occupancy/capacity của exporter nếu có.
- Bộ nhớ heap/RSS và số lần memory limiter từ chối dữ liệu.
- Số phần tử bị drop ở processor, queue hoặc exporter.
- Độ trễ xuất trace/log so với thời điểm nghiệp vụ hoàn tất.

Tên internal metrics và cách biểu diễn thay đổi theo phiên bản Collector và distribution. Hãy kiểm tra telemetry nội bộ mà Collector đang expose thay vì phụ thuộc vào tên metric cố định trong ví dụ trên mạng.

Một thử nghiệm có ích là chạy cùng workload với ba cấu hình: batch nhỏ/timeout ngắn, batch trung bình/timeout vừa và batch lớn/timeout dài. So sánh throughput, export request rate, p95 thời gian chờ, payload size, memory và dropped data. Chọn cấu hình đáp ứng cả latency objective lẫn giới hạn tài nguyên.

## 15. Ví dụ ước lượng và lựa chọn tham số

Giả sử một Collector nhận trung bình 2.000 span/giây từ các ứng dụng Java. Mục tiêu là giảm request export nhưng trace vẫn xuất trong khoảng thời gian ngắn sau khi span kết thúc.

Một cấu hình thử nghiệm có thể bắt đầu như sau:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 2048
    spike_limit_mib: 512
  batch/traces:
    send_batch_size: 512
    send_batch_max_size: 1024
    timeout: 500ms

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch/traces]
      exporters: [otlp/traces_backend]
```

Ở tốc độ trung bình 2.000 span/giây, ngưỡng 512 có thể đạt trong khoảng 256 ms nếu dữ liệu đều và được xử lý trong một nhóm batch. Timeout 500 ms giúp flush batch chưa đầy khi traffic giảm. Nhưng nhiều receiver connection, pipeline concurrency, payload size và exporter throughput làm kết quả thực tế khác ước lượng. Cấu hình này chỉ là điểm bắt đầu cho load test.

Nếu backend giới hạn payload theo byte, hãy đo kích thước OTLP thực tế và điều chỉnh `send_batch_max_size`, giới hạn attributes/events và giới hạn message ở transport. Nếu batch đạt ngưỡng nhanh nhưng export latency vẫn cao, bottleneck có thể ở network/backend thay vì batch processor.

## 16. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Trace/log xuất chậm khi traffic thấp | Timeout dài hoặc batch size khó đạt | Giảm timeout và đo độ trễ end-to-end |
| Export request quá nhiều | Batch size thấp hoặc timeout quá ngắn | Tăng ngưỡng có kiểm soát và đo overhead |
| Payload vượt giới hạn | Batch quá lớn hoặc phần tử có kích thước lớn | Đặt max size, giới hạn payload và kiểm tra byte size |
| Collector dùng nhiều bộ nhớ | Batch lớn, nhiều metadata groups hoặc exporter chậm | Giảm batch/metadata cardinality, theo dõi queue và đặt memory limiter |
| `send_batch_size` không giới hạn batch như mong đợi | Nhầm ngưỡng kích hoạt với hard cap | Cấu hình `send_batch_max_size` |
| Metrics bị gửi theo lô nhưng dashboard vẫn cập nhật chậm | Reader ở SDK, backend ingest hoặc query interval tạo thêm trễ | Đo từng chặng; không chỉ giảm Collector timeout |
| Dữ liệu mất khi Collector restart | Batch đang giữ trong memory hoặc exporter queue không bền vững | Đánh giá persistent sending queue và shutdown grace period |
| Tenant bị trộn batch | Metadata không được truyền hoặc cấu hình key sai | Kiểm tra receiver metadata và `metadata_keys` |
| Số batch/nhóm tăng đột biến | Metadata cardinality cao | Giới hạn cardinality và chỉ dùng metadata đã chuẩn hóa |
| Backend chậm dù batch lớn | Bottleneck ở network, exporter hoặc ingest | Kiểm tra export latency, retry và backend capacity |

## 17. Quy trình tuning theo mục tiêu

Thay vì chọn một giá trị batch size duy nhất theo ví dụ, hãy thực hiện quy trình có kiểm soát:

1. Đo baseline: tốc độ telemetry, payload, export latency, memory và dropped data.
2. Xác định mục tiêu: ưu tiên latency, throughput hay giới hạn payload.
3. Chọn `send_batch_size` ban đầu theo tốc độ phần tử và chi phí request.
4. Đặt `send_batch_max_size` nếu cần hard cap theo số phần tử.
5. Chọn `timeout` để giới hạn thời gian chờ khi batch chưa đầy.
6. Đặt `memory_limiter` và đánh giá exporter sending queue/backpressure.
7. Tune riêng traces, metrics và logs nếu workload khác nhau.
8. Chạy tải thấp, tải đều và burst; so sánh p50/p95 độ trễ và throughput.
9. Kiểm tra batch payload theo byte, không chỉ theo số phần tử.
10. Kiểm tra retry, Collector restart và khả năng mất dữ liệu.
11. Triển khai canary và theo dõi dropped telemetry trước khi mở rộng.

Không thay đổi đồng thời batch size, timeout, queue capacity và exporter timeout trong một lần thử nếu cần xác định nguyên nhân. Thay đổi từng nhóm tham số giúp biết yếu tố nào tạo ra cải thiện hoặc regression.

## 18. Checklist production

- [ ] Đã xác định mục tiêu latency và throughput cho từng signal.
- [ ] `send_batch_size` được hiểu là ngưỡng kích hoạt, không phải hard cap.
- [ ] `send_batch_max_size` được đặt khi cần giới hạn cứng theo số phần tử.
- [ ] `timeout` phù hợp với traffic thấp và yêu cầu độ trễ.
- [ ] Đã đo payload theo byte và kiểm tra giới hạn receiver/backend.
- [ ] Batch processor đặt sau các processor cần xử lý dữ liệu trước batching.
- [ ] `memory_limiter` được đặt sớm và phù hợp với giới hạn bộ nhớ Collector.
- [ ] Queue/retry của exporter được phân biệt với batch processor.
- [ ] Metadata batching có cardinality giới hạn và metadata đã được xác thực.
- [ ] Traces, metrics, logs được tuning theo workload riêng khi cần.
- [ ] Có theo dõi export latency, queue pressure, memory và dropped data.
- [ ] Đã kiểm tra restart/shutdown và dữ liệu còn trong buffer.
- [ ] Đã load test ở low volume, steady load và burst.
- [ ] Có canary và rollback cấu hình.

## 19. Nguyên tắc thiết kế

Batch processor giảm overhead bằng cách gom nhiều span, metric data point hoặc log record thành một lần export. `send_batch_size` là ngưỡng kích hoạt gửi; `send_batch_max_size` là giới hạn cứng theo số phần tử; `timeout` giới hạn thời gian batch chưa đầy được giữ trước khi flush. Batch lớn thường cải thiện hiệu quả vận chuyển nhưng có thể tăng độ trễ, bộ nhớ và payload; batch nhỏ giảm thời gian chờ nhưng làm tăng số request export.

Hãy chọn tham số theo tốc độ telemetry, kích thước phần tử, yêu cầu latency, giới hạn backend và ngân sách bộ nhớ. Đặt batch sau các bước lọc/biến đổi cần thiết, kết hợp memory limiter và exporter queue đúng vai trò, tách cấu hình theo signal khi workload khác nhau và xác minh bằng load test ở cả lưu lượng thấp, cao lẫn burst. Cách tuning dựa trên số đo thực tế giúp Collector chuyển telemetry từ ứng dụng Java/Spring Boot hiệu quả mà không giữ dữ liệu quá lâu hoặc tạo tải export không cần thiết.
