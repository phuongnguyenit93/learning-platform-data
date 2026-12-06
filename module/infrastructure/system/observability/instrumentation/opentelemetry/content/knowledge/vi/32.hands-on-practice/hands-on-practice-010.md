# Diễn tập lỗi backend, đầy hàng đợi và khôi phục đường xuất

Trong hệ thống Java/Spring Boot, telemetry thường đi qua một chuỗi nhiều tầng: instrumentation tạo spans/metrics/logs, OpenTelemetry SDK gom và export dữ liệu, OpenTelemetry Collector nhận rồi xử lý, exporter gửi đến backend. Nếu backend ngừng nhận dữ liệu, Collector có thể retry và giữ các batch trong sending queue. Khi outage kéo dài, queue có thể đầy, memory hoặc disk tăng, receiver bắt đầu từ chối dữ liệu và telemetry có thể bị mất.

Bài thực hành này mô phỏng một backend telemetry ngừng hoạt động trong khi ứng dụng và Collector vẫn chạy. Bạn sẽ quan sát queue/retry, tạo tải có giới hạn, khôi phục backend và xác minh backlog được drain. Sau đó, bạn diễn tập riêng trường hợp Collector ngừng hoạt động để phân biệt queue ở Collector với queue trong Java SDK. Mục tiêu là hiểu chính xác dữ liệu đang nằm ở đâu, tầng nào chịu trách nhiệm retry và điều kiện nào khiến dữ liệu bị drop.

> Chỉ thực hiện trên lab/staging cô lập với backend và Collector dành riêng cho bài tập. Không dừng backend, làm đầy queue hoặc tạo tải thử trên production. Dùng request giả lập, giới hạn thời gian và có cách khôi phục dịch vụ trước khi bắt đầu.

## 1. Kết quả cần đạt

Sau bài thực hành, bạn có thể:

- Mô tả đường đi của traces, metrics và logs từ Spring Boot đến backend qua Collector.
- Phân biệt Java SDK queue, Collector exporter queue và backend ingestion.
- Tạo một backend outage có kiểm soát mà không dừng ứng dụng/Collector.
- Nhận biết retry, queue backlog, memory pressure, enqueue failure và receiver refusal.
- Giải thích acknowledgement boundary: lúc nào SDK đã bàn giao dữ liệu cho Collector và lúc nào Collector còn phải chịu trách nhiệm export.
- Khôi phục backend, đo tốc độ drain và xác nhận dữ liệu test đến đích.
- Phân biệt backend outage với Collector outage.
- Đánh giá tác động của queue hữu hạn, retry policy và persistent storage.
- Viết một runbook ngắn cho sự cố backend chậm hoặc mất kết nối.

## 2. Mô hình lab

Lab gồm ba thành phần chính:

1. **Spring Boot app** tạo request và telemetry. App gửi OTLP đến Collector; trong lab, cấu hình sampler giữ traces để dễ đối chiếu.
2. **OpenTelemetry Collector** nhận OTLP, chạy memory limiter và batch processor, sau đó gửi đến backend qua exporter có queue/retry.
3. **Telemetry backend** nhận traces/metrics/logs. Backend có thể được dừng/khởi động riêng mà không ảnh hưởng đến app hoặc Collector.

```mermaid
flowchart LR
    A[Spring Boot app] -->|OTLP| B[Collector receiver]
    B --> C[Memory limiter + batch]
    C --> D[Exporter sending queue]
    D -->|Retry / send| E[Telemetry backend]
    E --> F[Trace / metrics / logs UI]
```

Khi backend dừng, Collector vẫn nhận OTLP từ ứng dụng. Exporter không gửi được batch nên retry; queue tăng. Khi queue đầy, exporter không thể enqueue thêm dữ liệu. Hành vi tiếp theo phụ thuộc queue implementation, receiver và phiên bản Collector: request có thể bị từ chối hoặc upstream nhận lỗi. Không giả định queue đầy luôn tạo ra cùng một HTTP/gRPC status ở mọi cấu hình.

### Phân biệt hai kiểu outage

