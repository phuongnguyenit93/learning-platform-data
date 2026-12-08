# Đánh giá tác động khi thay đổi panel đang được nhiều dashboard dùng

> **Chương:** Tái sử dụng dashboard  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Phạm vi:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Đội SRE duy trì một panel tên **Checkout | Error ratio**. Panel xuất hiện trên dashboard của đội Checkout, dashboard trực ca toàn hệ thống và dashboard tổng hợp của ban vận hành. Một người biên tập sửa PromQL để loại bỏ nhãn `instance`, đổi đơn vị của tỷ lệ lỗi và nhấn Save. Ở dashboard đang mở, biểu đồ trông hợp lý. Nhưng tại dashboard khác, biến `service` không có, Data link không truyền được instance; tại dashboard trực ca, threshold bắt đầu tô đỏ ngay cả khi tỷ lệ lỗi nhỏ. Một lần thay đổi tưởng như cục bộ đã trở thành sự cố trên nhiều màn hình.

Trong Grafana, tình huống này xảy ra khi panel được tạo dưới dạng **Library panel** — một tài nguyên panel dùng chung. Theo tài liệu Grafana, **thay đổi Library panel sau khi lưu sẽ được phản ánh ở tất cả các nơi đang sử dụng nó**. Đó là lợi thế lớn về tính nhất quán nhưng đồng thời tạo ra **blast radius**: phạm vi dashboard, đội và quy trình bị ảnh hưởng bởi một thay đổi.

Bài học tập trung trả lời bốn câu hỏi trước mỗi lần sửa:

1. Panel là Library panel dùng chung hay chỉ là bản sao độc lập?
2. Những dashboard nào đang tham chiếu panel này và ai phụ thuộc vào kết quả của chúng?
3. Thay đổi đụng đến hợp đồng dữ liệu, hiển thị, tương tác, thời gian hay quyền truy cập ở những điểm nào?
4. Làm sao thử nghiệm, triển khai, giám sát và quay lui mà không làm hỏng các dashboard còn lại?

**Kết quả học tập:** Người học có thể tìm toàn bộ dashboard sử dụng một Library panel; lập danh sách người bị ảnh hưởng; phân loại mức rủi ro; kiểm tra dependencies về variables, data sources, field labels và transformations; thử các trường hợp Prometheus/Loki/Tempo; so sánh sửa toàn cục với Unlink/Replace; thiết kế quy trình thay đổi có rollback; và ghi nhận bằng chứng trước khi bàn giao.

## 1. Hiểu đúng cơ chế dùng chung của Library panel

Một Library panel là **định nghĩa panel có thể được nhiều dashboard tham chiếu**. Nó có thể chứa truy vấn, visualization type, field options, overrides, transformations và Data links. Khi một người có quyền chỉnh sửa Library panel và lưu thay đổi, các dashboard đang dùng nó sẽ nhận định nghĩa mới.

~~~mermaid
flowchart TD
    LP["Library panel: Error ratio, UID riêng"] --> A["Dashboard Checkout Service"]
    LP --> B["Dashboard Shared On-call"]
    LP --> C["Dashboard Operations Summary"]
    LP --> D["Dashboard Incident Investigation"]
    LP --> E["Dashboard Team Lead"]
    CH["Thay đổi Library panel và Save"] --> LP
    A --> Q1["Query chạy trong context A"]
    B --> Q2["Query chạy trong context B"]
    C --> Q3["Query chạy trong context C"]
    D --> Q4["Query chạy trong context D"]
    E --> Q5["Query chạy trong context E"]
~~~

**Một định nghĩa panel, nhiều ngữ cảnh thực thi.** Các dashboard có thể khác variables, time range, permissions, data sources và cách trình bày chung. Từ góc nhìn quản trị, một thay đổi toàn cục cần được kiểm tra trong **mọi nhóm ngữ cảnh** mà panel đang được sử dụng.

### Ba đối tượng không được nhầm

| Đối tượng | Chia sẻ gì? | Khi sửa bản gốc |
|---|---|---|
| **Library panel** | Định nghĩa panel có liên kết dùng chung | Thay đổi lan tới các dashboard đang dùng |
| **Panel thường được Duplicate/Copy** | Bản sao cấu hình tại thời điểm sao chép | Sửa một panel không mặc nhiên sửa bản sao khác |
| **Unlinked Library panel** | Bản panel độc lập sau khi tách khỏi thư viện | Thay đổi sau này của Library panel không áp dụng vào bản đã unlink |

Ngoài ra, một panel dùng **Dashboard data source** để tái sử dụng kết quả truy vấn của panel khác trong **cùng dashboard** là cơ chế khác với Library panel. Library panel **không phải cơ chế cache hoặc tự động dùng chung kết quả query** giữa nhiều dashboard.

## 2. Thế nào là blast radius?

Blast radius không chỉ là số dashboard đang dùng panel. Nó còn bao gồm:

- **Người dùng:** on-call, đội dịch vụ, SRE, chủ sở hữu sản phẩm, ban vận hành.
- **Phạm vi dữ liệu:** staging, production, multi-cluster, multi-tenant.
- **Luồng công việc:** giám sát trực ca, xem SLO, điều tra logs/traces, báo cáo sự cố.
- **Thời điểm:** query liên tục với auto-refresh, historical incident review, dashboard mở trên TV.
- **Độ quan trọng:** panel tham khảo ít người xem khác với panel phục vụ quyết định incident.
- **Tính đảo ngược:** chỉnh màu/legend dễ hoàn tác hơn thay metric name/datasource khi không có bản cấu hình gốc.

### Công thức tư duy

~~~text
Độ ảnh hưởng thực tế
  = các dashboard có liên kết Library panel
  × những ngữ cảnh thực thi khác nhau
  × mức độ quan trọng của thay đổi
  × khả năng phát hiện và khôi phục lỗi
~~~

Đây là cách tư duy về rủi ro, **không phải phép nhân kỹ thuật do Grafana tính**. Một Library panel chỉ được hai dashboards sử dụng vẫn có thể có rủi ro cao nếu cả hai là màn hình trực ca production.

### Ví dụ

Một panel p95 latency được dùng trên:

| Dashboard | Owner | Variable đặc trưng | Mức quan trọng |
|---|---|---|---|
| Checkout — Service — RED | Checkout Team | `service=checkout` | Cao |
| Payments — Service — RED | Payments Team | `service=payment` | Cao |
| Shared — On-call — Overview | SRE | `service` cho phép All | Rất cao |
| Staging — Performance | Performance Team | `environment=staging` | Trung bình |
| Incident — Logs and Traces | On-call | `trace_id`/`operation` | Cao |

Sửa panel từ dùng `${service}` sang `${application}` có thể làm hỏng bốn trong năm dashboards nếu chỉ một dashboard định nghĩa biến `application`. Thử một dashboard sửa đổi không đủ để kết luận thay đổi an toàn.

## 3. Xác định panel có thật sự được dùng chung không

Trước hết, phân biệt **Library panel** với panel được sao chép:

1. Mở dashboard chứa panel.
2. Xem panel menu/Editor để nhận diện trạng thái Library panel.
3. Vào **Dashboards → Library panels**.
4. Tìm theo tên hoặc lọc theo folder/type.
5. Mở chi tiết Library panel và xem những dashboards đang sử dụng.
6. So sánh tên và UID trong danh mục với panel cần thay đổi.

Theo hướng dẫn Grafana hiện hành, trang **Library panels** cho phép xem panel nào đang được sử dụng và mở dashboard chứa panel thông qua liên kết **View panel in ...**. Đây là bằng chứng trực tiếp tốt hơn việc tìm tên panel trong mọi dashboard một cách thủ công.

### Trường hợp dễ nhầm

