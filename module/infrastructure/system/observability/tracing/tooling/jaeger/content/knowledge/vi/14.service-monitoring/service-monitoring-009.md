# Số lượng chuỗi thời gian và kiểm soát độ đa dạng giá trị thuộc tính

Cardinality là số lượng giá trị khác nhau mà một thuộc tính có thể nhận. Trong hệ thống observability, cardinality ảnh hưởng rõ nhất đến số chuỗi thời gian (time series) được tạo trong hệ thống metrics. Khi nhiều thuộc tính được kết hợp làm metric labels, mỗi tổ hợp giá trị có thể tạo một chuỗi riêng. Những nhãn như request ID, user ID, URL đầy đủ hoặc trace ID khiến số tổ hợp tăng rất nhanh, làm Prometheus tốn bộ nhớ, tăng chi phí lưu trữ và khiến truy vấn chậm.

Với Jaeger v2, cần phân biệt hai vấn đề. Span attributes được lưu cùng trace để điều tra từng request; chúng không tự động biến thành một time series. Chúng chỉ làm tăng cardinality metrics khi một pipeline như OpenTelemetry Collector spanmetrics hoặc servicegraph dùng chúng làm dimensions/labels. Attributes vẫn có thể làm tăng kích thước trace và chi phí index/search của storage tùy backend, nhưng đó là một loại chi phí khác với số time series trong Prometheus.

Bài học này giải thích cách tính cardinality, cách nhận diện thuộc tính có độ đa dạng cao, cách thiết kế dimensions cho metrics sinh từ span, cách kiểm soát dữ liệu trước khi export và cách theo dõi tác động trong Prometheus/Grafana. Mục tiêu là giữ được khả năng phân tích trace trong Jaeger mà không tạo ra một metric series cho từng request hoặc từng người dùng.

## 1. Cardinality và time series là gì?

Một time series trong Prometheus được xác định bởi tên metric và toàn bộ tập label của nó. Hai sample có cùng tên metric nhưng khác ít nhất một label value thuộc hai time series khác nhau.

Ví dụ:

~~~text
http_server_requests_total{
  service_name="checkout-api",
  http_route="/orders",
  method="POST",
  status_class="2xx"
}

http_server_requests_total{
  service_name="checkout-api",
  http_route="/orders",
  method="POST",
  status_class="5xx"
}
~~~

Hai chuỗi trên khác nhau vì label status_class khác nhau. Nếu có thêm label region, version hoặc tenant, số tổ hợp có thể tăng nhanh.

Cardinality của một label là số giá trị khác nhau mà label đó có thể nhận. Cardinality của metric là số tổ hợp label thực tế xuất hiện. Với các label độc lập, có thể ước lượng trần bằng tích cardinality của từng label:

\[
C_{\text{metric}} \approx \prod_{i=1}^{n} C_i
\]

Trong đó \(C_i\) là số giá trị có thể có của label thứ \(i\). Đây là ước lượng thận trọng; dữ liệu thực tế có thể ít hơn nếu các giá trị không xuất hiện ở mọi tổ hợp. Tuy vậy, chỉ một label có hàng chục nghìn giá trị cũng có thể làm cardinality tăng mạnh.

### 1.1. Ví dụ tính số tổ hợp

Giả sử metrics của một hệ thống có các dimensions:

| Dimension | Số giá trị giả định |
|---|---:|
| service.name | 12 |
| http.route | 30 |
| http.request.method | 4 |
| status class | 6 |
| region | 3 |

Số tổ hợp tối đa:

\[
12 \times 30 \times 4 \times 6 \times 3 = 25{,}920
\]

Nếu một metric histogram dùng 12 bucket hữu hạn, Prometheus classic histogram còn có bucket +Inf, _sum và _count. Mỗi tổ hợp label tạo khoảng 15 time series cho histogram đó:

\[
25{,}920 \times (12 + 1 + 2) = 388{,}800
\]

Một histogram có thể tạo ra hàng trăm nghìn series dù từng label riêng lẻ trông có vẻ hợp lý. Nếu còn thêm user ID hoặc URL đầy đủ, số series có thể tăng thêm nhiều bậc độ lớn.

Công thức trên dùng cho classic histogram với explicit buckets. Native histogram có cách biểu diễn và chi phí khác; hãy kiểm tra loại histogram mà pipeline đang export và Prometheus đang lưu.

