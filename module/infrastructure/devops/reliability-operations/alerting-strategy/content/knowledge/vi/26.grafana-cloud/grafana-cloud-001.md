# Phân biệt quy tắc do Grafana quản lý và quy tắc tại nguồn dữ liệu

Trong **DEVOPS_ALERTING_STRATEGY**, Grafana có thể hiển thị, quản lý và gửi thông báo cho nhiều loại alert rule. Tuy nhiên, nơi người vận hành nhìn thấy rule không nhất thiết là nơi rule được lưu và đánh giá. Hai mô hình cần phân biệt là **Grafana-managed alert rules** và **data source-managed alert rules**.

Khác biệt quan trọng nhất nằm ở quyền sở hữu vòng đời rule và nơi thực thi đánh giá:

- **Grafana-managed:** rule được lưu và đánh giá bởi Grafana Alerting. Grafana chạy truy vấn tới data source, xử lý kết quả/expressions, duy trì trạng thái alert và đưa alert instance vào luồng notification của Grafana.
- **Data source-managed:** rule được lưu và đánh giá bởi hệ thống nguồn dữ liệu hoặc rule evaluator tương thích, ví dụ Prometheus, Mimir hoặc Loki ruler. Grafana có thể cung cấp giao diện để xem hoặc quản lý rule nếu integration hỗ trợ, nhưng engine đánh giá vẫn nằm ở nguồn dữ liệu.

Vì vậy, khi thiết kế hoặc điều tra cảnh báo, cần xác định rõ ai là source of truth, rule được đánh giá ở đâu, trạng thái được lưu ở đâu, và notification được route qua Alertmanager nào. Nếu không phân biệt, đội vận hành có thể tạo hai rule giống nhau, sửa nhầm nơi, hoặc tìm trạng thái alert ở sai hệ thống.

## 1. Hai mô hình quản lý rule

| Tiêu chí | Grafana-managed | Data source-managed |
|---|---|---|
| Nơi lưu định nghĩa rule | Grafana (cấu hình Grafana Alerting/provisioning) | Nguồn dữ liệu hoặc rule store của backend |
| Nơi đánh giá rule | Grafana Alerting evaluation engine | Engine/ruler của data source |
| Truy vấn | Có thể kết hợp query và expression từ nhiều data source trong một rule | Thường dùng ngôn ngữ và khả năng native của một data source/rule engine |
| Alert state | Do Grafana evaluation quản lý | Do data source/ruler quản lý; Grafana đọc hoặc tích hợp trạng thái |
| Recording rules | Không thay thế cơ chế recording rule native của backend | Có thể dùng recording rules nếu backend hỗ trợ |
| Notification path | Thường đi qua Grafana Alertmanager và notification policies | Phụ thuộc backend và cách kết nối Alertmanager; có thể dùng Alertmanager của nguồn hoặc tích hợp Grafana |
| Phụ thuộc khi đánh giá | Grafana scheduler, kết nối data source và Grafana state | Availability, scheduler và rule storage của backend |
| Phù hợp khi | Cần kết hợp nhiều nguồn, expression Grafana hoặc quản lý tập trung trong Grafana | Cần rule native gần dữ liệu, PromQL/LogQL và recording rule do backend thực thi |

Tên “managed” mô tả nơi rule được quản lý và đánh giá, không chỉ mô tả nơi người dùng nhấn nút Save. Một data source-managed rule có thể xuất hiện trong giao diện Grafana nhưng vẫn do backend đánh giá.

## 2. Grafana-managed alert rule hoạt động thế nào?

Với Grafana-managed rule, Grafana Alerting chịu trách nhiệm chạy evaluation theo lịch. Rule có thể chứa một hoặc nhiều query tới data source, sau đó dùng expression như Reduce, Math hoặc Threshold để tạo điều kiện alert.

Luồng khái quát:

```mermaid
flowchart LR
    DS1[Prometheus / Mimir] --> Q[Grafana queries]
    DS2[Loki / SQL / other source] --> Q
    Q --> E[Grafana expressions]
    E --> R[Grafana rule evaluation]
    R --> S[Alert instances and state]
    S --> AM[Grafana Alertmanager]
    AM --> NP[Notification policies]
    NP --> C[Contact points]
```

