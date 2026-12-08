# Tạo đường điều tra từ dịch vụ đến instance và thao tác cụ thể

> **Chương:** Dashboard ứng dụng  
> **Module:** OBSERVABILITY_VISUALIZATION_GRAFANA  
> **Phạm vi:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Một dashboard ứng dụng báo rằng dịch vụ checkout có tỷ lệ lỗi 5xx tăng. Người trực ca cần trả lời nhanh: **dịch vụ nào đang gặp vấn đề, instance nào bị ảnh hưởng, và thao tác/API cụ thể nào gây ra lỗi hoặc độ trễ?** Nếu dashboard chỉ có một biểu đồ tổng hợp theo service, người xem phải tự mở nhiều Explore tab, gõ lại bộ lọc và nhớ time range. Trong quá trình đó, họ có thể mất environment, cluster hoặc thời điểm sự cố.

Một application dashboard tốt tạo thành **đường điều tra có thể đi theo từng cấp**:

1. **Service:** xác định dịch vụ bị ảnh hưởng qua traffic, errors và latency.
2. **Instance:** phân rã service theo pod, VM hoặc instance để tìm node bất thường.
3. **Operation:** đi sâu vào route, method, RPC operation hoặc span name để xác định thao tác cụ thể.
4. **Evidence:** mở logs và traces trong cùng scope để hiểu lỗi, dependency và request path.

Mỗi bước drill-down cần giữ **environment, cluster, service và time range**; bước sau bổ sung đúng chiều phân tích mới. Người học sẽ thiết kế dashboard theo ba tầng, tạo variables phụ thuộc, dùng PromQL/LogQL/TraceQL, tạo Data links từ Table/Time series, kiểm tra query đích và xử lý trường hợp No data.

**Kết quả học tập:** Người học có thể thiết kế overview theo service; drill-down từ service sang instance rồi operation; phân biệt instance, pod và route; đặt tên variables/labels nhất quán; giữ ngữ cảnh thời gian; liên kết metrics với logs/traces; tránh high-cardinality labels; và bàn giao một dashboard có thể tái hiện đường điều tra.

## 1. Mô hình điều tra ba tầng

~~~mermaid
flowchart TD
    A["Application overview"] --> B["Chọn service: checkout"]
    B --> C["Service detail: traffic / errors / latency"]
    C --> D["Chọn instance hoặc pod"]
    D --> E["Instance detail: health / resource / restarts"]
    E --> F["Chọn operation / normalized route"]
    F --> G["Operation detail: latency / errors / dependencies"]
    G --> H["Logs theo service + instance + operation"]
    G --> I["Traces theo service + operation + time"]
    H --> J["Tìm lỗi cụ thể"]
    I --> J
~~~

Đường điều tra có thể được cài đặt bằng một dashboard có variables thay đổi theo từng bước hoặc bằng ba dashboard chuyên biệt. Với hệ thống nhiều service, cách chia thành **Service overview → Service detail → Instance/operation detail** thường dễ đọc, phân quyền và bảo trì hơn.

### Mỗi tầng trả lời một câu hỏi

| Tầng | Câu hỏi | Dimensions chính | Visualization gợi ý |
|---|---|---|---|
| Service | Dịch vụ nào bất thường? | environment, cluster, service | Table, Stat, Time series |
| Instance | Instance/pod nào bất thường? | service, instance/pod, node | Table, Time series, State timeline |
| Operation | Route/RPC/span nào bất thường? | service, instance, operation, method | Table, Bar chart, Time series |
| Evidence | Request nào và lỗi gì? | trace ID, request ID, timestamp | Logs, Trace view, links |

Không cần hiển thị mọi chiều trên cùng một panel. Dashboard overview cần cho biết nơi bắt đầu; dashboard detail cần hỗ trợ ra quyết định tiếp theo.

## 2. Thiết kế dashboard và phạm vi mỗi trang

Một cấu trúc thực tế có thể gồm:

| Dashboard | Vai trò | Variables tối thiểu |
|---|---|---|
| **Application overview** | So sánh tình trạng các service | environment, cluster |
| **Service detail** | Một service, phân tích theo instance và operation | environment, cluster, service |
| **Instance detail** | Một instance/pod, phân tích theo operation và evidence | environment, cluster, service, instance |

Nếu tổ chức có nhiều ứng dụng, có thể thêm folder/team ownership và dashboard tags. UID dashboard cần ổn định để Data links và provisioning tham chiếu đúng.

### Application overview

Panel nên ưu tiên:

- Service request rate.
- Error ratio (5xx hoặc lỗi theo business definition).
- p95/p99 latency.
- Số instance/pod đang healthy hoặc ready.
- Bảng service xếp theo error ratio hoặc latency.
- Annotation cho deploy/incident nếu nguồn sự kiện đã được cấu hình.

### Service detail

Panel nên ưu tiên:

- Traffic/error/latency của service đã chọn.
- Error ratio theo status code.
- RPS và p95 theo instance/pod.
- Bảng operation/route theo request rate, error ratio, p95.
- Logs liên quan theo service/time.
- Trace search hoặc exemplar link.

### Instance detail

Panel nên ưu tiên:

- CPU, memory, restart, readiness hoặc health metrics nếu có.
- Traffic/error/latency theo instance.
- Bảng operation trên instance.
- Logs của instance và service.
- Traces có service/operation attributes phù hợp.

**Không giả định mọi runtime có cùng khái niệm instance.** Trong Kubernetes, instance thường được đại diện bởi pod; trên VM có thể là host/instance label; trong service mesh có thể là workload/pod. Ghi rõ dimension thực tế trong dashboard description.

