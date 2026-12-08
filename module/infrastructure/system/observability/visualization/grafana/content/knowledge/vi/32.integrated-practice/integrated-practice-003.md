# Thêm biến môi trường, dịch vụ và instance có quan hệ phụ thuộc

## 1. Mục tiêu: chọn một môi trường rồi thu hẹp đúng dịch vụ và instance

Trong chương **Thực hành tổng hợp** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học xây dựng dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc datasource tương thích. Một dashboard vận hành thường cần lọc theo nhiều cấp: người xem chọn môi trường trước, sau đó chọn service thuộc môi trường đó, rồi chọn instance đang chạy service.

Bài thực hành này tạo chuỗi biến phụ thuộc:

\[
\text{environment} \rightarrow \text{service} \rightarrow \text{instance}
\]

Khi người xem đổi `environment`, danh sách `service` phải được truy vấn lại trong phạm vi môi trường mới. Khi `service` đổi, danh sách `instance` phải được thu hẹp tương ứng. Các panel metrics dùng cùng bộ lọc để không vô tình trộn staging với production hoặc hiển thị instance của một service khác.

**Kết quả cần đạt:**

- Biến `environment` liệt kê các môi trường có telemetry.
- Biến `service` chỉ liệt kê service thuộc environment đã chọn.
- Biến `instance` chỉ liệt kê instance/target thuộc environment và service đã chọn.
- Các biến hỗ trợ chọn một, nhiều giá trị và `All` theo cấu hình có chủ đích.
- Các panel Prometheus sử dụng đúng selector đã nội suy.
- Khi đổi biến cha, biến con được làm mới và không giữ một lựa chọn không còn hợp lệ.
- `No data`, target down và metric chưa tồn tại được phân biệt rõ.
- Dashboard có thể được chia sẻ bằng URL và tái hiện được lựa chọn lọc.

Bài sử dụng Prometheus datasource và các labels minh họa `environment`, `service`, `instance`. Tên labels trong hệ thống thật có thể là `env`, `service_name`, `job`, `pod`, `cluster` hoặc tên khác. Hãy xác minh schema qua Explore trước khi cấu hình biến.

## 2. Mô hình dữ liệu và quan hệ phụ thuộc

### 2.1. Label schema minh họa

Giả sử Prometheus scrape các target và thu được các series:

~~~text
up{
  environment="staging",
  service="checkout",
  instance="checkout-7d8c9f-abc12:8080",
  job="checkout"
} 1

up{
  environment="staging",
  service="checkout",
  instance="checkout-7d8c9f-def34:8080",
  job="checkout"
} 1

up{
  environment="production",
  service="checkout",
  instance="checkout-6c4d8b-xyz89:8080",
  job="checkout"
} 1

up{
  environment="staging",
  service="inventory",
  instance="inventory-5f7d9c-uvw12:8080",
  job="inventory"
} 1
~~~

Metric `up` là metric scrape health do Prometheus tạo cho target. Nó thường hữu ích để khám phá các label của target kể cả khi ứng dụng không phát sinh request business. Khi scrape thất bại, series `up` có thể vẫn tồn tại với giá trị 0; nếu target không được discovery hoặc series đã biến mất, query có thể không trả series.

Không phải mọi Prometheus deployment đều có `environment` và `service` trên `up`. Các labels này thường cần được gắn qua scrape configuration, service discovery hoặc relabeling. Nếu target chỉ có `job` và `instance`, có thể dùng `job` làm service selector hoặc bổ sung labels ở tầng scrape theo quy ước của tổ chức.

### 2.2. Quan hệ cha–con

| Biến | Phụ thuộc vào | Nguồn khám phá | Ví dụ kết quả |
| --- | --- | --- | --- |
| `environment` | Không có | Các giá trị label environment | staging, production |
| `service` | `environment` | Service trong environment được chọn | checkout, inventory |
| `instance` | `environment`, `service` | Instance thuộc cặp environment/service | checkout pod A, checkout pod B |

Sơ đồ:

~~~mermaid
flowchart TD
  E[environment] --> S[service]
  S --> I[instance]
  E --> I
  E --> P[Prometheus panels]
  S --> P
  I --> P
~~~

`instance` ở đây là giá trị label do Prometheus scrape, thường là `host:port` hoặc target address. Nó không nhất thiết là Kubernetes pod name, VM ID hay một application replica ID ổn định. Nếu cần lựa chọn pod, dùng label `pod` khi instrumentation/relabeling thực sự cung cấp label đó.

### 2.3. Vì sao dùng `up` để khám phá options?

Nếu lấy danh sách service từ `http_requests_total`, service chưa có traffic hoặc chưa từng phát metric đó có thể không xuất hiện trong variable dropdown. `up` phản ánh target scrape và thường tồn tại độc lập với business traffic, nên phù hợp để khám phá environment/service/instance.

Tuy nhiên, `up` chỉ đại diện target được Prometheus scrape. Một service không được scrape, một service chỉ được instrument bằng OpenTelemetry ở backend khác hoặc một target chưa discovery sẽ không tự xuất hiện. Nếu dashboard kết hợp nhiều datasource, mỗi biến cần một nguồn khám phá phù hợp; không dùng danh sách Prometheus để giả định Loki/Tempo có đúng cùng population.

### 2.4. Kiểm tra labels trước khi tạo biến

Trong Grafana Explore, chọn Prometheus datasource và chạy:

~~~promql
count by (environment) (up)
~~~

Tiếp theo:

~~~promql
count by (environment, service) (up)
~~~

Và:

~~~promql
count by (environment, service, instance) (up)
~~~

Kết quả giúp xác minh label names, giá trị thực và số target. Nếu query báo `No data`, hãy thử `up` không selector, xem datasource UID/tenant, rồi kiểm tra Prometheus Targets. Không tạo variable theo một label chưa tồn tại.

## 3. Chuẩn bị dashboard và datasource

### 3.1. Tạo hoặc mở dashboard

