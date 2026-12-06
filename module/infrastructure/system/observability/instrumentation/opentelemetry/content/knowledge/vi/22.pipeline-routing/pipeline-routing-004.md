# Nối traces sang metrics bằng spanmetrics connector

Traces cho biết một request đi qua những service nào, mỗi span mất bao lâu và lỗi xuất hiện ở bước nào. Metrics cho biết xu hướng tổng hợp theo thời gian như số request mỗi giây, tỷ lệ lỗi và phân bố latency. Nếu chỉ có traces, nhóm vận hành phải truy vấn từng trace để đánh giá xu hướng; nếu chỉ có metrics, nhóm vận hành khó lần từ một điểm bất thường tới request cụ thể.

OpenTelemetry Collector có thể chuyển thông tin từ spans thành metrics bằng **spanmetrics connector**. Connector nhận spans từ traces pipeline, tổng hợp số lần gọi và thời lượng, rồi phát metrics vào metrics pipeline. Từ metrics, dashboard có thể theo dõi RED (Rate, Errors, Duration); khi cần điều tra một khoảng thời gian hoặc một nhóm request, exemplar có thể tạo liên kết từ metric data point về trace tương ứng.

Trong module **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY**, spanmetrics connector nối hai tín hiệu traces và metrics để các ứng dụng Java/Spring Boot có góc nhìn tổng hợp mà vẫn giữ khả năng drill down vào trace. Connector không thay thế metrics nghiệp vụ hoặc metrics được ghi trực tiếp bằng SDK; nó tạo metrics kỹ thuật từ những spans mà Collector thực sự nhận được.

## 1. Spanmetrics connector làm gì?

Spanmetrics connector đọc các spans đã hoàn tất và nhóm chúng theo những chiều được cấu hình. Từ mỗi nhóm, connector tạo các metric tổng hợp, thường gồm:

- **Calls:** bộ đếm số span/call thuộc nhóm.
- **Duration:** histogram thời lượng của các span thuộc nhóm.

Các metric này hỗ trợ mô hình RED:

| RED | Dữ liệu từ spanmetrics | Câu hỏi vận hành |
|---|---|---|
| Rate | Số calls trong một khoảng thời gian | Service hoặc operation nhận bao nhiêu request? |
| Errors | Calls được phân nhóm theo span status hoặc thuộc tính lỗi | Tỷ lệ thao tác thất bại là bao nhiêu? |
| Duration | Histogram thời lượng span | Latency p50, p95, p99 thay đổi ra sao? |

Connector không đo một request mới. Nó tổng hợp những span đã được tạo bởi instrumentation trong ứng dụng hoặc bởi Collector upstream. Chất lượng metrics phụ thuộc vào việc span có đúng boundary, span name, kind, status và attributes hay không.

## 2. Connector có hai vai trò trong Collector

Trong OpenTelemetry Collector, connector là component nối hai pipeline. Spanmetrics được dùng ở hai vị trí:

1. Là **exporter** của traces pipeline để nhận spans sau khi các trace processors chạy.
2. Là **receiver** của metrics pipeline để phát các metrics đã tổng hợp.

~~~mermaid
flowchart LR
    A[OTLP receiver] --> B[Traces pipeline]
    B --> C[Span processors]
    C --> D[spanmetrics connector]
    D --> E[Metrics pipeline]
    E --> F[Metric processors]
    F --> G[Metrics exporter]
    C --> H[Trace exporter]
~~~

Connector ID phải giống nhau ở cả hai phía. Ví dụ, nếu khai báo component là spanmetrics, traces pipeline tham chiếu exporter spanmetrics và metrics pipeline tham chiếu receiver spanmetrics. Không đặt connector vào danh sách processors.

## 3. Cấu hình tối thiểu nối traces sang metrics

Ví dụ sau nhận OTLP spans, gửi bản gốc tới trace backend và đồng thời đưa spans vào spanmetrics connector. Connector phát metrics sang Prometheus exporter:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  batch:
    timeout: 5s

