# Thứ tự xử lý, hành vi khi lỗi và tác động tới dữ liệu

Trong OpenTelemetry Collector, processor chạy theo thứ tự được khai báo trong từng signal pipeline. Thứ tự này quyết định metadata nào có sẵn khi lọc, dữ liệu nào bị loại, khi nào telemetry được gom batch và lỗi ở một bước ảnh hưởng ra sao đến bước trước hoặc bước sau. Cấu hình processor vì vậy không chỉ là danh sách component; nó xác định semantics của dữ liệu đi qua Collector.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, ứng dụng Java/Spring Boot thường gửi traces, metrics và logs qua OTLP. Collector cần bảo vệ bộ nhớ, làm giàu Resource, lọc dữ liệu có chủ đích và chuyển tiếp an toàn khi backend tạm thời lỗi. Bài này giải thích thứ tự processor, backpressure của `memory_limiter`, lỗi OTTL, buffering của `batch`, retry và sending queue của exporter, cùng tác động của từng hành vi lên tính đầy đủ và độ tin cậy của telemetry.

## 1. Processor chạy theo thứ tự của từng pipeline

Trong `service.pipelines`, danh sách `processors` được thực thi theo thứ tự từ trái sang phải. Mỗi processor nhận dữ liệu từ bước trước, có thể đọc hoặc thay đổi dữ liệu, rồi chuyển kết quả đến bước tiếp theo.

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, resourcedetection, resource/service, filter/drop-health, batch]
      exporters: [otlp/backend]
```

Luồng trên có nghĩa:

1. `memory_limiter` kiểm soát áp lực bộ nhớ sớm trong pipeline.
2. `resourcedetection` bổ sung metadata từ môi trường.
3. `resource/service` chuẩn hóa Resource attributes.
4. `filter/drop-health` loại các spans khớp điều kiện đã chọn.
5. `batch` gom dữ liệu còn lại trước khi gửi đến exporter.

Mỗi signal có pipeline riêng. Thứ tự processor của traces không tự áp dụng cho metrics hoặc logs. Nếu muốn cùng một chính sách trên cả ba signals, cần tham chiếu processor phù hợp trong từng pipeline.

## 2. Thiết kế thứ tự theo phụ thuộc dữ liệu

Không có một chuỗi processor duy nhất đúng cho mọi Collector. Hãy xác định processor sau cần dữ liệu nào từ processor trước.

| Nhóm xử lý | Vị trí thường dùng | Lý do |
|---|---|---|
| `memory_limiter` | Đầu pipeline | Hạn chế nhận thêm dữ liệu khi Collector chịu áp lực bộ nhớ |
| Resource detection / Kubernetes enrichment | Trước bước cần metadata đó | Bổ sung host, service hoặc pod attributes |
| Resource/attributes/transform | Sau khi xác định nguồn metadata | Chuẩn hóa hoặc biến đổi dữ liệu |
| Filter | Sau enrichment nếu điều kiện dùng metadata vừa bổ sung | Lọc theo Resource/span/log/metric attributes đã có |
| Tail sampling | Trước batch và theo kiến trúc trace-aware routing | Đánh giá toàn bộ spans của trace trước khi quyết định giữ/bỏ |
| `batch` | Gần exporter | Gom dữ liệu sau các bước biến đổi/lọc |

Ví dụ, nếu filter cần `k8s.namespace.name`, `k8sattributes` phải chạy trước filter. Nếu filter chỉ dựa trên `http.route` vốn đã có trong span, không cần thêm bước Kubernetes chỉ để thực hiện điều kiện đó.

### 2.1. Sơ đồ luồng xử lý mẫu

```mermaid
flowchart TD
    A[OTLP receiver] --> B[memory_limiter]
    B --> C[Resource detection]
    C --> D[Kubernetes / Resource enrichment]
    D --> E[Filter and transform]
    E --> F[Batch]
    F --> G[Exporter queue]
    G --> H[Retry and export]
    H --> I[Backend]