1. Mở Grafana và chọn đúng organization/folder.
2. Tạo dashboard thử nghiệm, ví dụ `Application / Environment drilldown`.
3. Thêm Prometheus datasource đã được cấu hình và kiểm tra kết nối.
4. Ghi lại datasource UID; trong ví dụ dùng `prom-main`.
5. Chọn time range có dữ liệu và refresh phù hợp với scrape interval.
6. Mở Explore để xác nhận các query ở phần 2 trả series.

Không dùng URL `localhost` một cách máy móc trong datasource server-side proxy. URL phải truy cập được từ nơi Grafana server chạy. Nếu datasource được quản lý qua provisioning, hãy giữ UID và cấu hình theo nguồn chân lý của môi trường.

### 3.2. Kiểm tra metric và label schema

Trong ví dụ này, các panel dùng:

| Metric | Loại | Labels giả định | Mục đích |
| --- | --- | --- | --- |
| `up` | Gauge do Prometheus tạo | environment, service, instance, job | Khám phá options và target health |
| `http_requests_total` | Counter | environment, service, instance, code | Request rate và error ratio |
| `process_cpu_seconds_total` | Counter | environment, service, instance | CPU time nếu exporter cung cấp |
| `process_resident_memory_bytes` | Gauge | environment, service, instance | Resident memory nếu exporter cung cấp |

Tên metrics và labels là fixture. Nếu ứng dụng export `http_server_requests_total`, `status_code`, `service_name` hoặc resource attributes được map theo tên khác, sửa selector theo dữ liệu thật.

### 3.3. Chọn một datasource thống nhất cho variable chain

Ba biến trong bài đều dùng Prometheus datasource `prom-main`. Điều này giữ logic phụ thuộc trong cùng một label model. Nếu biến service dùng datasource A nhưng instance dùng datasource B, cần bảo đảm hai nguồn có cùng label values, environment boundaries và quyền truy cập; nếu không, dropdown có thể đưa ra lựa chọn mà panel không thể query.

Với dashboard đa nguồn, có thể dùng một chuỗi variables riêng cho từng backend, nhưng cần ghi rõ variable nào thuộc Prometheus, Loki hay Tempo. Biến toàn cục `environment` không tự bảo đảm các datasource áp dụng cùng tenant hoặc cùng quy tắc phân quyền.

## 4. Tạo biến `environment`

### 4.1. Cấu hình trong Dashboard settings

Mở **Dashboard settings → Variables → Add variable** (tên menu thay đổi theo Grafana version), đặt:

| Thuộc tính | Giá trị minh họa |
| --- | --- |
| Name | `environment` |
| Type | Query |
| Data source | Prometheus / `prom-main` |
| Query type | Label values hoặc Classic query tương đương |
| Metric | `up` |
| Label | `environment` |
| Multi-value | Bật nếu cần chọn nhiều môi trường |
| Include All option | Bật nếu dashboard hỗ trợ tổng hợp nhiều môi trường |
| Custom all value | `.*` |
| Refresh | On dashboard load |
| Sort | Alphabetical (ascending) |

Với Prometheus variable query dạng classic, biểu thức khám phá tương đương:

~~~text
label_values(up, environment)
~~~

`label_values()` trong phần này là cú pháp variable query của Grafana Prometheus datasource, không phải PromQL function để chạy như một expression thông thường trong Prometheus HTTP query API. Một số Grafana version cung cấp query editor dạng mới với lựa chọn Label values và các trường metric/label thay vì yêu cầu gõ nguyên văn cú pháp classic.

### 4.2. Multi-value và All

Nếu bật Multi-value, người xem có thể chọn `staging` và `production`. Nếu bật Include All, Grafana có thể tạo lựa chọn All. Đặt custom All value thành `.*` để dùng trong Prometheus regex matcher:

~~~promql
up{environment=~"${environment:regex}"}
~~~

Dùng `=~` khi variable có thể chứa nhiều giá trị hoặc All. Không dùng `environment="$environment"` cho một variable multi-value/All theo cách mặc định, vì chuỗi được nội suy có thể là regex nhiều giá trị chứ không phải một label value đơn.

Nếu tổ chức không cho phép xem đồng thời nhiều môi trường, tắt Multi-value/All hoặc áp dụng RBAC/tenant restrictions ở datasource/backend. Ẩn một option trong dashboard không thay thế kiểm soát truy cập dữ liệu.

### 4.3. Giá trị mặc định và lựa chọn đầu tiên

Chọn default phù hợp, ví dụ `staging` cho dashboard thử nghiệm. Tránh đặt All làm mặc định trên dashboard có nhiều tenants hoặc cardinality lớn nếu query có thể trở nên nặng. Nếu cần mở dashboard theo environment cụ thể, có thể dùng URL variable parameter do Grafana hỗ trợ, nhưng cần kiểm tra giá trị có hợp lệ và user có quyền xem hay không.

## 5. Tạo biến `service` phụ thuộc `environment`

### 5.1. Đặt biến sau biến cha

Thêm Query variable thứ hai:

| Thuộc tính | Giá trị minh họa |
| --- | --- |
| Name | `service` |
| Type | Query |
| Data source | Prometheus / `prom-main` |
| Query type | Label values |
| Metric | `up` |
| Label | `service` |
| Multi-value | Theo nhu cầu |
| Include All option | Theo nhu cầu |
| Custom all value | `.*` |
| Refresh | On dashboard load |
| Sort | Alphabetical (ascending) |

Classic query có filter environment:

~~~text
label_values(
  up{environment=~"${environment:regex}"},
  service
)
~~~

Biến `service` tham chiếu `${environment:regex}`. Khi `environment=staging`, options chỉ gồm services có `up` series trong staging. Khi người xem đổi environment, Grafana cần refresh variable phụ thuộc để options của service phản ánh môi trường mới.

### 5.2. Thứ tự biến

Trong danh sách Dashboard variables, sắp xếp:

1. `environment`
2. `service`
3. `instance`

Biến cha cần được xác định trước biến con để truy vấn con có giá trị. Với query variables có dependency, cấu hình Refresh **On dashboard load** và kiểm tra hành vi refresh của đúng Grafana version khi cha thay đổi. Không chọn `Never` cho một variable con cần cập nhật theo biến cha.

### 5.3. Service có thể là `job` thay vì `service`

Nếu Prometheus không có label `service` nhưng có label `job`, có thể dùng:

~~~text
label_values(
  up{environment=~"${environment:regex}"},
  job
)
~~~

Sau đó, panel query phải lọc theo `job` thay vì `service`. Không tạo một biến tên `service` nhưng query thực tế trả job có semantics khác mà không giải thích. Nếu một service có nhiều jobs, cần quyết định dropdown hiển thị logical service hay scrape job.

### 5.4. Khi environment đổi, lựa chọn service cũ phải được xử lý

Ví dụ người dùng đang chọn `service=inventory` trong `staging`, sau đó đổi environment sang `production`, nơi inventory không tồn tại. Dashboard phải refresh options và bỏ/reset lựa chọn service không hợp lệ theo hành vi variable của phiên bản đang dùng. Nếu URL hoặc saved dashboard state vẫn giữ một giá trị cũ, query có thể trả No Data; đó là tình huống cần test, không được mặc định là variable chain đã cập nhật đúng.

## 6. Tạo biến `instance` phụ thuộc `environment` và `service`

### 6.1. Cấu hình biến

Thêm Query variable thứ ba:

| Thuộc tính | Giá trị minh họa |
| --- | --- |
| Name | `instance` |
| Type | Query |
| Data source | Prometheus / `prom-main` |
| Query type | Label values |
| Metric | `up` |
| Label | `instance` |
| Multi-value | Bật nếu cần so sánh nhiều instances |
| Include All option | Bật nếu cần tổng hợp mọi instance của service |
| Custom all value | `.*` |
| Refresh | On dashboard load |
| Sort | Alphabetical (ascending) |

Classic query:

~~~text
label_values(
  up{
    environment=~"${environment:regex}",
    service=~"${service:regex}"
  },
  instance
)
~~~

Variable `instance` phụ thuộc đồng thời hai biến cha. Nó chỉ liệt kê targets trong environment và service đã chọn, với điều kiện các labels này thực sự tồn tại trên metric `up`.

### 6.2. Quan hệ phụ thuộc đầy đủ

~~~mermaid
flowchart TD
  E[environment variable] -->|lọc options| S[service variable]
  E -->|lọc options| I[instance variable]
  S -->|lọc options| I
  E -->|selector| Q[Dashboard panels]
  S -->|selector| Q
  I -->|selector| Q
~~~

### 6.3. All ở biến cha và biến con

Nếu `environment=All`, custom value `.*` làm query service tìm trên mọi environment mà user được phép truy vấn. Nếu `service=All`, query instance tìm mọi instances trong các services thuộc environment đang chọn. Khi cả ba đều All, panel có thể trả nhiều series.

Đặt giới hạn ở backend và dashboard:

- Giữ selector environment/cluster/tenant nếu cần cách ly.
- Không để All vượt qua tenant boundary.
- Hạn chế instance multi-value nếu số targets rất lớn.
- Dùng `up` hoặc một metric ổn định để khám phá options.
- Xem query inspector và số series trả về khi All được chọn.

### 6.4. `instance` có thể thay đổi thường xuyên

Kubernetes pod names thường thay đổi sau rollout/reschedule. Một URL dashboard lưu `instance=checkout-7d8c9f-abc12:8080` có thể không còn hợp lệ sau khi pod bị thay thế. Nếu người dùng cần một lựa chọn bền hơn, cân nhắc label ổn định như `cluster`, `namespace`, `workload` hoặc `deployment`, rồi dùng `instance` chỉ cho drilldown tạm thời.

## 7. Dùng ba biến trong các panel Prometheus

### 7.1. Request rate theo service

Tạo Time series panel tên **Request rate**. Dùng query:

~~~promql
sum by (environment, service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service=~"${service:regex}",
      instance=~"${instance:regex}"
    }[$__rate_interval]
  )
)
~~~

Cấu hình panel:

- Unit: requests/sec.
- Legend: environment, service.
- Tooltip: All series nếu cần so sánh nhiều service.
- Min interval: phù hợp scrape interval và dashboard range.
- Query type: Range.

Vì query aggregate theo environment/service, khi chọn All instances, requests của các instances được cộng lại thành request rate của service. Nếu cần nhìn từng instance, đổi grouping thành `sum by (environment, service, instance)`. Không bỏ instance khỏi selector nếu muốn dropdown instance thực sự tác động tới panel.

### 7.2. Error ratio 5xx

Tạo panel **HTTP 5xx ratio**:

~~~promql
sum by (environment, service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service=~"${service:regex}",
      instance=~"${instance:regex}",
      code=~"5.."
    }[$__rate_interval]
  )
)
/
sum by (environment, service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service=~"${service:regex}",
      instance=~"${instance:regex}"
    }[$__rate_interval]
  )
)
~~~

Đặt Unit **Percent (0.0–1.0)** vì query trả ratio từ 0 đến 1. Ví dụ raw value `0.025` hiển thị thành `2.5%`. Không nhân thêm 100 nếu đã dùng Unit này.

Nếu series 5xx chưa từng được tạo, numerator có thể empty trong khi denominator vẫn có traffic. Có thể thiết kế zero fallback theo population có traffic như ví dụ ở bài chẩn đoán missing series; phải giữ điều kiện target health để không biến scrape failure thành zero errors.

### 7.3. Instance health

Tạo panel **Target health**:

~~~promql
up{
  environment=~"${environment:regex}",
  service=~"${service:regex}",
  instance=~"${instance:regex}"
}
~~~

Đặt visualization Stat hoặc State timeline tùy mục tiêu. Giá trị 1 nghĩa scrape thành công tại sample; 0 nghĩa target scrape thất bại. Không có series nghĩa target có thể chưa được discovery, đã stale hoặc selector không khớp. Không diễn giải missing series thành trạng thái khỏe.

Đối với panel theo instance, legend có thể là `{{instance}}` nếu Grafana version hỗ trợ label formatting tương ứng. Nếu legend template khác, chọn field/label phù hợp trong panel editor.

### 7.4. CPU usage theo instance

Nếu metric process CPU counter tồn tại, query minh họa:

~~~promql
sum by (environment, service, instance) (
  rate(
    process_cpu_seconds_total{
      environment=~"${environment:regex}",
      service=~"${service:regex}",
      instance=~"${instance:regex}"
    }[$__rate_interval]
  )
)
~~~

Rate của process CPU seconds thường biểu thị số CPU cores đang tiêu thụ trung bình trong cửa sổ rate (ví dụ 0,5 tương đương khoảng nửa core). Đây không phải phần trăm CPU của node. Để tính utilization percentage, cần một denominator capacity phù hợp (container limit, cgroup quota hoặc host CPU count) và cùng phạm vi đo. Không gắn Unit Percent trực tiếp cho giá trị cores.

### 7.5. Memory theo instance

~~~promql
process_resident_memory_bytes{
  environment=~"${environment:regex}",
  service=~"${service:regex}",
  instance=~"${instance:regex}"
}
~~~

Đặt Unit bytes/IEC bytes theo convention dashboard. Metric này chỉ có nếu exporter/process instrumentation phát nó. Nếu không có, dùng metric memory đúng của container/runtime và ghi rõ ý nghĩa: working set, RSS, heap used hay memory limit. Không thay bằng một metric tên gần giống mà không kiểm tra.

### 7.6. Một panel tổng quan và một panel drilldown

Thiết kế thực tế thường có hai cấp:

- **Overview:** environment và service, không filter instance cụ thể hoặc để instance All; hiển thị request rate, error ratio, latency và availability.
- **Drilldown:** khi chọn một instance, hiển thị target health, CPU, memory và request rate theo instance.

Đừng để tất cả panels luôn group theo instance nếu dashboard cần tổng quan service; điều đó làm tăng số series và khó đọc khi All được chọn. Có thể tạo hai panels hoặc hai dashboard khác nhau theo grain.

## 8. Hành vi refresh, lựa chọn cũ và URL variables

### 8.1. Khi biến cha thay đổi

Chuỗi phụ thuộc chỉ đáng tin nếu options của biến con được cập nhật đúng. Test các tình huống:

1. Chọn environment staging.
2. Chọn service checkout.
3. Chọn instance checkout pod A.
4. Đổi environment sang production.
5. Xác nhận service options được truy vấn lại theo production.
6. Xác nhận instance options được truy vấn lại theo service đang hợp lệ trong production.
7. Nếu service checkout tồn tại ở production, lựa chọn service có thể còn hợp lệ nhưng instance phải đổi theo production.
8. Nếu service inventory không tồn tại ở production, không được tiếp tục dùng một instance inventory/staging cũ.

Grafana có thể giữ, reset hoặc chọn lại giá trị variable theo trạng thái/version và options hiện có. Vì vậy cần quan sát dropdown và query cuối, không chỉ thấy danh sách options mới rồi kết luận lựa chọn hiện tại cũng hợp lệ.

### 8.2. Refresh setting

Các query variables thường có lựa chọn Refresh như:

- **On dashboard load:** chạy lại khi dashboard load; phù hợp cho variable phụ thuộc variable khác trong các cấu hình thông dụng.
- **On time range change:** chạy lại khi time range thay đổi; hữu ích khi options phụ thuộc dữ liệu trong khoảng thời gian.

Với dependent variables, đặt biến con refresh theo dashboard load và giữ thứ tự cha trước con. Nếu danh sách cần phụ thuộc time range, có thể chọn On time range change, nhưng cần đánh giá thêm query cost và việc options thay đổi khi zoom. Tên lựa chọn có thể khác theo Grafana version.

### 8.3. Variable query có thể bị giới hạn theo time range

Một số query variable dùng label values toàn bộ series hiện có; một số query dựa trên metric/query result và refresh mode có thể chịu ảnh hưởng của time range. Nếu service mới chỉ có telemetry trong khoảng thời gian gần đây nhưng dashboard mở ở một range cũ, options có thể không như mong đợi.

Kiểm tra query variable riêng trong Explore/variable editor, thay đổi time range và xác minh danh sách options. Dùng `up` thường giảm phụ thuộc vào traffic business nhưng vẫn phụ thuộc scrape target và retention/staleness.

### 8.4. Chia sẻ lựa chọn qua URL

Grafana hỗ trợ truyền dashboard variables qua URL query parameters theo quy ước `var-<variable-name>`. Ví dụ minh họa:

~~~text
/d/abcd1234/application-environment-drilldown?var-environment=staging&var-service=checkout&var-instance=checkout-7d8c9f-abc12%3A8080
~~~

Đường dẫn dashboard UID và slug trong ví dụ là giả định. Dùng chức năng Share/Copy link của chính dashboard để tạo URL đúng; đừng tự đoán UID hoặc encoding. Khi mở URL:

- Kiểm tra environment/service/instance được chọn đúng.
- Kiểm tra các biến con được refresh theo biến cha.
- Nếu instance không còn tồn tại, panel phải thể hiện No Data/target missing rõ ràng.
- Không đưa thông tin nhạy cảm vào variable value hoặc URL.
- URL không phải cơ chế cấp quyền; người mở vẫn cần quyền datasource và dashboard.

### 8.5. Lựa chọn All và URL nhiều giá trị

Khi variable bật Multi-value/All, Grafana có thể mã hóa nhiều giá trị trong URL theo cơ chế của phiên bản. Hãy dùng Share link được tạo từ UI để kiểm tra. Custom All value `.*` là regex nội bộ phục vụ matcher; nó không phải tên environment/service thật và không nên hiển thị như một lựa chọn business trong legend.

### 8.6. Biến ẩn và biến dùng chung

Có thể ẩn một biến kỹ thuật khỏi dashboard controls nếu nó chỉ hỗ trợ query khác, nhưng vẫn phải kiểm tra dependency và URL state. Không ẩn environment/service để giả vờ người dùng không thể đổi scope nếu URL vẫn cho phép override và datasource/backend không có tenant isolation.

## 9. Áp dụng biến vào Loki và Tempo

### 9.1. Không giả định label schema giống Prometheus