- Hai panel có cùng title chưa chắc liên kết tới cùng Library panel.
- Một panel được Duplicate có thể trông y hệt Library panel nhưng là bản sao độc lập.
- Một dashboard có nhiều copies của cùng panel title nhưng chỉ một copy còn liên kết.
- Panel vừa được tạo Library panel cần **Save dashboard nguồn** để hoàn tất việc chuyển panel nguồn sang dạng dùng chung theo UI workflow.
- Nếu Library panel không có dashboard nào sử dụng, thay đổi hiện không lan tới dashboard nào; vẫn phải kiểm tra các quy trình khác đang tạo thêm liên kết.

**Tên là chỉ dấu giao diện; UID/library identity mới là thông tin cần kiểm tra khi đánh giá quan hệ tham chiếu.**

## 4. Lập inventory trước khi sửa

Mở Library panels → chọn panel → xem danh sách dashboard sử dụng. Với mỗi dashboard, ghi:

| Trường | Lý do |
|---|---|
| Dashboard title và UID | Nhận diện chính xác, tránh nhầm dashboard cùng tên |
| Folder và owner | Biết ai cần phê duyệt/nhận thông báo |
| Môi trường và cluster | Phân biệt staging, production, test |
| Dashboard variables | Xác định tên biến, single/multi/All và biến phụ thuộc |
| Data source UID | Phát hiện datasource không tương thích giữa các nơi |
| Dashboard time range/refresh | Kiểm tra query theo thời gian thực và lịch sử |
| Các panel/data links liên quan | Phát hiện luồng drill-down bị ảnh hưởng |
| Người xem và mức quan trọng | Ưu tiên kiểm thử |
| Quyền xem/chỉnh sửa | Tránh “works for Admin only” |
| Source of truth | UI, provisioning, API hoặc IaC |

### Mẫu inventory cho Library panel

~~~text
Library panel name: Shared | HTTP | Error ratio
Library panel UID: [đọc từ Grafana thực tế]
Library panel folder: Shared Operations
Owner: Observability Platform
Proposed change: [nêu thay đổi]
Reason: [ticket / incident / improvement]

Usage:
  - dashboard UID: checkout-red
    folder: Checkout Team / Service Monitoring
    environment: production
    variable contract: environment, cluster, service
    criticality: high
  - dashboard UID: shared-oncall
    folder: Shared Operations
    environment: multi-cluster
    variable contract: environment, service (multi/all)
    criticality: critical
  - dashboard UID: staging-loadtest
    folder: Performance
    environment: staging
    variable contract: environment, application
    criticality: medium
~~~

Các UID/owners là tình huống giả định. Không coi đây là inventory của hệ thống thực; lấy danh sách từ Grafana đang sử dụng.

### Chú ý danh sách phụ thuộc có thể thay đổi

Giữa lúc lập inventory và lúc phát hành, một dashboard mới có thể được tạo và dùng Library panel đó. Trước khi triển khai thay đổi quan trọng, mở lại Library panels và đối chiếu usage list mới nhất. Không chỉ dựa vào ảnh chụp cách đó nhiều ngày.

## 5. Ranh giới của định nghĩa chung và ngữ cảnh dashboard

Một Library panel lưu định nghĩa panel; nhưng nhiều giá trị của query được quyết định trong dashboard đang hiển thị.

| Thành phần | Thường thuộc | Rủi ro khi thay Library panel |
|---|---|---|
| PromQL/LogQL/TraceQL trong panel | Library panel | Thay query trên mọi dashboard sử dụng |
| Visualization type | Library panel | Có thể không phù hợp data frame ở dashboard khác |
| Field overrides, units, thresholds | Library panel | Thay cách đọc số và màu ở tất cả nơi dùng |
| Transformations/Reduce | Library panel | Có thể bỏ/đổi field cần cho downstream links |
| Data links | Library panel | Đích link và template giá trị click đổi |
| Tên/giá trị dashboard variables | Mỗi dashboard | Library panel không tự tạo biến thiếu |
| Time range và timezone dashboard | Mỗi dashboard | Query chung có thể trả kết quả khác do range khác |
| Dashboard panels xung quanh | Mỗi dashboard | Ý nghĩa so sánh có thể thay dù panel chung đúng |
| Folder/dashboard permissions | Grafana RBAC | Người dùng có thể không xem được hoặc không có quyền edit |
| Datasource permissions/tenant | Backend + Grafana | Query có thể chạy ở datasource/tenant khác |
| Vị trí panel, điều hướng dashboard | Dashboard layout | Thường không phải mục tiêu chính của việc sửa Library panel |

**Quy tắc hợp đồng:** hãy coi panel dùng chung như một thành phần API: tên biến đầu vào, nguồn dữ liệu, tên fields/labels đầu ra và units là các điều kiện mà dashboard phụ thuộc. Thay một phần hợp đồng là **breaking change**, kể cả panel vẫn hiển thị tại dashboard gốc.

## 6. Hợp đồng về variables: nơi dễ hỏng nhất

Giả sử panel chia sẻ có PromQL:

~~~promql
sum by (service_name) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service_name=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

Panel ngầm yêu cầu:

- Dashboard phải có variable `environment`.
- Dashboard phải có variable `service`.
- Values phải tương thích với metric label `service_name`.
- Các matchers dùng `=~` cần interpolation/escaping tương thích với Multi-value/All.
- Data source phải có metric `http_requests_total` và các labels đó.
- Khoảng thời gian phải đủ cho `rate()`.

### Đề xuất thay đổi gây lỗi

~~~promql
sum by (application) (
  rate(
    http_requests_total{
      env=~"${env:regex}",
      application=~"${application:regex}"
    }[$__rate_interval]
  )
)
~~~

Query mới không đơn thuần đổi tên hiển thị. Nó yêu cầu **ba variable/label names mới**. Nếu dashboard hiện chỉ có `environment`, `service`, Prometheus có thể trả No data hoặc query lỗi do interpolation; nếu tình cờ có `env` và `application` nhưng ý nghĩa khác, kết quả còn có thể **sai nhưng trông hợp lý**.

### Contract table

| Contract | Trước | Sau | Cách đánh giá |
|---|---|---|---|
| Variable environment | `environment` | `env` | Có ở mọi dashboard dùng panel? |
| Variable service | `service` | `application` | Values và All có tương thích? |
| Metric label | `service_name` | `application` | Metric mới có label đó? |
| Series label đầu ra | `service_name` | `application` | Legend/data links có phụ thuộc label cũ? |
| Query backend | Prometheus A | Prometheus B | UID và quyền ở các dashboard? |

Nếu không chứng minh được toàn bộ dashboards đáp ứng hợp đồng mới, hãy coi đề xuất là **breaking change**; nên tạo Library panel phiên bản mới, thử riêng hoặc triển khai migration có kế hoạch.

## 7. Những thay đổi cấu hình có mức rủi ro khác nhau

| Thay đổi | Khả năng ảnh hưởng | Ví dụ lỗi |
|---|---|---|
| Title/description | Thấp, nhưng ảnh hưởng nhận diện | Dashboard trực ca mất tiêu đề quen thuộc |
| Màu, legend, line width | Thấp–trung bình | Người trực ca hiểu nhầm màu critical |
| Unit/decimal | Trung bình–cao | Error ratio 0.05 hiển thị 0.05% thay vì 5% |
| Threshold/value mappings | Cao nếu dùng để quyết định | 0.1% bị hiển thị đỏ hoặc 10% hiển thị xanh |
| Field overrides | Trung bình–cao | Thay màu/field của một series sai |
| Transformation/Reduce/Join | Cao | Trường `service_name` bị mất khiến Data link hỏng |
| Query expression / aggregation | Cao | p95 và error ratio đổi định nghĩa |
| Metric name/labels | Cao | No data khi dashboard không có schema mới |
| Datasource/UID/tenant | Rất cao | Đọc sai environment hoặc mất quyền |
| Data links/derived context | Cao | Click service nhưng mở logs của service khác |
| Visualization plugin/type | Trung bình–cao | Loại panel mới không hỗ trợ data frame hiện tại |
| Query time window / interval | Cao trong phân tích sự cố | Số liệu không so sánh được giữa dashboard |
| Xóa Library panel | Rất cao | Mọi dashboard tham chiếu có nguy cơ không hiển thị đúng |