```

Sơ đồ là mẫu thiết kế. Nếu pipeline dùng tail sampling, routing, connector hoặc nhiều exporter, cần bổ sung các nhánh tương ứng và kiểm tra semantics của từng component.

## 3. memory_limiter: bảo vệ Collector và tạo backpressure

`memory_limiter` theo dõi mức sử dụng bộ nhớ của Collector. Khi bộ nhớ tiến gần ngưỡng được cấu hình, processor có thể từ chối tạm thời các batch mới để giảm áp lực và tạo backpressure về phía receiver.

Ví dụ:

```yaml
processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
    spike_limit_mib: 256
```

- `check_interval` xác định chu kỳ kiểm tra bộ nhớ.
- `limit_mib` đặt giới hạn bộ nhớ mà processor sử dụng để điều tiết.
- `spike_limit_mib` dành khoảng dự phòng cho các đợt tăng bộ nhớ nhanh; cần chọn theo version và giới hạn bộ nhớ thực tế của container/host.

Đặt `memory_limiter` sớm trong mỗi pipeline để các processor phía sau không tiếp tục làm tăng tải khi Collector đã quá tải. Các giá trị trên chỉ minh họa; cần tính đến heap, overhead ngoài heap, batch, queue và giới hạn container.

### 3.1. Backpressure không đồng nghĩa luôn retry thành công

Khi `memory_limiter` từ chối dữ liệu, lỗi được truyền ngược qua consumer chain dưới dạng lỗi tạm thời theo contract của processor. Receiver có thể thử lại nếu giao thức và implementation hỗ trợ retry. Nếu nguồn gửi không có cơ chế retry hoặc đã xác nhận dữ liệu trước khi xử lý hoàn tất, dữ liệu vẫn có thể bị mất.

Vì vậy cần kiểm tra cả hai phía:

- Collector có tăng số lần từ chối/refused data khi bộ nhớ cao không?
- Receiver hoặc client gửi OTLP có retry khi nhận lỗi tạm thời không?
- Retry có gây tăng tải dồn dập khi Collector chưa hồi phục không?
- Queue có đủ dung lượng để hấp thụ đợt tăng lưu lượng không?

Không tăng `limit_mib` vượt xa giới hạn bộ nhớ của pod chỉ để làm mất cảnh báo. Khi Collector bị OOMKilled, mọi batch và queue trong bộ nhớ có thể mất.

## 4. Enrichment và transform: lỗi phụ thuộc processor

Các processor như `resourcedetection`, `resource`, `attributes`, `k8sattributes` và `transform` có hành vi lỗi khác nhau.

- Lỗi cấu hình hoặc component không tương thích có thể khiến Collector không khởi động.
- Lỗi truy cập Kubernetes API có thể khiến metadata không được bổ sung; telemetry vẫn có thể tiếp tục tùy processor và phiên bản.
- Resource/attributes processor có thể cập nhật hoặc xóa metadata theo action cấu hình.
- Transform/filter dùng OTTL có thể gặp lỗi khi biểu thức không đánh giá được hoặc dữ liệu không đúng kiểu.

Không nên giả định mọi lỗi enrichment đều làm rơi telemetry. Hãy xem log của Collector, metric component và hành vi được tài liệu hóa của processor phiên bản đang chạy. Metadata không được bổ sung có thể làm truy vấn sai hoặc mất khả năng phân nhóm dù spans/logs vẫn đến backend.

### 4.1. Thứ tự quyết định điều kiện filter có thể đánh giá hay không

Giả sử muốn loại health-check spans theo `k8s.namespace.name`. Nếu filter chạy trước `k8sattributes`, điều kiện có thể không khớp vì thuộc tính chưa tồn tại. Nếu filter chạy sau enrichment, điều kiện có dữ liệu để đánh giá.

```yaml
processors:
  k8sattributes:
    auth_type: serviceAccount
    extract:
      metadata:
        - k8s.namespace.name

  filter/drop-health:
    error_mode: ignore
    traces:
      span:
        - 'resource.attributes["k8s.namespace.name"] == "monitoring" and attributes["http.route"] == "/health"'

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [k8sattributes, filter/drop-health, batch]
      exporters: [otlp/backend]
