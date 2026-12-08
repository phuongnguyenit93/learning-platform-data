# Tận dụng biến để giảm các dashboard chỉ khác dịch vụ hoặc môi trường

## Mục tiêu học tập

Sau bài học, người học có thể:

- Nhận diện những dashboard trùng lặp vì chỉ khác `service`, `environment`, `cluster`, `namespace` hoặc `instance`; phân biệt chúng với dashboard thực sự khác mục đích, SLI hoặc quyền truy cập.
- Giải thích cách Grafana **dashboard variables** đưa các giá trị thay đổi ra khỏi PromQL, LogQL, TraceQL, tiêu đề panel và data links để tái sử dụng cùng một thiết kế.
- Lựa chọn các kiểu biến Query, Custom, Constant, Text box, Data source, Interval và Ad hoc filters khi phù hợp; hiểu chi phí truy vấn của biến động.
- Thiết lập biến phụ thuộc theo environment → cluster → namespace → service → instance, có lựa chọn mặc định, refresh policy và cơ chế xử lý No data hợp lý.
- Sử dụng chính xác single-value, Multi-value, Include All, regex interpolation và `$__rate_interval` trong Grafana; biết khi nào dùng `=`, `=~`.
- Viết các panel PromQL tổng quan HTTP RED và Loki LogQL nhận cùng biến, không nhầm log entries với requests hay trung bình p95 không hợp lệ.
- Thiết kế liên kết giữ service, environment, time range; cân nhắc data source variables, query backend, URLs và Grafana provisioning.
- Kiểm soát hiệu năng, label cardinality, số lượng repeated panels và phạm vi query khi nhiều giá trị được chọn.
- Phân biệt lọc giao diện và kiểm soát truy cập: một variable không thể thay thế RBAC, tenant isolation hoặc data source permissions.
- Hợp nhất các dashboard cũ bằng kiểm kê, đối chiếu số liệu, thử nhiều môi trường, cập nhật runbooks và rollout có thể hoàn tác.

## 1. Bài toán: mỗi dịch vụ một bản sao

Giả sử nhóm SRE vận hành **12 microservices trong 3 môi trường**: development, staging và production. Họ có một dashboard “Service Overview” gồm request rate, error rate, p95 latency, CPU, memory và log lỗi. Nếu sao chép nó cho từng cặp service/environment, nhóm phải bảo trì **36 dashboards** gần như giống nhau.

Một lần sửa phép tính error rate phải được áp dụng ở 36 nơi. Một số bản sao có thể dùng histogram cũ, một số giữ links Loki sai môi trường, một số còn tên panel của service đã được đổi. Càng nhiều bản sao, việc review và chứng minh dữ liệu nhất quán càng khó.

**Ý tưởng cốt lõi:** phần lớn panel và ý nghĩa phép đo được giữ nguyên; chỉ các selectors cần thay đổi. Thay 36 URL cố định bằng **một dashboard dùng chung theo một họ ứng dụng**, nơi người xem lựa chọn environment, service và instance.

~~~mermaid
flowchart LR
    A["12 services × 3 environments"] --> B["36 dashboard copies"]
    B --> C["Kiểm kê query, units, links, quyền"]
    C --> D["Chọn canonical template"]
    D --> E["Environment / Service / Instance variables"]
    E --> F["Một dashboard theo họ workload"]
    F --> G["Checkout / production"]
    F --> H["Payment / staging"]
    F --> I["Inventory / production"]
~~~

### 1.1. Không đặt mục tiêu gom mọi hệ thống thành một dashboard

REST API, Kafka consumer, JVM runtime và PostgreSQL có **các tín hiệu đặc trưng khác nhau**. Không có lợi ích nếu ép chúng vào một dashboard có hàng chục panel No data. Nên dùng một **dashboard template cho mỗi loại workload**, sau đó tham số hóa các instance, service hoặc environment cùng loại.

### 1.2. Tái sử dụng nghĩa là giảm điểm phải bảo trì

Ngay cả khi production và staging phải dùng Grafana instances khác nhau vì quyền, nhóm vẫn có thể tái sử dụng cùng **JSON dashboard definition** thông qua provisioning. Không nhất thiết mọi môi trường phải có chung một URL.

## 2. Phân biệt phần bất biến và phần biến thiên

Trước khi tạo variables, so hai dashboard dự định hợp nhất.

| Thuộc tính | Thường bất biến | Thường có thể biến hóa |
| --- | --- | --- |
| Câu hỏi vận hành | “Error rate có tăng?” | Service đang xem |
| Panel type | Time series, Table, Stat | Instance/route |
| Query logic | Tử số 5xx / tổng requests | Filter labels |
| Units | requests/s, %, seconds, bytes | Giá trị cụ thể |
| Thang đo và SLO | Ý nghĩa phép đo, threshold nếu cùng SLO | SLO nếu từng service có mục tiêu riêng |
| Data source loại | Prometheus, Loki, Tempo | Data source UID khi backend tương thích |
| Layout | Nhóm RED, USE, logs/traces | Tên service ở title |
| Links | Điều hướng tới logs/traces | Service/environment/time range |
| Permissions | Quyền xem và query backend | Không được giả lập bằng variable |

Ví dụ query ban đầu của hai dashboard:

~~~promql
sum(rate(http_requests_total{service="checkout",environment="production"}[5m]))
~~~

~~~promql
sum(rate(http_requests_total{service="payment",environment="staging"}[5m]))
~~~

Nếu metric và labels có cùng semantics, cả hai có thể thay bằng:

~~~promql
sum by (service) (
  rate(http_requests_total{
    service=~"${service:regex}",
    environment=~"${environment:regex}"
  }[$__rate_interval])
)
~~~

Đây là metric schema giả định. Việc thay literal không sửa được trường hợp checkout dùng `http_requests_total` nhưng payment dùng một counter có định nghĩa hoàn toàn khác.

## 3. Khái niệm variable trong Grafana

**Dashboard variable** là giá trị hoặc danh sách giá trị được chọn từ giao diện hay lấy từ data source. Cùng biến có thể xuất hiện trong:

- Query selectors (Prometheus, Loki, Tempo).
- Tên panel, mô tả, legend khi visualization hỗ trợ.
- Dashboard links và data links.
- Query hoặc data source selection.
- Repeated rows/panels.

Ví dụ thanh lọc:

~~~text
Environment: production
Cluster:     prod-ap-southeast
Namespace:   commerce
Service:     checkout
Instance:    All
Time range:  Last 1 hour
~~~

Đổi service thành payment thì mọi panel **đã tham số hóa đúng** truy vấn payment; không cần sao chép layout.

### 3.1. Variable là cơ chế nội suy, không phải phép biến đổi dữ liệu

Variable không tự chuyển đổi metric, không sửa data source permissions và không xác minh một service có cùng SLI với service khác. Vẫn phải dùng truy vấn đúng và xác nhận labels tồn tại.