connectors:
  spanmetrics:
    namespace: traces.span.metrics
    metrics_flush_interval: 15s

exporters:
  otlp/traces:
    endpoint: traces-backend:4317
    tls:
      insecure: true
  prometheus:
    endpoint: 0.0.0.0:9464

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/traces, spanmetrics]
    metrics:
      receivers: [spanmetrics]
      processors: [memory_limiter, batch]
      exporters: [prometheus]
~~~

Đây là cấu hình minh họa cho Collector distribution có spanmetrics connector và Prometheus exporter. insecure: true chỉ phù hợp môi trường thử nghiệm trong mạng được bảo vệ; production cần TLS và xác thực. Nếu dùng metrics backend qua OTLP, thay Prometheus exporter bằng OTLP metrics exporter tương ứng.

Hai pipeline có trách nhiệm riêng:

- Traces pipeline chuyển spans gốc tới trace backend và gửi một nhánh dữ liệu tới connector.
- Metrics pipeline nhận metrics do connector tạo, áp dụng processor cho metrics rồi export tới metrics backend.

Nếu chỉ khai báo connector trong phần connectors mà không tham chiếu nó ở cả traces và metrics pipelines, dữ liệu sẽ không được nối qua connector.

## 4. Các metric được tạo ra

Với namespace mặc định hoặc namespace được cấu hình, spanmetrics thường tạo metric calls dạng Counter và duration dạng Histogram. Khi dùng namespace traces.span.metrics, tên metric thường có dạng:

- traces.span.metrics.calls
- traces.span.metrics.duration

Calls biểu diễn số span được tổng hợp theo nhóm dimension. Duration biểu diễn phân bố thời lượng span, thường dùng đơn vị giây. Tên metric, unit, kiểu aggregation và các default dimensions có thể thay đổi theo phiên bản connector; hãy xác nhận output của đúng Collector distribution trước khi tạo dashboard.

Các dimensions mặc định thường bao gồm span name, span kind và status code của span. Có thể bổ sung dimensions để phân tích theo HTTP method, route hoặc RPC method. Không nên đưa mọi span attribute vào metric dimensions vì mỗi tổ hợp giá trị tạo ra một time series riêng.

## 5. Chọn dimensions có cardinality thấp

Dimensions quyết định cách connector nhóm spans thành các metric series. Chọn dimensions dựa trên câu hỏi vận hành cần trả lời:

| Dimension | Giá trị điển hình | Nhận xét |
|---|---|---|
| span.name | GET /orders/{orderId}, inventory.reserve | Phải là tên ổn định, không chứa ID động |
| span.kind | SERVER, CLIENT, INTERNAL | Phân biệt loại thao tác |
| status.code | UNSET, OK, ERROR | Phân nhóm trạng thái span |
| http.request.method | GET, POST, PUT | Tập giá trị nhỏ |
| http.route | /orders/{orderId} | Dùng route template, không dùng raw path |
| http.response.status_code | 200, 404, 503 | Có thể dùng để phân tích HTTP response |
| rpc.service / rpc.method | InventoryService / ReserveStock | Tập method thường hữu hạn |

Tránh dimensions như user ID, order ID, session ID, trace ID, request ID hoặc URL đầy đủ. Những giá trị này có cardinality cao, làm tăng số time series, bộ nhớ và chi phí lưu trữ.

Ví dụ cấu hình dimensions:

~~~yaml
connectors:
  spanmetrics:
    namespace: traces.span.metrics
    dimensions:
      - name: http.request.method
        default: _OTHER
      - name: http.route
        default: /unknown
      - name: http.response.status_code
      - name: rpc.service
      - name: rpc.method
    metrics_flush_interval: 15s
~~~

Giá trị default được dùng khi span không có dimension tương ứng. Chọn default có nghĩa rõ ràng và không nhập các trường hợp thiếu dữ liệu vào một giá trị hợp lệ giả. Ví dụ, nếu route không được instrumentation cung cấp, /unknown giúp phân biệt route chưa xác định với route thật.

