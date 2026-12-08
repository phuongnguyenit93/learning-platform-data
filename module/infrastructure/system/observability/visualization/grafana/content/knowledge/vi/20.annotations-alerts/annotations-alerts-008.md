# Liên kết dashboard và panel với quy tắc cảnh báo trong Grafana

## 1. Mục tiêu: cảnh báo phải đưa người trực đến đúng bằng chứng

Một quy tắc Grafana Alerting báo **tỷ lệ HTTP 5xx của dịch vụ checkout vượt 3% trong 5 phút**. Người nhận được thông báo có thể biết *cái gì* đang bất thường, nhưng thường còn cần xác định:

- **Dịch vụ và môi trường nào** đang bị ảnh hưởng?
- **Cảnh báo bắt đầu lúc nào**, vẫn firing hay đã resolved?
- Tỷ lệ lỗi có thật sự tăng, **mẫu số request** có đủ lớn hay không?
- Trên biểu đồ, có **triển khai, thay đổi cấu hình hoặc mất telemetry** đúng giai đoạn đó không?
- Cần mở **Prometheus metrics, Loki logs hay Tempo traces** để tìm thêm bằng chứng?

Liên kết một **alert rule** tới **dashboard/panel** giúp người trực đi từ thông tin cảnh báo sang đúng vùng trực quan hóa đã được thiết kế để điều tra. Tuy nhiên, **mối liên kết này không đồng nghĩa quy tắc và panel dùng chung cấu hình đánh giá**. Alert rule vẫn có vòng đời và quy trình thực thi riêng.

Bài thuộc chương **Chú thích và cảnh báo** của mô-đun `OBSERVABILITY_VISUALIZATION_GRAFANA`. Người học thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs, traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

### Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt **quy tắc Grafana-managed alerting**, **định nghĩa panel**, **dashboard link** và **metadata liên kết alert ↔ panel**.
2. Chọn đúng **dashboard, panel, data source, biến, labels, cửa sổ đánh giá** và ngữ cảnh thời gian cho một cảnh báo.
3. Cấu hình/kiểm tra liên kết **Dashboard and panel** trong giao diện quản lý alert rule **nếu phiên bản và loại rule hỗ trợ**.
4. Hiểu rằng **panel query, transformations, variables, thresholds** không tự trở thành **alert query, expressions, pending period và notification routing**.
5. Điều tra một alert từ **rule/alert instance → dashboard panel → Explore Prometheus/Loki → Tempo trace** khi có dữ liệu tương quan.
6. Kiểm thử **Normal, Pending, Alerting/Firing, Recovering, No Data, Error, Missing Series**, thời gian, quyền, notification links và tính tương thích khi provision/nâng cấp.
7. Tránh các lỗi phổ biến: panel UID/ID đổi, biến service không được gán, ratio 0–1 bị hiểu sai là %, link trỏ nhầm tenant và alert vẫn chạy sau khi panel bị xóa.

> **Nguyên tắc:** Alert rule quyết định **khi nào cần phản ứng**; dashboard/panel giúp người trực **xem bằng chứng và điều tra**. Liên kết tốt kết nối hai mục đích đó, nhưng **không biến chúng thành một cấu hình duy nhất**.

## 2. Bốn đối tượng độc lập trong luồng cảnh báo

| Đối tượng | Trách nhiệm | Ví dụ | Không được giả định |
|---|---|---|---|
| **Panel** | Truy vấn và trình bày dữ liệu theo dashboard/time range | Time series `HTTP 5xx ratio` | Threshold màu đỏ của panel tự tạo alert |
| **Dashboard** | Tổ chức panels, variables, links và bố cục điều tra | `Checkout Observability` | Dashboard variable tự truyền được vào mọi alert query |
| **Grafana-managed alert rule** | Truy vấn/evaluate theo lịch, xử lý điều kiện, trạng thái và labels | `checkout_http_5xx_ratio_high` | Sửa panel query cũng tự sửa rule query |
| **Alert instance / notification** | Trạng thái của một tập labels cụ thể và thông tin đưa tới người trực | `service=checkout, environment=prod` đang firing | Người nhận thông báo chắc chắn có quyền mở panel đích |

Thêm một thành phần hữu ích: **runbook hoặc incident tool** — nơi mô tả bước khắc phục, người phụ trách và lịch sử điều tra. Dashboard link có thể dẫn đến bằng chứng, còn runbook link dẫn đến **quy trình ứng phó**.

### 2.1. Sơ đồ luồng từ dữ liệu tới người trực

```mermaid
flowchart TD
    P[Prometheus / Loki metrics<br/>dữ liệu được phép truy vấn]
    R[Grafana-managed alert rule<br/>query + expressions + evaluation]
    I[Alert instance<br/>labels + state + timestamps]
    N[Notification policies<br/>contact points / templates]
    U[Người trực nhận thông báo]
    D[Dashboard / panel được liên kết<br/>time series + breakdown]
    E[Explore Prometheus / Loki<br/>kiểm chứng query]
    T[Tempo trace view<br/>nếu có trace_id]
    P --> R --> I --> N --> U
    I -.->|metadata dashboard/panel| D
    U -->|View dashboard/panel| D
    D -->|Inspect / Explore| E
    E -->|logs, exemplar hoặc data link| T
```

Đường liên kết chấm trong sơ đồ là **metadata điều hướng**, không phải luồng đồng bộ giá trị hoặc quyền. Nếu panel bị đổi tên, đổi ID, xóa hoặc dashboard chuyển instance, cần kiểm tra lại liên kết.

## 3. “Liên kết với panel” nghĩa là gì?

Trong các bản Grafana Alerting có hỗ trợ, lúc tạo/sửa một **Grafana-managed alert rule**, người biên tập có thể chọn **dashboard và panel** để liên kết; tên nhóm tùy chọn thường được hiểu là **Link dashboard and panel** hoặc tương đương. Cách thao tác và nơi tùy chọn xuất hiện thay đổi theo phiên bản, quyền và loại rule.

Ý nghĩa chính:

1. Rule có thông tin nhận diện **dashboard UID** và **panel ID** hoặc liên kết nội bộ tương đương.
2. Trang quản lý rule/alert instance và một số loại thông báo có thể đưa ra **đường điều hướng tới dashboard/panel**.
3. Người trực dùng đường đó để xem diễn biến quanh khoảng xảy ra cảnh báo.
4. Cấu hình alert vẫn được **đánh giá độc lập** theo nguồn dữ liệu, expressions, evaluation group, pending và policy của nó.

### 3.1. Cái gì **không** xảy ra chỉ vì liên kết?

