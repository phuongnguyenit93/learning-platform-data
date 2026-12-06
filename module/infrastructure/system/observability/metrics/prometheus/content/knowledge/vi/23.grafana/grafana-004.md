# Biến dashboard theo dịch vụ, môi trường hoặc instance

## 1. Vấn đề: một dashboard, nhiều ngữ cảnh vận hành

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, Prometheus thu thập metrics theo thời gian từ các exporter và ứng dụng thông qua scrape, discovery và relabeling, sau đó cung cấp PromQL để điều tra hệ thống, xây dựng recording/alerting rules và kết nối Grafana. Một tổ chức thường có nhiều môi trường như `staging`, `production`, nhiều dịch vụ như `checkout`, `payments`, và nhiều replica/instance cho mỗi dịch vụ.

Nếu hard-code các bộ lọc như:

```promql
up{environment="production",service="checkout",instance="checkout-a:8080"}
```

thì mỗi khi chuyển sang `payments` hay `staging` phải sửa truy vấn hoặc sao chép dashboard. Điều này dễ gây **dashboard phân mảnh**, sai nhãn và nhầm dữ liệu production với staging.

**Dashboard variables** (template variables) là các giá trị người xem có thể chọn ở đầu dashboard, ví dụ:

```text
Environment: [production ▼]
Service:     [checkout ▼]
Instance:    [All ▼]
```

Một query được viết có placeholder:

```promql
up{
  environment=~"${environment:regex}",
  service=~"${service:regex}",
  instance=~"${instance:regex}"
}
```

Grafana **thay thế variables trước khi gửi truy vấn tới Prometheus**. Prometheus nhận một selector PromQL đã được nội suy, không hiểu những tên variable `$environment` hay `${service:regex}` theo nghĩa riêng của Grafana.

Bài thuộc chương **Grafana**, tập trung vào việc thiết kế **một dashboard dùng lại được** cho nhiều môi trường, service và instance, không phải hướng dẫn toàn bộ tính năng Grafana. Các ví dụ chỉ minh họa một bộ labels nhất quán; cần kiểm tra labels thật qua Prometheus trước khi áp dụng.

### Kết quả cần đạt

Sau bài này, bạn có thể:

1. Giải thích khác biệt giữa **label trong Prometheus** và **variable trong Grafana**.
2. Tạo variable Query trên Prometheus data source, dùng loại **Label values** để lấy `environment`, `service` và `instance`.
3. Tạo **chained variables**: giá trị `service` phụ thuộc `environment`, giá trị `instance` phụ thuộc cả hai.
4. Viết PromQL hoạt động đúng với chọn một giá trị, **Multi-value** và **Include All**; hiểu `=` so với `=~` và cách escaping.
5. Dùng biến trong dashboard titles, links, panel queries, lặp panels và xử lý `$__rate_interval` khi tính counter rate.
6. Điều tra biến rỗng, dữ liệu sai phạm vi, target cũ còn trong danh sách, filter quá rộng và chi phí cardinality.
7. Thiết kế quy trình kiểm thử dashboard trước khi dùng trong production.

## 2. Dữ liệu nền: labels phải có thật trước khi làm variable

Giả sử Prometheus đang có các time series:

```text
up{job="app",environment="production",service="checkout",instance="checkout-a:8080"} 1
up{job="app",environment="production",service="checkout",instance="checkout-b:8080"} 1
up{job="app",environment="production",service="payments",instance="payments-a:8080"} 1
up{job="app",environment="staging",service="checkout",instance="checkout-stg:8080"} 1
up{job="app",environment="staging",service="payments",instance="payments-stg:8080"} 0
```

| Label | Một số giá trị | Công dụng |
| --- | --- | --- |
| `environment` | `production`, `staging` | Xác định phạm vi vận hành |
| `service` | `checkout`, `payments` | Lọc thành phần ứng dụng |
| `instance` | `checkout-a:8080`, `payments-a:8080` | Chọn từng target |
| `job` | `app` | Phân biệt nhóm scrape |
| `cluster` (nếu có) | `prod-eu`, `prod-ap` | Phân biệt các cụm có tên lặp |
| `namespace` (nếu có) | `shop`, `finance` | Tránh ghép nhầm workload Kubernetes |

**Nhãn là dữ liệu trong Prometheus; variable là một lựa chọn trong Grafana.** Một variable tên `service` không tự tạo label `service` trong TSDB. Nếu exporter chỉ có `job` và `instance`, dropdown dựa trên `service` có thể rỗng cho tới khi bạn chuẩn hóa label qua target relabeling hoặc instrumentation.

### 2.1. Kiểm tra label bằng PromQL và HTTP API

Trước khi mở Grafana, chạy:

```promql
up{job="app"}
```

để xem label set thực tế và tình trạng scrape. Từ terminal có thể kiểm tra các giá trị môi trường:

```bash
curl -fsS -G 'http://localhost:9090/api/v1/label/environment/values' \
  --data-urlencode 'match[]=up{job="app"}'
```

Và các service thuộc một môi trường:

```bash
curl -fsS -G 'http://localhost:9090/api/v1/label/service/values' \
  --data-urlencode 'match[]=up{job="app",environment="production"}'
```

Hai lệnh chỉ hợp lệ khi Prometheus API được truy cập tại `localhost:9090` hoặc qua proxy được cho phép. Trong production, dùng HTTPS/auth theo quy trình hạ tầng. Không giả định `environment` luôn tồn tại hoặc môi trường có tên `prod` thay vì `production`.

**Đặc biệt:** kết quả của API nhãn/series có thể chứa label values lịch sử từ TSDB, ngay cả khi target đã rời service discovery. Vì vậy một instance xuất hiện trong dropdown chưa chứng minh nó đang được scrape thành công. Khi cần phân biệt, đối chiếu `up` tức thời và trang Targets của Prometheus.

### 2.2. Chọn bộ labels đại diện cho danh tính workload

Nếu nhiều cluster có cùng `service="checkout"` và `instance="10.0.0.5:8080"`, selector chỉ có `service` + `instance` có thể **gộp dữ liệu hai cluster không liên quan**. Trong môi trường multi-cluster, thiết kế chuỗi variables có thể là:

```text
cluster → environment → namespace → service → instance
```

Không nhất thiết tạo tất cả các tầng. Chỉ giữ những chiều **thực sự cần để phân biệt dữ liệu** và giúp người vận hành đi từ phạm vi lớn đến hẹp. Càng nhiều tầng, Grafana càng cần thêm truy vấn để làm mới các danh sách con.

## 3. Các kiểu variable trong Grafana: chọn đúng loại

Grafana hỗ trợ nhiều loại dashboard variable. Với Prometheus, những loại sau thường gặp:

| Variable type | Nguồn giá trị | Khi nào nên dùng |
| --- | --- | --- |
| **Query** | Query tới data source, ví dụ label values của Prometheus | Môi trường, service, instance thay đổi theo dữ liệu |
| **Custom** | Danh sách khai báo cố định | Tập giá trị nhỏ, được quản trị như `production, staging` |
| **Data source** | Danh sách data sources một loại, ví dụ nhiều Prometheus | Chuyển giữa backend metrics có chủ đích |
| **Constant** | Giá trị cố định dùng lại trong query/link | Cấu hình dashboard không cần cho người xem chỉnh |
| **Text box** | Người xem nhập giá trị thủ công | Lọc bằng một giá trị chưa có trong danh sách; cần kiểm soát quyền và phạm vi |
| **Interval** | Khoảng thời gian chọn trước | Cho người xem chọn độ mượt từ cửa sổ cố định |
| **Filters** | Bộ lọc nhãn mang tính tương tác áp vào query của Prometheus data source | Thêm điều kiện ad hoc trên nhiều panel khi thật sự cần |

Bài này dùng **Query** cho cả `environment`, `service` và `instance`, vì các giá trị sẽ thay đổi khi triển khai replica, service hay môi trường mới. Nếu tổ chức muốn **chỉ cho phép đúng hai môi trường**, một **Custom** variable cho `environment` có thể hữu ích, nhưng danh sách cố định phải được cập nhật khi có môi trường mới.

### 3.1. Query variable có nhiều Query type

Trong Grafana Prometheus data source hiện đại, khi tạo **Query** variable, trình soạn thảo thường cho chọn:

- **Label names** — lấy tên label.
- **Label values** — lấy các giá trị của một label, có thể thu hẹp theo metric/selector.
- **Metrics** — lấy tên metric.
- **Series query** — lấy các series khớp tiêu chí.
- **Query result** — chạy PromQL, dùng kết quả tạo lựa chọn.
- **Classic query** — cú pháp cũ như `label_values(up, instance)`, được giữ để tương thích nhưng **đã được Grafana đánh dấu deprecated** ở các bản mới.

**Không nhầm** cú pháp `label_values(metric, label)` của *Grafana Classic query variable* với **hàm PromQL**. Gõ `label_values(...)` vào Prometheus Expression Browser sẽ không chạy như một biểu thức PromQL chuẩn.

Tài liệu ở cuối bài dẫn tới trang Prometheus template variables của Grafana, bao gồm cách chọn Query type theo phiên bản. Tên và vị trí một số nút UI có thể đổi khi nâng cấp Grafana; hãy đối chiếu bản đang vận hành.

## 4. Kiến trúc ba biến phụ thuộc

Ta xây dashboard với chuỗi:

```mermaid
flowchart LR
    DS["Prometheus data source"] --> E["environment<br/>production / staging"]
    E --> S["service<br/>checkout / payments<br/>phụ thuộc environment"]
    S --> I["instance<br/>phụ thuộc environment + service"]
    E --> I
    E --> P["PromQL panels"]
    S --> P
    I --> P
```

Lựa chọn dự kiến:

| Người dùng chọn | Variable `environment` | Variable `service` | Variable `instance` |
| --- | --- | --- | --- |
| Production → checkout | `production` | `checkout` | `checkout-a:8080`, `checkout-b:8080` |
| Production → payments | `production` | `payments` | `payments-a:8080` |
| Staging → checkout | `staging` | `checkout` | `checkout-stg:8080` |
| Staging → payments | `staging` | `payments` | `payments-stg:8080` |

Nếu dashboard cho phép **Multi-value**, người dùng có thể chọn cả checkout và payments trong production; variable `instance` sẽ chứa tập instances của **các service đã chọn**. Đây là chức năng mong muốn, nhưng chỉ nếu query variable con dùng toán tử **regex matcher** đúng.

### 4.1. Quy tắc thiết kế chuỗi