### 3.2. Đặt tên nhất quán

Ưu tiên tên dễ dự đoán: `environment`, `cluster`, `namespace`, `service`, `instance`, `route`, `ds_prom`. Đừng cùng một khái niệm mà dashboard A dùng `app`, dashboard B dùng `svc` khi không có lý do chính đáng.

## 4. Các loại variable nên chọn

| Loại | Nguồn giá trị | Ví dụ |
| --- | --- | --- |
| **Query** | Từ data source | Service/instance đang có metric |
| **Custom** | Danh sách khai báo | development, staging, production |
| **Constant** | Một giá trị cố định | Nhãn hệ thống chung hoặc một namespace cố định |
| **Text box** | Người dùng nhập | Một chuỗi lọc tự do, khi cần |
| **Data source** | Các kết nối tương thích theo plugin type | Prometheus production/staging |
| **Interval** | Danh sách khoảng thời gian | 1m, 5m, 15m |
| **Ad hoc filters** | Điều kiện lọc theo labels nếu plugin hỗ trợ | Thêm filter team, region |

Một số kiểu chỉ có trên các Grafana versions/plugins phù hợp. Chọn theo **ý nghĩa và chính sách truy cập**, không chỉ vì giao diện có tùy chọn đó.

### 4.1. Query variable

Phù hợp khi danh sách services/pods biến động theo deployment. Grafana có thể query label values từ Prometheus để điền dropdown. Chi phí: metadata query cần chạy và có thể trả quá nhiều giá trị nếu không được giới hạn.

### 4.2. Custom variable

Phù hợp cho tập nhỏ, có quản trị và ít thay đổi. Ví dụ `production,staging,development`. Nếu có môi trường mới, phải cập nhật cấu hình, tránh một environment hợp lệ bị thiếu khỏi dropdown.

### 4.3. Constant và Text box

Constant hữu ích cho một giá trị chung trong dashboard nhưng **không khóa quyền**. Text box có thể phục vụ filter linh hoạt; tuy nhiên dễ gõ sai, cần escape giá trị đúng ngữ cảnh, không đưa secrets/PII vào URLs.

### 4.4. Data source variable

Chọn giữa Prometheus data sources khi tất cả panels liên quan có thể sử dụng một schema thống nhất. Đối với Loki/Tempo, tạo biến loại data source riêng hoặc cấu hình nguồn cố định; không dùng một biến để giả vờ mọi backend đều cùng query language.

## 5. Thiết kế chuỗi phụ thuộc giữa các biến

Với ứng dụng chạy Kubernetes:

~~~mermaid
flowchart TD
    E["environment"] --> C["cluster"]
    C --> N["namespace"]
    N --> S["service"]
    S --> I["instance hoặc pod"]
    S --> R["route, nếu có"]
~~~

Đây là **chained variables**. Biến phía sau phụ thuộc giá trị đã chọn ở phía trước. Mở production chỉ nên thấy clusters production; chọn cluster/namespace phải thu hẹp services; chọn service phải thu hẹp instances.

### 5.1. Không tạo chuỗi dài quá mức

Dashboard vận hành trong một namespace cố định có thể chỉ cần environment → service → instance. Mỗi biến thêm vào làm tăng thao tác người dùng và queries lấy danh sách.

### 5.2. Thứ tự biến giúp chống nhầm scope

Nếu instance dropdown chứa cả staging lẫn production, người trực có thể chọn sai pod và nhận No data. Chained variables giảm sai sót đó, nhưng không thay thế kiểm tra data source/tenant.

### 5.3. Kiểm tra giá trị mặc định

Không đặt mặc định một pod có tên được sinh ngẫu nhiên lâu dài; sau rollout pod đó có thể biến mất. Cân nhắc All instances trong phạm vi service hoặc một giá trị được tự động tính lại.

## 6. Thiết lập environment variable

Với môi trường có ba giá trị ổn định, có thể tạo một **Custom** variable:

~~~text
Name:    environment
Label:   Environment
Type:    Custom
Values:  production,staging,development
Default: theo chính sách nhóm
~~~

Quy trình tổng quát:

1. Mở dashboard cần chuẩn hóa, vào **Settings/Variables** hoặc trình quản lý biến theo phiên bản.
2. Chọn Add variable.
3. Điền Name/Label, chọn Type.
4. Khai báo danh sách hoặc Query.
5. Chọn Sort, Refresh, Multi-value, Include All phù hợp.
6. Lưu và xác nhận dropdown hiển thị trên dashboard.

Nếu environment thay đổi thường xuyên, dùng Query variable lấy label values từ một metric có coverage đáng tin cậy.

### 6.1. Danh sách môi trường có thật?

Một Query variable chỉ liệt kê labels có trong phạm vi dữ liệu truy vấn. Nếu một môi trường chưa phát metric tương ứng, nó có thể không hiện. Chọn metric nguồn đại diện và kiểm tra No data.

## 7. Tạo service variable phụ thuộc environment

Với Prometheus data source, Grafana có loại query **Label values**. Có thể chọn metric và label qua query editor. Trong chế độ **Classic query**, ví dụ:

~~~text
label_values(http_requests_total{environment=~"${environment:regex}"}, service)
~~~

**Phân biệt quan trọng:** `label_values(...)` ở đây là cú pháp helper của **Grafana Prometheus variable editor**, **không phải hàm PromQL** dùng trong panel query hay Prometheus expression browser.

### 7.1. Danh sách phụ thuộc giá trị môi trường

Đổi `environment=production` thành `staging` cần làm mới danh sách service. Chọn Refresh phù hợp và xác minh biến phụ thuộc thực sự được tính lại khi biến phía trước thay đổi.

### 7.2. Chọn metric để khám phá dịch vụ

Nếu chỉ HTTP services có `http_requests_total`, một Kafka consumer có thể không xuất hiện. Có thể dùng `up` hoặc một metric inventory với labels chung nếu nó đại diện cho các workloads cần hiển thị.

### 7.3. Sort và lọc danh sách

Nếu có hàng trăm services, dùng Label values có selector đúng environment/namespace; ưu tiên lọc ở backend trước khi dùng Regex filter giao diện. Tránh dropdown hiển thị mọi service của mọi team.

## 8. Tạo instance variable phụ thuộc service

Ví dụ Classic query của Grafana Prometheus:

~~~text
label_values(up{environment=~"${environment:regex}",service=~"${service:regex}"}, instance)
~~~

Schema giả định `up` có labels environment/service/instance; trên hệ thống thực tế có thể chỉ có `job` hoặc `app`. Phải xem labels của scrape targets trước khi áp dụng.

### 8.1. Instance khác pod

`instance` thường chỉ scrape target, ví dụ IP:port. `pod` là tên workload trong Kubernetes; một pod có thể có nhiều scrape endpoints. Đừng gộp cả hai thành một biến nếu chúng phục vụ những mục đích khác nhau.

