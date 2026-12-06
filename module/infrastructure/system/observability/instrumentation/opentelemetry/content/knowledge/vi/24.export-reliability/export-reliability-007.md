# Áp lực ngược (backpressure) và hành vi từ chối tiếp nhận

Backpressure xảy ra khi một thành phần trong đường telemetry xử lý chậm hơn tốc độ dữ liệu đi vào. Thay vì tiếp tục nhận dữ liệu đến khi hết bộ nhớ, hệ thống có thể làm chậm upstream, tạm thời từ chối batch hoặc đưa dữ liệu vào queue có giới hạn. Cách xử lý quyết định ứng dụng có thể retry hay không, dữ liệu có bị mất hay không và sự cố ở Collector có lan ngược đến ứng dụng hay không.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, ứng dụng Java/Spring Boot gửi traces, metrics và logs qua OTLP đến Collector. Bài này giải thích backpressure từ backend ngược về receiver và SDK; phân biệt refusal, retry, partial success và intentional drop; phân tích sending queue, `block_on_overflow`, `memory_limiter`, Java SDK queue, giới hạn của Prometheus/filelog pull sources; và hướng dẫn đo capacity, phát hiện overload, kiểm thử cùng lựa chọn chính sách giảm tải.

## 1. Backpressure là gì?

Backpressure là tín hiệu cho biết consumer không thể tiếp nhận dữ liệu nhanh như producer đang gửi. Tín hiệu này có thể khiến producer tạm dừng, giảm tốc độ hoặc thử lại sau một khoảng chờ. Trong một pipeline telemetry, consumer thường là exporter hoặc processor ở phía sau; producer là receiver hoặc component ở phía trước.

Ví dụ đường đi:

```mermaid
flowchart LR
    A[Java SDK / Agent] --> B[OTLP receiver]
    B --> C[Processors]
    C --> D[Exporter queue]
    D --> E[Backend]
    E -. slow / unavailable .-> D
    D -. queue full / refusal .-> C
    C -. error or blocked call .-> B
    B -. retryable response .-> A
```

Khi backend chậm, exporter gửi batch chậm hơn tốc độ nhận. Queue tăng dần. Khi queue gần hoặc chạm giới hạn, exporter có thể từ chối batch hoặc chặn caller tùy cấu hình. Nếu lỗi được truyền ngược qua receiver và giao thức hỗ trợ retry, SDK có thể gửi lại sau. Nếu nguồn không retry, dữ liệu có thể mất.

Backpressure không tự động bảo đảm không mất dữ liệu. Nó chỉ tạo cơ hội điều tiết tốc độ; kết quả còn phụ thuộc queue capacity, retry policy, thời gian timeout, giao thức và khả năng lưu trữ của từng thành phần.

## 2. Phân biệt refusal, retry, drop và partial success

Các trạng thái này có ý nghĩa khác nhau và cần được theo dõi riêng:

| Trạng thái | Ý nghĩa | Khả năng giữ dữ liệu |
|---|---|---|
| Backpressure | Consumer báo upstream giảm tốc hoặc chờ | Có thể giữ nếu upstream hỗ trợ retry/buffer |
| Refusal | Consumer không nhận batch tại thời điểm đó | Có thể retry nếu lỗi được phân loại tạm thời |
| Retry | Gửi lại batch sau lỗi tạm thời hoặc timeout | Có thể giao lại, nhưng cần kiểm soát duplicate |
| Intentional drop | Chính sách chủ động loại dữ liệu, ví dụ filter hoặc sampling | Dữ liệu bị loại theo thiết kế |
| Queue overflow drop | Queue đầy và implementation/chính sách loại batch | Dữ liệu có thể mất |
| Partial success | Một phần records được chấp nhận, phần còn lại bị từ chối | Client không nên retry toàn bộ request vì phần đã nhận có thể bị duplicate |
| Permanent failure | Lỗi không thể giải quyết bằng retry, ví dụ cấu hình/auth sai | Cần sửa nguyên nhân; retry mù chỉ làm tăng tải |

