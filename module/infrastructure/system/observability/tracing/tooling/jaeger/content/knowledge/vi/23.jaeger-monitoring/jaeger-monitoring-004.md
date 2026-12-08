# Lỗi xuất dữ liệu, độ đầy hàng đợi và dấu hiệu mất span

Một trace có thể được ứng dụng tạo ra và Jaeger nhận qua OTLP nhưng vẫn không xuất hiện trong giao diện. Nguyên nhân có thể nằm ở sampling, receiver từ chối dữ liệu, processor loại span, exporter không ghi được storage, hàng đợi bị đầy hoặc dữ liệu đã ghi nhưng chưa thể tìm kiếm. Muốn xác định điểm mất dữ liệu, cần quan sát từng chặng của pipeline thay vì chỉ nhìn số request OTLP thành công.

Trong Jaeger v2, các thành phần receiver, processor, exporter và storage chạy trên nền OpenTelemetry Collector. Các metric nội bộ của Collector giúp theo dõi số span được nhận, bị từ chối, bị loại, được gửi và bị lỗi khi export. Kết hợp chúng với độ đầy queue, log lỗi, consumer lag Kafka và khả năng truy vấn trace sẽ giúp phân biệt backpressure với mất dữ liệu thực sự.

## 1. Theo dõi đường đi của span

Một đường ingest điển hình:

~~~text
Ứng dụng / OpenTelemetry SDK
          |
          | OTLP export
          v
Jaeger v2 receiver
          |
          v
Processor pipeline
          |
          v
Exporter queue
          |
          v
Storage exporter
          |
          v
Elasticsearch / OpenSearch / backend khác
          |
          v
Jaeger Query
~~~

Mỗi chặng có thể từ chối, loại, trì hoãn hoặc ghi dữ liệu không thành công:

- SDK có thể không lấy mẫu trace, queue phía client đầy hoặc batch chưa được flush.
- Receiver có thể từ chối request vì payload không hợp lệ, quá tải hoặc shutdown.
- Processor có thể loại span theo filter hoặc sampling policy.
- Exporter queue có thể đầy, không nhận thêm batch hoặc giữ batch chờ retry.
- Storage có thể trả lỗi mạng, lỗi xác thực, HTTP 429, lỗi 5xx hoặc từ chối document do mapping.
- Query có thể đọc backend khác, tìm sai khoảng thời gian hoặc chưa thấy document do refresh interval.

Do đó, “không thấy trace trong UI” chưa đủ để kết luận exporter làm mất span. Trước hết phải xác định span đã đến receiver hay chưa và đã đi qua processor nào.

## 2. Các metric quan trọng của OpenTelemetry Collector

Jaeger v2 có thể xuất metric nội bộ của Collector qua telemetry endpoint để Prometheus scrape. Các tên phổ biến dưới đây thuộc bộ metric Collector; tên, nhãn và mức chi tiết có thể thay đổi theo phiên bản hoặc cấu hình telemetry. Hãy kiểm tra endpoint `/metrics` thực tế của bản Jaeger đang chạy trước khi viết dashboard hoặc alert.

| Metric | Ý nghĩa | Dùng để phát hiện |
| --- | --- | --- |
| `otelcol_receiver_accepted_spans` | Số span receiver chấp nhận | Lưu lượng ingest đã vào pipeline |
| `otelcol_receiver_refused_spans` | Số span receiver từ chối | Lỗi ở ingress hoặc receiver quá tải |
| `otelcol_processor_dropped_spans` | Số span processor loại | Filter/sampling hoặc processor drop |
| `otelcol_exporter_sent_spans` | Số span exporter gửi thành công | Output đã được exporter xác nhận |
| `otelcol_exporter_send_failed_spans` | Số span export thất bại | Backend hoặc đường truyền có lỗi |
| `otelcol_exporter_enqueue_failed_spans` | Số span không enqueue được | Queue đầy hoặc không thể nhận batch |
| `otelcol_exporter_queue_size` | Mức sử dụng queue | Queue đang tích lũy dữ liệu |
| `otelcol_exporter_queue_capacity` | Sức chứa queue | Mẫu số để tính tỷ lệ đầy |