### 8.2. Tránh dropdown rỗng

Khi không có instance:

- Kiểm tra environment/service selected values.
- Kiểm tra label names và case.
- Xem Query variable sau interpolation.
- Kiểm tra targets/up metrics có tồn tại.
- Kiểm tra data source/tenant permissions.

Không âm thầm bỏ lọc environment để “có dữ liệu” vì có thể mở sai phạm vi.

## 9. Multi-value: từ một giá trị sang nhiều lựa chọn

Với single-value, exact matcher có thể dùng:

~~~promql
http_requests_total{
  service="$service",
  environment="$environment"
}
~~~

Khi biến cho phép nhiều lựa chọn, Prometheus label regex matcher phù hợp hơn:

~~~promql
http_requests_total{
  service=~"${service:regex}",
  environment=~"${environment:regex}"
}
~~~

### 9.1. Vì sao cần formatter?

`:regex` định dạng/escape các lựa chọn theo biểu thức chính quy. Nếu service name có dấu chấm (ví dụ `payment.v2`), regex thô không escape có thể vô tình match tên khác.

### 9.2. Multi-value không biến mọi phép tính thành phép cộng hợp lệ

Khi chọn checkout và payment, query `sum by (service)` tạo hai series riêng; điều này khác với `sum(...)` tạo một tổng. Total request rate của hai hop có thể đếm trùng request end-to-end; chỉ cộng khi mẫu đo và semantics cho phép.

## 10. Include All: dùng nhưng phải có giới hạn

Grafana hỗ trợ tùy chọn Include All. Với custom All value `.*`, một regex matcher có thể mở rộng tới mọi giá trị hợp lệ trong phạm vi backend.

~~~promql
http_requests_total{
  environment=~"${environment:regex}",
  service=~"${service:regex}"
}
~~~

### 10.1. All có thể rất tốn tài nguyên

- Prometheus trả hàng nghìn series.
- Loki query match nhiều streams.
- Repeated panel tạo hàng trăm panel.
- Tempo search dễ chạm limits.
- Legend dày, người xem không tìm được tín hiệu.

Chỉ bật All khi có ích và đã thử trường hợp rộng nhất. Giữ environment/cluster/namespace phù hợp; dùng top-k hoặc drilldown để hiển thị danh sách lớn.

### 10.2. Include All không cấp quyền tenant

Đừng coi việc không có lựa chọn `production` trong dropdown là một hàng rào bảo mật. Người dùng có thể thay query parameters; quyền phải nằm ở Grafana/data source/backend.

### 10.3. Không nhập All value bừa bãi

Custom All `.*` chỉ có nghĩa “mọi giá trị” trong ngữ cảnh matcher regex; với exact matcher nó là chuỗi literal `.*`. Kiểm tra query preview để xác minh đầu ra.

## 11. PromQL dùng chung: request rate

Giả định metrics/labels:

~~~text
http_requests_total{
  environment,
  service,
  instance,
  route,
  status_code
}
~~~

Query theo service:

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

`$__rate_interval` là built-in interval Grafana Prometheus dùng cho `rate`/`increase` khi phù hợp với cấu hình scrape/resolution. Nó có thể thay đổi khi người xem đổi time range hoặc query options; không giả định luôn là 5 phút.

### 11.1. Theo instance

~~~promql
sum by (service, instance) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service=~"${service:regex}",
      instance=~"${instance:regex}"
    }[$__rate_interval]
  )
)
~~~

Theo instance hữu ích để tìm outlier; nhưng All instances có thể tạo nhiều series. Có thể tách thành panel service overview và panel instance detail.

### 11.2. Theo route

~~~promql
sum by (service, route) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

Chỉ dùng route label có cardinality được kiểm soát. Không biến path có ID động thành label mỗi request.

## 12. PromQL dùng chung: tỷ lệ lỗi HTTP

Ví dụ error rate % theo service:

~~~promql
100 *
sum by (service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service=~"${service:regex}",
      status_code=~"5.."
    }[$__rate_interval]
  )
)
/
sum by (service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

Tử và mẫu phải cùng phạm vi service/environment/window. Nếu service không phát series 5xx khi số lỗi bằng 0, cần kiểm tra No data/zero semantics. Nếu mẫu số quá nhỏ, error rate có thể biến động rất lớn.

### 12.1. Không cộng phần trăm của nhiều services

Checkout 5% và payment 10% không nghĩa tổng 15%. Để tính tỷ lệ chung cần định nghĩa cùng population và lấy **tổng số lỗi chia tổng số requests**, không cộng/trung bình trần các percentages.

### 12.2. Một request qua nhiều services

Nếu cùng một request đi từ gateway qua checkout sang payment, mỗi service có thể ghi request counter của hop riêng. Cộng các counter để suy “người dùng bị ảnh hưởng” hoặc tổng traffic end-to-end có thể đếm trùng.

## 13. PromQL dùng chung: p95 latency

Với classic Prometheus histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(
      http_request_duration_seconds_bucket{
        environment=~"${environment:regex}",
        service=~"${service:regex}"
      }[$__rate_interval]
    )
  )
)
~~~

Panel title nên ghi `p95 HTTP latency — $service / $environment`, unit seconds hoặc milliseconds được chuyển đổi đúng. Metric `_bucket` và label `le` phải tồn tại; native histogram hoặc summary cần cú pháp khác.

### 13.1. Không tính p95 bằng trung bình p95

Nếu muốn p95 chung của nhiều instances, tổng hợp histogram buckets theo population đúng. Không lấy average các p95 của từng pod hoặc từng service.

### 13.2. All đổi ý nghĩa hiển thị

Nếu `service=All` và query giữ `by (service, le)`, dashboard hiển thị **p95 mỗi service**, không phải p95 toàn bộ services. Hãy đặt legend và title rõ; đừng gọi nhầm là “Fleet p95”.

## 14. Tái sử dụng biến trong Loki

Tên labels có thể không đồng nhất giữa Prometheus và Loki:

| Ngữ nghĩa | Prometheus | Loki |
| --- | --- | --- |
| Service | `service` | `service_name` |
| Environment | `environment` | `environment` |
| Namespace | `namespace` | `k8s_namespace_name` |
| Pod | `pod` | `k8s_pod_name` |

Nếu tên service values tương đồng, một dashboard variable `service` có thể áp dụng cho cả Prometheus và Loki:

~~~logql
{service_name=~"${service:regex}",environment=~"${environment:regex}"}
~~~

### 14.1. Lọc log lỗi JSON

~~~logql
{service_name=~"${service:regex}",environment=~"${environment:regex}"}
  | json
  | level="ERROR"
~~~

Chỉ dùng JSON parser nếu log format thực tế phù hợp. Với log plain text:

~~~logql
{service_name=~"${service:regex}",environment=~"${environment:regex}"}
  |= "ERROR"
~~~

### 14.2. Log entry count

~~~logql
sum by (service_name) (
  count_over_time(
    {service_name=~"${service:regex}",environment=~"${environment:regex}"}
      |= "ERROR" [5m]
  )
)
~~~

Đây là số **log entries** trong cửa sổ 5 phút, không phải số HTTP requests lỗi. Một request có thể phát nhiều log entries; duplicate ingestion có thể thay đổi count.

### 14.3. Loki Query variable không phải Prometheus Query variable

Loki data source có khả năng tìm label names/values cho template variables; query UI và syntax phụ thuộc plugin/version. Dùng biến service chung khi value mapping hợp lệ, nhưng không sao chép cú pháp Prometheus `label_values` vào Loki mà không kiểm tra.

## 15. Tái sử dụng biến với Tempo/TraceQL

Khi Tempo có resource attribute `service.name` khớp cách đặt tên services:

~~~traceql
{ resource.service.name =~ "${service:regex}" && status = error }
~~~

Tìm spans chậm:

~~~traceql
{ resource.service.name =~ "${service:regex}" && duration > 500ms }
~~~

Truy vấn và variable interpolation phải được xác minh ở phiên bản Grafana/Tempo đang sử dụng. Environment attributes trong traces có thể dùng semantic conventions khác labels của Prometheus; hãy kiểm tra span details trước khi bổ sung filter environment.

### 15.1. Không đưa trace ID thành Prometheus label

Trace ID có cardinality gần như theo request, không phù hợp làm label của một HTTP counter. Dùng Tempo, Loki field/structured metadata hoặc exemplars nếu pipeline hỗ trợ.

### 15.2. Một dropdown không tự bảo đảm ba signals có cùng coverage

Metrics, logs và traces có thể có sampling, retention, ingestion delay và quyền riêng. Khi metrics có dữ liệu nhưng logs/traces No data, kiểm tra pipeline và mapping; không kết luận không có lỗi.

## 16. Data source variables: khi environment có backend khác nhau

Một tổ chức có thể có:

~~~text
Prometheus-production
Prometheus-staging
Loki-production
Loki-staging
Tempo-production
Tempo-staging
~~~

Nếu muốn tái sử dụng cùng query panels, có thể tạo những **Data source variables**:

~~~text
ds_prom  → Prometheus-compatible data sources
ds_loki  → Loki-compatible data sources
ds_tempo → Tempo-compatible data sources
~~~

Trong panel/query editor, chọn biến data source phù hợp nếu loại panel và data source plugin hỗ trợ.

### 16.1. Data source variable khác filter environment

`environment` thường là một **label của dữ liệu**. `ds_prom` là lựa chọn **kết nối/backend**. Hai điều này không tự đồng bộ.

Ví dụ chọn:

~~~text
environment = production
ds_prom     = Prometheus-staging
~~~

có thể trả No data hoặc dữ liệu khác phạm vi. Đừng giả định rằng đổi biến environment sẽ tự đổi data source theo tên tương ứng.

### 16.2. Chọn một trong các kiến trúc

| Kiến trúc | Ưu điểm | Lưu ý |
| --- | --- | --- |
| Một Prometheus đa môi trường, lọc `environment` | Ít biến, query rõ | Cần bảo đảm kiểm soát tenant/quyền |
| Prometheus riêng mỗi môi trường, Data source variable | Tái dùng panel logic | Mapping environment/backend phải được kiểm thử |
| Dashboard template triển khai riêng vào mỗi Grafana instance | Cách ly môi trường dễ kiểm soát hơn | Nhiều deployment nhưng cùng source definition |
| Dashboard tách theo loại workload/tenant | Schema và quyền rõ | Không gộp quá mức |

### 16.3. Quy tắc cho production

Nếu production có quyền truy cập khác staging, **không** dùng một dropdown như lớp bảo vệ. Có thể tái sử dụng một JSON template nhưng triển khai riêng theo ranh giới RBAC, folder, org hoặc instance.

## 17. Dùng variables trong tiêu đề, mô tả và legend

Dashboard dùng chung vẫn phải cho người trực biết **đang nhìn cái gì**.

### 17.1. Tiêu đề động

Ví dụ:

~~~text
Request rate — $service / $environment
HTTP 5xx rate — $service / $environment
p95 latency — $service / $environment
JVM heap — $service / $instance
~~~

Tham chiếu chính xác tùy vị trí Grafana cho phép template interpolation; xem preview. Nếu `service=All`, tiêu đề phải thể hiện có nhiều services hoặc bổ sung mô tả.

### 17.2. Legend cần giữ labels

Với Prometheus:

~~~text
{{service}} / {{instance}}
{{service}} / {{route}} / {{status_code}}
~~~

Label format phụ thuộc query editor. Nếu `sum by (service)` loại `route`, legend không thể lấy lại route đã mất.

### 17.3. Không đổi semantics khi thay title

Nếu query trả log entries/5m, title phải nói là log entries, không gọi là failed HTTP requests. Nếu Prometheus query trả seconds, chọn unit seconds hoặc chuyển đổi có chủ ý sang milliseconds.

## 18. Repeated rows và repeated panels

Grafana có thể lặp row hoặc panel theo variable nhiều giá trị. Ví dụ chọn ba services:

~~~text
Service: checkout, payment, inventory

[Checkout — Request rate]
[Payment — Request rate]
[Inventory — Request rate]
~~~

### 18.1. Khi repeat giúp đọc tốt hơn

- So sánh một số ít services/instances với **cùng đơn vị và Y scale**.
- Một panel thông thường có quá nhiều series và legend khó đọc.
- Muốn mỗi instance có cùng bố cục memory/CPU/GC.

### 18.2. Khi repeat không phù hợp

- Chọn All của hàng trăm services sẽ tạo hàng trăm panels.
- Mỗi panel chạy nhiều PromQL/LogQL queries đắt.
- Mục tiêu chỉ là xếp hạng những service có lỗi cao nhất.
- Người xem cần một xu hướng tổng quan hơn là 100 trang cuộn.

Thay bằng một chart nhiều series có giới hạn, một Table top-k hoặc dashboard drilldown theo service.

### 18.3. Repeated panel không đồng nghĩa tổng hợp đúng

Chọn Multi-value và repeat sẽ hiển thị nhiều kết quả, nhưng không chứng minh việc cộng error rates giữa services hợp lệ. Tránh stack những tỷ lệ, percentiles hay heap/GC averages không có ý nghĩa cộng.

## 19. Dashboard links, data links và URL parameters

Grafana dashboard URLs có thể nhận giá trị variables thông qua tham số `var-<variable-name>` và time range bằng `from`, `to`.

Một link khái niệm:

~~~text
/d/service-overview/service-overview?var-environment=production&var-service=checkout&from=now-1h&to=now
~~~

