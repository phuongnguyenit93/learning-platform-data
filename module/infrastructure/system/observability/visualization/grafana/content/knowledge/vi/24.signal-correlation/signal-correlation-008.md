# Chuẩn hóa tên dịch vụ, nhãn môi trường và định danh giữa các nguồn

## Mục tiêu bài học

Một dashboard Grafana tổng hợp metrics từ Prometheus, logs từ Loki và traces từ Tempo. Khi người trực ca lọc service là `checkout-api` và environment là `production`, panel metrics có dữ liệu nhưng Logs panel trống; trace-to-logs cũng không tìm được log tương ứng. Điều tra cho thấy cùng một ứng dụng được ghi thành `checkout-api` trong traces, `checkout_api` trong metrics, `checkout` trong logs; environment lần lượt là `prod`, `production` và `prd`.

Các nguồn đều có dữ liệu, nhưng chúng không nói về cùng một định danh theo cùng một quy ước. Việc liên kết tín hiệu bắt đầu từ một hợp đồng định danh nhất quán:

- **Tên dịch vụ (service identity):** nhận diện service logic, ổn định qua các lần triển khai.
- **Nhãn môi trường (environment):** xác định production, staging, development hoặc môi trường đã được tổ chức quy ước.
- **Định danh instance và hạ tầng:** phân biệt pod/process/host/cluster mà không biến chúng thành tên service.
- **Định danh trace/span/request:** nối một log record hoặc exemplar với đúng trace/span khi có context.

Bài thuộc chương **Liên kết tín hiệu** của module OBSERVABILITY_VISUALIZATION_GRAFANA. Module hướng dẫn thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Sau bài học, bạn có thể:

1. Xây dựng quy ước canonical cho service name, service namespace, environment, version và instance ID.
2. Phân biệt service identity với pod, container, host, cluster và request identity.
3. Ánh xạ OpenTelemetry Resource attributes sang metric labels, Loki labels/structured metadata và Tempo resource attributes.
4. Chuẩn hóa các alias như `prod`, `prd` và `production` mà không làm mất dữ liệu gốc cần truy vết.
5. Liên kết metrics, logs và traces bằng service/environment cùng trace ID/span ID.
6. Dùng Prometheus labels, Loki selectors, Tempo search và Grafana variables nhất quán.
7. Tránh high cardinality, label explosion và đưa dữ liệu nhạy cảm vào labels.
8. Lập kế hoạch migration khi đổi naming convention và kiểm chứng kết quả ở cả ba nguồn.
9. Chẩn đoán vì sao dashboard variable hoặc trace-to-logs không trả kết quả dù tín hiệu tồn tại.
10. Thiết kế dashboard có khả năng drill-down giữa metrics, logs và traces.

> **Nguyên tắc:** Dùng một định danh service và một quy ước environment xuyên suốt; giữ instance ID và trace ID ở đúng scope của chúng. Chuẩn hóa phải có quy tắc rõ, có thể kiểm chứng và không tạo cardinality không cần thiết.


---

## 1. Vì sao cần chuẩn hóa định danh giữa các tín hiệu?

### 1.1. Mỗi backend có cách biểu diễn riêng

Một service có thể xuất hiện trong ba hệ thống:

| Nguồn | Ví dụ định danh | Vai trò |
| --- | --- | --- |
| Prometheus | `service_name="checkout-api"` | Gắn metric series với service |
| Loki | `{service_name="checkout-api"}` | Chọn log streams |
| Tempo / OpenTelemetry | `resource.service.name="checkout-api"` | Nhận diện producer của spans |
| Grafana dashboard | `$service = checkout-api` | Chọn cùng service trên nhiều panels |

Tên field có thể khác nhau do giới hạn label syntax và exporter mapping. Điều quan trọng là **giá trị canonical** và ý nghĩa phải thống nhất.

### 1.2. Không chuẩn hóa thì điều gì xảy ra?

- Dashboard variable chọn `checkout-api` nhưng Loki lưu `checkout`.
- Metrics panel lọc `environment="prod"` còn Tempo lưu `deployment.environment.name="production"`.
- Trace-to-logs tạo selector không khớp labels của Loki.
- Logs-to-traces trích trace ID từ sai field hoặc sai định dạng.
- Một service được tính thành nhiều nhóm trong alert/dashboard.
- So sánh release hoặc error rate theo service bị chia nhỏ.
- Người trực ca phải nhớ alias của từng backend khi điều tra.

### 1.3. Chuẩn hóa không có nghĩa ép mọi field thành một chuỗi

Một số định danh cùng liên quan nhưng có ý nghĩa khác nhau:

- `service.name` nhận diện service logic.
- `service.instance.id` nhận diện một instance của service.
- `k8s.pod.name` nhận diện pod.
- `host.name` nhận diện host.
- `trace_id` nhận diện trace.
- `span_id` nhận diện span.
- `request.id` nhận diện request theo ứng dụng, nếu có.

Nếu đưa pod name vào service.name, mỗi lần pod thay đổi có thể tạo một service mới trong dashboard. Nếu đưa trace ID vào Loki index label hoặc Prometheus label, cardinality có thể tăng rất lớn.

### 1.4. Hợp đồng định danh

Một hợp đồng tốt ghi rõ:

1. Tên chuẩn của từng thuộc tính.
2. Ý nghĩa và scope.
3. Kiểu dữ liệu.
4. Quy tắc đặt giá trị.
5. Nguồn chịu trách nhiệm tạo giá trị.
6. Quy tắc alias/migration.
7. Backend nào lưu dưới dạng label, resource attribute, structured metadata hay field trong log body.
8. Ai sở hữu thay đổi và cách kiểm thử.

Hợp đồng cần được áp dụng ở instrumentation/collector/agent và pipeline ingestion; Grafana chỉ sử dụng các trường đã được chuẩn hóa để query/correlation.

---

## 2. Thiết kế canonical service identity

### 2.1. service.name

`service.name` là tên service logic. Chọn một giá trị ngắn, ổn định, dễ đọc, ví dụ:

- `checkout-api`
- `payment-api`
- `inventory-worker`
- `edge-gateway`

Quy tắc đề xuất:

- Dùng lowercase.
- Dùng dấu gạch ngang cho từ ghép.
- Không nhúng environment, pod ID, version hoặc region vào tên.
- Không dùng hostname thay service name.
- Không thay tên theo mỗi lần deploy.
- Không dùng tên generic như `app` hoặc `unknown_service` trong production nếu có thể cấu hình tên cụ thể.

Tên canonical cần có chủ sở hữu và được dùng đồng nhất trong SDK Resource, metric labels, Loki labels và dashboard variables.

### 2.2. service.namespace

`service.namespace` nhóm các service theo miền nghiệp vụ hoặc tổ chức, ví dụ `commerce`, `identity` hoặc `platform`. Nó không nhất thiết là Kubernetes namespace.

Ví dụ:

~~~text
service.namespace = commerce
service.name      = checkout-api
~~~

Một Kubernetes namespace có thể tên `commerce-prod`; đó là metadata hạ tầng, không tự động thay thế service.namespace.

### 2.3. service.version

`service.version` nhận diện phiên bản service đang tạo telemetry, ví dụ `2.14.0` hoặc commit/build version đã chuẩn hóa.

Dùng version để:
- So sánh lỗi giữa các lần release.
- Phát hiện lỗi chỉ xuất hiện trên một phiên bản.
- Đối chiếu deployment annotations.
- Phân tích rollout/canary.

Không dùng version trong service.name vì sẽ tách một service logic thành nhiều tên khác nhau mỗi lần release.

### 2.4. service.instance.id

