# Xác định ranh giới giữa trực quan hóa với thiết kế hệ thống cảnh báo

## Mục tiêu bài học

Một dashboard Grafana hiển thị tỷ lệ HTTP 5xx của `checkout-api` là **8%**. Panel Time series tô đường màu đỏ vì đã vượt threshold 5%. Người trực ca nhìn thấy màu đỏ và cho rằng hệ thống sẽ tự gửi cảnh báo cho đội on-call. Nhưng không có ai nhận thông báo: dashboard chỉ đang **trực quan hóa một giá trị**, chưa có alert rule đánh giá định kỳ, chưa có notification policy và contact point phù hợp.

Ngược lại, một rule cảnh báo có thể đang ở trạng thái **Firing** trong khi dashboard trông xanh. Lý do có thể là rule dùng cửa sổ 5 phút còn panel đang hiển thị trung bình 1 giờ; dashboard chọn một service khác; panel áp transformations chỉ để hiển thị; hoặc rule có logic No Data, pending period và điều kiện nhiều chiều không thể suy ra từ màu panel.

Đây là một ranh giới kiến trúc quan trọng trong observability:

- **Trực quan hóa** giúp con người *nhìn, so sánh, khám phá và lý giải* tín hiệu trong ngữ cảnh.
- **Thiết kế cảnh báo** xác định *khi nào hệ thống tự đánh giá một điều kiện*, đối tượng nào được coi là bị ảnh hưởng, khi nào trạng thái thay đổi và thông báo nào cần tới ai.
- **Vận hành ứng cứu** quyết định *ai chịu trách nhiệm, phải làm gì, có thể giảm nhiễu thế nào và khi nào đóng sự cố*.

Bài thuộc chương **Chú thích và cảnh báo**, module `OBSERVABILITY_VISUALIZATION_GRAFANA`. Mục tiêu của module là thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ Prometheus, Loki, Tempo hoặc nguồn tương thích; người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Sau bài học, bạn có thể:

1. Phân biệt **panel, thresholds, value mappings, annotations, Explore, alert rule, notification policy và contact point**.
2. Giải thích vì sao một panel đổi màu hoặc một annotation xuất hiện **không tự tạo cảnh báo**.
3. Mô tả chuỗi **thu thập dữ liệu → đánh giá rule → trạng thái alert → định tuyến thông báo → runbook/ứng cứu**.
4. Chuyển nhu cầu “tôi muốn nhìn thấy khi lỗi tăng” thành một đặc tả alert có **điều kiện, thời gian, labels, No Data policy và chủ sở hữu**.
5. Phân biệt **Grafana-managed alerts** với **data source-managed alerts**, không giả định mọi panel query/transform đều chạy nguyên vẹn trong evaluator.
6. Hiểu **evaluation interval, pending period, keep firing for**, state transitions, lỗi nguồn, stale data và thiếu series.
7. Giảm báo động giả bằng **mẫu số, ngưỡng lưu lượng, cửa sổ thời gian, grouping, mute timings, silences và lựa chọn mức độ nghiêm trọng**.
8. Thiết kế liên kết giữa **alert → dashboard → Loki logs → Tempo trace → runbook** mà không nhầm tương quan với nguyên nhân.
9. Kiểm thử sự khác nhau giữa kết quả dashboard và rule, gồm variables, time range, timezone, unit, sampling và quyền.
10. Quản trị alerting qua provisioning/version control, phân quyền và quy trình thay đổi an toàn.

> **Nguyên tắc:** Một biểu đồ có thể hỗ trợ quyết định của con người nhưng không nên được coi là **một hệ thống cảnh báo tự động** nếu chưa có quy tắc đánh giá và đường chuyển giao trách nhiệm vận hành được kiểm thử.

---

## 1. Ba lớp của một hệ thống quan sát được

### 1.1. Lớp dữ liệu và truy vấn

Prometheus lưu hoặc cung cấp metrics, Loki lưu logs, Tempo lưu traces và các nguồn khác có thể bổ sung sự kiện, inventory, dữ liệu SQL. Grafana gửi các truy vấn đến những nguồn phù hợp và biểu diễn kết quả.

Ví dụ:

- HTTP 5xx counter trong Prometheus.
- Log `"payment timeout"` trong Loki.
- Trace một request chậm trong Tempo.
- Sự kiện deploy trong PostgreSQL.
- Service inventory trong một hệ thống quản lý cấu hình.

Các hệ thống này không tự giống nhau về **độ hạt, đơn vị, độ trễ ingest, retention, sampling và phạm vi labels**.

### 1.2. Lớp trực quan hóa và điều tra

Grafana dashboards, panels và Explore giúp trả lời:

- Giá trị hiện tại là bao nhiêu?
- Nó thay đổi từ khi nào?
- Services/regions/routes nào chịu ảnh hưởng?
- Lỗi có trùng thời điểm deployment hoặc maintenance không?
- Log/trace nào liên quan?
- Có khoảng thời gian không có dữ liệu hay dữ liệu đã cũ không?

Những hành động này thường đòi hỏi **người xem chủ động** mở dashboard hoặc nhận đường dẫn đến panel.

### 1.3. Lớp tự động đánh giá và ứng cứu

Hệ thống cảnh báo cần trả lời:

- Khi không có ai mở dashboard, ai sẽ phát hiện điều kiện?
- Chu kỳ đánh giá là bao lâu?
- Một trường hợp vượt ngưỡng thoáng qua có làm Firing không?
- Mất nguồn dữ liệu được xử lý như thế nào?
- Cảnh báo được định danh theo service hay theo từng pod?
- Ai nhận thông báo và bằng kênh nào?
- Có runbook/owner/escalation không?
- Lặp lại thông báo theo chính sách nào?
- Khi số liệu phục hồi, trạng thái và thông báo thay đổi thế nào?

### 1.4. Sơ đồ ranh giới

```mermaid
flowchart TD
  A["Prometheus / Loki / Tempo<br/>SQL / nguồn tương thích"] --> B["Dữ liệu và truy vấn"]

  B --> C["LỚP 1: Trực quan hóa<br/>Dashboard, Panel, Explore"]
  C --> D["Người trực ca điều tra<br/>trends, annotations, correlations"]

  B --> E["LỚP 2: Đánh giá alert rule<br/>scheduler, query, reduce/math/threshold"]
  E --> F["Alert instances + state<br/>Normal / Pending / Firing / Recovering<br/>No Data / Error theo cấu hình"]
  F --> G["LỚP 3: Notification routing<br/>policy, grouping, contact points"]
  G --> H["On-call / Incident response<br/>runbook, escalation, acknowledgement"]
  H --> D

  E -. "Dashboard link để điều tra" .-> C
  F -. "Alert history/annotation khi hỗ trợ" .-> C
```

**Cùng đọc dữ liệu không có nghĩa cùng thực thi một pipeline.** Một panel có thể tự áp client-side transformations và định dạng hiển thị. Một Grafana-managed alert rule thường được đánh giá ở phía dịch vụ alerting theo cấu hình query và expressions riêng; nó không tự tái chạy tùy ý tất cả transformations, overrides và thao tác giao diện trên panel.

---

## 2. Bảng phân biệt những thành phần dễ nhầm

| Thành phần | Tác dụng chính | Có tự đánh giá định kỳ khi không ai xem? | Có tự gửi thông báo? |
| --- | --- | --- | --- |
| **Time series / Stat / Table panel** | Hiển thị dữ liệu | Panel query phục vụ render/refresh; không phải alert rule | **Không** |
| **Threshold trong panel** | Đổi màu/biểu diễn theo ngưỡng | Không phải evaluator cảnh báo độc lập | **Không** |
| **Value mapping** | Đổi cách biểu diễn 0/1/2 thành Healthy/Warning/Critical | Không | **Không** |
| **Transformation** | Ghép, lọc, tính, đổi kiểu để hiển thị | Không mặc định trong alert evaluator | **Không** |
| **Dashboard annotation** | Đánh dấu mốc/vùng thời gian | Có thể được truy vấn/hiện trên dashboard | **Không tự gửi** |
| **Explore** | Truy vấn điều tra tương tác | Không phải scheduler của cảnh báo | **Không** |
| **Alert rule** | Đánh giá điều kiện theo lịch và state | **Có**, nếu rule được kích hoạt và evaluator hoạt động | Không nhất thiết; cần routing/contact point |
| **Notification policy** | Quy định đường chuyển thông báo, grouping, timing | Phân loại các alert đã được đánh giá | Có nếu có đường tới contact point hợp lệ |
| **Contact point** | Endpoint/kênh nhận | Không thay evaluator | Nhận thông báo được policy gửi |
| **Runbook / on-call process** | Cách con người xử lý và phối hợp | Có thể được kích hoạt bởi alert, không tự là rule | Không tự khi chưa có tích hợp |

Một panel màu đỏ, annotation "Deploy" và một alert `Firing` **có thể xuất hiện cùng lúc**, nhưng mỗi thứ phát sinh từ một cơ chế khác nhau.

---

## 3. Ví dụ xuyên suốt: tỷ lệ HTTP 5xx của checkout-api

### 3.1. Câu hỏi cho dashboard

Người dùng dashboard muốn biết:

> "Trong 24 giờ qua, tỷ lệ HTTP 5xx của checkout-api đã biến động như thế nào, khi nào tăng, những regions nào liên quan và có trùng deployment không?"

Đây là **nhiệm vụ trực quan hóa/phân tích**.

Một panel hợp lý có thể có:

- Time series `error_ratio` với Unit **Percent (0.0–1.0)**.
- Threshold màu vàng tại raw `0.02` và đỏ tại raw `0.05`.
- Legend phân theo service/region.
- Deployment annotations.
- Data link sang Loki logs/Tempo traces.
- Time range tùy chọn và dashboard variables.

### 3.2. Câu hỏi cho alert

Nhóm on-call cần một yêu cầu khác:

> "Nếu tỷ lệ HTTP 5xx của một service production vượt 5% trong đủ thời gian, với lưu lượng tối thiểu đã xác định và dữ liệu đáng tin, hãy tạo alert cho đúng service, chuyển tới đội sở hữu và cung cấp đường điều tra."

Đây là **một đặc tả cảnh báo**. Nó cần giải quyết thêm:

- Ngưỡng là **fraction 0.05**, không phải chuỗi "5%".
- Cửa sổ tính ratio là gì? 5 phút, 10 phút, hay các cửa sổ SLO?
- Chu kỳ đánh giá là bao lâu?
- Điều kiện phải duy trì trong bao lâu trước Firing?
- Có ngưỡng lưu lượng để tránh 1 lỗi/1 request = 100% không?
- Scope `environment=prod`, `service`, `region` là gì?
- Thiếu numerator/denominator được xử lý ra sao?
- Đội nhận thông báo là ai?
- Nếu alert ngừng Firing, thông báo recovery có được gửi không?
- Ai bảo trì rule và chịu trách nhiệm chất lượng tín hiệu?

### 3.3. Một biểu đồ đỏ không trả lời các câu hỏi này

Threshold của panel có thể là `0.05`, nhưng màu đỏ tại một điểm **không nói điều kiện duy trì đủ năm phút**. Màu đỏ có thể xuất hiện khi người xem chọn một khoảng hoặc một phép Reduce khác với evaluation. Và một panel chưa được mở không được coi là một hệ thống phân phối thông báo.