Ví dụ, một rule có thể lấy error rate từ Prometheus và số giao dịch thành công từ một data source khác, sau đó kết hợp hai kết quả để xác định một điều kiện cảnh báo. Điều này hữu ích khi logic cần tổng hợp dữ liệu mà backend riêng lẻ không có.

Grafana-managed rule thường được tổ chức theo folder và evaluation group. Các thuộc tính như evaluation interval, pending period/for duration, labels, annotations và notification behavior cần được quản lý có chủ đích. Tên menu và chi tiết cấu hình có thể khác theo phiên bản Grafana và loại rule.

### Ví dụ cấu hình khái niệm

Một rule Grafana-managed có thể biểu diễn logic như sau:

```text
Query A: error rate của checkout từ Prometheus
Query B: request volume của checkout từ Prometheus
Expression C: Reduce(A) để lấy giá trị hiện tại
Expression D: Threshold(C > 0.05) và kiểm tra B đủ lớn
Pending period: 3m
Labels: service=checkout, team=commerce, severity=page
Annotations: summary, description, runbook_url, dashboard_url
```

Đây là mô tả logic, không phải file provisioning hoàn chỉnh. Khi triển khai bằng Grafana UI, Terraform hoặc provisioning API/file, cần giữ nguyên datasource UID, folder, rule UID, evaluation group và expression reference theo định dạng được phiên bản Grafana đang dùng hỗ trợ.

### Điểm mạnh

- Có thể kết hợp nhiều data source trong cùng một rule.
- Dùng được các expression của Grafana để reduce, transform hoặc so sánh kết quả.
- Quản lý alert rule, folder, labels và notification policies trong một giao diện tập trung.
- Phù hợp với các alert cần đối chiếu metric, log-derived query hoặc dữ liệu nghiệp vụ từ nhiều hệ thống.
- Có thể dùng contact points và notification policies của Grafana để định tuyến theo labels.

### Giới hạn và rủi ro

- Evaluation phụ thuộc vào Grafana Alerting scheduler và kết nối từ Grafana tới các data source.
- Một rule có nhiều query có thể làm tăng tải truy vấn hoặc thời gian đánh giá.
- Nếu Grafana hoặc đường kết nối data source gặp sự cố, rule có thể không được đánh giá đúng lịch dù backend metric vẫn đang thu thập.
- Không tự động thay thế Prometheus/Mimir recording rules hoặc các tối ưu truy vấn native ở backend.
- Cần quản lý state, HA, provisioning và version compatibility của Grafana.

## 3. Data source-managed alert rule hoạt động thế nào?

Với data source-managed rule, định nghĩa và quá trình đánh giá nằm ở backend. Grafana có thể truy vấn, liệt kê hoặc cung cấp giao diện chỉnh sửa rule nếu data source plugin/API hỗ trợ, nhưng backend mới là nơi thực thi.

Luồng khái quát:

```mermaid
flowchart LR
    M[Metrics / Logs] --> DS[Prometheus, Mimir, Loki]
    DS --> RE[Source rule evaluator / ruler]
    RE --> AS[Alert state in source]
    AS --> AM[Source Alertmanager or configured integration]
    AM --> N[Receivers / notifications]
    AS -. read / display .-> G[Grafana UI]
```

Ví dụ với Prometheus, alerting rules và recording rules có thể được định nghĩa trong rule files, được Prometheus tải và đánh giá theo evaluation interval. Trong môi trường dùng Mimir hoặc Loki ruler, rule được lưu và đánh giá bởi ruler tương ứng. Cách triển khai, API và notification path phụ thuộc backend cụ thể.

### Ví dụ Prometheus rule file

```yaml
groups:
- name: checkout-service-alerts
  interval: 30s
  rules:
  - alert: CheckoutHigh5xxRate
    expr: |
      (
        sum by (service, region) (
          rate(http_requests_total{
            service="checkout",
            environment="production",
            code=~"5.."
          }[5m])
        )
        /
        sum by (service, region) (
          rate(http_requests_total{
            service="checkout",
            environment="production"
          }[5m])
        )
      ) > 0.05
    for: 3m
    labels:
      team: commerce
      severity: page
    annotations:
      summary: "Checkout 5xx rate vượt 5% tại {{ $labels.region }}"
      description: "Kiểm tra error breakdown, rollout và dependency của checkout."
      runbook_url: "https://runbooks.example.invalid/checkout-5xx"
  - record: checkout:http_5xx_ratio:rate5m
    expr: |
      sum by (service, region) (
        rate(http_requests_total{service="checkout",code=~"5.."}[5m])
      )
      /
      sum by (service, region) (
        rate(http_requests_total{service="checkout"}[5m])
      )
```