1. **Variable cha đứng trước variable con**: `environment` → `service` → `instance`.
2. **Variable con tham chiếu variable cha trong selector**: không để `instance` lấy tất cả giá trị trên mọi môi trường.
3. **Cùng một hệ nhãn ở query và dashboard**: nếu nguồn dùng `env` thì phải dùng `env`, không âm thầm đổi tên ở panel.
4. **Giữ identity tối thiểu đủ mạnh**: thêm `cluster`/`namespace` nếu dịch vụ hoặc instance có thể trùng.
5. **Có chính sách cho Multi-value và All**: chọn một giá trị đơn khác với chọn nhiều giá trị ở cách nội suy.
6. **Đảm bảo selector thực sự giới hạn dữ liệu**: lặp lại các filter cha trong panel queries, không chỉ ở dropdown variable con.

### 4.2. Giá trị cha thay đổi, danh sách con thay đổi

Khi người xem chuyển `environment` từ production sang staging, Grafana tính lại query của `service` và `instance` theo dependency. Điều này là **chained variable** (*cascading variable*), không phải một phép JOIN của Prometheus. Grafana yêu cầu data source trả những lựa chọn phù hợp dựa trên selector đã được nội suy.

Nếu dữ liệu có một instance từ production nhưng label `environment` bị thiếu, nó **không thuộc danh sách staging** khi bạn filter chặt. Tránh nới wildcard tùy tiện chỉ để làm giá trị cũ xuất hiện: cần sửa instrumentation/relabeling ở nguồn nếu metadata thiếu.

## 5. Tạo variable `environment`

Trong Grafana, mở dashboard muốn chỉnh sửa, vào **Edit → Dashboard settings/options → Variables** (tên mục UI có thể khác tùy bản), thêm variable mới:

| Thuộc tính | Giá trị gợi ý |
| --- | --- |
| **Name** | `environment` |
| **Label** | `Environment` |
| **Type** | `Query` |
| **Data source** | Prometheus data source của dashboard |
| **Query type** | `Label values` |
| **Label** | `environment` |
| **Metric** | `up{job="app"}` hoặc metric nguồn được chọn |
| **Regex** | Để trống lúc đầu |
| **Sort** | Alphabetical ascending |
| **Refresh** | On dashboard load |
| **Multi-value** | Tắt ở bài lab cơ bản; có thể bật trong bước mở rộng |
| **Include All** | Tắt lúc đầu để tránh vô tình truy vấn toàn hệ thống |

Ở Grafana hiện đại, **Label values** là một kiểu query trong giao diện variable editor, không phải một PromQL expression. Trong ví dụ, `up{job="app"}` giới hạn giá trị môi trường vào các series do job `app` cung cấp.

**Dự kiến preview:**

```text
production
staging
```

Nếu preview trống, chạy `up{job="app"}` trong Explore để xác nhận label `environment` thực sự có. Nếu label tên `deployment_environment`, dùng tên đó trong truy vấn và panel hoặc chuẩn hóa label ở tầng scrape; tên variable của Grafana có thể vẫn là `environment` nhưng nó **không tự đổi tên label gốc**.

### 5.1. Khi chỉ cần môi trường cố định

Nếu tổ chức muốn duy trì chính xác hai lựa chọn, có thể chọn **Custom variable** thay vì Query:

```text
Name: environment
Values: production, staging
```

Ưu điểm là danh sách không đổi do metrics hết hạn; nhược điểm là cần cập nhật thủ công khi có environment mới. **Custom variable không xác nhận môi trường ấy thật sự có metric** trong Prometheus. Khi người dùng chọn một giá trị không có dữ liệu, panel sẽ rỗng.

### 5.2. Data source nào được dùng để khám phá?

Một dashboard có thể chứa nhiều data sources. Variable Query **phải chỉ rõ Prometheus data source** đúng môi trường/tenant. Nếu variable lấy từ Prometheus A nhưng panel lấy từ Prometheus B, giá trị `service="checkout"` có thể tồn tại ở A nhưng không có ở B, gây panel trống dù dropdown đầy đủ.

Đối với kiến trúc nhiều Prometheus backends, có thể dùng Data source variable ở tầng trước. Tuy nhiên **chuyển data source không đồng nghĩa đổi label `environment`** và không tạo ra bộ nhãn tương thích giữa các backend. Cần thiết kế nhất quán và xác minh quyền truy cập của từng data source.

## 6. Tạo variable `service` phụ thuộc `environment`

Thêm Query variable thứ hai:

| Thuộc tính | Giá trị gợi ý |
| --- | --- |
| Name | `service` |
| Label | `Service` |
| Type / Data source | Query / cùng Prometheus |
| Query type | Label values |
| Label | `service` |
| Metric / selector | `up{job="app",environment=~"${environment:regex}"}` |
| Regex | Để trống |
| Refresh | On dashboard load |
| Multi-value | Bật |
| Include All | Bật nếu dashboard có chế độ xem tất cả service trong một môi trường |

**Quan trọng:** Query field của variable `service` **tham chiếu** variable `environment`:

```text
up{job="app",environment=~"${environment:regex}"}
```

Khi `environment=production`, Grafana nội suy selector tương đương:

```promql
up{job="app",environment=~"production"}
```

và Label values của `service` sẽ cho những giá trị thuộc production:

```text
checkout
payments
```

Nếu chuyển sang staging, Grafana cũng sẽ tìm `service` trong staging. Trong dữ liệu minh họa, danh sách vẫn gồm checkout và payments; ở hệ thống thực, hai môi trường có thể có **các service khác nhau**.

### 6.1. Vì sao dùng `=~` thay `=` trong query variable con?

Nếu bạn chắc chắn `environment` chỉ chọn một giá trị, biểu thức:

```text
up{environment="$environment"}
```

có thể hoạt động. Nhưng khi bật **Multi-value** hoặc **Include All**, Grafana nội suy nhiều lựa chọn thành **regular expression**, chẳng hạn hai giá trị `production` và `staging` thành một biểu thức lựa chọn. Khi ấy:

```text
up{environment=~"${environment:regex}"}
```

là cấu trúc đúng. Toán tử `=` yêu cầu khớp chính xác **một chuỗi**, không hiểu một tập giá trị regex. Để giữ khả năng chuyển sang multi-value trong tương lai, bài dùng `=~` nhất quán cho các nhãn do variables điều khiển.

### 6.2. Mức độ phụ thuộc khi dùng tên variable trong query

Grafana tự xác định variable `service` phụ thuộc `environment` khi query của `service` có tham chiếu tên variable cha. Về UX, nên đặt `environment` **bên trái/trước** `service` trong danh sách Variables. Khi người dùng đổi môi trường, UI sẽ làm mới các giá trị phụ thuộc.

Một lỗi là đặt `service` phía trước `environment`, để người vận hành thấy giao diện lựa chọn trái với thứ tự phụ thuộc. Ngoài ra, mỗi tầng phụ thuộc có thể làm tăng số lần request và thời gian tải dashboard. Giữ chuỗi đủ sâu để giải quyết nhu cầu, không tạo nhiều tầng chỉ vì có thể.

### 6.3. Bảo đảm service không lẫn job không liên quan

Selector `up{environment=~"..."}` không có `job` có thể lấy service labels từ mọi exporter, kể cả exporter phục vụ metrics nội bộ, nếu chúng cùng có label `service`. Trong ví dụ, điều kiện `job="app"` giới hạn phạm vi:

```text
up{job="app",environment=~"${environment:regex}"}
```

Nếu hệ thống thực có nhiều jobs cho cùng dịch vụ (ví dụ `checkout-web` và `checkout-worker`), có thể dùng bộ job cho phép, hoặc chọn một metric canonical có label coverage tốt. Nhưng phải **biết rõ định nghĩa service**: nhãn `service` của một exporter không nhất thiết tương đương tên hệ thống theo inventory.

## 7. Tạo variable `instance` phụ thuộc môi trường và dịch vụ

Thêm Query variable thứ ba:

| Thuộc tính | Giá trị gợi ý |
| --- | --- |
| Name | `instance` |
| Label | `Instance` |
| Type / Data source | Query / cùng Prometheus |
| Query type | Label values |
| Label | `instance` |
| Metric / selector | `up{job="app",environment=~"${environment:regex}",service=~"${service:regex}"}` |
| Regex | Để trống lúc đầu |
| Refresh | On dashboard load |
| Multi-value | Bật |
| Include All | Bật, mặc định hữu ích khi muốn xem toàn bộ replicas của một service |

Selector của variable con có hai điều kiện từ các variable cha:

```text
up{
  job="app",
  environment=~"${environment:regex}",
  service=~"${service:regex}"
}
```

Khi chọn `environment=production` và `service=checkout`, preview sẽ tương ứng với:

```text
checkout-a:8080
checkout-b:8080
```

Chuyển `service=payments` sẽ đổi danh sách instance thành `payments-a:8080`. Không phải cấu hình Prometheus thay đổi: **Grafana đang truy vấn lại các giá trị label** bằng một selector khác.

### 7.1. Với chọn nhiều service

Giả sử người vận hành chọn cả checkout và payments trong production, một selector sau nội suy có ý nghĩa:

```promql
up{job="app",environment=~"production",service=~"(checkout|payments)"}
```

Label values của `instance` trả hợp instances thuộc **hai service**. Khi người xem chọn `instance=All`, panel cần giữ thêm bộ lọc `environment` và `service`, vì `instance=~".*"` tự nó quá rộng.

### 7.2. Trường hợp instance name trùng ở nhiều môi trường

Giả sử cả production và staging đều có `instance="10.0.0.10:8080"` trong hai cluster khác nhau. Dropdown instance vẫn có thể hiển thị một giá trị giống nhau. Điều này **không đủ để định danh nguồn**. Panel query phải giữ `environment` và có thể cả `cluster`/`namespace`:

```promql
up{
  job="app",
  environment=~"${environment:regex}",
  service=~"${service:regex}",
  instance=~"${instance:regex}"
}
```

Khi cần phân biệt chính xác nhiều cluster, hãy thêm biến `cluster` vào chuỗi phụ thuộc hoặc dùng nhãn target định danh duy nhất, thay vì âm thầm coi IP/port là global identifier.

### 7.3. Khi người dùng chọn một service không có instance trong khoảng hiện tại

Một service có thể có tên ở TSDB nhưng không còn target active, hoặc mọi target đã bị xóa khỏi discovery. Biến `instance` có thể:

- **Rỗng** nếu selector không còn match series trong phạm vi được truy vấn.
- **Vẫn có instance cũ** nếu API label values trả dữ liệu lịch sử.
- Có instances nhưng panel `up` hiện tại **không có sample** do staleness.

Không nhầm tình trạng dropdown trống với `up=0`. Để biết target còn được quản lý hoặc đang scrape thành công, kiểm tra Prometheus **Targets** và `up` tức thời; khi cần giám sát replica bị mất khỏi discovery, cần nguồn **desired replicas/inventory** độc lập.

## 8. Multi-value và Include All: điểm dễ sai nhất