Mức độ chỉ là **đánh giá khởi tạo**; cần điều chỉnh theo độ quan trọng và danh sách dashboard thực tế. Thay threshold trên dashboard trực ca có thể rủi ro cao hơn sửa một truy vấn phụ ít người dùng.

## 8. Thang đánh giá blast radius có thể áp dụng trong review

Để người review thống nhất, chấm ba chiều từ 1 đến 5:

| Điểm | Reach: số dashboard/người dùng | Severity: nếu hỏng | Detectability: phát hiện lỗi |
|---|---|---|---|
| 1 | Một dashboard lab, ít người dùng | Chỉ thay trình bày nhỏ | Có test tự động/preview rõ |
| 2 | Một team, vài dashboards | Một số panel đọc khó | Dễ phát hiện qua smoke test |
| 3 | Nhiều team | Sai dữ liệu triage một phần | Cần so sánh theo nhiều selectors |
| 4 | Dashboard trực ca / production | Mất KPI hoặc sai ngưỡng | Có thể âm thầm sai |
| 5 | Hệ thống dùng rộng / business critical | Ra quyết định incident sai, rủi ro an toàn | Khó phát hiện, không có nguồn đối chứng |

Ví dụ công thức nội bộ:

~~~text
Risk score = Reach × Severity × Detectability
Điểm tối thiểu: 1
Điểm tối đa: 125
~~~

Quy ước minh họa:

| Risk score | Phân nhóm đề xuất | Hướng hành động |
|---|---|---|
| 1–15 | Thấp | Review thường + smoke test |
| 16–45 | Trung bình | Chủ sở hữu duyệt, test các contexts đại diện |
| 46–80 | Cao | Lập usage inventory đầy đủ, staged rollout và rollback |
| 81–125 | Rất cao | Change window, owner approvals, full regression và theo dõi sau triển khai |

Đây là **rubric lab** do bài học đề xuất, không phải công thức/mức rủi ro Grafana tự cung cấp. Điểm không thay thế kiểm soát về security/privacy.

### Ví dụ tính điểm

Sửa PromQL p95 của Library panel đang dùng trên sáu dashboards, gồm shared on-call production: Reach=4, Severity=5, Detectability=4, tổng điểm **80**. Theo rubric này, đổi query cần staged rollout, kiểm thử production-like data và phương án phục hồi, không chỉ Save trong giờ cao điểm.

## 9. Tác động đến Metrics: một lỗi tính toán có thể lan rộng

Tính error ratio cần dùng **tổng tốc độ lỗi chia tổng tốc độ requests**, không lấy trung bình không trọng số của tỷ lệ theo instance.

Ví dụ PromQL:

~~~promql
100 *
sum(
  rate(http_requests_total{
    environment=~"${environment:regex}",
    service_name=~"${service:regex}",
    status_code=~"5.."
  }[$__rate_interval])
)
/
sum(
  rate(http_requests_total{
    environment=~"${environment:regex}",
    service_name=~"${service:regex}"
  }[$__rate_interval])
)
~~~

### Minh họa tại hai instances

| Instance | Requests | Lỗi 5xx | Error ratio |
|---|---:|---:|---:|
| A | 1000 | 10 | 1% |
| B | 10 | 5 | 50% |
| **Tổng** | **1010** | **15** | **~1,485%** |

Trung bình đơn giản của hai tỷ lệ là **25,5%**, sai rất xa tỷ lệ toàn service. Nếu người sửa Library panel chuyển sang `avg by(...)` trên các ratio theo instance, mọi dashboard phụ thuộc có thể cùng hiển thị số sai.

### Nguy cơ khi đổi units

Query trên nhân 100, trả giá trị 1.485 cho ~1.485%. Grafana có nhiều unit kiểu percent khác nhau tùy scale:

- Giá trị **0 đến 1** dùng định dạng percent có kỳ vọng fraction.
- Giá trị **0 đến 100** dùng percent unit kỳ vọng số phần trăm thực.

Nếu chỉ đổi unit nhưng không đổi công thức, panel có thể nhân thêm 100 khi hiển thị. Phải kiểm tra raw query result và số hiển thị trong mọi dashboards quan trọng.

### Counter và rate

Không thay `rate(counter[5m])` bằng việc xem counter tổng trực tiếp nếu panel có ý nghĩa throughput/errors per second. Cũng không dùng `irate` cho những quyết định cần đường xu hướng ổn định mà chưa chứng minh hiệu quả. Việc đổi cửa sổ rate 5m sang 1m có thể tạo biểu đồ nhạy hơn với spike nhưng cũng nhiễu hơn.

## 10. Tác động đến p95: đừng thay phép tổng hợp sai

Với Prometheus **classic histogram**, p95 theo service thường được tính:

~~~promql
histogram_quantile(
  0.95,
  sum by (service_name, le) (
    rate(
      http_server_request_duration_seconds_bucket{
        environment=~"${environment:regex}",
        service_name=~"${service:regex}"
      }[$__rate_interval]
    )
  )
)
~~~

### Các thay đổi có thể gây sai

- Bỏ `le` khỏi `sum by` khiến `histogram_quantile` không còn thông tin bucket cần thiết.
- Đổi `service_name` thành label khác khiến legend/Data link dựa vào service_name mất giá trị.
- Trung bình `p95` của từng instance rồi gọi đó là p95 toàn service là **không tương đương** với tính p95 từ histogram buckets đã gộp.
- Đổi metric seconds sang milliseconds nhưng không đổi Unit sẽ phóng đại/thu nhỏ latency 1000 lần.
- Dùng query native histogram cho metric classic histogram (hoặc ngược lại) khi backend không khớp.
- Thay bucket/rate interval có thể đổi hình dáng percentile và chi phí truy vấn.

### Chú ý dữ liệu ở mỗi dashboard

Dashboard production có nhiều request nên histogram mượt; dashboard staging ít request có thể ra No data hoặc quantile nhảy mạnh ở cửa sổ ngắn. Một query “ổn” ở staging không tự bảo đảm dashboard production đúng, và ngược lại.

## 11. Tác động đến Logs: LogQL và data frame có thể đổi

Một Library panel dùng Loki:

~~~logql
{environment=~"${environment:regex}", service_name=~"${service:regex}"}
  | json
  | __error__ = ""
  | level = "error"
~~~

Nếu thay bằng:

~~~logql
{environment=~"${environment:regex}", service_name=~"${service:regex}"}
  |= "error"
~~~

thì query chuyển từ lọc **trường level chính xác** sang **tìm chuỗi “error” trong raw line**. Dòng chứa thông điệp “no errors” cũng có thể match. Số dòng, ý nghĩa cảnh báo và số liệu hiển thị có thể đổi đáng kể.

### Những dependency cần kiểm tra

1. Loki stream labels có giống nhau giữa prod/staging không?
2. Parser JSON/regexp có tạo field mà Table transformations/Data links đang cần không?
3. Query limit và sort direction có được dashboard sử dụng như một **danh sách mẫu**, không bị hiểu là tổng số log events?
4. Trace ID hiện ở log body/structured metadata hay là derived field?
5. Time range của dashboard còn trong retention của Loki không?
6. Loki tenant/datasource UID có khác giữa các team?
7. Panel type mới có còn hỗ trợ logs display như trước không?

Một panel Logs được dùng chung không tự đồng nghĩa mọi dashboard có cùng quyền truy cập logs. Quyền tại datasource/backend và cấu hình tenant vẫn phải được kiểm tra.