UID/slug phải là dashboard thật; `from=now-1h` và `to=now` là khoảng thời gian tương đối. Khi chia sẻ incident đã xảy ra, ưu tiên absolute range khi cần tái lập chính xác.

### 19.1. Data link từ Table

Nếu Table có cột `service` và `environment`:

~~~text
/d/service-overview/service-overview?var-service=${__data.fields["service"]}&var-environment=${__data.fields["environment"]}&${__url_time_range}
~~~

Các macros `__data.fields[...]` phụ thuộc data frame và visualization context. Dùng **variable picker** trong data link editor để chọn chính xác và kiểm tra URL preview trên hai rows khác nhau.

### 19.2. Giữ giá trị biến khi đi giữa dashboards

Trong Dashboard link editor, nếu phiên bản hỗ trợ, chọn giữ **current template variable values** và **current time range**. Khi dùng URL thủ công, chỉ truyền những biến thực sự có ở dashboard đích.

### 19.3. Chia sẻ một view theo ngữ cảnh

Trình tự:

1. Chọn environment, service và instance.
2. Đặt absolute time range của sự cố.
3. Dùng Share/Copy link.
4. Mở thử bằng Viewer hoặc một phiên khác có quyền hợp lệ.
5. Xác minh đúng data source, selectors, time range và URL encoding.

### 19.4. Không đưa secrets vào URL

Đừng truyền API tokens, credentials, email khách hàng, session ID hoặc payload nhạy cảm. URL có thể được lưu trong browser history, logs của proxy hoặc công cụ chat.

## 20. Chọn một template hay nhiều template?

Đây là quyết định kiến trúc, không chỉ giao diện.

### 20.1. Hợp nhất khi:

- Các services có SLI giống nhau và metric schema tương thích.
- Panel logic, unit và histogram boundaries nhất quán.
- Variables chỉ làm thay đổi resource scope, không thay định nghĩa phép đo.
- Quyền truy cập cho phép dùng chung view một cách an toàn.

### 20.2. Không hợp nhất nếu:

- Một consumer cần queue lag/backlog còn API cần request latency.
- Production có tenant/security model khác.
- Một nhóm dùng summary quantile, nhóm khác dùng histogram và không thể chuyển đổi đơn giản.
- Threshold/SLO, data source schema hoặc panel ownership quá khác.
- Dashboard quá nhiều lựa chọn trở thành khó vận hành hơn các bản riêng.

### 20.3. Mô hình nhiều cấp

~~~text
Fleet Overview
  ├── HTTP Service Dashboard (service / environment / route)
  ├── JVM Runtime Dashboard (service / instance)
  ├── Consumer Dashboard (service / topic / group)
  └── Database Dashboard (cluster / instance / database)
~~~

Mỗi loại có một canonical template; variables giữ cùng chuẩn naming và liên kết từ tổng quan xuống chuyên sâu.

## 21. Checklist kiểm kê dashboard trước khi hợp nhất

Không được chỉ so tên dashboards. Cần rà soát:

1. Dashboard UID, folder, owners và nhóm đang sử dụng.
2. Data source UID, plugin type, tenant/environment.
3. Danh sách panels, metric names, query expressions.
4. Units, thresholds, title/legend và transformations.
5. Aggregation, rate window, histogram/summary semantics.
6. Variables hiện có và giá trị defaults.
7. Dashboard links/data links/external links.
8. Alert rules và annotations phụ thuộc dashboard hoặc panel.
9. Runbooks, bookmarks và URLs đang chia sẻ.
10. Provisioning source, export/import process và version.

### 21.1. Phân loại khác biệt

| Chỉ khác | Giải pháp thường phù hợp |
| --- | --- |
| Service/environment literal | Query variables |
| Instance/pod cụ thể | Instance variable, drilldown |
| Data source backend tương thích | Data source variable hoặc deployment mapping |
| Default time range | Giữ một default hợp lý, share links mang time range |
| Một panel nghiệp vụ đặc thù | Template riêng hoặc dashboard drilldown |
| SLO khác nhau đáng kể | Metadata SLO hoặc tách template |
| Ranh giới tenant/permissions | Triển khai template riêng theo quyền |

### 21.2. Chọn canonical dashboard

Lấy bản đã được owner xác minh về query/SLI/links làm nguồn gốc. “Bản mới nhất” chưa chắc đúng nhất.

## 22. Quy trình hợp nhất từng bước

### Bước 1 — Chọn bản kiểm thử

Sao lưu/export dashboard hiện có theo quy trình và tạo một bản lab. Không sửa đồng loạt bản production đang được on-call dùng.

### Bước 2 — Xây variables

Tạo `environment`, `service`, `instance` theo đúng nguồn dữ liệu. Nếu cần cluster/namespace, đặt giữa environment và service. Kiểm tra dependency và refresh.

### Bước 3 — Thay hardcoded selectors

Thay:

~~~promql
http_requests_total{
  service="checkout",
  environment="production"
}
~~~

bằng:

~~~promql
http_requests_total{
  service=~"${service:regex}",
  environment=~"${environment:regex}"
}
~~~

Thực hiện trên **mọi panel có thể tham số hóa**, không chỉ panel đầu. Những query hardcode vì lý do nghiệp vụ phải được ghi chú.

### Bước 4 — Giữ nguyên ý nghĩa panel

So units, label grouping, thresholds và aggregation. Không để p95 latency trở thành fleet average hoặc biến Multi-value vô tình cộng trùng request.

### Bước 5 — Sửa tiêu đề và links

Thêm tên service/environment vào title/legend. Cập nhật links sang Loki/Tempo, dashboard đích và time range.

### Bước 6 — So hai services và hai environments

Đặt cùng time range, data source và variables trong dashboard cũ và mới; so số gốc bằng Explore/Table. Nếu khác, điều tra trước khi công bố.

### Bước 7 — Thử ngoại lệ

Chọn All, multi-select, service không có errors, environment không có histogram, instance vừa restart và một Viewer hạn quyền. Xác minh dashboard không query ngoài phạm vi ngoài ý muốn.

### Bước 8 — Chuyển đường dẫn và owners

Cập nhật runbooks/bookmarks/alert annotations có URL cũ. Thông báo nhóm và có phương án rollback. Không xóa vội các bản dashboard đang được liên kết bởi quy trình vận hành.

## 23. JSON provisioning và GitOps

Dashboard variables là một phần của dashboard definition (thường trong `templating.list` của JSON dashboard). Việc quản lý canonical definition trong version control giúp thay một query hoặc unit ở một nguồn chung.

### 23.1. Ví dụ cấu trúc khái niệm

~~~json
{
  "title": "HTTP Service Overview",
  "templating": {
    "list": [
      {
        "name": "environment",
        "type": "custom",
        "query": "production,staging,development"
      },
      {
        "name": "service",
        "type": "query",
        "query": "label_values(http_requests_total, service)"
      }
    ]
  }
}
~~~