`service.instance.id` nhận diện một instance cụ thể trong thời gian tồn tại của nó. Ví dụ có thể là pod UID, instance identifier do nền tảng cấp hoặc một ID ổn định cho process instance.

Không dùng một ID có thể tái sử dụng giữa các instances đồng thời. Nếu ID được tạo từ hostname hoặc pod name, hãy hiểu rõ khả năng tái sử dụng và vòng đời của nó.

### 2.5. Identity là một tuple, không phải một chuỗi ghép tùy tiện

Một cách nhìn hữu ích:

~~~text
Service identity:
  service.namespace = commerce
  service.name = checkout-api

Deployment context:
  deployment.environment.name = production
  service.version = 2.14.0

Runtime instance:
  service.instance.id = checkout-pod-7d9a
  k8s.cluster.name = cluster-a
  k8s.namespace.name = commerce-prod
  k8s.pod.name = checkout-api-7d9a
~~~

Tuple này cho phép dashboard nhóm theo service, lọc environment/version và drill-down tới instance mà không trộn các khái niệm.

### 2.6. Tránh dùng tên hiển thị làm định danh máy

Tên thân thiện như `Checkout API (Production)` có thể dùng làm title panel hoặc display name. Query cần giá trị ổn định như `checkout-api`. Nếu đổi ngôn ngữ hoặc cách viết tên hiển thị, định danh máy không nên đổi theo.

---

## 3. Chuẩn hóa nhãn môi trường

### 3.1. Chọn một vocabulary canonical

Một bộ giá trị có thể là:

| Giá trị canonical | Alias cần ánh xạ |
| --- | --- |
| `production` | `prod`, `prd`, `live` |
| `staging` | `stage`, `stg`, `preprod` |
| `development` | `dev`, `develop` |
| `test` | `testing`, `qa` |
| `local` | `localhost` |

Đây là ví dụ. Tổ chức cần xác định vocabulary chính thức; không tự ánh xạ `preprod` thành `staging` nếu hai môi trường có ý nghĩa vận hành khác nhau.

### 3.2. Thuộc tính hiện đại

OpenTelemetry semantic conventions hiện đại dùng `deployment.environment.name` để mô tả environment. Một số hệ thống cũ có thể dùng `deployment.environment` hoặc custom keys. Hãy kiểm tra phiên bản SDK, Collector và schema thực tế trước khi migrate.

Trong Prometheus/Loki, label thường được viết theo quy ước backend, ví dụ:

~~~text
deployment_environment = "production"
environment = "production"
~~~

Tên label có thể khác, nhưng phải có mapping tài liệu và cùng giá trị canonical.

### 3.3. Không suy ra environment từ service name

Tên như `checkout-api-prod` trộn service identity và deployment context. Khi cần lọc staging/prod, phải có environment field riêng.

Nếu chỉ có tên service ghép môi trường, dashboard khó:
- So sánh cùng service giữa môi trường.
- Tạo variable environment độc lập.
- Group alert theo service.
- Dùng cùng service identity trong Tempo và logs.

### 3.4. Môi trường không rõ

Không ép mọi giá trị lạ thành production. Dùng quy tắc:
- Giá trị nhận diện được: ánh xạ alias sang canonical.
- Giá trị không hợp lệ: đưa vào quarantine/unknown theo policy.
- Không có field: xác định rõ là missing, không mặc định production.
- Giữ raw value trong pipeline/audit nếu cần điều tra migration.

`unknown` có thể hữu ích để quan sát dữ liệu chưa chuẩn hóa, nhưng không nên là giá trị mặc định che đi lỗi cấu hình.

---

## 4. Chuẩn hóa định danh instance và hạ tầng

### 4.1. Tách logical service khỏi runtime

| Thuộc tính | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `service.name` | Service logic | checkout-api |
| `service.instance.id` | Instance cụ thể | pod UID hoặc instance ID |
| `k8s.cluster.name` | Cluster Kubernetes | cluster-a |
| `k8s.namespace.name` | Namespace Kubernetes | commerce-prod |
| `k8s.pod.name` | Pod | checkout-api-7d9a |
| `k8s.container.name` | Container | app |
| `host.name` | Host | node-17 |
| `cloud.region` | Region | ap-southeast-1 |

Không phải mọi deployment đều có Kubernetes. Với VM, serverless hoặc managed services, chọn Resource attributes tương ứng và giữ cùng ý nghĩa của service identity/environment.

### 4.2. Instance ID có vòng đời

Một pod mới có thể được tạo khi rollout, autoscaling hoặc rescheduling. Điều đó không tạo service logic mới. Instance ID nên thay đổi khi instance mới được tạo; service.name vẫn ổn định.

### 4.3. Tránh cardinality cao trong metric labels

Instance, pod và container labels có thể hữu ích để debug, nhưng số lượng series tăng theo số instances và dimensions kết hợp. Chỉ đưa các labels cần thiết vào metrics quan trọng; không thêm trace_id, request_id hoặc user_id thành metric labels.

### 4.4. Tách cluster và region

Cluster name có thể lặp giữa nhiều cloud accounts hoặc regions. Khi cần identity duy nhất, giữ thêm cloud account/region hoặc platform context phù hợp. Đừng ghép tất cả vào service.name.
## 5. Ánh xạ định danh giữa Prometheus, Loki và Tempo

### 5.1. Bảng mapping tham chiếu

Một hợp đồng có thể quy định:

| Ý nghĩa canonical | OpenTelemetry Resource | Prometheus label | Loki label/metadata | Tempo |
| --- | --- | --- | --- | --- |
| Service name | `service.name` | `service_name` | `service_name` | Resource `service.name` |
| Service namespace | `service.namespace` | `service_namespace` | `service_namespace` nếu cần | Resource `service.namespace` |
| Environment | `deployment.environment.name` | `deployment_environment` | `environment` | Resource `deployment.environment.name` |
| Version | `service.version` | `service_version` nếu cần | Metadata hoặc label có kiểm soát | Resource `service.version` |
| Instance | `service.instance.id` | Label chỉ khi cần | Structured metadata/field | Resource `service.instance.id` |
| Cluster | `k8s.cluster.name` | `cluster` | `cluster` | Resource attribute |
| Kubernetes namespace | `k8s.namespace.name` | `namespace` | `namespace` | Resource attribute |
| Pod | `k8s.pod.name` | `pod` khi cần | Metadata hoặc label có kiểm soát | Resource attribute |
| Trace ID | Trace context | Exemplar reference, không phải label thông thường | Structured metadata/log field | Trace ID |
| Span ID | Span context | Không dùng làm label | Structured metadata/log field | Span ID |

Bảng là hợp đồng mẫu, không phải mapping tự động mặc định của mọi exporter. Tên Prometheus/Loki phải tuân theo label naming rules của backend; OTel semantic attribute names có dấu chấm nên thường được chuyển sang dạng underscore khi xuất ra Prometheus-style labels.

### 5.2. Prometheus: labels là dimensions của time series

Prometheus nhận diện một time series bằng metric name và toàn bộ label set. Vì vậy:

~~~promql
http_server_request_duration_seconds_count{
  service_name="checkout-api",
  deployment_environment="production"
}
~~~

Ví dụ trên giả định pipeline đã xuất các labels như vậy. Tên metric và label thực tế phụ thuộc instrumentation/exporter.

Nên chuẩn hóa service/environment ở target discovery, exporter hoặc Collector trước khi scrape/ingest. Tránh dựa vào một dashboard regex để hợp nhất hàng chục tên service sai chuẩn.

### 5.3. Resource attributes trong metrics

OpenTelemetry metrics có Resource attributes và datapoint attributes. Khi chuyển sang Prometheus, Resource attributes không phải lúc nào cũng tự động trở thành labels trên từng metric series. Việc promote/copy chúng phụ thuộc exporter/receiver configuration và lựa chọn attributes.