## 6. Giới hạn cardinality và dimension cache

Số time series có thể tăng nhanh theo tích của các dimension. Nếu có 8 HTTP methods, 40 routes, 6 status values và 4 span kinds, số tổ hợp lý thuyết đã có thể lên tới:

\[
8 \times 40 \times 6 \times 4 = 7{,}680
\]

Con số này còn tăng khi có thêm service, region hoặc dependency. Một dimension chứa ID duy nhất có thể khiến số tổ hợp tăng gần theo số request.

Spanmetrics connector có cấu hình cache/cardinality để giới hạn số tổ hợp dimension được theo dõi. Ví dụ:

~~~yaml
connectors:
  spanmetrics:
    dimensions_cache_size: 2000
    dimensions:
      - name: http.request.method
      - name: http.route
      - name: http.response.status_code
~~~

Cache size không phải mục tiêu cardinality cần đạt mà là giới hạn tài nguyên. Khi giới hạn bị chạm, connector có thể không giữ thêm tổ hợp dimension mới theo hành vi của phiên bản đang dùng. Theo dõi log/metrics của connector và kiểm tra cách phiên bản xử lý overflow; không giả định các dimension mới sẽ luôn được giữ hoặc tự động được gộp an toàn.

Nếu cardinality cao, trước tiên loại dimension không cần thiết và chuẩn hóa route/span name. Tăng cache size chỉ nên thực hiện khi có bằng chứng heap còn đủ và backend có thể tiếp nhận thêm series.

## 7. Histogram buckets cho duration

Duration histogram cho biết phân bố thời gian của spans. Bucket cần phản ánh ngưỡng latency quan trọng của service và SLO. Nếu hệ thống có mục tiêu p95 dưới 300 ms, cần có bucket quanh vùng đó để phân tích.

Ví dụ:

~~~yaml
connectors:
  spanmetrics:
    histogram:
      explicit:
        buckets:
          - 2ms
          - 5ms
          - 10ms
          - 25ms
          - 50ms
          - 100ms
          - 250ms
          - 500ms
          - 1s
          - 2s
          - 5s
    metrics_flush_interval: 15s
~~~

Bucket càng dày thì histogram càng chi tiết nhưng có thể tạo nhiều dữ liệu hơn. Bucket quá thưa khiến percentile ở vùng SLO khó ước lượng; bucket quá dày làm tăng số điểm dữ liệu và chi phí. Chọn ngưỡng theo latency thực tế, không sao chép một bộ bucket cho mọi service.

Duration từ span được tổng hợp theo thời gian của span. Đối với server span, đó thường là thời gian xử lý request ở server boundary; đối với client span, đó là thời gian gọi dependency. Không gộp hai loại span nếu mục tiêu dashboard là so sánh server latency với dependency latency.

## 8. Phân biệt span duration với HTTP/RPC metrics có sẵn

Spanmetrics tạo metrics từ spans. HTTP instrumentation hoặc RPC instrumentation cũng có thể phát metrics trực tiếp từ SDK/Agent. Hai nguồn có thể cùng đo một boundary.

| Nguồn | Dữ liệu | Khi nên dùng |
|---|---|---|
| HTTP/RPC metrics từ SDK/Agent | Metrics được instrument trực tiếp theo semantic conventions | Cần metric chuẩn từ instrumentation và không phụ thuộc Collector span conversion |
| Spanmetrics connector | Metrics tổng hợp từ spans mà Collector nhận được | Cần tạo RED metrics từ trace spans hoặc dùng chung span dimensions |
| Metrics nghiệp vụ tự định nghĩa | Sự kiện/đại lượng nghiệp vụ do ứng dụng ghi | Cần đo order created, payment accepted, inventory reserved... |

