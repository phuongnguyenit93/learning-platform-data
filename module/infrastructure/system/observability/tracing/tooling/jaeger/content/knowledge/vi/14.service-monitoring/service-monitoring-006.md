# Tính RED trực tiếp từ Elasticsearch/OpenSearch khi cấu hình hỗ trợ

Jaeger Service Performance Monitoring (SPM) cung cấp các chỉ số RED — Request, Error, Duration — theo service và operation trong tab **Monitor** của Jaeger UI. Ngoài cách tạo metric trước bằng SpanMetrics Connector rồi lưu vào Prometheus-compatible backend, Jaeger v2 còn hỗ trợ một kiến trúc trong đó Jaeger Query tính RED trực tiếp từ dữ liệu trace đã lưu trong Elasticsearch hoặc OpenSearch.

Ở chế độ truy vấn trực tiếp, OpenTelemetry Collector vẫn tiếp nhận span và chuyển chúng vào Jaeger storage như bình thường. Jaeger Query sử dụng cùng cụm Elasticsearch/OpenSearch để đọc trace và thực hiện các truy vấn tổng hợp phục vụ Monitor. Cách này bỏ nhu cầu về SpanMetrics Connector, metrics pipeline và một metrics storage riêng. Nó phù hợp khi hệ thống đã vận hành Elasticsearch/OpenSearch cho trace và muốn giảm số thành phần phải triển khai; đổi lại, truy vấn RED tạo thêm tải trực tiếp trên cụm lưu trace.

## 1. RED trong Jaeger SPM là gì?

RED là nhóm chỉ số mô tả lưu lượng và chất lượng xử lý của một service:

| Chỉ số | Ý nghĩa | Câu hỏi vận hành |
|---|---|---|
| Request rate | Tốc độ request/call theo thời gian | Service đang nhận bao nhiêu request mỗi giây? |
| Error rate | Tỷ lệ hoặc tốc độ request được đánh dấu lỗi | Có bao nhiêu request bị lỗi và tỷ lệ lỗi thay đổi ra sao? |
| Duration | Phân bố độ trễ xử lý, thường xem các phân vị P50, P75 và P95 | Request điển hình và request chậm đang mất bao lâu? |

Jaeger Monitor tổng hợp dữ liệu ở hai mức: service và operation bên trong service. Ở mức operation, UI còn có thể hiển thị **Impact**, một tín hiệu được tính từ latency nhân với request rate. Chỉ số này giúp ưu tiên operation có ảnh hưởng lớn: một operation rất chậm nhưng hiếm khi chạy có thể ít tác động hơn operation hơi chậm nhưng có lưu lượng rất cao.

Monitor giúp phát hiện service hoặc operation đáng chú ý mà người dùng chưa cần biết trước tên trace. Từ bảng tổng hợp, Jaeger UI có thể tạo sẵn truy vấn Search với service, operation và khoảng thời gian tương ứng để mở các trace cụ thể.

## 2. Hai kiến trúc SPM và vị trí của Elasticsearch/OpenSearch

Jaeger hỗ trợ hai cách tạo RED metrics:

| Kiến trúc | Cách tính RED | Thành phần bổ sung | Nơi lưu metrics |
|---|---|---|---|
| Pre-computed | SpanMetrics Connector tổng hợp span thành metrics trước khi truy vấn | Connector, metrics pipeline, exporter và metrics backend PromQL-compatible | Prometheus hoặc backend tương thích PromQL |
| Direct to storage | Jaeger Query thực hiện truy vấn tổng hợp trực tiếp trên trace data | Cấu hình metric backend trỏ đến Elasticsearch/OpenSearch đang lưu trace | Chính cụm Elasticsearch/OpenSearch lưu trace |

Trong kiến trúc trực tiếp:

```text
Ứng dụng / OpenTelemetry SDK
          |
          | OTLP
          v
OpenTelemetry Collector / Jaeger v2 receiver
          |
          v
     traces pipeline
          |
          v
 Jaeger storage exporter
          |
          v
 Elasticsearch / OpenSearch
   [trace documents đã lưu]
          ^                  ^
          | truy vấn trace   | truy vấn tổng hợp RED
          |                  |
          +------ Jaeger Query
                    |
                    v
             Jaeger UI Monitor
```

Jaeger Query đọc trace storage để trả Search và đồng thời chạy các truy vấn metrics trên backend được cấu hình. Không có một pipeline metrics riêng được tạo từ span. Đây là điểm khác biệt chính so với kiến trúc SpanMetrics Connector + Prometheus.