Một số triển khai dùng Prometheus exporter của Collector với resource-to-telemetry conversion; một số dùng OTLP ingestion và cấu hình promote resource attributes ở Prometheus-compatible backend. Kiểm tra cấu hình cụ thể, vì promote quá nhiều attributes có thể tăng cardinality đáng kể.

### 5.4. Loki: labels cho stream selection, metadata cho phần còn lại

Một log stream được định danh bởi label set. Có thể dùng labels có cardinality vừa phải:

~~~logql
{service_name="checkout-api", environment="production", cluster="cluster-a"}
~~~

Các trường như pod, version hoặc instance ID chỉ nên trở thành index labels khi có nhu cầu truy vấn rõ ràng và đã đánh giá stream cardinality. Trace ID, span ID, request ID, user ID và order ID thường phù hợp hơn với structured metadata hoặc log body.

### 5.5. Tempo: giữ Resource attributes đúng semantic scope

Tempo lưu spans với Resource attributes, Span attributes, events và status. Resource identity như service.name/environment/version nên được gắn ở Resource scope. Operation fields như HTTP method/status nằm ở Span scope.

Nếu Collector chuyển Resource attributes sang span attributes hoặc ngược lại một cách không nhất quán, TraceQL và Grafana correlations có thể không hoạt động như mong đợi.

### 5.6. Correlation keys giữa ba tín hiệu

Một bộ keys hữu ích:

- `service.name` hoặc mapped `service_name`.
- `deployment.environment.name` hoặc mapped `environment`.
- `service.namespace` nếu cần grouping.
- `k8s.cluster.name`/`cluster` và `k8s.namespace.name`/`namespace`.
- `trace_id` và `span_id` cho liên kết cụ thể.
- `service.version` cho so sánh release.

Không phải mọi datasource phải lưu mọi key. Hợp đồng phải chỉ rõ field nào được dùng để filter, field nào dùng để hiển thị và field nào chỉ để liên kết.


---

## 6. Chuẩn hóa ở nguồn và pipeline ingestion

### 6.1. Ưu tiên tạo canonical values sớm

Một thứ tự triển khai thường dễ quản lý:

1. Định nghĩa canonical vocabulary.
2. Cấu hình SDK/agent để tạo service Resource đúng.
3. Enrich environment/cluster/namespace từ deployment platform.
4. Chuẩn hóa labels trong metrics scrape/export pipeline.
5. Chuẩn hóa labels và metadata trong logs pipeline.
6. Kiểm tra Tempo Resource attributes.
7. Cấu hình Grafana variables/correlations theo canonical values.

Nếu mỗi dashboard tự viết alias mapping riêng, các dashboards sẽ sớm lệch nhau.

### 6.2. Resource processor và attributes processor

OpenTelemetry Collector có thể dùng resource/attributes/transform processors để thêm, đổi tên, xóa hoặc chuyển đổi attributes. Cấu hình chính xác phụ thuộc Collector distribution và processor version.

Ví dụ quy tắc khái niệm:

~~~text
Input Resource:
  service.name = "checkout_api"
  deployment.environment = "prod"

Canonical Resource:
  service.name = "checkout-api"
  deployment.environment.name = "production"
~~~

Trước khi transform, xác nhận alias mapping không nhập nhằng. Không gán cứng một service name duy nhất cho pipeline nhận telemetry từ nhiều services.

### 6.3. Prometheus relabeling

Khi scrape Kubernetes targets, relabeling có thể lấy metadata target và tạo labels nhất quán:

~~~yaml
relabel_configs:
  - source_labels: [__meta_kubernetes_namespace]
    target_label: namespace
  - source_labels: [__meta_kubernetes_pod_name]
    target_label: pod
~~~

Đây chỉ là minh họa lấy namespace/pod từ Kubernetes service discovery. Mapping service_name và environment cần dựa trên labels/annotations/target metadata thật của deployment. Đừng mặc định namespace chính là environment hoặc service name.

### 6.4. Logs pipeline

Collector/agent có thể parse metadata từ container/runtime hoặc log fields rồi gắn labels/structured metadata. Nên chuẩn hóa trước khi gửi Loki để các streams dùng cùng key/value.

Nếu source logs có field service, app, application_name, hãy xác định field nào là nguồn chuẩn. Mapping phải được ghi rõ; không tự động chọn field đầu tiên tồn tại vì có thể lấy nhầm service display name hoặc container name.

### 6.5. Đừng chuẩn hóa bằng cách xóa raw evidence quá sớm

Trong giai đoạn migration, có thể cần giữ raw value trong field phụ/audit để biết dữ liệu đến từ đâu. Tuy nhiên, không nhất thiết đưa raw alias vào Loki index hoặc Prometheus labels. Có thể giữ trong log body, structured metadata có kiểm soát hoặc pipeline diagnostics.

### 6.6. Một giá trị chuẩn cho mỗi signal

Sau normalization, các nguồn cần cho cùng service/environment phải thống nhất:

~~~text
Prometheus:
  service_name = checkout-api
  deployment_environment = production

Loki:
  service_name = checkout-api
  environment = production

Tempo:
  resource.service.name = checkout-api
  resource.deployment.environment.name = production
~~~

Field names khác nhau có thể chấp nhận nếu mapping rõ. Giá trị canonical và semantics phải tương đương.


---

## 7. Chuẩn hóa định danh trace, span và request

### 7.1. Trace ID

Trace ID là định danh trace phân tán, thường được biểu diễn bằng 32 ký tự hexadecimal trong W3C Trace Context. Nó kết nối các spans thuộc cùng trace.

Không đưa Trace ID thành Prometheus label hoặc Loki index label. Nó có cardinality rất cao. Trong logs, lưu trace ID ở field có thể truy vấn hoặc structured metadata; trong metrics, dùng exemplar reference nếu instrumentation/backend hỗ trợ.

### 7.2. Span ID

Span ID định danh một span trong trace, thường là 16 ký tự hexadecimal. Kết hợp Trace ID và Span ID giúp mở đúng operation từ một log record.

Đảm bảo logger và tracing SDK lấy ID từ cùng active context, thay vì tự tạo chuỗi ngẫu nhiên không liên quan.

### 7.3. Request ID

Request ID là định danh ở tầng ứng dụng/gateway. Nó có thể khác Trace ID:

- Một request ID có thể ánh xạ tới một trace.
- Một trace có thể bao gồm nhiều service requests.
- Một batch span có thể xử lý nhiều message/request contexts.
- Retry có thể giữ hoặc thay đổi request ID tùy contract.

Ghi rõ nguồn và semantics của request ID. Không thay Trace ID bằng Request ID khi cấu hình Grafana trace links.

### 7.4. Chuẩn hóa encoding

Một số hệ thống ghi Trace ID chữ thường, một số ghi chữ hoa; một số thêm prefix hoặc format JSON khác. Chọn một format canonical, thường là hexadecimal lowercase không có prefix, và normalize ở logger/collector nếu an toàn.

Trước khi thay đổi, kiểm tra:
- Trace ID có đúng độ dài/hex format?
- Span ID có đúng độ dài?
- Field chứa ID có bị quote hoặc prefix?
- Có khoảng trắng hoặc newline?
- Log field có bị parse thành số và mất leading zeros không?

ID nên được giữ như string.

### 7.5. Không nhầm baggage với identity

OpenTelemetry Baggage truyền context key/value qua boundaries. Baggage không phải thay thế cho Resource attributes hay Trace ID. Chỉ truyền những keys cần thiết; tránh đưa PII, secrets hoặc dữ liệu lớn vào baggage vì chúng có thể lan rộng qua nhiều service.