Người xem thường muốn chọn nhiều services hoặc toàn bộ instances. Trong Grafana, điều này được bật bằng các tùy chọn **Multi-value** và **Include All** của variable.

| Chế độ chọn | Ví dụ giá trị người dùng chọn | Cách selector PromQL nên viết |
| --- | --- | --- |
| Một environment | `production` | `environment="production"` có thể dùng exact |
| Hai environments | `production`, `staging` | `environment=~"(production|staging)"` |
| Hai services | `checkout`, `payments` | `service=~"(checkout|payments)"` |
| Tất cả instances thuộc scope | `All` | `instance=~"<regex đã nội suy>"` cùng với environment/service |

**Quy tắc thực hành:** nếu variable cho phép **Multi-value** hoặc **Include All**, dùng toán tử PromQL **`=~`** thay vì **`=`** cho label matcher lấy giá trị variable. Với mẫu:

```promql
up{
  environment=~"${environment:regex}",
  service=~"${service:regex}",
  instance=~"${instance:regex}"
}
```

Grafana sẽ nội suy một hoặc nhiều giá trị vào regex trước khi gửi tới Prometheus.

### 8.1. Phản ví dụ: exact matching với nhiều giá trị

**Dễ sai:**

```promql
up{service="$service"}
```

Khi Multi-value cho phép chọn cả `checkout` và `payments`, chuỗi `$service` được nội suy thành một biểu thức regex hoặc dạng tập giá trị. Selector với `=` có thể không khớp giá trị label nào hoặc gây hành vi không như dự kiến, vì tên service thực không phải cả chuỗi biểu thức đó.

**Đúng:**

```promql
up{service=~"${service:regex}"}
```

Một kết quả nội suy có ý nghĩa tương đương `service=~"(checkout|payments)"`. Trong PromQL, regex dùng cho label matchers được khớp trên **toàn bộ giá trị nhãn** chứ không phải tìm một đoạn con bất kỳ.

### 8.2. Default All khác Custom all value

Khi bật **Include All**, Grafana thường có thể tổng hợp những lựa chọn hiện có thành một regex đại diện cho **tập giá trị đã được query variable trả về**. Với danh sách nhỏ, ví dụ:

```text
checkout
payments
```

giá trị All được nội suy có thể tương đương regex `(checkout|payments)`. Cách này dễ kiểm soát phạm vi, vì nó dựa trên danh sách hiện có, nhưng khi có hàng nghìn service thì regex tổng hợp có thể trở nên **rất dài** và tốn chi phí.

Grafana cũng cho đặt **Custom all value**, ví dụ:

```text
.*
```

Nó có nghĩa khớp mọi chuỗi, không còn chỉ là hợp các lựa chọn trong dropdown. **Custom all value không tự được escape như cách kết hợp các giá trị thông thường**. Vì vậy một All kiểu `.*` có thể khiến query quét tập dữ liệu rộng hơn dự kiến.

Ví dụ:

```promql
up{
  environment=~"${environment:regex}",
  service=~".*",
  instance=~".*"
}
```

Nếu `environment` đã giới hạn production thì query ít nhất còn phạm vi production, nhưng nó vẫn có thể bao gồm nhiều metrics target ngoài tập dịch vụ mong muốn nếu điều kiện khác quá rộng.

**Bẫy tinh tế của Prometheus:** matcher như `service=~".*"` **khớp cả chuỗi rỗng**; theo ngữ nghĩa selector của Prometheus, nó có thể khớp cả series **không có nhãn `service`**. Điều này quan trọng khi một phần exporters thiếu label. Nếu mục tiêu là “mọi service **có nhãn service không rỗng**”, regex `.+` phù hợp hơn `.*`, nhưng hãy kiểm tra liệu có giá trị rỗng hợp lệ trong mô hình dữ liệu không.

### 8.3. Khi dùng `All` ở nhiều tầng

Giả sử cho phép All ở cả environment, service và instance. Khi người dùng chọn:

```text
Environment = All
Service     = All
Instance    = All
```

query có thể trở thành một truy vấn trên **mọi dữ liệu của job**. Điều này có thể có ích cho tổng quan, nhưng nếu dashboard vốn dùng để triage **một service**, nó có thể tạo ra:

- Tổng QPS của nhiều services nhưng tiêu đề panel vẫn ghi “Checkout QPS”.
- p95 của các request từ các môi trường khác nhau bị gộp, mất ý nghĩa nghiệp vụ.
- Hàng trăm series ở một panel, chi phí Prometheus tăng và đồ thị rối.
- Dữ liệu của service có nhãn thiếu/hỏng len vào mẫu số hoặc tổng.

**Khuyến nghị:** với dashboard chuyên cho một service, để environment chọn **một** giá trị và service chọn một hoặc nhiều trong phạm vi đó; bật All ở instance là đủ cho phần lớn nhu cầu. Với dashboard tổng quan đa service, cho phép service All nhưng các phép tổng hợp phải giữ `service` trong `by(...)` và panel labels/legends phải thể hiện service.

### 8.4. Escaping khi label có ký tự đặc biệt

Các giá trị `instance="10.0.1.12:9100"`, `service="api.v2"`, `pod="checkout-76c7b9c4df-x2"` có thể chứa dấu chấm, dấu gạch hoặc ký tự đặc biệt của regex.

Với cú pháp:

```promql
up{service=~"${service:regex}",instance=~"${instance:regex}"}
```

formatter `:regex` giúp escape các ký tự có nghĩa trong regular expressions ở các giá trị lựa chọn, sau đó kết hợp nhiều giá trị thành regex hợp lệ. Ví dụ service literal `api.v2` cần được escape dấu `.`, nếu không regex sẽ có thể khớp cả `api-v2` hoặc `apixv2`.

**Tránh `${service:raw}` theo phản xạ**: formatter `raw` bỏ qua formatting/escaping mặc định của data source. Dùng nó khi bạn thật sự muốn truyền một biểu thức raw đã kiểm soát, không phải cho danh sách service người dùng chọn thường ngày.

### 8.5. Custom value và nguy cơ làm rộng phạm vi

Nếu bật cho phép người dùng nhập **custom values**, một chuỗi nhập như `.*` được đặt vào ngữ cảnh regex có thể mang ý nghĩa “mọi giá trị”, tùy formatter/escaping. Đặc biệt khi query sử dụng `:raw`, rủi ro mở rộng phạm vi rõ hơn.

Các biến dashboard chủ yếu là **tiện ích lọc và điều hướng**, không phải một cơ chế phân quyền. Để giới hạn truy cập production metrics, cần cấu hình quyền data source, tenant/org và các cơ chế truy cập dữ liệu thích hợp; ẩn lựa chọn production trong dropdown không đủ để chặn truy vấn trực tiếp.

## 9. Cú pháp interpolation: `$var`, `${var}`, formatter

Grafana thay variable thành giá trị đã chọn khi gửi query hoặc dựng title/link:

| Cú pháp | Mục đích | Ví dụ |
| --- | --- | --- |
| `$service` | Cách ngắn và dễ đọc khi ở ranh giới từ | `service=~"$service"` |
| `${service}` | Có dấu ngoặc khi giá trị đứng cạnh text khác | `${service}-worker` trong title hoặc query |
| `${service:regex}` | Định dạng thành regular expression, phù hợp Prometheus multi-value | `service=~"${service:regex}"` |
| `${instance:raw}` | Truyền giá trị không qua escaping data-source-specific | Chỉ dùng với input/semantics đã kiểm soát |
| `${service:text}` | Biểu diễn theo text hiển thị, hữu ích cho title | `Service: ${service:text}` |
| `${service:queryparam}` | Tạo tham số URL cho dashboard link | `var-service=...` |

Đừng dùng cú pháp legacy `[[service]]` cho dashboard mới; Grafana vẫn hỗ trợ một số trường hợp tương thích ngược nhưng hướng dẫn hiện tại ưu tiên `$service` hoặc `${service}`.

### 9.1. Một giá trị dễ đọc trong title

Panel title:

```text
Request rate — ${environment:text} / ${service:text}
```

Nếu người dùng chọn nhiều services, title sẽ thể hiện một biểu diễn text của các giá trị đã chọn, thay vì regex để chạy query. **Formatter `:text` phù hợp với phần hiển thị**, còn `:regex` phù hợp selector.

### 9.2. Variable trong tên metric hoặc mảnh văn bản

Khi phải chèn variable cạnh ký tự khác, dùng ngoặc:

```text
${service}-overview
```

Thay vì:

```text
$service-overview
```

để tránh cách phân tích tên biến không như mong muốn. Trong PromQL thật, **không nên xây tên metric từ một variable tùy ý** khi label matcher đã có thể giải quyết mục tiêu; truy vấn theo metric family ổn định cùng labels thường dễ quản trị hơn.

### 9.3. PromQL không hiểu biến Grafana

Nếu chép trực tiếp từ Grafana:

```promql
rate(http_requests_total{service=~"$service"}[$__rate_interval])
```

sang Prometheus Expression Browser hoặc `promtool test rules`, biểu thức có thể **không hợp lệ hoặc không có ngữ nghĩa biến**. Trước khi kiểm thử ở Prometheus, thay các variables bằng giá trị cụ thể:

```promql
rate(http_requests_total{service="checkout"}[5m])
```

Điều này đặc biệt quan trọng với **recording rules và alerting rules**: chúng chạy trong Prometheus theo thời gian cố định, không có sự lựa chọn environment/service/instance của người xem Grafana.

## 10. Dùng variables trong PromQL của panels

Thiết kế variable tốt chỉ có ích nếu **mọi panel dùng đúng scope**. Giả sử metric HTTP counter:

```text
http_requests_total{
  job="app",
  environment="production",
  service="checkout",
  instance="checkout-a:8080",
  code="200",
  method="GET"
}
```

Lưu ý đây là metric **minh họa**; ứng dụng Spring Boot/Micrometer có thể xuất `http_server_requests_seconds_count` hoặc tên/nhãn khác. Phải kiểm tra metric và label set thực trước khi sao chép.

### 10.1. Panel sức khỏe scrape theo từng instance

```promql
up{
  job="app",
  environment=~"${environment:regex}",
  service=~"${service:regex}",
  instance=~"${instance:regex}"
}
```

Với một environment và một service, kết quả là các instance đúng phạm vi; giá trị `1` nghĩa là scrape gần đây thành công, `0` nghĩa là scrape thất bại. Series không tồn tại không tự được biểu diễn thành 0.

Gợi ý hiển thị:

- **Stat** cho một instance cụ thể.
- **State timeline** hoặc **Time series** cho nhiều instances.
- Đặt legend/Display name theo `{{instance}}`, cân nhắc thêm `{{service}}` nếu cho xem nhiều services.
- Nếu một instance biến mất khỏi discovery, panel có thể không có dòng; cần biểu đồ/alert độ phủ target riêng.