Một số exporter hoặc phiên bản Collector có thể không phát tất cả metric trên. Nếu queue không được bật, metric queue có thể không tồn tại. Nếu exporter dùng cơ chế async riêng, metric gửi thành công có thể phản ánh enqueue/flush theo semantics của component; cần đọc tài liệu của exporter trước khi diễn giải.

Metric dạng counter cần được quan sát bằng `rate()` hoặc `increase()`, không dùng giá trị counter tuyệt đối để kết luận có lỗi mới. Metric queue size/capacity thường là gauge và cần đọc như giá trị tại thời điểm scrape.

## 3. Phân biệt lỗi nhận, lỗi xử lý và lỗi export

Ba nhóm metric giúp khoanh vùng:

| Dấu hiệu | Khả năng xảy ra | Kiểm tra tiếp |
| --- | --- | --- |
| `receiver_refused_spans` tăng | Receiver không nhận được một phần telemetry | OTLP status code, payload size, receiver log và giới hạn request |
| `processor_dropped_spans` tăng | Span bị loại trong pipeline | Cấu hình filter, sampling và điều kiện OTTL |
| `exporter_send_failed_spans` tăng | Exporter không gửi thành công | Storage health, network, auth, mapping và retry |
| `exporter_enqueue_failed_spans` tăng | Queue không nhận được batch | Queue capacity, overflow policy và tốc độ consumer |
| Queue size tăng liên tục | Tốc độ ingest lớn hơn tốc độ export | Backend latency, throughput và số exporter consumers |
| Accepted tăng nhưng sent không theo kịp | Pipeline đang tích lũy hoặc gặp lỗi ở phía sau receiver | Queue, retry, processor và storage |

Không so sánh hai counter tổng mà không xét thời gian và nhãn. `accepted_spans` có thể tăng trong khi `sent_spans` thấp tạm thời vì queue đang giữ batch chờ retry. Nếu queue ổn định và các batch cuối cùng được gửi thành công, đó là độ trễ chứ chưa phải mất dữ liệu. Nếu queue đầy, enqueue thất bại hoặc retry hết hạn, nguy cơ mất span tăng lên.

## 4. Đo tỷ lệ queue đã sử dụng

Queue size cần được so với queue capacity. Khi metric dùng cùng đơn vị và cùng bộ nhãn, có thể tính tỷ lệ sử dụng:

~~~promql
otelcol_exporter_queue_size
/
clamp_min(otelcol_exporter_queue_capacity, 1)
~~~

Nếu kết quả gần `1`, queue gần đầy. Nếu queue size tăng liên tục qua nhiều khoảng scrape, consumer không theo kịp tốc độ ingest. Một giá trị cao trong một thời điểm ngắn có thể chỉ là burst; xu hướng kéo dài mới là dấu hiệu cần điều tra.

Một số queue đo số request, số item hoặc byte tùy cấu hình `sizer`. Không so queue size với capacity nếu chúng không cùng đơn vị. Với exporter queue của Jaeger storage, kiểm tra `sizer` được cấu hình là `requests`, `items` hay `bytes` và hiểu đúng ý nghĩa `queue_size`.

Ví dụ cấu hình queue theo byte:

~~~yaml
exporters:
  jaeger_storage_exporter:
    trace_storage: primary
    queue:
      sizer: bytes
      queue_size: 104857600
      num_consumers: 2
      wait_for_result: true
      block_on_overflow: true
~~~

`queue_size: 104857600` tương đương 100 MiB khi `sizer: bytes`. Đây chỉ là giá trị minh họa; dung lượng cần chọn theo tốc độ ingest, kích thước span trung bình, thời gian outage cần hấp thụ và bộ nhớ được cấp cho tiến trình.

## 5. Queue đầy và backpressure

Queue đầy có nghĩa exporter không thể nhận thêm dữ liệu theo chính sách hiện tại. Có hai hành vi quan trọng:

- **Không block khi overflow:** lời gọi enqueue có thể trả lỗi ngay khi queue đầy. Receiver/pipeline phải truyền lỗi về nguồn hoặc Kafka consumer để nguồn retry.
- **Block khi overflow:** pipeline chờ cho đến khi queue có chỗ. Điều này tạo backpressure ngược lên receiver và có thể làm tăng latency hoặc khiến client timeout.

Với Jaeger storage exporter, `block_on_overflow: true` giúp không trả lỗi enqueue chỉ vì queue tạm thời đầy; pipeline chờ chỗ trống. Kết hợp `wait_for_result: true`, caller chờ kết quả ghi batch thay vì chỉ chờ batch được đưa vào queue. Cách này hữu ích khi cần lỗi storage truyền ngược về OTLP receiver hoặc Kafka receiver.

Backpressure không làm tăng năng lực backend. Nó chỉ làm chậm nguồn gửi và giữ dữ liệu tại tầng trước đó. Nếu ứng dụng không retry, buffer SDK hết hạn hoặc Kafka retention kết thúc, span vẫn có thể mất.

~~~text
Ingest nhanh hơn storage
          |
          v
Queue tăng dần
          |
          +---- Backend phục hồi kịp? ---- Có ----> Queue giảm
          |
         Không
          |
          v
Queue đầy
          |
          +--> block_on_overflow: caller bị backpressure
          |
          +--> non-blocking: enqueue trả lỗi
                         |
                         v
               retry ở nguồn / Kafka
               hoặc từ chối, mất span
~~~

## 6. Cấu hình retry và queue để hấp thụ sự cố ngắn

Một cấu hình exporter tham khảo:

~~~yaml
exporters:
  jaeger_storage_exporter:
    trace_storage: primary
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      max_interval: 30s
      max_elapsed_time: 0
    queue:
      sizer: bytes
      queue_size: 104857600
      num_consumers: 2
      wait_for_result: true
      block_on_overflow: true
      batch:
        sizer: bytes
        flush_timeout: 200ms
        min_size: 1048576
        max_size: 4194304
~~~

`max_elapsed_time: 0` yêu cầu retry không tự hết hạn. Điều này giữ batch khi backend tạm thời lỗi, nhưng nếu backend hỏng lâu dài, queue sẽ đầy và tạo backpressure. Cần có cảnh báo và quy trình xử lý; retry vô hạn không thể thay thế khôi phục storage.

`num_consumers` quyết định số worker gửi batch song song. Tăng quá cao có thể làm storage chịu thêm áp lực, tăng 429 hoặc contention. Tăng queue chỉ kéo dài thời gian trước khi đầy; nó không giải quyết throughput thiếu hụt kéo dài.

Đối với Elasticsearch/OpenSearch, dùng `write_mode: sync` khi cần exporter nhận được kết quả bulk thật. Nếu writer async trả thành công trước khi bulk flush hoàn tất, lỗi backend có thể chỉ xuất hiện trong log/metric nền và không được truyền về receiver để retry.

## 7. Batch processor và nguy cơ xác nhận quá sớm

Batch processor có thể gom span để giảm số request, nhưng một batch processor chạy nền có thể trả thành công cho receiver trước khi exporter hoàn tất ghi storage. Khi đó, receiver có thể coi batch đã xử lý dù lỗi xảy ra ở phía sau.

Với pipeline cần bảo đảm at-least-once từ Kafka tới storage, không thêm batch processor fire-and-forget giữa Kafka receiver và storage exporter. Dùng batching bên trong exporter queue có `wait_for_result: true`, và storage ghi đồng bộ nếu backend hỗ trợ.

Với đường OTLP trực tiếp, cần hiểu semantics của pipeline và receiver. Nếu receiver trả success sau khi span chỉ được đưa vào một queue bất đồng bộ, client sẽ không biết storage cuối cùng đã ghi hay chưa. Muốn lỗi ghi được phản hồi, các tầng trung gian phải chờ kết quả.

## 8. Phân biệt queue trong bộ nhớ và Kafka buffer

Không phải mọi queue đều có cùng độ bền:

| Queue/buffer | Vị trí lưu | Khi tiến trình dừng |
| --- | --- | --- |
| SDK batch processor | Bộ nhớ tiến trình ứng dụng | Batch chưa export có thể mất |
| Collector/exporter queue mặc định | Bộ nhớ tiến trình Collector/Jaeger | Queue chưa flush có thể mất |
| Kafka topic | Log broker đã replicate theo cấu hình | Record còn trong retention có thể được đọc lại |
| Storage backend | Index/database bền vững | Dữ liệu tồn tại theo chính sách durability/retention |

Queue trong bộ nhớ giúp hấp thụ burst và outage ngắn, nhưng không phải durable queue. Nếu yêu cầu phục hồi sau khi Collector/Jaeger bị crash, cần một tầng lưu bền như Kafka, hoặc một queue persistence được hỗ trợ và cấu hình rõ ràng. Với Kafka, cần theo dõi replication, ISR, retention và consumer offset.

Trong mô hình Collector → Kafka → Jaeger Ingester, sanitizer và exporter ở phía producer phải được kiểm tra trước khi ghi topic. Phía ingester cần mark offset sau khi storage pipeline hoàn tất. Nếu Kafka consumer commit sớm, record có thể bị coi là đã xử lý dù storage chưa ghi.

## 9. Dấu hiệu mất span theo từng tầng

Một số dấu hiệu thực tế:

| Dấu hiệu | Khả năng | Cách xác minh |
| --- | --- | --- |
| SDK báo export timeout | Jaeger không phản hồi kịp hoặc mạng gián đoạn | Kiểm tra OTLP receiver latency, status code và client retry |
| Receiver refused tăng | Jaeger từ chối một phần span | Đọc log receiver và payload/limit |
| Processor dropped tăng | Filter/sampling loại span | Kiểm tra processor và OTTL condition |
| Exporter send failed tăng liên tục | Storage hoặc mạng có lỗi | Đọc bulk response, 429/5xx, TLS và auth |
| Enqueue failed tăng | Queue đầy hoặc đóng | Kiểm tra queue capacity, block policy và shutdown |
| Queue size luôn sát capacity | Consumer không theo kịp | Đo storage latency và throughput |
| Kafka lag tăng liên tục | Ingester xử lý chậm hoặc bị pause | Kiểm tra consumer group, partition và storage errors |
| Kafka lag về 0 nhưng trace không có | Record có thể đã commit trước storage hoặc span đã bị filter | Đối chiếu commit timing, exporter sync mode và trace ID |
| Exporter sent tăng nhưng UI chưa thấy | Query backend/time range sai hoặc index chưa refresh | Kiểm tra storage backend, index và Query config |
| Chỉ thiếu một số trace | Sampling, retention hoặc lỗi dữ liệu riêng lẻ | So sánh trace ID, sampling decision và log item-level |

Một trace chưa xuất hiện ngay sau khi exporter gửi thành công có thể chỉ đang chờ storage refresh. Với Elasticsearch/OpenSearch, refresh interval ảnh hưởng thời điểm document có thể được tìm kiếm; durability của bulk acknowledgement và search visibility là hai mốc khác nhau.

## 10. PromQL cho dashboard và cảnh báo

Các biểu thức sau minh họa cách theo dõi metric Collector. Điều chỉnh tên metric, label và job theo endpoint thực tế của Jaeger:

**Tốc độ span được nhận:**

~~~promql
sum by (receiver) (
  rate(otelcol_receiver_accepted_spans[5m])
)
~~~

**Tốc độ span bị từ chối:**

~~~promql
sum by (receiver) (
  rate(otelcol_receiver_refused_spans[5m])
)
~~~

**Tốc độ span bị processor loại:**

~~~promql
sum by (processor) (
  rate(otelcol_processor_dropped_spans[5m])
)
~~~

**Tốc độ export thất bại:**

~~~promql
sum by (exporter) (
  rate(otelcol_exporter_send_failed_spans[5m])
)
~~~

**Tốc độ enqueue thất bại:**