---

## 8. Thiết kế Grafana variables dùng chung

### 8.1. Một variable cho mỗi dimension

Dashboard có thể cung cấp variables:

- `$service` — canonical service name.
- `$environment` — canonical environment.
- `$cluster` — cluster.
- `$namespace` — Kubernetes namespace.
- `$version` — service version khi cần so sánh release.

Đặt tên và ý nghĩa biến nhất quán giữa dashboards. Nếu một dashboard dùng `$app` còn dashboard khác dùng `$service` cho cùng dimension, người dùng dễ truyền nhầm value vào links.

### 8.2. Values của variable phải khớp datasource

Variable service cần trả về cùng tập canonical values ở Prometheus, Loki và Tempo. Nếu một datasource lưu `checkout_api` và datasource khác lưu `checkout-api`, dropdown có thể hoạt động ở panel này nhưng không hoạt động ở panel khác.

Có thể dùng query riêng theo datasource, nhưng phải bảo đảm kết quả được chuẩn hóa về cùng vocabulary. Không dùng label values của một datasource làm chuẩn nếu nguồn đó có metadata cũ hoặc thiếu.

### 8.3. Multi-value và All

Nếu variable hỗ trợ nhiều giá trị, query phải dùng cú pháp phù hợp:

~~~promql
http_requests_total{service_name=~"$service", deployment_environment=~"$environment"}
~~~

Với Loki, selector có thể dùng regex matcher nếu Grafana variable interpolation được cấu hình đúng:

~~~logql
{service_name=~"$service", environment=~"$environment"}
~~~

Các ví dụ giả định multi-value/All được interpolate thành regex-compatible values. Hãy dùng format option phù hợp của Grafana variable editor và kiểm tra query sau interpolation. Không nối chuỗi variable thủ công nếu value có ký tự regex đặc biệt.

### 8.4. Variable phụ thuộc

Có thể tạo cascade:

- Chọn environment trước.
- Danh sách service chỉ hiển thị service có dữ liệu trong environment.
- Chọn service.
- Danh sách version/instance thu hẹp theo service.

Kiểm tra refresh behavior của variables khi đổi parent variable. Nếu một variable giữ giá trị cũ không còn hợp lệ, panel có thể trả rỗng hoặc hiển thị sai ngữ cảnh.

### 8.5. Giữ nguyên semantics khi đổi datasource

Nếu dashboard dùng Prometheus cho metrics, Loki cho logs và Tempo cho traces, variable `$service` cần cùng một nghĩa ở cả ba. Nếu một datasource không có label tương ứng, tạo mapping rõ ràng hoặc ẩn panel không hỗ trợ; không dùng một field khác nghĩa chỉ vì tên gần giống.
 

---

## 9. Cấu hình liên kết giữa logs và traces

### 9.1. Trace-to-logs

Trong Grafana, cấu hình Trace to logs cho Tempo datasource có thể dùng trace context và các Resource attributes để tìm log tương ứng trong Loki. Cấu hình thường cần:

- Loki datasource UID.
- Field chứa Trace ID trong logs.
- Mapping các Resource attributes sang Loki labels.
- Time range quanh span/trace.
- Query filters bổ sung như service và environment.
- Quyền truy cập datasource đích.

Ví dụ mapping:

| Tempo Resource | Loki label |
| --- | --- |
| `service.name` | `service_name` |
| `deployment.environment.name` | `environment` |
| `k8s.namespace.name` | `namespace` |
| `k8s.cluster.name` | `cluster` |

Nếu mapping sai, link có thể tạo query không khớp. Kiểm tra query được sinh ra trước khi kết luận Loki không có log.

### 9.2. Logs-to-traces bằng derived fields

Loki datasource có thể cấu hình derived field để nhận diện Trace ID trong log line/structured metadata và tạo link mở Tempo. Cần xác định:

- Regex hoặc JSON field extraction phù hợp với format log.
- Tên field thực tế.
- Tempo datasource UID.
- Định dạng Trace ID.
- Có cần truyền service/environment context hay không.

Không dùng regex quá rộng có thể bắt nhầm request ID hoặc span ID. Ưu tiên parse JSON field rõ ràng khi logs có cấu trúc.

### 9.3. Trace ID không phải label index bắt buộc

Để mở trace từ log, Trace ID có thể nằm trong log body/structured metadata và được trích xuất lúc hiển thị. Không cần biến Trace ID thành Loki stream label. Việc đó tạo một stream riêng cho rất nhiều trace IDs và làm cardinality tăng mạnh.

### 9.4. Time range liên kết

Trace-to-logs thường chọn một cửa sổ quanh span/trace. Nếu log timestamp dùng ingest time còn trace dùng event time, cửa sổ có thể lệch. Hãy kiểm tra clock synchronization, timestamp parsing và ingestion delay.

### 9.5. Quyền và tenant

User có thể xem trace nhưng không có quyền đọc logs tương ứng, hoặc hai datasource dùng tenant khác nhau. Link mở ra query rỗng có thể do quyền/tenant mapping chứ không phải thiếu telemetry.

Không mở rộng quyền toàn tenant chỉ để làm correlation hoạt động. Cấu hình datasource access và tenant routing theo chính sách hiện hành.

---

## 10. Liên kết metrics với traces qua exemplars

### 10.1. Metrics cho biết xu hướng, trace cho biết một ví dụ

Metrics có thể cho thấy latency tăng ở service/version/environment. Trace cung cấp một request sample để xem spans nào chiếm thời gian.

Một **exemplar** có thể đính kèm Trace ID vào một metric observation/sample, giúp Grafana mở trace tương ứng khi backend và instrumentation hỗ trợ.

### 10.2. Không biến Trace ID thành metric label

Không tạo metric kiểu:

~~~promql
http_requests_total{trace_id="4bf92f3577b34da6a3ce929d0e0e4736"}
~~~

Mỗi request có thể tạo một trace ID mới, khiến số time series tăng rất lớn. Hãy dùng exemplar hoặc correlation mechanism được hỗ trợ.

### 10.3. Kiểm tra exemplar pipeline

Để exemplar hoạt động, xác minh:

1. Instrumentation ghi exemplar hoặc backend nhận exemplar.
2. Metrics exporter/remote write giữ exemplar.
3. Prometheus-compatible backend hỗ trợ lưu/serve exemplar.
4. Grafana datasource bật tính năng phù hợp.
5. Trace ID format khớp với Tempo.
6. Trace còn trong retention và user có quyền truy cập.

Nếu panel có metric nhưng không có exemplar, trace link có thể không xuất hiện; điều đó không có nghĩa tracing bị hỏng.

### 10.4. Một exemplar không đại diện population

Exemplar là một sample tham chiếu. Không dùng một trace chậm để kết luận mọi request đều chậm. Dùng histogram/quantiles và request volume để đánh giá population; trace để phân tích trường hợp cụ thể.

---

## 11. Chuẩn hóa alias và migration

### 11.1. Lập bảng alias trước khi thay đổi

Ví dụ:

| Field | Raw value | Canonical value | Hành động |
| --- | --- | --- | --- |
| service name | `checkout_api` | `checkout-api` | Rename/normalize |
| service name | `checkout` | `checkout-api` | Map nếu xác nhận cùng service |
| environment | `prod` | `production` | Normalize |
| environment | `prd` | `production` | Normalize |
| environment | `preprod` | Theo vocabulary tổ chức | Xác minh trước |
| service version | `v2.14` | `2.14.0` | Chỉ normalize nếu quy tắc version rõ |

Không map theo fuzzy matching. Hai tên gần nhau có thể là hai services khác nhau. Xác nhận owner/repository/deployment trước khi gộp.

### 11.2. Phân biệt rename và merge