Đây là ví dụ rule file của Prometheus; cần xác minh labels và metric thực tế, điều kiện mẫu số bằng 0, minimum traffic và quy ước tên recording rule. Rule alert và recording rule đều được đánh giá ở backend. Recording rule tạo series dẫn xuất để dashboard hoặc alert khác sử dụng; nó không tự gửi notification.

### Điểm mạnh

- Rule chạy gần hệ thống dữ liệu, dùng trực tiếp PromQL/LogQL hoặc khả năng native của backend.
- Có thể tiếp tục đánh giá mà không cần Grafana UI đang mở hoặc dashboard đang được người dùng truy cập.
- Dễ dùng chung rule với các công cụ khác đọc trạng thái từ backend.
- Phù hợp với recording rules, alerting rules quy mô lớn và logic cần đặt gần dữ liệu.
- Có thể quản lý bằng file, GitOps, operator hoặc API của backend tùy nền tảng.

### Giới hạn và rủi ro

- Khả năng kết hợp nhiều data source trong một rule thường hạn chế hơn Grafana-managed.
- Cú pháp, tính năng và hành vi phụ thuộc backend; Prometheus, Mimir và Loki không nhất thiết giống hệt nhau ở mọi phiên bản/cấu hình.
- Notification routing có thể thuộc Alertmanager của backend. Người vận hành phải biết rõ Grafana Alertmanager có tham gia hay chỉ hiển thị trạng thái.
- Rule store và evaluator cần được backup, kiểm soát quyền và triển khai có kiểm thử.
- Sửa rule trong Grafana UI có thể không được hỗ trợ hoặc không phải nguồn cấu hình chuẩn nếu rule được provision bằng GitOps/API.

## 4. Đừng nhầm giao diện quản lý với nơi thực thi

Một data source-managed rule có thể hiển thị trong Grafana Alerting UI. Điều đó không biến nó thành Grafana-managed. Cần xác định loại rule qua thông tin nguồn và backend:

| Câu hỏi | Grafana-managed | Data source-managed |
|---|---|---|
| Ai chạy evaluation? | Grafana Alerting | Backend/ruler |
| Rule UID và cấu hình được sở hữu ở đâu? | Grafana | Data source/rule store |
| Query language/logic chính | Query data source kết hợp Grafana expressions | Native rule language của backend |
| Tìm log evaluation ở đâu? | Grafana Alerting/evaluation diagnostics | Backend ruler/Prometheus logs và metrics |
| Kiểm tra alert state ở đâu? | Grafana Alerting | Backend và tích hợp hiển thị tương ứng |
| Thay đổi bằng GitOps ở đâu? | Grafana provisioning/Terraform/API | Rule files/operator/API của backend |

Trong quá trình điều tra, hãy xem rule type và datasource/ruler identifier thay vì chỉ dựa vào folder hoặc trang UI đang mở.

## 5. Phân biệt rule evaluation với notification routing

Nơi đánh giá rule và nơi gửi notification là hai quyết định liên quan nhưng không đồng nhất.

- Grafana-managed rules thường tạo alert instances trong Grafana Alertmanager, sau đó được xử lý bởi notification policies và contact points của Grafana.
- Data source-managed rules có thể gửi alert tới Alertmanager của Prometheus/Mimir hoặc tích hợp tới một Alertmanager/Grafana Alertmanager khác tùy cấu hình.
- Một tổ chức có thể dùng backend để đánh giá nhưng dùng một Alertmanager tập trung để group, silence, inhibition và route.
- Cũng có thể tồn tại nhiều Alertmanager độc lập; khi đó cần tránh gửi cùng một alert qua nhiều đường mà không có chủ đích.

Trước khi thay đổi receiver, xác định alert đang tới Alertmanager nào, labels có được giữ nguyên không, và silence/inhibition đang được áp dụng ở đâu. Không giả định sửa contact point trong Grafana sẽ thay đổi đường notification của mọi data source-managed rule.