- Alert **không tự lấy** phép tính `Last`, `Max` hoặc transformation từ panel.
- Dashboard variables như `$service` hoặc `$environment` **không tự biến thành template variables hợp lệ trong alert evaluation**.
- Ngưỡng màu đỏ trên Stat/Gauge **không tự là alert threshold**.
- Thay query ở panel **không đảm bảo** rule query được cập nhật.
- Thay ngưỡng ở rule **không đảm bảo** thresholds của panel đổi theo.
- Xóa panel hoặc dashboard **không phải** thao tác tắt/xóa rule có chủ đích.
- Người xem nhận URL panel **không được tự cấp** quyền query nguồn metrics/logs/traces.

**Lưu ý về loại rule:** Grafana có thể hiển thị **Grafana-managed** và **data-source-managed** alert rules tùy nguồn/kiến trúc. Không mặc định mọi rule do Prometheus/Mimir/Ruler quản lý đều hỗ trợ cùng thao tác Link dashboard/panel hoặc cùng cách lưu metadata. Phải xác nhận trên đúng instance, rule type và phiên bản.

### 3.2. Metadata của alert rule khác dashboard annotation

Từ **annotation** trong Grafana có thể chỉ:

- **Dashboard annotation:** vạch/vùng đánh dấu deploy, config change, incident trên trục thời gian.
- **Alert rule annotations:** metadata mô tả như `summary`, `description`, `runbook_url` phục vụ alert context/notification.
- **Metadata liên kết dashboard/panel:** thông tin điều hướng được hệ thống xử lý theo khả năng phiên bản.

Ba khái niệm có thể phối hợp nhưng **không tương đương**. Việc ghi text “View checkout panel” vào `summary` không bảo đảm Grafana sẽ tạo đúng link nội bộ đến panel.

## 4. Một kịch bản xuyên suốt: checkout tăng HTTP 5xx

Giả sử ứng dụng phát counter `http_requests_total` với các labels:

```text
service:     checkout | catalog | payment
environment: prod | staging
status:      200 | 302 | 400 | 500 | 503 ...
instance:    pod/target tương ứng
```

**Các tên metric, label, service và ngưỡng trong bài là ví dụ học tập.** Cần kiểm chứng instrumentation thực tế trong Explore. Đội SRE muốn cảnh báo khi:

- **5xx ratio** của một service trong môi trường prod **lớn hơn 3%**;
- Lưu lượng đủ để tỷ lệ đáng quan tâm (ví dụ **ít nhất 5 requests/giây**);
- Điều kiện kéo dài một **pending period** phù hợp (ví dụ **3 phút**);
- Alert instance giữ labels `service` và `environment` để người trực biết đối tượng;
- Liên kết tới panel `HTTP 5xx ratio by service` trên dashboard `Service Observability – Details`.

### 4.1. Kết quả mong đợi

| Thành phần | Giá trị minh họa | Ý nghĩa |
|---|---|---|
| Panel | Raw ratio `0.042`, hiển thị **4,2%** | Tình hình quan sát theo time range hiện tại |
| Alert query | Ratio tính trên window cố định `[5m]` | Dữ liệu rule dùng tại mỗi lần evaluation |
| Alert condition | Ratio > `0.03` và throughput đủ lớn | Quyết định có vượt ngưỡng không |
| Pending period | 3 phút | Điều kiện phải duy trì theo cơ chế của rule |
| Alert labels | `service=checkout`, `environment=prod` | Nhận diện alert instance |
| Linked panel | `HTTP 5xx ratio by service` | Điểm bắt đầu điều tra |
| Runbook | `HTTP 5xx investigation` | Các bước nghiệp vụ cần thực hiện |

**Điều đặc biệt quan trọng:** nếu panel dùng **Percent (0.0–1.0)** thì `0.042` được trình bày thành **4,2%**. Khi rule so ratio raw, ngưỡng **3%** là `0.03`, **không phải `3`**. Việc đặt ngưỡng `3` trên tỷ số 0–1 sẽ khiến điều kiện gần như không thể đạt.

## 5. Thiết kế alert query có cùng ngữ nghĩa với panel

### 5.1. Panel query từ Prometheus

Một dashboard cho người xem chọn service có thể dùng:

```promql
sum by (service, environment) (
  rate(
    http_requests_total{
      environment="prod",
      service=~"${service:regex}",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum by (service, environment) (
  rate(
    http_requests_total{
      environment="prod",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
```

Ở đây `${service:regex}` và `$__rate_interval` là ngữ cảnh **dashboard/panel** nếu cấu hình variables tương ứng và datasource hỗ trợ. Query trả tỷ số 0–1 khi tử/mẫu có cùng population, mẫu số tồn tại và hợp lệ.

**Không copy nguyên query có dashboard template variables vào Grafana-managed alert rule** rồi mong server sẽ dùng dropdown của một người xem. Việc evaluate alert chạy **server-side**, độc lập với trạng thái tương tác của dashboard.

### 5.2. Alert query có bộ lọc xác định và thời lượng cố định

Ví dụ PromQL cho rule:

```promql
sum by (service, environment) (
  rate(
    http_requests_total{
      environment="prod",
      status=~"5.."
    }[5m]
  )
)
/
sum by (service, environment) (
  rate(
    http_requests_total{
      environment="prod"
    }[5m]
  )
)
```

Query trả một chuỗi/giá trị theo từng **service, environment** ở các thời điểm được đánh giá. Phần rule xác định **expression/threshold** trên kết quả đó. Cần chọn query output/reduction phù hợp loại rule và nguồn; không mọi data source hỗ trợ alert query theo cùng cách.

Một query **Throughput** riêng để xác nhận đủ traffic:

```promql
sum by (service, environment) (
  rate(
    http_requests_total{
      environment="prod"
    }[5m]
  )
)
```

Trong một rule có nhiều queries/expressions, phải giữ **labels join/đối chiếu** chính xác: tỷ lệ của checkout không được kết hợp nhầm throughput của catalog. Nếu giao diện biểu thức alerting hỗ trợ các phép toán/threshold nhiều chuỗi, thử với **preview** và xác minh từng instance. Khi cần, có thể diễn đạt điều kiện phù hợp ở backend PromQL thay vì tin rằng mọi GUI expression tự ghép theo vị trí hàng.

### 5.3. Tử số và mẫu số có cùng tập sự kiện không?

Ví dụ 5xx count = 42 trên 1.000 requests trong cùng population → ratio `42/1000 = 0.042 = 4,2%`.

Khi dùng counter:

- `rate` xử lý ngữ nghĩa **counter tăng/reset** tốt hơn phép trừ mẫu raw.
- Các nhãn bên tử và mẫu phải được **aggregate cùng service/environment**; tránh vô tình giữ `status` ở một bên khiến không match.
- Nếu request được ghi ở **ingress** lẫn **service**, cộng cả hai có thể đếm trùng.
- Nếu nguồn metrics thiếu `status` 5xx khi không có lỗi, query ratio có thể thiếu series. Cần thiết kế **No Data / Missing Series** và kiểm thử, không coi mọi sự vắng mặt là 0%.
- Với traffic quá thấp, một lỗi trên hai request cho ratio 50%; vì vậy cần quan sát **absolute count/throughput** khi đánh giá mức độ ảnh hưởng.