## 12. Tác động đến Traces và liên kết tín hiệu

Panel Table có Data link từ một dòng log/metric sang Tempo:

~~~text
/d/TRACE-DETAILS/trace-investigation?var-service=${__data.fields["service_name"]}&${__url_time_range}
~~~

Nếu Library panel thay transformation để field `service_name` biến mất, URL sẽ không còn nhận đúng service. Nếu chỉ giữ Data link ở editor mà không click thử trên dashboard phụ thuộc, lỗi có thể bị bỏ sót.

### Các đường correlation cần phân biệt

| Nguồn | Đích | Thành phần cần kiểm tra |
|---|---|---|
| Prometheus exemplar | Tempo exact trace | Exemplar label trace ID, Tempo datasource, sampling/retention |
| Loki log line | Tempo trace | Loki Derived fields, regex/field, Internal link |
| Tempo span | Loki logs | Tempo Trace to logs config, tags/labels, time shifts |
| Tempo span | Prometheus metrics | Tempo Trace to metrics config, metric labels/query |
| Table/Time series Data link | Dashboard điều tra | Field/series label, variable mapping, time range |

Không coi một trace ID trong logs hoặc exemplar là đảm bảo trace còn tồn tại: sampling/retention của Tempo có thể khiến trace không tìm thấy dù link được cấu hình đúng.

### Nếu đổi fields/labels

Trước khi Save thay đổi Library panel, mở ít nhất một dashboard phụ thuộc có data link, click một giá trị thật và xác minh:

- Giá trị URL đã nội suy là service/instance/trace ID chính xác, không phải raw metric value.
- Time range `from/to` đúng mục tiêu.
- Destination variables nhận giá trị.
- Truy vấn Prometheus/Loki/Tempo ở dashboard đích áp dụng đúng filters.
- Người dùng Viewer có quyền và không vượt tenant boundary.

## 13. Tác động đến transformations và field overrides

Transformations có thể đổi data frame trước khi visualization và Data links dùng nó. Đổi thứ tự transformations cũng có thể làm thay ý nghĩa.

### Ví dụ pipeline

~~~text
Prometheus Query A: Requests by instance
Prometheus Query B: Errors by instance
  → Join by field instance
  → Add field from calculation (error / total)
  → Organize fields (rename/hide/reorder)
  → Field overrides: Unit %, threshold
  → Table với Data link từ instance
~~~

### Những thay đổi nguy hiểm

- Join trên trường `service` thay cho `instance` có thể trộn nhiều instances thành một dòng.
- Đổi calculation Error/Total thành Total/Error tạo số vô nghĩa khi error=0.
- Đổi field label từ `instance` sang `pod` trong transformation có thể phá Data link phụ thuộc tên cũ.
- Ẩn field `trace_id` bằng phương pháp loại khỏi data frame có thể làm link không còn dữ liệu, khác với chỉ ẩn hiển thị.
- Dùng Reduce `Last` thay `Total` trên series thời gian làm thay KPI nếu ý nghĩa ban đầu là tổng trong kỳ.
- Đổi threshold scale khi query có `*100` khiến màu severity sai.
- Vẽ raw histogram bucket counter bằng Time series nhưng đặt tiêu đề latency p95 là sai ý nghĩa.

### Một bảng kiểm tra hợp đồng dữ liệu

| Field đầu ra | Kiểu | Đơn vị | Cần cho |
|---|---|---|---|
| `instance` | String | Không | Legend, Data link |
| `requests_per_second` | Number | req/s | Bar/Stat |
| `error_ratio` | Number | percent 0–100 | Threshold, KPI |
| `p95_seconds` | Number | seconds | Latency chart |
| `trace_id` | String | Không | Exact trace link |

Trước/sau thay đổi, dùng **Panel → Inspect → Data** để đối chiếu tên field, types, nulls và số rows. Sau đó dùng **Inspect → Query** và **Panel JSON** để so sánh query/options. Tên tab có thể khác tùy phiên bản và plugin.

## 14. Hiệu năng: Library panel không phải “query cache”

Library panel dùng chung định nghĩa, **không có nghĩa kết quả truy vấn được chia sẻ giữa mọi dashboard**. Mỗi dashboard mở panel có thể thực hiện query tới datasource theo time range, variables, refresh interval và cơ chế cache riêng của hệ thống.

### Ví dụ về tải

Giả sử một Library panel có hai PromQL queries:

| Dashboard | Viewers đồng thời | Refresh | Queries/panel lần refresh |
|---|---:|---|---:|
| Checkout Service | 10 | 30s | 2 |
| Payments Service | 8 | 30s | 2 |
| Shared On-call | 4 | 15s | 2 |
| Operations TV | 2 | 10s | 2 |

Ước lượng **tốc độ query requests** trong tình huống mỗi người có trang riêng, không dùng cache hay dedup:

~~~text
Checkout:     10 × 2 / 30 = 0,67 queries/s
Payments:      8 × 2 / 30 = 0,53 queries/s
Shared:        4 × 2 / 15 = 0,53 queries/s
Operations TV: 2 × 2 / 10 = 0,40 queries/s
Total ≈ 2,13 queries/s
~~~

Đây chỉ là phép tính minh họa; Grafana/browser/backend có thể cache, batch hoặc tối ưu một số request. Nếu sửa panel từ một query aggregate theo service sang query có nhiều series theo pod/route, **chi phí trên mỗi lần query** có thể tăng đáng kể ở tất cả các dashboard.

### Những thay đổi cần đánh giá tải

- Tăng thời gian truy vấn từ 1 giờ sang 30 ngày.
- Bỏ selector `cluster` hoặc `service` khiến query quét toàn môi trường.
- Thêm `topk` sau phép tính đắt mà không giới hạn khối lượng được xử lý.
- Thêm regex matcher quá rộng cho labels có cardinality cao.
- Chuyển Loki từ log metric query đã aggregate sang raw log lines với giới hạn lớn.
- Thêm TraceQL search rộng trên Tempo mà không giới hạn scope/time.
- Dùng transformations trong browser thay vì aggregate phù hợp ở datasource.

### Không nhầm với Dashboard data source

Grafana có special **Dashboard data source** giúp một panel dùng lại kết quả truy vấn của panel khác trong **cùng dashboard** khi phù hợp. Cơ chế này khác Library panel. Khi đổi Library panel, **không giả định** số query backend giảm chỉ vì định nghĩa được dùng chung.

## 15. An toàn và phân quyền của panel dùng chung

Library panels được lưu trong folders; quyền đối với chúng có thể được điều khiển bằng Grafana RBAC và quyền folder. Tài liệu Grafana xác định các actions như `library.panels:read`, `library.panels:create`, `library.panels:write` và `library.panels:delete`.

### Hai tầng quyền cần kiểm tra

1. **Quyền sửa/tạo Library panel**: chỉ các maintainers được phép thay định nghĩa dùng chung.
2. **Quyền xem dashboard và truy vấn datasource**: người dùng mở dashboard phải có quyền truy cập tương ứng.

Library panel không cấp thêm quyền đến Prometheus, Loki, Tempo hoặc tenant backend. Khi chuyển datasource từ `prometheus-staging` sang `prometheus-prod`, phải đánh giá cả **an toàn thông tin và tính đúng đắn của dữ liệu**, không chỉ xem panel có hiển thị hay không.

### Các rủi ro bảo mật thực tế

- Query mới bỏ matcher `environment`/`tenant` và hiển thị dữ liệu vượt scope dự kiến.
- Panel được link tới dashboard có quyền xem rộng hơn nhưng datasource/backend chưa chặn truy vấn phù hợp.
- Data link mới chèn `trace_id`, `user_id`, API token hoặc nội dung log nhạy cảm vào URL.
- Tooltip/Table lộ labels/fields chứa PII hoặc identifiers không được phép công bố.
- Người có Edit ở folder cha nhận quyền chỉnh Library panel ở folder con do inheritance.
- Một thay đổi quyền ở folder Library panel khiến maintainers không thể sửa hoặc người dùng không thể dùng tài nguyên theo kỳ vọng.