- **Rename:** một định danh cũ đổi sang định danh mới nhưng vẫn cùng entity.
- **Merge:** nhiều alias thực sự chỉ cùng một entity.
- **Split:** một tên cũ được tách thành nhiều services mới.

Merge/split có tác động lớn tới lịch sử metrics, logs và dashboards. Lưu mapping có hiệu lực theo thời gian nếu cần phân tích dữ liệu lịch sử.

### 11.3. Giai đoạn migration

Một kế hoạch an toàn có thể gồm:

1. Lập inventory các giá trị hiện có ở từng datasource.
2. Xác nhận canonical vocabulary với service owners.
3. Thêm mapping ở ingestion/collector.
4. Cho phép query tương thích cả alias cũ và canonical trong thời gian chuyển đổi.
5. Cập nhật dashboard variables, alerts và correlations.
6. Theo dõi tỷ lệ dữ liệu còn dùng alias cũ.
7. Dừng alias cũ sau khi nguồn phát đã migrate.
8. Ghi lại thời điểm chuyển đổi và cách rollback.

### 11.4. Không rewrite lịch sử tùy tiện

Metrics, logs và traces đã lưu có thể giữ giá trị cũ. Không giả định đổi pipeline hôm nay sẽ sửa dữ liệu quá khứ.

Các lựa chọn:
- Query tương thích nhiều alias trong giai đoạn chuyển tiếp.
- Dùng mapping layer cho báo cáo lịch sử.
- Reprocess dữ liệu chỉ khi backend và retention policy cho phép.
- Giữ rõ mốc thời gian trước/sau migration.

### 11.5. Tránh hai nguồn canonical cùng lúc

Nếu SDK phát `service.name=checkout-api` nhưng collector ghi đè thành `checkout`, dashboard lại alias thành `checkout-api`, bạn có ba lớp logic khó kiểm soát. Chọn một nơi sở hữu chuẩn, các tầng sau chỉ map theo contract đã công bố.

---

## 12. Cardinality và lựa chọn labels

### 12.1. Cardinality là gì?

Cardinality là số lượng giá trị khác nhau hoặc số tổ hợp label sets mà hệ thống phải quản lý. Với Prometheus, mỗi tổ hợp labels của một metric có thể tạo một time series riêng. Với Loki, label combinations tạo streams và ảnh hưởng index. Với Tempo, searchable attributes/index dimensions ảnh hưởng dung lượng index và chi phí tìm kiếm.

### 12.2. Ví dụ dimensions thường có cardinality khác nhau

| Dimension | Mức cardinality thường gặp | Cách dùng |
| --- | --- | --- |
| environment | Thấp | Label/resource attribute |
| service.name | Thấp đến vừa | Label/resource attribute |
| cluster | Thấp đến vừa | Label nếu cần |
| namespace | Thấp đến vừa | Label/resource attribute |
| service.version | Có thể tăng theo releases | Chọn lọc |
| pod/instance ID | Có thể cao và thay đổi liên tục | Dùng khi cần debug, cân nhắc backend |
| trace_id/span_id | Rất cao | Field/metadata/exemplar |
| request_id/user_id/order_id | Rất cao | Structured metadata/log body, không index mặc định |

Đây là đánh giá tương đối. Cardinality thực tế phụ thuộc số services, deployments, instances, tenants và thời gian lưu.

### 12.3. Không dùng mọi dimension ở mọi tín hiệu

Một field có thể:
- Là Resource attribute trong Tempo.
- Là label trong Prometheus nếu cardinality được kiểm soát.
- Là structured metadata trong Loki.
- Là display field trong Grafana.

Hợp đồng cần quy định **ý nghĩa** và **nơi lưu**, không bắt mọi backend phải index mọi field.

### 12.4. Cẩn thận với labels kết hợp

Ví dụ Prometheus có:
- 100 services.
- 5 environments.
- 20 versions.
- 200 instances.
- 10 status values.

Nếu mọi dimensions kết hợp trên một metric, số series tiềm năng tăng theo tích các giá trị có thể xuất hiện. Không phải mọi tổ hợp đều tồn tại, nhưng chỉ thêm label vì “có ích” cũng có thể làm storage/memory tăng mạnh.

### 12.5. Kiểm tra trước khi thêm label

Hỏi:
1. Có query/alert cụ thể nào cần dimension này?
2. Tập giá trị có giới hạn không?
3. Giá trị có thay đổi theo từng request không?
4. Có thể dùng structured metadata hoặc exemplar thay thế không?
5. Số series/streams/search index dự kiến là bao nhiêu?
6. Có chính sách tenant/privacy nào liên quan không?


---

## 13. Thiết kế dashboard hỗ trợ cross-signal correlation

### 13.1. Bắt đầu từ một ngữ cảnh chung

Một dashboard vận hành nên cung cấp ngữ cảnh nhất quán:

- Service.
- Environment.
- Cluster/namespace khi phù hợp.
- Version khi điều tra rollout.
- Time range.

Mọi panel liên quan cần dùng cùng ý nghĩa của variables. Tránh để panel metrics lọc environment bằng một field, còn logs panel lọc bằng field khác có nghĩa gần giống.

### 13.2. Một bố cục dashboard tham khảo

~~~text
Dashboard: Service Overview
  Variables:
    $environment
    $service
    $cluster
    $version

  Row 1 — Health
    Request rate
    Error ratio
    p50 / p95 / p99 latency

  Row 2 — Dependencies
    Downstream latency
    Database errors
    Queue lag

  Row 3 — Logs
    Recent error logs
    Link to Loki Explore

  Row 4 — Traces
    Exemplars / slow trace links
    Link to Tempo Explore
~~~

Dashboard summary cho thấy mức độ ảnh hưởng. Explore/Tempo/Loki cung cấp chi tiết điều tra.

### 13.3. Panel query phải dùng canonical values

Ví dụ Prometheus panel:

~~~promql
sum by (service_name) (
  rate(http_server_requests_total{
    service_name="$service",
    deployment_environment="$environment"
  }[5m])
)
~~~

Ví dụ Loki panel:

~~~logql
{service_name="$service", environment="$environment"} |= "error"
~~~

Ví dụ TraceQL khái niệm:

~~~traceql
{
  resource.service.name = "checkout-api"
  && resource.deployment.environment.name = "production"
}
~~~

Các query minh họa giả định label/attribute mapping và variable interpolation đã được cấu hình. Kiểm tra query editor theo datasource, version và syntax thực tế trước khi đưa vào production.

### 13.4. Data links và dashboard links

Có thể tạo links từ:
- Panel metrics sang dashboard chi tiết cùng service/environment/time range.
- Log row sang Tempo trace theo Trace ID.
- Trace span sang Loki query theo service/environment và time window.
- Span/trace sang runbook hoặc deployment record.

Khi truyền variables qua URL, encode values đúng cách và không truyền secrets, raw log body hay PII. Link nên mở đúng datasource/tenant và giữ time range hữu ích.

### 13.5. Correlations và data links khác nhau

Grafana Correlations có thể định nghĩa cách chuyển context giữa datasources; data links gắn hành động vào visualization/field. Dashboard variables giúp giữ context; datasource-specific trace-to-logs/logs-to-traces giúp nối logs và traces.

Không phải mọi phiên bản Grafana có cùng giao diện hoặc khả năng. Chọn cơ chế được hỗ trợ trong bản đang triển khai và kiểm thử trên một trace/log mẫu.

### 13.6. Provisioning và tái sử dụng

Khi dashboards được provisioning từ file hoặc repository:
- Quản lý variables và data source UIDs có version control.
- Dùng dashboard folders/permissions phù hợp.
- Giữ query mappings nhất quán giữa các dashboards.
- Kiểm thử datasource UIDs ở từng environment.
- Không hardcode service/environment cụ thể nếu dashboard được tái sử dụng cho nhiều services.