**Kết luận:** Dashboard và alert nên dùng **cùng định nghĩa metric/SLI** khi so sánh, nhưng được thiết kế cho **hai mục tiêu và hai cơ chế thực thi** khác nhau.

---

## 4. Điều gì thuộc về trực quan hóa?

### 4.1. Khám phá dữ liệu và bối cảnh

Dashboard có thể chứa:

- Time series để xem xu hướng theo phút/giờ/ngày.
- Stat cho Last/Mean/Max, nhưng phải xem freshness.
- Table so sánh services, owners và mức lỗi.
- Heatmap/histogram phân bố latency.
- Logs panel/Loki links để xem thông điệp lỗi.
- Tempo drill-down khi có trace ID.
- Annotations cho deploy, rollback hoặc incident.
- Variables chọn environment/service/region.
- Transformations để đổi dạng, ghép bảng, chuẩn hóa type hoặc tính cột phụ.

Chúng giúp con người **hiểu dữ liệu trong ngữ cảnh**; không thay thế việc quyết định ai phải được đánh thức lúc 03:00.

### 4.2. Thresholds trên panel

Một ví dụ threshold:

```text
Error ratio raw:
  Base: 0.00  → xanh
  0.02        → vàng
  0.05        → đỏ

Display Unit: Percent (0.0–1.0)
Value 0.038 → "3.8%", vàng
Value 0.080 → "8.0%", đỏ
```

Việc đặt **Unit** và **Decimals** làm thay đổi cách hiển thị, không tự tạo rule hoặc notification.

Một người tạo dashboard có thể đổi threshold đỏ từ 5% thành 10% mà không đổi alert rule. Ngược lại, on-call có thể sửa alert rule mà panel vẫn dùng màu cũ. Cần kiểm tra **configuration drift**.

### 4.3. Value mappings

Một field `health_code` có thể mapping:

```text
0 → Healthy
1 → Degraded
2 → Critical
```

Những chữ này **không mặc nhiên là trạng thái alerting**. Một Stat hiển thị Critical từ code 2 không tương đương một alert instance `Firing` có receiver và notification history.

### 4.4. Annotations

Một marker "Deploy checkout-api v2.14" tại 14:01 giúp điều tra nguyên nhân nghi ngờ. Nó không tự khởi chạy alert rule hoặc mở incident. Alert state history có thể được hiển thị dưới dạng annotations **nếu được tích hợp**, nhưng một annotation vẫn là **biểu diễn sự kiện**, không thay cơ chế điều phối thông báo.

### 4.5. Dashboard variables chỉ phục vụ ngữ cảnh tương tác

Biến `$service` cho phép người xem chuyển từ checkout-api sang payment-api. Đây là tiện ích quan trọng cho visualization. **Không được giả định** một Grafana-managed alert rule tự đọc lựa chọn `$service`/`$environment` của từng người mở dashboard.

Một rule phải có selectors/expressions và nhãn cảnh báo độc lập, hoặc cơ chế tham số hóa được alert evaluator hỗ trợ rõ ràng.

---

## 5. Điều gì thuộc về thiết kế hệ thống cảnh báo?

Một **alert rule** cần ít nhất những quyết định sau.

| Quyết định | Câu hỏi cần trả lời |
| --- | --- |
| **Đối tượng giám sát** | Service, region, endpoint, cluster, database nào? |
| **Tín hiệu** | 5xx ratio, latency, availability, queue depth, backlog, error budget burn? |
| **Query** | Định nghĩa biểu thức có tái lập và kiểm chứng được? |
| **Điều kiện** | Ngưỡng/tổ hợp điều kiện nào là bất thường đáng hành động? |
| **Evaluation interval** | Đánh giá mỗi bao lâu? |
| **Pending period** | Điều kiện cần duy trì bao lâu trước khi Firing? |
| **Recovery / keep firing** | Khi tín hiệu phục hồi, giảm flapping thế nào? |
| **No Data / Error** | Thiếu dữ liệu hoặc truy vấn lỗi được coi là gì? |
| **Labels** | Alert instances được định danh/routing theo service, team, severity ra sao? |
| **Annotations của rule** | Summary, description, runbook URL, dashboard link? |
| **Notification policy** | Định tuyến theo team/severity/tenant, grouping ra sao? |
| **Contact point** | Gửi tới ai, bằng kênh nào, đã kiểm thử chưa? |
| **On-call ownership** | Ai tiếp nhận, ack, escalates và xử lý? |
| **Test/rollback** | Kiểm thử trong staging, chống báo động giả và thay đổi cấu hình ra sao? |

Đối với một alert không có người sở hữu, không có đường nhận thông báo hoặc không có hành động ứng cứu, điều kiện toán học có thể đúng nhưng **hệ thống cảnh báo chưa hoàn chỉnh về vận hành**.

---

## 6. Chuỗi đánh giá và thông báo độc lập với panel

### 6.1. Mô hình trạng thái khái niệm

```mermaid
flowchart LR
  A["Alert rule enabled<br/>evaluation scheduler"] --> B["Query / expression"]
  B --> C{"Kết quả hợp lệ?"}
  C -- "Có" --> D{"Điều kiện vượt?"}
  C -- "Không có dữ liệu / query lỗi" --> E["No Data / Error policy<br/>theo cấu hình"]
  D -- "Không" --> F["Normal / phục hồi"]
  D -- "Có" --> G["Pending<br/>nếu có thời gian chờ"]
  G --> H["Firing khi đủ điều kiện"]
  H --> I["Notification policy<br/>matching + grouping"]
  I --> J["Contact points<br/>on-call / chat / paging"]
  J --> K["Triage + runbook<br/>dashboard / logs / traces"]
  H --> L["Recovering / keep firing<br/>nếu cấu hình"]
  L --> F
```

Tên trạng thái và cách hiển thị cụ thể có thể khác theo Grafana version và loại rule. Điểm cần hiểu: **bộ đánh giá rule và đường gửi thông báo không phải hành vi của panel threshold**.

### 6.2. Rule đánh giá không cần người mở dashboard

Một Grafana-managed rule được đánh giá ở backend của hệ thống cảnh báo, theo lịch và cấu hình. Một data source-managed rule được đánh giá bởi hệ thống nguồn hỗ trợ (chẳng hạn Prometheus/Mimir/Loki ruler trong những mô hình triển khai phù hợp).

Trái lại, dashboard thường dùng time picker, refresh, variables và tương tác của người xem. **Không mở dashboard không phải lý do alert rule ngừng đánh giá**, nếu evaluator và dependencies khỏe mạnh.

### 6.3. Rule Firing chưa chắc có người nhận thông báo

Từ `Firing` đến thông báo còn phụ thuộc:

- Notification policy có match labels không?
- Grouping và group wait có trì hoãn thông báo không?
- Contact point có được cấu hình/hoạt động đúng không?
- Có mute timing hoặc silence đang áp dụng không?
- Quyền/kết nối tới email/chat/pager có bị lỗi không?
- Rule/alert instance có bị tắt hay quản trị qua kênh khác không?

Không phải mọi trạng thái Firing đều đồng nghĩa một notification đã thành công đến tay người trực.

### 6.4. Ngược lại, im lặng thông báo không đồng nghĩa rule Normal

Một alert có thể vẫn Firing nhưng bị **silenced/muted** theo lịch bảo trì hoặc chính sách chống nhiễu. Một operator cần kiểm tra **rule state**, **notification history** và **silence/mute state** riêng.

---

## 7. Grafana-managed alerts và data source-managed alerts

Hai hình thức có thể cùng tồn tại trong một hệ sinh thái, nhưng **không được nhầm nơi thực thi**.

### 7.1. Grafana-managed alert rule

Đặc trưng khái niệm:

- Rule/query/expressions được Grafana Alerting quản lý.
- Scheduler/evaluator chạy trong hệ thống Grafana alerting.
- Có thể dùng dữ liệu từ các data sources **được hỗ trợ cho server-side alerting**.
- Kết quả điều kiện tạo các alert instances; labels/annotations hỗ trợ thông báo.
- Notification routing dùng cơ chế tương ứng của Grafana Alerting/Alertmanager được cấu hình.

Ví dụ: Grafana đánh giá query Prometheus trả error ratio rồi dùng Reduce/Math/Threshold trong alert rule.

**Không mặc định mọi plugin data source dùng được để đánh giá alert**: nó phải hỗ trợ cơ chế query phía backend tương ứng và điều kiện rule engine; khả năng cụ thể phụ thuộc phiên bản.

### 7.2. Data source-managed alert rule

Một số hệ thống nguồn hỗ trợ rule evaluator riêng, ví dụ:

- Prometheus alerting rules.
- Grafana Mimir ruler.
- Loki ruler với những loại expressions/rules mà hệ thống hỗ trợ.

Khi đó:

- Query và rule evaluation có thể được thực thi bởi nguồn.
- Hệ thống quản lý rules, lịch và retention riêng.
- Alertmanager/notification backend tiếp nhận alerts theo tích hợp.
- Grafana có thể cung cấp UI xem/quản lý tùy hỗ trợ và quyền, **không có nghĩa đã chuyển evaluator về Grafana**.

### 7.3. Vì sao phải biết rule nằm ở đâu?

| Câu hỏi | Grafana-managed | Data source-managed |
| --- | --- | --- |
| Ai chạy evaluation? | Grafana alerting backend | Prometheus/Mimir/Loki ruler hoặc nguồn tương ứng |
| Ai chịu tác động khi Grafana evaluator ngừng? | Rules do Grafana quản lý | Phụ thuộc nguồn/ruler, không nhất thiết giống |
| Provisioning rules ở đâu? | Cơ chế Grafana alerting/provisioning/API phù hợp | Rule files, ruler API, GitOps riêng của nguồn |
| Cấu trúc expression | Theo Grafana rule/query expressions | Theo ngôn ngữ/format của nguồn |
| Kiểm tra vận hành | Grafana alert rule state, health, scheduler | Ruler/Prometheus evaluation, alert manager trạng thái |
| Tùy chọn notification | Tùy pipeline Grafana/Alertmanager được cấu hình | Tùy hệ thống nguồn/Alertmanager |

Không có mô hình nào mặc định luôn tốt hơn; lựa chọn dựa trên quy mô, độ tin cậy, tính khả dụng data sources, cơ chế quản trị và đội sở hữu.

### 7.4. Tránh tạo hai nơi cùng một alert mà không chủ đích

Nếu cùng điều kiện `HighErrorRate` được định nghĩa trong Grafana và Prometheus/Mimir với labels/receivers tương đương, có thể tạo **hai alert instances/trùng paging**. Đặt ownership rõ, danh mục rules và quy ước dedup; không mặc định hệ thống thông báo tự hiểu chúng là cùng một sự cố chỉ vì tên giống nhau.

---

## 8. Từ Time series panel đến query phục vụ alert

### 8.1. Query PromQL ví dụ