**Nguyên tắc:** không dùng dashboard variable ẩn, tag, panel title hay URL làm security boundary. Phân quyền thực tế cần được thực thi tại Grafana RBAC và datasource/backend.

### Bảng kiểm soát

| Kiểm tra | Ai xác nhận? | Tiêu chí |
|---|---|---|
| Library panel folder owner | SRE/Platform | Owner rõ và quyền write giới hạn |
| Usage dashboards | Dashboard owners | Mỗi dashboard có người được liên hệ |
| Datasource UID và tenant | Data platform/Security | Không truy vấn chéo phạm vi |
| New Data links | Dashboard maintainer | Không lộ secret/PII và nhận đúng context |
| Viewer test | Người có quyền giống on-call | Xem/query được đúng dữ liệu đã cho phép |

## 16. Alerting: thay panel không đồng nghĩa thay alert rule

Library panel là thành phần trình bày và query ở dashboard. Trong Grafana Alerting hiện đại, **Grafana-managed alert rules là tài nguyên cảnh báo được quản lý riêng**. Không được mặc định rằng sửa PromQL hoặc threshold của Library panel sẽ sửa alert rule đang hoạt động.

Ví dụ:

~~~text
Library panel Error ratio:
  Query: 5xx / requests
  Threshold hiển thị: 2%

Alert rule CheckoutHighError:
  Evaluation query: metric/query riêng
  Condition: ratio > 0.02
  Evaluation interval: 1m
~~~

Thay Library panel threshold thành 5% có thể khiến dashboard trông xanh hơn, trong khi alert rule vẫn cảnh báo ở 2%. Điều ngược lại cũng có thể xảy ra nếu alert rule được sửa độc lập.

### Khi thay panel có liên quan đến alert

1. Xác định panel đang dùng để **giám sát bằng mắt** hay được đội trực ca xem là phản ánh alert chính thức.
2. Mở Grafana Alerting để xem rule thực, expression, labels và thresholds.
3. So sánh query và đơn vị giữa panel với rule.
4. Nếu thay đổi định nghĩa SLI/SLO, lập change riêng cho alert rule theo owner.
5. Kiểm tra annotation/incident workflow nếu dashboard dựa vào chúng để giải thích alert.
6. Không ghi “alert đã cập nhật” chỉ vì Save Library panel thành công.

## 17. Quy trình đánh giá trước khi thay đổi (pre-change review)

### Bước 1 — Ghi mục tiêu

Một thay đổi phải có lý do có thể kiểm chứng:

~~~text
Change ID: LP-CHG-2026-001
Library panel: Shared | HTTP | Error ratio
Goal: sửa mẫu số error ratio để tính từ total requests
Current behavior: trung bình không trọng số giữa instances
Expected behavior: sum(errors) / sum(requests)
Out of scope: không đổi datasource, variables, Data links, thresholds
Owner: Observability Platform
~~~

### Bước 2 — Inventory phạm vi

Mở Dashboards → Library panels → chọn panel → ghi tất cả dashboard sử dụng, UID, owner, folder và criticality. Cần chú ý dashboards ít dùng nhưng có tác động lớn, ví dụ trang trực ca trong sự cố.

### Bước 3 — Phân loại thay đổi

Đánh dấu một hoặc nhiều nhóm:

- Display only.
- Field/output schema.
- Query semantics.
- Datasource/tenant.
- Interaction/Data link.
- Performance.
- Permissions/security.

Nếu query semantics hoặc output schema thay đổi, bắt buộc có **trước/sau** bằng dữ liệu.

### Bước 4 — Định nghĩa test cases

Tối thiểu cần kiểm tra:

- Mỗi dashboard quan trọng hoặc mỗi nhóm context đại diện.
- Mỗi datasource/tenant/label schema khác nhau.
- Single-value, Multi-value và All của variables.
- Relative time và absolute incident range.
- No data/null/zero và low-traffic cases.
- Data links/correlations từ field/series labels.
- Viewer permissions.
- Performance ở refresh/time range đặc trưng.

### Bước 5 — Quyết định phát hành

Nếu không đủ thông tin về một dashboard rất quan trọng, **không thử thay trực tiếp vào Library panel production**. Hãy dùng một Library panel candidate trong folder lab, thay trên dashboard thử nghiệm, hoặc mời owner đối chiếu trước.

## 18. Ma trận phụ thuộc mẫu: cùng Library panel, context khác nhau

Giả sử một Library panel có UID `shared-http-errors` được sáu dashboard dùng:

| ID | Dashboard | Variables | Data source | Rủi ro đặc trưng |
|---|---|---|---|---|
| P01 | Checkout RED | `environment`, `service` | Prometheus Prod | Đúng labels và units |
| P02 | Payments RED | `environment`, `service` | Prometheus Prod | Different traffic volume |
| P03 | Shared On-call | `environment`, `service` (Multi/All) | Prometheus Prod | All/regex và high cardinality |
| P04 | Staging Performance | `env`, `application` | Prometheus Staging | Variable name mismatch |
| P05 | Operations History | `environment`, `service` | Prometheus Long-term | Retention và query range |
| P06 | Incident Investigation | `environment`, `service`, `instance` | Prometheus Prod + Tempo | Data links và label propagation |

### Kết quả đánh giá thay đổi

Đề xuất mới đổi query từ dùng `service_name` sang `app`, bỏ nhãn `instance` và đổi unit sang milliseconds:

| ID | Query hợp lệ? | Giá trị đúng? | Data link đúng? | Quyết định |
|---|---|---|---|---|
| P01 | Chưa rõ | Cần map label | Không áp dụng | Chưa phát hành |
| P02 | Chưa rõ | Cần map label | Không áp dụng | Chưa phát hành |
| P03 | Rủi ro All | Cần test Multi/All | Có thể có | Chưa phát hành |
| P04 | Có thể phù hợp biến mới | Phải kiểm tra metric label | Không áp dụng | Test riêng |
| P05 | Chưa rõ | Khác retention/unit | Không áp dụng | Test lịch sử |
| P06 | Có thể query chạy | Không chắc vì label rơi | Có nguy cơ hỏng | Chưa phát hành |

Kết luận: **không nên cập nhật trực tiếp panel chung** khi chưa sửa hợp đồng dữ liệu hoặc có kế hoạch migration. Một panel candidate dùng riêng cho P04 có thể hợp lý; các dashboard còn lại giữ bản ổn định.

## 19. Kiểm thử theo ngữ cảnh dữ liệu

### Thử với Prometheus

Kiểm tra ít nhất các cases:

| Case | Mục tiêu | Dấu hiệu PASS |
|---|---|---|
| Service đơn | `service=checkout` | Query chỉ chọn checkout |
| Multi-service | `service=checkout,payment` theo UI | Regex interpolation đúng nhiều giá trị |
| All service | `service=All` | Không vô tình quét sang tenant/cluster khác |
| Zero traffic | Request counter không tăng | No data/undefined ratio được giải thích |
| Counter reset | Pod restart | `rate()` xử lý counter reset theo thiết kế |
| Low traffic | staging ít requests | p95/ratio không bị diễn giải quá mức |
| High traffic | production peak | Query performance ổn định |
| Absolute time | một incident lịch sử | Query trong retention và time range đúng |

### Thử với Loki

Kiểm tra schema khác nhau giữa service:

~~~logql
{environment=~"${environment:regex}", service_name=~"${service:regex}"}
  | json
  | __error__ = ""
  | level = "error"
~~~