### 10.2. Request rate theo service

```promql
sum by (environment, service) (
  rate(http_requests_total{
    job="app",
    environment=~"${environment:regex}",
    service=~"${service:regex}",
    instance=~"${instance:regex}"
  }[$__rate_interval])
)
```

Vì `http_requests_total` là counter, cần `rate()` **trên từng series** trước khi `sum by(...)`. Đây là request/second trên phạm vi instances đang chọn. Query giữ `environment` và `service` để không gộp hai dịch vụ khác nhau khi chọn All.

Nếu người xem chọn **một instance cụ thể**, biểu đồ thể hiện request rate của phần traffic do instance ấy xử lý. Nếu chọn All instances, biểu đồ cộng các instances trong scope. **Đừng gắn nhãn “Traffic toàn service” nếu người xem mới chọn một instance.**

### 10.3. Error rate 5xx theo service

```promql
sum by (environment, service) (
  rate(http_requests_total{
    job="app",
    environment=~"${environment:regex}",
    service=~"${service:regex}",
    instance=~"${instance:regex}",
    code=~"5.."
  }[$__rate_interval])
)
```

Đơn vị là **errors/second**, không phải phần trăm. Nếu ứng dụng dùng label `status` thay vì `code`, cần thay tên nhãn. Không được đổi toán tử hoặc regex chỉ để tạo số liệu.

### 10.4. Error ratio 5xx (%)

```promql
100 *
sum by (environment, service) (
  rate(http_requests_total{
    job="app",
    environment=~"${environment:regex}",
    service=~"${service:regex}",
    instance=~"${instance:regex}",
    code=~"5.."
  }[$__rate_interval])
)
/
sum by (environment, service) (
  rate(http_requests_total{
    job="app",
    environment=~"${environment:regex}",
    service=~"${service:regex}",
    instance=~"${instance:regex}"
  }[$__rate_interval])
)
```

Hai vế **cùng nhóm theo `environment,service`** để phép chia ghép đúng cùng quần thể request. Mẫu số phải là toàn bộ requests theo cùng scope; tử số là 5xx theo chính scope đó.

**Cảnh báo:** Nếu một service chưa từng xuất series `code="5xx"`, tử số có thể vắng mặt khiến tỷ lệ không có phần tử kết quả. Nếu mẫu số bằng 0, kết quả có thể NaN. Khi biến dashboard cho phép chọn nhiều dịch vụ, đừng mặc định no-data = 0% lỗi; cần chính sách zero-traffic/no-data đúng nghiệp vụ.

### 10.5. p95 độ trễ qua các instances

Giả sử classic histogram `http_request_duration_seconds_bucket` có labels tương ứng:

```promql
histogram_quantile(
  0.95,
  sum by (environment, service, le) (
    rate(http_request_duration_seconds_bucket{
      job="app",
      environment=~"${environment:regex}",
      service=~"${service:regex}",
      instance=~"${instance:regex}"
    }[$__rate_interval])
  )
)
```

Nếu cho chọn nhiều services, kết quả trả **p95 riêng theo environment/service**, không phải p95 của mọi service bị gộp chung. Tập bucket phải có `le="+Inf"` và các ranh giới tương thích. **Không dùng `avg(p95_per_instance)`** để tạo p95 của service: quantile không có tính tuyến tính; phải gộp bucket trước rồi mới gọi `histogram_quantile()`.

Nếu muốn **p95 theo từng instance**:

```promql
histogram_quantile(
  0.95,
  sum by (environment, service, instance, le) (
    rate(http_request_duration_seconds_bucket{
      job="app",
      environment=~"${environment:regex}",
      service=~"${service:regex}",
      instance=~"${instance:regex}"
    }[$__rate_interval])
  )
)
```

Đơn vị của metric duration tên `_seconds` là **giây**. Hãy chọn Grafana unit phù hợp (seconds với auto-format hoặc nhân 1000 rồi chọn ms) để tránh hiển thị sai. Native histogram có cú pháp khác, không dùng `_bucket`/`le` nếu nguồn chỉ xuất mẫu native.

### 10.6. CPU của từng node không tự khớp với instance ứng dụng

Một dashboard dịch vụ thường muốn xem CPU. Node Exporter có metric:

```promql
100 * (
  1 -
  avg by (job, instance) (
    rate(node_cpu_seconds_total{
      job="node",mode="idle"
    }[$__rate_interval])
  )
)
```

Nhưng `instance="node-a:9100"` của Node Exporter **không trùng** `instance="checkout-a:8080"` của ứng dụng. Không được lấy `$instance` từ variable app rồi dùng trực tiếp vào metric node exporter, vì có thể không trả gì hoặc lọc sai host.

Khi cần CPU theo host chứa service, hãy dùng **nhãn chung ổn định** (ví dụ `node`, `cluster` hoặc một mapping được quản trị) và tạo variable node riêng, hoặc dùng metrics container/process với labels phù hợp. Mọi phép JOIN giữa app ↔ node phải dựa trên khóa thực sự được chuẩn hóa; không nên thay port bằng regex tùy tiện.

## 11. Biến thời gian trong Grafana: `$__rate_interval` khác `$__interval`

Grafana có built-in variables về thời gian. Hai biến dễ nhầm:

| Biến | Ý nghĩa | Khi sử dụng |
| --- | --- | --- |
| `$__interval` | Bước/độ phân giải gợi ý dựa vào time range và độ rộng panel | Aggregation/downsampling, các query cần khoảng tự động |
| `$__rate_interval` | Cửa sổ được Grafana tính cho `rate()`/`increase()` dựa trên scrape interval và interval | **Ưu tiên** cho counter rate trong panel Prometheus |
| `$__range` | Độ dài thời gian dashboard đang xem, ví dụ `1h` | Một số query result variables hoặc phân tích toàn range |
| `$__range_s` | Độ dài range tính bằng giây | Tính toán và query_result theo thời gian |
| `$__interval_ms` | Tương tự interval tính bằng mili giây | Khi query/plugin cần số mili giây |

Với Prometheus counter:

```promql
sum by (service) (
  rate(http_requests_total{
    service=~"${service:regex}"
  }[$__rate_interval])
)
```

thường phù hợp hơn dùng `[$__interval]`, vì `$__interval` có thể ngắn hơn mức cần thiết để `rate()` nhìn đủ mẫu scrape. Grafana tính `$__rate_interval` dựa trên chu kỳ scrape đã cấu hình trong data source và độ phân giải panel.

Theo mô hình Grafana Prometheus data source, một cách diễn giải cửa sổ là:

```text
$__rate_interval ≈ max($__interval + scrape_interval, 4 × scrape_interval)
```

**Đặt đúng scrape interval** trong cấu hình Prometheus data source hoặc Min step của query. Nếu thực tế target scrape mỗi 60 giây nhưng Grafana nghĩ là 15 giây, cửa sổ auto có thể quá ngắn và `rate()` trả rỗng vì thiếu mẫu. Giá trị auto cũng có thể thay đổi khi panel được thu nhỏ/phóng to hoặc người dùng thay time range.

### 11.1. Khi không dùng built-in range

Recording rules/alerting rules chạy trong **Prometheus** không biết variable dashboard của Grafana. Khi viết:

```promql
sum(rate(http_requests_total{service="checkout"}[5m]))
```

trong rule, cần duration cố định phù hợp scrape/evaluation interval. Không chép nguyên `$__rate_interval` vào `prometheus.yml` hay rule file, vì Prometheus không có cơ chế nội suy built-in variable đó.

### 11.2. Khi nào nên dùng Query result thay Label values?

Nếu cần variable chỉ hiện **5 instances có QPS cao nhất** trong dashboard time range, Label values không tính số liệu. Grafana có Query type **Query result** có thể dùng PromQL:

```text
query_result(
  topk(
    5,
    sum by (instance) (
      rate(http_requests_total{
        environment=~"${environment:regex}",
        service=~"${service:regex}"
      }[${__range_s}s])
    )
  )
)
```

Sau đó dùng Regex của variable để **trích giá trị instance** từ chuỗi result. Cần đặt Refresh **On time range change** nếu query phụ thuộc thời gian dashboard.

**Lưu ý:** `query_result(...)` là **cú pháp truy vấn variable trong Grafana**, không phải hàm PromQL chuẩn của Prometheus. Bên trong wrapper là biểu thức PromQL được Grafana gửi tới API. Nếu muốn kiểm thử trực tiếp trong Prometheus, chỉ chạy biểu thức `topk(5,...)` tương ứng, thay variables bằng giá trị cụ thể.

Việc biến dropdown chỉ hiện top 5 instances có thể giúp điều tra nhưng cũng có rủi ro: **một instance không nằm trong top 5 sẽ biến khỏi lựa chọn**, không có nghĩa nó không tồn tại. Với dashboard vận hành chung, Label values thường là lựa chọn dễ hiểu hơn; dùng Query result khi có mục tiêu thứ hạng rõ.

## 12. Dùng biến để đặt tiêu đề, legend và liên kết drill-down

Một dashboard nhiều môi trường cần cho người xem biết **đang nhìn dữ liệu ở đâu**. Nếu panel hiện p95 bằng 350 ms nhưng không rõ production hay staging, rất dễ ra quyết định sai.

### 12.1. Tiêu đề dashboard và panel

Ví dụ title:

```text
Service health — ${environment:text} / ${service:text}
```

Panel:

```text
HTTP 5xx (%) — ${service:text} / ${instance:text}
```

Với Multi-value, định dạng `:text` biểu thị các lựa chọn người dùng chọn, không phải regex matcher để chạy truy vấn. Nếu title dài khi chọn nhiều giá trị, có thể đặt tên chung hơn như “5xx by service” và hiển thị scope ở mô tả/panel.

### 12.2. Legend trong Prometheus panel

Trong Grafana, legend có thể sử dụng nhãn series:

```text
{{environment}} / {{service}} / {{instance}}
```

Đây là template nhãn kết quả của Prometheus panel, **khác với variable `$environment`**. Nếu query dùng `sum by (environment,service)`, nhãn `instance` **đã bị tổng hợp đi**, nên legend `{{instance}}` không còn giá trị. Hãy phối hợp legend với nhãn còn lại sau phép `sum by(...)`.

### 12.3. Dashboard links giữ ngữ cảnh đã chọn

Khi có dashboard “Tổng quan dịch vụ” và “Điều tra instance”, có thể truyền biến qua URL với tham số dạng:

```text
/d/<destination-uid>/<slug>?var-environment=production&var-service=checkout&var-instance=checkout-a%3A8080
```