Prometheus target labels thường có `instance`, trong khi Loki có thể dùng `service_name`, `service`, `k8s_pod_name`, `namespace` hoặc resource-derived labels. Tempo trace resource attributes có thể dùng `service.name`, `deployment.environment.name`, `service.instance.id` hoặc mapping riêng. Vì thế ba biến toàn cục chỉ hoạt động trên Loki/Tempo nếu backend có fields tương ứng hoặc có mapping được xác nhận.

Tạo bảng mapping trước khi dùng chung variables:

| Ý nghĩa | Prometheus | Loki (ví dụ) | Tempo/OTel (ví dụ) |
| --- | --- | --- | --- |
| Environment | `environment` | `environment` hoặc `env` | `deployment.environment.name` |
| Service | `service` | `service_name` | `service.name` |
| Instance | `instance` | `instance` hoặc `k8s_pod_name` | `service.instance.id` |

Các tên trong cột Loki/Tempo là ví dụ, không phải mặc định cho mọi installation. Xác minh labels/attributes bằng Explore và cấu hình datasource trước khi liên kết.

### 9.2. Loki logs theo environment và service

Nếu Loki có stream labels `environment` và `service_name`, query ví dụ:

~~~logql
{environment=~"${environment:regex}", service_name=~"${service:regex}"}
|= "ERROR"
~~~

Nếu Loki có label instance tương ứng, có thể thêm:

~~~logql
{environment=~"${environment:regex}", service_name=~"${service:regex}", instance=~"${instance:regex}"}
|= "ERROR"
~~~

Không đưa mọi high-cardinality fields vào Loki stream labels chỉ để variable dropdown tiện lợi. Một số fields phù hợp để parse từ log body/structured metadata hơn là index thành stream labels. Khi label nằm trong JSON body, query selector đầu tiên không thể dùng nó như stream label; cần parser/filter theo cú pháp LogQL và kiểm tra hiệu năng.

### 9.3. Tempo traces theo resource attributes

Nếu Tempo lưu resource attributes theo OpenTelemetry semantic conventions, TraceQL selector minh họa:

~~~traceql
{
  resource.service.name = "checkout"
  && resource.deployment.environment.name = "staging"
}
~~~

Trong dashboard thực, thay literal bằng variables theo cú pháp interpolation được datasource/TraceQL editor của Grafana version hỗ trợ. Đừng giả định Prometheus regex variable formatting luôn là cú pháp đúng trong TraceQL; kiểm tra query cuối sau interpolation và escape string values. Nếu không chắc, dùng một variable query riêng hoặc link trace theo trace ID đã biết.

### 9.4. Instance correlation không phải lúc nào cũng một-một

Prometheus `instance` thường là scrape endpoint; Tempo `service.instance.id` là resource attribute do ứng dụng/Collector phát. Hai giá trị có thể khác nhau. Một pod có thể có nhiều scrape targets, hoặc một service instance có nhiều endpoints. Không lọc Tempo theo Prometheus instance nếu chưa xác nhận mapping.

Nếu cần correlation ổn định giữa metrics, logs và traces, ưu tiên attributes/resource labels được chuẩn hóa trong OpenTelemetry Collector hoặc telemetry pipeline. Ghi rõ mapping và test bằng một request thực có trace ID.

### 9.5. Data links và drilldown

Panel metrics có thể dùng data links để mở Explore với environment/service/instance tương ứng. Khi cấu hình:

- Chọn datasource đích đúng (Loki hoặc Tempo).
- Chuyển các variables cần thiết với URL encoding phù hợp.
- Không truyền Prometheus instance sang Tempo nếu chưa có mapping.
- Giữ time range hoặc timestamp context nếu link hỗ trợ.
- Kiểm tra quyền của người click và tenant đích.

Data link chỉ chuyển context; nó không bảo đảm log/trace đã được ingest, còn retention hoặc có sampling đầy đủ.

## 10. Trường hợp lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Environment dropdown rỗng | Không có label environment trên `up`, datasource sai hoặc không có scrape targets | Query `up`, xem labels và Targets |
| Service list không thay đổi khi đổi environment | Query variable không tham chiếu environment hoặc dependency/refresh sai | Mở variable editor, kiểm tra query và refresh |
| Instance list chứa instance từ service khác | Query instance thiếu selector service | Bổ sung service matcher và kiểm tra query cuối |
| Chọn environment mới nhưng service cũ còn | Saved/URL value cũ, child options chưa refresh hoặc giá trị còn hợp lệ | Reset child selection, reload và inspect |
| All trả quá nhiều series | Regex `.*`, thiếu scope/tenant hoặc cardinality cao | Thêm cluster/tenant/service filters, đo series count |
| Panel báo No Data nhưng dropdown có options | Options từ `up` nhưng metric business chưa có hoặc query panel labels sai | Query metric trực tiếp trong Explore |
| Instance health bằng 0 | Target scrape lỗi | Xem Prometheus Targets, scrape error và logs |
| Instance biến mất khỏi dropdown | Target discovery/retention/staleness hoặc label thay đổi | Kiểm tra service discovery, scrape config và time range |
| Service có nhiều job | Variable service dựa trên job nhưng dashboard hiểu là logical service | Thiết kế mapping service↔job rõ ràng |
| Loki panel rỗng | Loki labels khác Prometheus labels | Kiểm tra stream labels và query LogQL |
| Tempo panel không lọc được instance | OTel resource attribute khác Prometheus instance | Xem trace attributes và mapping |
| URL mở ra lựa chọn cũ | Query parameters ghi đè defaults | Kiểm tra `var-...` parameters và reset dashboard variables |
| Chỉ sai khi multi-value | Dùng `=` thay vì `=~`, sai regex formatting | Dùng `:regex` và inspect query cuối |
| Dropdown rất chậm | Label cardinality lớn, query scan rộng | Giới hạn metric/selector và giảm refresh |
| Đổi time range làm dropdown đổi | Variable refresh theo time range hoặc query result phụ thuộc range | Kiểm tra Refresh option và variable query |
| Panel trộn production/staging | Selector thiếu environment hoặc variable All vượt scope | Thêm environment matcher; kiểm tra RBAC/tenant |

### 10.1. Thứ tự điều tra