### 5.4. Alerting và panel có thể dùng hai độ phân giải khác nhau

Panel Time series có thể sử dụng `$__rate_interval`, step theo độ rộng màn hình và khoảng thời gian người xem chọn. Alert rule dùng `rate(...[5m])` với evaluation interval đã định. Hai giá trị **có thể khác nhau** tại một thời điểm, ngay cả khi tên “HTTP 5xx ratio” giống nhau.

Để tránh gây hiểu lầm, ghi rõ ở panel/alert description:

- Metric và nguồn;
- Formula numerator/denominator;
- Window và evaluation timing;
- Unit raw ratio 0–1;
- Cách xử lý No Data/traffic thấp;
- Phạm vi service/environment;
- Điểm khác giữa chuỗi hiển thị và giá trị rule dùng.

## 6. Lựa chọn quy tắc cảnh báo và cấp độ phân tách

### 6.1. Một rule nhiều alert instances hay một rule cho mỗi service?

| Thiết kế | Ưu điểm | Hạn chế |
|---|---|---|
| **Một rule theo nhiều service, giữ label service/environment** | Giảm lặp cấu hình, tạo instance theo labels | Phải quản lý cardinality, nhãn, Missing Series, routing |
| **Rule riêng cho mỗi service quan trọng** | Có thể khác SLO/ngưỡng/policy theo dịch vụ | Dễ trùng logic và lệch cấu hình theo thời gian |
| **Rule theo tầng dịch vụ/region/tenant** | Phù hợp biên vận hành và routing | Cần khóa/labels đúng, tránh một query quá rộng |

Khi rule trả nhiều series và không làm rơi `service`, `environment`, mỗi cặp labels có thể tương ứng **một alert instance**. Vì vậy một **rule liên kết tới một panel tổng quan** có thể dẫn người trực đến panel chứa nhiều series, chứ không tự lọc cho đúng instance đang firing.

Đây là một trong những lý do cần thiết kế **dashboard variables và drilldown** cẩn thận.

### 6.2. Labels nào cần giữ?

Nên giữ labels có nghĩa vận hành như `service`, `environment`, `cluster` khi thật sự cần phân biệt. Nhưng tránh labels có cardinality quá cao hoặc biến đổi liên tục:

- `request_id` hoặc `trace_id` không phù hợp làm label của **một alert ratio dịch vụ**.
- `pod` có thể hữu ích cho rule per-pod, nhưng khiến instance thay đổi thường xuyên khi rolling deployment.
- `version` có thể dùng để so rollout, nhưng cần xác minh tính ổn định và định nghĩa population.
- Tự tạo label chứa giá trị query biến thiên (ví dụ ratio hiện tại) có thể làm alert instance bị thay identity không mong muốn.

**Nguyên tắc:** Labels xác định *đối tượng alert*, annotations mô tả *nội dung alert*. Routing dựa trên labels phải có giá trị nhất quán.

## 7. Cấu hình rule và liên kết dashboard/panel

Quy trình sau mô tả **mức thao tác chức năng**; tên mục giao diện phụ thuộc Grafana version/edition/permission. Chỉ dùng tùy chọn thực sự có ở instance.

### 7.1. Chuẩn bị dashboard/panel trước

1. Tạo dashboard `Service Observability – Details` có biến `service` và `environment` với giá trị đúng dữ liệu.
2. Tạo panel `HTTP 5xx ratio` dùng Prometheus Time series, ghi rõ Unit Percent (0–1).
3. Bổ sung throughput, errors/s và một bảng theo route/pod để người trực kiểm tra **mẫu số và phạm vi**.
4. Lưu dashboard, xác minh **UID dashboard** và **ID của panel**, không suy chúng từ title/đường dẫn slug.
5. Thử mở dashboard bằng tài khoản viewer có quyền phù hợp.

### 7.2. Tạo hoặc sửa Grafana-managed alert rule

1. Mở **Alerting → Alert rules** (hoặc khu vực tương đương của phiên bản).
2. Chọn tạo một **Grafana-managed alert rule** hoặc chỉnh rule có sẵn nếu được cấp quyền.
3. Đặt tên rõ, ví dụ `checkout-http-5xx-ratio-high`, chọn folder/evaluation group phù hợp.
4. Cấu hình Prometheus data source và query ratio **không phụ thuộc dashboard variables**.
5. Thiết lập expressions/reduction/threshold phù hợp kết quả truy vấn; kiểm tra Unit raw 0–1.
6. Đặt evaluation interval, pending period và recovery behavior theo chính sách vận hành.
7. Đặt labels, summary/description và runbook URL phù hợp.
8. Trong phần liên kết dashboard/panel **nếu UI hỗ trợ**, chọn đúng dashboard đã lưu và panel `HTTP 5xx ratio`.
9. Preview/test biểu thức trên dữ liệu thật hoặc môi trường test; lưu rule, kiểm tra rule details.
10. Thử **View dashboard/View panel** hoặc liên kết tương đương từ rule/alert instance, quan sát có mở đúng panel không.

Nếu giao diện không có nhóm **Link dashboard and panel**, không tự thêm một khóa JSON giả định để kích hoạt. Kiểm tra **loại rule, quyền, version và tài liệu/schema chính thức của bản đang chạy**. Có thể dùng runbook link hoặc một data link/dashboard link thay thế trong khi lập kế hoạch tương thích.

### 7.3. Đường đi theo thời điểm cảnh báo

Khi alert firing, người trực không chỉ cần mở panel đúng mà còn cần **đúng thời điểm**:

1. Xem thời điểm alert chuyển Pending/Firing hoặc timestamp đầu tiên có triệu chứng đã xác minh.
2. Mở panel qua liên kết.
3. Nếu dashboard mở “Last 1h” nhưng alert cũ xảy ra hôm trước, đặt **absolute time range** phù hợp.
4. Kiểm tra panel time override/time shift không khiến kết quả sai giai đoạn.
5. Dùng Explore để tái hiện query alert/rule với cùng evaluation time/window khi cần.

Không khẳng định link rule → panel ở mọi phiên bản tự đặt time range quanh trạng thái alert; **kiểm tra thực tế** khoảng mà người xem nhận được.

## 8. Từ rule details và notification tới dashboard

### 8.1. Hai điểm bắt đầu khác nhau

**Từ Grafana UI:** người trực thấy alert rule/instance trên trang Alerting, đọc labels, trạng thái và thông tin liên quan, rồi mở dashboard/panel đã liên kết nếu chức năng hỗ trợ.

**Từ notification:** người trực nhận tin nhắn/email/ticket qua **notification policy → contact point**. Nội dung có thể chứa rule name, labels, summary, timestamps và liên kết do Grafana/receiver/template hỗ trợ.