Không gộp tất cả thành một chỉ số “export error”. Cần phân biệt dữ liệu bị từ chối tạm thời, dữ liệu bị loại có chủ đích và dữ liệu đã mất do queue/timeout.

## 3. Tốc độ vào, tốc độ xử lý và thời gian đầy queue

Gọi:

- \(\lambda\): tốc độ dữ liệu đi vào queue, tính bằng items/giây, requests/giây hoặc bytes/giây.
- \(\mu\): tốc độ consumer xử lý và giải phóng queue, cùng đơn vị với \(\lambda\).
- \(Q\): dung lượng queue còn trống, theo cùng đơn vị.

Nếu \(\lambda > \mu\), backlog tăng xấp xỉ \(\lambda - \mu\). Thời gian để lấp đầy queue còn trống có thể ước lượng:

\[
T_{full} \approx \frac{Q}{\lambda - \mu}
\]

Ví dụ: queue còn chỗ cho 60.000 items, ingest 8.000 items/s và exporter chỉ gửi được 6.000 items/s. Backlog tăng 2.000 items/s, nên queue có thể đầy sau khoảng 30 giây nếu tốc độ không đổi.

Khi backend phục hồi, nếu exporter xử lý được \(\mu > \lambda\), thời gian drain backlog \(B\) ước lượng:

\[
T_{drain} \approx \frac{B}{\mu - \lambda}
\]

Đây là mô hình đơn giản. Batch size, kích thước payload, retries, nhiều consumers, burst và throttling làm tốc độ thay đổi. Dùng nó để ước lượng ban đầu, sau đó đo queue thực tế.

## 4. Backpressure trong Collector đi qua những đâu?

Một đường OTLP push điển hình gồm:

1. Java SDK/agent tạo và export batch.
2. OTLP receiver nhận request và chuyển telemetry vào pipeline.
3. Processors xử lý, làm giàu, lọc hoặc gom batch.
4. Exporter queue giữ batch chờ gửi.
5. Exporter gửi đến backend và xử lý retry.

Khi backend không nhận dữ liệu, exporter có thể retry. Queue giữ backlog trong giới hạn. Nếu queue đầy, exporter helper có thể trả lỗi về consumer hoặc chặn lời gọi tùy cấu hình. Lỗi có thể truyền về receiver; receiver ánh xạ thành phản hồi transport để client quyết định retry. Cách ánh xạ status cụ thể phụ thuộc receiver, transport và phiên bản Collector.

Backpressure có thể dừng ở bất kỳ ranh giới nào:

- SDK queue đầy trước khi request được gửi.
- OTLP receiver từ chối request.
- Processor từ chối dữ liệu do memory pressure hoặc lỗi xử lý.
- Exporter queue đầy.
- Exporter retry hết thời gian hoặc gặp lỗi vĩnh viễn.

Hãy tìm điểm đầu tiên có dấu hiệu refused, enqueue failure, timeout hoặc queue growth. Chỉ nhìn lỗi backend sẽ không cho biết dữ liệu đã được nhận và giữ ở đâu.

## 5. Exporter sending queue và block_on_overflow

Exporter helper có thể dùng sending queue để tách tốc độ nhận batch khỏi tốc độ gửi đến backend. Queue có giới hạn; khi queue đầy, hành vi phụ thuộc cấu hình và component/version.

Ví dụ minh họa:

```yaml
exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    sending_queue:
      enabled: true
      queue_size: 2000
      block_on_overflow: false
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 300s
```

Ý nghĩa:

- `queue_size` giới hạn sức chứa queue theo đơn vị/sizer mà exporter helper version đó sử dụng.
- `block_on_overflow: false` thường khiến thao tác enqueue trả lỗi khi queue không còn chỗ, để upstream có thể nhận biết batch chưa được chấp nhận.
- `block_on_overflow: true` có thể chặn caller cho đến khi có chỗ trong queue, tạo backpressure trực tiếp lên pipeline phía trước.
- `retry_on_failure` điều khiển retry cho các lỗi được xem là tạm thời.