### 1.2. Cardinality khác với số sample

Một time series có thể nhận hàng nghìn sample theo thời gian. Số sample phản ánh lượng điểm dữ liệu được ghi; cardinality phản ánh số series khác nhau đang tồn tại hoặc hoạt động.

Ví dụ:

- Một metric có 1.000 series, scrape mỗi 15 giây trong một giờ: khoảng 240.000 sample.
- Một metric có 100.000 series, scrape mỗi 15 giây trong một giờ: khoảng 24 triệu sample.

Cả số series và tốc độ sample đều ảnh hưởng tới tài nguyên. Giảm scrape interval không giải quyết cardinality; nó chỉ thay đổi số sample trên mỗi series.

### 1.3. Cardinality và label churn

Label churn xảy ra khi nhiều series được tạo rồi ngừng hoạt động liên tục, thường do label chứa giá trị biến thiên theo request hoặc instance ngắn hạn. Ví dụ, nếu mỗi request tạo một label request_id mới, Prometheus sẽ phải quản lý series mới liên tục.

Churn gây áp lực lên head block, index, compaction và bộ nhớ. Một series không còn nhận sample vẫn có thể tồn tại trong head hoặc block trong một khoảng thời gian theo cơ chế lưu trữ và retention. Vì vậy, việc một request đã kết thúc không làm chi phí series biến mất ngay lập tức.

## 2. Phân biệt attribute cardinality trong trace với metric cardinality

Jaeger lưu span và các attribute gắn với span. Một trace có thể chứa order.id, customer.id hoặc request correlation ID để điều tra một trường hợp cụ thể, nếu chính sách dữ liệu cho phép. Các giá trị đó làm trace lớn hơn và có thể ảnh hưởng khả năng tìm kiếm/index tùy storage backend và cấu hình, nhưng không tự động tạo một time series riêng.

Metric cardinality xuất hiện khi một pipeline chuyển span attributes hoặc Resource attributes thành metric dimensions. Ví dụ, spanmetrics connector có thể tạo request count theo service, route, method và status. Nếu cấu hình thêm customer.id làm dimension, mỗi customer có thể tạo một tập series riêng.

| Dữ liệu | Nơi xuất hiện | Tác động chính |
|---|---|---|
| Span attribute | Trong span của Jaeger trace | Tăng kích thước span; có thể tăng chi phí index/search tùy storage |
| Resource attribute | Mô tả service/process tạo telemetry | Giúp nhóm span; nếu chuyển thành metric dimension sẽ tăng series |
| Metric label/dimension | Trong metric do Collector export | Quyết định tổ hợp time series |
| Event attribute | Trong một span event | Tăng kích thước trace; không tự tạo metric series |
| Exemplars | Liên kết sample metric với trace/span | Cho phép nhảy từ metrics tới trace mà không dùng TraceId làm label |

Không nên xóa mọi attribute khỏi trace chỉ vì lo ngại metric cardinality. Hãy quyết định dữ liệu nào cần giữ cho điều tra trace và dimensions nào được phép chuyển thành metrics. Nếu cần loại dữ liệu nhạy cảm, áp dụng chính sách bảo vệ dữ liệu cho cả trace và metrics, không chỉ pipeline metrics.

## 3. Nhận diện thuộc tính có cardinality cao

Các thuộc tính sau thường có số giá trị lớn hoặc không có giới hạn rõ ràng:

| Thuộc tính | Vì sao rủi ro | Cách xử lý trong metrics |
|---|---|---|
| trace_id, span_id | Gần như duy nhất theo request/span | Không dùng làm label; dùng exemplar hoặc liên kết trace |
| request_id, correlation_id | Thường duy nhất theo request | Không dùng làm label |
| user.id, customer.id | Số người dùng lớn và tăng theo thời gian | Tránh dimension; dùng phân nhóm có giới hạn nếu cần |
| order.id, payment.id | Gần như mỗi giao dịch một giá trị | Giữ trong trace nếu được phép, không đưa vào metric label |
| url.full, http.target | Query string/path có thể chứa ID biến thiên | Dùng route template như http.route |
| client.address, remote.ip | Địa chỉ nguồn đa dạng | Chỉ dùng nếu có use case rõ và cardinality được kiểm soát |
| db.statement, SQL text | Câu truy vấn và literal biến thiên | Dùng db.operation.name hoặc loại query đã chuẩn hóa |
| exception.message | Nội dung lỗi có thể chứa dữ liệu request | Dùng error.type hoặc nhóm lỗi hữu hạn |
| pod UID/container ID | Thay đổi khi rollout và reschedule | Chỉ dùng trong trace hoặc dashboard điều tra instance; cân nhắc bỏ khỏi metric dimensions |
| file path, object key | Đường dẫn hoặc key có thể chứa ID | Dùng operation và nhóm resource đã chuẩn hóa |