## 3. Chuẩn hóa dữ liệu trước khi dựng dashboard

Dashboard chỉ drill-down tốt khi metrics, logs và traces có thể liên hệ bằng những dimensions nhất quán.

### Bảng mapping khuyến nghị

| Ý nghĩa | Prometheus metric label | Loki stream label / field | OpenTelemetry resource/span attribute |
|---|---|---|---|
| Môi trường | environment | environment | deployment.environment.name |
| Cluster | cluster | cluster | k8s.cluster.name |
| Service | service_name hoặc service | service_name | service.name |
| Instance | instance | instance hoặc pod | service.instance.id / k8s.pod.name |
| Namespace | namespace | namespace | k8s.namespace.name |
| Operation | http_route / operation | route hoặc parsed field | http.route / rpc.method / span name |
| HTTP method | method | method hoặc parsed field | http.request.method |
| Status | status_code | status / parsed field | http.response.status_code |
| Trace ID | exemplar label nếu có | structured field/metadata | trace ID của span context |

Đây là **schema minh họa**, không phải quy ước bắt buộc cho mọi exporter. Trước khi viết query, hãy xem metric labels, Loki labels và span attributes thực tế. Có thể dùng variable chung tên service nhưng mỗi datasource vẫn cần map đúng trường.

### Chuẩn hóa operation

Dùng route template hoặc operation name ổn định:

- Tốt: /orders/{order_id}
- Tốt: POST /payments
- Tốt: CheckoutService/SubmitOrder
- Không phù hợp cho dashboard tổng quan: /orders/ORD-938472
- Không phù hợp: /users/123456/profile

URL động có thể tạo hàng triệu giá trị. Không group dashboard theo raw path hoặc request ID. Dùng route template do framework/instrumentation cung cấp, hoặc chuẩn hóa ở ứng dụng/collector.

## 4. Xác định variables và quan hệ phụ thuộc

Ba dashboard dùng cùng bộ tên variable giúp URL links đơn giản:

| Variable Name | Ví dụ | Kiểu | Phụ thuộc |
|---|---|---|---|
| environment | staging, production | Query/Custom | Không |
| cluster | stg-a, prod-east | Query | environment |
| service | checkout, payment | Query | environment, cluster |
| instance | checkout-7d9f, checkout-8ab2 | Query | environment, cluster, service |
| operation | /orders/{id}, /payments | Query hoặc Custom | environment, cluster, service; có thể instance |

**Name** là tên kỹ thuật dùng trong query và URL. Label hiển thị có thể là “Dịch vụ”, nhưng URL vẫn dùng var-service nếu Name là service.

### All và Multi-value

- environment thường nên Single-value để tránh gộp staging và production vô tình.
- cluster có thể Multi-value nếu dashboard overview so sánh nhiều cluster.
- service có thể Multi-value ở overview; dashboard Service detail thường nên chọn một service.
- instance thường Single-value ở Instance detail; Multi-value phù hợp khi so sánh một nhóm pods.
- operation có thể Multi-value nếu người dùng so sánh một số routes.
- Include All chỉ bật khi query và panel có ý nghĩa khi All được chọn.

Đối với dashboard điều tra, lựa chọn All quá rộng có thể làm query đắt và khiến panel mất khả năng xác định nguồn gốc. Ghi rõ All là tất cả trong environment/cluster hiện tại hay tất cả toàn hệ thống.

### Biến phụ thuộc

Ví dụ:

1. environment chọn staging.
2. cluster chỉ liệt kê cluster thuộc staging.
3. service chỉ liệt kê service thuộc cluster đã chọn.
4. instance chỉ liệt kê instance của service đó.
5. operation chỉ liệt kê route/operation có dữ liệu của service.

Khi đổi biến cha, biến con phải refresh theo cấu hình phù hợp. Sau khi click link tới dashboard đích, xác minh giá trị service/instance không bị reset vì danh sách options chưa tải hoặc không còn hợp lệ.

## 5. Bắt đầu từ Service overview

Ví dụ metric request counter:

~~~promql
sum by (service_name) (
  rate(
    http_server_request_duration_seconds_count{
      environment=~"${environment:regex}",
      cluster=~"${cluster:regex}"
    }[5m]
  )
)
~~~

Query này tính request rate theo service. Metric name/labels cần thay theo instrumentation thật. Nếu ứng dụng dùng http_requests_total, hãy dùng metric đó; không giả định tên metric giống nhau ở mọi hệ thống.

### Error ratio theo service

~~~promql
100 *
sum by (service_name) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      cluster=~"${cluster:regex}",
      status_code=~"5.."
    }[5m]
  )
)
/
sum by (service_name) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      cluster=~"${cluster:regex}"
    }[5m]
  )
)
~~~

Tử số là tốc độ requests 5xx, mẫu số là tốc độ mọi requests. Đây là tỷ lệ có trọng số theo số requests, không phải trung bình cộng error ratio của từng instance. Nếu metric không có status_code hoặc mã lỗi business khác, thay selector cho đúng schema.

### p95 latency theo service

Với classic histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (service_name, le) (
    rate(
      http_server_request_duration_seconds_bucket{
        environment=~"${environment:regex}",
        cluster=~"${cluster:regex}"
      }[5m]
    )
  )
)
~~~

Nếu dùng native histograms, query có thể khác. Xác nhận metric là histogram, bucket labels tồn tại và đơn vị là seconds trước khi đặt Unit = seconds.

### Table service làm điểm bắt đầu drill-down

Một Table có thể gồm:

| service_name | rps | error_ratio | p95_seconds |
|---|---:|---:|---:|
| checkout | 125 | 3.2% | 0.84 |
| payment | 42 | 0.4% | 0.31 |
| inventory | 18 | 0.0% | 0.12 |

Các số chỉ là dữ liệu lab. Table nên có field service_name rõ ràng để Data link lấy đúng service khi click.

## 6. Drill-down từ Service sang Instance

Khi chọn checkout, dashboard Service detail nhận các variables:

~~~text
var-environment=staging
var-cluster=stg-a
var-service=checkout
from=now-1h
to=now
~~~

### Request rate theo instance

~~~promql
sum by (instance) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      cluster=~"${cluster:regex}",
      service_name=~"${service:regex}"
    }[5m]
  )
)
~~~

### Error ratio theo instance

~~~promql
100 *
sum by (instance) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      cluster=~"${cluster:regex}",
      service_name=~"${service:regex}",
      status_code=~"5.."
    }[5m]
  )
)
/
sum by (instance) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      cluster=~"${cluster:regex}",
      service_name=~"${service:regex}"
    }[5m]
  )
)
~~~

Nếu mẫu số bằng 0, kết quả có thể là NaN/Inf hoặc không có series. Panel nên xử lý No data/zero rõ ràng; không thay bằng 0 nếu điều đó khiến người xem hiểu rằng instance khỏe.

### p95 theo instance

~~~promql
histogram_quantile(
  0.95,
  sum by (instance, le) (
    rate(
      http_server_request_duration_seconds_bucket{
        environment=~"${environment:regex}",
        cluster=~"${cluster:regex}",
        service_name=~"${service:regex}"
      }[5m]
    )
  )
)
~~~

### Bảng xếp hạng instance

| instance | rps | error_ratio | p95 | restart_count |
|---|---:|---:|---:|---:|
| checkout-7d9f | 42 | 8.1% | 1.42s | 2 |
| checkout-8ab2 | 39 | 0.2% | 0.38s | 0 |
| checkout-6c31 | 44 | 0.1% | 0.35s | 0 |

Restart count có thể đến từ Kubernetes metrics hoặc nguồn tương thích; không giả định Prometheus có metric đó nếu chưa xác minh. Sắp xếp theo error ratio hoặc p95 giúp người trực ca tìm instance bất thường trước.

## 7. Drill-down từ Instance sang Operation

Instance detail nhận environment, cluster, service và instance. Operation có thể là route, method+route hoặc RPC method.

### Request rate theo route và method

~~~promql
sum by (http_route, method) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      cluster=~"${cluster:regex}",
      service_name=~"${service:regex}",
      instance=~"${instance:regex}"
    }[5m]
  )
)
~~~

Metric phải có label route/operation và method. Nếu instance dimension trong metric là pod hoặc host, đổi selector theo label thật. Không group theo raw URL.

### Error ratio theo operation

~~~promql
100 *
sum by (http_route, method) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      cluster=~"${cluster:regex}",
      service_name=~"${service:regex}",
      instance=~"${instance:regex}",
      status_code=~"5.."
    }[5m]
  )
)
/
sum by (http_route, method) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      cluster=~"${cluster:regex}",
      service_name=~"${service:regex}",
      instance=~"${instance:regex}"
    }[5m]
  )
)
~~~

Query trên đo error ratio theo route và method của instance đã chọn. Nếu route label không có ở instance-level metric, hãy bỏ instance selector hoặc dùng một query/nguồn có dimensions tương ứng; không giả định mọi label đều có mặt.

### p95 theo operation

~~~promql
histogram_quantile(
  0.95,
  sum by (http_route, method, le) (
    rate(
      http_server_request_duration_seconds_bucket{
        environment=~"${environment:regex}",
        cluster=~"${cluster:regex}",
        service_name=~"${service:regex}",
        instance=~"${instance:regex}"
      }[5m]
    )
  )
)
~~~

### Operation không nhất thiết là HTTP route

| Loại ứng dụng | Dimension operation phù hợp |
|---|---|
| HTTP API | Normalized route + method |
| gRPC | service/method hoặc rpc.method |
| Message consumer | messaging destination + operation |
| Database | db.system + db.operation hoặc normalized statement |
| Background worker | job type / task name |

Không đưa SQL statement đầy đủ, user ID, order ID hay payload vào label. Các giá trị đó có thể chứa dữ liệu nhạy cảm và tạo cardinality rất cao.

## 8. Tạo Data links từ Table theo đúng hàng

Một Table ở Service overview có field service_name. Data link cần dùng giá trị từ **hàng đang click**, không hard-code service.

Ví dụ URL:

~~~text
/d/SERVICE-DETAILS/service-detail?var-environment=${__data.fields["environment"]}&var-cluster=${__data.fields["cluster"]}&var-service=${__data.fields["service_name"]}&${__url_time_range}
~~~

Các UID chỉ là ví dụ. Lấy UID dashboard thật khi cấu hình.

### Cấu hình

1. Mở panel Table → Edit.
2. Mở Field → Data links and actions.
3. Chọn Add link.
4. Đặt title như **Investigate service**.
5. Dùng URL template lấy environment, cluster, service_name từ Data frame.
6. Giữ time range bằng built-in phù hợp.
7. Chọn Open in new tab nếu người dùng cần giữ overview.
8. Save dashboard, click ít nhất hai hàng khác nhau và xác nhận URL thay đổi theo hàng.

### Xác minh tên field

Tên cột hiển thị có thể đã bị đổi qua transformations. Mở Inspect → Data để xem field names thực tế. Nếu field kỹ thuật là service nhưng header hiển thị “Service name”, tham chiếu phải dùng tên thực mà Data link context cung cấp.