## 6. Chọn mô hình theo nhu cầu

| Nhu cầu | Mô hình thường phù hợp | Lý do |
|---|---|---|
| Alert dùng một Prometheus metric và cần recording rule | Data source-managed | Rule ở gần dữ liệu, dùng PromQL và backend evaluator |
| Alert kết hợp metric từ Prometheus và dữ liệu từ SQL/API | Grafana-managed | Grafana có thể kết hợp query và expressions từ nhiều nguồn |
| Tổ chức quản lý rule bằng Prometheus Operator/GitOps | Data source-managed | Rule lifecycle đi cùng cấu hình backend và code review |
| Đội vận hành muốn tập trung notification policies trong Grafana | Grafana-managed hoặc data source rule được tích hợp có chủ đích | Cần xác định rõ đường đi của alert tới Grafana Alertmanager |
| Hệ thống cần recording rules để giảm chi phí query | Data source-managed recording rules | Backend tạo series dẫn xuất theo chu kỳ |
| Cảnh báo dựa trên phép tính Grafana expression phức tạp | Grafana-managed | Logic expression được đánh giá trong Grafana |
| Backend có yêu cầu evaluator/HA độc lập với Grafana | Data source-managed | Evaluation không phụ thuộc Grafana scheduler |

Không có mô hình tốt nhất cho mọi alert. Có thể dùng cả hai trong cùng một hệ thống, nhưng mỗi rule cần một owner và một nơi thực thi rõ ràng.

## 7. Các yếu tố cần đánh giá trước khi chọn

### Vị trí và khả năng sẵn sàng của evaluator

Với Grafana-managed, đánh giá HA và scheduler của Grafana, trạng thái datasource connection, evaluation delay và hành vi khi Grafana restart hoặc failover. Với data source-managed, đánh giá ruler/Prometheus availability, rule loading, sharding/HA và khả năng gửi alert khi backend gặp sự cố.

Hỏi rõ: nếu Grafana UI không truy cập được nhưng backend vẫn khỏe, alert có tiếp tục firing và notification có tiếp tục được gửi không? Nếu backend không đánh giá được nhưng Grafana vẫn hoạt động, dashboard có thể vẫn hiển thị dữ liệu cũ trong khi rule state không được cập nhật.

### Quy mô và tải truy vấn

Ước lượng:

- Số rule và số alert instances.
- Evaluation interval và thời gian truy vấn p95/p99.
- Số series được đọc, cardinality và chi phí query.
- Số data source được gọi trong một rule.
- Tác động của dashboard/query interactive lên cùng backend.
- Khả năng dùng recording rules hoặc pre-aggregation.

Không đặt evaluation interval quá ngắn nếu query tốn nhiều tài nguyên hoặc dữ liệu được scrape chậm hơn. Một rule đánh giá mỗi 10 giây không tạo thêm độ chính xác nếu metric chỉ được cập nhật mỗi phút.

### Khả năng quản trị và audit

Xác định ai được tạo, sửa, xóa và provision rule; thay đổi có code review hay không; có version history, rollback và audit log không. Cấu hình UI thủ công có thể nhanh, nhưng rule production cần có nguồn cấu hình chuẩn và quy trình thay đổi có thể lặp lại.

## 8. Labels, annotations và naming convention

Dù rule được quản lý ở đâu, labels và annotations cần nhất quán để routing và người trực hiểu được alert.

Labels thường dùng:

- `service`: dịch vụ bị ảnh hưởng.
- `team`: owner chịu trách nhiệm.
- `severity`: `page`, `warning`, `ticket` hoặc quy ước của tổ chức.
- `environment`: production, staging hoặc môi trường khác.
- `region`/`cluster`: phạm vi triển khai.
- `alert_scope`: dependency, service, cluster hoặc workload nếu cần phân loại.

Annotations thường chứa summary, description, dashboard URL, runbook URL, query context và observed value. Tránh đưa timestamp, request ID hoặc giá trị thay đổi liên tục vào labels vì chúng làm thay đổi fingerprint và phá grouping.

Đặt tên alert mô tả triệu chứng và phạm vi, ví dụ `CheckoutHigh5xxRate`, `KubernetesNodeNotReady` hoặc `PaymentGatewayHighLatency`. Không đặt tên theo giả thuyết root cause chưa được xác minh.