```

Đây là ví dụ minh họa OTTL; xác nhận cú pháp và context `resource`/`span` theo phiên bản filter processor đang dùng. Điều kiện filter khớp sẽ loại spans tương ứng khỏi luồng tiếp theo. Không đưa filter vào production trước khi kiểm thử với mẫu telemetry thực tế.

## 5. Filter: loại dữ liệu có chủ đích

Filter processor có thể loại spans, metric datapoints hoặc log records dựa trên điều kiện. Đây là hành vi chủ động làm mất một phần dữ liệu khỏi pipeline đó, không phải lỗi export.

Ví dụ các trường hợp có thể cân nhắc lọc:

- Health-check spans có tần suất lớn và không phục vụ điều tra.
- Logs debug không cần gửi đến backend production.
- Metric series không còn được sử dụng hoặc vi phạm chính sách cardinality.
- Dữ liệu không phù hợp với phạm vi lưu trữ đã thống nhất.

Trước khi lọc, cần trả lời:

1. Dữ liệu nào sẽ bị loại và điều kiện có đủ chính xác không?
2. Có mất thông tin cần cho SLO, audit, incident response hoặc bảo mật không?
3. Filter áp dụng cho một signal hay cả ba signals?
4. Điều kiện có phụ thuộc metadata được thêm ở bước trước không?
5. Khi biểu thức lỗi, pipeline sẽ bỏ qua, ghi log hay truyền lỗi?

Không lọc spans lỗi hoặc logs cảnh báo chỉ để giảm chi phí nếu chưa đánh giá ảnh hưởng đến điều tra sự cố.

## 6. OTTL error_mode: xử lý lỗi biểu thức

Các processor dựa trên OTTL, chẳng hạn `filter` và `transform`, có thể cung cấp `error_mode` để quyết định hành vi khi một statement/condition gặp lỗi. Các giá trị thường gặp gồm:

| Giá trị | Ý nghĩa tổng quát |
|---|---|
| `ignore` | Bỏ qua lỗi đánh giá theo semantics của processor và tiếp tục xử lý |
| `silent` | Bỏ qua lỗi mà không ghi log lỗi tương ứng |
| `propagate` | Trả lỗi ra consumer pipeline thay vì âm thầm tiếp tục |

Ý nghĩa chi tiết có thể khác theo processor và version. Đọc tài liệu của component đang dùng trước khi đặt `error_mode`.

`ignore` không có nghĩa là loại record bị lỗi khỏi pipeline. Với filter, nếu điều kiện không đánh giá được và lỗi bị bỏ qua, record thường không bị loại bởi chính điều kiện đó. Với transform, statement lỗi có thể không tạo ra thay đổi mong muốn nhưng các statement khác vẫn tiếp tục. Nếu dùng `propagate`, lỗi có thể ảnh hưởng đến batch hoặc request ở phía receiver tùy cơ chế consumer/retry.

### 6.1. Chọn error_mode theo mục tiêu

- Dùng `ignore` khi một số record có thể thiếu trường tùy chọn và muốn giữ dữ liệu.
- Dùng `silent` khi đã có giám sát khác và không muốn log lỗi biểu thức lặp lại; cần bảo đảm lỗi vẫn được phát hiện qua kiểm thử/metrics.
- Dùng `propagate` khi lỗi biến đổi khiến dữ liệu không an toàn để tiếp tục và hệ thống nguồn có cơ chế xử lý lỗi phù hợp.

Không dùng `silent` chỉ để làm sạch log Collector. Lỗi OTTL bị che giấu có thể khiến metadata hoặc điều kiện lọc ngừng hoạt động trong thời gian dài.

## 7. Batch: buffering và tác động đến độ trễ

`batch` processor gom telemetry thành các batch trước khi chuyển tiếp. Điều này giảm số request export và cải thiện hiệu quả mạng/backend, nhưng tạo độ trễ và sử dụng bộ nhớ trong thời gian chờ gom dữ liệu.

Ví dụ:

```yaml
processors:
  batch:
    timeout: 5s
    send_batch_size: 1024
    send_batch_max_size: 2048