Trong Grafana, tham số **`var-<variable_name>`** cho phép đặt giá trị variable khi mở dashboard; một variable nhiều giá trị có thể có nhiều tham số cùng tên tùy cách tạo link. Khi dùng UI thiết lập dashboard links/data links, ưu tiên tùy chọn **include current variable values** hoặc formatter thích hợp để Grafana xử lý URL encoding, thay vì nối chuỗi thủ công.

Ví dụ mẫu khái niệm:

```text
Source dashboard:
  environment=production
  service=checkout
  instance=checkout-a:8080

Destination dashboard receives:
  var-environment=production
  var-service=checkout
  var-instance=checkout-a%3A8080
```

**Rủi ro khi chia sẻ URL:** các giá trị variable trong query string có thể xuất hiện trong browser history, access logs và ảnh chụp màn hình. Không dùng dashboard variables để chứa token, thông tin khách hàng hay secret. Nếu destination dùng tên variable khác hoặc data source khác, link có thể mở dashboard đúng nhưng panel rỗng.

### 12.4. Data links gắn nhãn series

Khi một Time series panel hiển thị p95 theo service, có thể tạo data link chuyển sang dashboard chi tiết bằng **nhãn của điểm/series đang được chọn** thay vì chỉ variable toàn dashboard.

Ví dụ người xem nhấp series `service="payments"` trong dashboard chọn nhiều services; destination nên nhận `service=payments` của chính series đó. Nếu chỉ truyền `$service=All`, dashboard chi tiết có thể mở toàn bộ services thay vì instance người dùng đang điều tra.

Đặt quy tắc link rõ: **dashboard variables dùng cho scope đã chọn**, series labels dùng cho thực thể của dòng được nhấp. Kiểm tra các đường dẫn trong staging trước khi đưa vào tài liệu runbook.

## 13. Lặp panel hoặc row theo biến

Grafana có thể tạo **repeated panels/rows** cho từng giá trị của một variable (ví dụ một panel mỗi instance), thay vì vẽ mọi series trên một panel dày đặc.

### 13.1. Khi nào repeat phù hợp?

Giả sử môi trường production có ba instance checkout. Người trực muốn xem:

```text
Row: checkout-a:8080    [QPS] [5xx] [p95]
Row: checkout-b:8080    [QPS] [5xx] [p95]
Row: checkout-c:8080    [QPS] [5xx] [p95]
```

Tạo một row hoặc panel mẫu dùng `$instance`, sau đó chọn **Repeat by variable: instance**. Khi người dùng chọn nhiều instances, Grafana tạo bản lặp theo những lựa chọn.

Trong panel lặp, query có thể là:

```promql
sum(
  rate(http_requests_total{
    environment=~"${environment:regex}",
    service=~"${service:regex}",
    instance=~"${instance:regex}"
  }[$__rate_interval])
)
```

Mỗi bản lặp được Grafana nội suy theo instance tương ứng; kiểm tra lại cách repeat và variable scope trong bản Grafana đang sử dụng. **Đừng vừa repeat hàng trăm instances vừa để mỗi panel trả hàng trăm series**, vì số panel × query có thể làm dashboard tải rất chậm.

### 13.2. So sánh hai cách hiển thị

| Cách hiển thị | Ưu điểm | Nhược điểm |
| --- | --- | --- |
| Một panel với nhiều lines theo `instance` | Dễ so biến động chung, ít panel hơn | Khó đọc khi quá nhiều replicas |
| Repeat panel theo `instance` | Mỗi instance có vùng riêng, dễ drill-down | Nhiều panel và nhiều queries hơn |
| Repeat row theo `service` | Tách service rõ ràng, hữu ích cho đa service | Có thể tạo hàng dài và cần kiểm soát số services |
| Tổng hợp per-service | Panel gọn, tốt cho SLO/service health | Có thể che một replica bất thường |

**Đề xuất:** dashboard tổng quan giữ các biểu đồ **per-service**; dashboard điều tra có thể repeat **per-instance** khi số instances không quá lớn. Luôn kiểm soát người dùng có thể chọn “All instances” tới mức nào.

### 13.3. Repeat không phải cách phân quyền

Một dashboard lặp panel cho `service=checkout` không ngăn người dùng tự mở URL khác chọn `payments` nếu data source vẫn cho truy vấn. Repeat chỉ là cơ chế trình bày. Phân quyền và tách tenant phải được thực hiện tại data source/backend hoặc kiến trúc truy cập, không phụ thuộc việc ẩn/chọn một biến trong UI.

## 14. Mở rộng từ một Prometheus sang nhiều data sources

Trong một số tổ chức, production và staging có **Prometheus data sources tách biệt**, không chỉ khác nhãn `environment`. Khi đó có hai cách thiết kế:

### 14.1. Một data source, phân biệt bằng label

Giả định Prometheus hoặc metrics backend đã lưu cả hai môi trường với labels chính xác:

```promql
up{environment=~"${environment:regex}",service=~"${service:regex}"}
```

Ưu điểm: một datasource; các variables phụ thuộc theo label; dễ dựng panel tổng quan nhiều môi trường nếu được phép. Nhược điểm: cần **label governance** chặt và quyền dữ liệu theo môi trường; biến dropdown không tự ngăn người dùng xem dữ liệu môi trường khác.

### 14.2. Data source variable, mỗi nguồn giữ các môi trường riêng

Giả định có data sources:

```text
prometheus-production
prometheus-staging
```

Có thể tạo variable kiểu **Data source**, chọn type **Prometheus**, rồi cho panel và Query variables sử dụng data source đang chọn. Một lựa chọn data source sẽ xác định backend; biến service/instance được query **trên backend đó**.

Trong trường hợp này, có thể không cần thêm một variable `environment` trong PromQL nếu mỗi backend chỉ chứa một môi trường và source identity đã rõ; nhưng tên dashboard/title nên cho người xem biết đang ở backend nào. Nếu cả hai backends đều có environment labels, vẫn phải thống nhất cách dùng và không giả định data source name trùng giá trị `environment`.

### 14.3. Tại sao không nên ghép nhiều môi trường bằng regex nếu quyền chưa phù hợp?

Nếu một data source không có cơ chế kiểm soát label/tenant phù hợp và được cấp cho nhóm chỉ nên xem staging, việc đặt `environment=staging` làm variable mặc định **không phải bảo mật**: người dùng có thể tự tạo một query khác hoặc chọn custom value. Khi cần isolation, dùng data source permissions, multi-tenancy controls hoặc proxy/backend policy thích hợp.

## 15. Cấu hình được quản trị bằng phiên bản

Một dashboard phức tạp gồm Query variables, panels, links và layout nên được quản trị bằng cách **xuất dashboard JSON**, version control và quy trình review trước khi triển khai lại.

### 15.1. Tại sao phải version control variables?

- Tránh sửa tay `service` query ở production mà không ghi lại lý do.
- Dễ kiểm tra khi một thay đổi làm dropdown instance trống.
- Có thể review mọi panel đã chuyển từ `=` sang `=~` đúng chưa.
- Có lịch sử ai bật Multi-value/All hoặc đổi Custom all value thành `.*`.
- Dễ khôi phục dashboard sau khi rollout một data source mới.

Một dashboard JSON của Grafana có cấu trúc quản lý variables (chẳng hạn phần `templating.list` trong nhiều schema), nhưng **không nên tự tạo mẫu JSON rồi coi có thể import trên mọi phiên bản**. Các thuộc tính như query model, datasource UID, current value và schema version có thể khác theo release hoặc loại query. Với một dashboard thật, tạo variables bằng UI tương thích, xuất **JSON model thực tế**, đưa vào repository và validate qua pipeline của tổ chức.

### 15.2. Chuẩn hóa tên và default selection

Đặt cùng tên variables trong các dashboard liên quan:

```text
environment
service
instance
cluster (nếu cần)
namespace (nếu cần)
```

Giữ thứ tự cha → con, thống nhất Label UI, query type và default values. Khi export/import dashboard sang môi trường mới, xác minh **data source UID mapping** và label coverage trước khi kết luận dashboard portable.

### 15.3. Tối thiểu hóa thay đổi không cần thiết

Không áp dụng hàng loạt một dashboard template không kiểm thử cho nhiều service nếu mỗi exporter có nhãn khác nhau. Một dashboard “dùng lại được” cần **hợp đồng metric/label ổn định**. Nếu `checkout` dùng `status` còn `payments` dùng `code`, việc chỉ đổi `$service` có thể khiến panel 5xx sai ngữ nghĩa. Cần chuẩn hóa instrumentation hoặc viết queries với phạm vi rõ thay vì giả vờ một selector xử lý được mọi schema.

## 16. Hiệu năng và cardinality khi biến có hàng nghìn lựa chọn

Biến Query không miễn phí: Grafana phải gọi Prometheus để lấy các giá trị nhãn và làm mới chúng khi dashboard tải hoặc cha thay đổi. Với nhiều variables phụ thuộc, một lần người dùng đổi environment có thể kéo theo nhiều requests.

### 16.1. Từ series label values đến chi phí TSDB

Giả sử một môi trường có:

```text
20 service × 40 instance/service = 800 instance choices
```

Nếu variable instance không lọc theo environment/service, Grafana có thể hỏi tất cả 800 instances, thậm chí nhiều hơn nếu có cluster khác hoặc series lịch sử. Sau khi bật `Repeat panel by instance` với `All`, nó có thể tạo **hàng trăm panels**, mỗi panel lại chạy một hoặc nhiều PromQL queries.

Chi phí không chỉ là dropdown dài:

- Prometheus xử lý truy vấn nhãn/series từ chỉ mục TSDB.
- Grafana duy trì dữ liệu template, refresh các variables con và nội suy mọi query.
- Panel queries tạo lưu lượng thêm cho Prometheus, có thể chạm query limits/timeout.
- Browser phải render nhiều biểu đồ; người dùng khó tìm instance cần điều tra.
- Khi regex All được xây từ mọi giá trị, chuỗi selector có thể dài và khó debug.

**Thiết kế tốt** là giảm số series **được lựa chọn/hiển thị** trước khi vẽ, không phải cứ tăng timeout và query concurrency.

### 16.2. Các cách tối ưu

1. **Giới hạn từ cha xuống con:** environment → service → instance; đừng lấy danh sách instance toàn Prometheus.
2. **Chọn metric nhẹ cho Label values:** `up` thường chỉ có một series/target cho từng job, thay vì một counter HTTP với hàng nghìn `route×method×code` combinations.
3. **Giảm số cấp phụ thuộc không cần thiết:** mỗi cấp có thể phát sinh request mới; chỉ dùng chiều thực sự cần triage.
4. **Đặt Refresh có chủ đích:** On dashboard load cho phần lớn label variables; On time range change khi query variable phụ thuộc `$__range` hoặc phạm vi thời gian.
5. **Tránh Repeat All trên hàng trăm instances:** giới hạn số lựa chọn hoặc chuyển sang bảng/tổng hợp service để drill-down.
6. **Cache dữ liệu lựa chọn hợp lý:** không cần query lại mọi giây khi list services ít thay đổi.
7. **Theo dõi query inspector và Prometheus response:** xem request nào chậm nhất, tránh tối ưu cảm tính.
8. **Chuẩn hóa labels ở instrumentation:** một biến dựa trên route có user ID động sẽ làm cả TSDB và UI nặng.
9. **Đặt giới hạn thời gian của dashboard hợp lý:** p95 hay rate trong nhiều tháng có thể tạo nhiều điểm/tốn tài nguyên dù variable filter đúng.
10. **Duy trì dashboard tổng quan và dashboard chi tiết riêng**, thay vì cố nhồi mọi metric của mọi instance vào một dashboard.

