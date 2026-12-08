# Biến giúp một dashboard phục vụ nhiều dịch vụ hoặc môi trường như thế nào

## 1. Mục tiêu và bối cảnh

Trong chương **Biến dashboard** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**, kỹ sư dùng Grafana để truy vấn metrics từ Prometheus, logs từ Loki và traces từ Tempo hoặc nguồn tương thích. Một hệ thống có thể có hàng chục microservice, ba môi trường `dev`, `staging`, `prod` và nhiều cluster. Nếu mỗi tổ hợp dịch vụ–môi trường cần một bản sao dashboard, người quản trị rất dễ quên sửa panel, ngưỡng, data link hoặc query ở một bản.

**Dashboard variables** (*template variables*) là các tham số có thể chọn ở đầu dashboard. Thay vì tạo `Checkout Production`, `Checkout Staging`, `Payments Production` ..., nhóm có thể duy trì **một** dashboard `Service Health` với hai dropdown `Environment` và `Service`. Khi đổi lựa chọn, Grafana **nội suy giá trị biến vào truy vấn và cấu hình có tham chiếu biến**, sau đó chạy lại panel theo ngữ cảnh mới.

Sau bài này, người học có thể:

1. Giải thích sự khác biệt giữa **variable definition**, **current selection** và **panel query** sử dụng biến.
2. Chọn loại biến phù hợp: **Query**, **Custom**, **Data source**, **Constant**, **Text box**, **Interval**; nhận biết loại **Ad hoc filters** nếu nguồn hỗ trợ.
3. Tạo hai biến **environment → service** có quan hệ phụ thuộc, để danh sách service thay đổi theo môi trường.
4. Nội suy biến trong **PromQL**, **LogQL** và SQL; phân biệt single value, multi-value và **Include All**.
5. Thiết kế cùng một dashboard hiển thị traffic, HTTP 5xx, p95 latency, logs và liên kết đến traces theo cùng lựa chọn.
6. Hiểu **refresh**, giá trị mặc định, data source variable, panel repeat, URL parameters và chi phí truy vấn.
7. Phân biệt **lọc dữ liệu trong dashboard** với **phân quyền dữ liệu ở Grafana/backend**.
8. Chẩn đoán trường hợp đổi dropdown nhưng panel vẫn hiển thị dữ liệu sai hoặc `No data`.

> Tên metrics, labels, services và data sources trong bài mang tính **minh họa**. Chúng chỉ trả kết quả nếu môi trường Grafana đã kết nối nguồn và có dữ liệu tương ứng. Cấu hình UI/khả năng hỗ trợ phụ thuộc phiên bản Grafana và plugin.

## 2. Từ 24 dashboard bản sao thành một dashboard có lựa chọn

Giả sử nhóm có **8 services × 3 environments = 24 tổ hợp**. Nếu dùng bản sao, mỗi lần đổi truy vấn tính p95 hoặc sửa ngưỡng 5xx cần kiểm tra hàng chục dashboard. Biến cho phép giữ một bộ panel và truyền hai tham số.

| Cách tổ chức | Ví dụ | Lợi ích | Rủi ro |
|---|---|---|---|
| Dashboard theo từng tổ hợp | `checkout-prod`, `payments-prod` | Ít điều kiện động | Trùng lặp và khó quản lý phiên bản |
| **Một dashboard dùng variables** | `Service Health` + `environment` + `service` | Cùng layout, logic, ngưỡng, liên kết; dễ bảo trì | Cần kiểm thử nhãn, multi-select và quyền |
| Dashboard chung và dashboard chuyên sâu | `Service Health` → `Checkout Troubleshooting` | Tổng quan dùng chung, drilldown chi tiết | Link phải giữ đúng ngữ cảnh và time range |

Một dashboard có thể dùng biến ở nhiều vị trí:

- **PromQL/LogQL/SQL:** lọc metrics, logs và dữ liệu bảng.
- **Panel title, description, legend:** hiển thị service/môi trường đang xem.
- **Data links và dashboard links:** mở trang khác với giá trị biến được giữ lại.
- **Repeat panels/rows:** tạo nhiều panel cùng mẫu cho những lựa chọn đã chọn, khi thích hợp.
- **Data source picker:** dùng biến loại Data source để chuyển nguồn cùng kiểu.

### 2.1. Sơ đồ thay ngữ cảnh

~~~mermaid
flowchart TD
    U[Người dùng chọn Environment] --> E[Variable environment]
    E --> S[Query variable service<br/>chỉ liệt kê service phù hợp]
    E --> M[Prometheus panels]
    S --> M
    E --> L[Loki panels / Explore]
    S --> L
    M --> D[Data links / Tempo traces]
    L --> D
~~~

**Giới hạn:** nếu service chưa gửi metric, nó có thể **không xuất hiện** trong Query variable suy từ metric đó. Điều này không có nghĩa service không tồn tại. Variable chỉ phản ánh **nguồn dữ liệu truy vấn options** và cách query được cấu hình.

## 3. Cấu trúc một variable: tên, nguồn giá trị, lựa chọn

Một variable thường có:

1. **Name:** tên kỹ thuật, ví dụ `environment` hoặc `service`. Đây là tên được panel query tham chiếu bằng `$environment`, `$service` hoặc `${service}`.
2. **Label:** tên dễ hiểu hiện cho người xem, ví dụ “Environment” và “Service”.
3. **Type/Definition:** Custom list hoặc query tạo options; data source, text box và các kiểu khác có cấu hình riêng.
4. **Options:** danh sách các giá trị có thể chọn, ví dụ `prod`, `staging`.
5. **Current value:** giá trị đang được chọn, ví dụ `prod`.
6. **Selection settings:** multi-value và Include All nếu loại biến cho phép.