Nếu Table chỉ chứa service_name mà không có environment/cluster, không thể lấy hai giá trị đó từ hàng. Có thể giữ current variables hoặc bổ sung fields vào query/table.

## 9. Data link từ Time series theo labels

Time series thường có mỗi service/instance là một series. Khi click series, dùng field labels:

~~~text
/d/INSTANCE-DETAILS/instance-detail?var-environment=${__field.labels.environment}&var-cluster=${__field.labels.cluster}&var-service=${__field.labels.service_name}&var-instance=${__field.labels.instance}&${__url_time_range}
~~~

Data link có thể được đặt trong panel hoặc field config. Kiểm tra context có label tương ứng; nếu query đã aggregate và bỏ label, link không thể khôi phục nó.

### Giữ labels trong PromQL

Ví dụ:

~~~promql
sum by (service_name, instance) (
  rate(http_requests_total{environment="staging"}[5m])
)
~~~

Nếu dùng:

~~~promql
sum(rate(http_requests_total{environment="staging"}[5m]))
~~~

thì kết quả chỉ còn tổng, không còn service/instance labels để Data link truyền sang trang đích.

## 10. Tạo đường từ operation tới Logs

Dashboard Instance detail có thể chứa Logs panel hoặc link tới dashboard Loki chuyên biệt. Query LogQL cần dùng labels thực tế:

~~~logql
{environment=~"${environment:regex}", service_name=~"${service:regex}", instance=~"${instance:regex}"}
  |= "error"
~~~

Nếu Loki dùng label pod thay instance:

~~~logql
{environment=~"${environment:regex}", service_name=~"${service:regex}", pod=~"${instance:regex}"}
  |= "error"
~~~

Nếu operation chỉ có trong JSON body, parse field:

~~~logql
{environment=~"${environment:regex}", service_name=~"${service:regex}", pod=~"${instance:regex}"}
  | json
  | __error__ = ""
  | http_route = "/orders/{order_id}"
  |= "error"
~~~

Tên JSON key, label và pipeline cần khớp schema thực tế. Nếu operation là stream label thì selector có thể dùng trực tiếp; không parse JSON không cần thiết.

### Tạo Data link cho operation row

Nếu operation table có field http_route và method:

~~~text
/d/OPERATION-DETAILS/operation-detail?var-service=${__data.fields["service_name"]}&var-instance=${__data.fields["instance"]}&var-operation=${__data.fields["http_route"]}&var-method=${__data.fields["method"]}&${__url_time_range}
~~~

Destination có thể dùng các biến để lọc Loki/Prometheus/Tempo. Nếu tên field hoặc variable khác nhau, mapping phải được khai báo tường minh.

## 11. Từ Operation tới Trace

Metrics có thể chỉ ra route chậm; logs có thể có trace ID; Tempo giúp xem span tree và dependency.

### Tìm traces theo service và operation

Ví dụ TraceQL:

~~~traceql
{ resource.service.name = "checkout" && span.http.route = "/orders/{order_id}" }
~~~

Attribute path cần đối chiếu với spans thật trong Tempo. Tên route có thể nằm trong span attributes hoặc span name tùy instrumentation/version. Không giả định mọi trace đều có route attribute.

### Lọc theo instance

Nếu spans có resource attribute của pod:

~~~traceql
{ resource.service.name = "checkout" && resource.k8s.pod.name = "checkout-7d9f" }
~~~

Đây là ví dụ theo OpenTelemetry Kubernetes resource attributes. Nếu ứng dụng chạy trên VM, dùng attribute instance/host thực tế.

### Từ log line mở trace

Nếu log có trace ID, cấu hình Loki Derived fields trỏ tới Tempo datasource. Nếu log không có trace ID, không tạo link bằng cách suy đoán từ service/instance. Có thể dùng TraceQL search theo service/operation/time để tìm các traces còn được lưu, nhưng kết quả đó không chứng minh trace của log cụ thể.

### Từ metrics exemplar mở trace

Nếu metric có exemplar và Prometheus datasource đã cấu hình link tới Tempo, click exemplar để xem trace mẫu. Exemplar là tham chiếu; sampling và retention có thể khiến trace không còn tồn tại.

## 12. Giữ ngữ cảnh khi drill-down

Các dashboard cần cùng ý nghĩa variable names hoặc có mapping tường minh:

| Source | Destination | Query parameter |
|---|---|---|
| environment | environment | var-environment |
| cluster | cluster | var-cluster |
| service | service | var-service |
| instance | instance | var-instance |
| operation | operation | var-operation |
| method | method | var-method |

### Mẫu URL giữ state

~~~text
/d/SERVICE-DETAILS/service-detail?var-environment=staging&var-cluster=stg-a&var-service=checkout&from=now-1h&to=now
~~~

Trong Data links/Panel links có thể dùng:

~~~text
${__all_variables}&${__url_time_range}
~~~

Chỉ dùng cách này khi destination có cùng variable names và cùng ý nghĩa. Nếu click một hàng cần ghi đè service hiện tại, hãy truyền tường minh các biến cha và giá trị service từ hàng; tránh thêm current service cũ gây nhiều tham số cùng tên.

### Relative và absolute time

- Relative time như now-1h to now phù hợp giám sát live; cửa sổ dịch chuyển theo thời điểm mở link.
- Absolute time phù hợp incident đã kết thúc và cần tái hiện chính xác.
- Cùng from/to không bảo đảm Prometheus, Loki và Tempo có dữ liệu cùng độ đầy đủ; cần kiểm tra ingest delay, sampling và retention.

## 13. Query variable cho instance và operation