~~~promql
sum by (exporter) (
  rate(otelcol_exporter_enqueue_failed_spans[5m])
)
~~~

**Tỷ lệ queue sử dụng:**

~~~promql
max by (exporter) (
  otelcol_exporter_queue_size
  /
  clamp_min(otelcol_exporter_queue_capacity, 1)
)
~~~

Ví dụ cảnh báo:

- Queue sử dụng trên 80% liên tục 5 phút.
- Enqueue failure lớn hơn 0 trong 5 phút.
- Export failure tăng đồng thời với storage 429/5xx.
- Receiver refused tăng bất thường so với baseline.
- Kafka consumer lag tăng liên tục và không giảm sau khi backend phục hồi.

Không dùng một ngưỡng duy nhất cho mọi môi trường. Một hệ thống có burst ngắn có thể chạm 80% queue mà vẫn phục hồi; queue duy trì 95% trong nhiều phút thường đáng chú ý hơn. Alert nên kết hợp tỷ lệ đầy, tốc độ tăng queue, export failure và storage health.

## 11. Tính thời gian queue có thể hấp thụ outage

Ước tính sơ bộ thời gian queue đầy:

\[
T \approx \frac{C-Q}{R_{in}-R_{out}}
\]

Trong đó:

- \(C\): dung lượng queue.
- \(Q\): lượng đang sử dụng.
- \(R_{in}\): tốc độ dữ liệu đi vào queue.
- \(R_{out}\): tốc độ dữ liệu được export thành công.

Chỉ áp dụng khi \(R_{in} > R_{out}\) và tất cả đại lượng cùng đơn vị, ví dụ byte/giây. Nếu queue đo theo request hoặc item, hãy dùng đúng đơn vị đó. Đây là ước tính, vì kích thước span, batch và tốc độ storage có thể thay đổi theo tải.

Ví dụ queue còn 60 MiB trống, ingest vào 8 MiB/s và export ra 5 MiB/s. Tốc độ tích lũy ròng là 3 MiB/s, nên queue có thể đầy sau khoảng 20 giây nếu điều kiện giữ nguyên. Khi backend phục hồi, cần throughput export cao hơn ingest trong một khoảng thời gian để xóa backlog.

## 12. Shutdown, rollout và queue drain

Khi rollout Jaeger hoặc dừng Pod, cần cho pipeline thời gian drain queue:

- Dùng termination grace period đủ dài cho batch và retry có thể hoàn tất.
- Tránh gửi SIGKILL ngay khi queue còn dữ liệu.
- Theo dõi queue size về 0 hoặc mức ổn định trước khi kết thúc tiến trình nếu quy trình cho phép.
- Với Kafka, bảo đảm consumer dừng theo cách cho phép rebalance và commit offset đúng thời điểm.
- Không coi Pod đã dừng sạch là bằng chứng mọi span đã được lưu; kiểm tra log shutdown và exporter metrics.

Queue trong bộ nhớ không sống qua restart. Nếu phải restart khi queue còn batch chưa flush, các batch đó có thể mất. Kafka buffer giảm rủi ro này vì record vẫn còn trong broker và consumer có thể đọc lại từ committed offset, miễn là record còn trong retention và offset chưa bị commit sớm.

## 13. Quy trình điều tra khi trace không xuất hiện

Điều tra từ nguồn tới Query:

1. Lấy trace ID từ log ứng dụng và xác nhận SDK có sampling decision giữ trace.
2. Kiểm tra SDK export result, batch queue và retry.
3. Kiểm tra receiver accepted/refused spans của Jaeger.
4. Kiểm tra processor dropped spans và cấu hình filter/sampling.
5. Kiểm tra exporter queue size/capacity và enqueue failures.
6. Kiểm tra exporter send failures, retry và log storage.
7. Kiểm tra storage health, bulk errors, index mapping và quyền ghi.
8. Nếu dùng Kafka, kiểm tra topic, consumer group lag, partition pause và committed offset.
9. Xác nhận Query extension đọc đúng backend và khoảng thời gian tìm kiếm bao phủ trace.
10. Chờ refresh interval nếu backend vừa ghi thành công; sau đó truy vấn lại bằng trace ID.