| Tình huống | Thành phần còn hoạt động | Queue thường chịu áp lực đầu tiên |
|---|---|---|
| Backend outage | App và Collector vẫn chạy | Collector exporter sending queue |
| Collector outage | Backend vẫn chạy nhưng Collector không nhận được | Java SDK exporter/BatchSpanProcessor queue và retry |

Hai tình huống có biểu hiện khác nhau. Trong backend outage, Collector đã nhận batch và có thể đã acknowledge request OTLP trước khi export xuống backend thất bại. Trong Collector outage, SDK không thể bàn giao batch đến Collector; SDK exporter retry hoặc queue trong app có thể tăng rồi drop khi đầy/timeout.

## 3. Điều kiện chuẩn bị

Chuẩn bị một môi trường lab có:

- Java/Spring Boot app với OpenTelemetry Java agent hoặc SDK/starter.
- Một route có thể gọi nhiều lần, ví dụ `GET /test/telemetry` hoặc `POST /orders`.
- OTLP receiver của Collector, thường dùng gRPC `4317` và/hoặc HTTP `4318`.
- Collector có traces, metrics và logs pipelines; mỗi pipeline export đến backend lab.
- Exporter queue có capacity hữu hạn và retry được bật.
- Collector internal telemetry hoặc log đủ để quan sát queue, memory, retry và refused data.
- Quyền dừng/khởi động backend lab mà không ảnh hưởng môi trường dùng chung.

Ghi lại phiên bản Java agent/SDK, Collector distribution/version, backend version, protocol và queue configuration. Tên component hoặc metric có thể thay đổi giữa các release; dùng cấu hình và metric names của đúng binary đang chạy.

### Cấu hình ứng dụng cho lab

Ví dụ biến môi trường:

```bash
OTEL_SERVICE_NAME=checkout-lab
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_SAMPLER=always_on
OTEL_BSP_MAX_QUEUE_SIZE=2048
OTEL_BSP_MAX_EXPORT_BATCH_SIZE=256
OTEL_BSP_SCHEDULE_DELAY=5000
OTEL_BSP_EXPORT_TIMEOUT=10000
```

Các giá trị chỉ dùng cho lab. `always_on` giúp trace test dễ được giữ lại; không nên dùng tỷ lệ sampling cao tùy tiện trong production. Queue SDK lớn hơn làm tăng heap usage, nên cần giới hạn request và theo dõi memory. Nếu dùng Java agent, xác nhận biến môi trường được agent/version đó hỗ trợ; nếu dùng SDK tự cấu hình, bảo đảm autoconfiguration đọc các property tương ứng.

## 4. Cấu hình Collector thử nghiệm

Ví dụ cấu hình rút gọn cho lab với OTLP receiver, memory limiter, batch processor và exporter queue có persistent storage:

```yaml
extensions:
  file_storage/queue:
    directory: /var/lib/otelcol/queue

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
    spike_limit_mib: 128
  batch:
    timeout: 2s
    send_batch_size: 128
    send_batch_max_size: 256

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    tls:
      insecure: true
    sending_queue:
      enabled: true
      storage: file_storage/queue
      queue_size: 200
      num_consumers: 2
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      max_interval: 10s

service:
  extensions: [file_storage/queue]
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

Đây là cấu hình mẫu để diễn tập, không phải cấu hình production dùng nguyên trạng. Endpoint `telemetry-backend:4317` cần thay bằng backend lab; `tls.insecure: true` chỉ phù hợp mạng thử nghiệm được kiểm soát. Giới hạn memory phải phù hợp với container/host. `queue_size` thường đếm số request/batch trong queue, không phải byte; một batch lớn và nhỏ có thể chiếm một slot nhưng dùng memory/disk khác nhau.

`file_storage` cần volume bền vững được mount vào `/var/lib/otelcol/queue`; nếu thư mục chỉ nằm trong filesystem tạm của container, queue có thể mất khi container bị xóa. Các trường queue, retry, storage và giới hạn batch phụ thuộc Collector version/distribution. Kiểm tra cấu hình bằng đúng binary trước khi chạy lab. Nếu muốn so sánh in-memory queue, bỏ `storage` khỏi `sending_queue` và không khai báo extension khi không còn thành phần nào dùng nó.

Trong bài tập, đặt queue capacity nhỏ để dễ quan sát, nhưng vẫn đủ cho một batch test. Không giảm memory limit đến mức Collector OOM trước khi memory limiter có thể phản ứng.

## 5. Thiết lập quan sát trước khi gây lỗi

Mở sẵn bốn nhóm thông tin:

| Nhóm | Điều cần theo dõi | Ý nghĩa |
|---|---|---|
| Application | Request rate, HTTP status, latency, SDK export errors | Ứng dụng còn xử lý request và export OTLP được không? |
| Collector queue | Queue size, capacity, enqueue failures | Batch đang chờ bao nhiêu và queue còn chỗ không? |
| Collector process | Memory/RSS, CPU, GC/runtime, disk volume | Process và persistent queue còn đủ tài nguyên không? |
| Export/backend | Send failures, retry, accepted/refused data, backend ingestion lag | Backend có nhận dữ liệu và backlog có đang drain không? |

Một số Collector internal metric names thường gặp gồm `otelcol_exporter_queue_size`, `otelcol_exporter_queue_capacity`, các metric exporter send/enqueue failures, receiver accepted/refused và processor refused. Tên/suffix/labels có thể thay đổi theo release hoặc exporter helper. Xác minh endpoint internal telemetry của Collector đang chạy; không coi danh sách ví dụ là contract bất biến.

Ghi baseline trong ít nhất vài phút:

- Queue size gần 0 hoặc dao động ổn định.
- Send failures và enqueue failures không tăng.
- Receiver accepted tăng theo lượng telemetry app gửi.
- Memory/CPU nằm trong mức bình thường.
- Trace, metric và log test xuất hiện ở backend.
- Request nghiệp vụ không bị chậm đáng kể bởi telemetry export.

Nếu baseline chưa ổn định, dừng tại đây và sửa lab trước. Một pipeline vốn đã lỗi không thể dùng làm mốc so sánh outage.

## 6. Tạo dữ liệu kiểm thử có thể đối chiếu

Mỗi request cần có một marker duy nhất để kiểm tra record đã đến backend hay chưa. Có thể dùng request header hoặc span/log attribute như `lab.run_id` và `lab.sequence`. Không đưa marker động vào metric labels vì sẽ tạo cardinality cao.

Ví dụ PowerShell gửi request tuần tự:

```powershell
$runId = "backend-outage-lab-01"
1..100 | ForEach-Object {
    $sequence = $_
    Invoke-WebRequest `
        -Uri "http://localhost:8080/test/telemetry" `
        -Headers @{ "X-Lab-Run" = $runId; "X-Lab-Sequence" = "$sequence" } `
        -UseBasicParsing | Out-Null
}
```

Route lab cần đọc hai header và ghi chúng vào span/log attributes được phép. Nếu không muốn sửa app, dùng một operation test có sẵn và lọc theo timestamp/service/trace ID. Không dùng marker này làm metric dimension.

Ghi số request đã gửi thành công ở phía app. Lưu ý số request không nhất thiết bằng số trace/record backend: sampling, nhiều spans mỗi request, logs khác nhau và exporter batching làm số lượng khác nhau. Với lab này, `always_on` giảm yếu tố sampling nhưng vẫn cần kiểm tra cấu hình thực tế.

## 7. Bước A — Xác nhận đường export hoạt động bình thường

1. Khởi động backend, Collector và Spring Boot app.
2. Kiểm tra app kết nối được OTLP receiver.
3. Gửi 20–100 request test có marker.
4. Mở backend và tìm một số marker hoặc trace tương ứng.
5. Kiểm tra trace có server span và các span downstream dự kiến.
6. Kiểm tra metrics có điểm đo mới và logs có Trace ID/Span ID khi được phát trong active span.
7. Ghi queue size, send failures, memory và thời gian backend nhận dữ liệu.

**Kết quả mong đợi:** dữ liệu đến backend trong thời gian bình thường; exporter queue được drain nhanh; không có enqueue failure hoặc refused data. Lưu baseline để so sánh với các bước sau.

## 8. Bước B — Dừng backend nhưng giữ app và Collector chạy

Đây là kịch bản chính. Dừng riêng backend lab, không dừng Collector:

```powershell
docker compose stop telemetry-backend
```

Nếu backend được quản lý ngoài Compose, dùng thao tác stop của lab tương ứng. Xác nhận app và Collector vẫn healthy; không dừng toàn bộ stack.

Sau khi backend dừng:

1. Gửi một nhóm request nhỏ, ví dụ 50 request.
2. Theo dõi Collector exporter send failures/retry logs.
3. Theo dõi exporter queue size và capacity.
4. Theo dõi memory và disk usage của Collector.
5. Xác nhận OTLP receiver vẫn chấp nhận dữ liệu từ app khi queue còn chỗ.
6. Mở backend health check để xác nhận lỗi nằm ở backend, không phải DNS/TLS/network của Collector.

**Kết quả mong đợi:** send failures hoặc retry tăng; exporter queue bắt đầu tăng; app có thể tiếp tục phục vụ request vì Collector vẫn nhận dữ liệu. Collector có thể acknowledge OTLP batch sau khi nhận/enqueue thành công, dù export downstream đang retry. Vì vậy, SDK không nhất thiết biết backend đã dừng.

Không kết luận “không mất dữ liệu” chỉ từ việc app nhận HTTP 200. Phải kiểm tra queue state, retry behavior và dữ liệu cuối cùng ở backend.

## 9. Bước C — Tạo tải giới hạn để quan sát queue tăng

Tiếp tục khi backend vẫn dừng và queue đang tăng. Tăng request theo từng đợt nhỏ, chẳng hạn 50 rồi 100 request, quan sát giữa các đợt. Dừng tạo tải khi queue gần capacity, memory/disk tiến đến giới hạn lab hoặc bắt đầu có refused/enqueue failures.

Không cần cố làm cạn toàn bộ memory để chứng minh queue full. Mục tiêu là quan sát queue saturation trong giới hạn an toàn.

Ghi lại:

| Thời điểm | Requests đã gửi | Queue size | Queue capacity | Memory | Send failures | Enqueue/refused |
|---|---:|---:|---:|---:|---:|---:|
| T0 baseline |  |  |  |  |  |  |
| T1 backend down |  |  |  |  |  |  |
| T2 sau đợt tải 1 |  |  |  |  |  |  |
| T3 gần queue full |  |  |  |  |  |  |

Queue utilization được tính:

\[
\text{Utilization} = \frac{\text{Queue size}}{\text{Queue capacity}} \times 100\%
\]

Ví dụ queue size 160 trên capacity 200 tương đương 80%. Hãy ghi cả tốc độ tăng queue; 80% đang giảm khác với 80% đang tăng liên tục.

Khi queue đầy, hành vi phụ thuộc exporter queue, storage và Collector version. Có thể xuất hiện enqueue failure, receiver refusal hoặc lỗi OTLP trả về upstream. Nếu SDK nhận lỗi retryable, SDK có thể retry; nếu batch đã được Collector nhận và acknowledge, SDK không còn giữ bản đó để retry backend. Đọc log/metric ở cả receiver và exporter để xác định ranh giới thực tế.

## 10. Bước D — Tính backlog và drain rate

Ghi tốc độ dữ liệu đến Collector và tốc độ exporter gửi thành công bằng cùng đơn vị (batches/phút, requests/phút hoặc bytes/giây). Khi arrival rate lớn hơn service rate, backlog tăng:

\[
\text{Backlog growth} = \text{Arrival rate} - \text{Service rate}
\]

Khi backend hoạt động trở lại và exporter gửi nhanh hơn tốc độ dữ liệu mới đến, backlog giảm:

\[
\text{Drain rate} = \text{Service rate} - \text{Arrival rate}
\]

Thời gian drain ước tính:

\[
\text{Drain time} \approx \frac{\text{Current backlog}}{\text{Drain rate}}
\]

Ví dụ queue có 12.000 batches; exporter gửi được 2.000 batches/phút và ingest mới là 500 batches/phút. Drain rate là 1.500 batches/phút, thời gian drain lý tưởng khoảng 8 phút. Thực tế có thể lâu hơn do retry backoff, batch size khác nhau, backend throttling hoặc queue storage I/O.

Không dùng số request ở app chia trực tiếp cho queue batches nếu chưa quy đổi. Một batch có thể chứa số spans/log records khác nhau. Nếu có thể, theo dõi thêm bytes và records để tránh kết luận sai từ batch count.

## 11. Bước E — Khôi phục backend và quan sát queue drain

Khởi động lại backend lab:

```powershell
docker compose start telemetry-backend
```

Sau đó:

1. Xác nhận backend health check thành công.
2. Xác nhận Collector exporter retry bắt đầu thành công.
3. Theo dõi queue size giảm qua các khoảng thời gian.
4. Theo dõi send failures giảm về baseline.
5. Xác nhận queue không tăng lại khi traffic mới tiếp tục.
6. Theo dõi backend ingestion latency và rate để tránh backend bị dồn tải bởi backlog.
7. Tìm các marker test ở backend và đối chiếu với danh sách request app đã gửi.

**Kết quả mong đợi:** queue giảm dần; send failures dừng tăng; dữ liệu cũ và dữ liệu mới đều xuất hiện theo policy retry/retention. Nếu backend phục hồi nhưng queue không giảm, arrival rate có thể vẫn bằng hoặc cao hơn service rate, exporter worker quá ít, backend throttling hoặc retry window đã hết.

Không tăng `num_consumers` hoặc queue capacity một cách mù quáng. Tăng worker có thể làm backend bị quá tải thêm; tăng queue chỉ kéo dài thời gian giữ backlog và tiêu thụ thêm tài nguyên.

## 12. Bước F — Phân biệt backend outage với Collector outage

Sau khi backend đã ổn định và queue drain về baseline, diễn tập riêng Collector outage. Dừng Collector lab nhưng giữ app và backend chạy:

```powershell
docker compose stop otel-collector
```

Gửi một đợt request nhỏ và quan sát:

- App/SDK không kết nối được OTLP endpoint.
- SDK exporter có thể retry theo timeout/backoff.
- BatchSpanProcessor queue có thể tăng; nếu đầy, spans mới có thể bị drop.
- Collector exporter queue không tăng vì Collector không nhận request.
- Metrics/logs có hành vi riêng tùy pipeline/processor của SDK.

Khởi động Collector:

```powershell
docker compose start otel-collector
```

Kiểm tra SDK export errors giảm và các batch còn trong SDK queue được gửi khi Collector hoạt động lại. Không kỳ vọng mọi dữ liệu đều được phục hồi: queue SDK có capacity hữu hạn, exporter retry có timeout và process restart có thể làm mất in-memory queue.

| Quan sát | Backend outage | Collector outage |
|---|---|---|
| OTLP receiver | Vẫn nhận khi queue còn chỗ | Không truy cập được |
| Collector exporter send failures | Tăng | Không có dữ liệu mới để export |
| Collector sending queue | Tăng | Không tăng do request không đến Collector |
| Java SDK export errors | Có thể không tăng lúc Collector đã acknowledge | Thường tăng khi không gửi được đến Collector |
| Java SDK queue | Có thể ổn định nếu Collector nhận đều | Có thể tăng rồi drop khi đầy |

## 13. Bước G — Kiểm tra persistent queue qua Collector restart (tùy chọn)

Chỉ làm bước này nếu lab đã cấu hình `file_storage` và directory được mount vào persistent volume. Không dùng `docker compose down -v`, vì lệnh đó có thể xóa volume chứa queue.

1. Dừng backend để queue có dữ liệu chờ.
2. Gửi một đợt request nhỏ và xác nhận queue size lớn hơn 0.
3. Ghi lại queue size, disk path và volume mount.
4. Restart riêng Collector một cách có kiểm soát.
5. Xác nhận Collector khởi động lại và mở được storage directory.
6. Khởi động backend nếu đang dừng.
7. Quan sát queue được phục hồi/drain và kiểm tra marker ở backend.

Persistent queue giúp giữ dữ liệu qua một số trường hợp restart, nhưng không bảo đảm tuyệt đối. Dữ liệu vẫn có thể mất nếu volume bị xóa/hỏng, queue đầy, retry hết hạn, storage không mount đúng hoặc record bị từ chối trước khi được enqueue. In-memory queue không sống qua process restart.

## 14. Bước H — Quan sát memory limiter và giới hạn tài nguyên

Trong lúc backend outage, queue và retry có thể làm memory/disk tăng. Memory limiter là lớp bảo vệ process, không phải cơ chế tạo thêm capacity hoặc quota theo tenant.

Kiểm tra:

- Collector RSS/heap/runtime memory so với container limit.
- `memory_limiter` refusal counters hoặc log thông báo từ chối.
- Disk usage của persistent queue volume.
- Queue utilization và batch payload size.
- CPU/GC và exporter retry workers.

Nếu memory limiter bắt đầu từ chối telemetry, xác định receiver có trả lỗi về upstream và upstream có retry hay không. Nếu upstream không retry hoặc retry hết hạn, một phần telemetry có thể mất. Nếu disk queue gần đầy, dừng tải thử trước khi filesystem cạn.

Không tăng `limit_mib` vượt container memory limit. Chừa headroom cho runtime, networking, processors và exporter. Không tăng queue capacity khi chưa tính được memory/disk cần thiết cho mỗi batch.

## 15. Kiểm tra dữ liệu sau khôi phục

Sau khi queue drain, đối chiếu dữ liệu theo marker test:

### Traces

- Tìm các trace thuộc `service.name=checkout-lab` và `lab.run_id`.
- Kiểm tra Trace ID, Span ID, parent relationship và thời gian.
- Xác nhận các spans được tạo trong outage có xuất hiện sau khi backend phục hồi nếu queue/retry policy giữ được chúng.
- Không đếm số spans bằng số requests; một request có thể tạo nhiều spans.

### Metrics

- Kiểm tra counter request test và histogram duration.
- Xem timestamp, temporality và aggregation.
- Không đưa `lab.sequence` hoặc request ID vào metric labels.
- Kiểm tra gap trong metric time series; metric aggregation có thể gộp nhiều observation thành một data point.

### Logs

- Tìm marker run/sequence trong log attributes hoặc body đã được làm sạch.
- Kiểm tra Trace ID/Span ID nếu log phát trong active span.
- Phát hiện record bị trùng do retry/replay hoặc dual ingest.
- Không giả định số log bằng số request.

### Phân loại kết quả

| Kết quả | Ý nghĩa | Hành động |
|---|---|---|
| Tất cả marker mong đợi có mặt, queue drain | Lab vượt qua outage trong giới hạn đã đặt | Lưu số liệu và cấu hình làm baseline |
| Một số marker thiếu, enqueue/refused tăng | Có thể đã drop khi queue đầy hoặc bị từ chối | Xác định tầng drop và policy retry |
| Marker trùng | Có thể retry/replay hoặc nhiều đường ingest | So sánh IDs, source, timestamp và pipeline topology |
| Queue không drain | Backend vẫn chậm, arrival ≥ service rate hoặc exporter lỗi | Kiểm tra backend capacity, retry và consumer throughput |
| Trace thiếu nhưng logs còn | Sampling hoặc trace export khác log pipeline | Kiểm tra sampler và queue riêng từng signal |

## 16. Failure matrix và bằng chứng cần thu thập

| Sự cố | Bằng chứng tối thiểu | Kết luận cần đưa ra |
|---|---|---|
| Backend unavailable | Backend health, exporter send failures, queue size | Collector đã nhận batch hay chưa; retry còn hiệu lực không? |
| Exporter queue full | Queue size/capacity, enqueue failures, receiver responses | Tầng nào từ chối batch và upstream xử lý ra sao? |
| Collector memory pressure | Memory, limiter refusals, container events | Memory limiter phản ứng trước OOM hay không? |
| Persistent volume full | Disk usage, storage errors, queue status | Queue còn khả năng ghi/đọc không? |
| Collector unavailable | App exporter errors, SDK queue/drop signals | SDK giữ được bao nhiêu dữ liệu và retry trong bao lâu? |
| Backend recovery | Queue drain rate, send success, ingestion lag | Có đủ spare capacity để xử lý traffic mới và backlog không? |

Ghi thời gian bắt đầu/kết thúc outage, thời điểm queue đạt peak, thời điểm backend healthy, thời gian queue về baseline, số record thiếu/trùng và mọi thay đổi cấu hình. Không kết luận thành công chỉ vì health check backend đã xanh.

## 17. Runbook phục hồi khi backend telemetry gặp outage

Một runbook ngắn có thể theo trình tự:

1. Xác nhận backend outage bằng health/API và exporter send failures.
2. Kiểm tra Collector vẫn nhận OTLP và receiver accepted/refused.
3. Theo dõi queue size/capacity, memory, disk và retry window.
4. Giảm hoặc dừng nguồn telemetry không thiết yếu nếu queue tiến sát giới hạn; giữ các request nghiệp vụ theo SLO.
5. Khôi phục backend hoặc chuyển đến endpoint dự phòng đã được phê duyệt.
6. Xác nhận exporter gửi thành công và queue bắt đầu drain.
7. Tính drain rate; scale backend/Collector chỉ khi tầng downstream có capacity.
8. Kiểm tra dropped/refused/enqueue failure và đối chiếu marker/record mẫu.
9. Xác nhận queue trở về mức bình thường và alert được clear.
10. Ghi nhận thời gian mất telemetry, dữ liệu thiếu/trùng và nguyên nhân gốc.

Không xóa queue hoặc persistent storage để “làm sạch” trạng thái nếu chưa xác định dữ liệu còn cần khôi phục. Không restart hàng loạt Collector khi queue đang có dữ liệu mà chưa hiểu storage/persistence behavior.

## 18. Tiêu chí hoàn thành bài thực hành

Đánh dấu PASS khi đáp ứng tất cả điều kiện áp dụng:

- [ ] Baseline có traces, metrics và logs đến backend.
- [ ] Backend có thể dừng riêng trong khi app và Collector tiếp tục chạy.
- [ ] Exporter send failures/retry được quan sát khi backend outage.
- [ ] Queue size/capacity và memory/disk được ghi nhận theo thời gian.
- [ ] Đã xác định hành vi khi queue gần/full và tầng trả lỗi/refuse.
- [ ] Backend được khôi phục và queue drain có thể đo được.
- [ ] Marker test được đối chiếu ở backend; record thiếu/trùng được phân loại.
- [ ] Đã phân biệt backend outage với Collector outage.
- [ ] Nếu bật persistent queue, đã xác minh volume và restart behavior.
- [ ] Đã ghi runbook, retry window, queue capacity và giới hạn lab.
- [ ] App không bị làm lỗi ngoài phạm vi thử nghiệm và mọi thành phần lab đã trở lại healthy.

## 19. Bài tập mở rộng

### Bài tập 1 — Thay đổi batch size

Chạy lại backend outage với `send_batch_size` thấp hơn và cao hơn. So sánh số request trong queue, payload size, export throughput và memory. Giải thích vì sao queue tính theo batch không thể dùng trực tiếp làm số spans bị giữ.

### Bài tập 2 — Thay đổi số exporter consumers

Tăng `num_consumers` từng bước khi backend khỏe nhưng queue còn backlog. Theo dõi backend latency, throttling, queue drain rate và CPU. Xác định điểm mà tăng worker không còn cải thiện throughput.

### Bài tập 3 — Retry window

So sánh một outage ngắn hơn retry window với outage dài hơn retry window. Kiểm tra queue/persistent storage còn giữ record không và exporter có tiếp tục retry không. Ghi rõ default retry duration của Collector version đang chạy; không giả định mọi version có cùng default.

### Bài tập 4 — Persistent và in-memory queue

Chạy cùng kịch bản với hai cấu hình. Restart Collector khi queue có dữ liệu và so sánh record còn lại. Xác định vai trò của volume mount, storage extension, queue capacity và retry policy.

### Bài tập 5 — Tách signal pipelines

Tạo tải logs lớn trong khi traces/metrics ở mức bình thường. Quan sát liệu pipeline logs có ảnh hưởng đến memory/CPU/queue của các signal khác trong cùng Collector process. Đề xuất khi nào cần tách Collector pool.

## 20. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Dừng cả Collector khi muốn thử backend outage | Không kiểm tra được exporter queue | Chỉ dừng backend, giữ Collector hoạt động |
| Chỉ nhìn app HTTP 200 | Không biết backend có nhận telemetry không | Kiểm tra Collector queue/retry và query backend |
| Nghĩ SDK luôn retry khi backend down | Bỏ qua acknowledgement boundary | Xác định Collector đã nhận/enqueue batch hay chưa |
| Tạo tải không giới hạn | Làm cạn memory/disk lab và gây sự cố ngoài ý muốn | Tăng tải từng đợt, đặt stop condition |
| Tăng queue vô hạn | Backlog tiêu thụ tài nguyên và recovery kéo dài | Queue hữu hạn, capacity plan và alert |
| Dùng `docker compose down -v` trong persistent queue test | Xóa volume chứa queue | Chỉ restart service/container; bảo vệ volume |
| Queue không drain sau backend recovery | Arrival rate ≥ service rate hoặc backend vẫn throttle | Tính drain rate và kiểm tra downstream capacity |
| Đếm spans bằng số requests | Kết luận sai vì một request có nhiều spans | Đối chiếu marker và Trace ID, không giả định 1:1 |
| Coi metric points là từng request | Metric aggregation gộp nhiều observations | Kiểm tra temporality, aggregation và histogram count |
| Chỉ kiểm tra traces | Bỏ sót logs/metrics có queue và exporter khác | Xác minh cả ba signals |

## 21. Phiếu ghi kết quả lab

Sau khi thực hiện, ghi lại các thông tin sau trong báo cáo thực hành:

| Trường | Giá trị cần ghi |
|---|---|
| Java agent/SDK version | Version thực tế |
| Collector version/distribution | Version thực tế |
| Backend version/endpoint | Môi trường lab |
| Queue type | In-memory hoặc persistent storage |
| Queue capacity | Số request/batch đã cấu hình |
| Retry policy | Initial/max interval và thời hạn retry thực tế |
| Backend outage duration | Thời gian dừng backend |
| Peak queue utilization | Phần trăm cao nhất |
| Peak memory/disk | Mức cao nhất và giới hạn |
| Queue drain time | Thời gian trở về baseline |
| Missing/duplicate records | Số lượng và tầng nguyên nhân |
| Recovery action | Hành động đã thực hiện |
| Lessons learned | Thay đổi cần làm trước production |

Không điền số liệu ước lượng thay cho quan sát. Nếu metric không có trong Collector version, ghi rõ “không được expose” và dùng log/diagnostic tương ứng; không tự tạo giá trị.

Diễn tập backend outage cho thấy Collector queue/retry có thể hấp thụ gián đoạn ngắn nhưng không tạo ra capacity vô hạn. Khi queue đầy, acknowledgement boundary quyết định tầng nào còn giữ dữ liệu; khi backend phục hồi, service rate phải lớn hơn ingest rate thì backlog mới giảm. Phân biệt rõ backend outage và Collector outage, theo dõi memory/disk cùng queue, rồi xác minh traces/metrics/logs ở đích là cách kiểm tra toàn bộ đường export thay vì chỉ nhìn trạng thái health của từng process.