Xác nhận các field được hỗ trợ trong exporter helper/version đang triển khai. Không phải mọi exporter custom đều có cùng queue behavior hoặc cùng đơn vị `queue_size`.

### 5.1. Chọn block hay reject

| Chính sách | Lợi ích | Rủi ro |
|---|---|---|
| Reject khi queue đầy | Trả lỗi nhanh, không giữ caller bị chặn quá lâu | Phụ thuộc upstream retry; nguồn không retry có thể mất dữ liệu |
| Block khi queue đầy | Truyền áp lực ngược qua pipeline, tránh nhận thêm batch khi chưa có chỗ | Có thể làm tăng latency, giữ goroutine/request và dồn áp lực lên receiver |
| Drop khi overflow theo policy | Giữ độ trễ và tài nguyên có giới hạn | Mất telemetry; cần đếm và cảnh báo rõ ràng |

Không có lựa chọn tốt cho mọi topology. Với OTLP push, reject có thể cho SDK cơ hội retry nếu transport status được phân loại retryable. Với nguồn pull hoặc nguồn không retry, cần cân nhắc queue, buffer ở upstream hoặc chấp nhận chính sách drop có giám sát.

## 6. Retry và backoff

Retry hữu ích khi lỗi có tính tạm thời như timeout, connection reset hoặc backend trả trạng thái quá tải. Backoff làm giãn khoảng thời gian giữa các lần thử để tránh hàng nghìn clients cùng retry liên tục.

Ví dụ:

```yaml
exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 300s
```

Các giá trị là ví dụ. Chọn retry window theo thời gian outage có thể chịu, queue capacity và chính sách mất dữ liệu. Nếu `max_elapsed_time` hết hạn, batch không được gửi thành công có thể bị loại khỏi retry path theo semantics của component.

### 6.1. Retry không sửa lỗi vĩnh viễn

Các lỗi như endpoint sai, DNS cấu hình sai, certificate không tin cậy, authentication bị từ chối hoặc payload không hợp lệ thường không tự hết khi chờ. Retry lặp lại chỉ làm tăng tải và log noise. Cần phân loại lỗi:

- Retryable: timeout, backend tạm unavailable, rate limit hoặc lỗi mạng có thể hồi phục.
- Non-retryable: lỗi cấu hình, protocol mismatch, authentication/authorization sai hoặc payload không được hỗ trợ.

Status code và retry behavior cụ thể phụ thuộc OTLP transport, exporter và phiên bản. Với HTTP/gRPC, đọc status thực tế cùng retry metadata; không suy luận chỉ từ thông báo lỗi tổng quát.

### 6.2. Backoff, jitter và retry storm

Nếu nhiều ứng dụng cùng retry theo một lịch cố định, chúng có thể đồng loạt gửi lại khi backend vừa phục hồi. Exponential backoff và jitter giúp phân tán lần retry. Giới hạn thời gian retry và số batch đang chờ để tránh retry storm biến outage ngắn thành outage dài.

## 7. OTLP response: retryable errors và partial success

OTLP định nghĩa cách client và receiver trao đổi kết quả export. Client có thể retry một số lỗi tạm thời theo quy tắc của protocol và implementation. Ví dụ thường gặp là gRPC `UNAVAILABLE` hoặc các HTTP status như `429`, `502`, `503`, `504`; cần tuân theo OTLP specification và hành vi của exporter version cụ thể.

Partial success là trường hợp receiver đã chấp nhận một phần telemetry và báo số lượng records bị từ chối trong response. Client không nên gửi lại toàn bộ request như một retry thông thường, vì các records đã được chấp nhận có thể bị ghi trùng. Hãy theo dõi rejected counts và error message của partial success.

Các điểm cần nhớ:

- Retry chỉ phù hợp khi response cho biết request chưa được xử lý thành công theo semantics của transport.
- Partial success không giống request thất bại hoàn toàn.
- Nếu response không rõ hoặc kết nối đứt sau khi server đã nhận dữ liệu, retry có thể tạo duplicate.
- Exporter retry không tạo exactly-once guarantee.

## 8. Java SDK có queue riêng trước Collector

Java OpenTelemetry SDK thường dùng `BatchSpanProcessor` để gom spans bất đồng bộ trước khi gọi exporter. Vì vậy có ít nhất hai tầng buffering khác nhau:

1. Queue trong SDK của ứng dụng, trước khi OTLP request được gửi.
2. Sending queue trong Collector exporter, sau khi receiver đã nhận dữ liệu.

Ví dụ cấu hình Java agent/SDK bằng environment variables thường có các thuộc tính liên quan đến queue size, export batch size, schedule delay và export timeout. Tên và khả năng cấu hình phụ thuộc SDK/agent version.

Khi SDK queue đầy, spans mới có thể bị drop thay vì chặn request nghiệp vụ, tùy processor implementation. Khi Collector từ chối OTLP request, exporter ở SDK có thể retry theo OTLP rules nhưng queue SDK vẫn có giới hạn. Do đó, queue ở Collector không thể bảo vệ spans đã bị drop trước khi rời khỏi ứng dụng.

### 8.1. Theo dõi cả hai phía

Kiểm tra:

- SDK exporter failures và timeout.
- BatchSpanProcessor queue/drop behavior theo SDK version.
- OTLP receiver refused counts tại Collector.
- Collector exporter queue size/capacity và enqueue failures.
- Backend ingest rate và error rate.

Nếu Collector không thấy request nào nhưng ứng dụng báo span drops, có thể điểm nghẽn nằm ở SDK queue hoặc exporter trước Collector. Nếu receiver đã nhận nhưng exporter queue tăng, điểm nghẽn nằm phía sau receiver.

## 9. memory_limiter và backpressure từ áp lực RAM

`memory_limiter` bảo vệ Collector khi bộ nhớ tiến gần ngưỡng. Khi vượt ngưỡng soft limit, processor có thể từ chối tạm thời dữ liệu để tạo backpressure về receiver. Điều này khác với filter drop: mục tiêu là giảm tải tạm thời, không phải loại dữ liệu theo chính sách nghiệp vụ.

Ví dụ:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1400
    spike_limit_mib: 300

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
```

Đặt memory limiter sớm trong mỗi pipeline cần bảo vệ. Giá trị phải thấp hơn memory limit container đủ để chừa headroom cho runtime, network buffers, queues và cấp phát tạm thời. Khi processor từ chối, upstream chỉ có thể giữ dữ liệu nếu receiver/client hỗ trợ retry hoặc buffer.

Không tăng giới hạn bộ nhớ vượt quá capacity container để làm mất dấu refused data. Khi process bị OOMKilled, queue trong RAM và batch đang xử lý có thể mất hoàn toàn.

## 10. Batch processor không phải durable queue

`batch` processor gom records theo timeout hoặc kích thước để giảm overhead export. Dữ liệu chờ batch thường nằm trong bộ nhớ. Nó không tự lưu bền vững qua restart và không thay thế exporter sending queue.

```yaml
processors:
  batch:
    timeout: 5s
    send_batch_size: 1024
    send_batch_max_size: 2048