**Truy vấn panel không tự thay đổi chỉ vì bạn tạo variable.** Ví dụ truy vấn:

~~~promql
sum(rate(http_requests_total{service="checkout",environment="prod"}[5m]))
~~~

vẫn luôn giới hạn ở checkout/prod. Để nó dùng lựa chọn người xem:

~~~promql
sum(
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service=~"${service:regex}"
    }[5m]
  )
)
~~~

Ở đây `:regex` là **formatter của Grafana** giúp nội suy lựa chọn thành regex phù hợp. Khi cả hai biến là single-select, chúng có thể chỉ khớp một giá trị; nếu bật multi-value, chúng có thể khớp nhiều giá trị.

**Grafana không tạo labels `environment`/`service` trong Prometheus**. Nhãn phải có từ instrumentation, exporter và pipeline thu thập metrics. Nếu nguồn dùng tên nhãn khác, cần sửa biểu thức.

## 4. Các loại variables phổ biến

| Type | Nguồn options | Dùng cho | Điểm cần kiểm tra |
|---|---|---|---|
| **Query** | Truy vấn data source tạo danh sách | Service, cluster, namespace, instance động | Quyền nguồn, labels, refresh, dữ liệu thiếu |
| **Custom** | Danh sách nhập thủ công; có thể có text/value riêng | Environment ổn định: `prod,staging,dev` | Thêm môi trường mới phải cập nhật cấu hình |
| **Data source** | Những nguồn thuộc một plugin type | Chuyển `Prometheus Prod` ↔ `Prometheus Staging` | Panel phải tham chiếu source variable; schema tương đồng |
| **Constant** | Một giá trị cố định | Tên cluster/prefix dùng lại trong các query | Không phải ranh giới bảo mật |
| **Text box** | Giá trị người dùng nhập | Tìm một instance hoặc identifier có kiểm soát | Escaping, chi phí query, input không tin cậy |
| **Interval** | Danh sách khoảng thời gian | Chọn window/bucket `1m,5m,15m` | Tránh nhỏ hơn khoảng scrape phù hợp |
| **Ad hoc filters** | Cơ chế lọc nhãn/field của data source được hỗ trợ | Khám phá động theo nhiều thuộc tính | Tùy plugin, phạm vi áp dụng không như mọi Query variable |

**Quy tắc lựa chọn:** dùng **Custom** cho danh sách nhỏ, có quy ước ổn định; dùng **Query** nếu options cần phản ánh dữ liệu đang có; dùng **Data source** nếu cần đổi backend cùng loại thay vì chỉ đổi label.

### 4.1. Display text và value có thể khác nhau

Một số cơ chế Query variable hỗ trợ trường hiển thị và giá trị truy vấn khác nhau, thường qua `__text` và `__value` khi plugin hỗ trợ. Ví dụ người dùng nhìn thấy “Production” nhưng panel query cần `prod`. Hãy kiểm tra **Preview of values**: nhãn đẹp không đủ nếu **giá trị nội suy** không khớp dữ liệu thực tế.

### 4.2. Cùng một backend hay mỗi environment một backend?

**Mô hình A:** một Prometheus lưu metrics cho nhiều môi trường với label `environment`. Dùng Query/Custom variable environment và lọc `environment=~"... "` trong mọi panel liên quan.

**Mô hình B:** mỗi môi trường có data source riêng (`Prometheus Prod`, `Prometheus Staging`). Khi đó có thể dùng **Data source variable** kiểu Prometheus và chọn nguồn metrics thích hợp. Để chuyển logs, cần **biến Data source kiểu Loki** hoặc thiết kế phối hợp nguồn riêng.

Đừng coi việc chọn `environment=prod` tự động chuyển Loki sang đúng tenant nếu cả Prometheus/Loki/Tempo được cấu hình bằng những data sources độc lập. Một sự cố có thể bị hiểu sai nếu metric production được đối chiếu với log staging.

## 5. Thực hành tạo biến environment

### 5.1. Chuẩn bị dữ liệu và quyền

Cần một Grafana có dashboard thử và Prometheus data source đã hoạt động. Ví dụ metric thực sự có các nhãn:

~~~text
http_requests_total{environment="prod",service="checkout",code="200"}
http_requests_total{environment="prod",service="payments",code="503"}
http_requests_total{environment="staging",service="checkout",code="200"}
~~~

Các dòng này là **biểu diễn series minh họa**, không phải dữ liệu mà bài đã tạo. Hãy dùng **Explore → Prometheus** để kiểm tra metric/labels thực tế trước.

### 5.2. Tạo environment bằng Custom variable

1. Tạo một dashboard lab `Service Health — Reusable`.
2. Mở **Dashboard settings → Variables → Add variable** hoặc mục tương đương.
3. Chọn **Type: Custom**; đặt **Name: environment**, **Label: Environment**.
4. Nhập các giá trị `prod,staging` theo format phiên bản UI yêu cầu.
5. Để **mặc định `prod`**; ban đầu chưa bật Multi-value/Include All để kiểm tra đơn giản.
6. Lưu biến và dashboard, thử dropdown chuyển qua lại giữa prod và staging.

Nếu danh sách environments cần tự cập nhật theo dữ liệu, có thể dùng Query variable từ label `environment`, thay vì Custom.