Query variable có thể lấy danh sách values từ datasource. Ví dụ Prometheus label values query:

~~~text
label_values(http_requests_total{environment="$environment", service_name="$service"}, instance)
~~~

Cú pháp variable query cụ thể thay đổi theo phiên bản Grafana và datasource editor. Nếu query editor hiện dùng query type khác, chọn chức năng lấy label values tương đương và kiểm tra kết quả.

### Danh sách operation

~~~text
label_values(http_requests_total{environment="$environment", service_name="$service"}, http_route)
~~~

Không phải metric nào cũng có label http_route. Nếu operation chỉ có trong spans/log body, có thể:

- Dùng custom variable có danh sách operation được quản lý.
- Dùng query variable từ datasource có hỗ trợ field phù hợp.
- Dùng Table Data link từ operation row thay vì dropdown toàn bộ operation.

### Refresh và dependency

Đặt refresh variables phụ thuộc khi dashboard load hoặc khi variable cha thay đổi, tùy nhu cầu. Nếu instance list chỉ refresh khi dashboard load nhưng service đổi sau đó, dropdown có thể chứa instances của service cũ.

Kiểm tra thứ tự:

1. environment
2. cluster
3. service
4. instance
5. operation

Sau mỗi lần đổi biến cha, xác nhận giá trị con còn hợp lệ. Không âm thầm thay một instance không tồn tại bằng All.

## 14. Thiết kế panel theo nhiệm vụ điều tra

| Panel | Visualization | Câu hỏi |
|---|---|---|
| Service RPS | Time series | Traffic thay đổi khi nào? |
| Error ratio | Time series / Stat | Tỷ lệ lỗi có vượt ngưỡng? |
| p95/p99 latency | Time series | Độ trễ tăng ở đâu? |
| Instance ranking | Table | Instance nào bất thường? |
| Pod readiness/restarts | State timeline / Table | Instance có restart hoặc mất readiness? |
| Operation ranking | Table / Bar chart | Route/method nào tạo lỗi hoặc latency? |
| Logs | Logs | Nội dung lỗi và context là gì? |
| Traces | Trace view / links | Span/dependency nào chậm? |

### Sắp xếp dashboard

1. Đặt variables và time picker ở đầu.
2. Đặt Service/Instance summary ngay bên dưới.
3. Đặt bảng drill-down trước các panel chi tiết.
4. Đặt Logs/Trace links ở gần bảng operation để giảm thao tác.
5. Dùng panel description để giải thích đơn vị, query scope và ý nghĩa All.

### Đơn vị và thresholds

- RPS: requests/second.
- Error ratio: percent (0–100) nếu query nhân 100; percent unit cần đúng scale.
- Latency: seconds hoặc milliseconds, không trộn hai đơn vị.
- Restart count: count trong khoảng hoặc counter tùy metric; phân biệt tổng counter với số restart trong time range.
- CPU: cores hoặc percent theo metric thực tế.
- Memory: bytes hoặc MiB/GiB theo unit.

Không đặt threshold màu đỏ tùy ý. Dùng SLO/alert threshold hoặc tiêu chuẩn vận hành đã thống nhất.

## 15. Kiểm tra query và kết quả sau mỗi lần drill-down

Một link mở đúng dashboard chưa đủ. Người học cần kiểm tra:

1. Dashboard UID đích đúng.
2. URL có đủ variable parameters và time range.
3. Dropdown nhận đúng values.
4. Query inspector cho thấy PromQL/LogQL/TraceQL đã nội suy đúng.
5. Labels ở kết quả giữ dimensions cần drill-down.
6. Time range và timezone đúng.
7. No data được phân biệt với zero hoặc lỗi query.

### Ví dụ đối chiếu

Nguồn chọn:

~~~text
environment=staging
cluster=stg-a
service=checkout
instance=checkout-7d9f
operation=/orders/{order_id}
~~~

Destination query mong đợi phải chứa các matcher tương ứng. Nếu Query inspector hiển thị service=payment hoặc cluster=prod-east, link/variable mapping sai dù dashboard đã mở thành công.

### Dùng Inspect

- **Inspect → Data:** xem field names và values Data link có thể tham chiếu.
- **Inspect → Query:** xem query được gửi tới datasource.
- **Inspect → Stats:** xem thời gian và thống kê thực thi nếu datasource trả về.
- **Explore:** chạy query nhỏ để xác minh label và timestamp độc lập với panel transformations.

## 16. Instance, pod và operation: các lỗi mô hình thường gặp

| Nhầm lẫn | Hậu quả | Cách sửa |
|---|---|---|
| Coi pod name là service name | Query gộp/lọc sai tầng | Giữ service và pod thành dimensions riêng |
| Dùng instance label khác giữa metrics và logs | Logs panel không tìm đúng instance | Mapping instance → pod/host label thật |
| Group theo raw URL | Cardinality tăng mạnh | Dùng normalized route |
| Group theo request ID | Series explosion | Chỉ dùng ID để drill-down trong log/trace |
| Gộp nhiều cluster mà không hiển thị cluster | Không biết instance thuộc đâu | Giữ cluster trong table/link |
| Dùng average của p95 | Percentile tổng sai | Aggregate histogram buckets trước histogram_quantile |
| Trung bình error ratio từng instance | Instance ít traffic có trọng số ngang instance lớn | Tính ratio từ tổng lỗi/tổng requests |
| Query đã sum mất labels | Data link không lấy được service/instance | Giữ labels cần truyền trong group by |
| Coi operation là span name ở mọi hệ | Không tìm được HTTP route | Kiểm tra route/method/RPC attributes thực |

## 17. Cardinality và hiệu năng của đường điều tra