---

## 14. Kiểm chứng hợp đồng định danh

### 14.1. Tạo một test request xuyên suốt

Một bài test hữu ích phát sinh cùng một request qua nhiều services và tạo đủ ba tín hiệu:

1. Prometheus có request counter/histogram cho service.
2. Loki có log record chứa service/environment và trace_id.
3. Tempo có spans với Resource service/environment và Span attributes.
4. Exemplar hoặc trace link có thể tham chiếu Trace ID nếu pipeline hỗ trợ.

Dùng staging hoặc test environment để tránh tạo lỗi giả trên production.

### 14.2. Bảng kiểm tra đồng nhất

| Kiểm tra | Prometheus | Loki | Tempo |
| --- | --- | --- | --- |
| Service name | Label canonical | Label canonical | Resource service.name |
| Environment | Label canonical | Label canonical | Resource environment |
| Version | Label nếu cần | Metadata/label nếu cần | Resource service.version |
| Instance | Chỉ khi cần | Metadata/label nếu cần | Resource service.instance.id |
| Trace ID | Exemplar reference | Log field/metadata | Trace identifier |
| Span ID | Không dùng label | Log field/metadata | Span identifier |

### 14.3. Test từng bước

- Chọn một service cụ thể.
- Lấy một time window ngắn.
- Query metric theo canonical service/environment.
- Query Loki bằng cùng service/environment.
- Lấy Trace ID từ log.
- Mở trace trong Tempo.
- So Resource values với log labels.
- Kiểm tra metrics exemplar nếu có.
- Xác nhận links truyền đúng variables và time range.

Nếu một bước thất bại, kiểm tra mapping ở tầng gần nhất thay vì thêm regex/alias vào mọi panel.

### 14.4. Kiểm tra độ phủ

Không chỉ kiểm tra một pod. Lặp lại với:
- Ít nhất hai instances của cùng service.
- Hai services khác nhau.
- Production và staging.
- Một phiên bản cũ và một phiên bản mới trong migration.
- Một request thành công và một request lỗi có kiểm soát.

Điều này phát hiện các pipeline gán Resource tĩnh hoặc environment sai cho một số targets.

### 14.5. Kiểm tra dữ liệu thiếu và alias lạ

Tạo báo cáo/queries để đếm:
- service.name missing/unknown.
- Environment missing.
- Service aliases ngoài vocabulary.
- Version chưa chuẩn.
- Logs thiếu trace_id khi lẽ ra có context.
- Metrics series có label values không hợp lệ.

Đặt ngưỡng và owner xử lý. Không tự động chuyển missing thành production để làm panel trông đầy đủ.

---

## 15. Migration runbook: đổi naming convention có kiểm soát

### 15.1. Trước migration

1. Chốt canonical names và aliases.
2. Xác định owner của mỗi service.
3. Lập inventory query/dashboard/alert đang dùng keys cũ.
4. Đánh giá cardinality và storage impact.
5. Chọn nguồn phát chuẩn (SDK/deployment/collector).
6. Chuẩn bị dashboard test và rollback.

### 15.2. Trong migration

1. Triển khai canonical Resource/labels ở staging.
2. Tạo traces, logs và metrics test.
3. Xác minh ba nguồn dùng cùng giá trị.
4. Cập nhật Grafana variables và correlations.
5. Cho query hỗ trợ cả alias cũ và canonical trong khoảng chuyển tiếp.
6. Theo dõi số liệu alias cũ và lỗi query.
7. Mở rộng rollout theo service/environment.
8. Giữ raw values có kiểm soát để truy nguyên.

### 15.3. Sau migration

- Xác nhận nguồn phát không còn alias cũ.
- Loại bỏ query compatibility sau thời hạn đã định.
- Cập nhật runbooks và service catalog.
- Ghi mốc thời gian thay đổi.
- Kiểm tra dashboard/alerts và saved links.
- Theo dõi cardinality, index size và query latency.
- Chỉ xóa mapping cũ khi lịch sử/retention không còn cần nó.

### 15.4. Rollback

Nếu canonical mapping làm panel rỗng hoặc tenant mapping sai:

1. Khôi phục pipeline mapping trước đó.
2. Giữ dashboard query tương thích với cả hai naming sets.
3. Xác định service/tenant bị ảnh hưởng.
4. Kiểm tra telemetry mới sau rollback.
5. Ghi rõ thời điểm và dữ liệu có thể mang alias nào.

Không xóa dữ liệu hoặc đổi mọi dashboards hàng loạt khi chưa xác định phạm vi lỗi.


---

## 16. Case study 1 — Dashboard metrics có dữ liệu nhưng Logs panel trống

### Bối cảnh

Prometheus có series service_name=checkout-api. Logs panel dùng service_name=checkout-api nhưng Loki chỉ có label service=checkout-api.

### Điều tra

- Xem labels thực tế trong Loki.
- Kiểm tra log pipeline mapping.
- Xác nhận service và environment không bị parse nhầm từ container name.
- So query sau khi interpolation.

### Cải tiến

Chuẩn hóa Loki label theo contract hoặc sửa panel mapping rõ ràng. Không thêm nhiều alias rải rác trong dashboard mà không có migration plan.

---

## 17. Case study 2 — Production và staging bị gộp

### Bối cảnh

Một dashboard dùng service.name để nhóm metrics, nhưng không có environment dimension. Production và staging có cùng tên service.

### Hậu quả

Request rate, error ratio và logs bị gộp; người trực ca không xác định được lỗi ở môi trường nào.

### Cải tiến

Thêm environment canonical ở Resource/labels, cập nhật variables và panels, rồi xác minh hai environments tách biệt. Không gắn hậu tố prod/staging vào service.name.

---

## 18. Case study 3 — Trace-to-logs tạo query sai

### Bối cảnh

Tempo Resource dùng deployment.environment.name=production. Loki dùng env=prod. Trace-to-logs mapping truyền environment=production nên Loki không tìm thấy logs.

### Cách xử lý

- Kiểm tra mapping Resource → Loki label.
- Xác nhận alias map ở ingestion.
- Dùng canonical environment value thống nhất.
- Test lại với một trace ID đã biết.

### Bài học

Datasource field names có thể khác, nhưng mapping và value semantics phải rõ ràng.

---

## 19. Case study 4 — Cardinality tăng sau khi thêm trace_id label

### Bối cảnh

Một pipeline đưa trace_id vào Loki index labels để tìm log nhanh.

### Triệu chứng

Stream count tăng mạnh, index lớn hơn, query và ingestion chịu áp lực.

### Cải tiến

Chuyển trace_id sang structured metadata hoặc log body, dùng derived fields/trace-to-logs để mở Tempo. Metrics dùng exemplars thay vì trace_id labels.

---

## 20. Case study 5 — service.name đổi theo mỗi deployment

### Bối cảnh

Một nhóm gắn version vào service name: checkout-api-v2.13, checkout-api-v2.14.

### Hậu quả

Dashboard coi mỗi release là service riêng, variables và alerts bị phân mảnh.

### Cải tiến

Giữ service.name=checkout-api, đưa version vào service.version. Dùng version variable khi cần so sánh rollout.

---

## 21. Case study 6 — Request ID bị dùng thay Trace ID

### Bối cảnh

Logs có request_id nhưng Grafana derived field coi đó là Trace ID. Link mở Tempo không có kết quả.

### Điều tra

- Kiểm tra ID format.
- So với Trace ID của span.
- Xác định request ID có quan hệ một-một hay một-nhiều.
- Kiểm tra logger có lấy active trace context không.