1. Kiểm tra datasource UID và quyền.
2. Chạy `up` không selector.
3. Kiểm tra labels thực tế và số series.
4. Kiểm tra query variable environment.
5. Kiểm tra query variable service có tham chiếu environment.
6. Kiểm tra query variable instance có tham chiếu environment và service.
7. Xác minh variable refresh và thứ tự khai báo.
8. Xem query cuối của panel trong Query Inspector.
9. Kiểm tra metric business có tồn tại và có labels khớp.
10. Kiểm tra Loki/Tempo schema mapping riêng.

Không sửa panel bằng cách xóa selector environment chỉ để có dữ liệu; điều đó có thể làm dashboard trộn dữ liệu giữa môi trường hoặc tenant.

## 11. Bài thực hành A — tạo chuỗi biến phụ thuộc trong Grafana

### 11.1. Bối cảnh

Một nhóm vận hành có ba môi trường: development, staging và production. Service checkout chạy ở cả staging và production; inventory chỉ chạy ở staging. Checkout có hai instances ở staging và một instance ở production.

Dữ liệu khám phá từ `up`:

| environment | service | instance | up |
| --- | --- | --- | ---: |
| development | checkout | checkout-dev-a:8080 | 1 |
| staging | checkout | checkout-stg-a:8080 | 1 |
| staging | checkout | checkout-stg-b:8080 | 1 |
| staging | inventory | inventory-stg-a:8080 | 1 |
| production | checkout | checkout-prod-a:8080 | 1 |

### 11.2. Nhiệm vụ

1. Tạo variable environment bằng label values trên `up`.
2. Bật Multi-value và Include All theo yêu cầu; custom All value là `.*`.
3. Tạo variable service phụ thuộc environment.
4. Tạo variable instance phụ thuộc environment và service.
5. Đặt thứ tự environment → service → instance.
6. Chọn staging, checkout; xác nhận instance có hai options.
7. Chọn staging, inventory; xác nhận instance chỉ có inventory-stg-a.
8. Chọn production, checkout; xác nhận chỉ có checkout-prod-a.
9. Chọn production, inventory; xác nhận danh sách instance rỗng/không có lựa chọn hợp lệ.
10. Chọn All ở environment và service; quan sát số lượng options và query cost.
11. Mở Query Inspector để xác minh panel selector đã nội suy đúng.
12. Dùng Share link, mở lại URL và xác nhận lựa chọn được khôi phục.

### 11.3. Kết quả mong đợi

- Environment options: development, staging, production.
- Service options trong staging: checkout, inventory.
- Service options trong production: checkout.
- Instance của staging/checkout: checkout-stg-a và checkout-stg-b.
- Instance của staging/inventory: inventory-stg-a.
- Instance của production/checkout: checkout-prod-a.
- Instance của production/inventory: không có series hợp lệ.

Nếu inventory/production vẫn hiện instance staging, query variable instance thiếu environment selector hoặc variable state chưa refresh. Nếu inventory biến mất khỏi service list trong staging, kiểm tra query variable service có dùng metric `up` và đúng label.

### 11.4. Tiêu chí đạt

Đạt khi mọi danh sách options khớp fixture, biến con cập nhật theo biến cha, All/multi-value có semantics rõ, panel dùng cùng filters và URL share tái hiện lựa chọn. Không đánh dấu PASS nếu chỉ tạo được dropdown mà chưa thử đổi environment/service.

## 12. Hoàn thiện dashboard tổng hợp

### 12.1. Panel latency p95

Nếu ứng dụng export classic histogram `http_request_duration_seconds_bucket`, tạo panel p95:

~~~promql
histogram_quantile(
  0.95,
  sum by (environment, service, le) (
    rate(
      http_request_duration_seconds_bucket{
        environment=~"${environment:regex}",
        service=~"${service:regex}",
        instance=~"${instance:regex}"
      }[$__rate_interval]
    )
  )
)
~~~

Giữ label `le` khi aggregate classic histogram buckets. Raw result có đơn vị seconds; chọn Unit seconds hoặc milliseconds tương ứng. Không lấy trung bình p95 từng instance để thay p95 toàn service. Nếu metric là native histogram, xác minh query support theo Prometheus version và schema thực tế.

### 12.2. Panel tổng hợp theo môi trường/service

Một dashboard hoàn chỉnh có thể sắp xếp panels theo thứ tự:

1. **Target health:** xác nhận scrape targets đang hoạt động.
2. **Request rate:** xem traffic theo service.
3. **5xx ratio:** xem tỷ lệ lỗi theo cùng population.
4. **p95 latency:** xem tail latency.
5. **Instance resource drilldown:** CPU/memory của instance được chọn.
6. **Recent logs:** mở Loki với environment/service tương ứng.
7. **Related traces:** mở Tempo theo trace ID hoặc attributes đã mapping.

Các panel overview nên aggregate theo environment/service; panel drilldown mới group theo instance. Cách tổ chức này giúp All services không tạo hàng trăm lines instance trong chart tổng quan.

### 12.3. Kiểm tra selector trên mọi query

Mỗi panel query phải dùng đúng biến có liên quan. Ví dụ:

- Panel service-level: environment + service; instance All hoặc không có selector instance nếu mục tiêu là tổng hợp toàn service.
- Panel instance-level: environment + service + instance.
- Loki logs: environment + service, thêm instance khi mapping label đã xác minh.
- Tempo: environment/service resource attributes; chỉ thêm instance khi có mapping tương ứng.

Nếu panel service-level có selector instance và người xem chọn một instance, panel sẽ chỉ thể hiện instance đó; đây có thể là chủ đích nhưng cần đặt tên panel rõ. Nếu panel không dùng biến instance, việc dropdown instance thay đổi mà panel không đổi là hành vi đúng theo thiết kế, không phải lỗi dependency.

### 12.4. Tránh variable query quá nặng

- Dùng metric ổn định như `up` để khám phá target labels.
- Chỉ giữ biến cho chiều lọc thực sự cần thiết.
- Không tạo variable từ `request_id`, trace ID hoặc label có cardinality rất cao.
- Giới hạn phạm vi environment/cluster/tenant trước khi truy vấn instance.
- Không refresh tất cả variables mỗi vài giây nếu scrape/target inventory không thay đổi nhanh như vậy.
- Kiểm tra thời gian query variable trong lúc dashboard load.
- Dùng dashboard-level defaults hợp lý để không mở dashboard ở trạng thái All nặng ngoài ý muốn.