```

- `timeout` là khoảng thời gian tối đa chờ trước khi flush batch theo cơ chế của processor.
- `send_batch_size` là ngưỡng kích hoạt gửi batch, không phải giới hạn cứng số record tối đa.
- `send_batch_max_size` đặt giới hạn tối đa cho batch khi được cấu hình.

Giá trị phải được điều chỉnh theo kích thước payload, tốc độ nhận, exporter/backend và giới hạn bộ nhớ. Một `send_batch_size` lớn có thể giảm overhead nhưng làm tăng bộ nhớ và độ trễ. Batch nhỏ hơn có thể giảm độ trễ nhưng tạo nhiều request hơn.

### 7.1. Batch không phải durable queue

Batch processor giữ dữ liệu tạm thời trong bộ nhớ. Nó không tự lưu bền vững qua restart hoặc OOM. Nếu cần đệm dữ liệu khi backend gián đoạn, hãy đánh giá sending queue của exporter và persistent storage mà exporter hỗ trợ.

Đặt `batch` gần exporter để các processor trước đó có thể lọc/biến đổi dữ liệu trước khi gom. Nếu dùng tail sampling, thường đặt tail sampling trước batch để sampling processor nhận spans theo trace và thực hiện quyết định trước khi dữ liệu được chia thành batch export.

## 8. Exporter retry: phân biệt lỗi tạm thời và lỗi vĩnh viễn

Exporter có thể gặp lỗi mạng hoặc backend tạm thời không sẵn sàng. `retry_on_failure` cho phép thử gửi lại theo backoff trong khoảng thời gian được cấu hình, nếu exporter/component hỗ trợ.

Ví dụ cấu hình minh họa:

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

Các trường có ý nghĩa:

- `initial_interval`: thời gian chờ ban đầu trước lần retry.
- `max_interval`: giới hạn khoảng chờ giữa các lần retry.
- `max_elapsed_time`: giới hạn tổng thời gian retry cho một lần gửi; giá trị và semantics phụ thuộc phiên bản exporter helper.

Retry hữu ích với lỗi tạm thời như timeout, kết nối bị reset hoặc backend tạm ngừng. Retry không giải quyết lỗi cấu hình kéo dài như endpoint sai, TLS certificate không hợp lệ, authentication bị từ chối hoặc payload không được hỗ trợ. Những lỗi này cần được sửa ở cấu hình hoặc backend.

### 8.1. Retry không bảo đảm exactly-once delivery

Nếu Collector không biết chắc backend đã nhận dữ liệu trước khi kết nối bị ngắt, lần gửi lại có thể tạo bản ghi trùng tùy giao thức và khả năng idempotency của backend. Không nên giả định exporter retry cung cấp exactly-once delivery. Thiết kế truy vấn và xử lý downstream cần chấp nhận khả năng retry/duplicate theo semantics của hệ thống.

## 9. Sending queue và persistent storage

Sending queue tách việc nhận dữ liệu từ pipeline khỏi thời điểm exporter gửi đến backend. Khi backend chậm hoặc tạm thời không sẵn sàng, queue có thể giữ các batch trong giới hạn dung lượng và cho phép exporter retry.

Ví dụ queue trong bộ nhớ:

```yaml
exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    sending_queue:
      enabled: true
      queue_size: 1000
```

`queue_size` và đơn vị tính cụ thể phụ thuộc exporter helper/version; cần theo dõi queue utilization thay vì chọn giá trị chỉ dựa trên số lượng record. Queue trong bộ nhớ vẫn mất dữ liệu khi Collector bị restart/OOM.

Nếu exporter hỗ trợ storage extension, có thể cấu hình persistent queue:

```yaml
extensions:
  file_storage:
    directory: /var/lib/otelcol/queue

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    sending_queue:
      enabled: true
      storage: file_storage

service:
  extensions: [file_storage]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