Tỷ lệ 5xx theo service từ counter:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      status=~"5.."
    }[5m])
)
/
sum by (service) (
  rate(
    http_requests_total{
      environment="prod"
    }[5m])
)
```

Ở đây:

- Numerator: **5xx requests/giây**.
- Denominator: **tất cả requests/giây**.
- Tỷ lệ đầu ra là **fraction 0–1** nếu có dữ liệu hợp lệ và mẫu số thích hợp.
- Labels `service` được giữ ở cả hai phía bằng `sum by(service)`.
- Cửa sổ tính là 5 phút, không phải thời gian “Last 24h” trên dashboard.

### 8.2. Cùng metric nhưng hai cách dùng

**Dashboard:** Chạy Range query để vẽ giá trị ratio qua thời gian, có thể dùng legend, thresholds và data links.

**Alert:** Cần một điều kiện đánh giá cụ thể tại mỗi lần evaluation, trên một hoặc nhiều series. Một cách triển khai Grafana-managed có thể là:

```text
A: Query Prometheus lấy error_ratio theo service
B: Reduce theo logic được rule hỗ trợ nếu A là range series
C: Threshold / Math: B > 0.05
Evaluation interval: 1 minute
Pending period: 5 minutes
```

Đây là **mô hình khái niệm**; không phải cấu hình có thể import. Nếu A đã là instant vector được rule editor hỗ trợ, pipeline có thể khác. Hãy xác nhận kiểu query, thời điểm đánh giá, expressions và state preview trên phiên bản triển khai.

### 8.3. Threshold 5% ở panel khác điều kiện `> 0.05` ở evaluator

Nếu raw ratio = `0.08`:

- Panel Unit Percent (0.0–1.0) → hiển thị **8%**.
- Rule điều kiện numeric `> 0.05` → vượt ngưỡng 5%.
- Nếu vô tình đặt rule threshold `> 5` vì panel hiển thị 5%, alert **không firing** trong miền ratio thông thường 0–1.
- Nếu query thay đổi nhân 100 để trả percent 0–100, rule cần ngưỡng `> 5` hoặc chuẩn hóa lại, không giữ `0.05`.

**Giữ một hợp đồng đơn vị giữa query và rule.** Unit formatter không thay thế phép đổi scale.

### 8.4. Query khác một chi tiết cũng có thể khác kết quả

Dashboard:

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[$__rate_interval])
)
```

Alert:

```promql
sum by (service) (
  rate(http_requests_total{environment="prod"}[5m])
)
```

`$__rate_interval` ở dashboard phụ thuộc query context/resolution và có thể khác 5 phút. Nếu hai bên không cùng window, đừng chờ số liệu trùng từng điểm.

Tương tự:

- Dashboard có `service=~"checkout-api|payment-api"`.
- Rule vô tình `service="checkout-api"`.
- Dashboard vẽ region-level, rule aggregate global service.
- Dashboard panel dùng một time shift/offset.
- Rule xử lý missing series khác panel.

Khi đối chiếu, phải so **PromQL thực tế, labels, time range/step và window**, không chỉ tiêu đề panel.

---

## 9. Pending period: chống báo động vì spike ngắn

### 9.1. Ví dụ

Rule đánh giá mỗi 1 phút, điều kiện ratio `> 0.05` và đặt pending period 5 phút.

Một chuỗi giả định:

| Phút | Error ratio | Vượt 5%? | Nhận định |
| --- | ---: | --- | --- |
| 14:00 | 2% | Không | Normal |
| 14:01 | 7% | Có | Bắt đầu Pending |
| 14:02 | 8% | Có | Tiếp tục Pending |
| 14:03 | 4% | Không | Điều kiện bị gián đoạn |
| 14:04 | 9% | Có | Một đợt Pending mới |
| 14:05 | 10% | Có | Chưa chắc Firing |
| 14:09 | 11% | Có | Có thể đạt yêu cầu nếu liên tục theo evaluator |

Các mốc chính xác phụ thuộc lịch đánh giá, pending logic, trạng thái dữ liệu và version. **Không diễn giải “5 phút” là đúng năm datapoints hoặc một timer phía trình duyệt**.

### 9.2. Không chọn pending quá dài chỉ để hết phiền

- Một sự cố outage nghiêm trọng có thể cần cảnh báo rất nhanh.
- Một chỉ số nhiễu mạnh có thể cần sustained condition.
- Một SLO burn-rate có thể dùng nhiều cửa sổ để giảm nhiễu hơn là chỉ tăng pending vô hạn.

Pending period là **lựa chọn về trade-off giữa độ nhạy và tốc độ thông báo**, không phải thuộc tính của màu panel.

### 9.3. Điều kiện bị mất dữ liệu giữa chừng

Nếu query trả No Data/Error trong lúc Pending, state tiếp theo phụ thuộc policy và evaluator. Không được mặc định pending “chắc chắn vẫn tích lũy” hay “chắc chắn reset”; cần kiểm thử trên phiên bản và cấu hình thực.

---

## 10. Recovery và keep firing for

### 10.1. Tại sao alert flapping?

Một ratio dao động:

```text
4.9% → 5.1% → 4.8% → 5.2% → 4.7%
```

Nếu rule đơn giản so `> 5%` không có cơ chế ổn định, alert có thể đổi Firing/Normal liên tục. Notification policy có thể nhóm và hạn chế tần suất nhưng **không tự sửa semantics điều kiện**.

### 10.2. Keep firing for

Trong các phiên bản Grafana Alerting hỗ trợ, **keep firing for** có thể giữ alert ở trạng thái firing/recovering trong một khoảng thời gian sau khi điều kiện ngừng thỏa để tránh flapping.

Điểm cần hiểu:

- Nó khác **pending period** (đợi trước khi firing).
- Nó khác **mute timing** (kiểm soát thông báo).
- Nó không thay bằng thao tác ẩn panel.
- Khi recovery hoàn tất, cách gửi resolved notification còn phụ thuộc configuration/routing.

### 10.3. Hysteresis

Một thiết kế có hysteresis có thể dùng ngưỡng kích hoạt 5%, ngưỡng hồi phục 3%, nhưng **không tự giả định Grafana threshold rule cung cấp hai ngưỡng này như một checkbox phổ quát**. Nếu cần logic bất đối xứng, phải triển khai bằng khả năng expressions/state/pipeline tương ứng, được kiểm thử; hoặc dùng cơ chế rule của nguồn hỗ trợ.

### 10.4. Chọn mức độ nghiêm trọng

Không dùng mọi spike 5% làm page P1. Có thể phân tầng:

- **Informational:** dashboard marker hoặc ticket không khẩn.
- **Warning:** điều tra trong giờ làm việc.
- **Critical:** ảnh hưởng người dùng đáng kể, yêu cầu on-call phản ứng.

Severity phải được định nghĩa dựa trên tác động, SLO, lưu lượng và quyền sở hữu; **màu vàng/đỏ của panel không tự tạo notification priority**.

---

## 11. No Data, Error, 0 và dữ liệu cũ là các trạng thái khác nhau

### 11.1. Một bảng tình huống

| Kết quả query/evaluation | Ý nghĩa có thể | Không được suy diễn |
| --- | --- | --- |
| Numeric `0` | Giá trị 0 được quan sát hoặc tính | Không tự bằng “không có telemetry” |
| Numeric `0.08` | Ratio fraction 8% nếu định nghĩa đúng | Không biết đã kéo dài bao lâu chỉ từ một điểm |
| No Data / empty series | Không có giá trị để đánh giá trong phạm vi | Không tự bằng 0%, không tự bằng Healthy |
| Query Error / timeout / 403 | Không thực hiện được đánh giá hợp lệ | Không tự là không có sự cố |
| Giá trị Last cách 40 phút | Có dữ liệu lịch sử nhưng có thể stale | Không đại diện chắc cho hiện tại |
| `NaN` / ±Inf | Giá trị số đặc biệt/không hữu hạn | Không tự là số đo hợp lệ để route notification |
| Một service mất khỏi tập labels | Series không xuất hiện | Không tự có alert instance mới cho service đó |

### 11.2. No Data policy

Một Grafana-managed rule thường có các lựa chọn xử lý khi query không trả dữ liệu hoặc không thể đánh giá, tùy phiên bản. Những lựa chọn này có thể dẫn tới trạng thái riêng hoặc chuyển sang một trạng thái được chỉ định.

Không nên nói:

> “Nếu dữ liệu mất, alert của tôi chắc sẽ báo Critical.”

Điều này chỉ đúng khi có **rule/policy/telemetry health** tương ứng và đã được kiểm chứng.

### 11.3. Query execution Error

Khi Prometheus không truy cập được, query của rule có thể lỗi. Cần xem xét có nên tạo notification **data source unavailable** riêng và độ ưu tiên nào, thay vì biểu diễn tình trạng mất truy vấn thành “HTTP 5xx tăng”.

**Một alert về query failure khác với alert về ứng dụng.** Các annotation/labels/thông báo phải diễn đạt đúng loại sự cố.

### 11.4. Thiếu một service khác với tất cả query No Data

Giả sử rule trả 100 series, service `checkout-api` bỗng không còn series. Toàn rule **vẫn có dữ liệu** cho 99 service khác. Một policy No Data áp ở mức toàn query không nhất thiết phát hiện **sự biến mất của một instance riêng**.

Cần thiết kế **target/service inventory, scrape health, absent series detection hoặc telemetry completeness** nếu muốn báo dịch vụ mất quan sát. Hành vi xử lý missing alert instances còn phụ thuộc Grafana version và thời gian giữ instance.

### 11.5. Instrumentation của error counter

Một exporter có thể chỉ sinh series `http_requests_total{status="500"}` sau lần lỗi đầu tiên. Khi không có lỗi, numerator có thể **không có series** thay vì numeric 0. Phép chia PromQL có thể không trả ratio cho service.

Nếu mục tiêu alert là phát hiện lỗi tăng, cần biết instrumentation contract. Nếu mục tiêu bảng completeness, không được coi mọi missing numerator là 0 mà không có bằng chứng traffic/health.

### 11.6. Rule giám sát chính hệ thống quan sát

Nên phân biệt ít nhất:

- **Application health:** tỷ lệ lỗi, latency, availability.
- **Telemetry health:** scrape up, collector dropped spans/logs, query backend health, data freshness.
- **Alert pipeline health:** rule evaluator chạy, notifications được route và chuyển tới receivers.

Một dashboard thể hiện đủ ba lớp giúp phân tích vì sao hệ thống không page dù user-impact đang tăng.

---

## 12. Low traffic: tỷ lệ lỗi cao chưa chắc cần đánh thức on-call

### 12.1. Ví dụ 1 request, 1 lỗi

Trong cửa sổ 5 phút:

```text
Total requests = 1
5xx requests   = 1
Error ratio    = 100%
```

Ratio rất cao nhưng mẫu quá nhỏ. Một alert 5xx >5% tức thời có thể báo vì một request thất bại.

### 12.2. Ví dụ 2.000 requests, 160 lỗi

```text
Total requests = 2000
5xx requests   = 160
Error ratio    = 8%
```

Số lượng người dùng bị ảnh hưởng đáng kể hơn nhiều. Có thể đáng page, tùy mức tác động, service tier và SLO.

### 12.3. Điều kiện lưu lượng tối thiểu

Một rule có thể yêu cầu:

- Error ratio >5%.
- Traffic > một mức xác định.
- Điều kiện duy trì đủ thời gian.
- Telemetry đáng tin.

Ví dụ PromQL minh họa **lấy các service có ratio vượt 5% và traffic rate trên 1 request/giây**:

```promql
(
  sum by (service) (
    rate(http_requests_total{
      environment="prod",
      status=~"5.."
    }[5m])
  )
  /
  sum by (service) (
    rate(http_requests_total{
      environment="prod"
    }[5m])
  )
) > 0.05
and on (service)
sum by (service) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
) > 1
```

**Giới hạn:**

- Đây là ví dụ của **PromQL vector matching**, không phải một rule definition hoàn chỉnh.
- So sánh không dùng `bool` giữ các series thỏa điều kiện; giá trị còn lại không nhất thiết là Boolean 1.
- Khi numerator không có series do instrumentation, biểu thức có thể không trả service.
- Một service không có traffic không nhất thiết nên được coi Healthy; nếu traffic kỳ vọng, cần alert riêng.
- Ngưỡng `1 req/s` và `5%` chỉ minh họa; ngưỡng thật phải được lựa chọn theo tác động và SLO.
- Nếu có thêm region/route labels, cần aggregate cùng grain và matching đúng.

### 12.4. Đừng chỉ tăng threshold để giảm nhiễu

Tăng ngưỡng 5% lên 20% có thể che lỗi nghiêm trọng. Thường cần xét **volume, window, pending, segmentation, missing data và notification grouping** trước khi đổi ý nghĩa tiêu chuẩn user impact.

---

## 13. Đa chiều và labels: một rule có thể tạo nhiều alert instances

### 13.1. Một biểu thức theo service

Query:

```promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    status=~"5.."
  }[5m])
)
/
sum by (service) (
  rate(http_requests_total{
    environment="prod"
  }[5m])
)
```

Có thể trả:

| service | Error ratio |
| --- | ---: |
| checkout-api | 0.08 |
| payment-api | 0.01 |
| catalog-api | 0.07 |

Một rule đa chiều có thể tạo **một alert instance cho từng label set**, nếu evaluator được cấu hình hỗ trợ. Điều kiện >5% sẽ nhắm tới checkout và catalog, không phải payment.

### 13.2. Label set là identity của alert instance

Các labels có thể gồm:

```text
alertname = HighHttp5xxRatio
service   = checkout-api
environment = prod
severity  = critical
team      = checkout
```

Những labels ổn định phục vụ:

- Định danh alert instance.
- Grouping.
- Routing.
- Deduplication.
- Silence/mute selectors.
- Hiển thị ngữ cảnh trong thông báo.

### 13.3. Cẩn trọng với cardinality cao

Không nên tùy tiện thêm:

- `request_id`.
- `trace_id`.
- `user_id`.
- URL path động chứa order ID.
- Timestamp duy nhất mỗi evaluation.

Một label biến đổi mỗi request có thể tạo **rất nhiều alert instances**, gây áp lực lên evaluator và notification backend.

Các giá trị biến động như số lỗi hiện tại, thời điểm, mẫu log, link truy vết thường phù hợp hơn trong **annotations/description** hoặc runbook context, không phải identity labels.

### 13.4. Giữ label không cần thiết cũng có thể làm nhiễu

Nếu rule tạo một alert trên mỗi `(service,pod,status)`, một đợt lỗi chung có thể tạo hàng chục notifications. Cần xác định đơn vị hành động:

- Page theo service?
- Page theo region?
- Ticket theo pod?
- Incident theo dependency?

Aggregation `sum by(service)` có thể phù hợp cho service-level paging; dashboards vẫn cho phép drill-down theo pod/status.

### 13.5. Mất service label vì aggregation

```promql
sum(rate(http_requests_total{environment="prod",status=~"5.."}[5m]))
```

Biểu thức này bỏ chiều service. Nếu rule tạo một alert chung nhưng receiver cần route theo `team/service`, không thể khôi phục service chính xác chỉ từ một tổng.

Đừng dùng `team=checkout` hardcode cho toàn bộ aggregation nhiều services.

---

## 14. Notification policies khác nội dung alert rule

### 14.1. Rule trả lời “khi nào bất thường?”

Ví dụ:

```text
name: HighHttp5xxRatio
query: tỷ lệ 5xx theo service
condition: ratio > 0.05
pending: 5 phút
labels: environment,service,severity,team
```

### 14.2. Policy trả lời “gửi tới đâu?”

Ví dụ khái niệm:

```text
if severity=critical and team=checkout
    route → checkout-oncall
if severity=critical and team=payments
    route → payments-oncall
otherwise
    route → default-monitoring
```

Đây là **logic minh họa**, không phải cú pháp import Grafana notification policy. Cấu trúc policy tree, matchers, contact points và thứ tự matching phải được kiểm tra ở phiên bản đang dùng.

### 14.3. Contact points

Contact point là nơi/kênh gửi:

- Email.
- Chat/on-call integration.
- Pager/incident platform.
- Webhook theo chính sách.
- Các provider được Grafana hỗ trợ ở môi trường hiện tại.

Một rule có thể Firing mà không gửi đúng người nếu policy không match hoặc contact point thiếu/không hoạt động. Cần gửi **test notification** được phép trong môi trường staging hoặc theo quy trình vận hành của tổ chức.

### 14.4. Grouping

Grouping có thể gom nhiều alert instances thành một notification để giảm nhiễu.

Ví dụ 50 pods checkout cùng lỗi có thể được gom theo service/team. Nhưng nếu gom quá rộng, một notification có thể gộp nhiều services hoặc severities khác nhau, khiến operator khó xác định ưu tiên.

Chọn grouping dựa trên **đơn vị xử lý sự cố**, không phải chỉ để giảm số messages.

### 14.5. Group wait, group interval, repeat interval

Các khái niệm timing của notification pipeline có thể bao gồm:

- **Group wait:** đợi gom các alerts mới trước khi gửi lần đầu.
- **Group interval:** khoảng kiểm soát cập nhật trong một nhóm.
- **Repeat interval:** khoảng gửi nhắc lại cho alerts vẫn còn firing theo chính sách.

Chi tiết có thể phụ thuộc notification system/Alertmanager integration. Chúng khác với **evaluation interval** và **pending period** của rule. Đừng dùng repeat interval để giải thích rule đã hay chưa vượt ngưỡng.

---

## 15. Silences, mute timings và pause không tương đương

### 15.1. Silence

Một silence theo matchers và khoảng thời gian có thể ngăn notifications cho alerts phù hợp, thường phục vụ bảo trì hoặc sự cố đã biết đang xử lý. Nó **không biến lỗi thành khỏe**.

### 15.2. Mute timing

Một policy có thể áp mute timing theo lịch (ví dụ ngoài giờ đối với warning). Rule vẫn có thể tiếp tục đánh giá, nhưng notification bị hạn chế theo policy.

### 15.3. Tạm dừng đánh giá rule

Pause/disable rule — nếu được thực hiện — có tác động khác: evaluator có thể **không tiếp tục cập nhật trạng thái như thường lệ** cho rule đó. Không dùng pause như cách chung để giảm tiếng ồn nếu muốn tiếp tục theo dõi điều kiện trong lúc bảo trì.

### 15.4. Ẩn panel hoặc annotations

Ẩn panel, tắt annotation query hoặc đổi màu threshold **không làm câm alert rule độc lập**. Người vận hành phải đi tới đúng hệ thống alerting/routing để thực hiện silence/mute/pause có kiểm soát.

### 15.5. Cần ghi nhận ai, vì sao và đến khi nào

Một hệ thống cảnh báo vận hành tốt cần:

- Lý do silence/mute.
- Chủ sở hữu.
- Thời gian bắt đầu/kết thúc.
- Phạm vi labels được match.
- Ticket/change ID nếu phù hợp.
- Xác minh notifications phục hồi sau maintenance.

Một silence quá rộng hoặc không hết hạn có thể che sự cố sau này.

---

## 16. Chỉ số SLI/SLO và cách thiết kế cảnh báo có ý nghĩa

### 16.1. Threshold trực quan và mục tiêu dịch vụ

Một panel hiển thị p95 latency có thể tô đỏ khi vượt 500 ms. Nhưng điều kiện alert có nên là p95 >500 ms trong một phút không? Phụ thuộc:

- User impact.
- SLO/SLI định nghĩa chính xác.
- Traffic volume.
- Thời gian vi phạm.
- Distribution và histogram availability.
- Khả năng hành động của on-call.

Không phải cứ có một threshold dùng để **gợi chú ý** trên dashboard thì nó đã là ngưỡng **đủ khẩn cấp để page**.

### 16.2. Error budget burn rate

Giả sử SLO availability là **99.9%**, error budget fraction theo mô hình lỗi đã định là:

\[
b = 1-0.999=0.001
\]

Nếu observed error ratio `0.012` (1.2%) trong một cửa sổ:

\[
\text{burn rate}=\frac{0.012}{0.001}=12
\]

Tức là trong mô hình đo đó, tốc độ tiêu thụ error budget cao gấp 12 lần tốc độ cho phép trung bình. Đây là **đại lượng Number** phục vụ logic alert, không phải định dạng phần trăm tùy ý.

### 16.3. Tại sao multi-window hữu ích?

Một chiến lược cảnh báo SLO có thể kiểm tra đồng thời cửa sổ dài và ngắn để tránh:

- Page vì spike vài giây không ảnh hưởng đáng kể.
- Phản ứng quá chậm với lỗi nghiêm trọng đang diễn ra.
- Đánh đồng biến động nhỏ với user-impact lớn.

Các ngưỡng và cửa sổ cần chọn dựa trên SLO, tổ chức và dữ liệu; đừng sao chép một công thức không kiểm tra sample size/metric semantics.

### 16.4. Dashboard là mặt quan sát chiến lược

Dashboard có thể đặt:

- Error ratio theo các cửa sổ.
- Error budget remaining.
- Burn rate.
- Traffic.
- Latency distribution.
- Deploy annotations.
- Links tới logs/traces.

Alert rules tập trung vào **điều kiện đáng hành động**, không tạo notification cho mọi biến động thể hiện trên dashboard.

---

## 17. Metrics, logs và traces không có cùng khả năng alerting

### 17.1. Prometheus metrics

Metrics time series thích hợp với nhiều loại alert về:

- HTTP error ratio.
- Request latency/histogram thresholds.
- Saturation CPU/memory/disk.
- Queue backlog.
- Availability/`up`.
- Error budget burn.
- Scrape freshness/telemetry health.

Ví dụ saturation metric `container_memory_working_set_bytes` phải có resource limits/working set semantics rõ. Cảnh báo "memory high" không nên chỉ lấy một số bytes raw rồi so một ngưỡng dùng chung cho mọi containers.

### 17.2. Loki logs

Loki có thể tạo numeric signal từ log queries. Ví dụ số log lines có `"timeout"` trong 5 phút theo service:

```logql
sum by (service) (
  count_over_time(
    {environment="prod"} |= "timeout" [5m]
  )
)
```

Nếu data source và alerting evaluator hỗ trợ metric query thích hợp, có thể xây rule theo count này.

**Giới hạn quan trọng:**

- Đây là **số log lines khớp**, không nhất thiết là số HTTP requests timeout.
- Một request có thể ghi nhiều dòng.
- Sampling/drop/rate limiting của logs có thể thay population.
- Logs ingestion có thể đến muộn.
- Một lỗi cụ thể cần filter đủ chặt để không match message vô can.

Nếu điều kiện SLI là tỷ lệ lỗi request, nên ưu tiên metric/counter đúng request population khi có.