Trước khi dùng cả metric trực tiếp và metric spanmetrics cho cùng dashboard, xác định chúng có cùng semantics, boundary, unit và aggregation không. Nếu cả hai cùng đo một request, query không được cộng hai nguồn như hai nhóm request độc lập.

## 9. Resource attributes và nhóm metric theo service

Spanmetrics giữ thông tin Resource của spans để metrics có thể được phân biệt theo service hoặc môi trường. Resource attributes thường cần có:

- service.name
- service.namespace
- service.version
- deployment.environment.name
- Các thuộc tính cloud/container/kubernetes cần cho vận hành

Ví dụ, hai dịch vụ có cùng span name GET /health vẫn phải được phân biệt bằng service.name. Nếu Resource identity thiếu hoặc không ổn định, metrics từ nhiều service có thể bị gộp sai hoặc dashboard khó lọc.

Một số phiên bản connector có cấu hình resource_metrics_key_attributes để xác định những Resource attributes dùng làm khóa nhóm Resource metrics. Chỉ đưa vào những key ổn định và cần thiết. Khi nâng cấp connector, kiểm tra semantics của thuộc tính này và hành vi khi Resource thiếu một key.

Không đưa service.instance.id vào dimension của mọi metric nếu dashboard chỉ cần cấp service; instance identity có thể làm tăng số series. Giữ Resource attributes cần thiết để drill down theo instance khi backend hỗ trợ, nhưng chỉ truy vấn theo instance khi có nhu cầu.

## 10. Exemplars liên kết metrics với traces

Exemplar là mẫu measurement gắn thêm trace context để người dùng có thể chuyển từ metric data point tới một trace đại diện. Với spanmetrics connector, exemplar có thể giúp điều tra một bucket latency cao hoặc một nhóm call cụ thể.

Ví dụ bật exemplars:

~~~yaml
connectors:
  spanmetrics:
    exemplars:
      enabled: true
    histogram:
      explicit:
        buckets: [10ms, 50ms, 100ms, 250ms, 500ms, 1s, 2s]
~~~

Exemplar không lưu toàn bộ traces bên trong metrics và không bảo đảm mọi data point đều có trace link. Sự hiện diện của exemplar phụ thuộc cấu hình, dữ liệu span, sampling và khả năng hỗ trợ của exporter/backend. Trace được tham chiếu phải còn tồn tại trong trace backend và có thể truy cập theo retention policy.

Để exemplar hữu ích, bảo đảm trace ID được giữ qua Collector và backend metrics hỗ trợ exemplar query/link. Nếu trace bị head-sampled trước khi tới Collector, connector không thể tạo exemplar từ span đã bị loại bỏ.

## 11. Sampling ảnh hưởng spanmetrics thế nào?

Spanmetrics chỉ tổng hợp spans mà connector nhận được. Nếu Java Agent dùng head sampling và loại một trace trước khi export, Collector không nhận được spans đó và calls/duration metrics từ connector không tính chúng.

Tail sampling ở Collector cũng có thể làm thay đổi tập spans mà connector nhìn thấy. Processor chạy trước exporter trong traces pipeline. Nếu tail_sampling đứng trước spanmetrics connector, chỉ spans còn lại sau sampling được đưa tới connector.

Điều này quan trọng khi dùng metrics cho SLO hoặc error rate:

- Nếu metrics phải phản ánh toàn bộ request đã được instrument, connector cần nhận đầy đủ spans ở ranh giới tương ứng.
- Nếu connector chỉ nhận sampled spans, metrics là thống kê trên tập mẫu và có thể cần điều chỉnh cách diễn giải.
- Nếu cần traces được tail-sampled nhưng spanmetrics tính trên toàn bộ spans Collector nhận, có thể tách traces thành hai pipeline: một pipeline đưa spans vào spanmetrics trước tail sampling, pipeline khác áp dụng tail sampling rồi export trace.

Ví dụ mô hình hai nhánh:

~~~yaml
service:
  pipelines:
    traces/spanmetrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [spanmetrics]

    traces/sampled:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [otlp/traces]

    metrics:
      receivers: [spanmetrics]
      processors: [memory_limiter, batch]
      exporters: [otlp/metrics]
~~~

Ví dụ yêu cầu Collector hỗ trợ fan-out cùng OTLP receiver vào nhiều traces pipelines và có tail_sampling processor được cấu hình riêng. Kiểm tra cấu hình với đúng Collector version. Dù tách pipeline, spans đã bị SDK head sampling loại bỏ trước khi đến Collector vẫn không thể được phục hồi.

## 12. Đặt tail sampling và spanmetrics đúng thứ tự

Nếu mục tiêu là tính metrics từ mọi span nhận được nhưng chỉ lưu một phần traces, cần hai nhánh độc lập như ví dụ trên. Nếu chỉ có một traces pipeline với:

~~~yaml
processors: [memory_limiter, tail_sampling, batch]
exporters: [spanmetrics, otlp/traces]
~~~

thì cả spanmetrics connector và trace exporter đều nhận dữ liệu sau tail sampling. Metrics vì vậy chỉ phản ánh spans được tail sampler giữ lại.

Ngược lại, nếu traces pipeline chạy:

~~~yaml
processors: [memory_limiter, batch]
exporters: [spanmetrics, otlp/traces]
~~~

spanmetrics nhận spans trước sampling ở Collector vì pipeline này không có tail sampler. Nếu cần sampling trace, đưa tail sampler vào một pipeline riêng cho trace backend.

Không coi spanmetrics là cơ chế sampling. Connector tổng hợp các spans nó nhận; quyết định sampling thuộc SDK sampler hoặc Collector tail_sampling processor.

## 13. Aggregation temporality và flush interval

Spanmetrics connector cần xuất metrics theo aggregation temporality phù hợp với backend. Hai dạng thường gặp:

- **Cumulative:** điểm dữ liệu phản ánh tổng tích lũy từ một mốc bắt đầu.
- **Delta:** điểm dữ liệu phản ánh phần tăng trong một khoảng thời gian.

Ví dụ cấu hình cumulative:

~~~yaml
connectors:
  spanmetrics:
    aggregation_temporality: AGGREGATION_TEMPORALITY_CUMULATIVE
    metrics_flush_interval: 15s
~~~

Temporality phải tương thích với exporter và metrics backend. Nếu backend hoặc downstream processor kỳ vọng delta nhưng nhận cumulative, phép tính rate có thể sai; ngược lại, delta bị hiểu thành cumulative cũng làm tổng bị sai.

metrics_flush_interval quyết định chu kỳ connector phát các metrics đã tổng hợp. Interval ngắn làm metrics cập nhật nhanh hơn nhưng tăng số lần flush và lượng dữ liệu; interval dài giảm overhead nhưng dashboard phản ánh chậm hơn. Chọn interval dựa trên yêu cầu freshness và khả năng ingest.

Một số phiên bản còn có metrics_expiration để loại metric series không được cập nhật trong một khoảng thời gian. Dùng cấu hình này để tránh giữ series cũ không còn hoạt động, nhưng xác nhận semantics và default của version đang dùng.

## 14. Events và metrics từ span events

Một span có thể chứa events như exception hoặc các sự kiện quan trọng trong vòng đời thao tác. Spanmetrics connector ở một số phiên bản hỗ trợ cấu hình tạo metrics từ span events. Tuy nhiên, event metrics khác với calls và duration:

- Calls đếm span.
- Duration đo thời lượng span.
- Event metrics đếm các event phù hợp với cấu hình.

Không bật event aggregation chỉ vì mọi span đều có thể có events. Chọn event cần đếm, giới hạn dimensions và xác định semantics rõ. Ví dụ đếm exception events có thể hữu ích, nhưng nếu ứng dụng ghi nhiều event cho cùng một lỗi ở nhiều lớp, số đếm không còn tương đương số request lỗi.