```

Batch lớn có thể cải thiện hiệu quả network nhưng làm tăng thời gian chờ và bộ nhớ. Khi exporter phía sau chậm, batch có thể tiếp tục tích lũy hoặc bị từ chối tùy pipeline và queue behavior. Cần theo dõi batch latency cùng queue, không chỉ số lượng records.

## 11. Pull receivers không truyền backpressure giống OTLP push

Không phải mọi receiver đều có producer có thể retry một request bị từ chối.

### 11.1. Prometheus receiver

Prometheus receiver chủ động scrape endpoint. Nếu Collector hoặc pipeline không xử lý kịp, lần scrape có thể timeout hoặc thất bại. Collector có thể thử lại ở chu kỳ scrape tiếp theo, nhưng không có cùng semantics với việc SDK push lại một OTLP request cụ thể.

Metrics dạng cumulative counters/histograms có thể giữ tổng tích lũy giữa các lần scrape nếu target vẫn chạy và exporter/backend xử lý đúng. Tuy nhiên, gauge chỉ phản ánh giá trị tại thời điểm scrape; metrics từ target ngắn hạn có thể biến mất trước lần scrape tiếp theo. Không giả định scrape thất bại luôn được phục hồi hoàn toàn.

### 11.2. Filelog receiver

Filelog đọc file nguồn. Khi pipeline downstream chậm, tốc độ đọc có thể bị chậm lại theo hành vi receiver/operator và storage. Nhưng ứng dụng vẫn tiếp tục ghi file. Vì vậy, file retention và rotation quyết định liệu Collector có thể đọc bù backlog sau khi phục hồi hay không.

Nếu file cũ bị xóa hoặc rotate trước khi Collector đọc đến, dữ liệu có thể mất. Checkpoint lưu offset đọc; nó không tự bảo đảm source log files còn tồn tại hoặc các batch đã đọc được export thành công.

### 11.3. So sánh

| Nguồn | Cách nhận | Backpressure có thể tác động | Rủi ro chính |
|---|---|---|---|
| OTLP push | App gửi request | Trả lỗi/chặn request; SDK có thể retry | SDK queue đầy hoặc retry hết hạn |
| Prometheus scrape | Collector pull theo lịch | Scrape chậm hoặc thất bại; thử ở chu kỳ sau | Mất điểm đo giữa các lần scrape, target ngắn hạn biến mất |
| Filelog | Collector đọc file | Reader có thể chậm lại; backlog ở source file | Rotation/xóa file trước khi đọc bù |

## 12. Queue capacity và đơn vị đo

`queue_size` không phải lúc nào cũng có cùng đơn vị. Một số exporter helper hỗ trợ sizer theo requests, items hoặc bytes; mặc định và khả năng cấu hình phụ thuộc version. Trước khi tính dung lượng, xác định queue đang đếm request, telemetry items hay bytes.

Nếu queue đếm requests, hai request có thể có kích thước payload rất khác nhau. Nếu queue đếm items, kích thước mỗi span/log/metric point vẫn khác nhau. Queue theo bytes gần với storage sizing hơn nhưng cần component hỗ trợ.

Đo các đại lượng:

- Queue size hiện tại và capacity.
- Enqueue failures/refused batches.
- Số exporter consumers và throughput mỗi consumer.
- Kích thước batch trung bình/peak.
- Tốc độ ingest và export.
- Thời gian queue ở trạng thái đầy hoặc gần đầy.

Không tăng queue size chỉ để trì hoãn cảnh báo. Nếu \(\lambda > \mu\) kéo dài, queue lớn hơn chỉ kéo dài thời gian trước khi đầy và tăng RAM/disk cần thiết.

## 13. Phân biệt exporter queue, retry queue và persistent queue

Các thuật ngữ này thường bị dùng lẫn:

| Cơ chế | Chức năng | Có bền qua restart? |
|---|---|---|
| Sending queue trong RAM | Chờ exporter consumer xử lý batch | Không |
| Retry của exporter | Thử lại batch khi gửi gặp lỗi tạm thời | Không tự bền; phụ thuộc queue giữ batch và lifecycle |
| Persistent sending queue | Lưu batch trong storage extension | Có thể, nếu component/storage/version hỗ trợ và volume tồn tại |
| SDK batch queue | Chờ exporter ở phía ứng dụng | Thường không bền qua process restart |
| Batch processor buffer | Gom records trước exporter | Thường không bền qua restart |

Persistent queue chỉ bảo vệ batch đã được ghi vào storage. Nó không bảo vệ dữ liệu còn trong SDK, receiver, processor hoặc batch buffer trước điểm enqueue.

## 14. Backpressure có thể lan ngược và gây cascade

Nếu Collector chặn hoặc từ chối request, ứng dụng có thể retry. Nhiều ứng dụng retry cùng lúc có thể làm Collector và backend quá tải hơn. Nếu ứng dụng cũng bị chặn bởi export đồng bộ, latency nghiệp vụ có thể tăng.

Một chuỗi cascade thường gặp:

1. Backend chậm, exporter send latency tăng.
2. Collector queue tăng và gần đầy.
3. Exporter từ chối hoặc block enqueue.
4. OTLP receiver chậm phản hồi hoặc trả lỗi.
5. SDK retry và giữ batch trong queue riêng.
6. Nhiều app cùng retry, tạo burst khi backend vừa phục hồi.
7. CPU, memory và network tiếp tục tăng.

Giảm cascade bằng:

- Exponential backoff có jitter và retry window hữu hạn.
- Queue capacity có giới hạn, theo dõi saturation.
- Scale Collector/backend theo throughput đo được.
- Rate limiting hoặc load shedding có chủ đích.
- Sampling/filter policy được thiết kế trước, không thêm trong lúc incident một cách tùy tiện.
- Tách telemetry traffic khỏi request path nghiệp vụ khi có thể.

## 15. Intentional load shedding và data priority

Khi hệ thống quá tải kéo dài, có thể cần giảm dữ liệu nhận vào. Load shedding là quyết định có chủ đích, cần ưu tiên loại dữ liệu ít giá trị hơn và giữ lại dữ liệu quan trọng.

Ví dụ chính sách có thể cân nhắc:

- Giảm tỷ lệ trace sampling cho traffic thành công thông thường.
- Giữ tỷ lệ cao hơn cho errors hoặc latency bất thường nếu sampling architecture hỗ trợ.
- Loại health-check spans có tần suất lớn nếu chúng không phục vụ mục tiêu giám sát.
- Giảm debug logs trước khi giảm error/audit logs.
- Loại metric series có cardinality bất thường sau khi xác định nguồn tạo ra chúng.

Không dùng một filter rộng để loại toàn bộ spans/logs khi queue đầy. Filter là policy xử lý dữ liệu, không phải cơ chế backpressure tự động. Ghi nhận rõ số lượng bị loại, điều kiện và thời gian áp dụng.

## 16. Theo dõi backpressure và refusal

Theo dõi internal telemetry của Collector, ứng dụng và backend. Tên metric thay đổi theo phiên bản, nhưng các nhóm cần có gồm:

| Nhóm metric/log | Ý nghĩa |
|---|---|
| Receiver accepted/refused items | Dữ liệu được nhận hoặc từ chối tại receiver |
| Processor refused/dropped items | Dữ liệu bị processor từ chối hoặc loại |
| Exporter queue size/capacity | Mức sử dụng queue và khoảng trống còn lại |
| Exporter enqueue failures | Batch không được đưa vào queue |
| Exporter send failures/retries | Lỗi gửi và số lần thử lại |
| Exporter send latency | Thời gian gửi đến backend |
| Memory limiter refusals | Áp lực bộ nhớ gây từ chối |
| SDK export failures/dropped spans | Tình trạng export ở phía ứng dụng |
| Backend ingest/rejection rate | Khả năng tiếp nhận thực tế của backend |

Một số Collector versions expose các metric names có tiền tố như `otelcol_receiver_refused_*`, `otelcol_processor_refused_*`, `otelcol_exporter_queue_size`, `otelcol_exporter_queue_capacity` hoặc `otelcol_exporter_enqueue_failed_*`. Xác nhận metric names trong phiên bản đang chạy và không hard-code dashboard trước khi kiểm tra scrape output.

### 16.1. Alert nên tập trung vào xu hướng

Alert hữu ích gồm:

- Queue utilization vượt ngưỡng trong một khoảng thời gian.
- Queue tăng liên tục dù backend đang healthy.
- Enqueue failures hoặc refused items lớn hơn zero kéo dài.
- Exporter retry/send failures tăng đột biến.
- Memory limiter từ chối dữ liệu thường xuyên.
- SDK export failures hoặc dropped spans tăng.
- Backend ingest thấp hơn tổng ingest ở Collector.

Một spike ngắn có thể là burst bình thường. Kết hợp threshold, duration và tốc độ tăng để tránh alert nhiễu.

## 17. Ví dụ cấu hình Collector có backpressure controls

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
    limit_mib: 1400
    spike_limit_mib: 300
  batch:
    timeout: 5s
    send_batch_size: 1024
    send_batch_max_size: 2048

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    sending_queue:
      enabled: true
      queue_size: 2000
      block_on_overflow: false
    retry_on_failure:
      enabled: true
      initial_interval: 5s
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
```