### 17.3. Tempo traces

Tempo hữu ích để điều tra đường đi của request và các spans chậm. Nhưng một trace được sampling/retained không phải một time series hoàn chỉnh về mọi requests.

Muốn cảnh báo theo tracing, thường cần **span metrics/service-graph metrics hoặc các chỉ số tổng hợp thích hợp** do pipeline cung cấp, rồi đánh giá rule trên nguồn tương ứng. Không mặc định một query tìm kiếm trace trực tiếp trong Explore là đủ điều kiện để alert một cách đáng tin.

### 17.4. SQL và nguồn khác

Một dashboard có thể query SQL để vẽ queue depth hoặc business events. Nhưng không phải mọi SQL datasource/plugin đều có khả năng **server-side alerting**; cần kiểm tra hỗ trợ ở rule editor, quyền, query cost và frequency. Một query chạy được trong panel **không bảo đảm** dùng trực tiếp trong Grafana-managed rule.

### 17.5. Đừng tạo alert vì một phép join hiển thị đẹp

Một Table ghép Prometheus request_rate với SQL inventory và Loki log counts có thể hữu ích để điều tra. Nhưng nếu join chạy qua panel transformations, alert evaluator không tự tái hiện đầy đủ pipeline đó.

Nếu muốn alert dựa trên phép tính giữa nguồn:

1. Xác định có khả năng evaluate query/expression phù hợp ở backend không.
2. Chuẩn hóa cùng labels, units, time windows.
3. Chọn nguồn/tầng tổng hợp tin cậy.
4. Kiểm tra volume, missing, partial failures.
5. Chạy thử riêng rule evaluator.

---

## 18. Một panel không phải bản sao của alert rule

### 18.1. Các sai lệch thường gặp

| Thành phần | Dashboard | Alert rule |
| --- | --- | --- |
| **Time range** | Người xem chọn Last 6h hoặc custom | Evaluation time/window cố định theo rule |
| **Query step** | Được tối ưu theo pixel/max data points | Theo rule evaluator/source |
| **Template variables** | `$service`, `$region`, All/multi | Không mặc nhiên lấy lựa chọn người dùng |
| **Filters** | Có thể ở query hoặc transformations | Phải biểu diễn trong rule queries/expressions |
| **Reduce** | Last, Mean, Max theo panel | Phép Reduce của evaluator được cấu hình riêng |
| **Unit** | Formatter như Percent 0–1 | Điều kiện numeric trên giá trị thật |
| **Thresholds** | Màu sắc | Logic evaluation/conditions |
| **No Data** | Thông điệp panel/render | State/policy cảnh báo cần định nghĩa |
| **Annotations** | Mốc deploy/sự kiện | Rule annotations là metadata cho thông báo |
| **Permissions** | Quyền xem dashboard/data source | Quyền rule/evaluator/data source/service |
| **Refresh** | Theo UI người xem | Evaluation schedule |
| **Data links** | Click để điều tra | Thông báo/runbook/dashboard links cần cấu hình |

### 18.2. Pixel resolution có thể làm người xem hiểu sai

Dashboard Last 30 days có thể downsampled và hiển thị ít điểm hơn dữ liệu gốc. Một spike vài phút có thể bị làm mờ hoặc mất khỏi biểu đồ tùy cách tính/step và zoom. Alert rule đánh giá mỗi phút có thể từng Firing tại thời điểm spike.

Không dùng screenshot một biểu đồ đã downsampled để khẳng định rule đã Firing sai. Hãy xem **query ở cùng evaluation time, raw samples và lịch sử trạng thái**.

### 18.3. Last (not null) và dữ liệu cũ

Stat có thể hiển thị Last (not null) = 0.01 từ 40 phút trước và tô xanh, trong khi alert rule hiện đang No Data/Error hoặc firing vì scrape mất.

Dashboard nên thể hiện freshness và nguồn; không nói "hệ thống khỏe" chỉ vì Stat còn một giá trị cũ.

### 18.4. Transformations không tự được evaluator chạy lại

Một panel có:

```text
Query A: errors/s từ Prometheus
Query B: requests/s từ Prometheus
Transformations:
  Join by field
  Add field from calculation: A/B
  Convert field type / Sort / Filter
Field options:
  Unit = Percent (0.0–1.0)
  Threshold đỏ = 0.05
```

Không thể kết luận một alert rule tạo từ panel sẽ chạy y nguyên **Join by field + Add field from calculation** theo cùng semantics. Cần xây query hoặc **server-side expressions** mà Grafana Alerting hỗ trợ, rồi kiểm tra kết quả alert evaluator.

### 18.5. Có thể liên kết rule với panel nhưng không hợp nhất trách nhiệm

Một số trải nghiệm Grafana cho phép liên kết alert rule với dashboard/panel để điều hướng. Liên kết này hữu ích cho triage, **không có nghĩa cấu hình threshold và query của panel luôn đồng bộ hai chiều với rule**.

Quy trình thay đổi phải review cả dashboard và alert rule nếu metric definition đổi.

---

## 19. Template variables: tiện trong dashboard, rủi ro khi suy ra alert

### 19.1. Dashboard variables

Ví dụ dashboard:

```text
environment = prod
service     = checkout-api
region      = All
```

Người xem đổi `service` tùy ý. Rule không thể phụ thuộc vào việc ai đang mở dashboard và đang chọn gì để quyết định có page.

### 19.2. Rule đa chiều thay cho biến người xem

Thay vì tạo rule `service="$service"` dựa trên dropdown, có thể thiết kế một PromQL query trả mọi service cần alert bằng `sum by(service)` và nhãn tương ứng.

Rule evaluator sinh nhiều alert instances dựa trên labels, sau đó notification policy route theo `team`/`service`.

### 19.3. Chọn scope cố định hoặc quy ước

Nếu mỗi môi trường có chính sách alert khác nhau, có thể quản lý rules riêng theo environment hoặc một query chọn những series prod, staging theo labels và routing rõ.

Không để biến dashboard `environment=All` làm một rule dùng dữ liệu staging khi mục tiêu chỉ page production.

### 19.4. Dynamic labels phải ổn định

Một label `service` là identity ổn định; một giá trị `current_ratio=0.0813` làm label sẽ thay đổi mỗi evaluation và có thể tạo alert instances mới/dedup lỗi. Dữ liệu đo theo thời gian nên ở giá trị/annotations, không ở identity labels.

---

## 20. Từ Firing đến incident: trách nhiệm của con người

### 20.1. Một notification tốt có những gì?

Ví dụ mô tả:

```text
Severity: critical
Service: checkout-api
Environment: prod
Signal: HTTP 5xx error ratio
Observed: 8.1% over 5m
Threshold: >5%
Pending: 5m
Started firing: 14:07 UTC+07
Dashboard: service-details URL
Runbook: high-http-5xx runbook URL
Owner: checkout-oncall
```

**Đây là thông báo minh họa.** Con số/giờ thực phải đến từ rule/evaluator và giá trị dữ liệu hợp lệ; không hardcode thông số động vào static label.

### 20.2. Runbook

Một runbook hữu ích có:

1. Cách xác nhận alert không phải vấn đề telemetry.
2. Query/links để xem 5xx theo service/region/route.
3. Cách so deployment annotations.
4. Cách tìm Loki logs liên quan.
5. Cách mở Tempo trace từ trace ID nếu có.
6. Những dependency thường gây lỗi.
7. Thao tác rollback/mitigation được phép thực hiện.
8. Ai được quyền escalation và liên hệ.
9. Điều kiện đánh giá recovery.
10. Cách ghi lại bằng chứng/incident timeline.

### 20.3. Alert có thể đúng nhưng không actionable

Một alert `CPU > 50%` trên mọi pod khiến on-call nhận hàng trăm notifications mà không rõ tác động. Một biểu đồ CPU đẹp không tự định nghĩa thế nào là **sự cố đáng hành động**.

Hãy hỏi:

- Có tác động người dùng không?
- Có hành động cụ thể nào cần làm sớm?
- Người nhận có đủ thông tin để xử lý không?
- Điều kiện có bị chi phối bởi traffic/scale/deploy bình thường không?
- Có owner chịu trách nhiệm chất lượng alert không?

### 20.4. Acknowledgement không phải resolution

Một người nhận alert và ack có nghĩa là **đang nhận xử lý**, không có nghĩa query ratio đã phục hồi. Hệ thống alerting và incident management có thể có hai trạng thái/lifecycle khác nhau.

---

## 21. Thiết kế quyền, ownership và provisioning

### 21.1. Phân tách quyền

Một người có thể:

- Được xem dashboard nhưng không được sửa alert rules.
- Được xem alert states nhưng không đổi notification policies.
- Quản trị contact points nhưng không được xem mọi tenant data source.
- Có quyền xem Loki logs nhưng không có quyền xem Tempo trace.
- Có quyền sửa panel thresholds nhưng không có quyền thay paging policy.

Không dùng việc một người thấy panel màu xanh/đỏ làm bằng chứng họ có quyền tạo/sửa alert.

### 21.2. Dữ liệu nhạy cảm trong labels/annotations

Labels/notification text có thể lộ:

- Tên service nội bộ.
- Customer/tenant IDs.
- Đường dẫn nội bộ.
- Incident URLs.
- Trace IDs.
- Các mẫu log chứa thông tin cá nhân.

Không nhúng API tokens, secrets hoặc raw log bodies vào alert labels/URL. Notification endpoints và third-party integrations cần theo chính sách bảo mật.

### 21.3. Alert rule as code

Với môi trường dùng IaC/provisioning:

- Quản lý rule definitions, folders, evaluation groups, contact points, policies, mute timings theo cơ chế hỗ trợ.
- Giữ data source UIDs/receiver IDs đúng môi trường.
- Review query expressions và rule labels.
- Kiểm thử policy matchers, grouping và contact point bằng quyền staging được phép.
- Lưu changelog/owner/runbook.
- Không ghi secrets trực tiếp vào Git/dashboard JSON.

### 21.4. Không tự chế schema provisioning

Ví dụ một đặc tả nội bộ:

```yaml
alert_contract:
  id: high-http-5xx-ratio
  owner_team: checkout
  environment: prod
  signal: http_5xx_ratio
  unit: fraction
  query_window: 5m
  condition: value > 0.05
  evaluation_interval: 1m
  pending: 5m
  no_data_policy: investigate_separately
  severity: critical
  notification_route: checkout-oncall
  runbook: internal/service-5xx
```

**Đây là tài liệu thiết kế minh họa, không phải tệp Grafana Alerting provisioning có thể import.** Khi triển khai, dùng schema đúng Grafana version/edition và plugin đã được cài đặt; ưu tiên tạo cấu hình trong UI hoặc template chính thức rồi export/review.

### 21.5. Chuyển môi trường cần kiểm tra ít nhất ba nơi

Khi chuyển staging → production:

1. **Query/data source UID** và labels (environment/team).
2. **Rule evaluator/evaluation group** và trạng thái enabled.
3. **Notification routing/contact points** đúng đội production, không vô tình page từ staging.

Nếu chỉ import dashboard, không mặc định alerting pipeline đã được provision theo.

---

## 22. Kiểm thử alerting khác kiểm thử panel

### 22.1. Kiểm thử panel

Một panel được coi là có dữ liệu hiển thị đúng nếu:

- Query trả data frames hợp lệ.
- Time range/variables/labels đúng.
- Unit/threshold màu đúng.
- Không nhầm No Data với zero.
- Drill-down links đúng.
- Annotations đúng event/time.

### 22.2. Kiểm thử rule

Rule cần kiểm tra:

- Query trong rule evaluation trả giá trị mong đợi.
- Điều kiện threshold đúng scale.
- Pending/recovery đúng thiết kế.
- Nhiều label sets tạo đúng alert instances.
- No Data/Error policies hợp lý.
- Missing service/series được giám sát riêng khi cần.
- Rule có enable và evaluator chạy.
- Lịch sử state transitions có thể kiểm chứng.

### 22.3. Kiểm thử notification

Độc lập với rule, cần kiểm tra:

- Route theo labels đúng team.
- Severity đến đúng kênh.
- Grouping không mất ngữ cảnh.
- Mute/silence chỉ áp đúng phạm vi.
- Contact point có thể gửi.
- Lặp/resolved notifications theo ý định.
- On-call thấy runbook/dashboard links.
- Quyền/tenant ở link đích đúng.

### 22.4. Bảng ca thử

| ID | Đầu vào/tình huống | Kỳ vọng cần xác minh |
| --- | --- | --- |
| T01 | Raw ratio 0.08, threshold rule 0.05 | Rule nhận ra vượt 5% |
| T02 | Panel Unit đổi từ fraction-percent sang percent-number | Không âm thầm đổi condition nếu query không đổi |
| T03 | Ratio spike một lần rồi về bình thường | Pending giảm báo động ngắn theo thiết kế |
| T04 | Ratio vượt ngưỡng đủ thời gian | Rule chuyển Firing |
| T05 | Ratio giảm quanh ngưỡng nhiều lần | Recovery/flapping policy hợp lý |
| T06 | 1 request có 1 lỗi | Có low-traffic policy |
| T07 | Query trả numeric 0 | Không nhầm No Data |
| T08 | Query không trả series | No Data/missing policy rõ |
| T09 | Data source 403/timeout | Phân biệt Error với ứng dụng khỏe |
| T10 | Một service mất series, còn 99 services | Có telemetry completeness check |
| T11 | Rule trả nhiều service labels | Instances và receivers đúng |
| T12 | Lỗi production nhưng staging bình thường | Không trộn environments |
| T13 | Dashboard variable service=All | Rule không lệ thuộc dropdown |
| T14 | Panel dùng Transformations tính ratio | Rule có expression riêng đúng |
| T15 | Panel Last 24h, rule window 5m | Không so hai số khác window |
| T16 | Alert Firing nhưng silence đang bật | Rule vẫn Firing, notification bị chặn theo chính sách |
| T17 | Alert Firing không đến on-call | Kiểm tra routing/contact point, không chỉ query |
| T18 | Alert resolved | Recovery và resolved notification hợp policy |
| T19 | Import dashboard sang prod | Alert rules không bị bỏ quên |
| T20 | Thay data source UID | Rule/receiver liên quan được kiểm thử |
| T21 | Thêm label `request_id` vào rule | Phát hiện nguy cơ cardinality quá cao |
| T22 | Query log count tăng nhưng requests ratio không đổi | Phân biệt log lines với requests |
| T23 | Tempo trace không tìm thấy | Kiểm tra sampling/retention/permissions |
| T24 | Alert evaluator có sự cố | Có monitor cho chính alerting pipeline |

---

## 23. Quy trình thực hành 1 — Từ panel threshold đến alert rule có kiểm chứng

### Bối cảnh

Dashboard đã có Time series `HTTP 5xx ratio`, màu đỏ khi raw `> 0.05`. Mục tiêu là tạo cảnh báo production có thể nhận được bằng quy trình tổ chức.

### Bước 1 — Ghi hợp đồng SLI

```text
Metric: http_requests_total counter
Numerator: status 5xx
Denominator: all HTTP responses theo cùng population
Scope: environment=prod
Dimension: service
Output unit: fraction 0–1
Window: 5m
```

Đừng tiến hành chỉ vì tên panel ghi "Error rate". Tỷ lệ khác số lỗi/giây.

### Bước 2 — Kiểm tra nguồn bằng Explore

Chạy PromQL numerator, denominator và ratio độc lập; kiểm tra labels, volume, counter reset, no-traffic và missing series. Đảm bảo Query/Range context đúng.

### Bước 3 — Xác định điều kiện có hành động

Ví dụ minh họa:

```text
Ratio > 0.05
Traffic > 1 request/s
Bền vững trong 5m
Environment=prod
```

Xác định trường hợp source missing và mức độ nghiêm trọng theo SLO/owner. Không lấy ngưỡng minh họa làm tiêu chuẩn chung của mọi dịch vụ.

### Bước 4 — Tạo rule ở nơi thích hợp

Xác định Grafana-managed hay data source-managed rule. Tạo query/expressions theo hướng dẫn hệ thống đó. Kiểm tra preview condition trên dữ liệu đang có.

### Bước 5 — Cấu hình evaluation lifecycle

Chọn evaluation interval, pending period, recovery/keep firing và policy No Data/Error phù hợp.

### Bước 6 — Đặt labels và annotations

Ví dụ:

```text
Labels:
  environment=prod
  service=<giá trị label từ series phù hợp>
  severity=critical
  team=<owner được gán ổn định>

Annotations:
  summary="HTTP 5xx ratio elevated for checkout-api"
  description="Check traffic, recent deploys and dependencies"
  runbook_url=<internal runbook>
```

Đây là **khái niệm**, không phải định dạng templating cụ thể. Khi cấu hình rule, dùng cú pháp template và data context mà evaluator thực sự hỗ trợ.

### Bước 7 — Routing và contact point

Gắn notification policy cho team/severity, cấu hình contact point đúng môi trường; test bằng kênh được phép.

### Bước 8 — Kiểm tra Firing và delivery

Phân biệt các mốc:

- Rule condition vượt.
- Pending.
- Firing.
- Notification được gửi.
- On-call nhận được.
- Incident được ack/triage.
- Recovery.

Một trong các mốc này đúng không chứng minh tất cả mốc còn lại đúng.

### Bước 9 — Thử No Data và recovery

Kiểm tra tình huống query rỗng, datasource error và trường hợp ratio giảm. Không thử trên production bằng cách cố gây outage nếu không được phép; dùng staging/test inputs hoặc query preview phù hợp.

### Bước 10 — Ghi nhận trách nhiệm và đưa vào version control

Ghi rule owner, query, thresholds, conditions, dashboards/runbook links, contact points và lịch review. Đồng bộ title/description của panel để người xem không suy luận sai.

---

## 24. Quy trình thực hành 2 — So sánh dashboard với alert evaluator

### Dữ liệu giả định

- Dashboard Stat hiển thị `3.8%`.
- Alert rule hiển thị `8.1%`, trạng thái Firing.

### Cách điều tra

1. Chốt cùng **service, environment, region**.
2. Chốt cùng **thời điểm evaluation**.
3. So query expressions và raw values của hai bên.
4. Xem panel time range, step và `$__rate_interval`.
5. Xem dashboard Stat Reduce (Last/Mean/Max) và freshness.
6. Xem alert Reduce/Math/Threshold expressions.
7. So labels/aggregations.
8. So trạng thái No Data/Keep firing/pending.
9. Kiểm tra rule có đang giữ Firing trong recovery period dù giá trị hiện tại giảm không.
10. So notifications và trạng thái rule riêng.

### Ví dụ tìm ra nguyên nhân

- Panel Last 1h lấy **Mean** = 3.8%.
- Rule lấy ratio trên **5m** = 8.1%.
- Cả hai đều có thể đúng số theo **cửa sổ khác nhau**.

Đừng sửa notification policy để “khớp màu panel”; phải làm rõ giá trị đo có cùng ngữ nghĩa chưa.

---

## 25. Quy trình thực hành 3 — Phân biệt No Data và OK

### Tình huống

`payment-api` không trả `http_requests_total` trong 10 phút. Dashboard dùng Last (not null), vẫn hiển thị 0.7% từ 20 phút trước.

### Câu hỏi

1. Có phải error ratio hiện tại thật là 0.7%?
2. Rule ratio có còn series cho payment không?
3. `up` hoặc target discovery nói gì?
4. Rule có report No Data hay chỉ thiếu một instance?
5. Có alert riêng cho scrape/telemetry completeness không?
6. Người dùng có nhầm màu xanh trên Stat với health hiện tại không?

### Cách giải quyết

- Kiểm tra timestamp cuối và scrape.
- Không biến thiếu dữ liệu thành 0% lỗi.
- Điều chỉnh dashboard hiển thị age/freshness/No Data.
- Thiết kế alert telemetry health theo scope.
- Xác minh rule và notification riêng.

---

## 26. Quy trình thực hành 4 — Thông báo bị mute dù rule Firing

### Tình huống

Một rule production đã Firing nhưng không có paging trong 30 phút.

### Quy trình

1. Xem rule state và last evaluation.
2. Xem notification policy matchers.
3. Xem grouping và group wait/interval.
4. Xem mute timings/silences đang có.
5. Xem contact point và delivery attempts/history.
6. Kiểm tra receiver là team production, không phải staging.
7. Xem incident/on-call provider nếu có tích hợp.
8. Thử test notification theo chính sách.
9. Ghi nguyên nhân vào incident review.

**Không kết luận “Grafana không đánh giá alert” chỉ từ việc không nhận tin nhắn.** Có thể evaluator vẫn đang chạy, còn pipeline notification bị chặn.

---

## 27. Quy trình thực hành 5 — Dùng logs và traces để điều tra sau cảnh báo

### Bối cảnh

Rule 5xx của `checkout-api` Firing lúc 14:07 UTC+07.

### Các bước

1. Mở dashboard chi tiết qua link trong alert.
2. Chọn absolute time range trước và sau 14:07.
3. So traffic/5xx/latency theo service/region.
4. Đọc deploy annotations quanh 14:00.
5. Mở Explore Loki trong cùng phạm vi; tìm error logs.
6. Từ một log có `trace_id`, mở Tempo trace tương ứng.
7. Kiểm tra dependency thời gian chờ, retries và trạng thái downstream.
8. Ghi bằng chứng và giả thuyết; không tự coi deploy annotation là root cause.
9. Mitigate theo runbook/quyền được cấp.
10. Xem rule recovery và tác động thực tế trước khi đóng incident.

### Ví dụ LogQL

```logql
{environment="prod",service="checkout-api"}
|= "timeout"
```

Đây là selector/filter minh họa; sản phẩm thực tế cần đúng labels, parsing và chính sách bảo mật.

---

## 28. Case study 1 — Panel đỏ nhưng không ai nhận cảnh báo

### Hiện tượng

Dashboard hiện `8%` và threshold đỏ ở 5%, nhưng không có notification tới checkout-oncall.

### Giả thuyết

- Chưa tạo alert rule.
- Rule disabled/paused.
- Rule query/condition khác panel.
- Rule đang Pending chưa Firing.
- Notification policy không match.
- Mute/silence đang có.
- Contact point lỗi.
- Rule được đánh giá ở hệ thống nguồn khác và không route về nơi mong muốn.

### Điều tra theo lớp