Đây **không phải** một dashboard JSON đầy đủ để import. JSON thực tế phụ thuộc schema và Grafana version, có thêm IDs, data source references, options và metadata. Nên export từ chính Grafana version mục tiêu thay vì tự dựng một file giả định đủ trường.

### 23.2. Cùng định nghĩa, nhiều deployments

Nếu organization yêu cầu production và staging tách quyền/backend, có thể triển khai một template qua GitOps tới hai Grafana instances. Lúc này giảm **số nguồn định nghĩa phải bảo trì** dù vẫn có hai deployment URLs.

### 23.3. Đừng sửa UI rồi bỏ quên source of truth

Dashboard provisioned có thể bị ghi đè bởi lần sync/redeploy tiếp theo. Khi hệ thống dùng provisioning, sửa source trong repository theo quy trình thay vì chỉ chỉnh dashboard bằng UI.

### 23.4. Kiểm tra datasource UID

UID có thể khác nhau giữa clusters/instances. Khi export/import/provision, xác minh dữ liệu không vô tình trỏ tới Prometheus production trong staging hoặc ngược lại.

## 24. Hiệu năng: Query variable cũng tiêu tốn tài nguyên

Một dashboard có sáu Query variables, mỗi biến truy vấn hàng trăm nghìn label values, có thể tải chậm dù chỉ có ba panels. Chained variables không miễn phí; cần thiết kế metadata queries có chọn lọc.

### 24.1. Hạn chế scope từ đầu

Với Kubernetes, ưu tiên:

~~~text
Environment → Cluster → Namespace → Service → Pod
~~~

thay vì liệt kê mọi pod của mọi cluster rồi chỉ lọc sau.

### 24.2. Refresh policy

Tùy loại variable và phiên bản, Grafana có thể làm mới On dashboard load hoặc On time range change. Service inventory ít thay đổi có thể không cần refresh mỗi lần đổi time range; pod/instance inventory biến động hơn có thể cần điều chỉnh.

### 24.3. Cardinality cao

Không dùng request ID, trace ID, user ID hoặc dynamic path làm Query variable cho dashboard tổng quan. Chúng có rất nhiều giá trị và không giúp người trực chọn được service.

### 24.4. All và repeat cần giới hạn

Thử trường hợp chọn All trong production: số series, query time, memory sử dụng và số panels được tạo. Có thể chuyển sang top-k Table hoặc link drilldown khi số lượng quá lớn.

### 24.5. So hiệu năng trước/sau

Ghi:

- Thời gian mở dashboard/đổi service.
- Số Query variable requests.
- Số panel queries và series trả về.
- Trạng thái timeout/limits.
- Chi phí refresh/auto-refresh khi time range rộng.

Giảm số dashboard không có nghĩa query backend nhẹ hơn nếu dashboard mới mặc định chọn quá nhiều services.

## 25. Bảo mật: variable tuyệt đối không thay RBAC

Một bộ lọc `environment=production` hoặc `service=checkout` là **ngữ cảnh truy vấn và hiển thị**. Nó không ngăn người có quyền sửa URL hoặc query để truy vấn đối tượng khác.

Quyền truy cập cần được thực thi ở:

- Grafana organization/folder/dashboard.
- Data source permissions và credentials.
- Backend tenant isolation và authorization.
- Network/access policies.
- Explore/query API restrictions theo chính sách tổ chức.

### 25.1. Environment label khác tenant boundary

`environment` có thể chỉ là label trong Prometheus/Loki. Tenant có thể được xác định bằng một cơ chế riêng ở backend. Không dùng regex filter hay dropdown làm ranh giới dữ liệu tenant.

### 25.2. Quyền Viewer phải được thử

Đăng nhập một tài khoản Viewer có phạm vi hợp lệ rồi mở shared link. Xác minh đúng khả năng xem dashboard/query datasource và không lộ dữ liệu ngoài policy.

### 25.3. Không truyền bí mật qua URL

Không đặt tokens, passwords, session IDs, customer data nhạy cảm trong variable values/query parameters, vì URL có thể được lưu trong lịch sử trình duyệt hoặc log proxy.

## 26. Troubleshooting: đổi biến nhưng panel không đổi

| Tình huống | Nguyên nhân khả dĩ | Cách kiểm tra |
| --- | --- | --- |
| Service dropdown rỗng | Metric nguồn không có service/selector quá hẹp | Variable query, labels |
| Service có nhưng panel No data | Query hardcode hoặc metric không tồn tại | Explore, panel query inspector |
| Đổi environment, service list không cập nhật | Chained dependency/refresh sai | Variable editor |
| Panel vẫn là checkout | Một query/transform/link còn literal checkout | Tìm trong panel editor |
| Chọn hai services, query không match | Dùng `=` với multi-value | Chuyển sang `=~` + `:regex` |
| All trả No data | Custom All không hợp với matcher | Xem interpolated query |
| All trả quá nhiều | Regex scope quá rộng | Giới hạn env/cluster, không repeat vô hạn |
| Loki panel rỗng | `service` vs `service_name` mapping sai | Loki stream labels |
| Tempo search rỗng | Resource attribute naming khác | Span details/TraceQL |
| Links mất service hoặc time range | Thiếu `var-...`/time macro | Preview URL/Share |
| Panel production truy vấn staging | DS variable không đồng bộ env | Data source UID và Query inspector |
| Viewer No data, Editor có data | Permission/tenant difference | Kiểm tra quyền, không tự bỏ filter |
| Pod cũ vẫn được chọn | Default giá trị stale | Reset/chọn All trong phạm vi service |
| Dashboard provisioned bị revert | Sửa UI, không sửa source of truth | Cập nhật Git/provisioning source |

### 26.1. Quy trình chẩn đoán

1. Xem biến đang chọn ở header.
2. Mở Query variable editor và kiểm tra danh sách values.
3. Dùng panel Query Inspector/Explore để xem query thực sau interpolation.
4. Kiểm tra đúng metric names/labels/schema.
5. Đối chiếu data source UID/tenant/permissions.
6. Thử một service, sau đó Multi-value và All.
7. Kiểm tra time range/refresh/scrape gaps.
8. Chỉ sau khi hiểu nguyên nhân mới sửa query hoặc defaults.

Đừng giải quyết No data bằng cách bỏ `environment` hoặc truy vấn toàn tenant không được phép.

## 27. Case study: từ 18 dashboards tới một họ dashboard

**Bối cảnh giả định:** nhóm có sáu HTTP services ở ba environments, mỗi cặp một dashboard với tám panels. Tổng cộng 18 bản sao.

### 27.1. Kiểm kê

15 dashboard dùng cùng schema:

~~~text
http_requests_total
http_request_duration_seconds_bucket
process_cpu_usage
process_resident_memory_bytes
~~~

Ba dashboard legacy dùng metric naming khác. Nhóm không tự động coi chúng tương đương.

### 27.2. Xây canonical template

~~~text
HTTP Service Overview
  Environment | Cluster | Service | Instance | Time range

  Row 1 – RED
    [Request rate] [Error rate] [p95 latency]
  Row 2 – HTTP detail
    [Requests by status class] [Top routes]
  Row 3 – Capacity
    [CPU] [Memory] [Target health]
  Row 4 – Correlation
    [Loki logs] [Tempo traces / links]
~~~

### 27.3. Tham số hóa

Mỗi panel dùng environment/service variables ở selectors. Logs map `service` sang Loki `service_name`. TraceQL tìm `resource.service.name` nếu instrumentation thật có attribute đó. Tiêu đề thay đổi theo service/environment.

### 27.4. Kiểm thử điều kiện khó

- Service không có 5xx trong khoảng xem.
- Staging thiếu metric histogram.
- Instance vừa restart.
- Chọn All của production có rất nhiều series.
- Viewer không có quyền production.
- Dashboard cũ có link hardcoded vào một service.

### 27.5. Kết luận

15 dashboard tương thích có thể chuyển sang một canonical template. Ba dashboard legacy được giữ hoặc cần chuẩn hóa instrumentation. Số bản sao ít đi nhưng quy trình kiểm chứng số liệu và bảo mật vẫn đầy đủ. Không gọi đây là “18 về 1” nếu thực tế có schema/quyền khác.

## 28. Bài thực hành có hướng dẫn

**Điều kiện:** Grafana lab có Prometheus với ít nhất hai services hoặc bộ dữ liệu mẫu tương đương, quyền chỉnh dashboard. Loki/Tempo là phần mở rộng nếu được cấp. Không chỉnh trực tiếp dashboard production đang có người sử dụng.

### Phần A — Phân tích bản sao

1. Mở hai dashboard lab khác nhau chỉ bởi service/environment.
2. Ghi panel types, queries, metric names, units, thresholds và data source.
3. Đánh dấu những selectors đang hardcode.
4. Kiểm tra links tới logs/traces và URL đang dùng.
5. Chọn một bản canonical và sao lưu/export theo quy trình.

### Phần B — Tạo variables

6. Tạo `environment` Custom hoặc Query variable.
7. Tạo `service` Query variable phụ thuộc environment.
8. Tạo `instance` phụ thuộc service/environment.
9. Kiểm tra sort, refresh, default, Multi-value/Include All.
10. Thử service name có dấu chấm, dấu gạch nối và service mới.

### Phần C — Chuyển PromQL

11. Thay selector service/environment của request rate.
12. Thay query error rate và p95 latency giữ nguyên semantics.
13. Dùng `$__rate_interval` khi phù hợp với Prometheus.
14. Dùng `:regex` trong regex matcher cho Multi-value.
15. Đổi panel title/legend theo lựa chọn biến.
16. Kiểm tra không còn selector hardcode ở panels đáng lẽ reusable.

### Phần D — Logs, traces và navigation

17. Nếu có Loki, xác minh label mapping service/service_name.
18. Tạo Loki query theo service/environment variables.
19. Tạo link giữa dashboard tổng quan và logs dashboard có time range.
20. Nếu có Tempo, tìm trace theo service và kiểm tra resource attributes.
21. Nếu cần Data source variable, thử cặp environment/backend đúng và sai.
22. Kiểm tra shared link dưới quyền Viewer hợp lệ.

### Phần E — Đối chiếu

23. Chọn checkout/production, cố định time range, so với dashboard cũ.
24. Chọn payment/staging và so lại.
25. Thử single, Multi-value, All và case No data.
26. Ghi số series, query duration hoặc cảm nhận tải ở All.
27. Kiểm tra lỗi missing data/metric và service bị restart.
28. Lập danh sách dashboards có thể deprecate, runbooks cần đổi links.

### Bảng nghiệm thu

| Tiêu chí | Bằng chứng cần có | Kết quả |
| --- | --- | --- |
| Variable environment | Chọn đúng môi trường | PASS / FAIL / NOT TESTED |
| Chained service | Phụ thuộc environment | PASS / FAIL / NOT TESTED |
| Chained instance | Phụ thuộc service | PASS / FAIL / NOT TESTED |
| PromQL | Không còn hardcode ngoài chủ đích | PASS / FAIL / NOT TESTED |
| Multi-value/All | Regex đúng, không query quá rộng | PASS / FAIL / NOT TESTED |
| Error rate/p95 | Semantics/units và grouping giữ đúng | PASS / FAIL / NOT TESTED |
| Loki/Tempo | Mapping và query đúng khi có | PASS / FAIL / NOT TESTED |
| Links | Service/environment/time range giữ đúng | PASS / FAIL / NOT TESTED |
| Data source | Backend khớp môi trường | PASS / FAIL / NOT TESTED |
| Viewer | Không vượt phạm vi quyền | PASS / FAIL / NOT TESTED |
| Performance | Không overload vì All/repeat | PASS / FAIL / NOT TESTED |
| Đối chiếu số | Khớp dashboard cũ hoặc giải thích được | PASS / FAIL / NOT TESTED |
| Lifecycle | Có owner, rollback, cập nhật links/runbooks | PASS / FAIL / NOT TESTED |

## 29. Câu hỏi tự đánh giá

### Câu 1

Hai dashboards chỉ khác `service="checkout"` và `service="payment"`. Khi nào có thể hợp nhất?

**Gợi ý:** Khi cùng định nghĩa metrics, query semantics, units và quyền cho phép. Thay selectors bằng variable.

### Câu 2

`label_values(metric, service)` có phải hàm PromQL chuẩn không?

**Gợi ý:** Không; đó là helper trong Grafana Prometheus template variable editor, không dùng như hàm trong PromQL panel.

### Câu 3

Vì sao Multi-value cần `=~"${service:regex}"`?

**Gợi ý:** Để nhiều values được định dạng/escape theo matcher regex, thay vì exact match một chuỗi.

### Câu 4

Nếu chọn All services, có thể kết luận p95 fleet bằng trung bình p95 từng service không?

**Gợi ý:** Không. P95 không cộng/trung bình đơn giản; cần phân phối/histogram đúng population.

### Câu 5

Chọn `environment=production` có tự thay `ds_prom=Prometheus-production` không?

**Gợi ý:** Không. Hai variables có semantics khác và cần mapping có kiểm soát.

### Câu 6

Prometheus label là `service` nhưng Loki label là `service_name`. Có thể tái sử dụng biến không?

**Gợi ý:** Có nếu giá trị tên service tương ứng và Loki query dùng đúng tên label.

### Câu 7

Tại sao All + repeated panels gây rủi ro?