Mỗi chiều group thêm có thể tăng số series và chi phí query. Dashboard nên chỉ dùng các dimensions có ích ở từng tầng:

| Dimension | Overview | Service detail | Instance detail |
|---|---|---|---|
| environment | Có | Có | Có |
| cluster | Có thể | Có | Có |
| service | Có | Filter/label | Filter |
| instance/pod | Không group mặc định | Có | Filter |
| operation/route | Không group mặc định | Bảng top-N | Có |
| request_id/trace_id | Không | Không group | Drill-down đơn lẻ |

### Top-N cho dashboard lớn

Có thể dùng topk để chỉ hiển thị những instance/operation có traffic hoặc error lớn:

~~~promql
topk(
  10,
  sum by (instance) (
    rate(
      http_requests_total{
        environment=~"${environment:regex}",
        service_name=~"${service:regex}"
      }[5m]
    )
  )
)
~~~

Top-N giúp dashboard gọn hơn nhưng không chứng minh các series ngoài top-N không có lỗi. Nếu ưu tiên error ratio, xây query ranking theo error count/ratio phù hợp, không dùng top request rate thay cho top errors.

### Query range và refresh

- Dùng `$__rate_interval` cho rate query nếu datasource/query phù hợp.
- Chọn refresh vừa đủ; không refresh nhiều dashboard/panel nặng quá thường xuyên.
- Giới hạn time range khi drill-down sâu.
- Ưu tiên aggregation ở datasource thay vì tải hàng triệu raw rows về browser.
- Theo dõi Query inspector và backend query metrics nếu có.

## 18. Phân quyền và an toàn dữ liệu

Dashboard drill-down không được trở thành đường vòng vượt quyền. Link chỉ truyền state; quyền thực tế vẫn do Grafana RBAC, datasource permissions và backend tenant/access controls quyết định.

- Không đưa API key, bearer token, password hoặc secret vào URL variables.
- Không dùng hidden variables như cơ chế bảo mật.
- Không đưa email, user ID, order ID hoặc dữ liệu nhạy cảm thành label cardinality cao.
- Giới hạn dashboard/folder access theo team và môi trường.
- Nếu viewer không được phép đọc Loki/Tempo, link cần thể hiện permission error rõ ràng.
- Redact identifiers nhạy cảm trong ảnh chụp và incident report.
- Dùng normalized route để tránh lộ path chứa dữ liệu cá nhân.

## 19. Troubleshooting: drill-down sai tầng hoặc sai dữ liệu

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Service link mở dashboard nhưng về All | Thiếu var-service hoặc sai variable Name | Kiểm tra URL và variable Name |
| Instance detail hiển thị nhiều service | Query đích không filter service | Kiểm tra PromQL matcher và variable interpolation |
| Instance list thuộc service cũ | Variable phụ thuộc không refresh | Cấu hình refresh khi variable cha đổi |
| Click row nào cũng mở cùng service | URL hard-code value | Dùng Data link field context |
| Data link không lấy instance | Query đã aggregate mất label | Giữ instance trong group by |
| Logs không tìm thấy instance | Metrics instance label khác Loki pod label | Mapping instance → pod/host |
| Operation list rất dài | Dùng raw URL/ID làm dimension | Dùng normalized route hoặc top-N |
| p95 theo service thấp bất thường | Aggregate percentile sai | Sum histogram buckets trước quantile |
| Error ratio instance không khớp service | Trung bình ratio thay vì weighted ratio | Tính tổng lỗi / tổng requests |
| TraceQL không có operation | Attribute key khác hoặc spans thiếu route | Inspect span attributes/semantic conventions |
| Logs có trace ID nhưng Tempo không có trace | Sampling, retention hoặc ingest issue | Exact trace lookup và kiểm tra pipeline |
| Dashboard đích đúng scope nhưng No data | Sai labels/time range hoặc datasource | Query inspector, Explore và retention |
| No data bị đổi thành zero | Null handling/transform sai | Phân biệt zero, null, no series |
| Một cluster bị trộn vào cluster khác | Thiếu cluster selector/label | Giữ cluster trong variables/query |
| Dashboard chậm khi mở instance detail | Query quá rộng/cardinality cao | Giới hạn time range, dimensions, top-N |
| Viewer không mở được Logs/Trace | Thiếu quyền datasource | Kiểm tra RBAC/tenant |
| Link mất sau provisioning | Thay đổi chỉ lưu trong UI | Cập nhật dashboard JSON/provisioning source |

### Thứ tự gỡ lỗi

1. Kiểm tra URL và target dashboard UID.
2. Kiểm tra variables và dependency.
3. Kiểm tra query đã nội suy.
4. Kiểm tra labels/group by còn dimension cần thiết.
5. Chạy query trong Explore để tách lỗi query khỏi panel transformations.
6. Kiểm tra time range, tenant, retention và datasource permissions.
7. Kiểm tra mapping giữa metrics, logs và trace attributes.
8. Điều chỉnh cardinality/refresh sau khi xác định đúng nguyên nhân.

## 20. Ma trận nghiệm thu đường điều tra