1. **Visualization:** raw value, Unit, threshold.
2. **Rule catalog:** Có rule nào mang đúng SLI/scope không?
3. **Evaluation:** Condition, pending, state, No Data/Error.
4. **Routing:** Labels match notification policy chưa?
5. **Delivery:** Contact point có gửi thành công không?
6. **Operations:** On-call provider có nhận/ack chưa?

### Kết luận mẫu

“Dashboard threshold đang hoạt động đúng cho việc hiển thị, nhưng chưa có alert rule/route tương ứng. Màu đỏ không tự gửi notification.”

---

## 29. Case study 2 — Alert Firing nhưng dashboard vẫn xanh

### Hiện tượng

Alert HighHttp5xxRatio Firing khi dashboard Stat cho checkout-api chỉ hiển thị 1.2%, màu xanh.

### Dữ liệu điều tra

- Rule query dùng ratio 5 phút.
- Dashboard Stat dùng Mean của time series 1 giờ.
- Một spike 10 phút đạt 12%, trong khi trung bình 1 giờ chỉ 1.2%.
- Rule có keep firing for để giảm flapping.

### Kết luận

Cả hai có thể diễn đạt các phép đo/trạng thái khác nhau. Cần:

- Đặt cùng query time/window để kiểm chứng.
- Xem state transitions và keep firing.
- Không đồng bộ bằng cách hạ rule threshold chỉ vì Stat hiện thấp.
- Bổ sung panel 5m ratio để người xem hiểu alert.

---

## 30. Case study 3 — Alert noise vì thiếu điều kiện lưu lượng

### Hiện tượng

Một service ít traffic có `1/1` request lỗi trong cửa sổ 5 phút, tạo 100% ratio, page critical.

### Chẩn đoán

- Numerator/denominator đúng về toán.
- Nhưng quy mô mẫu nhỏ.
- Rule không có traffic floor hoặc pending phù hợp.
- Không có phân tầng severity theo user impact.

### Cải tiến

- Quy định điều kiện lưu lượng/requests đủ lớn.
- Đánh giá window và pending.
- Xem SLO và error budget.
- Không thay 100% thành 0 chỉ để bỏ alert.
- Duy trì quan sát đối với dịch vụ thực sự kỳ vọng traffic nhưng không có requests.

---

## 31. Case study 4 — Một service mất telemetry nhưng bảng cảnh báo vẫn có dữ liệu

### Hiện tượng

Rule đa chiều còn 50 services khác, nhưng `payment-api` không xuất hiện do metrics scrape bị mất. Không có alert ứng dụng từ payment.

### Chẩn đoán

- Query không rỗng toàn cục.
- Payment series bị biến mất khỏi vector.
- No Data ở mức rule không nhất thiết báo missing one instance.
- Dashboard dùng variables lấy services từ metric còn tồn tại nên payment cũng biến mất khỏi dropdown.

### Hướng xử lý

- Dùng expected service inventory/deployment catalog.
- Kiểm tra `up` và target discovery.
- Thiết kế alert telemetry completeness/absent series theo định nghĩa đáng tin.
- Không coi “không có alert payment” là payment khỏe.
- Kiểm tra behavior missing instances của Grafana version đang dùng.

---

## 32. Case study 5 — Gửi nhầm team vì label `team`

### Bối cảnh

Alert `HighHttp5xxRatio` chứa `team=checkout` nhưng query gộp tất cả services. Notification policy route mọi alert instance tới checkout-oncall.

### Vấn đề

Nếu metric tăng ở payment-api, checkout team nhận thông báo dù không sở hữu service đó. Một label hardcode sai là **sai routing logic**, không phải sai visual threshold.

### Khắc phục

- Giữ identity `service`/`environment`.
- Gắn ownership từ nguồn ổn định hoặc thiết kế mapping đã kiểm chứng.
- Tách rule theo team/scope nếu phù hợp.
- Test một service của mỗi team trước khi triển khai.
- Không đưa owner theo tên hiển thị hoặc text từ một transformation không có trong evaluator.

---

## 33. Case study 6 — Thay màu panel nhưng rule không thay đổi

### Bối cảnh

Để làm dashboard ít đỏ hơn, một người đổi threshold panel từ raw 0.05 lên 0.10. Rule vẫn đặt `> 0.05`.

### Hệ quả

- Panel ở 8% hiển thị vàng hoặc xanh tùy cấu hình.
- Rule vẫn đánh giá vượt 5% và có thể Firing.
- Người xem tưởng alert bị “lỗi”.

### Cải tiến

- Ghi rõ **display thresholds** và **paging thresholds** phục vụ mục đích nào.
- Nếu muốn đồng bộ, có review/change process giữa dashboard và alert rule.
- Không tự đồng bộ bằng cách copy 5/10 vào mọi nơi nếu queries khác scale.
- Test cả raw data và rule preview sau mỗi thay đổi.

---

## 34. Case study 7 — Im lặng notification nhầm thành đã sửa lỗi

### Bối cảnh

Một đội tạo silence trong thời gian bảo trì. Alert vẫn Firing nhưng không gửi notification. Sau bảo trì, silence bị quên không hết hạn.

### Nguy cơ

Các sự cố mới có cùng label match cũng có thể bị che thông báo.

### Khắc phục

- Đặt scope chính xác và expiry.
- Ghi owner/lý do/change ID.
- Kiểm tra trạng thái alert sau bảo trì.
- Kiểm tra notification route đã hoạt động lại.
- Đừng coi việc không có tin nhắn là bằng chứng system khỏe.

---

## 35. Case study 8 — Loki log count được gọi sai là request failure ratio

### Bối cảnh

Một rule dùng LogQL đếm `"timeout"` log lines rồi chia cho Prometheus HTTP request rate trong 5 phút.

### Lỗi

- Numerator là **số dòng log** trong 5 phút.
- Denominator là **requests/giây**.
- Hai đơn vị khác nhau.
- Một request có thể ghi nhiều log lines.
- Logs có thể bị sample/drop.
- Time windows và ingestions có thể khác.

### Khắc phục

- Dùng metrics/counters biểu diễn cùng request population.
- Nếu muốn cảnh báo theo log volume, đặt tên/Unit đúng là **timeout log count in 5m**.
- Nếu cần request-level errors từ logs, có schema request ID và quy tắc dedup phù hợp.
- Không dùng Table join/transformation để che lỗi đơn vị.

---

## 36. Case study 9 — Tracing giúp điều tra nhưng không phải nguồn alert đầy đủ

### Bối cảnh

Một engineer tìm thấy một trace trong Tempo có span DB kéo dài 2 giây rồi đề nghị page nếu “bất kỳ trace nào >2 giây”.

### Vấn đề

- Trace có thể được sampling.
- Một trace đơn lẻ không đại diện phân bố latency của mọi requests.
- Query search trong Tempo có retention/cost khác metrics.
- Một request hiếm có thể chậm dù SLO tổng thể khỏe.
- Cần phân biệt span duration với request duration.

### Cải tiến

- Nếu cần alert trên phân bố latency, dùng histogram/span metrics phù hợp.
- Xem p95/p99, volume, SLO và nhiều cửa sổ.
- Giữ Tempo links trong alert để điều tra ví dụ requests chậm.
- Không khẳng định một trace sampled là bằng chứng toàn dịch vụ bị chậm.

---

## 37. Case study 10 — Rule chuyển sang production nhưng contact point vẫn staging

### Bối cảnh

Dashboard và Grafana-managed rule đã được import sang production. Query trỏ Prometheus prod, nhưng notification policy vẫn route tới kênh staging.

### Triệu chứng

Rule Firing đúng trong UI; production on-call không nhận tin, staging channel nhận message.

### Chẩn đoán

1. Xem data source UID trong rule.
2. Kiểm tra labels environment, team, severity.
3. Xem policy tree, route matchers.
4. Xem contact point IDs và credentials.
5. Xem mute timings/silences.
6. Test delivery an toàn theo môi trường.
7. Đối chiếu deployment/provisioning diffs.

### Bài học

**Alert evaluation và notification routing phải được triển khai, kiểm thử và quản trị như hai phần của một hệ thống**, không chỉ copy dashboard JSON.

---

## 38. Câu hỏi tự kiểm tra

### Câu 1 — Threshold

Một Time series tô đỏ khi ratio >5%.

**Hỏi:** Điều này có chứng minh Grafana đang có alert rule và đã gửi notification không?

### Câu 2 — Annotations

Dashboard có annotation “Deployment at 14:00”.

**Hỏi:** Annotation này có tự mở incident hay chỉ tạo ngữ cảnh?

### Câu 3 — State vs display

Stat panel hiển thị `Critical` từ Value mapping code 2.

**Hỏi:** Có thể coi đây là alert state Firing không?

### Câu 4 — Rule đang Firing

Grafana Alerting hiện Firing, nhưng không có email.

**Hỏi:** Những lớp nào cần kiểm tra sau evaluator?

### Câu 5 — Unit

Query trả fraction `0.08`; panel hiển thị 8%.

**Hỏi:** Rule numeric threshold để page khi vượt 5% nên so với `0.05` hay `5` nếu query không đổi?

### Câu 6 — Pending

Ratio vượt 5% trong một phút rồi giảm. Rule đặt pending 5 phút.

**Hỏi:** Có chắc phải Firing không?

### Câu 7 — Keep firing

Điều kiện vừa giảm dưới ngưỡng nhưng alert chưa chuyển Normal.

**Hỏi:** Có thể do cấu hình nào ngoài việc query sai?

### Câu 8 — No Data

Query trả empty vector.

**Hỏi:** Có nên hiển thị/đánh giá như ratio 0% không?

### Câu 9 — Missing one service

Một rule đa chiều có 99 series còn lại, một service biến mất.

**Hỏi:** Rule có chắc báo No Data toàn cục không?

### Câu 10 — Dashboard variables

Người dùng chọn `service=All` trên dashboard.

**Hỏi:** Rule evaluator có nên phụ thuộc lựa chọn của người xem không?

### Câu 11 — Transformations

Panel dùng Join by field rồi Add field from calculation để tính ratio.

**Hỏi:** Rule có tự dùng được phép tính đó không?

### Câu 12 — Rate window

Dashboard dùng `$__rate_interval`, rule dùng `[5m]`.

**Hỏi:** Vì sao hai số có thể khác?

### Câu 13 — Low traffic

Một request và một lỗi cho ratio 100%.

**Hỏi:** Có nên luôn page Critical không? Cần xét thêm gì?

### Câu 14 — Notification routing

Rule có label `team=payments`.

**Hỏi:** Thành phần nào quyết định gửi đến payments-oncall?

### Câu 15 — Severity

Một panel threshold đỏ.

**Hỏi:** Điều đó tự đặt alert label `severity=critical` không?

### Câu 16 — Alert labels

Người thiết kế thêm `request_id` vào labels mỗi alert.

**Hỏi:** Rủi ro gì?

### Câu 17 — Silence

Một silence chặn notifications của checkout-api.

**Hỏi:** Rule có tự chuyển Normal không?

### Câu 18 — Pause

Ẩn một panel khỏi dashboard.

**Hỏi:** Rule backend có tự dừng không?

### Câu 19 — Data source managed

Một rule được Prometheus/Mimir ruler đánh giá.

**Hỏi:** Việc Grafana hiển thị rule này có nghĩa evaluator đã chuyển sang Grafana không?