Kiểm tra tính năng events và schema cấu hình của spanmetrics connector trong Collector distribution đang dùng; không phải mọi phiên bản đều hỗ trợ cùng cách cấu hình.

## 15. Kết hợp spanmetrics với các processor khác

Spanmetrics connector nhận spans sau các processors được liệt kê trong traces pipeline. Do đó, các thay đổi trước connector cũng ảnh hưởng metrics:

- Resource processor có thể bổ sung service/environment identity mà metrics kế thừa.
- Transform processor có thể chuẩn hóa span name hoặc attributes trước khi connector nhóm dữ liệu.
- Filter processor có thể loại spans, làm calls/duration metrics giảm tương ứng.
- Tail sampling có thể loại spans trước connector nếu đặt trong cùng pipeline.
- Batch processor gom spans để chuyển tiếp, nhưng không thay thế dimension aggregation của spanmetrics.

Ví dụ nếu muốn spanmetrics nhóm theo HTTP route đã chuẩn hóa, đặt transform trước connector exporter. Nếu filter bỏ health-check spans trước connector, calls metrics sẽ không tính health checks. Hãy xem đây là một quyết định về semantics, không chỉ là tối ưu chi phí.

## 16. Không nhầm spanmetrics với connector khác

Collector có nhiều connectors. Spanmetrics chuyển spans thành metrics. Các connector khác có thể tạo tín hiệu hoặc nối pipeline theo mục đích khác, nhưng không thay thế trực tiếp spanmetrics.

| Thành phần | Đầu vào | Đầu ra hoặc chức năng |
|---|---|---|
| spanmetrics connector | Traces/spans | Metrics calls và duration |
| Service graph connector | Traces/spans từ các service | Metrics về quan hệ gọi giữa service |
| Routing connector/processor | Telemetry và điều kiện routing | Chuyển dữ liệu tới pipeline/đích phù hợp |
| Count connector nếu có | Telemetry records | Metrics đếm record theo cấu hình |

Nếu cần biết service A gọi service B bao nhiêu lần và latency giữa hai service, service graph có thể phù hợp hơn. Nếu cần RED metrics theo span name, kind, status và dimensions, spanmetrics là lựa chọn trực tiếp. Có thể kết hợp nhiều connector khi mỗi connector trả lời một câu hỏi khác nhau, nhưng phải kiểm soát số pipeline và chi phí xử lý.

## 17. Diễn giải metrics và xây dashboard RED

Một dashboard RED cơ bản có thể gồm:

1. **Rate:** số calls mỗi giây theo service, operation hoặc route.
2. **Errors:** số calls có span status ERROR và tỷ lệ lỗi trên tổng calls.
3. **Duration:** p50, p95, p99 từ duration histogram.

Khi tạo query, phải nhóm theo Resource/service và dimensions có ý nghĩa. Không cộng metrics từ server spans và client spans nếu câu hỏi chỉ liên quan request đến service; chúng là hai boundary khác nhau. Có thể tách dashboard server-side và dependency-side.

Nếu spanmetrics tạo calls cho cả span kind SERVER, CLIENT và INTERNAL, lọc theo span.kind để đo đúng loại thao tác. Ví dụ:

- Server RED: chỉ chọn server spans.
- Dependency RED: chỉ chọn client spans.
- Business operation RED: chỉ chọn internal spans có tên operation ổn định.

Error rate nên dùng cùng một tập spans cho tử số và mẫu số. Nếu một query chỉ lọc ERROR ở client spans còn mẫu số lấy cả server và client, tỷ lệ sẽ không có ý nghĩa.

## 18. Kiểm thử spanmetrics end-to-end

Một bài test thực tế nên gửi các spans có dữ liệu biết trước:

1. Gửi một server span thành công với method GET và route template cố định.
2. Gửi một server span lỗi với status ERROR.
3. Gửi một client span gọi dependency.
4. Gửi một span INTERNAL cho operation nghiệp vụ.
5. Xác nhận connector tạo calls và duration metrics theo đúng groups.
6. Kiểm tra dimensions có span name, kind, status và các dimensions đã cấu hình.
7. Kiểm tra histogram buckets chứa thời lượng mong đợi.
8. Bật exemplar và xác nhận trace context có thể được truy xuất nếu backend hỗ trợ.
9. Gửi dimension mới vượt cache limit trong môi trường test và quan sát hành vi overflow.
10. So sánh metrics khi head sampling hoặc tail sampling được bật để xác nhận tập spans đầu vào.

Có thể dùng debug exporter cho metrics trong môi trường test để xem metric name, type, unit, Resource và data points. Không bật debug exporter lâu dài nếu output có thể chứa thông tin nội bộ hoặc dữ liệu nhạy cảm.

## 19. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không có metrics từ spanmetrics | Connector chưa được nối ở một trong hai pipeline | Kiểm tra exporter traces và receiver metrics cùng component ID |
| Có calls nhưng thiếu duration | Cấu hình histogram hoặc version connector không tương thích | Kiểm tra connector config và metric output |
| Metrics thiếu một service | Resource/service identity không có hoặc spans bị filter | Kiểm tra Resource attributes và processor order |
| Calls thấp hơn request count | SDK head sampling hoặc Collector tail sampling trước connector | Kiểm tra sampler và pipeline branch |
| Error rate bằng 0 dù có lỗi HTTP | Span status không được đặt ERROR hoặc chỉ kiểm tra HTTP code | Kiểm tra status.code và HTTP response attributes |
| Time series tăng mạnh | Dimensions chứa ID động hoặc span name không ổn định | Giảm dimensions, dùng route template và tên operation cố định |
| Exemplar không có trace link | Exemplar tắt, backend không hỗ trợ hoặc trace không được lưu | Kiểm tra connector, exporter và trace retention |
| Latency percentile không hợp lý | Histogram buckets không phù hợp hoặc trộn span kinds | Kiểm tra unit, buckets và filter span.kind |
| Metric bị reset hoặc rate sai | Temporality không khớp backend | Kiểm tra cumulative/delta và cách query |
| Metric cũ tồn tại lâu | Series không expire hoặc backend retention dài | Kiểm tra metrics_expiration và retention backend |

## 20. Quy trình triển khai spanmetrics

1. Xác định spans nào cần tạo metrics: server, client, internal hay một tập con.
2. Kiểm tra Java Agent/SDK đã tạo span name, kind, status và Resource attributes đúng.
3. Khai báo spanmetrics connector trong phần connectors.
4. Thêm connector vào exporter list của traces pipeline.
5. Thêm cùng connector vào receiver list của metrics pipeline.
6. Chọn dimensions có cardinality thấp và có giá trị vận hành.
7. Chọn histogram buckets theo SLO và latency thực tế.
8. Chọn aggregation temporality và flush interval tương thích backend.
9. Bật exemplars nếu backend hỗ trợ liên kết metric-to-trace.
10. Kiểm tra sampling order để connector nhận đúng tập spans mong muốn.
11. Kiểm soát dimension cache, Resource grouping và processor order.
12. Xây dashboard RED, tách server/client/internal spans khi cần.
13. Kiểm thử dữ liệu thành công, lỗi, retry, sampling và cardinality overflow.
14. Theo dõi connector và Collector resource usage sau triển khai.

Với **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY**, spanmetrics connector biến spans thành metrics tổng hợp ngay trong Collector. Traces pipeline cung cấp spans; connector nhóm chúng thành calls và duration; metrics pipeline tiếp nhận, xử lý và export các metric đó. Khi dimensions, histogram, temporality và sampling được cấu hình có chủ đích, nhóm vận hành có thể theo dõi RED ở quy mô lớn và dùng exemplar để chuyển từ bất thường trên dashboard về trace chi tiết.