## 9. Quản lý rule bằng provisioning và GitOps

Đối với production, nên có một nguồn cấu hình chuẩn và cách triển khai có thể tái tạo.

| Loại rule | Cách quản lý thường gặp |
|---|---|
| Grafana-managed | Grafana provisioning files, Terraform provider, Grafana API hoặc quy trình CI/CD đã kiểm soát |
| Prometheus-managed | Rule files được Prometheus tải, Prometheus Operator resources hoặc GitOps controller |
| Mimir-managed | Rule groups được provision qua công cụ/API tương thích với Mimir ruler |
| Loki-managed | Rule groups được provision theo cơ chế ruler của Loki |

Không nên sửa trực tiếp trong UI nếu GitOps sẽ ghi đè thay đổi ở lần reconcile tiếp theo. Ngược lại, không thay file provisioning khi tổ chức đang dùng API/Terraform làm source of truth nếu chưa cập nhật quy trình.

Quy trình thay đổi nên gồm:

1. Sửa rule trong repository hoặc nguồn cấu hình chuẩn.
2. Kiểm tra cú pháp và tham chiếu datasource/folder/namespace.
3. Chạy rule tests hoặc kiểm tra biểu thức với dữ liệu đại diện.
4. Review labels, annotations, owner, severity và notification path.
5. Deploy vào staging hoặc nhóm canary.
6. Xác nhận evaluation, alert state và notification tới đúng receiver.
7. Triển khai production theo đợt và theo dõi lỗi evaluation.
8. Lưu phiên bản và phương án rollback.

## 10. Tránh tạo rule trùng khi chuyển đổi mô hình

Khi chuyển một rule từ data source-managed sang Grafana-managed hoặc ngược lại, có thể vô tình để cả hai phiên bản cùng firing. Trước khi cutover:

- Ghi lại rule UID/name, labels, query, evaluation interval, `for`, annotations và receiver hiện tại.
- Xác định rule đang được backend hoặc Grafana đánh giá.
- Tạo rule mới ở trạng thái chưa gửi page production hoặc dùng receiver thử nghiệm.
- So sánh output và alert state giữa hai mô hình trong thời gian shadow.
- Chọn thời điểm chuyển, xác nhận notification path mới và disable rule cũ.
- Kiểm tra alert instances cũ đã resolved/retired và không còn notification lặp.
- Lưu rollback plan nếu evaluator mới không hoạt động.

Không chỉ đổi tên rule để tránh trùng. Nếu labels hoặc alert identity thay đổi, Alertmanager có thể coi đó là alert instance khác; người trực có thể nhận cả notification firing cũ và mới.

### Checklist cutover

- [ ] Có owner duy nhất cho rule sau chuyển đổi.
- [ ] Rule mới đã được test bằng dữ liệu thật hoặc dữ liệu staging đại diện.
- [ ] Evaluation interval và pending period tương đương hoặc đã được phê duyệt thay đổi.
- [ ] Labels/annotations và runbook không bị mất.
- [ ] Notification path, grouping, silence và inhibition đã được kiểm tra.
- [ ] Có thời gian shadow/canary và receiver thử nghiệm.
- [ ] Có kế hoạch disable rule cũ và xử lý alert state đang firing.
- [ ] Có rollback và người phê duyệt cutover.

## 11. HA, duplicate evaluation và alert state

Trong triển khai HA, cần hiểu mỗi mô hình xử lý evaluator và alert state thế nào. Grafana-managed alerting có thể chạy trên nhiều Grafana instances theo cấu hình HA; data source-managed rule engine cũng có thể chạy nhiều replica hoặc ruler. Cơ chế phân phối rule, deduplication và gửi notification phụ thuộc sản phẩm, phiên bản và cấu hình.

Các câu hỏi cần xác minh:

- Rule có được đánh giá bởi một evaluator hay nhiều evaluator?
- Nếu hai evaluator cùng chạy, cơ chế HA/deduplication nào ngăn gửi notification trùng?
- Alert state có được lưu bền vững và đồng bộ khi restart/failover không?
- Evaluation bị trễ hoặc bỏ lỡ được hiển thị/giám sát ở đâu?
- Khi backend mất kết nối, rule chuyển sang trạng thái Error, No Data hay giữ trạng thái cũ?
- Khi Grafana hoặc Alertmanager không sẵn sàng, alert có được buffer/retry hay bị mất?