Hai luồng có thể khác nhau về URL và mức độ ngữ cảnh. Một số template/receiver hỗ trợ các trường/link đến dashboard hoặc panel; không mặc định mọi kênh thông báo đều tự hiển thị link dù rule đã được liên kết.

### 8.2. Thông tin notification tối thiểu nên có

| Thông tin | Ví dụ | Vì sao cần |
|---|---|---|
| Rule name | `HTTP 5xx ratio high` | Nhận diện tín hiệu |
| Alert labels | `service=checkout, environment=prod` | Phân biệt đối tượng |
| State | `Firing` hoặc `Resolved` | Biết tình trạng tại thời điểm gửi |
| Threshold/window | `>3%, [5m], pending 3m` | Hiểu tiêu chí phát hiện |
| Mốc thời gian | Alert starts/ends/evaluated at | Chọn đúng khoảng điều tra |
| Dashboard/panel link | Link nội bộ được tạo từ metadata nếu hỗ trợ | Đi tới bằng chứng |
| Runbook link | Trang xử lý HTTP 5xx | Hành động tiếp theo |
| Error/No Data note | Trạng thái nguồn khi cần | Không nhầm thiếu telemetry với khỏe |

Đặt **summary** ngắn và **description** đủ công thức, labels quan trọng, triệu chứng và bước kiểm tra. Tránh nhét một PromQL dài không có ngữ cảnh vào notification cho mọi receiver.

### 8.3. Notification template và URL

Khi dùng template của Grafana Alerting, chỉ tham chiếu các **trường thực sự được cung cấp bởi phiên bản và context của template**. Một số schema notification có thông tin liên kết tới dashboard/panel; cú pháp và khả năng hiển thị qua email, webhook, Slack hoặc hệ thống khác có thể không giống nhau.

**Không nên** tự ghép một URL Grafana bằng label raw khi chưa kiểm tra encoding:

```text
# Hình thức minh họa, không phải mẫu template đa phiên bản
/d/<dashboard-uid>/<slug>?var-service=checkout&var-environment=prod
```

Nếu muốn dùng URL tùy biến từ labels, cần kiểm tra tên biến dashboard đích, URL encoding, Multi-value, timezone, định dạng From/To và quyền của người nhận. Ưu tiên **đường link do Grafana tạo** khi được hỗ trợ, rồi bổ sung ngữ cảnh có kiểm chứng nếu cần.

## 9. Dashboard variables và alert instance labels không tự đồng bộ

Đây là một trong những lỗi điều tra thường gặp nhất.

Giả sử rule phát hiện:

```text
Rule:        http-5xx-ratio-high
service:     payment
environment: prod
state:       firing
```

Panel liên kết nằm trên dashboard có dropdown:

```text
service:     checkout   (giá trị mặc định)
environment: staging    (giá trị mặc định)
```

Nếu người trực chỉ nhấp **View panel**, dashboard **có thể vẫn hiển thị mặc định checkout/staging**, tùy cách link được sinh và tính năng phiên bản. Kết quả là “không thấy lỗi” dù rule payment/prod vẫn firing.

### 9.1. Cách phòng tránh

1. Đặt tên variables trùng **ngữ nghĩa** với alert labels (`service`, `environment`) khi hợp lý.
2. Đảm bảo dashboard đích có những values mà alert instances thực sự phát ra.
3. Khi mở panel, **đối chiếu alert instance labels với dropdown của dashboard**.
4. Cung cấp một **data link/dashboard link bổ sung** có khả năng chọn đúng service/environment khi thiết kế đích yêu cầu.
5. Nếu phải xây URL thủ công, chỉ dùng cách mã hóa được Grafana/receiver chấp nhận và test các ký tự đặc biệt.
6. Với nhiều alert instances, kiểm tra hai service khác nhau, không chỉ một trường hợp trùng default.

**Một rule có nhiều instances** có thể liên kết với **cùng một panel**. Metadata link thường xác định panel, **không tự biểu diễn toàn bộ nhãn động của mỗi instance** dưới dạng filter hợp lệ.

### 9.2. Dashboard query và rule query nên chia sẻ định nghĩa, không chia sẻ trạng thái UI

Nếu dashboard dùng `service=${service}` trong PromQL, rule nên tự định nghĩa phạm vi source/evaluation rõ ràng. Hai bên có thể được tạo từ cùng **định nghĩa SLI chuẩn** hoặc recording rule nếu tổ chức quản lý được, nhưng server-side alerting **không nên dựa vào dropdown trong trình duyệt**.

Khi có recording rule `service:http_5xx_ratio:rate5m` chẳng hạn (tên chỉ là minh họa), cả panel và alert rule có thể tham chiếu cùng recording metric, nhưng cần quản lý recording rule thật ở backend, cardinality và điều kiện missing data.

## 10. Alert states và độ trễ so với đường Time series

### 10.1. Một timeline minh họa

Giả sử:

| Giờ UTC+07 | Sự kiện | Điều người trực cần phân biệt |
|---|---|---|
| 10:05 | Deploy checkout hoàn tất | Annotation deployment, không phải alert |
| 10:12 | 5xx ratio bắt đầu vượt ngưỡng trong dữ liệu | Metric/query event |
| 10:13 | Rule đánh giá thấy điều kiện vi phạm | Rule có thể vào Pending |
| 10:16 | Điều kiện duy trì, rule chuyển Firing | State của alert instance |
| 10:17 | Notification được gửi | Contact point/policy event |
| 10:18 | Người trực tuyên bố incident | Incident lifecycle event |
| 10:32 | 5xx giảm xuống dưới ngưỡng | Metric recovery observation |
| 10:35 | Rule chuyển Resolved (theo cấu hình) | Alert recovery; có thể khác mốc metric |
| 10:42 | Incident được đóng | Incident resolved, khác Alert Resolved |

Đây là **timeline học tập**, không phải lịch sử thật; thời gian/độ trễ tùy evaluation interval, pending period, **keep firing for**, routing, ingest delay và chính sách quản lý sự cố.

### 10.2. Pending period không tự nằm trong panel

Một Stat panel có threshold đỏ `>3%` có thể chuyển đỏ ngay khi last displayed ratio vượt ngưỡng. Alert rule có pending 3 phút có thể vẫn đang Pending. Nếu người trực so hai màn hình và thấy màu đỏ nhưng chưa có notification, điều đó **không nhất thiết là lỗi**.

### 10.3. Evaluation interval và time range

Rule đánh giá theo lịch server-side, ví dụ mỗi phút. Panel query có thể cập nhật mỗi 10 giây và người xem chọn Last 6h. Vì vậy:

- Mốc sample của panel không nhất thiết đúng giây rule đánh giá.
- Step/rate window/downsampling có thể khác.
- Rule có thể đang Firing dù panel đã trả một mẫu mới thấp hơn threshold.
- Panel có Max trong 1h có thể vẫn đỏ trong khi rule theo Last/ratio hiện tại đã Resolved.
- Một notification có thể đến trễ do policy grouping/mute hoặc kênh nhận.