```

Persistent queue cần volume bền vững, quyền ghi đúng và dung lượng đủ. Nó giúp giữ queue qua một số tình huống restart, nhưng không phải kho lưu trữ vô hạn. Khi ổ đĩa đầy hoặc queue đạt giới hạn, dữ liệu mới vẫn có thể bị từ chối hoặc mất theo hành vi component.

## 10. Khi queue đầy hoặc exporter không thể gửi

Nếu backend ngừng hoạt động lâu hơn thời gian retry hoặc queue hết dung lượng, Collector không thể giữ dữ liệu vô hạn. Hành vi cuối cùng phụ thuộc receiver, exporter helper, queue policy và giao thức nguồn.

Các tình huống cần phân biệt:

| Tình huống | Hành vi có thể xảy ra | Việc cần làm |
|---|---|---|
| Backend lỗi ngắn hạn | Exporter retry và queue tích lũy | Theo dõi retry, queue và thời gian phục hồi |
| Backend lỗi kéo dài | Queue tăng đến giới hạn | Khôi phục backend hoặc tăng capacity có kiểm soát |
| Queue đầy | Batch mới có thể bị từ chối hoặc bị loại theo component semantics | Theo dõi dropped/refused data và giảm nguồn tải |
| Endpoint/TLS/auth sai | Retry lặp lại nhưng lỗi vẫn tồn tại | Sửa cấu hình, không chỉ tăng retry duration |
| Collector OOM/restart | Batch/queue memory có thể mất | Dùng memory limiter và persistent queue nếu phù hợp |
| Persistent volume đầy | Queue không thể ghi thêm dữ liệu | Cảnh báo dung lượng và xử lý storage |

Không tăng queue mà không tính tốc độ ingest, kích thước batch, thời gian backend có thể gián đoạn và dung lượng lưu trữ. Queue lớn hơn cũng có thể làm tăng thời gian dữ liệu nằm trong Collector trước khi đến backend.

## 11. Hành vi lỗi theo từng lớp

| Lớp | Ví dụ lỗi | Tác động đến dữ liệu |
|---|---|---|
| Cấu hình/khởi động | Sai YAML, component không tồn tại, tham chiếu sai | Collector có thể không khởi động |
| Receiver | Protocol sai, payload lỗi, auth/network failure | Request có thể bị từ chối trước khi vào pipeline |
| Processor | OTTL error, Kubernetes API lỗi, memory pressure | Có thể bỏ qua biến đổi, trả lỗi upstream hoặc từ chối dữ liệu tùy component |
| Filter | Điều kiện khớp | Record/span/datapoint bị loại có chủ đích |
| Batch | Buffer chờ timeout/size | Dữ liệu đến backend chậm hơn; buffer nằm trong bộ nhớ |
| Exporter | Timeout, TLS, auth hoặc backend unavailable | Retry/queue nếu hỗ trợ; cuối cùng có thể drop/refuse |
| Storage queue | Disk full, permission hoặc corruption | Không thể bảo đảm giữ dữ liệu qua lỗi |

Điều quan trọng là xác định lỗi xảy ra trước hay sau khi Collector đã nhận và xác nhận dữ liệu. Một request bị từ chối ở receiver có thể được client gửi lại; một batch đã nằm trong queue có lifecycle khác; một record bị filter loại là quyết định chủ động.

## 12. Tác động của processor lên traces, metrics và logs

Một processor có thể áp dụng trên một hoặc nhiều signals, nhưng hậu quả của việc lọc/biến đổi khác nhau:

| Signal | Tác động khi lọc hoặc sửa dữ liệu |
|---|---|
| Traces | Loại spans có thể làm trace thiếu một phần; nếu bỏ root hoặc span lỗi, việc phân tích latency/error có thể sai |
| Metrics | Loại datapoints hoặc đổi attributes làm thay đổi aggregation, time series và SLO calculation |
| Logs | Loại log records làm mất bằng chứng sự kiện; sửa severity/body có thể thay đổi alert/query |

Ví dụ, loại toàn bộ spans có `http.route=/health` có thể giảm tải trace backend, nhưng nếu health-check là tín hiệu quan trọng để chẩn đoán readiness thì việc lọc có thể làm mất ngữ cảnh vận hành. Tương tự, lọc log `ERROR` vì volume cao có thể làm mất dữ liệu incident response.

Khi enrich Resource, bảo đảm cùng một chính sách được áp dụng cho traces, metrics và logs nếu dashboard cần liên kết ba tín hiệu. Khi chỉ thêm processor vào một pipeline, các tín hiệu còn lại sẽ không tự nhận metadata đó.

## 13. Tail sampling và thứ tự đặc biệt

Tail sampling quyết định giữ hay loại trace sau khi Collector đã quan sát các spans của trace. Vì vậy:

- Đặt memory limiter sớm để bảo vệ Collector.
- Bảo đảm các spans cùng trace ID được định tuyến đến cùng tail-sampling instance.
- Đặt tail sampling trước batch/export để sampling processor nhận đủ spans trong cửa sổ chờ.
- Không chia trace qua nhiều gateway độc lập nếu chưa có trace-aware routing.

Ví dụ vị trí tương đối:

```yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, k8sattributes, tail_sampling, batch]
      exporters: [otlp/backend]