Không suy đoán HA chỉ từ số replica. Cần kiểm tra hướng dẫn của phiên bản đang dùng và diễn tập failover trong môi trường phù hợp.

## 12. No Data, Error và mất kết nối data source

Một rule không có dữ liệu không đồng nghĩa điều kiện alert là false. Phân biệt:

- **Normal:** query thành công và điều kiện không thỏa.
- **Alerting:** query thành công và điều kiện thỏa đủ thời gian.
- **No Data:** query không trả dữ liệu theo cách evaluator phân loại là không có dữ liệu.
- **Error:** query hoặc evaluation gặp lỗi.

Grafana-managed rules có chính sách xử lý No Data/Error theo cấu hình rule và phiên bản. Data source-managed rules có semantics riêng của backend; Prometheus có thể đánh giá expression trả về vector rỗng mà không tạo alert instance, trong khi mất scrape target cần được phát hiện bằng một rule riêng. Không mặc định hai mô hình xử lý No Data giống nhau.

Thiết kế rõ hành vi:

- Alert riêng cho target down, scrape failure hoặc metric missing.
- Cảnh báo datasource connection/evaluation error.
- Phân biệt zero thật với series không tồn tại.
- Có runbook xác định telemetry pipeline hay dịch vụ thực sự đang lỗi.
- Không tự resolve incident chỉ vì alert source biến mất.

## 13. Ví dụ: chọn rule type cho ba trường hợp

### Trường hợp A — Error rate từ Prometheus

Một rule dùng duy nhất Prometheus metric `http_requests_total`, áp dụng PromQL, `for: 3m`, labels service/team/severity và được quản lý bằng GitOps qua Prometheus Operator. Data source-managed thường phù hợp vì rule nằm cùng hệ sinh thái metric và được backend đánh giá.

### Trường hợp B — Kết hợp metric và dữ liệu nghiệp vụ

Một cảnh báo cần so sánh error ratio từ Prometheus với số giao dịch thanh toán thành công từ SQL data source, sau đó áp dụng biểu thức để xác định có page hay không. Grafana-managed có thể phù hợp vì cần kết hợp query từ nhiều nguồn trong một rule. Cần đánh giá query latency, datasource availability và cách xử lý No Data.

### Trường hợp C — Cảnh báo log pattern trong Loki

Một alert phát hiện log error pattern hoặc log-derived metric theo LogQL. Nếu tổ chức muốn rule được Loki ruler đánh giá và quản lý qua GitOps của Loki, data source-managed phù hợp. Nếu cần kết hợp kết quả Loki với query từ nguồn khác trong Grafana expression, cân nhắc Grafana-managed.

Không chọn chỉ dựa trên giao diện dễ dùng. Chọn theo nơi sở hữu dữ liệu, khả năng của evaluator, yêu cầu multi-source, cách triển khai, HA và notification routing.

## 14. Runbook xác định nơi rule được thực thi

Khi alert không firing hoặc notification không tới, đi theo trình tự:

1. Xác định rule type: Grafana-managed hay data source-managed.
2. Tìm source of truth của định nghĩa rule: Grafana provisioning/API hay backend rule store.
3. Kiểm tra evaluator tương ứng có chạy và evaluation group có hoạt động không.
4. Chạy lại query trong đúng data source, đúng time range và labels.
5. Kiểm tra No Data/Error, datasource permissions, timeout và query latency.
6. Kiểm tra rule state và thời điểm evaluation gần nhất.
7. Xác định Alertmanager nhận alert: Grafana hay backend/external Alertmanager.
8. Kiểm tra labels, notification policies, grouping, silence, inhibition và receiver.
9. Gửi test notification tới receiver đã phê duyệt để kiểm tra delivery.
10. Ghi lại owner, rule UID, evaluator, Alertmanager và bước khắc phục.

Nếu Grafana UI hiển thị rule nhưng backend ruler không có rule, có thể đang xem Grafana-managed rule hoặc một cache/representation khác. Nếu backend có rule nhưng Grafana không hiển thị, kiểm tra quyền datasource, API integration và khả năng đồng bộ metadata.

## 15. Kiểm thử trước khi đưa rule vào production