Nếu service A ghi `level` là string còn service B ghi `severity`, panel chung không lọc đúng cả hai. Cần chuẩn hóa schema, query tách nhánh hoặc quyết định panel không thực sự dùng chung được. Đừng “fix” bằng cách tìm chuỗi `error` mà chưa kiểm tra false positives.

### Thử với Tempo

Nếu panel chứa trace link, dùng một trace ID hợp lệ từ dữ liệu lab; kiểm tra datasource/tenant, timestamp và link. Nếu trace không tìm thấy do sampling/retention, ghi kết quả là **trace unavailable** chứ không tự kết luận link hỏng.

### Thử với Table/Time series

Thử click đúng field/series label và xác minh URL đã nội suy; ví dụ:

~~~text
/d/service-detail/service-investigation?var-service=${__field.labels.service_name}&${__url_time_range}
~~~

Nếu label `service_name` bị query aggregation loại mất, link có thể truyền rỗng. Không dùng `__value.raw` làm tên service khi đây là raw RPS/latency numeric value.

## 20. Phương án rollout: không có canary “miễn phí” cho panel chung

Khi Save một Library panel đang được dùng nhiều nơi, bản cập nhật **lan tới tất cả instances đang liên kết**. Vì vậy, không thể gọi việc mở một dashboard staging, sửa cùng Library panel và Save là “canary an toàn”: đó vẫn là **thay đổi global**.

### Cách thử thay đổi có kiểm soát

~~~mermaid
flowchart TD
    OLD["Library panel stable"] --> USE["Nhiều dashboard production"]
    OLD --> COPY["Tạo candidate riêng có UID khác"]
    COPY --> TEST["Dashboard lab / đại diện"]
    TEST --> DEC{"Pass đủ tests?"}
    DEC -->|"Không"| FIX["Sửa candidate, không đụng stable"]
    FIX --> TEST
    DEC -->|"Có"| CHOICE{"Migration strategy"}
    CHOICE --> A["Chỉnh stable toàn cục, có change window"]
    CHOICE --> B["Replace từng dashboard sang candidate"]
    CHOICE --> C["Unlink dashboard ngoại lệ"]
    A --> CHECK["Regression + theo dõi"]
    B --> CHECK
    C --> CHECK
~~~

### Chiến lược A — Update in place

Phù hợp nếu thay đổi tương thích ngược, đã test đủ dashboard, có backup định nghĩa panel, owner đã duyệt và có cửa sổ rollout phù hợp.

### Chiến lược B — Candidate version + Replace

Tạo Library panel mới có UID riêng (ví dụ `shared-http-errors-v2`) trong lab/managed folder; thử với dashboard đại diện, rồi dùng **Replace library panel** trên từng dashboard đã được duyệt. Cách này giúp giới hạn ảnh hưởng theo từng dashboard trong quá trình migration.

### Chiến lược C — Unlink ngoại lệ

Nếu một dashboard có schema/variable đặc thù và không thể theo contract chung, dùng **Unlink library panel** để cho phép sửa panel đó độc lập. Sau khi unlink, dashboard sẽ **không nhận thay đổi tiếp theo của Library panel gốc**. Phải ghi rõ owner chịu trách nhiệm panel ngoại lệ và nguy cơ drift.

### Không dùng phương án D — Save trước rồi kiểm tra sau

Một thay đổi không tương thích có thể làm hỏng đồng thời nhiều dashboards trong khi bạn chưa biết tất cả consumers. Với panel dùng cho trực ca hoặc nhiều teams, cách làm này không đáp ứng nguyên tắc quản trị thay đổi.

## 21. Thực hiện sửa và lưu Library panel đúng cách

Theo Grafana docs, quy trình cơ bản:

1. Mở dashboard có Library panel.
2. Chọn **Edit**.
3. Mở editor của Library panel qua panel menu.
4. Chỉnh sửa query/options cần thay.
5. Kiểm tra kết quả trong editor, so sánh Inspector Data/Query và Data links.
6. **Save Library panel** theo thao tác của phiên bản đang dùng.
7. Nếu dashboard có thay đổi khác cần lưu, thực hiện Save dashboard theo UI workflow.
8. Mở những dashboards đang sử dụng khác, refresh/reload và kiểm tra cùng config mới.
9. Ghi change ID, người duyệt, thời điểm phát hành và kết quả kiểm thử.

Tên nút và hành vi editor có thể khác giữa các phiên bản. **Không coi preview trong một dashboard là proof toàn bộ consumers đã kiểm thử**. Save chỉ là trạng thái cập nhật cấu hình; không chứng minh queries tại mọi nơi chạy thành công.

### Tự tạo Library panel mới khi cần

1. Trong dashboard lab, mở Edit và panel menu.
2. Chọn **More → New library panel**.
3. Đặt tên phân biệt rõ (ví dụ “Error ratio candidate v2”).
4. Chọn folder quản lý Library panel, không để ngẫu nhiên ở root.
5. Create library panel rồi Save dashboard nguồn.
6. Kiểm tra Library panels list để xác nhận UID mới.
7. Dùng **Use library panel** để đặt candidate vào dashboard thử.

Tạo mới Library panel từ một panel thường sẽ biến panel nguồn thành Library panel; **đừng vô tình chuyển panel production thành candidate khi chỉ muốn test**.

## 22. Unlink và Replace: kiểm soát một dashboard ngoại lệ

### Unlink

Theo UI Grafana:

1. Mở **Dashboards → Library panels**.
2. Chọn panel dùng chung.
3. Chọn dashboard cần tách qua usage list, click **View panel in ...**.
4. Vào Edit của dashboard.
5. Mở panel menu → **More → Unlink library panel**.
6. Xác nhận **Yes, unlink** và Save dashboard.
7. Thử thay đổi Library panel gốc trong lab; bản đã unlink không nhận thay đổi đó.

Sau Unlink, panel trong dashboard là **bản độc lập**. Không ghi “vẫn được đồng bộ với thư viện” trong inventory.

### Replace

1. Tạo candidate Library panel mới và kiểm thử.
2. Mở dashboard đang dùng panel cũ.
3. Vào Edit → panel menu → **More → Replace library panel**.
4. Chọn Library panel mới.
5. Save dashboard.
6. Kiểm tra UID panel mới và usage lists của cả hai Library panels.
7. Chạy lại queries, variables, links và permissions tại dashboard vừa đổi.

Các thao tác có thể có tên hơi khác trong UI version mới. Mỗi lần Replace/Unlink chỉ có ý nghĩa khi dashboard được lưu và bạn kiểm tra trạng thái mới.

### Khi nào không nên Unlink?

Nếu chỉ muốn chỉnh màu hoặc sửa query để mọi dashboard đồng nhất, Unlink tạo thêm các bản phân nhánh khó bảo trì. Hãy sửa panel dùng chung có kiểm soát. Chỉ Unlink khi có lý do rõ: schema khác, owner khác, requirement riêng hoặc cần giữ version cũ trong một giai đoạn migration.

## 23. Rollback: không nhầm lịch sử dashboard với lịch sử Library panel

Grafana hỗ trợ **Dashboard version history**, cho phép so sánh và khôi phục các phiên bản dashboard đã lưu. Tuy nhiên, khi một dashboard **vẫn tham chiếu cùng Library panel UID**, việc restore riêng dashboard version **không bảo đảm** hoàn tác định nghĩa Library panel hiện tại đã bị sửa.

### Phương án chuẩn bị trước thay đổi

- Lưu bản định nghĩa Library panel hiện tại theo cơ chế được tổ chức hỗ trợ, ví dụ JSON/API/IaC source đã kiểm soát quyền.
- Ghi chính xác Library panel UID, folder, query và options.
- Ghi danh sách dashboard phụ thuộc tại thời điểm triển khai.
- Nếu quản lý qua GitOps/API, tạo pull request có before/after diff và commit ID để có thể revert.
- Xác định ai có quyền restore/sửa Library panel.
- Thử rollback trên lab hoặc có runbook đã kiểm chứng.