Một thuộc tính có thể an toàn ở môi trường này nhưng nguy hiểm ở môi trường khác. Ví dụ service.name thường có số giá trị tương đối nhỏ và là dimension hữu ích. Nhưng nếu ứng dụng đặt service.name theo request ID hoặc pod UID, cardinality sẽ tăng bất thường.

### 3.1. Dùng route template thay cho URL thực tế

Không dùng URL đầy đủ làm dimension:

~~~text
/orders/ORD-10001?coupon=A
/orders/ORD-10002?coupon=B
/orders/ORD-10003?coupon=C
~~~

Dùng route template:

~~~text
/orders/{orderId}
~~~

Tương tự, không đặt span name là GET /orders/ORD-10001. Dùng GET /orders/{orderId} để gom các request cùng operation.

### 3.2. Phân loại lỗi thành nhóm hữu hạn

Thay vì đưa exception.message vào label, dùng một nhóm lỗi có giới hạn:

~~~text
error.type = timeout
error.type = connection
error.type = validation
error.type = unavailable
error.type = unknown
~~~

Nếu cần biết exception class cụ thể trong trace, có thể giữ exception.type hoặc exception event theo chính sách. Với metrics, nên dùng nhóm lỗi đã chuẩn hóa để không tạo series cho mỗi thông báo exception.

### 3.3. Không hash để thay thế kiểm soát cardinality

Hash user ID, order ID hoặc request ID không làm giảm cardinality. Mỗi giá trị đầu vào khác nhau vẫn thường tạo ra một giá trị hash khác nhau. Hash có thể giảm khả năng đọc trực tiếp giá trị gốc nhưng vẫn tạo số series lớn và không tự động bảo đảm dữ liệu đã được ẩn danh.

Nếu cần nhóm người dùng, dùng phân khúc có giới hạn như plan=free/pro/enterprise hoặc cohort đã được định nghĩa. Không dùng hash như một cách biến label high-cardinality thành label an toàn.

## 4. Thiết kế metric dimensions cho spanmetrics và servicegraph

OpenTelemetry Collector có thể tạo metrics từ span qua spanmetrics connector và servicegraph connector. Các connector cho phép chọn dimensions để mô tả metrics. Danh sách dimensions nên là allowlist nhỏ, có ý nghĩa vận hành và có tập giá trị dự đoán được.

### 4.1. Dimensions cơ bản cho span metrics

Một tập dimension khởi đầu có thể gồm:

- service.name
- span.name hoặc operation đã chuẩn hóa
- span.kind
- status.code
- http.request.method
- http.route
- http.response.status_code hoặc status class nếu đã chuẩn hóa

Tên attribute phải khớp với semantic conventions mà instrumentation thực tế phát ra. Phiên bản SDK/agent khác nhau có thể dùng key cũ hoặc key mới; kiểm tra span mẫu trước khi cấu hình.

Ví dụ cấu hình minh họa:

~~~yaml
connectors:
  spanmetrics:
    metrics_flush_interval: 15s
    histogram:
      explicit:
        buckets: [10ms, 50ms, 100ms, 250ms, 500ms, 1s, 2.5s, 5s]
    dimensions:
      - name: http.request.method
      - name: http.route
      - name: http.response.status_code
    exemplars:
      enabled: true
~~~

Đây là cấu hình minh họa cho Collector distribution có spanmetrics connector. Cần kiểm tra schema đúng phiên bản đang triển khai, bao gồm cách connector đưa Resource attributes như service.name, span name, span kind và status vào metrics. Không thêm mọi span attribute vào dimensions.

### 4.2. Dimensions cho service graph