| Kịch bản | Điều cần xác minh |
|---|---|
| Query trả giá trị bình thường | Rule ở Normal và không gửi notification |
| Query vượt threshold | Đúng evaluator chuyển alert sang Pending/Firing theo `for` |
| Query trả vector rỗng | Hành vi No Data/empty vector đúng với rule type và backend |
| Data source timeout | Evaluation Error/No Data được nhận diện; có alert cho pipeline |
| Grafana restart hoặc failover | Grafana-managed rule tiếp tục hoặc phục hồi evaluation đúng theo HA design |
| Backend ruler restart | Data source-managed rule được nạp lại và tiếp tục đánh giá |
| Alert firing rồi resolved | State transition và resolved notification đúng |
| Alert có labels thiếu owner | Fallback route nhận được và có người theo dõi |
| Silence/inhibition được áp dụng | Notification bị chặn đúng phạm vi, alert vẫn được đánh giá |
| Hai rule cùng tồn tại trong migration | Phát hiện duplicate page và xác minh cutover |
| Receiver lỗi hoặc timeout | Retry/fallback và delivery failure được quan sát |

Checklist phát hành:

- [ ] Rule type và source of truth được ghi trong tài liệu vận hành.
- [ ] Owner của rule và owner của data source/evaluator đã xác định.
- [ ] Query, expression và evaluation interval được kiểm tra.
- [ ] Labels, annotations, severity và runbook đầy đủ.
- [ ] No Data/Error behavior được định nghĩa.
- [ ] Alertmanager và notification route đã được xác định rõ.
- [ ] HA, state persistence và duplicate evaluation đã được kiểm thử.
- [ ] Provisioning/GitOps có review, version và rollback.
- [ ] Không có rule trùng ngoài chủ đích.
- [ ] Test notification tới đúng receiver và người trực xác nhận.

## 16. Theo dõi sức khỏe của hệ thống alerting

Đừng chỉ giám sát dịch vụ nghiệp vụ; cần giám sát cả chính pipeline cảnh báo:

- Số rule đang được load và số rule lỗi evaluation.
- Evaluation duration và evaluation failures theo group.
- Khoảng cách giữa scheduled evaluation và lần evaluation thực tế.
- Data source query latency, timeout và error rate.
- Số alert instances theo state và rule type.
- Notification delivery failures, retries và receiver latency.
- Số alert bị route tới fallback hoặc thiếu owner.
- Số notification trùng trong quá trình migration hoặc HA failover.

Nếu pipeline alerting không khỏe, cần có một đường cảnh báo độc lập hoặc giám sát từ nền tảng bên ngoài. Không để chính Grafana-managed rule là tín hiệu duy nhất cho việc Grafana evaluator đang ngừng hoạt động.

## 17. Quy trình quyết định và vận hành

Khi tạo một alert rule mới:

1. Xác định metric/log/data và nơi sở hữu dữ liệu.
2. Xác định rule cần một nguồn hay nhiều nguồn.
3. Kiểm tra backend có native alerting/recording rules và evaluator phù hợp không.
4. Chọn Grafana-managed nếu cần Grafana expressions hoặc kết hợp nhiều data source; chọn data source-managed nếu muốn rule native được backend đánh giá và quản lý.
5. Ghi rõ source of truth, owner, evaluator và Alertmanager.
6. Thiết kế labels/annotations, severity, grouping, silence/inhibition và runbook.
7. Provision qua nguồn cấu hình chuẩn và kiểm thử trong staging.
8. Kiểm tra HA, No Data/Error, delivery và rollback.
9. Theo dõi evaluation health và notification quality sau triển khai.

Khi điều tra một alert:

1. Xác định rule type và nơi đánh giá.
2. Xác minh query và trạng thái evaluator.
3. Kiểm tra alert state ở hệ thống sở hữu state.
4. Xác định Alertmanager và đường notification thực tế.
5. Kiểm tra routing, receiver và xác nhận delivery tới người trực.

Grafana-managed và data source-managed là hai cách phân chia trách nhiệm khác nhau, không phải hai mức độ nghiêm trọng của alert. Khi đội vận hành biết rule được lưu ở đâu, ai đánh giá, state được quản lý ở đâu và notification đi qua Alertmanager nào, họ có thể chọn mô hình phù hợp, tránh rule trùng và điều tra lỗi alerting nhanh hơn.