### Nếu cần quay lui ngay

1. Xác nhận sự cố xuất hiện sau thay đổi Library panel.
2. So sánh các query/field outputs trước và sau.
3. Nếu candidate migration: dùng **Replace library panel** quay về bản stable trên các dashboard đã chuyển.
4. Nếu update in place: phục hồi **định nghĩa Library panel** từ bản đã lưu/commit trước đó bằng phương thức hỗ trợ; kiểm tra UID và references vẫn đúng.
5. Reload toàn bộ dashboards trong usage list và chạy smoke tests.
6. Kiểm tra dữ liệu thật, không chỉ thấy panel hiện lại.
7. Ghi post-incident note và hạn chế thay đổi tiếp cho tới khi tìm nguyên nhân.

### Tại sao dashboard restore không đủ?

~~~text
Dashboard A version 10 → reference Library panel X
Dashboard A version 11 → reference Library panel X

Library panel X changed:
  Query old → Query new

Restore Dashboard A version 10:
  reference vẫn là Library panel X
  X có thể vẫn đang mang Query new
~~~

Đây là mô hình lý giải dependency, không phải mô tả đầy đủ các API schemas của mọi phiên bản. **Rollback phải nhắm đúng tài nguyên đã thay đổi**.

## 24. Theo dõi sau phát hành và cảnh báo lỗi

Sau Save, cần kiểm tra **functional regression**, **query regression** và **user impact**:

| Nhóm | Cần quan sát | Cách kiểm tra |
|---|---|---|
| Functional | Panel có data, đúng units và đúng semantics | Dashboard views + Explore |
| Query | Query errors, timeout, No data | Inspector, backend query logs/metrics |
| Performance | Query duration, returned series, volume | Inspect Stats và datasource telemetry |
| Interaction | Data links/variables, trace correlation | Click thử với datapoint thật |
| Security | Quyền Viewer/Editor, tenant isolation | Tài khoản/role đại diện |
| Operational | On-call workflows, labels và thresholds | Owner sign-off, feedback |
| Rollback readiness | Có thể phục hồi panel cũ | Bản định nghĩa cũ và runbook |

### Những dấu hiệu cần rollback hoặc tạm dừng

- Một dashboard trực ca hiển thị dữ liệu của sai environment/tenant.
- Error ratio/p95 thay semantics mà người dùng không được thông báo.
- Một trong những dashboard quan trọng mất dữ liệu hoặc query liên tục lỗi.
- Link từ metrics → logs/traces truyền sai identifiers.
- Tải backend tăng đến mức ảnh hưởng các workloads khác.
- Mức quyền cần thiết bị thay đổi ngoài kế hoạch.

Ngưỡng “phải rollback” do tổ chức xác định; lỗi lộ dữ liệu hoặc sai phân quyền cần được xử lý ưu tiên hơn những thay đổi thuần túy về màu sắc.

## 25. Troubleshooting: lỗi chỉ xuất hiện trên một vài dashboard

| Triệu chứng | Khả năng xảy ra | Cách xử lý |
|---|---|---|
| Panel hoạt động trên Checkout nhưng No data trên Payments | Variables/label schema khác | So contract và query inspector |
| Một dashboard hiển thị raw `${service}` | Không có variable `service` hoặc nội suy không đúng | Tạo/mapping variable hoặc dùng panel riêng |
| Panel đúng ở production, sai ở staging | Datasource/labels/traffic khác | Kiểm tra source UID và Explore |
| Error ratio bị nhân 100 hai lần | Query và Unit không cùng scale | So raw number với unit |
| p95 khác sau sửa | Aggregate histogram sai hoặc changed interval | Kiểm tra `le`, quantile và range |
| Click instance không mở logs đúng | Transformation bỏ field/series label | Inspector Data, sửa Data link |
| Không còn link đến trace | Trace ID field bị rename hoặc Derived fields không đúng | Kiểm tra Loki/Tempo correlation |
| Shared on-call panel hết data khi chọn All | Query regex/variable All sai | Kiểm tra `:regex` và selectors |
| Query CPU tăng mạnh | Bỏ filter cluster hoặc tăng cardinality | Khôi phục matcher/aggregation |
| Query chậm chỉ ở dashboard lịch sử | Time range dài, retention/backend khác | Chia query window, optimize |
| Viewer không đọc được | Datasource/folder permissions khác | Kiểm tra effective permissions |
| Panel đổi ở mọi dashboard không mong muốn | Đã sửa Library panel chung | Tìm usage list, rollback định nghĩa |
| Sửa một panel mà các bản sao không đổi | Panel đã Duplicate/Unlink | Xác minh library reference |
| Restore dashboard history không revert | Library panel vẫn mang định nghĩa mới | Restore Library panel, không chỉ dashboard |
| Panel không xuất hiện trong Library panels list | Bản panel thường hoặc quyền đọc thiếu | Xác minh panel type và RBAC |
| Dùng Replace nhưng vẫn thấy bản cũ | Dashboard chưa Save hoặc browser state cũ | Save và reload, đối chiếu usage |
| Candidate ảnh hưởng cả production | Sửa nhầm shared UID thay vì tạo candidate mới | Stop rollout, rollback và phân tách UID |
| Query chỉ hỏng sau provisioning | UI bị ghi đè bởi source-of-truth | Sửa IaC/provisioning, test deploy |
| Alert vẫn chạy ngưỡng cũ | Rule độc lập với panel | Kiểm tra Grafana Alerting rules riêng |
| Một dashboard chỉ nhận dữ liệu ở admin | Viewer thiếu quyền hoặc tenant scope sai | Reproduce bằng role phù hợp |

## 26. Bài thực hành: đổi Library panel trên nhiều dashboard mà không gây sự cố

**Môi trường:** Grafana lab có ít nhất Prometheus datasource và một metric request counter; Loki/Tempo tùy chọn để kiểm tra Data links. Có quyền tạo/sửa Library panels và dashboards trong folder lab. **Không thực hiện thử nghiệm breaking changes trên production.**

### Pha A — Tạo shared panel

1. Ghi Grafana version và datasource UIDs của môi trường thực hành.
2. Tạo folder `Lab Shared Panels` và các dashboard lab khác nhau.
3. Tạo panel `HTTP | Error ratio` trên Dashboard A.
4. Dùng PromQL tính ratio từ sum(errors)/sum(requests).
5. Tạo variables `environment`, `service` trên Dashboard A.
6. Chuyển panel thành **New library panel**, đặt tên rõ và lưu trong folder lab.
7. Save dashboard nguồn và xác minh Library panel có trong danh sách.
8. Thêm Library panel vào Dashboard B và Dashboard C qua **Use library panel**.
9. Cho Dashboard B dùng `service` single-value; Dashboard C dùng Multi/All.
10. Mở Library panels → chọn panel và ghi usage list ba dashboards.

### Pha B — Tạo những ngữ cảnh khác nhau

11. Tạo Dashboard D có variable `application` nhưng không có `service` để mô phỏng incompatible contract.
12. Thêm Library panel vào Dashboard D.
13. Ghi hành vi query/No data và lý do variable mismatch; không dùng giả định.
14. Tạo một dashboard có absolute incident range để thử dữ liệu lịch sử.
15. Thử Viewer role hoặc quyền đọc hợp lệ, ghi kết quả.
16. Lập inventory UID, folder, owner, variables, datasource và criticality.

### Pha C — Đánh giá thay đổi

17. Đề xuất thay đổi `Last`/`Total` hoặc đơn vị percent nếu panel dùng transformations.
18. Dự đoán field schema nào có thể đổi; ghi danh sách Data links/overrides.
19. Chấm Reach, Severity, Detectability theo rubric; ghi điểm và quyết định.
20. Lưu định nghĩa cũ làm rollback source bằng cơ chế lab được phép.
21. Xem PromQL trong Explore và tính tay một trường hợp error ratio.
22. Ghi test cases cho single, multi, All, zero traffic và absolute range.
23. Không Save thay đổi vào Library panel chung ở giai đoạn này.