**Chẩn đoán đúng:** kiểm tra **rule state history/evaluation details** và **query gốc tại khoảng tương ứng**, không kết luận chỉ từ màu panel.

### 10.4. Annotation trạng thái alert trên biểu đồ

Một số tính năng Grafana có khả năng hiển thị các marker/sự kiện trạng thái alert gần panel tương ứng. **Không mặc định** chỉ cần liên kết rule với panel là mọi trạng thái Pending/Firing/Resolved tự trở thành annotations trên mọi visualization. Khả năng này phụ thuộc phiên bản, nguồn lưu alert history và cấu hình dashboard.

Dashboard annotation dùng cho deploy/config/incident là lớp thông tin **khác**; marker firing phải giữ rõ nguồn dữ liệu là **alert state event**.

## 11. Đặt tên và mô tả để không gây hiểu nhầm

### 11.1. Rule name và panel title nên giúp người trực so được

Một bộ tên:

```text
Dashboard: Service Observability – Details
Panel:     HTTP 5xx ratio by service (5m rolling)
Rule:      Prod service HTTP 5xx ratio > 3% for 3m
Runbook:   HTTP 5xx increase – triage
```

Rule name nên có phạm vi **prod/service** khi rule chỉ áp cho prod. Panel title nên nêu cửa sổ đo. Nếu rule đánh giá ratio 5 phút mà panel hiển thị Max trong 1 giờ, title phải làm rõ sự khác nhau.

### 11.2. Labels và annotations trong rule

Một cấu trúc **ý tưởng** (không phải JSON/YAML schema để provision trực tiếp):

```yaml
# PSEUDOCODE – KHÔNG PHẢI FILE GRAFANA ALERT RULE HỢP LỆ
alert_rule:
  name: "Prod service HTTP 5xx ratio high"
  query: "ratio_5xx_by_service_and_environment[5m]"
  threshold_raw_ratio: 0.03
  pending: "3m"
  labels:
    team: "sre"
    severity: "warning"
  annotations:
    summary: "Tỷ lệ HTTP 5xx cao ở service được nêu trong alert labels"
    description: "Kiểm tra tử/mẫu, lưu lượng và dữ liệu thiếu; mở dashboard"
    runbook_url: "https://runbooks.example.invalid/http-5xx"
  linked_dashboard: "<UID từ instance thật>"
  linked_panel: "<panel ID từ instance thật>"
```

Các trường `linked_dashboard`, `linked_panel` và `threshold_raw_ratio` **chỉ diễn đạt mô hình**, không phải khóa schema mà bạn được phép tự thêm. Một rule thực phải dùng editor/API/provisioning format của **phiên bản Grafana đích**; cách gán annotations/labels và metadata liên kết phải được kiểm chứng.

### 11.3. Không dùng màu panel quyết định severity

Panel đỏ phản ánh **threshold hiển thị**. Alert `severity=warning` hoặc `critical` phải đến từ chính sách đã xác định (ảnh hưởng, thời lượng, phạm vi, customer impact), không tự suy từ màu. Đổi threshold hiển thị để trang “xanh” hơn không sửa điều kiện alert đã được provision.

## 12. Điều tra bằng Explore Prometheus khi rule firing

Sau khi mở panel, dùng **Explore** để kiểm chứng query và mở rộng các nhãn.

### 12.1. Tách riêng numerator và denominator

**5xx/s**:

```promql
sum by (service, environment) (
  rate(
    http_requests_total{
      service="checkout",
      environment="prod",
      status=~"5.."
    }[5m]
  )
)
```

**All HTTP requests/s**:

```promql
sum by (service, environment) (
  rate(
    http_requests_total{
      service="checkout",
      environment="prod"
    }[5m]
  )
)
```

Nếu 5xx/s tăng nhưng throughput tổng ổn định, có thể là tỷ lệ lỗi thật. Nếu mẫu số gần bằng 0, ratio có thể nhiễu; nếu cả hai biến mất, cần điều tra telemetry và selector.

### 12.2. Kiểm tra route, instance và triển khai

Từ rule firing ở checkout/prod, có thể dùng query theo `route` hoặc `pod` **khi metric có labels tương ứng**, tránh tạo nhãn cardinality cao từ URL thô.

Một đường điều tra điển hình:

1. Khoanh khoảng trước/đúng lúc alert bắt đầu.
2. Xem breakdown theo route/pod để tìm vùng tập trung lỗi.
3. So throughput, p95 latency, queue và các dependencies.
4. Kiểm tra annotations deploy/config gần mốc; ghi nhận **giả thuyết**, không mặc định nhân quả.
5. Đối chiếu ingestion/scrape health và bộ lọc environment.

**Thời gian alert** nên được cố định bằng absolute From/To khi điều tra sự cố cũ. Nếu mở “Last 1h” sau vài ngày, panel có thể không còn gì bất thường dù rule đã firing vào thời điểm trước đó.

## 13. Đi từ cảnh báo tới Loki logs và Tempo traces

### 13.1. Loki: tìm log đúng service, environment, time

Giả sử Loki có stream labels `service` và `environment`:

```logql
{service="checkout", environment="prod"} |= "timeout"
```

Đây là **logs query**, phù hợp đọc dòng log và timestamp trong Explore. Nếu muốn log metric:

```logql
sum(
  rate(
    {service="checkout", environment="prod"} |= "timeout" [5m]
  )
)
```

Đơn vị là **log lines/second**, **không tự là số HTTP requests/second**. Không dùng màu/ngưỡng của HTTP 5xx ratio áp trực tiếp cho log rate nếu chưa định nghĩa tiêu chí phù hợp.

**Đường dẫn cần điều kiện:** Grafana alert rule không tự có link tới từng log gây sự cố chỉ vì nó được liên kết với panel 5xx. Cần **data links, correlations hoặc Explore workflow** mà plugin và telemetry hỗ trợ.

### 13.2. Tempo: cần trace ID có thật

Một TraceQL search có thể có dạng:

```traceql
{ resource.service.name = "checkout" }
```

Nó dùng để tìm traces liên quan checkout theo thời gian/khả năng source, **không tự mở một request cụ thể**. Nếu Loki log có `trace_id`, hoặc metrics exemplar có trace ID, có thể cấu hình **derived field/internal link** tới Tempo.

**Giới hạn:** Không thấy trace không chứng minh request chưa xảy ra. Sampling, retention, ingestion delay, propagation lỗi, thiếu quyền và sai tenant có thể khiến link không trả trace. Một trace chậm không tự là p95 của toàn bộ dịch vụ.

### 13.3. Luồng nhiều tín hiệu