Nếu receiver accepted tăng nhưng exporter sent không tăng, xem queue và lỗi export. Nếu processor dropped tăng, xác định đó là policy dự kiến hay điều kiện lọc sai. Nếu exporter sent tăng nhưng trace không có, chuyển điều tra sang storage index, Query backend, sampling và retention thay vì tăng queue.

## 14. Bài thực hành: tạo và chẩn đoán queue saturation

Triển khai Jaeger v2 với OTLP receiver và Elasticsearch/OpenSearch thử nghiệm. Bật telemetry metrics và cấu hình Prometheus scrape endpoint phù hợp với bản Jaeger đang dùng.

Thực hiện:

1. Gửi trace ở tốc độ thấp và ghi baseline cho receiver accepted, exporter sent, queue size và storage latency.
2. Tăng tốc độ gửi để queue tăng, quan sát tỷ lệ queue sử dụng.
3. Tạm dừng hoặc giới hạn storage để tạo HTTP 429/5xx hoặc timeout.
4. Quan sát send failures, retry, queue growth và thời điểm enqueue bắt đầu thất bại.
5. Bật `block_on_overflow: true` trong môi trường lab và quan sát backpressure lan ngược tới OTLP client.
6. Thử cấu hình không block để quan sát lỗi enqueue được trả về pipeline.
7. Khôi phục storage và đo thời gian queue drain.
8. Restart Jaeger khi queue còn dữ liệu để chứng minh giới hạn của in-memory queue.
9. Nếu có Kafka, lặp lại thử nghiệm với Kafka buffer và so sánh khả năng replay từ committed offset.
10. Truy vấn trace theo ID và đối chiếu với số span đã gửi, đã bị drop và đã export.

Người học hoàn thành khi phân biệt được receiver refusal, processor drop, exporter failure và queue overflow; đọc được queue utilization; giải thích được backpressure; và xác định được thời điểm một span thực sự được xác nhận bởi storage.

## 15. Checklist vận hành

- [ ] Telemetry metrics endpoint của Jaeger được scrape và có dashboard.
- [ ] Receiver accepted/refused và processor dropped được theo dõi.
- [ ] Exporter sent/send_failed/enqueue_failed được theo dõi.
- [ ] Queue size và capacity được hiển thị cùng đơn vị.
- [ ] Retry policy có backoff và thời hạn phù hợp với durability yêu cầu.
- [ ] Queue overflow policy được chọn rõ ràng: block hay trả lỗi.
- [ ] Storage exporter dùng sync write nếu cần lỗi ghi truyền về pipeline.
- [ ] Queue memory được tính vào giới hạn RAM của Pod.
- [ ] Kafka lag và retention được giám sát nếu dùng durable buffer.
- [ ] Có cảnh báo cho queue saturation, enqueue failure và storage 429/5xx.
- [ ] Shutdown/rollout có thời gian drain phù hợp.
- [ ] Runbook phân biệt trace chưa được lấy mẫu, bị filter, bị từ chối, chưa refresh và thực sự bị mất.

## 16. Tài liệu tham khảo

- [Jaeger v2.23 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): cấu hình Collector pipeline, exporter queue và telemetry.
- [Jaeger v2.23 – Data Durability](https://www.jaegertracing.io/docs/2.23/deployment/delivery-guarantees/): truyền lỗi storage, queue wait, retry và backpressure.
- [Jaeger v2.23 – Kafka](https://www.jaegertracing.io/docs/2.23/storage/kafka/): Kafka buffer, consumer lag, offset và retry.
- [OpenTelemetry Collector – Internal Telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/): metric nội bộ receiver, processor, exporter và queue.
- [OpenTelemetry Collector – Troubleshooting](https://opentelemetry.io/docs/collector/troubleshooting/): debug pipeline, logging và metric để xác định lỗi telemetry.
- [Prometheus – Querying Basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): truy vấn counter, gauge và biểu thức PromQL.