| ID | Bước | Thao tác | Kết quả mong đợi |
|---|---|---|---|
| A01 | Overview → Service | Click checkout trong Table | Service detail nhận đúng environment/cluster/service |
| A02 | Service → Instance | Click checkout-7d9f | Instance detail nhận đúng instance |
| A03 | Instance → Operation | Click /orders/{order_id} | Operation filter nhận đúng route/method |
| A04 | Preserve time | Dùng absolute range | Các dashboard giữ cùng from/to |
| A05 | Relative time | Dùng now-1h to now | Destination tính relative range tại lúc mở |
| A06 | Table field | Đổi thứ tự/rename cột | Data link vẫn dùng field đúng |
| A07 | Time series labels | Click series instance | URL lấy đúng field labels |
| A08 | Variable dependency | Đổi cluster | Service/instance options refresh hợp lệ |
| A09 | Multi-value | Chọn hai services | URL/query giữ đúng nhiều giá trị |
| A10 | All | Chọn All trong cluster | Query không vượt environment/cluster scope |
| A11 | Metrics → Logs | Mở Logs theo instance | Loki selector dùng đúng label mapping |
| A12 | Operation → Trace | Search theo route/service | Tempo query dùng đúng attributes |
| A13 | Missing trace | Trace bị sample/expired | Metrics/logs fallback vẫn rõ giới hạn |
| A14 | No data | Chọn instance không có dữ liệu | UI không nhầm No data với zero |
| A15 | Permissions | Dùng Viewer role | Không bypass datasource access |
| A16 | Cardinality | Dataset có nhiều routes | Dashboard dùng normalized route/top-N |
| A17 | Query performance | Mở time range dài | Query stats và latency được kiểm tra |
| A18 | Provisioning | Reload/deploy dashboard | Links/variables còn nguyên |

### Tiêu chí PASS

- Service overview xác định được service bất thường.
- Service detail chỉ hiển thị đúng service/environment/cluster.
- Instance link truyền đúng instance/pod.
- Operation link truyền đúng normalized route/method.
- Time range được giữ và hiển thị chính xác.
- PromQL/LogQL/TraceQL có selector phù hợp và labels tồn tại.
- Logs/Traces mở được khi dữ liệu còn và quyền cho phép.
- Khi trace không có, dashboard giải thích fallback thay vì giả vờ có trace.
- Không dùng high-cardinality IDs làm dimensions tổng quan.

## 21. Bài thực hành: xây dựng dashboard từ service tới operation

**Bối cảnh lab:** Có Prometheus, Loki, Tempo và ứng dụng mẫu gồm checkout, payment, inventory. Một service có nhiều instances; mỗi service có nhiều HTTP routes. Dataset phải có metrics theo service/instance/route, logs có environment/service/pod và trace attributes đủ để tìm service/operation.

### Pha A — Khảo sát schema

1. Ghi Grafana version và datasource UIDs.
2. Dùng Prometheus Explore tìm metric request counter và histogram.
3. Ghi labels thật: environment, cluster, service, instance, status, route, method.
4. Dùng Loki Explore xem labels và JSON fields.
5. Dùng Tempo trace details xem resource attributes và span attributes.
6. Tạo bảng mapping ba nguồn; ghi rõ label nào không có hoặc có tên khác.

### Pha B — Application overview

7. Tạo dashboard overview với environment và cluster variables.
8. Tạo RPS, 5xx ratio và p95 theo service.
9. Tạo Table có service, RPS, error ratio, p95.
10. Tạo Data link từ service row sang Service detail; truyền environment, cluster, service và current time range.
11. Thử ít nhất hai service và xác nhận query đích.

### Pha C — Service detail

12. Tạo dashboard variables environment, cluster, service.
13. Tạo RPS/error ratio/p95 theo instance.
14. Tạo Table xếp hạng instances.
15. Tạo Data link từ instance row sang Instance detail.
16. Xác nhận link giữ time range và không mất service/cluster.

### Pha D — Instance và operation

17. Tạo variables instance và operation phụ thuộc service.
18. Tạo bảng RPS/error ratio/p95 theo normalized route và method.
19. Tạo Data link từ operation row để lọc đúng route/method.
20. Xác minh query không group theo raw URL hoặc request ID.

### Pha E — Liên kết logs/traces

21. Tạo Logs panel theo service/instance và operation nếu schema hỗ trợ.
22. Cấu hình trace ID derived field hoặc exemplar link nếu lab có trace IDs.
23. Tạo TraceQL search theo service/operation.
24. Thử một trace ID không có trong Tempo; ghi phân loại sampling/retention/unknown theo bằng chứng.
25. Kiểm tra cùng time range trên metrics, logs và traces.

### Pha F — Nghiệm thu

26. Chạy ma trận A01–A18.
27. Dùng Inspect → Data/Query/Stats kiểm tra field, query và thời gian.
28. Thử Viewer role và xác nhận permissions.
29. Save/reload hoặc provision dashboard theo workflow lab.
30. Ghi URL đã redacted, source/target values, query và kết quả PASS/FAIL.

### Bằng chứng cần nộp

| Bằng chứng | Tiêu chí |
|---|---|
| Schema mapping | Có service/instance/operation mapping giữa metrics/logs/traces |
| Overview | Có traffic, error ratio, latency theo service |
| Service detail | Có phân rã theo instance |
| Instance detail | Có operation/route breakdown |
| Variables | Có dependency và refresh phù hợp |
| Data links | Lấy đúng field/label của row/series |
| Time range | Giữ relative/absolute theo yêu cầu |
| Query validation | Inspector cho thấy selector đúng |
| Correlation | Logs/trace link có cấu hình và kiểm thử |
| Cardinality | Dùng normalized route, không group ID động |
| Permissions | Viewer access được kiểm tra |
| Reproducibility | Có ma trận test và URL redacted |

## 22. Mẫu ghi nhận khi bàn giao dashboard