Đây là cấu hình minh họa. Cần kiểm tra `block_on_overflow`, queue sizing, retry settings và các field khác được exporter helper/version hỗ trợ. Chọn `limit_mib` thấp hơn container memory limit và dành headroom. Cấu hình queue chỉ trì hoãn saturation nếu backend throughput vẫn thấp hơn ingest lâu dài.

## 18. Quy trình điều tra khi Collector bắt đầu từ chối dữ liệu

1. Xác định signal bị ảnh hưởng: traces, metrics hay logs.
2. Xác định refusal xuất hiện ở SDK, receiver, processor hay exporter queue.
3. Kiểm tra backend latency, error rate, rate limit và network.
4. So sánh ingest rate với export rate.
5. Kiểm tra queue size/capacity và xu hướng backlog.
6. Kiểm tra CPU, memory, GC, memory limiter và disk I/O.
7. Phân loại lỗi retryable hay permanent; sửa endpoint/TLS/auth nếu cần.
8. Kiểm tra SDK retry/backoff và queue ở phía ứng dụng.
9. Với Prometheus/filelog, kiểm tra scrape failures, file backlog, rotation và retention.
10. Chọn hành động: phục hồi backend, tăng capacity, điều chỉnh consumers/queue hoặc load shed có chủ đích.
11. Theo dõi queue drain sau khi phục hồi; không kết luận xong khi queue còn tăng.
12. Đối chiếu dữ liệu backend để xác định gap, duplicate hoặc partial success.