### 5.3. Environment lấy từ Prometheus bằng Query variable

Trong phần Query variable của Prometheus, chọn query type **Label values** với metric `http_requests_total` và label `environment`. Một dạng **Classic query** trong các phiên bản hỗ trợ:

~~~text
label_values(http_requests_total, environment)
~~~

Đây là cú pháp cho **Grafana Prometheus template query**, **không phải PromQL** dán nguyên văn vào API Prometheus. Xác minh options trong Preview of values và lựa chọn Refresh phù hợp. Nếu chỉ có `up` không chứa nhãn environment, query minh họa sẽ không trả danh sách mong muốn.

## 6. Tạo biến service phụ thuộc environment

Một dashboard phục vụ nhiều môi trường cần tránh lựa chọn `service=payments` ở staging nếu service ấy **chỉ phát dữ liệu ở prod**. Tạo **chained variables**: query tạo options của service tham chiếu environment.

### 6.1. Cấu hình Query variable

1. Thêm variable **Type: Query**, **Name: service**, **Label: Service**.
2. Chọn đúng Prometheus data source đang chứa labels của môi trường mong muốn.
3. Chọn **Label values**, dùng metric `http_requests_total` và lọc environment bằng biến cha.
4. Nếu editor hỗ trợ Classic query, dạng ví dụ:

   ~~~text
   label_values(http_requests_total{environment=~"${environment:regex}"}, service)
   ~~~

5. Chọn Refresh phù hợp, kiểm tra **Preview of values** khi environment lần lượt là `prod` và `staging`.
6. Lưu biến. Chuyển môi trường và xác minh dropdown service thay đổi theo nhãn thật.

**Nghĩa của query:** một danh sách các giá trị label `service` xuất hiện trên những series `http_requests_total` có environment khớp variable hiện tại. Nó **không liệt kê service không có metric**, và không bảo đảm dữ liệu còn mới nếu nguồn label values trả metadata lịch sử.

### 6.2. Sơ đồ phụ thuộc

~~~mermaid
flowchart LR
    E[environment<br/>Custom hoặc Query] --> S[service<br/>Query phụ thuộc environment]
    E --> P[Panel filters]
    S --> P
    P --> R[Request rate / 5xx / latency]
~~~

Grafana có thể cập nhật variable con khi variable cha thay đổi vì query definition của nó tham chiếu biến cha. Tuy vậy **phải kiểm thử trên phiên bản cụ thể**, nhất là khi service được chọn trước đó không hợp lệ sau khi đổi môi trường. Không tạo **vòng phụ thuộc** mà environment query cần service trong khi service lại cần environment.

### 6.3. Khi có nhiều cấp lựa chọn

Một hệ Kubernetes có thể cần chuỗi **environment → cluster → namespace → service → instance**. Ví dụ giả định nguồn có đủ labels:

~~~text
cluster:
label_values(http_requests_total{environment=~"${environment:regex}"}, cluster)

namespace:
label_values(http_requests_total{environment=~"${environment:regex}",cluster=~"${cluster:regex}"}, namespace)

service:
label_values(http_requests_total{environment=~"${environment:regex}",cluster=~"${cluster:regex}",namespace=~"${namespace:regex}"}, service)
~~~

Đây là **ba variable query riêng** viết gộp để minh họa luồng phụ thuộc, không phải một câu PromQL. Mỗi query options có thể làm tăng chi phí backend. Chỉ thêm cấp cần thiết cho mục đích điều tra, không đưa label cardinality cao như `request_id` hoặc `user_id` thành dropdown thông thường.

## 7. Dùng variables trong panel Prometheus

### 7.1. Traffic: tổng requests/giây của selection