### 16.3. Cẩn trọng khi Regex của variable làm ngắn tên

Grafana có trường **Regex** ở variable editor để lọc hoặc trích nội dung hiển thị. Ví dụ giá trị instance:

```text
checkout-a.prod.svc:8080
checkout-b.prod.svc:8080
```

Bạn có thể dùng regex để trích phần host:

```regex
/^([^.:]+)/
```

Nhưng nếu regex chỉ giữ tên `checkout-a` mà giá trị được gửi vào PromQL không còn host:port gốc, selector `instance=~"checkout-a"` có thể **không khớp label value** nào trong TSDB. Đừng dùng regex thay đổi value để làm đẹp tên nếu không kiểm tra **Preview of values** và query được nội suy.

Nếu muốn label hiển thị thân thiện nhưng filter theo giá trị raw, nên dùng cơ chế text/value phù hợp của variable type và dashboard version đang dùng, hoặc giữ giá trị thật trong query và chỉnh legend. Việc cắt bỏ một phần của tên nhãn có thể khiến hai instances cùng hostname nhưng khác port **trùng lựa chọn**.

### 16.4. All rộng và thiếu nhãn

Một query:

```promql
sum by (service) (
  rate(http_requests_total{service=~".*"}[5m])
)
```

có thể bao gồm cả series **không có nhãn service** vì regex `.*` khớp chuỗi rỗng. Khi dữ liệu thiếu label, kết quả aggregated có thể xuất hiện dòng service rỗng, hoặc cộng traffic không đúng phạm vi. Để giới hạn vào series **có nhãn không rỗng**, dùng `service=~".+"` nếu điều đó phù hợp chính sách dữ liệu; nhưng tốt hơn hết vẫn là chuẩn hóa labels ở nguồn.

Trong dashboard đa tenant, wildcard chỉ là filter; nó không được xem như cơ chế cho phép/không cho phép truy cập. Quyền data source và backend policy phải đảm bảo người dùng không thể lấy metrics ngoài phạm vi được cấp.

## 17. Runbook: variable rỗng, panel rỗng hoặc sai môi trường

Một quy trình chẩn đoán nên đi từ **labels thực tế → query variable → interpolation → panel PromQL → target/data source**. Đừng sửa regex ngẫu nhiên trước khi biết tầng nào sai.

```mermaid
flowchart TD
    A["Dropdown trống hoặc panel sai"] --> B{"Prometheus có metric + labels đúng?"}
    B -->|Không| C["Kiểm tra Targets, discovery,<br/>relabeling và exporter"]
    B -->|Có| D{"Variable query trả lựa chọn?"}
    D -->|Không| E["Kiểm tra data source, Query type,<br/>Label/Metric selector và cha"]
    D -->|Có| F{"Các dependent variables cập nhật đúng?"}
    F -->|Không| G["Xem thứ tự, tên tham chiếu,<br/>Multi-value/All và Refresh"]
    F -->|Có| H{"Query panel sau interpolation hợp lệ?"}
    H -->|Không| I["Dùng Query inspector;<br/>so = với =~ và regex escaping"]
    H -->|Có| J{"Panel đúng nguồn + scope + thời gian?"}
    J -->|Không| K["Kiểm tra data source, range,<br/>instance labels và rate interval"]
    J -->|Có| L["Xem no-data, metric schema,<br/>query load và visualization"]
```

### 17.1. Bước 1 — Xem PromQL raw trên đúng data source

Với hệ thống ví dụ, vào Prometheus Expression Browser hoặc Grafana Explore:

```promql
up{job="app"}
```

Xem liệu các nhãn `environment`, `service`, `instance` xuất hiện đúng như kỳ vọng. Nếu không có `service`, variable `service` không thể tự sinh nó. Kiểm tra relabeling/metadata của target ở Prometheus.

**Câu hỏi xác minh:** instance `checkout-a:8080` có nhãn `environment="production"` hay chỉ có `job` và `instance`? Tên nhãn `environment` là ví dụ hay đúng schema đang dùng? Có label `cluster` cần giữ không?

### 17.2. Bước 2 — Test từng Query variable độc lập

Trong Variable editor, mở Preview of values:

1. `environment`: query Label values từ `up{job="app"}` phải trả danh sách mong đợi.
2. `service`: query selector có `environment=~"${environment:regex}"` phải trả service thuộc environment chọn.
3. `instance`: query selector có cả environment/service phải trả đúng instances.

Nếu variable cha chưa được tạo hoặc tên sai (ví dụ tham chiếu `$env` nhưng variable tên `environment`), variable con có thể trả rỗng hoặc query sai. Sửa tên tham chiếu và thứ tự.

### 17.3. Bước 3 — Phân biệt exact và multi-value matcher

Nếu preview hợp lệ khi chọn một service nhưng không hợp lệ khi chọn nhiều:

```promql
up{service="$service"}
```

đổi thành:

```promql
up{service=~"${service:regex}"}
```

Đồng thời kiểm tra **Include All** và Custom all value. Nếu đặt `.*`, hãy đối chiếu query panel có bị bỏ scope không. Khi label có dấu chấm, dấu cộng, dấu ngoặc, dùng formatter regex phù hợp thay vì `:raw`.

### 17.4. Bước 4 — Kiểm tra truy vấn thực sự gửi tới Prometheus

Trong panel, mở **Query inspector** hoặc công cụ inspect/query debug theo phiên bản. Xem PromQL **sau khi Grafana nội suy variables**:

```text
Mong đợi:
  up{environment=~"production",
     service=~"checkout",
     instance=~"(checkout-a:8080|checkout-b:8080)"}

Không mong đợi:
  up{environment="$environment",service="$service",instance="$instance"}
```

Nếu thấy biểu thức chưa được nội suy, có thể bạn đang dùng sai tên variable, dashboard đã thiếu variable, hay đang chép template vào **Prometheus UI** vốn không hiểu cú pháp Grafana. Kiểm tra thông tin về data source và thời gian query.

### 17.5. Bước 5 — Biến có lựa chọn nhưng panel vẫn không có dữ liệu

Những trường hợp cần tách riêng:

- **Metric mismatch:** variable dùng `up` có đủ labels, nhưng `http_requests_total` không mang `service` hoặc metric tên khác.
- **Time mismatch:** query rate có cửa sổ quá ngắn so scrape interval, hoặc dashboard time range không có samples.
- **Staleness:** label values còn lịch sử nhưng instant query không có sample.
- **Replica mismatch:** instance của Node Exporter khác instance của ứng dụng.
- **Filters không nhất quán:** một panel giữ `environment`, panel khác chỉ lọc `service` nên gộp production/staging.
- **No traffic:** counter HTTP có thể chưa tồn tại cho một status/route, hoặc tỷ lệ lỗi không có tử số.
- **Data source mismatch:** variable từ Prometheus A, panel từ Prometheus B.

Chạy **metric selector của panel** trực tiếp trong Explore với giá trị cụ thể trước khi thêm `rate`/`sum`/`histogram_quantile`:

```promql
http_requests_total{
  job="app",
  environment="production",
  service="checkout",
  instance="checkout-a:8080"
}
```

Nếu raw vector đã rỗng, cần sửa **schema/selector/source** trước, không chỉnh histogram hay legend.

### 17.6. Bước 6 — Kiểm tra Refresh và thời gian

Nếu variable query dùng `query_result(max_over_time(...[${__range_s}s]))` mà Refresh chỉ On dashboard load, thay time range có thể làm dropdown không phản ánh lựa chọn theo thời gian mới. Đặt **On time range change** khi variable query thật sự phụ thuộc time range.

Với Label values, On dashboard load thường đủ cho danh sách ít đổi. Tuy nhiên nếu service mới deploy, người xem có thể cần reload hoặc làm mới variable để thấy giá trị mới. **Không đặt refresh cực thường xuyên cho biến ít thay đổi** chỉ để xử lý một trường hợp triển khai hiếm.

### 17.7. Bước 7 — Kiểm tra phạm vi bảo mật

Nếu production không xuất hiện ở variable nhưng Prometheus API thực vẫn có series production, **đừng nghĩ Grafana đã chặn quyền**. Variable editor có thể cố ý lọc/ẩn production, trong khi người dùng vẫn có quyền query data source. Đối với môi trường cần tách quyền, xem cấu hình data source/tenant access tại backend và Grafana permissions.

### 17.8. Bảng lỗi nhanh

| Triệu chứng | Nguồn gốc khả dĩ | Kiểm tra/sửa |
| --- | --- | --- |
| Environment dropdown rỗng | Prometheus không có label `environment`, Metric selector sai | Xem `up` raw, API label values |
| Service dropdown không thay đổi theo environment | Query service không tham chiếu variable cha | Thêm environment matcher, sửa tên biến |
| Instance dropdown chứa các host ngoài service | Thiếu scope `service` ở query instance | Thêm service + environment matchers |
| Một giá trị chạy, Multi-value rỗng | Dùng `=` với regex/multi selection | Dùng `=~"${var:regex}"` |
| All trả dữ liệu môi trường khác | Custom All `.*` và bỏ điều kiện environment | Giữ tất cả scope trong panel query |
| All kéo cả service không có nhãn | `service=~".*"` khớp chuỗi rỗng | Dùng phạm vi chặt, xem label coverage |
| Instance có trong dropdown nhưng `up` rỗng | Series lịch sử, target rời discovery | Xem Prometheus Targets, instant query |
| Panel p95 sai hoặc rỗng | Không đúng histogram labels/le hoặc thiếu bucket | Xem raw bucket, rate, aggregation |
| CPU panel rỗng theo app instance | App port khác Node Exporter port | Dùng mapping node hoặc metrics phù hợp |
| Grafana dashboard tải chậm | Chain quá sâu, regex dài, quá nhiều panels | Thu hẹp variables và giảm repeat |
| Chọn service khác nhưng title vẫn “Checkout” | Title hard-coded | Dùng `${service:text}` hoặc title chung |
| Link đến dashboard khác làm mất scope | Không truyền `var-environment`/`var-service` | Dùng dashboard link include variables |
| Một panel gộp nhầm services | `sum(...)` không giữ `service` | Dùng `sum by(service,...)` theo mục tiêu |
| Variable chỉnh được nhưng dữ liệu vượt quyền | Tưởng dropdown là kiểm soát truy cập | Áp dụng quyền ở data source/backend |
| Regex trích tên instance làm panel rỗng | Variable value bị cắt sai | Xem preview, ưu tiên giữ raw label value |