Service graph thường cần định danh service nguồn/đích và các chiều hữu ích như environment hoặc namespace. Không nên đưa user ID, URL đầy đủ, request ID hoặc pod UID vào dimension của cạnh.

Ví dụ, cạnh:

~~~text
client = checkout-api
server = payment-service
environment = production
~~~

có ý nghĩa vận hành và số tổ hợp có thể dự đoán. Nếu thêm customer.id vào cạnh, mỗi customer có thể tạo một tập series riêng, làm graph khó đọc và tăng chi phí.

### 4.3. Dimension allowlist thay vì denylist

Denylist chỉ loại các key đã biết là xấu; khi ứng dụng thêm một attribute mới, nó có thể vô tình trở thành dimension. Allowlist chỉ giữ các key đã được phê duyệt, do đó an toàn hơn khi schema span thay đổi.

Một quy trình review dimension nên ghi:

- Tên dimension.
- Nguồn tạo attribute.
- Tập giá trị dự kiến.
- Cardinality tối đa ước tính.
- Use case truy vấn/dashboard.
- Chủ sở hữu và thời điểm xem xét lại.

Nếu không có câu hỏi vận hành cụ thể cần trả lời bằng một dimension, không đưa dimension đó vào metrics.

## 5. Ước lượng ngân sách cardinality

Cardinality cần được tính trước khi triển khai dashboard hoặc thêm dimension. Đừng chỉ đếm giá trị của từng label riêng lẻ; hãy tính số tổ hợp và hệ số histogram.

### 5.1. Ví dụ ngân sách cho metrics HTTP

Giả sử:

- 8 service.
- 20 route template mỗi service.
- 4 HTTP method.
- 6 status class.
- 2 environment.

Số tổ hợp tối đa:

\[
8 \times 20 \times 4 \times 6 \times 2 = 7{,}680
\]

Một counter tạo tối đa khoảng 7.680 series nếu tất cả tổ hợp xuất hiện. Một classic histogram với 10 bucket hữu hạn tạo 13 series cho mỗi tổ hợp (10 bucket +Inf, sum và count):

\[
7{,}680 \times 13 = 99{,}840
\]

Nếu thêm 50.000 user ID làm dimension, số tổ hợp lý thuyết có thể tăng lên hàng tỷ. Đây là lý do không đưa định danh từng request hoặc người dùng vào metric label.

### 5.2. Cardinality thực tế và upper bound

Tích các cardinality là upper bound đơn giản, không phải số series chắc chắn sẽ xuất hiện. Một số route chỉ dùng GET, một số service không gọi database hoặc một số status không xuất hiện ở từng môi trường.

Tuy nhiên, nên thiết kế theo upper bound hợp lý và đo bằng tải thử nghiệm. Khi số series thực tế thấp hơn ước lượng, đó là headroom; không nên dùng headroom để thêm tùy tiện dimensions mới.

### 5.3. Histogram bucket là hệ số nhân

Histogram cung cấp phân bố duration theo bucket. Với classic histogram, mỗi tổ hợp labels tạo nhiều series cho từng bucket, cộng thêm sum và count. Tăng số bucket giúp phân tích chi tiết hơn nhưng tăng cardinality và số sample.

Chọn bucket theo latency SLO và đặc điểm operation. Ví dụ, API tương tác có thể cần bucket tập trung quanh 50 ms đến 2 giây; batch job dài có thể cần dải khác. Không dùng một dải bucket quá dày cho mọi operation nếu không có use case.

### 5.4. Label churn và giá trị ephemeral

Pod name, container ID, build SHA hoặc instance ID có thể thay đổi theo rollout. Nếu đưa chúng vào metrics dimension, mỗi lần rollout có thể tạo series mới. Một số dimension có giá trị thấp ở từng thời điểm nhưng churn cao theo tháng, làm số series và dữ liệu lưu trữ tăng.

Giữ instance metadata trong trace Resource để điều tra một pod cụ thể. Chỉ thêm instance dimension vào metrics nếu cần dashboard per-instance hoặc alert theo instance và đã tính chi phí churn.

## 6. Kiểm soát cardinality trong pipeline OpenTelemetry

Có nhiều điểm có thể kiểm soát cardinality:

1. Ở instrumentation: không tạo attribute biến thiên không cần thiết.
2. Ở Collector: chọn dimensions và chuẩn hóa/xóa attribute trong nhánh metrics.
3. Ở exporter: cấu hình metric label và histogram phù hợp.
4. Ở Prometheus: giám sát series và scrape health.
5. Ở Grafana: thiết kế dashboard không yêu cầu truy vấn trên hàng triệu series.
6. Ở Jaeger storage: kiểm soát attribute được lưu/index theo nhu cầu và chính sách dữ liệu.

### 6.1. Giữ trace chi tiết, metrics dimensions gọn

Một pipeline có thể gửi span đầy đủ tới Jaeger và dùng một nhánh riêng để tạo metrics dimensions đã kiểm soát. Nếu dùng chung processor để xóa attribute trước cả hai exporter, thông tin đó cũng sẽ biến mất khỏi trace lưu trong Jaeger.

Mô hình logic:

~~~mermaid
flowchart LR
    A["OTLP receiver"] --> B["Trace pipeline"]
    B --> J["Jaeger v2"]
    B --> C["Metrics aggregation branch"]
    C --> D["Dimension allowlist / normalization"]
    D --> E["Spanmetrics / Servicegraph"]
    E --> P["Prometheus"]
    P --> G["Grafana"]
~~~

Trong cấu hình Collector thực tế, có thể tạo nhiều traces pipeline cùng dùng một receiver nhưng áp dụng processor chain riêng, hoặc triển khai một Collector tầng metrics riêng. Cần kiểm tra khả năng fan-out và schema của phiên bản đang dùng. Đảm bảo không làm mất dữ liệu nhạy cảm ở nhánh Jaeger; dữ liệu nhạy cảm cần được loại bỏ hoặc che trước khi đến bất kỳ backend nào.

### 6.2. Ví dụ hai pipeline

Đoạn dưới minh họa ý tưởng tách đường đi: Jaeger nhận trace, còn spanmetrics connector tạo metrics từ một tập dimension đã chọn. Cấu hình đầy đủ phụ thuộc distribution và version của Collector:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  batch:
  attributes/metrics:
    actions:
      - key: user.id
        action: delete
      - key: request.id
        action: delete
      - key: url.full
        action: delete

connectors:
  spanmetrics:
    metrics_flush_interval: 15s
    dimensions:
      - name: http.request.method
      - name: http.route
      - name: http.response.status_code
    exemplars:
      enabled: true

exporters:
  otlp/jaeger:
    endpoint: jaeger.observability.svc.cluster.local:4317
    tls:
      insecure: true
  prometheus:
    endpoint: 0.0.0.0:8889

service:
  pipelines:
    traces/jaeger:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/jaeger]

    traces/metrics:
      receivers: [otlp]
      processors: [attributes/metrics, batch]
      exporters: [spanmetrics]

    metrics:
      receivers: [spanmetrics]
      exporters: [prometheus]
~~~

Ở ví dụ này, attributes processor chỉ áp dụng trong pipeline metrics, nên trace pipeline tới Jaeger vẫn nhận span attributes gốc. Trong production, cần bảo đảm dữ liệu nhạy cảm được lọc ở pipeline chung trước khi fan-out nếu không được phép lưu ở Jaeger. Không sao chép nguyên ví dụ mà chưa xác minh component và cấu hình exporter/connector của bản Collector Contrib đang chạy.

### 6.3. Giới hạn aggregation cardinality

Một số phiên bản spanmetrics connector có tùy chọn giới hạn số tổ hợp dimension được tổng hợp, nhưng tên trường, hành vi khi chạm giới hạn và giá trị mặc định phụ thuộc phiên bản. Kiểm tra tài liệu component của đúng release trước khi dùng.

Giới hạn aggregation là lớp bảo vệ bổ sung, không thay thế thiết kế dimensions. Khi chạm giới hạn, một số tổ hợp có thể bị loại hoặc được xử lý theo hành vi của phiên bản; cần theo dõi metric/log báo giới hạn và hiểu tác động tới số liệu. Không giả định connector tự gộp mọi giá trị dư vào một nhóm overflow nếu tài liệu không cam kết điều đó.

### 6.4. Chuẩn hóa giá trị trước khi tạo metric

Có thể chuẩn hóa một số thuộc tính trước khi đưa vào dimensions:

- URL đầy đủ → route template.
- Exception message → error.type hoặc nhóm lỗi.
- HTTP status code → status class nếu dashboard chỉ cần 2xx/4xx/5xx.
- Region hoặc zone → tập tên region/zone hợp lệ.
- Tenant ID → tier hoặc segment đã được phê duyệt.

Chuẩn hóa phải giữ đủ ý nghĩa cho câu hỏi vận hành. Nếu gộp mọi HTTP status thành success/error, có thể mất khả năng phân biệt 404 với 503. Chọn mức chi tiết vừa đủ thay vì gộp quá mạnh hoặc giữ mọi giá trị thô.

## 7. Exemplars: liên kết metrics tới trace mà không tạo label TraceId

Một nhu cầu thường gặp là từ một điểm latency bất thường trong Grafana, mở trace tương ứng trong Jaeger. Cách sai là thêm trace_id làm label cho metric. Vì mỗi trace ID gần như duy nhất, cách này tạo cardinality rất cao.

Exemplar cho phép gắn một tham chiếu trace vào sample metric mà không biến trace ID thành label của time series. Prometheus và Grafana có thể hiển thị exemplar nếu exporter, storage, datasource và panel hỗ trợ.

Mô hình:

~~~text
Metric series:
  http_server_duration_seconds_bucket{
    service_name="checkout-api",
    http_route="/orders/{orderId}",
    le="1"
  }

Exemplar:
  trace_id = "..."
~~~

Series vẫn được xác định bởi các label ổn định. Exemplar gắn một ví dụ trace vào sample để điều tra sâu. Cấu hình exemplar cần được bật và tương thích xuyên suốt Collector connector, Prometheus và Grafana. Không phải mọi sample đều có exemplar và exemplar không thay thế trace retention.

## 8. Cardinality trong Jaeger storage và truy vấn trace

Jaeger lưu trace, span, Resource và attributes để truy vấn. Cardinality của span attribute có thể ảnh hưởng đến:

- Kích thước dữ liệu trace.
- Chi phí index/search nếu storage backend index các trường đó.
- Số term hoặc giá trị khác nhau trong index.
- Thời gian và chi phí truy vấn theo attribute.
- Khả năng duy trì schema/mapping ổn định ở backend.

Tác động chính xác phụ thuộc storage backend và cấu hình Jaeger. Không phải mọi attribute đều được index mặc định hoặc có cùng chi phí. Với Elasticsearch/OpenSearch, mapping và field indexing cần được thiết kế; với backend khác, cách truy vấn và chi phí có thể khác.

### 8.1. Phân biệt truy vấn trace và metrics

Một trace query theo order ID có thể hữu ích khi cần tìm một giao dịch cụ thể, nếu attribute đó được lưu và queryable. Nhưng order ID không nên trở thành metric label chỉ để có thể lọc dashboard. Trace và metrics phục vụ hai kiểu truy vấn khác nhau.

- Trace: điều tra một request, span hoặc giao dịch cụ thể.
- Metrics: tổng hợp xu hướng, tỷ lệ, latency và mức sử dụng trên nhiều request.
- Logs: ghi chi tiết sự kiện theo chính sách và khả năng tìm kiếm của log backend.

Dùng đúng tín hiệu giúp tránh biến metrics thành một kho lưu trữ định danh từng request.

### 8.2. Giới hạn dữ liệu được index

Nếu storage hỗ trợ cấu hình attribute/tag indexing, chỉ index những trường cần truy vấn thường xuyên và có giá trị ổn định. Những attribute chỉ dùng để hiển thị trong trace có thể không cần index. Đánh giá mapping, field type và giới hạn backend trước khi bật index rộng.

Không thay đổi mapping hoặc index template trên production mà chưa thử nghiệm migration và khả năng query dữ liệu cũ. Với thay đổi lớn, kiểm tra backup/restore và thời gian rebuild index.

## 9. Theo dõi cardinality trong Prometheus

Prometheus cung cấp metrics nội bộ để theo dõi số series đang hoạt động và trạng thái scrape. Một số query hữu ích:

### 9.1. Tổng số series hiện tại

~~~promql
prometheus_tsdb_head_series
~~~

Metric này phản ánh số series trong head block của Prometheus. Theo dõi xu hướng theo thời gian để phát hiện cardinality tăng đột biến.

### 9.2. Số series theo tên metric