## 3. Điều kiện để dùng RED trực tiếp từ Elasticsearch/OpenSearch

Trước khi cấu hình, xác nhận các điều kiện sau:

1. **Phiên bản Jaeger hỗ trợ direct SPM:** khả năng này phụ thuộc release Jaeger v2. Đối chiếu tài liệu đúng phiên bản và image/binary đang chạy; không giả định mọi bản Jaeger v2 cũ đều có cùng tính năng.
2. **Trace storage là Elasticsearch hoặc OpenSearch:** direct querying chỉ được hỗ trợ với hai backend này trong kiến trúc được mô tả.
3. **Jaeger storage có metric backend:** dưới `extensions.jaeger_storage`, khai báo `metric_backends` và trỏ nó đến cấu hình Elasticsearch/OpenSearch tương ứng.
4. **Jaeger Query tham chiếu đúng backend:** `storage.traces` và `storage.metrics` trong `jaeger_query` phải trỏ đến backend đã khai báo.
5. **Monitor UI được bật:** đặt `monitor.menuEnabled=true` trong cấu hình UI mà Jaeger đang sử dụng.
6. **Trace có dữ liệu phù hợp:** ứng dụng cần gửi span với service name, operation, span kind và trạng thái đủ để Jaeger tổng hợp RED.

Collector vẫn cần receiver và exporter để đưa span vào Jaeger. Việc không cần SpanMetrics Connector chỉ áp dụng cho nhánh tạo metrics; không có nghĩa có thể bỏ OTLP receiver, traces pipeline hoặc Jaeger storage exporter.

## 4. Cấu hình trực tiếp với Elasticsearch

Khai báo Elasticsearch làm backend lưu trace, sau đó tái sử dụng cùng cấu hình dưới `metric_backends`. YAML anchor giúp tránh lặp lại URL, TLS, xác thực và cấu hình index giữa trace backend và metrics backend.

```yaml
extensions:
  jaeger_storage:
    backends:
      elasticsearch_trace_storage: &elasticsearch_config
        elasticsearch:
          server_urls:
            - http://elasticsearch:9200
          # Thêm auth, tls và indices theo môi trường thực tế.

    metric_backends:
      elasticsearch_trace_storage: *elasticsearch_config

  jaeger_query:
    storage:
      traces: elasticsearch_trace_storage
      metrics: elasticsearch_trace_storage

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

exporters:
  jaeger_storage_exporter:
    trace_storage: elasticsearch_trace_storage

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

Đây là khung cấu hình minh họa. `server_urls` phải trỏ đến cluster thực tế; nếu Elasticsearch yêu cầu xác thực hoặc TLS, cấu hình `auth`, `tls` và chứng thư theo storage backend đang dùng. Các tùy chọn index như `index_prefix`, shard, replica và rollover cần được chọn phù hợp với dung lượng trace. Không dùng HTTP không mã hóa hoặc bỏ xác thực trong môi trường production chỉ để làm ví dụ chạy được.

Điểm cần khớp:

- `backends.elasticsearch_trace_storage` định nghĩa trace backend.
- `metric_backends.elasticsearch_trace_storage` tái sử dụng cùng cấu hình bằng YAML alias.
- `jaeger_query.storage.traces` chọn backend để truy vấn trace.
- `jaeger_query.storage.metrics` chọn backend để tính RED.
- `jaeger_storage_exporter.trace_storage` ghi span vào đúng backend đó.

Nếu trace exporter ghi vào backend `A` nhưng Query metrics đọc backend `B`, Monitor có thể rỗng hoặc phản ánh dữ liệu khác với Search. Dùng cùng tên backend và cùng cấu hình giúp tránh sai lệch này.

## 5. Cấu hình trực tiếp với OpenSearch

Với OpenSearch, cấu trúc tương tự nhưng loại backend là `opensearch`:

```yaml
extensions:
  jaeger_storage:
    backends:
      opensearch_trace_storage: &opensearch_config
        opensearch:
          server_urls:
            - http://opensearch:9200
          # Thêm auth, tls và indices theo môi trường thực tế.

    metric_backends:
      opensearch_trace_storage: *opensearch_config

  jaeger_query:
    storage:
      traces: opensearch_trace_storage
      metrics: opensearch_trace_storage

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