## 18. Bài lab: xây dashboard chọn environment → service → instance

**Mục tiêu:** tạo một dashboard dùng lại được trên Prometheus data source trong Grafana, có ba dropdown phụ thuộc, một panel `up`, một panel QPS và một panel tỷ lệ lỗi 5xx. Thử cả chọn một và chọn nhiều instances mà không gộp nhầm môi trường.

### Điều kiện đầu vào

- Có quyền **Edit dashboard** trong một Grafana thử nghiệm.
- Đã kết nối Prometheus data source tương ứng.
- Prometheus có các time series hoặc một tập metrics mô phỏng tương tự phần 2 với `environment`, `service`, `instance`.
- Nếu không có `http_requests_total`, chọn metric counter nghiệp vụ có thật và điều chỉnh `code`/`method` tương ứng.
- Không chạy stress test hay sửa scrape/relabeling ở production chỉ để tạo dữ liệu lab.

### Bước 1 — Kiểm tra data source và nhãn nguồn

Trong Grafana **Explore**, chọn đúng Prometheus data source rồi chạy:

```promql
up{job="app"}
```

Đọc ít nhất hai sample có nhãn khác nhau. Ghi lại:

```text
environment: production/staging hay một tên khác?
service:     checkout/payments hay một nhãn khác?
instance:    hostname:port hay id của target?
job:         app hay một job cụ thể?
```

Nếu những labels này không tồn tại, phải sửa lại kế hoạch variable cho phù hợp dữ liệu, không tạo dashboard giả rồi kết luận Grafana lỗi.

### Bước 2 — Tạo dashboard mới và chọn data source

Tạo một dashboard trống trong Grafana thử nghiệm. Đặt tên có nghĩa như “Prometheus | Service Overview”. Vào **Dashboard options/settings → Variables**, thêm Query variable `environment` với Query type **Label values**, label `environment`, Metric `up{job="app"}`.

Xác nhận Preview có production/staging. Đặt **Sort = Alphabetical** và **Refresh = On dashboard load**. Có thể tắt Multi-value cho environment ở bước đầu để thử một môi trường tại một thời điểm.

### Bước 3 — Tạo variable service

Thêm Query variable:

```text
Name: service
Query type: Label values
Label: service
Metric:
  up{job="app",environment=~"${environment:regex}"}
Multi-value: On
Include All: On
```

Lưu và đổi Environment từ production sang staging. Kiểm tra Preview có các services đúng với từng môi trường.

### Bước 4 — Tạo variable instance

Thêm Query variable:

```text
Name: instance
Query type: Label values
Label: instance
Metric:
  up{job="app",environment=~"${environment:regex}",service=~"${service:regex}"}
Multi-value: On
Include All: On
```

Thứ tự Variables phải là `environment → service → instance`. Kiểm tra đổi `service=checkout` sang payments sẽ đổi dropdown instances tương ứng.

### Bước 5 — Panel “Scrape health”

Tạo panel trên Prometheus:

```promql
up{
  job="app",
  environment=~"${environment:regex}",
  service=~"${service:regex}",
  instance=~"${instance:regex}"
}
```

Gợi ý:

- Visualize dạng State timeline hoặc Time series.
- Label hiển thị `{{service}} / {{instance}}`.
- Có thể dùng value mappings 1=UP, 0=DOWN ở tầng visualization, nhưng **series vắng mặt không có nghĩa 0**.
- Thử chọn một instance và All; đối chiếu các dòng output.

### Bước 6 — Panel “Request rate”

Tạo panel thứ hai:

```promql
sum by (environment, service) (
  rate(http_requests_total{
    job="app",
    environment=~"${environment:regex}",
    service=~"${service:regex}",
    instance=~"${instance:regex}"
  }[$__rate_interval])
)
```

Đặt unit là **requests/sec**, hoặc “ops/sec” tùy cách trình bày Grafana. Dùng legend `{{environment}} / {{service}}`.

Thử chọn 2 services trong cùng environment và xác nhận có **hai series** (khi cả hai có dữ liệu), không phải một tổng thiếu nhãn. Nếu truy vấn không có dữ liệu, xem metric thật, scrape cadence và window, không vội đổi `$__rate_interval` sang một số cực lớn.

### Bước 7 — Panel “5xx (%)”

Thêm panel theo biểu thức ở phần 10.4, dùng cùng environment/service/instance selectors ở cả hai vế. Kiểm tra:

- Tử số chỉ chứa HTTP 5xx.
- Mẫu số bao gồm toàn bộ request đúng scope.
- Labels `environment`, `service` còn sau aggregation ở hai vế.
- Unit là **percent 0–100**, vì query đã nhân 100.
- Zero traffic/no-data được phân biệt với lỗi rate thực sự bằng 0.

### Bước 8 — Test Multi-value và All

Thử bốn kịch bản:

| Test | Chọn | Kết quả cần kiểm tra |
| --- | --- | --- |
| A | Production / checkout / 1 instance | Panel chỉ hiển thị đúng instance đó |
| B | Production / checkout / All instances | Panel QPS cộng tất cả replicas checkout trong production |
| C | Production / checkout + payments / All | Panel per-service phân tách checkout và payments |
| D | Staging / checkout / All | Không có dòng production trong panel |

Nếu C tạo một dòng QPS gộp cả hai service, cần kiểm tra query còn `sum by(environment,service)` hay đã vô tình `sum(...)` toàn bộ. Nếu D xuất hiện production, xem label/scope trong panel và giá trị Custom All.

### Bước 9 — Test Query inspector và stale target

Mở Query inspector để xem biểu thức sau interpolation. Ví dụ chọn production/checkout:

```promql
up{job="app",environment=~"production",service=~"checkout",instance=~"(checkout-a:8080|checkout-b:8080)"}
```

Đây là một **kết quả nội suy minh họa về mặt ý nghĩa**; Grafana có thể tạo regex với escaping/ngoặc khác nhưng tương đương. Kiểm tra dữ liệu trả về và nhãn thật, không dựa vào việc regex phải giống chuỗi minh họa tới từng ký tự.

Nếu một instance đã rời discovery nhưng vẫn thấy ở dropdown, mở Prometheus Targets và instant query `up`. Không xóa giá trị khỏi dropdown bằng một regex lọc tên tùy tiện; cần hiểu đó là **dữ liệu lịch sử**, stale series hay lỗi discovery.

### Bước 10 — Lưu, xuất JSON và kiểm thử link

Lưu dashboard trong thư mục thử nghiệm có quyền phù hợp. Xuất dashboard JSON để lưu version control theo quy trình tổ chức. Nếu có dashboard drill-down:

- Đặt destination variable names nhất quán.
- Kiểm tra chuyển environment/service/instance sang dashboard mới.
- Kiểm tra link từ panel nhiều services đến đúng service được nhấp.
- Kiểm tra cả người dùng có quyền xem và người dùng không có quyền dữ liệu production theo chính sách backend.

**Tiêu chí đạt lab:** có thể đổi environment và service mà không chỉnh PromQL bằng tay; instance dropdown chỉ có lựa chọn phù hợp; Multi-value/All dùng `=~` và không lẫn scope; dashboard hiển thị rõ đơn vị và có thể debug query sau nội suy.

## 19. Bài tập vận dụng có đáp án

### Bài 1 — Chọn đúng loại variable

Bạn muốn một dropdown `service` tự xuất hiện service mới sau khi deploy. Chọn **Custom** hay **Query**?

**Đáp án:** Ưu tiên **Query** với Prometheus **Label values** của label `service` và selector metric/job phù hợp. Custom chỉ phù hợp khi danh sách được quản trị thủ công và ít thay đổi; nó không tự đồng bộ service mới.

### Bài 2 — Tạo dependency từ environment tới service

Variable `environment` có giá trị production hoặc staging. Hãy viết Metric selector cho Query variable `service`, đảm bảo có thể bật Multi-value trong tương lai.

**Đáp án:**

```text
Query type: Label values
Label: service
Metric: up{job="app",environment=~"${environment:regex}"}
```

Khi đổi environment, Grafana tìm lại những service có label environment khớp.

### Bài 3 — Tạo dependency hai tầng cho instance

Hãy viết Metric selector cho variable instance phụ thuộc environment và service.

**Đáp án:**

```text
Query type: Label values
Label: instance
Metric: up{job="app",environment=~"${environment:regex}",service=~"${service:regex}"}
```

Nó phải được đặt sau hai variables cha trong danh sách để giao diện dễ hiểu và dependency rõ ràng.

### Bài 4 — Vì sao Multi-value không hoạt động với `=`?

Người dùng chọn checkout và payments, panel:

```promql
up{service="$service"}
```

không có kết quả.

**Đáp án:** Một label value không bằng nguyên biểu thức regex tổng hợp. Dùng:

```promql
up{service=~"${service:regex}"}
```

để Grafana tạo bộ lọc tương ứng nhiều lựa chọn.

### Bài 5 — Custom All `.*` có an toàn không?

Dashboard dùng `service=~"${service:regex}"`, cho Custom All = `.*`. Một số series không có nhãn service vẫn xuất hiện.

**Đáp án:** `.*` khớp chuỗi rỗng nên cũng có thể khớp label thiếu trong selector Prometheus. Nếu cần chỉ các series có nhãn service không rỗng, cân nhắc `.+` và phải kiểm tra semantics. Đừng dùng wildcard rộng làm mặc định khi dashboard phục vụ triage một service; giữ environment/job/cluster scope và chuẩn hóa nhãn từ nguồn.

### Bài 6 — Vì sao p95 gộp sai?

Một query panel:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service=~"${service:regex}"
    }[$__rate_interval])
  )
)
```

Khi chọn checkout và payments, nó trả một giá trị p95 chung. Có đúng mục tiêu p95 **theo từng service** không?

**Đáp án:** **Không**. `sum by(le)` đã loại `service` và gộp tất cả request trong selector thành một phân phối. Sửa:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket{
      service=~"${service:regex}"
    }[$__rate_interval])
  )
)
```

Trong môi trường multi-environment, thêm `environment` vào selector và `by(...)` theo định nghĩa panel.

### Bài 7 — Source metric khác nhau giữa biến và panel

Dropdown instance dùng `up{job="app"}` có `checkout-a:8080` nhưng panel CPU dùng `node_cpu_seconds_total{instance=~"${instance:regex}"}` lại rỗng.