```

Đây chỉ là thứ tự minh họa; cấu hình tail sampling đầy đủ còn cần policies, decision wait, expected new traces per second và kiến trúc load balancing. Nếu SDK head sampler đã loại trace trước khi gửi, Collector tail sampler không thể khôi phục các spans đó.

## 14. Quan sát chính Collector

Muốn biết dữ liệu đang bị chặn ở đâu, cần theo dõi telemetry nội bộ của Collector và log của component. Các metric names thay đổi theo phiên bản và component, nhưng nên theo dõi các nhóm chỉ số:

- Số lượng telemetry receiver đã nhận và từ chối.
- Số lượng dữ liệu bị processor loại hoặc không xử lý được.
- Exporter send failures, retries và số batch gửi thành công.
- Sending queue size, capacity và enqueue failures.
- Bộ nhớ Collector, CPU và tình trạng OOM/restart.
- Thời gian xử lý pipeline và độ trễ export.
- Lỗi Kubernetes API, metadata detection hoặc OTTL evaluation.

Có thể dùng `health_check` để kiểm tra Collector process, nhưng health endpoint không chứng minh mọi exporter đang gửi dữ liệu thành công. Cần kết hợp health, internal metrics, component logs và kiểm tra backend.

## 15. Ví dụ pipeline cân bằng cho ứng dụng Java/Spring Boot

Ví dụ sau đặt memory limiter đầu pipeline, bổ sung metadata, lọc health-check spans, batch và gửi qua exporter có retry/queue:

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
    limit_mib: 1024
    spike_limit_mib: 256

  resource/service:
    attributes:
      - key: deployment.environment.name
        value: production
        action: upsert

  filter/drop-health:
    error_mode: ignore
    traces:
      span:
        - 'attributes["http.route"] == "/health"'

  batch:
    timeout: 5s
    send_batch_size: 1024
    send_batch_max_size: 2048

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 300s
    sending_queue:
      enabled: true
      queue_size: 1000

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, resource/service, filter/drop-health, batch]
      exporters: [otlp/backend]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, resource/service, batch]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, resource/service, batch]
      exporters: [otlp/backend]
```

Ví dụ này chỉ minh họa cách ghép các component. Cần xác nhận exporter/backend TLS, authentication, filter OTTL, component availability và giới hạn memory/queue theo Collector version và deployment. Filter chỉ áp dụng cho traces; metrics và logs không bị loại bởi điều kiện đó. `resource/service` được áp dụng cho cả ba signals để giữ environment metadata nhất quán.

## 16. Quy trình kiểm thử hành vi lỗi

Trước khi triển khai production, nên kiểm thử các trường hợp có thể làm thay đổi hoặc mất telemetry:

1. Gửi trace/metric/log bình thường và xác nhận dữ liệu đến backend.
2. Gửi record thiếu attribute mà OTTL condition sử dụng; xác nhận `error_mode` cho kết quả mong muốn.
3. Gửi dữ liệu khớp filter; xác nhận chỉ đúng loại record bị loại.
4. Tăng tải trong staging để kiểm tra memory limiter và backpressure.
5. Tạm ngắt kết nối backend trong thời gian ngắn; xác nhận retry và queue hoạt động.
6. Kéo dài thời gian backend gián đoạn đến gần giới hạn queue; quan sát refused/dropped data.
7. Khởi động lại Collector để kiểm tra batch memory và persistent queue nếu có.
8. Kiểm tra dữ liệu sau khi phục hồi có bị trùng hoặc thiếu không.
9. Xác nhận traces, metrics và logs có Resource attributes nhất quán.
10. Ghi nhận ngưỡng cảnh báo cho memory, queue utilization, exporter errors và dropped data.