### Cải tiến

Ghi trace_id/span_id đúng từ tracing context; giữ request_id như một định danh ứng dụng riêng.

---

## 22. Case study 7 — Một số pods thiếu environment

### Bối cảnh

Metrics và traces từ phần lớn pods có production, một số pod lại không có environment.

### Nguyên nhân

Deployment manifests không đồng nhất hoặc Resource detector không chạy ở một node pool.

### Cải tiến

Kiểm tra rollout config, collector enrichment và từng instance. Báo dữ liệu missing riêng; không gán mặc định production cho dữ liệu không rõ.

---

## 23. Case study 8 — Sau migration, dashboard lịch sử bị rỗng

### Bối cảnh

Pipeline đổi prod thành production. Dashboard cũ truy vấn prod trên cả time range bao gồm dữ liệu mới.

### Cải tiến

Trong thời gian chuyển đổi, query tương thích alias cũ và canonical; sau khi retention/history không còn cần alias cũ, bỏ compatibility. Ghi mốc migration trong dashboard/runbook.

---

## 24. Quy trình thực hành A — Lập hợp đồng canonical

**Mục tiêu:** Định nghĩa service/environment/instance/trace identifiers nhất quán.

1. Chọn một service thử nghiệm.
2. Ghi service.name, service.namespace và service.version.
3. Chọn vocabulary environment.
4. Ghi rõ service.instance.id, cluster, namespace và pod.
5. Phân biệt trace_id, span_id và request_id.
6. Tạo bảng mapping cho Prometheus, Loki và Tempo.
7. Xác định field nào là label, Resource attribute, structured metadata hoặc exemplar.
8. Ghi owner và version của contract.
9. Review với service owner và observability owner.
10. Lưu contract trong repository được quản lý.

**Tiêu chí đạt:** Mỗi field có ý nghĩa, scope, type, owner và mapping cụ thể.

---

## 25. Quy trình thực hành B — Kiểm tra mapping ba nguồn

**Mục tiêu:** Xác nhận một service có cùng identity trong metrics, logs và traces.

1. Phát request thử nghiệm qua service.
2. Query Prometheus theo service_name/environment canonical.
3. Query Loki theo service_name/environment.
4. Lấy trace_id từ log.
5. Mở trace trong Tempo.
6. So Resource service.name và environment.
7. So version/instance khi cần.
8. Kiểm tra trace-to-logs và logs-to-traces.
9. Ghi lại query/field mismatch.
10. Sửa mapping ở nguồn/pipeline rồi chạy lại.

**Tiêu chí đạt:** Một request có thể được theo dõi qua ba nguồn bằng cùng service/environment context và trace ID.

---

## 26. Quy trình thực hành C — Thiết kế Grafana variables và links

**Mục tiêu:** Tạo dashboard có filter chung và drill-down đúng context.

1. Tạo variables service và environment.
2. Xác nhận values lấy từ canonical set.
3. Dùng variables trong Prometheus query.
4. Dùng cùng variables trong Loki query.
5. Cấu hình Tempo trace search/link theo mapping.
6. Tạo data link từ log row sang trace.
7. Tạo dashboard link giữ service/environment/time range.
8. Test single-value, multi-value và All.
9. Kiểm tra URL encoding và quyền datasource.
10. Test với hai services và hai environments.

**Tiêu chí đạt:** Thay variable không làm panels khác hiểu sai dimension hoặc query nhầm tenant.

---

## 27. Quy trình thực hành D — Migration alias

**Mục tiêu:** Đổi service/environment naming mà không làm dashboard gián đoạn.

1. Inventory alias hiện tại.
2. Xác nhận alias nào cùng entity.
3. Chốt canonical vocabulary.
4. Thêm normalization ở ingestion.
5. Tạo query tương thích cả cũ và mới.
6. Cập nhật dashboard variables/alerts/correlations.
7. Theo dõi số dữ liệu còn dùng alias cũ.
8. Rollout theo service.
9. Kiểm thử rollback.
10. Gỡ compatibility khi thời hạn migration và retention cho phép.

**Tiêu chí đạt:** Không merge nhầm services, không bỏ sót lịch sử và có thể rollback mapping.




---

## 28. Câu hỏi tự kiểm tra

### Câu 1 — Service identity

service.name nên nhận diện service logic hay một pod cụ thể?

### Câu 2 — Service namespace

service.namespace có luôn bằng Kubernetes namespace không?

### Câu 3 — Version

Vì sao không đưa service.version vào service.name?

### Câu 4 — Environment

prod, prd và production nên được xử lý thế nào nếu cùng chỉ một environment?

### Câu 5 — Unknown environment

Có nên mặc định environment bị thiếu là production không?

### Câu 6 — Instance ID

service.instance.id dùng để nhận diện điều gì?

### Câu 7 — Resource mapping

Resource service.name của Tempo có thể được ánh xạ sang Prometheus label service_name không?

### Câu 8 — Label names

Vì sao tên label Prometheus/Loki có thể khác OTel attribute name?

### Câu 9 — Resource metrics

Resource attributes có luôn tự động thành Prometheus labels không?

### Câu 10 — Loki labels

Vì sao trace_id thường không nên là Loki index label?

### Câu 11 — Trace ID

Trace ID dùng để liên kết điều gì?

### Câu 12 — Span ID

Span ID khác Trace ID thế nào?

### Câu 13 — Request ID

Request ID có luôn giống Trace ID không?

### Câu 14 — Exemplars

Exemplar giúp liên kết metrics và traces như thế nào?

### Câu 15 — Variable

Vì sao Grafana variable service cần dùng canonical values?

### Câu 16 — Multi-value

Khi variable có nhiều giá trị, vì sao cần kiểm tra query interpolation?

### Câu 17 — Trace-to-logs

Trace-to-logs cần mapping nào để tìm đúng logs?

### Câu 18 — Logs-to-traces

Derived field trong Loki giúp làm gì?

### Câu 19 — Time range

Vì sao trace-to-logs có thể không tìm thấy log dù Trace ID đúng?

### Câu 20 — Cardinality

High cardinality ảnh hưởng Prometheus và Loki như thế nào?

### Câu 21 — Normalization

Nên chuẩn hóa alias ở nguồn/pipeline hay viết regex riêng trong từng dashboard?

### Câu 22 — Rename và merge

Rename khác merge service identity như thế nào?

### Câu 23 — Historical data

Đổi pipeline hôm nay có tự sửa metrics/logs/traces lịch sử không?

### Câu 24 — Instance label

Có nên đưa pod/instance ID vào mọi metric không?

### Câu 25 — Service display name

Tên hiển thị thân thiện có nên dùng làm query identifier không?

### Câu 26 — Missing service

service.name missing nên được xử lý thế nào?

### Câu 27 — Mapping mismatch

Metrics có dữ liệu nhưng logs panel trống. Nên kiểm tra gì trước?

### Câu 28 — Tenant

Trace và logs ở hai tenant khác nhau có thể làm correlation thất bại không?

### Câu 29 — Baggage

OpenTelemetry Baggage có thay thế Resource attributes hoặc Trace ID không?

### Câu 30 — Contract

Một identity contract tối thiểu cần ghi những thông tin gì?

---

## 29. Đáp án tham khảo