**Gợi ý:** Nhiều queries/panels, tải nặng, khó đọc, có thể làm backend timeout.

### Câu 8

Variable `environment` có thay RBAC hoặc tenant isolation không?

**Gợi ý:** Không. Bộ lọc là ngữ cảnh UI/query, quyền phải nằm ở backend/Grafana.

### Câu 9

Vì sao không nên hợp nhất dashboard Kafka consumer với dashboard HTTP API chỉ bằng đổi biến service?

**Gợi ý:** SLI, metric schema và mục tiêu vận hành khác; nên có template theo họ workload.

### Câu 10

Đâu là điều kiện trước khi xóa dashboard cũ?

**Gợi ý:** Kiểm thử số liệu/permissions/links, kiểm kê UID/runbooks/alerts, có owner và phương án rollback.

## 30. Lỗi phổ biến

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Mỗi service tạo một dashboard | Phải sửa lặp lại | Một canonical dashboard + biến |
| Một template cho mọi workload | Panel No data hoặc đo sai | Template theo họ dịch vụ |
| Query variable lấy từ metric hẹp | Thiếu service trong dropdown | Metric metadata có coverage phù hợp |
| Chained variable không đúng | Lẫn instances/môi trường | Theo environment→service→instance |
| `label_values` gõ vào panel PromQL | Parse error | Chỉ dùng trong variable editor |
| Exact matcher với Multi-value | Query rỗng hoặc sai | `=~` và `:regex` |
| All không giới hạn | Backend quá tải | Scope, query limits, top-k |
| Regex không escape dấu chấm | Chọn nhầm labels | Formatter và kiểm thử |
| Tổng hợp p95 của từng pod bằng average | P95 sai | Tổng hợp histogram đúng |
| Cộng error rates % | Sai mẫu số | Tính lỗi/tổng requests |
| Dùng cùng service label cho Loki mặc dù Loki dùng `service_name` | Logs No data | Mapping labels |
| DS variable lệch environment | Dữ liệu sai scope | Kiểm tra DS UID và context |
| Tiêu đề vẫn hardcode Checkout | Hiểu nhầm service | Title/legend động |
| Link không truyền biến | Mở nhầm dịch vụ hoặc range | Data links/query parameters |
| Truy vấn All rồi lặp hàng trăm panels | Query/render overload | Giới hạn repeat, drilldown |
| Xóa cũ trước khi sửa runbooks | Link hỏng | Migration plan/rollback |
| Sửa dashboard provisioned chỉ bằng UI | Bị ghi đè khi deploy | Sửa Git source of truth |
| Dùng variable để bảo vệ production | Rủi ro truy cập sai | RBAC/backend tenant isolation |

## 31. Checklist trước khi bàn giao

- [ ] Đã chọn owner và canonical dashboard theo workload.
- [ ] Metrics/labels giữa các services tương thích hoặc đã được chuẩn hóa.
- [ ] Variable names rõ, nhất quán.
- [ ] Chained variables có dependencies/refresh phù hợp.
- [ ] Service/instance dropdown không chứa lựa chọn ngoài phạm vi.
- [ ] Single, Multi-value và All đều được kiểm tra.
- [ ] Regex formatter không match nhầm labels.
- [ ] Không còn selectors service/environment hardcode ngoài ý đồ.
- [ ] PromQL request rate/error rate/p95 đúng semantics và units.
- [ ] Multi-service view không trung bình/cộng quantiles hoặc phần trăm sai.
- [ ] Loki/Tempo mappings đã xác minh trên dữ liệu thật nếu có.
- [ ] Panel titles, legends, tooltips thể hiện scope.
- [ ] Dashboard/data links giữ service, environment và time range.
- [ ] Data source/backend khớp môi trường.
- [ ] All/repeat không tạo query load quá lớn.
- [ ] Không dùng trace ID, request ID hoặc user ID làm dropdown cardinality cao.
- [ ] No data có quy trình chẩn đoán, không tự bỏ filter.
- [ ] Quyền Viewer, data source và backend tenant được thử đúng policy.
- [ ] URL không chứa secrets/PII.
- [ ] Dashboard JSON/provisioning source được cập nhật nếu có.
- [ ] Số liệu mới được đối chiếu với dashboard cũ trên nhiều dịch vụ/môi trường.
- [ ] Runbooks/alerts/bookmarks theo UID cũ đã được kiểm kê.
- [ ] Có kế hoạch chuyển link và rollback.
- [ ] Không tuyên bố đã triển khai thành công chỉ dựa trên bản lab.

## 32. Tài liệu tham khảo

- [Grafana: Add variables](https://grafana.com/docs/grafana/latest/dashboards/variables/add-template-variables/) — xây dựng các loại template variables và cấu hình.
- [Grafana: Variable syntax](https://grafana.com/docs/grafana/latest/dashboards/variables/variable-syntax/) — định dạng và nội suy giá trị variable.
- [Grafana: Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/) — Label values, Classic query và interval variables.
- [Grafana: Dashboard links](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/manage-dashboard-links/) — chuyển ngữ cảnh giữa dashboards.
- [Grafana: Configure data links](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/) — field variables, URL và time range.
- [Grafana: Dashboard provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/#dashboards) — quản lý dashboards như cấu hình.
- [Prometheus: Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — PromQL selectors/labels.
- [Grafana Loki: LogQL](https://grafana.com/docs/loki/latest/query/) — log selectors và metric queries.
- [Grafana Tempo: TraceQL](https://grafana.com/docs/tempo/latest/traceql/) — tìm spans/traces theo resource attributes.

Cú pháp variable query, tên menu và khả năng interpolation có thể thay đổi theo Grafana/data source plugin/version. Các metrics, labels, data source names và URLs trong bài chỉ là **ví dụ giả định**; cần thử trong môi trường thực và theo version đang triển khai.

## 33. Ghi nhớ

**Tận dụng biến không phải làm một dashboard có nhiều dropdown nhất; đó là giữ đúng câu hỏi, phép đo, đơn vị và liên kết khi thay service hoặc môi trường.** Tách phần bất biến của panels/queries khỏi selectors biến thiên, tạo variable dependencies, chọn đúng regex interpolation cho Multi-value/All và bảo toàn ngữ cảnh khi chuyển từ Prometheus sang Loki hoặc Tempo.

Một dashboard chung chỉ hữu ích khi các services có metric schema tương thích, không làm rối người dùng và không làm query backend quá tải. Nếu khác SLI hoặc ranh giới quyền, tái sử dụng **cùng template source** và triển khai riêng sẽ an toàn hơn cố gộp mọi thứ vào một URL. Quan trọng nhất: **dashboard variable là bộ lọc, không phải cơ chế phân quyền**. Kiểm thử hai hay nhiều services/environments, đối chiếu số gốc, cập nhật runbooks/links và có phương án rollback trước khi ngừng các bản sao cũ.