### Pha D — Candidate và kiểm thử

24. Tạo một **candidate Library panel khác UID**, từ định nghĩa được chấp thuận.
25. Thay query/unit/threshold theo đề xuất trên candidate.
26. Dùng dashboard lab riêng để gắn candidate.
27. So sánh trước/sau raw numbers qua Inspect → Data/Query.
28. Chạy test trên Dashboard B-like (single-value).
29. Chạy test trên Dashboard C-like (Multi/All).
30. Chạy test trên Dashboard D-like (missing variable) và ghi incompatibility.
31. Thử click Data link nếu panel có labels/fields tương ứng.
32. Thử refresh/time range dài hơn và quan sát query duration.

### Pha E — Rollout kiểm soát

33. Chọn một dashboard đã PASS, dùng **Replace library panel** để chuyển sang candidate.
34. Save dashboard, đối chiếu usage lists của stable và candidate.
35. Kiểm tra dashboard còn dùng stable vẫn giữ định nghĩa cũ.
36. Mở candidate dashboard với Viewer role, kiểm tra data source access.
37. Nếu cần sửa toàn bộ, yêu cầu owner phê duyệt kế hoạch rollout tiếp.
38. Nếu một dashboard đặc thù không thể theo contract chung, thử **Unlink** trong lab và ghi nhận trách nhiệm bảo trì.

### Pha F — Rollback và bàn giao

39. Cố ý tạo một thay đổi sai đơn vị trên candidate lab để quan sát.
40. Thực hiện rollback bằng Replace quay lại stable hoặc phục hồi candidate từ bản định nghĩa cũ.
41. So sánh query numbers, units và Data links sau rollback.
42. Xác minh dashboard version history không tự hoàn tác định nghĩa Library panel khác.
43. Ghi bảng PASS/FAIL cho mọi dashboard phụ thuộc.
44. Hoàn thành change record có blast radius, owner approvals, trước/sau, rollback instructions.
45. Kết luận nên update-in-place, Replace hay Unlink, giải thích lựa chọn.

### Rubric đánh giá

| Tiêu chí | Tỷ trọng gợi ý | Điều kiện PASS |
|---|---:|---|
| Inventory & blast radius | 20% | Tìm đủ usages và phân loại owner/criticality |
| Data/variable contracts | 20% | Chỉ rõ dependencies và breaking changes |
| Functional/query testing | 20% | Các contexts, percent math và Data links đúng |
| Staged rollout | 15% | Candidate UID riêng, Replace có kiểm soát |
| Rollback | 15% | Có bản định nghĩa cũ và chứng minh quay lui |
| Security & performance | 10% | Viewer access, tenant scope, query cost được kiểm tra |

Rubric này là đề xuất của bài thực hành, không phải điểm chất lượng Grafana tự tính.

## 27. Mẫu hồ sơ thay đổi và checklist cuối

### Change record

~~~text
Change ID: [ID]
Date/time + timezone: [time]
Grafana version: [version]
Library panel name / UID: [read from Grafana]
Library panel folder / owner: [folder / team]
Current definition backup: [source, commit, artifact ID]
Change summary: [precise change]
Reason and expected benefit: [ticket / incident]
Contract changes: [variables, metric labels, units, output fields, DS UID]
Usage count: [verified count]
Dependent dashboard UIDs: [list]
Critical dashboard owners: [names or teams]
Reach / Severity / Detectability: [1..5 each]
Risk score and decision: [score / rationale]
Privacy/tenant review: [PASS / FAIL / N/A]
Performance review: [baseline vs candidate]
Single/Multi/All tests: [results]
Relative/Absolute time tests: [results]
No data/zero tests: [results]
Data link and trace correlation tests: [results]
Viewer permission tests: [results]
Chosen strategy: [update in place / Replace / Unlink]
Rollout plan: [dashboard list and order]
Rollback plan: [owner, procedure, tested?]
Post-deploy verification: [date, evidence]
Status: [approved / blocked / rolled back / completed]
Open issues: [details]
~~~

### Checklist trước khi Save Library panel dùng chung

1. **Đúng đối tượng:** Đây là Library panel dùng chung, không phải bản Duplicate/Unlink.
2. **Đúng UID:** Lấy Library panel UID từ Grafana; không suy từ title.
3. **Đã xem usage list:** Ghi toàn bộ dashboards hiện dùng và xem lại trước phát hành.
4. **Có owners:** Người chịu trách nhiệm của từng dashboard quan trọng đã được liên hệ.
5. **Rõ phạm vi thay đổi:** Query, unit, transformations, thresholds, Data links hoặc datasource.
6. **Variable contract:** Mọi dashboard có tên biến phù hợp, hoặc đã có migration.
7. **Metric/label schema:** Query chạy đúng trên data sources thực tế.
8. **Output schema:** Tên field/series labels còn phù hợp với Data links và overrides.
9. **Tính toán đúng:** Error ratio có trọng số, p95 aggregate histogram chuẩn.
10. **Units đúng:** Percent 0–1 hay 0–100; seconds hay milliseconds.
11. **Multi-value/All:** Test regex interpolation và scope.
12. **Time range:** Test live và historical incident cases.
13. **No data:** Phân biệt 0, null, missing label và lỗi query.
14. **Logs/traces:** Link và derived field/trace ID đúng; xét retention/sampling.
15. **Security:** Không vượt tenant/data source permissions hay tiết lộ secrets/PII.
16. **Performance:** Query cost và refresh tải có thể chấp nhận.
17. **Alerting:** Đã đối chiếu alert rule độc lập nếu panel phục vụ trực ca.
18. **Candidate an toàn:** Nếu breaking change, đã tạo UID khác và test trước.
19. **Rollback thật:** Có bản định nghĩa Library panel cũ, không chỉ dashboard history.
20. **Rollout có kiểm soát:** Update in place, Replace hay Unlink đều có lý do.
21. **Post-deploy:** Reload và thử mọi critical dashboards, không chỉ dashboard nguồn.
22. **Handover:** Ghi kết quả, bằng chứng, ownership và hạn chế còn tồn tại.

**Ghi nhớ:** Library panel giúp nhiều dashboard dùng cùng một định nghĩa, nên mọi lần sửa đều là **thay đổi cho tất cả consumers đang liên kết**, không phải chỉnh sửa cục bộ ở một trang. Muốn đánh giá tác động, hãy bắt đầu bằng usage list, kiểm tra hợp đồng variables/datasources/fields/units, phân tích mức quan trọng của từng dashboard và chọn chiến lược phát hành có thể rollback. Khi chỉ một dashboard cần ngoại lệ, cân nhắc Replace hoặc Unlink thay vì thay đổi global ngoài ý muốn. **Đã Save thành công không đồng nghĩa mọi dashboard phụ thuộc đã an toàn.**

### Tài liệu tham khảo chính thức

- [Grafana — Manage library panels: create, add, view usages, unlink, replace and delete](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/manage-library-panels/).
- [Grafana — Dashboard version history and restore](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/manage-version-history/).
- [Grafana — Panel overview, Inspector and panel menu](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-overview/).
- [Grafana — Folder access control and library panel permissions](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/folder-access-control/).
- [Grafana — Role-based access control action scopes](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/access-control/custom-role-actions-scopes/).
- [Grafana — Create dashboards and use library panels](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard/).
- [Grafana — Data links and field variables](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/).
- [Grafana — Variable interpolation and formatting](https://grafana.com/docs/grafana/latest/dashboards/variables/variable-syntax/).
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/).
- [Grafana — Loki log queries](https://grafana.com/docs/loki/latest/query/log_queries/).
- [Grafana — Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/).
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/).