```mermaid
flowchart TD
    A[Alert firing: checkout/prod<br/>5xx ratio > 3%]
    B[Linked dashboard/panel<br/>xem 5xx & throughput]
    C[Explore Prometheus<br/>route, pod, latency]
    D[Loki Explore<br/>errors/timeouts cùng time]
    E{Có trace_id thật?}
    F[Tempo Trace view<br/>request cụ thể]
    G[Runbook + incident notes<br/>giả thuyết và bằng chứng]
    A --> B --> C --> D --> E
    E -->|Có, trace còn và có quyền| F --> G
    E -->|Không| G
```

Mỗi bước phải giữ **service, environment/tenant, time range và đơn vị**. Một đường link mở đúng trang nhưng lọc staging thay vì prod chưa phải drilldown chính xác.

## 14. No Data, Error và Missing Series: cảnh báo không có cùng nghĩa với “khỏe”

Đây là phần không thể bỏ qua khi gắn rule với panel.

### 14.1. Ba tình huống nguồn khác nhau

| Trường hợp | Dữ liệu thực | Cách hiểu và rủi ro |
|---|---|---|
| **Ratio hợp lệ bằng 0** | Có requests và đo được 0 lỗi | Có thể là tín hiệu tốt, khi nguồn đầy đủ |
| **No Data** | Query không trả series/giá trị phù hợp | Có thể mất scrape, selector sai, hết retention, không có requests hoặc thiếu quyền |
| **Execution Error** | Query lỗi timeout/auth/parser/backend | Không được đánh đồng với ratio 0 hoặc Normal |

Ngoài ra **Missing Series** xảy ra khi một **series từng tồn tại** biến mất trong một rule nhiều alert instances. Hành vi stale/resolve của instance này có thể khác quy tắc No Data chung, tùy Grafana version và alert state semantics; cần test riêng.

### 14.2. Kiểm tra cấu hình trạng thái

Trong editor của rule, xác minh chính sách **No Data và Error** được hỗ trợ và phù hợp yêu cầu:

- Có tạo trạng thái/cảnh báo riêng cho **data source failure** không?
- Có giữ state trước trong thời gian ngắn hay quyết định khác?
- Có một rule riêng theo dõi **scrape/ingestion/telemetry freshness** không?
- Khi series biến mất vì rolling deployment/label thay đổi, người trực có được thông báo hợp lý không?

Không đặt mặc định **No Data → Normal** chỉ để giảm ồn nếu điều đó khiến mất giám sát production. Ngược lại, một service vốn không phát traffic có thể cần định nghĩa rõ chuyện thiếu dữ liệu. Chính sách phải theo ngữ nghĩa dịch vụ và khả năng backend.

### 14.3. Alert rule không nên phụ thuộc filter giao diện

Nếu một panel hiện `No data` vì dashboard variable `service=payment` không có dữ liệu, điều đó **không nhất thiết** nói rule alerting cho checkout đã dừng. Rule server-side vẫn chạy query riêng. Vì thế phải kiểm tra **hai nơi**: query panel sau nội suy và query rule sau evaluation.

## 15. Quyền, tenant isolation và an toàn link

### 15.1. Một link không cấp quyền

Người trực nhận thông báo có URL panel nhưng có thể:

- Chưa được cấp quyền xem dashboard/folder.
- Có quyền xem dashboard nhưng không được phép query datasource production.
- Có quyền Prometheus nhưng không có quyền Loki/Tempo.
- Đang ở **org/tenant Grafana khác** với nơi rule được đánh giá.

Giải pháp là thiết kế quyền **đúng vai trò người trực** từ trước, không chỉnh URL/variables để né policy. Data source permissions, service accounts và backend tenant access phải thực thi độc lập.

### 15.2. Thông báo và URL có thể bị chuyển tiếp

Alert notifications thường đi qua email/chat/webhook/ticket. Vì thế:

- Không đặt API key, token, password, credential hay PII trong labels/annotations/query URL.
- Chỉ đưa **runbook URL** trỏ tới hệ thống tin cậy có quyền phù hợp.
- Không dùng field từ log chưa tin cậy làm **host URL tùy ý** của data link.
- Tránh đưa nội dung log/trace nhạy cảm vào query string; URL encoding **không phải encryption**.
- Link đến nguồn ngoài phải tuân theo chính sách chia sẻ/retention của tổ chức.

### 15.3. Security boundary không nằm ở panel

Ẩn panel, ẩn data link hoặc filter field sau transformation **không bảo vệ** dữ liệu đã được backend trả về. Alert rule cũng cần quyền query service account thích hợp; cấu hình quyền của evaluation engine không mặc nhiên giống quyền của viewer nhấp link.

## 16. Provisioning và duy trì mối liên kết lâu dài

Khi dashboard và alert rule được quản lý qua **file provisioning, Terraform hoặc API**, cần xem linkage là **quan hệ giữa hai artifact có lifecycle riêng**.

### 16.1. Những định danh cần ổn định

| Thành phần | Điều cần quản lý | Vì sao quan trọng |
|---|---|---|
| **Dashboard UID** | Được tạo/quản lý nhất quán qua môi trường | Link không dựa vào title/slug thay đổi |
| **Panel ID** | Giữ đúng panel khi clone/tái cấu trúc | Metadata linked rule có thể trỏ nhầm sau khi đổi ID |
| **Alert rule UID/định danh** | Tránh tạo rule trùng khi deploy | Duy trì routing/history và quản trị |
| **Folder / evaluation group** | Scope, schedule, quyền | Rule đánh giá đúng nơi và theo interval |
| **Data source UID** | Mapping theo dev/staging/prod | Rule/panel không trỏ sai nguồn |
| **Labels/annotation keys** | Tương thích notification policies/templates | Routing và thông điệp có ngữ nghĩa |
| **Time range/URL contract** | Đích có thể tái hiện sự cố | Không mở sai khoảng hoặc tenant |

### 16.2. Review khi sửa dashboard hoặc alert rule

Một thay đổi ở panel **không tự đẩy** sang rule. Khi code review, cần hỏi:

1. Có đổi SLI, numerator/denominator, window, unit hoặc group labels ở panel không?
2. Rule có cần cập nhật **tương ứng** hay thay đổi chỉ là visualization?
3. Có đổi panel ID/dashboard UID sau khi clone, move hoặc export/import không?
4. Rule có còn link tới panel hợp lệ không?
5. Notification templates có cung cấp link/labels đúng receiver không?
6. Provisioning sau lần đồng bộ có ghi đè chỉnh sửa thủ công không?
7. Có thể rollback cả dashboard/rule theo phiên bản đã kiểm chứng không?

Không tự gán khóa `linked_panel` giả định trong YAML/JSON như pseudocode mục 11. Phải **xuất từ instance đích hoặc dùng schema/API được công bố cho bản đang chạy**. Những rule do nguồn khác quản lý có thể cần workflow riêng.