1. Service logic ổn định qua deployments; pod là instance.
2. Không. Kubernetes namespace là hạ tầng; service.namespace là nhóm service logic.
3. Vì release mới vẫn là cùng service; version là dimension riêng.
4. Ánh xạ về một canonical value theo contract và giữ raw alias có kiểm soát trong migration.
5. Không. Đánh dấu missing/unknown theo policy và sửa nguồn dữ liệu.
6. Một instance cụ thể của service trong vòng đời instance.
7. Có, nếu pipeline mapping rõ và giữ cùng semantics.
8. Backend label syntax/exporter mapping có thể khác; OTel keys thường dùng dấu chấm.
9. Không. Promote/copy phụ thuộc exporter/receiver configuration.
10. Cardinality rất cao có thể tạo quá nhiều streams/index entries.
11. Các spans trong cùng trace và liên kết log/exemplar với trace.
12. Span ID nhận diện một span; Trace ID nhận diện trace chứa spans đó.
13. Không. Request ID thuộc application/gateway và có semantics riêng.
14. Exemplar giữ tham chiếu Trace ID cho một metric sample khi backend hỗ trợ.
15. Để cùng một lựa chọn filter hoạt động nhất quán ở các datasource.
16. Vì All/multi-value cần format phù hợp; value chứa ký tự regex có thể đổi ý nghĩa.
17. Trace/resource fields sang Loki labels, Trace ID field, time range, datasource và quyền.
18. Trích xuất Trace ID từ log và tạo link mở Tempo.
19. Time range, ingestion delay, timestamp mismatch, tenant hoặc permissions có thể sai.
20. Tăng time series ở Prometheus và streams/index ở Loki.
21. Ưu tiên chuẩn hóa tại nguồn/pipeline; dashboard chỉ xử lý compatibility có thời hạn.
22. Rename là cùng entity đổi tên; merge là nhiều alias được xác nhận là một entity.
23. Không. Dữ liệu lịch sử thường giữ values cũ trừ khi được reprocess.
24. Chỉ khi có nhu cầu query và cardinality/storage được đánh giá.
25. Không. Dùng canonical machine identifier; display name dành cho UI.
26. Theo dõi missing riêng, sửa SDK/collector; không mặc định gán production.
27. So labels thực tế, canonical values, query sau interpolation và environment mapping.
28. Có. Tenant routing/permissions có thể khiến link query rỗng.
29. Không. Baggage truyền context key/value; Resource và Trace ID có vai trò riêng.
30. Name, meaning/scope, type, canonical values, source/owner, backend mapping, alias/migration rules và validation.

---

## 30. Checklist chuẩn hóa và correlation

### Canonical identity

- [ ] service.name ổn định, nhận diện service logic.
- [ ] service.namespace có ý nghĩa rõ và không nhầm Kubernetes namespace.
- [ ] service.version tách khỏi service.name.
- [ ] service.instance.id nhận diện instance, không phải service.
- [ ] Environment vocabulary được chốt.
- [ ] Alias prod/prd/production được ánh xạ rõ.
- [ ] Missing/unknown values không bị mặc định thành production.
- [ ] Cluster, namespace, pod, host và region có scope riêng.

### Prometheus

- [ ] Labels service/environment có canonical values.
- [ ] Resource attributes được promote theo cấu hình có chủ đích.
- [ ] Không đưa trace_id/span_id/request_id thành metric labels.
- [ ] Instance/version labels được đánh giá cardinality.
- [ ] Exemplars được kiểm tra nếu cần trace drill-down.

### Loki

- [ ] service_name/environment labels nhất quán.
- [ ] Label set có cardinality phù hợp.
- [ ] Trace ID/Span ID nằm trong field/structured metadata phù hợp.
- [ ] Structured metadata được dùng cho identifiers có cardinality cao khi hỗ trợ.
- [ ] Trace-to-logs và derived fields được test.
- [ ] Query selectors sử dụng đúng canonical values.

### Tempo / OpenTelemetry

- [ ] Resource service.name/version/environment đúng.
- [ ] Resource và Span attributes không bị đảo scope.
- [ ] Trace ID/Span ID được giữ đúng format.
- [ ] Span links và parent-child được hiểu đúng.
- [ ] TraceQL query đúng scope/type.
- [ ] Sampling/retention/propagation được xét khi trace thiếu.

### Grafana

- [ ] Variables service/environment dùng cùng vocabulary.
- [ ] Multi-value/All interpolation được test.
- [ ] Dashboard links truyền đúng context.
- [ ] Trace-to-logs mapping đúng Loki labels.
- [ ] Logs-to-traces derived fields mở đúng Tempo.
- [ ] Datasource UIDs và tenant permissions đúng.
- [ ] Data links không truyền secrets/PII.
- [ ] Dashboard panels dùng cùng semantics.

### Migration và vận hành

- [ ] Alias inventory và canonical contract được lưu.
- [ ] Owner của service identity được xác định.
- [ ] Query tương thích cũ/mới có thời hạn.
- [ ] Có kiểm thử staging và rollback.
- [ ] Theo dõi dữ liệu missing/alias cũ.
- [ ] Không rewrite lịch sử ngoài kế hoạch.
- [ ] Cardinality và query latency được theo dõi.
- [ ] Runbook được cập nhật sau migration.

---

## 31. Tổng kết và tài liệu tham khảo

Chuẩn hóa tên dịch vụ, nhãn môi trường và định danh giữa các nguồn là nền tảng để liên kết metrics, logs và traces trong Grafana:

- **Service identity** phải ổn định và độc lập với environment, version, pod hay host.
- **Environment** cần vocabulary canonical; alias cũ phải được ánh xạ có kiểm soát.
- **Resource attributes** nhận diện producer trong OpenTelemetry/Tempo; Prometheus và Loki có thể dùng label names khác nhưng phải giữ cùng semantics.
- **Trace ID/Span ID** liên kết log và trace; **exemplars** liên kết metric sample với trace khi được hỗ trợ.
- **Cardinality** quyết định nơi lưu field: không đưa mọi ID vào Prometheus labels hoặc Loki index labels.
- **Grafana variables, correlations và data links** chỉ hoạt động tin cậy khi values, field scope, datasource UIDs, tenant và time range được mapping đúng.
- **Migration** cần inventory, compatibility window, validation, rollback và mốc thời gian rõ ràng.

Quy trình triển khai gợi ý:

**Chốt canonical contract → chuẩn hóa SDK/collector/agents → mapping từng backend → cấu hình Grafana variables/correlations → test một request xuyên ba tín hiệu → rollout và theo dõi alias/cardinality.**

Tài liệu tham khảo:

- [OpenTelemetry — Resources](https://opentelemetry.io/docs/concepts/resources/)
- [OpenTelemetry — Resource semantic conventions](https://opentelemetry.io/docs/specs/semconv/resource/)
- [OpenTelemetry — Service resource attributes](https://opentelemetry.io/docs/specs/semconv/resource/service/)
- [OpenTelemetry — Trace context](https://opentelemetry.io/docs/specs/otel/trace/api/#spancontext)
- [OpenTelemetry — Baggage](https://opentelemetry.io/docs/concepts/signals/baggage/)
- [OpenTelemetry Collector — Processors](https://opentelemetry.io/docs/collector/components/processor/)
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/)
- [Prometheus — Exposition formats and labels](https://prometheus.io/docs/instrumenting/exposition_formats/)
- [Prometheus — Exemplars](https://prometheus.io/docs/prometheus/latest/feature_flags/#exemplars-storage)
- [Grafana Loki — Labels](https://grafana.com/docs/loki/latest/get-started/labels/)
- [Grafana Loki — Structured metadata](https://grafana.com/docs/loki/latest/get-started/labels/structured-metadata/)
- [Grafana — Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/)
- [Grafana — Configure trace to logs](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/)
- [Grafana — Loki derived fields](https://grafana.com/docs/grafana/latest/datasources/loki/configure-loki-data-source/)
- [Grafana — Correlations](https://grafana.com/docs/grafana/latest/administration/correlations/)
- [Grafana — Dashboard variables](https://grafana.com/docs/grafana/latest/dashboards/variables/)


---