Không thử gây OOM hoặc làm đầy disk trên môi trường production để kiểm tra. Dùng staging hoặc môi trường thử nghiệm có giới hạn và khả năng khôi phục.

## 17. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Filter không khớp dù attribute có trong backend | Filter chạy trước processor enrichment hoặc dùng sai OTTL context | Kiểm tra processor order và context |
| Dữ liệu bị loại nhiều hơn dự kiến | Điều kiện filter quá rộng hoặc OR semantics | Kiểm thử từng điều kiện với mẫu dữ liệu |
| OTTL lỗi nhưng không thấy cảnh báo | `error_mode: silent` hoặc logging level | Theo dõi metric và kiểm thử điều kiện lỗi |
| Collector từ chối telemetry khi tải tăng | memory limiter đạt ngưỡng | Kiểm tra memory, batch, queue và backpressure ở receiver |
| Backend chậm làm queue tăng | Export throughput thấp hơn ingest rate | Khôi phục/scale backend hoặc điều chỉnh capacity có kiểm soát |
| Queue đầy gây mất dữ liệu | Backend gián đoạn lâu hoặc queue quá nhỏ | Cấu hình persistent queue và cảnh báo queue capacity |
| Retry không giải quyết lỗi | Endpoint, TLS, auth hoặc payload sai | Sửa lỗi gốc thay vì tăng thời gian retry |
| Batch làm dữ liệu đến chậm | Timeout hoặc batch size quá lớn | Điều chỉnh theo yêu cầu latency và tải |
| Trace thiếu spans sau tail sampling | Spans cùng trace bị định tuyến đến nhiều instance | Dùng trace-aware routing và kiểm tra decision wait |
| Traces có metadata nhưng logs/metrics không có | Processor chỉ được gắn vào một pipeline | Áp dụng processor cho các signal cần thiết |

## 18. Quy trình thiết kế và vận hành

1. Vẽ luồng dữ liệu cho từng signal từ receiver đến exporter.
2. Đặt `memory_limiter` sớm trong mỗi pipeline.
3. Sắp xếp enrichment trước transform/filter nếu các bước sau cần metadata.
4. Chỉ lọc dữ liệu có chính sách rõ ràng và kiểm thử tác động.
5. Chọn `error_mode` theo cách hệ thống cần xử lý lỗi OTTL.
6. Đặt `batch` gần exporter và điều chỉnh timeout/size theo tải.
7. Cấu hình exporter retry và sending queue theo khả năng backend và thời gian gián đoạn dự kiến.
8. Dùng persistent storage nếu cần giữ queue qua restart và exporter hỗ trợ.
9. Theo dõi receiver refused, processor errors/drops, exporter failures, queue và memory.
10. Kiểm thử lỗi tạm thời, lỗi cấu hình, queue full và restart trong staging.
11. Xác nhận tác động đến độ đầy đủ traces, metrics và logs trước khi triển khai rộng.

## 19. Những điểm cần ghi nhớ

- Processor chạy theo thứ tự liệt kê trong từng signal pipeline; mỗi signal cần cấu hình riêng.
- `memory_limiter` thường đặt đầu pipeline để kiểm soát bộ nhớ và tạo backpressure.
- Enrichment phải chạy trước filter/transform nếu điều kiện phụ thuộc metadata vừa bổ sung.
- Filter match là quyết định loại dữ liệu có chủ đích; cần đánh giá ảnh hưởng đến SLO, audit và điều tra sự cố.
- OTTL `error_mode` điều khiển cách xử lý lỗi biểu thức; `ignore` không đồng nghĩa loại record.
- `batch` giữ dữ liệu tạm thời trong bộ nhớ; `send_batch_size` là ngưỡng kích hoạt, `send_batch_max_size` mới là giới hạn tối đa khi cấu hình.
- Exporter retry và sending queue giúp chịu lỗi backend tạm thời nhưng không bảo đảm exactly-once hoặc lưu trữ vô hạn.
- Queue đầy, disk đầy, OOM hoặc retry hết hạn vẫn có thể dẫn đến từ chối/mất telemetry.
- Tail sampling cần trace-aware routing và thường chạy trước batch.
- Theo dõi nội bộ Collector và kiểm thử lỗi trong staging để biết dữ liệu bị chặn ở lớp nào.