### Câu 20 — Loki

LogQL `count_over_time` trả 50.

**Hỏi:** Có thể gọi 50 là HTTP requests lỗi không?

### Câu 21 — Tempo

Một sampled trace có span chậm.

**Hỏi:** Có đủ để kết luận p95 toàn service vượt SLO không?

### Câu 22 — SLO

SLO 99.9%, observed error ratio 1.2%.

**Hỏi:** Burn rate ví dụ bằng bao nhiêu?

### Câu 23 — Freshness

Dashboard Stat Last (not null) hiển thị 1% từ 40 phút trước.

**Hỏi:** Giá trị đó có chứng minh hiện tại khỏe không?

### Câu 24 — Deployment

Một annotation xuất hiện trước spike 5xx.

**Hỏi:** Có đủ bằng chứng deployment gây lỗi không?

### Câu 25 — Evaluation vs notification

Alert điều kiện đã Firing nhưng group wait chưa hết.

**Hỏi:** Vì sao chưa thấy notification?

### Câu 26 — Contact point

Một route đúng labels nhưng contact point webhook lỗi.

**Hỏi:** Chỗ nào cần sửa?

### Câu 27 — Duplicate rules

Cùng điều kiện tồn tại ở Grafana-managed và Prometheus-managed.

**Hỏi:** Có nguy cơ gì?

### Câu 28 — Incident

Một người đã acknowledge alert ở incident platform.

**Hỏi:** Điều này tự làm error ratio phục hồi không?

### Câu 29 — SQL

SQL panel query hoạt động trong browser.

**Hỏi:** Có thể khẳng định plugin này hỗ trợ Grafana-managed alert evaluation không?

### Câu 30 — Production provisioning

Dashboard import sang production nhưng receiver trỏ staging.

**Hỏi:** Cần kiểm tra những bộ phận nào?

### Câu 31 — Mute timing

Warning muted ngoài giờ làm việc.

**Hỏi:** Rule có ngừng đánh giá không?

### Câu 32 — Alerting health

Một alert application không bắn khi Prometheus inaccessible.

**Hỏi:** Ngoài application rule, nên thiết kế cảnh báo loại nào?

---

## 39. Đáp án tham khảo

1. **Không.** Đây là ngưỡng màu hiển thị, không chứng minh có evaluator hay delivery.
2. Annotation tạo **ngữ cảnh thời gian**, không tự mở incident.
3. Không. Value mapping text không tương đương một alert instance Firing.
4. Xem notification policy matching, grouping/timings, silences/mute timings, contact points, delivery errors và on-call provider.
5. So raw fraction `0.08 > 0.05`. Ngưỡng `5` sai scale nếu query vẫn trả 0–1.
6. Không. Pending yêu cầu điều kiện duy trì đủ thời gian theo evaluation semantics.
7. Có thể do **keep firing for/recovering**, state transition delay hoặc data handling; kiểm tra rule config/history.
8. Không. Empty vector là **thiếu dữ liệu**; dùng No Data policy thích hợp và telemetry checks.
9. Không chắc. Query vẫn có 99 series; cần theo dõi missing instance/expected inventory riêng.
10. Không. Rule phải có query/labels/scope server-side độc lập với lựa chọn từng người xem.
11. Không mặc định. Cần tái hiện bằng rule queries/expressions được evaluator hỗ trợ.
12. Cửa sổ rate, evaluation/step và time range có thể khác, nên kết quả khác.
13. Không mặc định. Cần xét volume, user impact, pending, SLO và chính sách low traffic.
14. Notification policy/contact point matching theo labels, không phải màu panel.
15. Không. Severity là label/routing classification của rule/policy, phải cấu hình.
16. Cardinality cao, identities thay liên tục, tạo nhiều alert instances và notification noise.
17. Không. Silence thường chặn thông báo; alert state có thể vẫn Firing.
18. Không. Ẩn panel không tắt rule độc lập.
19. Không. Rule vẫn được evaluator tại nguồn thực thi nếu là data source-managed.
20. Không nhất thiết; đó là số log lines khớp trong window, có thể nhiều dòng/request.
21. Không. Sampled trace không đại diện distribution toàn service; cần metrics/distributions phù hợp.
22. Error budget fraction `0.001`; burn rate `0.012/0.001 = 12`.
23. Không. Last (not null) có thể stale; kiểm tra timestamp, scrape và query health.
24. Không. Chỉ là tương quan thời gian; cần logs/traces, dependency và bằng chứng thêm.
25. Rule state và lịch gửi thông báo khác nhau; group wait có thể trì hoãn delivery.
26. Kiểm tra contact point config, endpoint authorization/network và delivery history, không sửa threshold màu.
27. Duplicate paging, cảnh báo trùng, khó quản lý ownership/identity và silence.
28. Không. Ack là hành động vận hành, không sửa metric hay rule condition.
29. Không. Phải xác minh backend alerting support của plugin/query.
30. Query/source UID, rule evaluator/group, labels, policy tree, contact points, mute/silence và quyền.
31. Không mặc định. Mute timing thường kiểm soát notification, không thay evaluator.
32. Telemetry health, datasource/query availability và health của alerting/notification pipeline.

---

## 40. Checklist trước khi đưa cảnh báo vào vận hành

### 40.1. Ranh giới trực quan hóa

- [ ] Đã phân biệt **panel threshold** với **alert rule threshold**.
- [ ] Đã biết Unit/Decimals/Value mappings là presentation, không thay raw metric.
- [ ] Dashboard time range/step và Reduce có thể khác evaluator.
- [ ] Panel Transformations không được giả định tự chạy trong alert rule.
- [ ] Annotations dùng để cung cấp bối cảnh, không tự gửi alert.
- [ ] Dashboard variables không được mặc định sử dụng trong rule evaluation.
- [ ] Panel links tới Loki/Tempo và runbook hữu ích cho điều tra.

### 40.2. Điều kiện cảnh báo

- [ ] SLI/metric định nghĩa rõ numerator/denominator, window và scope.
- [ ] Query result có type, Unit và thang đo đúng.
- [ ] Labels dùng cho alert identity ổn định và cardinality vừa phải.
- [ ] Đã xác định đủ service/environment/region scope.
- [ ] Evaluation interval và pending period có lý do vận hành.
- [ ] Keep firing/recovery/flapping được xét và kiểm thử.
- [ ] No Data/Query Error policies có chủ đích.
- [ ] Missing instance và telemetry completeness có giải pháp riêng nếu quan trọng.
- [ ] Đã phân biệt low traffic với user-impact lớn.
- [ ] Tránh lấy mean của p95 hoặc chia log counts cho request rates sai đơn vị.
- [ ] Có người sở hữu rule và mức severity phù hợp.

### 40.3. Phân phối và ứng cứu

- [ ] Notification policy route đúng team/severity.
- [ ] Contact point đã được thử bằng kênh được phép.
- [ ] Grouping/group wait/repeat interval đúng nhu cầu.
- [ ] Silences/mute timings có scope, owner và expiry rõ.
- [ ] Không nhầm silence/mute với pause rule.
- [ ] Thông báo có summary, service, environment và runbook/dashboard links.
- [ ] Đã thử Firing, recovery và resolved notification nếu cấu hình hỗ trợ.
- [ ] Có escalation/acknowledgement/incident ownership.
- [ ] Không gửi secrets/PII trong labels, annotations hoặc URLs.

### 40.4. Vận hành dài hạn

- [ ] Biết rule là Grafana-managed hay data source-managed.
- [ ] Cơ chế evaluator và nguồn dữ liệu có monitoring health.
- [ ] Alerting pipeline/notification delivery cũng được giám sát.
- [ ] Dashboard và rule được review khi metric schema/Unit thay đổi.
- [ ] Provisioning JSON/rule definitions, policies được version control.
- [ ] Data source UIDs, receivers và permissions được kiểm tra khi chuyển môi trường.
- [ ] Staging test có ca No Data, query error, low traffic, missing service.
- [ ] Sau thay đổi rule, đã so giá trị evaluate với Explore bằng cùng time/window.
- [ ] Alert lịch sử có thể truy vết và hỗ trợ incident review.
- [ ] Định kỳ xem false positives, false negatives và alert fatigue.

---

## 41. Tổng kết

Ranh giới giữa **trực quan hóa** và **thiết kế hệ thống cảnh báo** không nằm ở màu sắc của panel mà ở **mục đích và cơ chế thực thi**.

**Trực quan hóa** trả lời: *“Điều gì đang xảy ra trong dữ liệu và chúng ta có thể hiểu nó như thế nào?”* Người xem chủ động khám phá trends, phân bố, logs, traces, deployments và các biểu đồ được tùy biến theo ngữ cảnh.

**Alert evaluation** trả lời: *“Điều kiện nào đủ quan trọng để hệ thống tự nhận diện khi không có ai đang xem?”* Nó cần query và unit đúng, schedule, state transitions, pending/recovery, No Data/Error semantics, đa chiều/labels và kiểm thử.

**Notification và incident response** trả lời: *“Ai cần biết, khi nào, qua kênh nào, và phải làm gì?”* Chúng cần routing, contact points, grouping, mute/silence, quyền, runbooks và một đội chịu trách nhiệm.

Khi ba lớp được phân định rõ, Grafana có thể hỗ trợ cả **khám phá trực quan** lẫn **phát hiện/ứng cứu chủ động** mà không đánh đồng biểu đồ đỏ với paging, marker deployment với nguyên nhân gốc, hay việc im lặng thông báo với hệ thống khỏe mạnh.

---

## 42. Tài liệu tham khảo

Các liên kết chính thức sau giúp đối chiếu tính năng theo Grafana version/edition và backend triển khai. Tên mục/biểu thức provisioning có thể thay đổi nên kiểm tra tài liệu ứng với phiên bản đang dùng:

- [Grafana — Alerting overview](https://grafana.com/docs/grafana/latest/alerting/)
- [Grafana — Alerting fundamentals](https://grafana.com/docs/grafana/latest/alerting/fundamentals/)
- [Grafana — Alert rules](https://grafana.com/docs/grafana/latest/alerting/alerting-rules/)
- [Grafana — Alert rule evaluation](https://grafana.com/docs/grafana/latest/alerting/fundamentals/alert-rule-evaluation/)
- [Grafana — Manage notification policies](https://grafana.com/docs/grafana/latest/alerting/configure-notifications/create-notification-policy/)
- [Grafana — Contact points](https://grafana.com/docs/grafana/latest/alerting/configure-notifications/manage-contact-points/)
- [Grafana — Silences](https://grafana.com/docs/grafana/latest/alerting/configure-notifications/create-silence/)
- [Grafana — Mute timings](https://grafana.com/docs/grafana/latest/alerting/configure-notifications/mute-timings/)
- [Grafana — Alerting provisioning](https://grafana.com/docs/grafana/latest/alerting/set-up/provision-alerting-resources/)
- [Grafana — Configure thresholds](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-thresholds/)
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Grafana — Annotations](https://grafana.com/docs/grafana/latest/dashboards/annotations/)
- [Grafana — Data links](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/)
- [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/)
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — Querying operators and vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Alertmanager concepts](https://prometheus.io/docs/alerting/latest/alertmanager/)
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/)
- [Grafana Tempo — Metrics-generator](https://grafana.com/docs/tempo/latest/metrics-generator/)
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/)