~~~promql
sum(
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

**Giải thích:**

- `http_requests_total` là **counter**; `rate` ước lượng request/giây, không phải số request trong cả time range.
- `$__rate_interval` là macro của Grafana Prometheus (khi plugin hỗ trợ) chọn cửa sổ rate dựa trên cấu hình khoảng lấy mẫu/step; nó **không phải** biến environment/service do người dùng tạo.
- `sum(...)` gộp tất cả series trong selection. Nếu chọn hai services, đây là **tổng req/s hai services**, không phải một giá trị riêng cho từng service.

Muốn phân nhóm theo service để vẽ nhiều đường:

~~~promql
sum by (environment, service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

Giữ cả `environment` trong nhóm khi có thể chọn nhiều môi trường; nếu chỉ `sum by(service)`, traffic checkout của prod và staging sẽ **bị cộng chung**.

### 7.2. Tỷ lệ lỗi HTTP 5xx

Giả sử counter dùng label `code`:

~~~promql
100 *
sum(
  rate(http_requests_total{
    environment=~"${environment:regex}",
    service=~"${service:regex}",
    code=~"5.."
  }[5m])
)
/
sum(
  rate(http_requests_total{
    environment=~"${environment:regex}",
    service=~"${service:regex}"
  }[5m])
)
~~~

Biểu thức tính **HTTP 5xx % cho toàn selection**, theo thang **0–100**. Nếu nhiều services được chọn, đây là tỉ lệ lỗi **gộp theo tổng số requests**, không phải trung bình cộng các tỷ lệ riêng. Nếu mẫu số bằng 0 hoặc không có dữ liệu, kết quả có thể không xác định/không trả số có ý nghĩa; **No data không phải 0%**.

Muốn thấy tỷ lệ riêng cho mỗi service:

~~~promql
100 *
sum by (environment, service) (
  rate(http_requests_total{
    environment=~"${environment:regex}",
    service=~"${service:regex}",
    code=~"5.."
  }[5m])
)
/
sum by (environment, service) (
  rate(http_requests_total{
    environment=~"${environment:regex}",
    service=~"${service:regex}"
  }[5m])
)
~~~

Vì các nhóm labels ở tử số và mẫu số giống nhau, PromQL có thể ghép theo các nhãn ấy để lấy tỷ lệ từng service/môi trường. Nếu một group không có series 5xx, nó có thể không xuất hiện ở tử số; muốn hiển thị 0 cho nhóm không có lỗi phải thiết kế truy vấn zero-filling **đúng ngữ nghĩa**, không gán thiếu dữ liệu thành 0 một cách tùy tiện.

### 7.3. p95 latency theo service

Với **classic histogram**:

~~~promql
histogram_quantile(
  0.95,
  sum by (environment, service, le) (
    rate(http_request_duration_seconds_bucket{
      environment=~"${environment:regex}",
      service=~"${service:regex}"
    }[5m])
  )
)
~~~

Kết quả là p95 ước lượng **theo giây** của từng tổ hợp môi trường/service khi histogram có label `le` và dữ liệu hợp lệ. Không dùng trung bình các p95 của nhiều service để gọi là p95 chung; nếu cần phân vị chung phải gộp buckets thích hợp trước khi tính.

Các truy vấn trên chỉ có ý nghĩa khi các metrics/labels được instrument đúng và cùng population. Khi sử dụng multi-select hoặc All, ghi **selection** vào title/legend để người xem không nhầm tổng các service với một service đơn.

## 8. Dùng biến chung cho Loki, Tempo và SQL

### 8.1. LogQL: khác tên label vẫn có thể dùng cùng variable

Loki có thể sử dụng label `service_name` thay vì `service` của Prometheus. Nếu đã ingest logs với `environment` và `service_name`:

~~~logql
{environment=~"${environment:regex}",service_name=~"${service:regex}"} |= "ERROR"
~~~

Query dùng cùng variable `service` nhưng **matcher label theo schema của Loki**. Nó lọc logs chứa chuỗi `ERROR`. Nếu source chỉ có `job` hoặc `app`, cần thay label thực; nếu không có Loki, query này không thể sinh ra logs.

Để xem số log lỗi trong cửa sổ 5 phút theo service:

~~~logql
sum by (environment, service_name) (
  count_over_time(
    {environment=~"${environment:regex}",service_name=~"${service:regex}"} |= "ERROR" [5m]
  )
)
~~~

Đây là **số log lines trong 5 phút**, không phải số requests lỗi. Một request có thể sinh nhiều log hoặc không có log; không dùng metric query này để thay tỉ lệ HTTP 5xx của Prometheus.

### 8.2. SQL: escaping và dạng danh sách

Với Grafana PostgreSQL plugin và bảng mẫu `request_events` chứa các cột `environment`, `service`, `observed_at`:

~~~sql
SELECT
  service,
  COUNT(*) AS requests
FROM request_events
WHERE $__timeFilter(observed_at)
  AND environment = ${environment:sqlstring}
  AND service IN (${service:sqlstring})
GROUP BY service
ORDER BY requests DESC;
~~~

Ví dụ giả định **environment single-select**, **service multi-select**, và plugin hỗ trợ formatter `:sqlstring`. Formatter được dùng để escape/quote giá trị theo quy tắc Grafana; `service IN (...)` phù hợp cho danh sách hơn `service='$service'` khi chọn nhiều giá trị. Kiểm tra **Generated SQL/Query inspector** trước khi sử dụng trong production, nhất là hành vi **All** và danh sách lớn.

**Bảo mật:** tránh nối raw Text box input vào SQL, không coi biến là tham số bảo mật. Phân quyền bảng/schema/tenant cần thực thi ở backend. Formatter đúng không đồng nghĩa mọi cấu trúc truy vấn tự động an toàn.

### 8.3. Tempo: dùng biến làm ngữ cảnh truy tìm, không tạo trace ID

Tempo có thể tìm traces theo Trace ID hoặc thuộc tính tài nguyên/span bằng chức năng Search/TraceQL tùy phiên bản. `environment` và `service` có thể giúp thu hẹp **truy vấn tìm trace** nếu data source hỗ trợ và telemetry có attributes tương ứng.

Không giả định TraceQL dùng cùng label names và cú pháp formatter của PromQL. Hãy xác nhận thuộc tính thật, ví dụ `service.name` hoặc attribute về deployment environment, trong Tempo/Explore. Muốn từ log nhảy tới trace phải có **trace ID thực** và liên kết/correlation cùng đúng Tempo UID, tenant và quyền truy vấn. Biến dashboard không tự tạo trace.

## 9. Multi-value và Include All: cùng lựa chọn, khác ý nghĩa

### 9.1. Khi chọn nhiều services

Nếu bật **Multi-value** ở biến service, người dùng chọn `checkout` và `payments`:

| Query/visualization | Kết quả | Cách ghi rõ |
|---|---|---|
| `sum(rate(...))` trong Stat | Tổng req/s của cả hai services | “Selected services — Total RPS” |
| `sum by (service) (rate(...))` trong Time series | Hai đường req/s tách biệt | Legend theo service |
| `sum by (environment, service)` | Đường theo từng môi trường/service | Legend environment/service |
| p95 với buckets gộp tất cả | Một p95 của tập requests đã gộp | “Combined p95 for selected services” |
| p95 giữ `sum by(environment,service,le)` | p95 riêng từng service | “p95 by service” |

Không bật multi-select chỉ vì UI cho phép: **mọi panel phải diễn giải selection nhất quán**. Một Stat tên “Checkout p95” mà lại tính p95 của nhiều services là sai về mặt truyền đạt.

### 9.2. Exact matcher khác regex matcher

Với single selection, matcher `service="checkout"` đơn giản. Với multi-value, Grafana có thể nội suy thành regex nhiều lựa chọn. Nên viết:

~~~promql
http_requests_total{service=~"${service:regex}"}
~~~

thay vì cố dùng exact matcher `service="$service"` cho nhiều giá trị. Formatter `:regex` được thiết kế để escape ký tự regex khi cần. Ví dụ service `api.v2` chứa dấu chấm; nếu tự ghép regex chưa escape, dấu chấm có thể match ký tự bất kỳ và chọn sai series. **Kiểm tra query đã nội suy** khi labels có dấu chấm, dấu cộng hoặc ký tự đặc biệt.

### 9.3. Include All là một lựa chọn, không phải cam kết dữ liệu đầy đủ

**Include All option** có thể mở rộng các options đã được variable query trả về hoặc dùng **Custom all value** được khai báo. Trong bối cảnh regex, giá trị All kiểu `.*` có thể match nhiều label, nhưng:

- Chỉ có ý nghĩa khi query dùng **regex matcher** phù hợp; SQL và các backend khác có cú pháp khác.
- Tập options từ Query variable có thể thiếu service không ingest metric, bị giới hạn bởi source hoặc điều kiện query.
- `.*` có thể match cả **giá trị nhãn rỗng**; trong PromQL, một số matcher khớp chuỗi rỗng có thể chọn cả series thiếu label tương ứng. Không tự coi đó là “tất cả service đã instrument”.
- Bật All không trao quyền xem tất cả tenants; quyền truy cập luôn do backend/Grafana quyết định.

Trên môi trường thật, sau khi bật All hãy mở **Query inspector** kiểm tra biểu thức cuối và kiểm tra số series/chi phí. Không sao chép Custom all value `.*` sang SQL mà không định nghĩa lại ý nghĩa và phương pháp nội suy.

### 9.4. Hiệu năng khi All quá rộng

Một dashboard mở với `environment=All` và `service=All` có thể truy vấn hàng nghìn series và log streams, tạo tải lớn. Nên đặt **mặc định hẹp**, time range hợp lý, chỉ bật All khi người xem cần, tổng hợp theo các labels hữu ích và hạn chế refresh dày. Với panels lặp lại theo service, All có thể khiến số panels/query tăng mạnh.

## 10. Data source variables và đồng bộ nhiều backend

Giả sử mỗi môi trường có Prometheus, Loki và Tempo riêng:

~~~text
prod:    Prometheus Prod | Loki Prod | Tempo Prod
staging: Prometheus Staging | Loki Staging | Tempo Staging
~~~

Cách tổ chức có thể gồm:

1. **Một data source chung** cho từng loại backend, có label `environment`/tenant phù hợp và quyền truy vấn do backend kiểm soát.
2. **Data source variable** cho Prometheus và một biến riêng cho Loki khi mỗi môi trường dùng endpoint khác; cần kiểm tra ba lựa chọn tương ứng môi trường.
3. **Dashboard riêng theo ranh giới quyền/tenant** nhưng cùng một template/provisioning để tránh nhân bản thủ công, nếu chính sách bảo mật không cho phép dùng chung nguồn.

**Không giả định** chọn `environment=prod` ở Custom variable tự đổi Data source variable từ staging sang prod. Hai biến không có logic ánh xạ mặc định nếu chưa được định nghĩa và kiểm thử. Khi metrics sản xuất được so với logs staging, người điều tra có thể kết luận sai về nguyên nhân sự cố.

Data source UID cần ổn định trong dashboard JSON/provisioning và liên kết phù hợp, nhưng **UID là định danh nguồn**, không phải công cụ đảm bảo dữ liệu có cùng schema giữa các môi trường. Nếu chuyển nguồn mà các metrics/labels khác nhau, cùng một query có thể trả No data.

## 11. Refresh, default value, links và panel repeat

### 11.1. Refresh của Query variables

Một Query variable có thể làm mới options khi dashboard load hoặc khi time range đổi, theo lựa chọn **Refresh** và khả năng plugin. Với biến phụ thuộc, Grafana có thể nhận biết truy vấn chứa variable cha và cập nhật options khi biến cha đổi.

Hãy kiểm tra ba tình huống: (1) tải dashboard lần đầu, (2) đổi environment, (3) đổi time range. **Panel refresh** và **variable options refresh** không nhất thiết là một hành động. Một số API label values trả metadata còn sót lại từ quá khứ; service đã xóa có thể vẫn có trong danh sách.

### 11.2. Mặc định đúng giúp tránh dashboard tốn tài nguyên

Chọn mặc định `environment=prod` hay `staging` tùy mục tiêu và quyền của người xem, nhưng cần **hiện rõ phạm vi**. Chọn một service có dữ liệu để kiểm thử thay vì tự bật All trên toàn production. Khi một lựa chọn cũ không còn hợp lệ sau deploy, hãy xem current selection và xử lý trường hợp danh sách trống một cách minh bạch.

### 11.3. Truyền variables qua URL

Grafana thường nhận tham số URL dạng **`var-<name>=<value>`**. Ví dụ cấu trúc:

~~~text
/d/<dashboard-uid>/<dashboard-slug>?var-environment=prod&var-service=checkout
~~~

Khi mở link, dashboard có thể chọn các values tương ứng nếu biến và quyền hợp lệ. Đối với data links giữa dashboards, nên mang theo **time range** (ví dụ `from`/`to`) và biến service/environment theo cơ chế mà phiên bản hỗ trợ. Built-in variables `${__from}` và `${__to}` trong Grafana có thể giúp liên kết khoảng thời gian (giá trị epoch milliseconds mặc định khi dùng dạng số).

**Lưu ý:** query string không phải nơi chứa token, password hoặc dữ liệu cá nhân. Người dùng có thể sửa giá trị `var-environment` trong URL; vì vậy **URL variables không phải biện pháp bảo mật**.

### 11.4. Panel repeat khác với query chọn nhiều service

| Nhu cầu | Thiết kế thường hợp lý |
|---|---|
| Một đồ thị so 5 services | Multi-select và `sum by (service)` |
| Một Stat tổng toàn selection | Multi-select và `sum(...)`, tên ghi rõ tổng |
| Mỗi service cần một nhóm panels giống nhau | **Repeat panels/rows** nếu phiên bản hỗ trợ |
| So bảng 30 services | Table hoặc Bar gauge, không nhất thiết repeat 30 Stat |

Repeat tạo những phiên bản hiển thị của cùng panel theo variable selection, **không** tạo 30 file dashboard khác nhau. Tuy nhiên số panels/queries được gửi có thể tăng lớn khi chọn All; phải kiểm thử hiệu năng trước khi triển khai production.

### 11.5. Variables khi dùng dashboard JSON/provisioning

Variable definitions thường nằm trong phần **templating** của dashboard JSON. Khi đổi tên kỹ thuật `service` thành `application`, những query, title và URL `var-service=...` có thể hỏng. Giữ tên biến ổn định hoặc sửa **tất cả** nơi tham chiếu; kiểm thử URL cũ và các bản provisioning cho môi trường khác nhau.

## 12. Variables không phải ranh giới phân quyền

Một dashboard chỉ hiển thị option `staging` **không** đồng nghĩa người dùng không đọc được `prod` nếu backend credentials của họ cho phép query production. Ẩn variable, lọc danh sách options hoặc đặt giá trị mặc định **không phải** kiểm soát truy cập.

Biện pháp đúng tùy kiến trúc:

- **Grafana RBAC**, quyền dashboard/folder và **data source permissions** khi edition/phiên bản hỗ trợ.
- Phân quyền ngay ở **Prometheus-compatible backend, Loki/Tempo tenant, SQL database**, credentials và network access.
- Không đưa labels, logs hoặc URL chứa thông tin nhạy cảm vào dashboard cho người không được phép.
- Kiểm thử cùng queries bằng tài khoản **Viewer** hoặc vai trò thực, không chỉ Admin.

**Text box variable** cho phép nhập tự do nên đặc biệt cần lưu ý regex escaping, SQL quoting và query cost. Không tạo quyền truy vấn rộng rồi kỳ vọng dropdown biến sẽ tự hạn chế quyền. Một biến `environment` có thể giúp chọn đúng tập dữ liệu, **không quyết định người nào được xem tập đó**.

## 13. Chẩn đoán khi variable không hoạt động

### 13.1. Quy trình kiểm tra

~~~mermaid
flowchart TD
    A[Đổi environment/service] --> B{Options ở dropdown đúng?}
    B -->|Không| C[Kiểm tra variable query,<br/>data source, labels, refresh]
    B -->|Có| D{Panel có đổi dữ liệu?}
    D -->|Không| E[Kiểm tra query tham chiếu variable]
    D -->|Có nhưng No data| F[Kiểm tra matcher, formatter,<br/>All, time range, data ingest]
    C --> G[Inspect query đã nội suy]
    E --> G
    F --> G
    G --> H[So Explore, UID và quyền backend]
    H --> I[Kiểm chứng metrics/logs/traces cùng ngữ cảnh]
~~~

Các bước:

1. Xem **current values** của `environment` và `service`.
2. Trong variable editor, xem **Preview of values** và query definition của service có tham chiếu environment hay không.
3. Mở panel query editor: còn filter cố định `environment="prod"` không? Có typo `$services` thay vì `$service` không?
4. Mở **Query inspector** hoặc chức năng Inspect tương đương để xem expression **sau nội suy**, data source, time range, error.
5. Thử query cụ thể không dùng biến trong **Explore**, với đúng environment/service/time range.
6. Kiểm tra multi/All, regex escaping, khác biệt labels `service` và `service_name`.
7. Nếu Prometheus có dữ liệu mà Loki không có, kiểm tra pipeline ingest, data source UID, tenant và timestamp trước khi kết luận xảy ra lỗi ứng dụng.

### 13.2. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách sửa |
|---|---|---|
| Đổi `environment` nhưng panel không đổi | Query còn giá trị cố định, không dùng biến | Nội suy biến vào đúng label matcher |
| Chọn staging mà service options vẫn của prod | Biến service không phụ thuộc environment hoặc chưa refresh | Kiểm tra query phụ thuộc và Preview |
| Multi-select tạo No data | Query dùng exact matcher hoặc quoting sai | Dùng `=~"${service:regex}"` và kiểm tra query thực |
| All quá chậm | Regex chọn nhiều series/log streams, nhiều panels | Thu hẹp mặc định, time range, query aggregation |
| Series prod và staging bị gộp chung | `sum by(service)` đã bỏ label environment | Giữ `sum by(environment,service)` |
| Stat tổng hai services bị gọi là “Checkout” | Tên panel không phản ánh selection | Đổi title/description hoặc tách series |
| HTTP 5xx % bất thường khi multi-select | Tử số/mẫu số không cùng scope hoặc đơn vị % sai | So selectors, group labels, ratio calculation |
| Logs rỗng dù metrics có | Loki dùng `service_name` hoặc backend khác | Kiểm tra nhãn thực, source UID và tenant |
| URL cũ không chọn được service | Tên biến thay đổi hoặc option cũ không hợp lệ | Kiểm tra `var-service`, default và liên kết |
| Service không có trong dropdown | Không ingest metric dùng cho variable query | Chọn metric phù hợp hoặc nguồn discovery khác |
| Dropdown chứa service đã xóa | Label values từ dữ liệu lịch sử hoặc cache | Xem refresh và thời gian options query |
| Viewer khác Admin | Quyền data source/backend/tenant khác | Kiểm tra RBAC và credentials thực tế |
| Query SQL lỗi khi chọn 2 values | Chưa dùng `IN`/formatter phù hợp | Xem Generated SQL, dùng `:sqlstring` nếu plugin hỗ trợ |
| Link Tempo trỏ staging khi xem prod | Data source biến nguồn không đồng bộ | Kiểm tra UID, link target và trace context |

**Đừng đồng nhất No data với giá trị 0.** Service chưa gửi metric trong 5 phút khác với service có metric hợp lệ với tốc độ request bằng 0. Nếu variable query không có options, kiểm tra scope và ingestion thay vì tự điền `All` để che lỗi.

## 14. Lab tích hợp: một dashboard cho nhiều service/môi trường

### 14.1. Mục tiêu

Xây một dashboard `Service Health — Variables Lab` có:

- Dropdown **Environment**: `prod`, `staging`.
- Dropdown **Service**: Query variable phụ thuộc Environment; có thể chọn nhiều values.
- Time series **request rate theo service**.
- Time series **HTTP 5xx % theo service**.
- Time series **p95 latency** nếu có histogram.
- Logs panel hoặc liên kết **Explore Loki** nếu có dữ liệu; đường tới **Tempo** nếu có trace ID.

### 14.2. Các bước xây

1. Trong Explore, xác nhận Prometheus có đúng metric và labels; kiểm tra Loki/Tempo nếu sẽ dùng.
2. Tạo Custom variable `environment` và Query variable `service` theo mục 5–6.
3. Thử chuyển environment để xác nhận danh sách service thay đổi.
4. Tạo panels bằng queries ở mục 7, dùng **group by(environment, service)** để tách series khi chọn nhiều values.
5. Đặt legend hiển thị hai nhãn, đơn vị req/s, Percent (0–100), seconds cho đúng từng query.
6. Nếu có Loki, dùng LogQL ở mục 8 và time range tương ứng; nếu thiếu log, hiện No data chứ không tráo source.
7. Tạo data link/drilldown và xác nhận giữ service/environment/time range khi mở.
8. Lưu dashboard; reload rồi thử dưới vai trò Viewer.

### 14.3. Ma trận kiểm thử bắt buộc

| Current selection | Kết quả cần xác minh |
|---|---|
| `prod` + `checkout` | Panels/truy vấn theo checkout production |
| `prod` + `payments` | Không còn bộ lọc checkout; label dịch vụ đổi |
| `staging` + `checkout` | Query thực và danh sách options chuyển staging |
| `staging` + `payments` nếu không có dữ liệu | No data/không có option, không dùng ngầm production |
| `prod` + `checkout, payments` | Hai services được phân nhóm; tổng selection nếu có phải ghi rõ |
| Reload hoặc URL mang `var-service=checkout` | Selection còn hợp lệ, links hoạt động đúng |

Khi production và staging có data source riêng, thêm bước xác minh **Prometheus, Loki và Tempo cùng môi trường**. Mở Query inspector để kiểm tra biểu thức, UID, số series và time range. Không dùng số liệu giả định làm căn cứ kết luận sự cố.

### 14.4. Ghi nhận kết quả

Một biên bản thử nghiệm đủ tái hiện có thể ghi:

~~~text
Dashboard: Service Health — Variables Lab
Environment: prod
Service selection: checkout, payments
Time range (UTC): 2026-12-08T03:00:00Z to 2026-12-08T03:30:00Z
Prometheus data source: tên/UID thực được dùng
Loki/Tempo data sources: tên/UID thực nếu có
PromQL: query đã nội suy kiểm tra qua Query inspector
Kết quả: số series, đơn vị, có/không có No data, links được thử
~~~

Đây là **mẫu ghi nhận**, không phải kết quả thực của lab. Khi gửi ticket, loại bỏ URL nội bộ, credentials, logs nhạy cảm và các trace IDs không được phép chia sẻ.

## 15. Bài tập tự kiểm tra

### Bài tập A — Dropdown đã tạo nhưng panel bất biến

Panel dùng:

~~~promql
sum(rate(http_requests_total{environment="prod"}[5m]))
~~~

Trong dashboard đã có variable `environment`. Vì sao người dùng chọn staging nhưng vẫn thấy dữ liệu prod? Hãy viết cách sửa.

**Đáp án định hướng:** query vẫn hard-code môi trường; dùng `environment=~"${environment:regex}"` trong matcher (sau khi xác nhận nhãn dữ liệu) và kiểm tra biểu thức nội suy.

### Bài tập B — Tại sao cần chained variable?

`payments` chỉ có ở prod; `checkout` có cả prod lẫn staging. Người xem đang chọn prod/payments rồi đổi environment sang staging.

**Câu hỏi:** nếu service options không refresh, điều gì có thể xảy ra?

**Đáp án định hướng:** query có thể trả No data vì service không tồn tại trong staging; thậm chí người xem hiểu sai selection. Variable service cần phụ thuộc environment và xử lý lựa chọn cũ không hợp lệ.

### Bài tập C — Hai service và phép tổng

Một Stat dùng `sum(rate(...))` trên `service=checkout,payments`. Nó hiển thị 250 req/s. Có phải mỗi service xử lý 250 req/s không?

**Đáp án:** không. Đó là tổng của selection (nếu không đếm trùng). Dùng `sum by (service)` trong Time series hoặc bảng để xem riêng từng service.

### Bài tập D — Vì sao All không phải quyền?

Một Viewer chỉ có option staging trên dropdown nhưng cùng data source credentials cho phép truy vấn production. Việc ẩn prod khỏi dropdown đã đáp ứng kiểm soát tenant chưa?

**Đáp án:** chưa. Variable là UI, cần authorization và isolation tại backend/Grafana, kiểm thử vai trò Viewer thực.

### Bài tập E — Prometheus và Loki có tên nhãn khác

Metric dùng `service`, log stream dùng `service_name`. Có phải bắt buộc tạo hai dropdown khác nhau?

**Đáp án định hướng:** không. Có thể dùng chung giá trị variable `service`, với **đúng matcher riêng cho mỗi backend**, nếu values tương thích.

### Bài tập F — Lỗi với SQL multi-value

Người viết dùng `WHERE service = '$service'` nhưng variable service cho chọn ba values. Có thể sai ở đâu?

**Đáp án định hướng:** nhiều values không phải một chuỗi bằng đơn giản. Với PostgreSQL, dùng `IN (${service:sqlstring})` nếu plugin hỗ trợ; kiểm tra query nội suy, hành vi All và quyền.

### Bài tập G — Time range khác rate window

Dashboard là **Last 6 hours** còn PromQL dùng `rate(...[5m])`. Giải thích chức năng của hai khoảng và vì sao Stat lấy Last không phải tổng request trong 6 giờ.

**Đáp án định hướng:** 6 giờ là phạm vi dashboard; 5 phút là cửa sổ tính tốc độ tại mỗi điểm đánh giá. Last chọn điểm cuối của kết quả, không cộng mọi requests trong 6 giờ.

### Bài tập H — Đổi tên biến khi dashboard đã dùng lâu

Người quản trị đổi `service` thành `application` nhưng một link vẫn mang `var-service=checkout`. Dự đoán vấn đề.

**Đáp án định hướng:** query/link cũ có thể không chọn giá trị đúng hoặc báo lỗi; phải cập nhật đồng bộ các tham chiếu hoặc giữ tên variable ổn định.

### Checklist hoàn thành

- [ ] Tạo được variable `environment` và Query variable `service` phụ thuộc môi trường.
- [ ] Biết phân biệt định nghĩa biến và giá trị chọn với query sử dụng biến.
- [ ] Đặt đúng PromQL/LogQL matchers và formatter cho single/multi/All.
- [ ] Phân biệt Stat tổng nhiều services với Time series phân nhóm.
- [ ] Biết chọn Data source variable khi backend của các môi trường tách riêng.
- [ ] Kiểm tra labels thực tế của Prometheus/Loki, không giả định tên giống nhau.
- [ ] Hiểu refresh, mặc định, URL variables và giới hạn của panel repeat.
- [ ] Không dùng variable hoặc URL làm cơ chế phân quyền.
- [ ] Chẩn đoán được No data bằng Preview, Explore và Query inspector.
- [ ] Kiểm thử nhiều tổ hợp environment/service trước khi phát hành dashboard.

## 16. Tài liệu tham khảo chính thức

- [Grafana — Variables](https://grafana.com/docs/grafana/latest/dashboards/variables/).
- [Grafana — Add and manage variables](https://grafana.com/docs/grafana/latest/dashboards/variables/add-template-variables/).
- [Grafana — Variable syntax](https://grafana.com/docs/grafana/latest/dashboards/variables/variable-syntax/).
- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/).
- [Grafana — Loki template variables](https://grafana.com/docs/grafana/latest/datasources/loki/template-variables/).
- [Grafana — PostgreSQL data source](https://grafana.com/docs/grafana/latest/datasources/postgres/).
- [Grafana — Dashboard links](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/manage-dashboard-links/).
- [Grafana — Query inspector](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/).
- [Grafana — Manage dashboard permissions](https://grafana.com/docs/grafana/latest/administration/user-management/manage-dashboard-permissions/).
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/).

**Ghi nhớ:** variables giúp **một dashboard phục vụ nhiều service và environment** bằng cách nội suy tham số vào truy vấn, titles và links. Thiết kế đúng cần có **nhãn dữ liệu nhất quán**, các biến phụ thuộc hợp lý, cú pháp multi/All chính xác, quản lý data source phù hợp và cách ghi rõ phạm vi của từng con số. Variable không tạo telemetry và **không phải cơ chế phân quyền**: mọi kết luận về sự cố cần được kiểm chứng bằng Explore, metrics, logs và traces trong đúng môi trường.