Không restart Collector liên tục như phản xạ đầu tiên. Restart có thể xóa queue RAM, batch buffers và sampling state, khiến backlog hoặc mất dữ liệu nghiêm trọng hơn.

## 19. Kiểm thử backpressure trước production

Kiểm thử trong staging với tải đại diện:

| Kịch bản | Điều cần quan sát |
|---|---|
| Backend chậm dần | Export latency và queue tăng ra sao |
| Backend trả rate limit | Client/exporter có backoff đúng không |
| Backend ngắt ngắn | Retry và queue có phục hồi không |
| Queue đầy | Block hay refusal xảy ra đúng cấu hình không |
| Memory pressure | memory_limiter từ chối và upstream phản ứng thế nào |
| OTLP client retry | Có retry batch và có duplicate không |
| Partial success | Client không retry toàn bộ request đã được chấp nhận một phần |
| Prometheus target chậm | Scrape failures và metric gaps ra sao |
| Filelog backlog | Receiver đọc bù được trước khi source files rotate/xóa không |
| Collector restart | Queue/checkpoint state nào còn, state nào mất |

Trong từng thử nghiệm, ghi lại accepted/refused/dropped counts, queue utilization, retry rate, CPU/RAM/disk và dữ liệu thực tế ở backend. Dùng giới hạn tải và môi trường có thể khôi phục; không cố tình làm đầy production queue hoặc disk.