### 16.3. Kiểm thử trên staging

Nên tạo một dashboard và rule **chỉ chạy trên nguồn test** trước khi triển khai production. Không tự kích hoạt một contact point gây đánh thức on-call chỉ để chứng minh link hoạt động. Dùng preview/test recipient/sandbox được phép, rồi kiểm tra rule state/history và đường link.

## 17. Hiệu năng và độ tin cậy của hệ thống cảnh báo

Dashboard cho người xem có thể được mở vài lần/ngày; alert rule được evaluate **liên tục theo lịch**. Một query quá rộng trong rule có thể tạo tải thường xuyên lên Prometheus/Mimir/Loki.

Các điểm cần kiểm tra:

- **Query cost:** `rate` trên quá nhiều series, regex selector quá rộng hoặc cardinality tăng.
- **Evaluation interval:** tần suất phù hợp mục tiêu phát hiện, không đặt dày chỉ vì panel có refresh 5 giây.
- **Pending/keep firing:** tránh flap và thông báo thiếu bối cảnh.
- **Multi-dimensional instances:** số lượng service/pod/region dẫn đến bao nhiêu alert instances?
- **Missing Series:** rolling deployment làm nhãn thay đổi, alert instances có biến mất/trở lại không?
- **No Data/Error:** backend timeout có được phân biệt với recover không?
- **Notification grouping:** các alerts cùng root cause có bị gửi thành nhiều notifications gây nhiễu không?

Nếu một rule vừa đánh giá `service=~".*"` vừa nhóm theo `pod`, có thể tạo nhiều instances theo pod thay đổi liên tục. Nên nhóm theo **đối tượng người trực chịu trách nhiệm xử lý**, tách các rule per-pod chỉ khi thật sự cần.

**Link đến panel không làm giảm chi phí query rule**; muốn tối ưu hãy chỉnh query/rule/evaluation design và đo thực tế. Ngược lại, việc panel được thu gọn cũng không đảm bảo rule ngừng đánh giá — và thường không nên có sự phụ thuộc đó.

## 18. Ma trận kiểm thử rule ↔ panel

| Kịch bản | Kiểm thử | Kết quả mong đợi |
|---|---|---|
| **Normal** | Ratio dưới ngưỡng, traffic đủ | Rule Normal; panel đúng unit và phạm vi |
| **Pending** | Ratio vượt ngưỡng chưa đủ pending period | Pending, không nhầm với Firing |
| **Firing** | Điều kiện đủ lâu | Instance đúng service/environment, link mở panel |
| **Recovery** | Ratio hạ, hết keep firing nếu có | Rule giải quyết theo cấu hình; dashboard vẫn cho xem lịch sử |
| **Low traffic** | Ratio cao do 1–2 requests | Điều kiện throughput/policy được kiểm chứng |
| **No Data** | Query không có series | Không bị hiển thị thành 0% khỏe ngoài ý muốn |
| **Datasource Error** | Backend timeout/auth error | Tách Error khỏi Normal |
| **Missing Series** | Một service đã từng có metric biến mất | State/lifecycle đúng, có đường điều tra telemetry |
| **Multiple instances** | checkout và payment firing khác thời điểm | Mỗi alert mang labels đúng, dashboard lọc đúng sau khi mở |
| **Panel default khác instance** | Alert payment/prod, dropdown checkout/staging | Người trực nhận ra và chuyển filter, không kết luận sai |
| **Old incident** | Nhấp link của alert hôm trước | Có thể đặt absolute time range để xem đúng sự kiện |
| **Panel changed** | Thay panel query/threshold | Rule không bị hiểu là tự cập nhật; review hai bên |
| **Panel deleted/ID changed** | Clone hoặc restructure dashboard | Broken link được phát hiện và sửa |
| **Notification receiver** | Email/chat/ticket ở test route | Nội dung có context/link nếu template và receiver hỗ trợ |
| **Viewer permissions** | Nhấp từ tài khoản on-call thật | Được xem đúng nguồn có phép, không vượt tenant |
| **Provisioning upgrade** | Deploy/reimport/nâng phiên bản | UID/IDs/link/expressions/routing không lệch |

### 18.1. Sơ đồ kiểm tra khi link hoặc số liệu không khớp

```mermaid
flowchart TD
    A[Alert firing nhưng panel không khớp?]
    B{Đúng Grafana org,<br/>dashboard UID, panel ID?}
    C[Kiểm tra metadata link,<br/>UID/ID, folder và quyền]
    D{Dashboard filters<br/>khớp alert labels?}
    E[Kiểm tra service/env/tenant,<br/>variables và encoding]
    F{Time range và<br/>evaluation window khớp?}
    G[Kiểm tra absolute time,<br/>panel override, step, [5m]]
    H{Rule query và panel query<br/>cùng SLI/đơn vị?}
    I[So numerator/denominator,<br/>transformations, thresholds]
    J[Kiểm tra alert state history,<br/>No Data, Error, traffic]
    A --> B
    B -->|Không| C
    B -->|Có| D
    D -->|Không| E
    D -->|Có| F
    F -->|Không| G
    F -->|Có| H
    H -->|Không| I
    H -->|Có| J
```

## 19. Bài thực hành: rule HTTP 5xx có đường điều tra đầy đủ

**Bối cảnh:** ứng dụng `checkout` và `payment` trong `prod` được instrument Prometheus, có Loki logs và Tempo traces ở mức độ phù hợp. Mục tiêu là tạo **một rule 5xx ratio** và link sang panel Time series mà người trực dùng để điều tra, có đường mở logs/traces khi tồn tại ngữ cảnh.

**Mọi tên, ngưỡng và số liệu là giả định thực hành.** Chỉ tạo rule/test notification trong **môi trường thử nghiệm có phép**, không gửi cảnh báo giả tới on-call production.

### Phần A — Dashboard và panel

1. Xác nhận `http_requests_total`, labels `service/environment/status` trong Explore.
2. Tạo dashboard `Service Observability – Details` với variables `service` và `environment`; xác định single/multi-value rõ.
3. Tạo Time series `HTTP 5xx ratio` theo `service`, cùng panel throughput requests/s.
4. Cài Unit Percent (0–1); kiểm tra raw `0.042` phải hiển thị **4,2%**.
5. Thêm Table breakdown theo route/pod khi có labels, link sang Explore Loki.
6. Lưu dashboard; ghi lại **UID dashboard** và panel ID thực qua cách kiểm tra của Grafana.

### Phần B — Alert rule