~~~promql
topk(20, count by (__name__) ({__name__=~".+"}))
~~~

Query này giúp xác định metric nào đóng góp nhiều series nhất. Khi phát hiện một metric tăng nhanh, xem các labels của metric đó và kiểm tra dimensions mới được thêm.

### 9.3. Số giá trị khác nhau của một label

Thay tên metric và label mẫu bằng tên thực tế:

~~~promql
count(count by (http_route) (spanmetrics_calls_total))
~~~

Query này đếm số giá trị route đang xuất hiện trong metric. Tên metric do spanmetrics connector phát ra thay đổi theo version và namespace cấu hình; hãy xem endpoint metrics hoặc Prometheus series browser trước khi dùng.

### 9.4. Kiểm tra scrape limit

Prometheus có tùy chọn như sample_limit trong scrape configuration để giới hạn số sample được chấp nhận từ một target trong một lần scrape. Đây không phải cơ chế thiết kế cardinality và không nên dùng để thay thế dimension allowlist. Nếu scrape vượt limit, scrape có thể thất bại và toàn bộ sample của lần scrape đó bị loại.

Theo dõi target health, scrape duration, scrape sample count và lỗi scrape. Đừng chỉ tăng sample_limit khi có lỗi; trước tiên xác định metric hoặc label nào làm số series tăng.

### 9.5. Theo dõi tốc độ tăng series

Đặt dashboard cho số active series, số series mới và số sample được ingest. So sánh với thời điểm rollout hoặc thay đổi instrumentation. Nếu series tăng đột ngột sau khi thêm một dimension, có thể dimension đó có cardinality cao hơn dự kiến hoặc giá trị bị biến thiên theo request.

## 10. Quy trình xử lý cardinality tăng bất thường

Khi Prometheus tăng số series nhanh, thực hiện theo thứ tự:

1. Xác định thời điểm bắt đầu tăng và các release/deployment gần đó.
2. Dùng query top metric theo số series để khoanh vùng.
3. Kiểm tra labels của metric tăng nhanh.
4. Tìm dimension có số giá trị khác nhau tăng bất thường.
5. Đối chiếu span attributes và Resource từ ứng dụng tạo metrics.
6. Xác định dimension đến từ instrumentation, Collector connector hay processor.
7. Chọn allowlist, chuẩn hóa hoặc xóa dimension không cần thiết.
8. Kiểm thử lại với workload đại diện.
9. Theo dõi active series, scrape health, Prometheus memory và query latency sau rollout.
10. Ghi nhận thay đổi dimension và cardinality budget trong tài liệu vận hành.

Không xóa label tùy tiện ở cuối pipeline nếu điều đó làm các series khác nhau bị nhập vào cùng một label set mà không có quy tắc tổng hợp. Kiểm soát tốt nhất thường nằm trước khi metric series được tạo, tại instrumentation hoặc connector dimensions.

## 11. Ví dụ: kiểm soát cardinality cho checkout service

Giả sử checkout-api tạo các span HTTP và payment spans. Ban đầu, metrics được tạo với dimensions:

~~~text
service.name
http.route
http.request.method
http.response.status_code
customer.id
order.id
trace_id
~~~

Ba dimensions cuối có thể tạo số tổ hợp rất lớn. Một tập dimension được kiểm soát:

~~~text
service.name
http.route
http.request.method
status_class
payment.provider
~~~

Trong đó:

- service.name có số service đã biết.
- http.route dùng route template.
- http.request.method có tập giá trị nhỏ.
- status_class được chuẩn hóa thành 2xx, 3xx, 4xx, 5xx hoặc other.
- payment.provider dùng danh sách provider được cấu hình.

Trace trong Jaeger vẫn có thể giữ order ID hoặc correlation ID nếu được phép và có nhu cầu điều tra cụ thể. Metrics không dùng các ID đó làm labels. Nếu cần mở trace từ dashboard, bật exemplars thay vì thêm trace_id vào dimension.

### 11.1. Ước lượng trước và sau

Giả sử có:

- 6 service.
- 25 route template.
- 4 HTTP methods.
- 5 status classes.
- 3 payment providers.

Số tổ hợp tối đa:

\[
6 \times 25 \times 4 \times 5 \times 3 = 9{,}000
\]

Nếu thêm 100.000 customer ID, upper bound tăng lên:

\[
9{,}000 \times 100{,}000 = 900{,}000{,}000
\]

Đây là minh họa upper bound, không phải dự báo chính xác series thực tế. Nó cho thấy một dimension định danh có thể lấn át mọi dimension có giá trị vận hành.

### 11.2. Xác minh trên Jaeger và Grafana

Sau khi thay đổi:

1. Gửi workload có nhiều customer/order ID khác nhau.
2. Mở trace trong Jaeger và xác nhận span vẫn có dữ liệu cần thiết theo chính sách.
3. Kiểm tra metrics endpoint của Collector.
4. Mở Prometheus và kiểm tra series theo metric.
5. Xác nhận customer.id, order.id và trace_id không xuất hiện trong label set.
6. Kiểm tra exemplar có thể mở trace nếu đã bật hỗ trợ.
7. So sánh số active series và query latency trước/sau.

Nếu số series không giảm, kiểm tra xem dimension có được đưa vào qua Resource attributes mặc định hoặc connector khác hay không. Chỉ xóa span attribute trong một processor chưa chắc loại được Resource dimension được thêm độc lập.

## 12. Quy tắc thiết kế cardinality cho Jaeger và metrics pipeline

- Dùng service.name ổn định và route template đã chuẩn hóa.
- Chọn dimensions bằng allowlist có chủ sở hữu.
- Không dùng TraceId, SpanId, request ID, user ID hoặc order ID làm metric labels.
- Không đưa URL đầy đủ, SQL statement hoặc exception message vào dimensions.
- Giữ attribute phục vụ điều tra trong trace khi được phép; tách pipeline metrics để giới hạn dimensions.
- Dùng exemplar để nối metrics với trace thay vì label trace_id.
- Chọn histogram buckets theo SLO và loại operation.
- Đánh giá label churn từ pod, container, build và instance identifiers.
- Kiểm tra cardinality upper bound trước khi thêm dimension.
- Theo dõi active series, metric theo tên và số giá trị label.
- Xác minh behavior của connector cardinality limit theo đúng phiên bản.
- Không coi Prometheus sample_limit là cơ chế kiểm soát cardinality.
- Xem xét index/search policy của Jaeger storage riêng với metric series.
- Không hash ID rồi đưa hash vào label với kỳ vọng giảm cardinality.
- Kiểm thử tải trước khi rollout thay đổi dimensions.

## 13. Checklist hoàn thành

- [ ] Phân biệt cardinality của label với số sample theo thời gian.
- [ ] Hiểu mỗi tổ hợp metric name và label set tạo một time series.
- [ ] Tính được upper bound cardinality từ các dimensions.
- [ ] Hiểu histogram buckets làm tăng số series.
- [ ] Phân biệt span attribute cardinality với metric label cardinality.
- [ ] Nhận diện TraceId, request ID, user ID, URL đầy đủ và SQL text là dimensions rủi ro.
- [ ] Dùng route template và error taxonomy có giới hạn.
- [ ] Không dùng hash để thay thế việc loại bỏ high-cardinality labels.
- [ ] Chọn allowlist dimensions cho spanmetrics/servicegraph.
- [ ] Giữ trace detail trong Jaeger theo chính sách dữ liệu.
- [ ] Dùng exemplar thay vì trace_id metric label.
- [ ] Kiểm tra cardinality budget và label churn.
- [ ] Theo dõi Prometheus active series và top metric series.
- [ ] Phân biệt sample_limit với cardinality control.
- [ ] Kiểm tra tác động tới Jaeger storage index/search.
- [ ] Đã kiểm thử số series trước và sau khi thay đổi pipeline.

## Tài liệu tham khảo

- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/)
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/)
- [Prometheus — Configuration and scrape limits](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [OpenTelemetry Collector Contrib — Span Metrics Connector](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/connector/spanmetricsconnector)
- [OpenTelemetry Collector Contrib — Service Graph Connector](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/connector/servicegraphconnector)
- [OpenTelemetry — Metrics data model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/)
- [OpenTelemetry — Exemplars](https://opentelemetry.io/docs/specs/otel/metrics/data-model/#exemplars)
- [OpenTelemetry — Semantic Conventions](https://opentelemetry.io/docs/concepts/semantic-conventions/)
- [Jaeger v2 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