exporters:
  jaeger_storage_exporter:
    trace_storage: opensearch_trace_storage

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
```

Trong cấu hình thực tế, thay URL bằng endpoint OpenSearch của môi trường và thêm xác thực, TLS, index prefix, shard/replica cùng các tùy chọn được phiên bản Jaeger hỗ trợ. Không dùng cùng một cấu hình `elasticsearch` cho OpenSearch; loại backend trong YAML phải là `opensearch`.

### Vì sao metric backend phải trỏ đến cùng storage?

SPM trực tiếp không đọc một bộ metric được xuất độc lập. Jaeger Query chạy các phép tổng hợp trên các document span đã được lưu. Do đó, metric backend phải hiểu cùng cụm, index và dữ liệu mà trace backend sử dụng. Tái sử dụng YAML anchor đảm bảo các tham số kết nối và index được đồng nhất; nếu cần cấu hình tách biệt, hãy xác nhận nó vẫn trỏ đến đúng dữ liệu trace.

## 6. Bật Monitor trong Jaeger UI

Sau khi cấu hình storage và Query, bật mục Monitor trong UI configuration:

```json
{
  "monitor": {
    "menuEnabled": true
  }
}
```

Đây là phần cấu hình UI, không phải block trong `jaeger_storage` hay `service.pipelines`. Jaeger Query cần được cấu hình đọc metrics từ Elasticsearch/OpenSearch; UI cần biết hiển thị menu Monitor. Cách mount hoặc tham chiếu file UI phụ thuộc deployment. Nếu UI dùng file cấu hình riêng, bảo đảm Jaeger Query/extension trỏ đúng `ui.config_file` và file đó có thuộc tính trên.

Sau khi thay cấu hình, khởi động lại hoặc rollout thành phần theo cơ chế triển khai để Jaeger nạp cấu hình mới. Mở Jaeger UI và xác nhận tab **Monitor** xuất hiện. Nếu tab không xuất hiện, kiểm tra UI configuration trước khi điều tra dữ liệu RED.

## 7. Dữ liệu span nào được dùng để tính RED?

RED trực tiếp được tính từ span đã được lưu trong Elasticsearch/OpenSearch. Chất lượng kết quả phụ thuộc vào dữ liệu instrumentation:

- **Service name:** resource `service.name` cần ổn định để Jaeger nhóm đúng service.
- **Operation name:** span name nên phản ánh route hoặc thao tác có cardinality hợp lý, ví dụ `GET /orders/{orderId}` thay vì gắn ID cụ thể.
- **Span kind:** Jaeger Monitor mặc định tập trung vào span kind `server` để tránh đếm hai lần cả ingress server span và egress client span của cùng lời gọi.
- **Error status:** instrumentation cần đánh dấu span lỗi theo quy ước OpenTelemetry để Jaeger phân biệt error với call bình thường.
- **Timestamp và duration:** start/end time cần hợp lệ để truy vấn theo thời gian và tính phân vị latency.

Nếu một operation chỉ có client span hoặc span kind là `unspecified`, nó có thể hiện trong Search nhưng không xuất hiện như mong đợi trong Monitor do truy vấn mặc định tập trung vào server spans. Kiểm tra instrumentation và span kind trước khi thay đổi backend.

### Sampling ảnh hưởng đến RED trực tiếp

Jaeger chỉ có thể tính từ trace/span đã được gửi và ghi vào storage. Nếu SDK head-sampling hoặc Collector tail-sampling loại một phần trace, các span đó không có trong dữ liệu mà Elasticsearch/OpenSearch truy vấn. Vì vậy, không nên mặc định request rate hoặc error rate trong Monitor bằng tổng số request thực tế khi sampling đang bật. Tỷ lệ sampling khác nhau giữa service hoặc operation cũng khiến việc so sánh số đếm thô cần thận trọng.

Để hiểu đầy đủ lưu lượng, đối chiếu RED từ trace với metric ứng dụng/gateway như request counter, error counter và latency histogram. Trace cung cấp hành trình chi tiết để điều tra; metric từ nguồn request có thể phản ánh tổng lưu lượng kể cả khi trace được lấy mẫu.

## 8. Đọc Request rate, Error rate, Duration và Impact

Trong Monitor, bắt đầu ở mức service để tìm nơi có lưu lượng, lỗi hoặc độ trễ bất thường, sau đó mở operation-level view.

| Chỉ số | Cách dùng | Điều cần chú ý |
|---|---|---|
| Request rate | Phát hiện tăng/giảm lưu lượng hoặc endpoint có tải cao | Sampling và span kind ảnh hưởng số liệu quan sát |
| Error rate | Tìm service/operation có lỗi tăng | Xác nhận instrumentation đặt error status đúng; lỗi nghiệp vụ không phải lúc nào cũng là HTTP 5xx |
| P50 | Đại diện mức latency trung vị | Ít nhạy với một số outlier lớn |
| P75 | Quan sát phần đuôi phân bố ở mức vừa | Hữu ích khi latency bắt đầu xấu đi với một nhóm request |
| P95 | Phát hiện request chậm ở phần đuôi | Nhạy với outlier và số lượng mẫu nhỏ |
| Impact | Ưu tiên operation kết hợp latency và request rate | Không thay thế đánh giá mức độ nghiêm trọng nghiệp vụ |

Ví dụ: `GET /catalog` có P95 cao nhưng chỉ chạy 0,2 request/giây; `POST /checkout` có P95 thấp hơn nhưng chạy 200 request/giây. Impact có thể làm nổi bật `POST /checkout` vì số lượng request bị ảnh hưởng lớn hơn. Khi chọn trace để điều tra, mở operation tương ứng và lọc theo khoảng thời gian đang thấy bất thường.

## 9. Ưu điểm và đánh đổi của direct querying

| Khía cạnh | Direct Elasticsearch/OpenSearch | SpanMetrics + Prometheus |
|---|---|---|
| Số thành phần | Ít thành phần hơn; dùng trace storage sẵn có | Cần connector, metrics exporter, metrics store và cấu hình Query |
| Dữ liệu nguồn | Query tổng hợp trên trace documents | Connector chuyển span thành metrics trước khi lưu |
| Tải truy vấn | Truy vấn RED cạnh tranh tài nguyên với trace search/write trên cluster storage | Metrics query tách khỏi trace storage và chạy trên metrics backend |
| Chi phí lưu trữ | Không cần lưu thêm bộ metrics RED riêng | Có thêm time series, index/retention và chi phí metrics backend |
| Khả năng mở rộng | Phụ thuộc năng lực aggregation của Elasticsearch/OpenSearch và cách index trace | Phụ thuộc năng lực metrics backend và cardinality của spanmetrics |
| Vận hành | Ít pipeline hơn, nhưng cần theo dõi tác động query lên trace backend | Nhiều thành phần hơn, nhưng tách tải đọc metrics khỏi trace storage |

Direct querying phù hợp khi đã có Elasticsearch/OpenSearch đủ năng lực, lưu lượng và thời gian truy vấn RED nằm trong ngân sách cluster. Nếu trace storage đang sát giới hạn CPU, heap, I/O hoặc search latency, việc thêm aggregation có thể ảnh hưởng cả ingestion lẫn trace search. Khi đó, tách metrics sang Prometheus-compatible backend có thể giúp cô lập tải.

## 10. Hiệu năng và vận hành Elasticsearch/OpenSearch

RED direct không tạo time series riêng trước; Jaeger Query tính kết quả khi có yêu cầu Monitor. Điều này giảm pipeline và lưu trữ metrics bổ sung, nhưng làm chi phí aggregation xuất hiện ở thời điểm truy vấn.

Các yếu tố cần đánh giá:

- **Số lượng span documents:** dữ liệu càng lớn, phạm vi truy vấn và aggregation càng quan trọng.
- **Time range và step:** khoảng thời gian dài hoặc step nhỏ có thể tạo nhiều điểm dữ liệu và tăng tải query.
- **Index layout:** index prefix, rollover, shard và replica ảnh hưởng khả năng phân phối truy vấn.
- **Mapping và field:** service, operation, span kind, status và timestamp cần được lưu theo mapping phù hợp cho filter/aggregation.
- **Concurrent users:** nhiều người mở Monitor cùng lúc có thể tạo nhiều truy vấn tổng hợp.
- **Retention:** dữ liệu đã hết hạn không còn tham gia các truy vấn lịch sử.
- **Resource isolation:** Jaeger Query và ingestion exporter cùng dựa vào backend; cần theo dõi search thread pool, heap, CPU, disk I/O và rejected requests.

Không tăng số shard hoặc thời gian truy vấn chỉ dựa trên một biểu đồ rỗng. Đầu tiên, xác nhận dữ liệu span và cấu hình backend; sau đó mới tối ưu index, shard, time range và tài nguyên theo metric thực tế của Elasticsearch/OpenSearch.

## 11. Bảo mật và kết nối backend

Jaeger Query cần quyền đọc dữ liệu trace và thực hiện aggregation trên Elasticsearch/OpenSearch. Cấu hình backend phải có endpoint, TLS và thông tin xác thực phù hợp. Trong production:

- Dùng HTTPS/TLS và xác minh chứng thư CA.
- Dùng tài khoản/service identity có quyền tối thiểu cần thiết để đọc index trace và thực hiện aggregation.
- Quản lý username/password/API key bằng Secret hoặc secret manager; không commit credential vào YAML.
- Giới hạn mạng để chỉ Jaeger có thể truy cập backend cần thiết.
- Đánh giá multi-tenancy và quyền truy cập nếu nhiều nhóm dùng chung cluster.
- Tránh ghi thông tin nhạy cảm vào span attributes vì RED query và trace search có thể truy cập cùng dữ liệu.

Metric backend direct tái sử dụng backend trace, do đó quyền và phạm vi dữ liệu cần được đánh giá cùng nhau. Không nên mở rộng quyền Jaeger Query đến mọi index của cluster nếu chỉ cần truy cập index Jaeger.

## 12. Chẩn đoán khi Monitor không có dữ liệu

Hãy kiểm tra từ nguồn trace đến truy vấn metrics:

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không thấy tab Monitor | `monitor.menuEnabled` chưa bật hoặc UI chưa nạp file cấu hình | Kiểm tra UI config, `ui.config_file` và rollout |
| Search có trace nhưng Monitor trống | `metric_backends` chưa khai báo, Query chưa trỏ `storage.metrics` hoặc backend không hỗ trợ direct query | Đối chiếu `jaeger_storage.metric_backends` và `jaeger_query.storage.metrics` |
| Trace ghi vào Elasticsearch nhưng Monitor truy vấn OpenSearch khác | Tên backend trong Query không khớp với trace storage | Đảm bảo `storage.traces` và `storage.metrics` trỏ đến đúng backend |
| Service có trong Search nhưng thiếu ở Monitor | Span kind không phải `server`, service name thiếu hoặc instrumentation không chuẩn hóa | Mở span, kiểm tra `service.name`, `span.kind` và operation |
| Error rate bằng 0 dù có request lỗi | Span không có error status phù hợp hoặc lỗi chỉ được ghi trong log | Kiểm tra span status, exception event và cách instrumentation đánh dấu lỗi |
| Monitor chậm hoặc timeout | Aggregation nặng, cluster storage quá tải hoặc time range quá rộng | Theo dõi CPU, heap, search latency, rejected requests và giới hạn time range |
| RED thấp hơn request counter của ứng dụng | Sampling, mất span hoặc chỉ tính server spans | So sánh sampling policy, receiver/exporter metrics và application metrics |
| Kết quả cũ hoặc thiếu khoảng thời gian | Retention/index rollover hoặc clock/timestamp không đúng | Kiểm tra index, retention, timestamp và timezone truy vấn |
| Lỗi xác thực hoặc 403 | Jaeger thiếu quyền đọc/aggregation hoặc credential hết hạn | Kiểm tra role, token, TLS và log Jaeger Query |

### Quy trình kiểm tra từng bước

1. Tìm một trace mới trong tab Search để xác nhận ứng dụng gửi span và Jaeger ghi được dữ liệu.
2. Mở span và kiểm tra `service.name`, operation, span kind, status và timestamp.
3. Xác nhận Jaeger Query có `storage.traces` và `storage.metrics` trỏ đúng tên backend.
4. Xác nhận `jaeger_storage.metric_backends` có backend cùng loại và cùng cấu hình kết nối trace storage.
5. Kiểm tra log Jaeger Query để tìm lỗi kết nối, query, mapping hoặc aggregation.
6. Kiểm tra health và metric của Elasticsearch/OpenSearch, bao gồm rejected search requests, heap và latency.
7. Mở rộng hoặc thu hẹp time range có kiểm soát để xác nhận dữ liệu nằm trong retention.
8. Nếu service không xuất hiện, kiểm tra span kind; Jaeger Monitor mặc định dùng server spans để tránh đếm trùng client/server.

Direct mode không có SpanMetrics Connector, nên không cần tìm metric `calls_total` hoặc histogram do connector tạo trong Prometheus. Nếu cấu hình đang dùng direct Elasticsearch/OpenSearch, hãy điều tra truy vấn Jaeger Query và trace storage trước.

## 13. Bài thực hành bật RED trực tiếp từ OpenSearch

Thực hiện trong môi trường local hoặc staging có Jaeger v2 và OpenSearch:

1. Khởi chạy OpenSearch và xác nhận Jaeger có thể kết nối đến endpoint.
2. Cấu hình `jaeger_storage.backends` với backend `opensearch_trace_storage`.
3. Thêm `jaeger_storage.metric_backends.opensearch_trace_storage` bằng alias trỏ đến cùng cấu hình OpenSearch.
4. Đặt `jaeger_query.storage.traces` và `jaeger_query.storage.metrics` cùng là `opensearch_trace_storage`.
5. Bật OTLP receiver, traces pipeline và Jaeger storage exporter để ghi span vào backend.
6. Bật `monitor.menuEnabled=true` trong UI configuration.
7. Khởi động Jaeger, gửi trace từ một service có `service.name`, server span và trạng thái lỗi/OK rõ ràng.
8. Xác nhận trace xuất hiện trong Search trước khi mở Monitor.
9. Mở tab Monitor, chọn service và operation, xem request rate, error rate, P50/P75/P95 và khoảng thời gian.
10. Tạo thêm request lỗi có kiểm soát và kiểm tra error rate thay đổi; so sánh với span status trong trace.
11. Theo dõi tài nguyên OpenSearch khi mở Monitor nhiều lần để đánh giá chi phí aggregation.

Kết quả đạt yêu cầu khi Jaeger UI hiển thị RED mà không cần SpanMetrics Connector hoặc metrics backend riêng; Jaeger Query đọc được cả trace và metrics từ cùng OpenSearch backend; service/operation xuất hiện đúng khi instrumentation cung cấp server span phù hợp.

## 14. Checklist trước khi bật direct SPM production

- [ ] Phiên bản Jaeger v2 đang chạy hỗ trợ direct SPM từ Elasticsearch/OpenSearch.
- [ ] Elasticsearch/OpenSearch là backend trace storage được Jaeger hỗ trợ.
- [ ] `jaeger_storage.metric_backends` tham chiếu đúng cấu hình backend.
- [ ] `jaeger_query.storage.traces` và `storage.metrics` trỏ cùng backend mong muốn.
- [ ] Storage exporter ghi trace vào đúng backend mà Query sử dụng.
- [ ] UI có `monitor.menuEnabled=true` và đã nạp cấu hình mới.
- [ ] Instrumentation đặt `service.name`, operation, server span kind và error status đúng.
- [ ] Sampling policy được tính đến khi diễn giải request rate và error rate.
- [ ] Backend có mapping/index, retention, shard và tài nguyên phù hợp cho aggregation.
- [ ] Jaeger Query có quyền đọc và aggregation tối thiểu cần thiết.
- [ ] TLS, credential và network policy được cấu hình an toàn.
- [ ] Đã kiểm tra tải truy vấn Monitor cùng tải ingestion/Search trong staging.
- [ ] Có metric/log theo dõi lỗi Query và sức khỏe Elasticsearch/OpenSearch.

Tính RED trực tiếp từ Elasticsearch/OpenSearch giúp Jaeger v2 triển khai SPM với ít thành phần hơn: trace vẫn đi qua Collector và được lưu như thường lệ, còn Jaeger Query tính Request, Error và Duration ngay trên dữ liệu trace. Điều kiện quan trọng là khai báo `metric_backends`, trỏ `jaeger_query.storage.metrics` đến đúng backend, bật Monitor UI và bảo đảm span có dữ liệu instrumentation phù hợp. Cách này loại bỏ pipeline metrics riêng nhưng chuyển thêm tải aggregation sang cụm trace storage, vì vậy cần đánh giá hiệu năng và sampling trước khi dùng kết quả làm chỉ số vận hành chính.

## Tài liệu tham khảo

- [Jaeger v2 - Service Performance Monitoring](https://www.jaegertracing.io/docs/2.dev/architecture/spm/)
- [Jaeger - Elasticsearch storage configuration](https://www.jaegertracing.io/docs/2.dev/storage/elasticsearch/)
- [Jaeger - OpenSearch storage configuration](https://www.jaegertracing.io/docs/2.dev/storage/opensearch/)
- [Jaeger - Monitoring](https://www.jaegertracing.io/docs/2.dev/operations/monitoring/)