Variable dropdown là một phần của workload dashboard. Một dashboard có panel queries nhẹ nhưng mỗi lần load phải lấy hàng chục nghìn instance options vẫn có thể chậm.

### 12.5. Lưu dashboard và kiểm tra JSON export

Sau khi cấu hình variables, lưu dashboard và export/view JSON theo cách phù hợp với Grafana version. Xác minh:

- Variable names đúng chính tả và duy nhất: `environment`, `service`, `instance`.
- Datasource UID của variable query là đúng.
- Query/definition chứa đúng dependency.
- Multi-value, Include All và custom All value được lưu như dự kiến.
- Refresh mode và thứ tự biến còn nguyên sau export/import.
- Panel targets sử dụng đúng variable interpolation.
- Dashboard UID không đổi khi cập nhật cùng một dashboard.

Dashboard JSON model thay đổi theo version; không copy một object variable từ version khác mà không import thử trên staging. Với dashboard as-code, review file JSON trong Git và xác minh runtime sau provisioning.

## 13. Bài thực hành B — kiểm thử biến và panel qua nhiều môi trường

### 13.1. Kịch bản

Một dashboard có ba variables:

- `environment`: development, staging, production.
- `service`: phụ thuộc environment.
- `instance`: phụ thuộc environment và service.

Các panel request rate, error ratio, target health và p95 latency đều dùng Prometheus datasource. Loki panel dùng service/environment labels đã mapping. Tempo drilldown mở trace theo ID.

### 13.2. Các bước kiểm thử

| Bước | Thao tác | Kết quả cần quan sát |
| --- | --- | --- |
| 1 | Mở dashboard với default staging | Service options chỉ gồm service staging |
| 2 | Chọn checkout | Instance options chỉ gồm checkout staging |
| 3 | Chọn một instance | Panel instance-level chỉ còn target đã chọn |
| 4 | Đổi environment sang production | Service/instance options được refresh |
| 5 | Chọn checkout production | Instance list chỉ có instance production |
| 6 | Chọn service không tồn tại trong production qua URL | Dashboard thể hiện No Data/invalid selection, không query staging |
| 7 | Chọn All services trong staging | Overview có các service staging, không có production |
| 8 | Chọn multi-value service | Panel có series riêng cho từng service hoặc aggregation đúng theo thiết kế |
| 9 | Mở Loki logs | Selector dùng đúng label mapping |
| 10 | Mở Tempo trace | Trace lookup có đúng trace ID/resource attributes |
| 11 | Chia sẻ URL | Người khác có quyền mở có thể tái hiện lựa chọn |
| 12 | Mở dashboard bằng Viewer | Người xem chỉ có quyền đọc theo RBAC |

### 13.3. Bảng kết quả expected cho fixture

| Environment | Service | Instances expected |
| --- | --- | --- |
| development | checkout | checkout-dev-a:8080 |
| staging | checkout | checkout-stg-a:8080, checkout-stg-b:8080 |
| staging | inventory | inventory-stg-a:8080 |
| production | checkout | checkout-prod-a:8080 |
| production | inventory | Không có series |

Nếu query variable instance dùng label_values trên `up` với selector environment và service, output phải khớp bảng. Nếu output có thêm instance từ môi trường khác, selector parent không được áp dụng hoặc variable chưa refresh.

### 13.4. Tiêu chí đạt

- Các lựa chọn phụ thuộc đúng theo fixture.
- Khi đổi environment, service và instance không giữ lựa chọn sai scope.
- Multi-value/All cho kết quả đúng và không vượt tenant boundary.
- Panel request rate/error ratio/latency dùng đúng selector và unit.
- Target health phân biệt 0, 1 và No Data.
- Loki/Tempo mapping được xác minh độc lập.
- URL share khôi phục đúng variables nhưng không cấp quyền truy cập.
- Query Inspector xác nhận query cuối sau interpolation.

## 14. Ma trận test cases và tiêu chí nghiệm thu

| ID | Tình huống | Expected | PASS khi |
| --- | --- | --- | --- |
| VAR-01 | Environment variable | Có đủ môi trường trong Prometheus scope | Options khớp label values |
| VAR-02 | Service phụ thuộc environment | Chỉ có service của môi trường chọn | Không lẫn môi trường |
| VAR-03 | Instance phụ thuộc environment + service | Chỉ có target thuộc cặp đã chọn | Không có instance ngoài scope |
| VAR-04 | Parent environment đổi | Child variables refresh | Không giữ stale selection |
| VAR-05 | Service không tồn tại trong environment | Không có options hợp lệ | Panel báo No Data rõ |
| VAR-06 | Multi-value environment | Nhiều môi trường được chọn đúng | Selector regex hợp lệ |
| VAR-07 | Multi-value service | Nhiều service được chọn đúng | Không mất series ngoài ý muốn |
| VAR-08 | All custom value | All dùng regex `.*` theo thiết kế | Không dùng equality sai |
| VAR-09 | Instance All | Tất cả instances trong scope | Không vượt service/environment |
| VAR-10 | Invalid URL variable | Giá trị không hợp lệ được xử lý rõ | Không query chéo môi trường |
| VAR-11 | URL share | Khôi phục selections | Values đúng và user có quyền |
| VAR-12 | Dashboard refresh | Variable options cập nhật theo policy | Không query quá thường xuyên |
| VAR-13 | Variable query cost | Dropdown tải trong budget | Không quét cardinality quá lớn |
| VAR-14 | Panel request rate | Đúng selectors và req/s | Query Inspector khớp |
| VAR-15 | Panel 5xx ratio | Tử/mẫu cùng scope, unit percent đúng | Raw ratio và displayed value khớp |
| VAR-16 | Target health | Phân biệt up=1, up=0, No Data | Không biến missing thành healthy |
| VAR-17 | Loki label mapping | Environment/service lọc đúng | Query LogQL đúng schema |
| VAR-18 | Tempo attribute mapping | Trace theo đúng service/environment | Không giả định instance tương đương |
| VAR-19 | Viewer permissions | Viewer không vượt quyền | RBAC/backend auth đúng |
| VAR-20 | All + multi-tenant | Không trộn tenant/environment trái phép | Scope enforced ở backend |