7. Tạo Grafana-managed alert rule trong folder/evaluation group test.
8. Sử dụng PromQL ratio bằng `rate[5m]` và bộ lọc **không có dashboard variables**.
9. Giữ labels `service, environment`; không tạo alert instance theo `trace_id` hoặc `request_id`.
10. Thêm điều kiện ratio `>0.03` và throughput đủ lớn bằng cơ chế expressions/query được phiên bản hỗ trợ; preview từng series.
11. Đặt pending period ví dụ 3 phút, evaluation interval phù hợp và recovery behavior rõ.
12. Đặt summary/description/runbook link; phân biệt annotations của rule với dashboard annotation.
13. Chọn **Link dashboard and panel** nếu UI phiên bản hỗ trợ, trỏ đúng panel `HTTP 5xx ratio`.
14. Lưu rule và mở rule details để xác nhận metadata liên kết.

### Phần C — Test trạng thái và notification

15. Dùng preview/test metrics để thử Normal, Pending, Firing và Resolved theo quy trình được phép.
16. Thử data source No Data và Error; ghi nhận chính sách ứng xử thay vì coi là 0% lỗi.
17. Kiểm tra một service mất series sau rollout; phân biệt Missing Series với Error toàn query.
18. Gửi **test notification** qua contact point test; xác minh nhãn service/environment, mốc thời gian, đường dashboard/panel, runbook URL.
19. Bấm link bằng tài khoản viewer/on-call test. Kiểm tra panel đúng UID/ID, đúng folder và quyền.
20. Với alert instance `payment/prod`, thử khi dashboard default là `checkout/staging`; quan sát lỗi ngữ cảnh rồi sửa luồng lọc nếu cần.
21. Chọn một mốc firing giả định cũ và đặt absolute range để kiểm chứng số liệu trùng giai đoạn.

### Phần D — Từ panel sang bằng chứng và quản lý cấu hình

22. Mở Explore Prometheus từ panel; đối chiếu ratio, 5xx/s và requests/s, step/window/labels.
23. Sang Loki tìm log timeout đúng service/environment và khoảng firing.
24. Nếu có log `trace_id` hoặc exemplar, mở trace Tempo; nếu không, nêu sampling/retention/permission.
25. Đặt annotation deploy/config trong dashboard test, đánh giá tương quan thời gian mà không khẳng định nhân quả.
26. Thử đổi panel title/query hoặc clone panel làm thay ID; kiểm tra rule link có còn đúng.
27. Export/provision cấu hình theo quy trình của tổ chức; review rule và dashboard **như hai artifact** riêng.
28. Viết một ghi chú incident ngắn: rule, thời gian firing, dashboard/panel, query, labels, logs/traces bằng chứng, giới hạn telemetry và bước phản ứng.

### Tiêu chí đạt

| Năng lực | Bằng chứng |
|---|---|
| Kiến trúc | Giải thích rule đánh giá độc lập với dashboard/panel |
| Query | Panel có variables; rule server-side không phụ thuộc chúng |
| Đơn vị | Raw ratio 0.042 = 4,2%; threshold 3% = 0.03 |
| Link | Rule trỏ đúng dashboard UID/panel ID của môi trường test |
| Nhãn | Alert instance nhận diện đúng service/environment |
| Trạng thái | Phân biệt Pending, Firing, Resolved, No Data, Error, Missing Series |
| Thời gian | Có thể tái hiện alert cũ với absolute range |
| Notification | Có context và link đúng theo template/receiver đang hỗ trợ |
| Multi-signal | Metrics → Loki → Tempo qua ngữ cảnh thật |
| Bảo mật | Viewer truy cập trong quyền, không secrets trong URL |
| Provisioning | Cả rule và dashboard được review/test sau thay đổi |

## 20. Tự kiểm tra

1. Dashboard có panel màu đỏ khi 5xx > 3%; có nghĩa một Grafana alert rule đã firing không?
2. Liên kết rule tới panel có làm rule dùng **dashboard variables** trong evaluation không?
3. Một rule trả alert instance `payment/prod`; link mở dashboard mặc định `checkout/staging`. Cần kiểm tra lớp nào?
4. Tại sao threshold 3% trong expression trên ratio 0–1 là `0.03`?
5. Vì sao `rate[5m]` của rule có thể khác `$__rate_interval` trong panel?
6. Một alert vẫn firing sau khi người dùng xóa panel; có nhất thiết đây là bug của Grafana không?
7. Rule Pending khác Firing ở điều gì? Có thể notification đến sau Firing không?
8. Alert Resolved và incident Resolved có phải cùng một mốc thời gian không?
9. Alert query trả No Data khác thế nào với một ratio bằng 0 trên metrics còn đầy đủ?
10. Vì sao một service biến mất khỏi multi-dimensional query cần kiểm tra Missing Series riêng?
11. Muốn notification có link panel, nên xác minh những gì ngoài việc rule đã có linked panel?
12. Khi rule sử dụng `service` và `environment`, vì sao cần giữ hai labels trong kết quả/instance?
13. Một log timeout tương quan với firing có tự cho biết trace ID của request không?
14. Có thể ẩn panel Logs để bảo vệ dữ liệu nhạy cảm thay cho quyền Loki backend không?
15. Khi clone dashboard, lý do gì khiến rule link bị hỏng hoặc trỏ sai panel?
16. Vì sao một rule cần được kiểm tra độc lập với panel khi nâng cấp Grafana/provisioning?

**Gợi ý:** (1) không, màu panel không là rule; (2) không; (3) alert labels → dashboard filters/time/URL; (4) ratio raw 0–1; (5) cửa sổ/step khác; (6) không, rule lifecycle độc lập; (7) pending period chưa đủ, notification policy có thể trì hoãn; (8) không; (9) missing khác số 0 đo được; (10) lifecycle instance không giống query lỗi toàn bộ; (11) notification template/receiver, time, quyền; (12) chọn đúng instance/tenant/routing; (13) không, cần trace ID thật; (14) không; (15) UID/ID/đường dẫn đổi; (16) query, expressions, state, routing, links và schema có thể lệch.

## 21. Ghi nhớ

**Liên kết dashboard và panel với quy tắc cảnh báo** là tạo đường đi tin cậy từ **dấu hiệu cần hành động** sang **dữ liệu để xác minh và điều tra**. Với Grafana-managed alerting, chỉ dùng cơ chế chọn dashboard/panel mà **phiên bản/loại rule thực tế hỗ trợ**; quản lý dashboard UID, panel ID và quyền. Rule đánh giá **server-side**, không tự dùng dropdown variables, transformations hoặc thresholds của panel; khi sửa một bên cần review bên kia. Giữ rõ **tỷ số 0–1, cửa sổ đánh giá, labels service/environment, pending/keep firing, No Data và Missing Series**. Khi notification mở panel, kiểm tra **đúng đối tượng và absolute time range**; từ đó tiếp tục qua Explore Prometheus, Loki logs và Tempo traces nếu có `trace_id`. Một liên kết tốt không chỉ mở đúng trang, mà còn giúp người trực tái hiện **đúng triệu chứng, đúng lúc và đúng quyền**, không nhầm màu panel, annotation hay trạng thái cảnh báo với bằng chứng nguyên nhân.