**Đáp án:** `instance` của ứng dụng có thể là cổng 8080, còn Node Exporter là cổng 9100. Hai metric không có chung identity theo tên label. Phải có mapping `node/cluster` hoặc chọn metrics process/container thích hợp; không sửa bằng cách bỏ mọi filter host rồi gọi đó là CPU checkout.

### Bài 8 — Nhãn thiếu khi chọn nhiều môi trường

Một dashboard cho phép `environment=All` nhưng query:

```promql
sum(rate(http_requests_total{service=~"${service:regex}"}[$__rate_interval]))
```

đang hiển thị “Production checkout QPS”.

**Đáp án:** Query không hề giới hạn `environment` nên có thể cộng cả production/staging. Sửa bằng environment matcher và aggregation theo `environment,service` nếu muốn đa môi trường; hoặc tắt All cho variable environment và đảm bảo panel title phản ánh lựa chọn.

### Bài 9 — Lỗi khi chép query sang Prometheus rules

Một recording rule có:

```promql
rate(http_requests_total{service=~"$service"}[$__rate_interval])
```

**Đáp án:** Rule engine của Prometheus **không biết** Grafana variables. Thay bằng selector cố định đúng mục tiêu, ví dụ `{service="checkout"}` và range `[5m]` hoặc một recording rule tổng hợp theo service:

```promql
sum by (service) (
  rate(http_requests_total{job="app"}[5m])
)
```

Rule cuối tạo một output per-service và có thể dùng chung cho dashboard nhiều service.

### Bài 10 — Query Result variable và lựa chọn đã “biến mất”

Variable instance sử dụng `query_result(topk(5,...))` thay vì Label values. Một instance thứ sáu không còn xuất hiện dù target vẫn UP.

**Đáp án:** Nó bị loại khỏi **top 5 theo biểu thức hiện tại**, không nhất thiết biến mất khỏi TSDB hay discovery. Khi cần toàn bộ instances, dùng Label values hoặc một biến scoped phù hợp; top-N chỉ phù hợp khi mục tiêu là xếp hạng.

### Bài 11 — Chọn Refresh

Variable `instance` dùng một Query result phụ thuộc `$__range`. Dashboard chuyển từ 1 giờ sang 24 giờ nhưng dropdown không cập nhật.

**Đáp án:** Đặt Refresh **On time range change** và kiểm tra query có dùng built-in time variables đúng cách. Nếu là Label values thuần ít đổi, On dashboard load có thể phù hợp hơn để tránh query liên tục.

### Bài 12 — Tại sao dashboard link chuyển sai service?

Nguồn dashboard cho chọn `service=checkout,payments`, người dùng nhấp series `payments` nhưng destination dashboard cũng nhận cả checkout và payments.

**Đáp án:** Link đã truyền **dashboard variable đa giá trị** thay vì **label service của chính series được nhấp**. Với data link đi từ một series cụ thể, dùng field/series labels của Grafana để chuyển đúng service. Kiểm tra cả trường `environment` và quyền data source ở destination.

### Bài 13 — Tại sao chọn All lại làm dashboard chậm?

Một environment có 80 services; mỗi service có 25 instances. Dashboard bật All cho mọi biến và Repeat panel theo instance, mỗi panel chạy 3 PromQL queries.

**Đáp án:** Về mặt số lượng, environment có thể có `80 × 25 = 2.000` instances. Nếu repeat cho mỗi instance và mỗi instance chạy 3 queries thì dashboard có thể phát sinh tới **6.000 panel queries** trong một lần render (con số minh họa, còn phụ thuộc tối ưu hóa và thực tế). Ngoài ra còn truy vấn biến, nội suy và chi phí browser. Giải pháp là **phân tầng dashboard**, giới hạn lựa chọn instance theo service, giảm repeat, sử dụng bảng/tổng hợp hoặc drill-down thay vì nâng timeout vô hạn.

### Bài 14 — Chọn regex formatter

Service có tên literal `api.v2`. Dashboard dùng `service=~"${service:raw}"` và thấy cả service tên `apiXv2`.

**Đáp án:** `.` có ý nghĩa “bất kỳ một ký tự” trong regex khi không được escape. Dùng `${service:regex}` để Grafana escape các giá trị được chọn; nếu chỉ chọn một giá trị chắc chắn, có thể dùng exact match `service="$service"` trong ngữ cảnh single-value. Không tự bypass escaping khi label có ký tự đặc biệt.

### Bài 15 — Instance vẫn ở dropdown nhưng không còn UP

Giá trị `instance="checkout-old:8080"` còn trong dropdown, nhưng panel `up` hiện tại không có series đó.

**Đáp án:** Label values có thể phản ánh **series lịch sử**, không chỉ active targets. Kiểm tra `/api/v1/targets?state=active` và instant query `up`. Nếu target đã rời discovery, `up` không nhất thiết trả 0. Muốn cảnh báo mất replica, phải có nguồn desired/expected replicas tương ứng.

## 20. Checklist triển khai dashboard variables cho production

| Kiểm tra | Tiêu chí đạt |
| --- | --- |
| Hợp đồng labels có thật? | Prometheus có `environment,service,instance` đúng tên và ý nghĩa |
| Có hiểu target identity? | Nếu multi-cluster, giữ `cluster/namespace` cần thiết |
| Variable cha có scope rõ? | `environment` không tự quét dữ liệu ngoài data source được phép |
| Service variable phụ thuộc đúng? | Selector dùng `environment=~"${environment:regex}"` |
| Instance variable phụ thuộc đủ? | Selector dùng cả environment và service |
| Thứ tự variables hợp lý? | Cha trước con, labels UI dễ hiểu |
| Query type hiện đại? | Ưu tiên Label values/Query result thay Classic query cho dashboard mới |
| Multi-value/All đã được thử? | Panel dùng `=~` và formatter regex phù hợp |
| Custom All đã được review? | Không dùng wildcard rộng khi scope/permission chưa phù hợp |
| Không làm thay đổi nhãn thật? | Formatter/Regex không vô tình cắt giá trị instance |
| Panel giữ đúng scope? | Mọi query filter environment/service/instance hoặc ghi rõ trường hợp bỏ filter |
| Aggregation theo mục tiêu? | Per-service giữ `service`; per-instance giữ `instance`; p95 gộp bucket trước |
| Đúng đơn vị? | QPS, errors/sec, error %, latency seconds/ms phân biệt rõ |
| Rate window hợp lý? | `$__rate_interval` phù hợp scrape interval của backend |
| Không nhầm nguồn metric? | App instance khác node/container identity được xử lý |
| Refresh có mục đích? | Time-range-dependent variables được làm mới khi đổi range |
| Khi thiếu dữ liệu có chẩn đoán? | Phân biệt dropdown lịch sử, `up=0`, vector rỗng, scrape lỗi |
| Repeat có giới hạn? | Không tạo hàng nghìn panels vì All |
| Query latency được quan sát? | Đã thử Query inspector và số lượng requests |
| URLs và links giữ scope? | Destination nhận `var-environment/service/instance` đúng ý định |
| Quyền truy cập là ở backend? | Không dùng dropdown/ẩn variable thay cho RBAC |
| Dashboard được version control? | JSON model và datasource UID được review trước rollout |
| Có thể rollback? | Có phiên bản dashboard trước khi đổi variables hoặc query |
| Có kiểm thử nhiều service? | Production/staging và một/nhiều/All đã chạy trong staging |

## 21. Ghi nhớ

Grafana variables giúp dùng **một dashboard** cho nhiều service, môi trường và instance mà không sao chép hoặc sửa query thủ công. Cơ chế cốt lõi của bài là:

```text
Prometheus labels:
  environment, service, instance
          |
          v
Grafana Query variables:
  environment → service → instance
          |
          v
Grafana interpolation:
  ${environment:regex}
  ${service:regex}
  ${instance:regex}
          |
          v
PromQL gửi tới Prometheus:
  metric{environment=~"...",service=~"...",instance=~"..."}
          |
          v
Time series / Stat / Table / Dashboard link
```

**Năm nguyên tắc cần nhớ:**

1. **Nhãn Prometheus là dữ liệu gốc, variable Grafana là giao diện lựa chọn.** Không có nhãn `service` ở series thì việc tạo variable cùng tên không sinh được giá trị.
2. **Thiết kế variable phụ thuộc từ phạm vi lớn đến nhỏ.** Environment → service → instance giúp tránh chọn nhầm replica ở môi trường khác, đồng thời giảm số lựa chọn phải tải.
3. **Dùng `=~` và escaping đúng khi chọn nhiều giá trị.** Với Multi-value/All, `=` thường không có ý nghĩa mong muốn; Custom All `.*` có thể làm query quá rộng hoặc khớp series thiếu nhãn.
4. **Luôn giữ scope trong PromQL và aggregation.** Dropdown đúng chưa đủ: nếu panel bỏ `environment` hoặc `sum by(service)`, đồ thị có thể gộp dữ liệu sai. Metric, nhãn, units và window phải được kiểm tra ở từng panel.
5. **Biến không phải hệ thống phân quyền hay phép đo sức khỏe.** Dropdown thấy instance không chứng minh target còn active; ẩn production trong Grafana không chặn truy vấn production nếu data source/backend vẫn cấp quyền.

Khi tích hợp với Prometheus, service discovery, relabeling, recording/alerting rules và Grafana, biến dashboard là lớp **điều hướng và phân vùng truy vấn**, còn tính đúng của số liệu bắt nguồn từ instrumentation, labels, metric semantics và PromQL. Một dashboard có thể chọn đủ loại service nhưng chỉ đáng tin khi mỗi lựa chọn vẫn dẫn tới **dữ liệu đúng nguồn, đúng thời gian và đúng quần thể**.

### Tài liệu tham khảo chính thức

- [Grafana — Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/): Query variable types, Label values, Multi-value/All và `$__rate_interval`.
- [Grafana — Dashboard variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/): vai trò variables trong queries, titles, links và panels.
- [Grafana — Add variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/add-template-variables/): cách cấu hình Query/Custom/Data source variables, refresh và selection.
- [Grafana — Advanced variable configurations](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/advanced-variables/): chained variables, thứ tự, regex và những ảnh hưởng của nhiều tầng phụ thuộc.
- [Grafana — Variable syntax](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/variable-syntax/): `$var`, `${var}`, `:regex`, `:raw`, `:text`, `:queryparam` và escaping.
- [Grafana — Dashboard links](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/manage-dashboard-links/): liên kết giữa dashboards và truyền variable context.
- [Grafana — Configure repeating panels](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard/#configure-repeating-panels): lặp panels và rows theo variable.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): selector labels và instant/range vectors.
- [Prometheus — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): exact/regex matchers và aggregation `sum by(...)`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/label/.../values`, `/series`, `/targets` để xác minh label/target.