~~~text
Dashboard overview UID: [UID]
Dashboard service detail UID: [UID]
Dashboard instance detail UID: [UID]
Grafana version: [version]
Datasource UIDs: [Prometheus, Loki, Tempo]
Variable names: [environment, cluster, service, instance, operation]
Label mapping: [metrics / logs / traces]
Time range policy: [relative / absolute]
Service drill-down: [PASS/FAIL]
Instance drill-down: [PASS/FAIL]
Operation drill-down: [PASS/FAIL]
Logs link: [PASS/FAIL/NOT AVAILABLE]
Trace link/search: [PASS/FAIL/NOT AVAILABLE]
No data behavior: [expected / unexpected]
Cardinality review: [PASS/FAIL]
Viewer permissions: [PASS/FAIL]
Provisioning/reload: [PASS/FAIL]
Open issues: [details]
Evidence URL (redacted): [URL]
~~~

## 23. Câu hỏi tự đánh giá

1. Vì sao đường điều tra nên bắt đầu ở service trước instance và operation?
2. Ba dashboard overview/service detail/instance detail có trách nhiệm khác nhau thế nào?
3. Phân biệt service, instance, pod và operation.
4. Vì sao phải chuẩn hóa route trước khi group metrics?
5. Variable Name khác Label hiển thị ở điểm nào?
6. Vì sao environment và cluster cần được giữ khi drill-down?
7. Làm thế nào để variable instance phụ thuộc service?
8. Vì sao error ratio nên tính từ tổng lỗi chia tổng requests thay vì average các ratio?
9. Vì sao phải aggregate histogram buckets trước histogram_quantile?
10. Data link của Table lấy service từ field nào?
11. Data link của Time series lấy instance từ đâu?
12. Điều gì xảy ra nếu PromQL sum mất labels trước khi tạo Data link?
13. Khi nào dùng normalized route và khi nào dùng RPC method?
14. Vì sao raw URL/request ID không phù hợp làm metric labels?
15. Làm sao map metrics instance label sang Loki pod label?
16. Khi nào dùng TraceQL search theo service/operation?
17. Vì sao trace ID trong log không bảo đảm trace còn trong Tempo?
18. Làm sao giữ time range qua dashboard link?
19. Phân biệt No data, zero và query error.
20. Vì sao Dashboard link không thay thế RBAC?
21. Khi nào dùng topk và giới hạn của nó?
22. Vì sao phải kiểm tra Query inspector sau khi click link?
23. Làm sao kiểm tra operation field còn tồn tại sau transformations?
24. Bằng chứng nào cần có trước khi kết luận một instance là nguyên nhân lỗi?

## 24. Checklist trước khi công bố application dashboard

1. **Service overview:** có traffic, errors, latency theo service.
2. **Instance detail:** có phân rã theo instance/pod và giữ service scope.
3. **Operation detail:** dùng normalized route/RPC/job operation.
4. **Schema mapping:** environment, cluster, service, instance, operation nhất quán hoặc có mapping rõ.
5. **Variables:** Name chính xác, dependencies và refresh behavior hợp lý.
6. **Time range:** giữ relative/absolute đúng mục đích điều tra.
7. **Data links:** Table lấy field từ row; Time series lấy labels từ series.
8. **Queries:** query đích thật sự tham chiếu variables và giữ dimensions cần thiết.
9. **Error ratio:** tính theo tổng lỗi/tổng request, tránh average không trọng số.
10. **Latency:** dùng histogram aggregation đúng, đơn vị đúng.
11. **Logs:** selector khớp labels thật; operation filter dùng schema đúng.
12. **Traces:** service/operation attributes đúng; trace ID chỉ dùng khi có giá trị thật.
13. **No data:** phân biệt zero, null, missing telemetry và permission/query errors.
14. **Cardinality:** không group raw URL, user ID, request ID hoặc trace ID.
15. **Performance:** giới hạn time range, dimensions, refresh và top-N hợp lý.
16. **Permissions:** viewer chỉ đọc được datasource/dashboard được cấp quyền.
17. **Security:** không để secrets/PII trong URLs, labels, screenshots.
18. **Provisioning:** thay đổi dashboard links/variables được lưu trong nguồn quản lý.
19. **Test:** chạy ma trận service → instance → operation và kiểm tra Query inspector.
20. **Handover:** ghi UID, datasource, variables, label mapping, URLs redacted và open issues.

**Ghi nhớ:** Một application dashboard hữu ích phải dẫn người vận hành từ **dịch vụ bất thường** tới **instance cụ thể**, rồi tới **operation/route gây vấn đề** mà không làm mất environment, cluster hoặc time range. Dùng metrics để định vị, logs để đọc sự kiện và traces để xem đường đi của request; giữ dimensions cần thiết trong query, dùng Data links lấy đúng field/labels, và xác minh query tại điểm đến. Khi dữ liệu không đủ hoặc trace không tồn tại, hiển thị giới hạn rõ ràng thay vì tạo cảm giác rằng đường điều tra đã hoàn tất.

### Tài liệu tham khảo chính thức

- [Grafana — Dashboard links](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/manage-dashboard-links/).
- [Grafana — Dashboard URL variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard-url-variables/).
- [Grafana — Configure data links and actions](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/).
- [Grafana — Template variables and variable syntax](https://grafana.com/docs/grafana/latest/dashboards/variables/variable-syntax/).
- [Prometheus — Querying basics and aggregation operators](https://prometheus.io/docs/prometheus/latest/querying/basics/).
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/).
- [Grafana Loki — Log queries and LogQL](https://grafana.com/docs/loki/latest/query/log_queries/).
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/).
- [OpenTelemetry — Semantic conventions](https://opentelemetry.io/docs/specs/semconv/).
- [Grafana — Provision dashboards](https://grafana.com/docs/grafana/latest/administration/provisioning/).