## 20. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Queue tăng liên tục | Ingest rate lớn hơn exporter throughput | Khôi phục/scale backend, tăng capacity hoặc giảm tải có chủ đích |
| Queue đầy nhưng không thấy retry | Client không retry status hoặc lỗi bị phân loại permanent | Kiểm tra OTLP response/status và SDK exporter behavior |
| Ứng dụng latency tăng khi Collector chậm | Overflow policy block hoặc export đồng bộ | Kiểm tra block_on_overflow và SDK processing model |
| Spans mất trước khi đến Collector | SDK batch queue đầy hoặc exporter lỗi hết retry | Theo dõi queue/drop/export failures phía ứng dụng |
| Receiver refused tăng | Memory limiter, queue downstream hoặc payload/protocol issue | Xác định nguồn refusal và sửa bottleneck |
| Partial success làm mất một phần telemetry | Receiver từ chối một phần records | Theo dõi rejected counts/error message; không retry toàn bộ batch |
| Prometheus có metric gap | Scrape timeout hoặc target biến mất giữa các lần scrape | Điều chỉnh scrape interval/timeout và target availability |
| Filelog backlog mất sau rotation | Source file bị xóa trước khi Collector đọc bù | Tăng retention, theo dõi backlog và checkpoint |
| Retry storm sau backend recovery | Nhiều clients retry đồng bộ | Dùng backoff/jitter và giới hạn retry |
| Restart làm queue mất | Queue chỉ nằm trong RAM | Cấu hình persistent queue nếu component hỗ trợ |

## 21. Quy trình thiết kế backpressure policy

1. Xác định nguồn dữ liệu và khả năng retry/buffering của từng receiver.
2. Đo ingest rate, export rate, burst và payload size.
3. Đặt queue capacity có giới hạn theo đơn vị thực tế.
4. Chọn block hay reject khi queue đầy theo latency và reliability requirements.
5. Cấu hình retry/backoff cho lỗi tạm thời và timeout hữu hạn.
6. Đặt memory_limiter sớm để bảo vệ Collector.
7. Chọn persistent queue nếu cần chịu restart và exporter hỗ trợ.
8. Thiết kế load shedding riêng, có điều kiện và có counters.
9. Theo dõi SDK, receiver, processor, exporter và backend để tìm điểm từ chối đầu tiên.
10. Kiểm thử backend outage, queue full, memory pressure, partial success và recovery.
11. Xác định SLO về telemetry loss, delay và backlog drain.
12. Tài liệu hóa hành động vận hành khi queue vượt ngưỡng.

## 22. Những điểm cần ghi nhớ

- Backpressure cho upstream biết consumer đang quá tải; nó không tự bảo đảm telemetry không mất.
- Refusal, retry, partial success và intentional drop là các trạng thái khác nhau.
- Khi ingest rate lớn hơn export rate, queue tăng; queue lớn chỉ trì hoãn saturation nếu mất cân bằng kéo dài.
- `block_on_overflow` có thể chặn upstream; reject trả lỗi để upstream xử lý/retry, tùy exporter helper/version.
- Retry/backoff phù hợp với lỗi tạm thời; lỗi cấu hình/auth/TLS cần sửa nguyên nhân.
- OTLP partial success không nên được retry như một request thất bại hoàn toàn.
- Java SDK có queue riêng trước Collector; queue Collector không bảo vệ spans đã bị drop ở SDK.
- Prometheus pull và filelog không có backpressure semantics giống OTLP push; cần quản lý scrape interval, source retention và rotation.
- `memory_limiter` từ chối tạm thời để bảo vệ RAM; nó khác filter loại dữ liệu có chủ đích.
- Batch buffer và queue RAM không bền qua restart; persistent queue chỉ giữ batch đã ghi storage.
- Theo dõi queue size/capacity, refused/enqueue failures, retries, memory và backend ingest để xác định bottleneck.
- Kiểm thử overload và recovery trong staging; không dùng restart liên tục để xử lý queue đang tăng.