**PASS** khi chuỗi biến hoạt động theo quan hệ cha–con, panel query đúng scope, URL share tái hiện lựa chọn, telemetry missing được thể hiện trung thực và quyền backend không bị thay thế bằng UI filter.

**FAIL** nếu dropdown service/instance trả giá trị ngoài environment, query bỏ lọt selector, panel hiển thị dữ liệu cross-tenant hoặc No Data bị biến thành số 0 khỏe mạnh.

**NOT TESTED** nếu chỉ đọc JSON/cấu hình mà chưa chạy dashboard với datasource runtime hoặc fixture có thể tái hiện.

## 15. Bảng khắc phục nhanh

| Triệu chứng | Nguyên nhân có thể | Hành động |
| --- | --- | --- |
| Environment trống | Label không có trên up hoặc sai datasource | Query up và kiểm tra labels |
| Service không lọc theo environment | Thiếu tham chiếu biến cha trong query | Thêm matcher environment |
| Instance không lọc theo service | Thiếu service matcher | Bổ sung service selector |
| Child variable không refresh | Refresh mode/order/dependency sai | Kiểm tra thứ tự biến và refresh |
| Dropdown giữ lựa chọn cũ | URL/saved state hoặc child value không hợp lệ | Reset selection, reload, inspect |
| All không hoạt động | Sai All value hoặc dùng = thay vì =~ | Dùng custom regex và matcher đúng |
| Multi-value query lỗi | Sai formatter/escaping | Dùng regex formatter và Query Inspector |
| Panel rỗng dù variable có options | Metric panel khác metric khám phá | Query business metric riêng trong Explore |
| Instance up=0 | Scrape failure | Kiểm tra target và scrape error |
| Instance không còn tồn tại | Pod/target thay đổi | Chọn lại target hoặc dùng label ổn định |
| Loki không lọc được | Label names khác Prometheus | Xác minh mapping, sửa LogQL |
| Tempo không lọc được | Resource attributes khác | Xem trace attributes và TraceQL |
| URL share không khôi phục | Sai variable name hoặc encoding | Dùng Share link từ Grafana |
| Dashboard chậm khi mở | Variable query/cardinality lớn | Giảm scope, refresh và số options |
| Viewer vẫn truy cập dữ liệu không được phép | Chỉ dựa vào dashboard filter | Áp dụng RBAC/tenant auth backend |

## 16. Checklist trước khi bàn giao dashboard

- [ ] Đã xác minh labels environment/service/instance trên Prometheus Explore.
- [ ] Biến environment là parent variable, không phụ thuộc biến khác.
- [ ] Biến service query theo environment.
- [ ] Biến instance query theo environment và service.
- [ ] Thứ tự variables đúng environment → service → instance.
- [ ] Refresh policy được cấu hình và test khi parent thay đổi.
- [ ] Multi-value và Include All được bật theo yêu cầu thực tế.
- [ ] Custom All value và regex matcher tương thích.
- [ ] Panel queries dùng đúng selectors và datasource UID.
- [ ] Request rate/error ratio/latency có unit đúng.
- [ ] Target health phân biệt up=0, up=1 và No Data.
- [ ] Instance variable không dùng label high-cardinality ngoài nhu cầu.
- [ ] URL share khôi phục lựa chọn nhưng không thay quyền truy cập.
- [ ] Loki/Tempo mapping được xác minh riêng, không giả định labels giống Prometheus.
- [ ] Data links giữ đúng datasource/tenant/time context.
- [ ] All/multi-value không làm lộ dữ liệu cross-environment/cross-tenant.
- [ ] Query Inspector xác nhận query cuối sau interpolation.
- [ ] Test cases VAR-01 đến VAR-20 có kết quả/evidence.
- [ ] Dashboard JSON/provisioning được review nếu quản lý bằng code.
- [ ] Báo cáo PASS/FAIL/NOT TESTED đúng với môi trường đã chạy.

**Kết luận:** Một chuỗi biến environment → service → instance giúp người xem đi từ phạm vi lớn đến một target cụ thể. Chất lượng dashboard phụ thuộc vào label schema thật, query variable có tham chiếu đúng biến cha, refresh và All có semantics rõ, panel dùng cùng scope, và quyền được enforced ở datasource/backend. Hãy kiểm tra cả Prometheus, Loki và Tempo theo mapping riêng trước khi coi một lựa chọn trong dropdown là bằng chứng các tín hiệu đã được liên kết đúng.

## 17. Tài liệu tham khảo chính thức

- Grafana — Variables: https://grafana.com/docs/grafana/latest/dashboards/variables/
- Grafana — Add and manage variables: https://grafana.com/docs/grafana/latest/dashboards/variables/add-template-variables/
- Grafana — Variable syntax and formatting: https://grafana.com/docs/grafana/latest/dashboards/variables/variable-syntax/
- Grafana — Prometheus template variables: https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/
- Grafana — Prometheus query editor: https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/
- Grafana — Dashboard URL variables: https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/share-dashboards-panels/
- Grafana — Loki data source: https://grafana.com/docs/grafana/latest/datasources/loki/
- Grafana — Tempo data source: https://grafana.com/docs/grafana/latest/datasources/tempo/
- Prometheus — Querying basics and data model: https://prometheus.io/docs/prometheus/latest/querying/basics/
- Prometheus — Query functions: https://prometheus.io/docs/prometheus/latest/querying/functions/
- OpenTelemetry — Resource semantic conventions: https://opentelemetry.io/docs/specs/semconv/resource/

Tên menu, variable editor, refresh behavior, query syntax và dashboard JSON fields có thể thay đổi theo Grafana/datasource version. Các label names, metric names và fixture trong bài là ví dụ; xác minh schema thật trong Explore và kiểm thử trên đúng phiên bản đang triển khai. Bài STEP 4 chưa chứng minh runtime integration đã PASS và chưa thực hiện Content QA chuyên môn thuộc STEP 6 NEW.
