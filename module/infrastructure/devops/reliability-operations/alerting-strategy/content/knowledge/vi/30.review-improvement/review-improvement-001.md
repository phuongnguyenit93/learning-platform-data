# Lập danh mục cảnh báo và lịch rà soát định kỳ

Trong **DEVOPS_ALERTING_STRATEGY**, alert rule có thể được tạo ở nhiều hệ thống, do nhiều đội sở hữu và gửi qua nhiều kênh. Nếu không có danh mục tập trung, tổ chức khó trả lời những câu hỏi cơ bản: hiện có bao nhiêu cảnh báo production, cảnh báo nào đang page, ai chịu trách nhiệm, rule dựa trên SLI/SLO nào, runbook còn đúng không và lần cuối được kiểm thử khi nào.

Danh mục cảnh báo (alert inventory) là nguồn thông tin có cấu trúc về mục đích, phạm vi, chủ sở hữu, cấu hình và vòng đời của từng cảnh báo. Lịch rà soát định kỳ biến danh mục đó thành hoạt động quản trị liên tục: loại bỏ cảnh báo lỗi thời, phát hiện rule không còn tác dụng, kiểm tra route và runbook, đánh giá nhiễu, đồng thời bảo đảm những rủi ro quan trọng vẫn được phát hiện.

Mục tiêu không phải là có một bảng liệt kê tên alert. Một inventory hữu ích phải giúp người vận hành **tìm, hiểu, kiểm thử, thay đổi, chuyển giao và ngừng một cảnh báo có kiểm soát**.

## 1. Vì sao cần alert inventory?

Khi hệ thống phát triển, alert có thể được tạo từ Prometheus, Alertmanager, Grafana, cloud monitoring, Kubernetes operators, synthetic checks hoặc nền tảng on-call. Cấu hình có thể nằm trong Git, giao diện quản trị, Terraform, rule files hoặc API. Nếu thiếu inventory, các vấn đề thường gặp gồm:

- Không biết alert nào đang thực sự gửi page tới đội trực.
- Hai rule khác tên cùng phát hiện một triệu chứng và tạo notification trùng.
- Alert vẫn route tới đội hoặc receiver đã ngừng hoạt động.
- Rule không còn phù hợp sau khi service, metric, label hoặc SLO thay đổi.
- Notification thiếu runbook, dashboard hoặc owner.
- Không ai biết cảnh báo có được kiểm thử sau lần thay đổi gần nhất hay không.
- Cảnh báo cũ vẫn tồn tại dù service đã bị xóa hoặc chuyển ownership.
- Không phát hiện khoảng trống: service quan trọng không có alert cho SLI/SLO hoặc dependency chính.

Inventory hỗ trợ cả vận hành hằng ngày lẫn quản trị: onboarding đội mới, audit, incident review, migration nền tảng, thay đổi tổ chức và lập kế hoạch cải thiện chất lượng cảnh báo.

## 2. Xác định phạm vi của danh mục

Trước khi thu thập, xác định những đối tượng nào được quản lý. Một inventory có thể bao gồm:

| Đối tượng | Ví dụ | Có nên quản lý? |
|---|---|---|
| Alert rule | `CheckoutHigh5xxRate`, `KubernetesNodeNotReady` | Có, là đơn vị chính |
| SLI/SLO alert | Error budget burn, availability violation | Có, liên kết tới SLO tương ứng |
| Synthetic alert | Login transaction failed, API probe unavailable | Có, ghi rõ probe location và owner |
| Dependency alert | Database timeout, provider quota exhausted | Có, ghi dependency owner và caller services |
| Telemetry alert | Scrape failure, no data, evaluator error | Có, ghi owner của pipeline quan sát |
| Notification policy/route | Route theo team, severity, region | Nên liên kết để hiểu đường gửi |
| Receiver/contact point | Pager, email, chat, webhook | Nên tham chiếu, tránh lưu credential |
| Silence/maintenance policy | Silence theo node hoặc cửa sổ bảo trì | Quản lý ở inventory hoặc danh mục liên quan |
| Dashboard/runbook | Bằng chứng và hướng dẫn xử lý | Lưu liên kết và trạng thái kiểm tra |

Chọn đơn vị inventory nhất quán. Thông thường mỗi alert rule hoặc nhóm rule có cùng mục đích là một bản ghi; alert instances phát sinh theo labels không phải từng bản ghi inventory riêng. Notification route và receiver có thể nằm ở bảng liên kết riêng nhưng phải truy ngược được từ alert.

Phạm vi cần nêu rõ môi trường nào được bao phủ: production, staging, development, từng cluster/region hay toàn tổ chức. Không trộn alert thử nghiệm với alert production mà không có trường phân biệt.

## 3. Các trường thông tin tối thiểu

Mỗi bản ghi cần đủ thông tin để người khác hiểu và chịu trách nhiệm cho cảnh báo mà không phải hỏi tác giả ban đầu.

| Trường | Ý nghĩa | Ví dụ |
|---|---|---|
| Alert ID/name | Định danh ổn định | `CheckoutHigh5xxRate` |
| Description/purpose | Rủi ro hoặc triệu chứng được phát hiện | Tỷ lệ HTTP 5xx của checkout vượt ngưỡng |
| Service/component | Phạm vi nghiệp vụ hoặc hạ tầng | `checkout`, `payment-gateway` |
| Environment/scope | Môi trường, region, cluster hoặc namespace | `production`, `ap-southeast-1` |
| Owner team | Đội chịu trách nhiệm xử lý | `commerce-platform` |
| Backup/escalation owner | Đội/người tiếp nhận khi owner không phản hồi | `central-sre-oncall` |
| Severity | Mức phản ứng | `page`, `warning`, `ticket`, `info` |
| Signal/SLI | Metric hoặc SLI mà rule sử dụng | HTTP 5xx ratio, availability SLI |
| Threshold/condition | Biểu thức, ngưỡng, cửa sổ và thời gian duy trì | `> 5% for 3m` trên cửa sổ 5m |
| Evaluation source | Nơi rule được lưu và đánh giá | Prometheus, Grafana-managed, Mimir ruler |
| Route/receiver | Đường notification | `commerce-oncall` |
| Runbook/dashboard | Tài liệu xử lý và bằng chứng | URL nội bộ đã kiểm tra |
| Created/updated | Thời điểm tạo và thay đổi gần nhất | Ngày, phiên bản hoặc commit |
| Last reviewed/next review | Lần rà soát gần nhất và hạn kế tiếp | 2026-12-01 / 2027-03-01 |
| Test status | Kết quả kiểm thử rule và delivery | Pass, fail, not tested |
| Lifecycle state | Trạng thái quản lý | Proposed, active, deprecated, retired |

Không lưu token, mật khẩu, webhook secret hoặc thông tin xác thực trong inventory. Chỉ lưu tên/reference của secret hoặc integration theo quy định bảo mật.

## 4. Mở rộng metadata để phục vụ quyết định

Ngoài trường tối thiểu, các thuộc tính sau giúp đánh giá chất lượng và mức ưu tiên:

- **User impact:** nhóm người dùng, luồng nghiệp vụ hoặc mức độ gián đoạn có thể xảy ra.
- **SLO/error budget:** SLO được bảo vệ, burn-rate window và mức tiêu thụ budget liên quan.
- **Actionability:** người nhận cần làm gì khi page; nếu không có hành động thì vì sao vẫn cần cảnh báo?
- **Expected frequency:** tần suất firing bình thường hoặc baseline theo mùa vụ.
- **Noise metrics:** số lần firing, số page, số lần false positive, số lần không có hành động.
- **Dependency map:** upstream/downstream liên quan và các alert có thể cùng firing.
- **Maintenance behavior:** alert nào được silence trong bảo trì và alert nào phải tiếp tục hoạt động.
- **Data quality:** metric source, scrape coverage, no-data behavior và độ tin cậy.
- **Change reference:** PR, commit, ticket hoặc change record liên quan.
- **Exception/expiry:** lý do ngoại lệ và ngày cần xem xét lại.

Không yêu cầu mọi alert có tất cả metadata nâng cao ngay từ đầu. Bắt đầu với các trường giúp tìm owner, hiểu điều kiện và thực hiện hành động; bổ sung dần theo mức quan trọng và rủi ro.

## 5. Ví dụ bản ghi trong inventory

Ví dụ một bản ghi dạng YAML để minh họa cấu trúc:

```yaml
id: checkout-high-5xx-rate
name: CheckoutHigh5xxRate
purpose: Detect sustained HTTP 5xx increase in checkout
service: checkout
component: checkout-api
environment: production
scope:
  region: ap-southeast-1
owner:
  team: commerce-platform
  escalation: central-sre-oncall
severity: page
signal:
  metric: http_requests_total
  sli: checkout-success-rate
condition:
  query_window: 5m
  threshold: "5xx_ratio > 0.05"
  pending_for: 3m
evaluation:
  managed_by: prometheus
  rule_group: checkout-service-alerts
notification:
  route: commerce-oncall
  receiver_ref: pager-commerce-prod
links:
  runbook: https://runbooks.example.invalid/checkout-5xx
  dashboard: https://monitoring.example.invalid/d/checkout
lifecycle:
  state: active
  created_at: 2026-06-01
  updated_at: 2026-11-15
  last_reviewed_at: 2026-09-01
  next_review_at: 2026-12-01
  test_status: passed
```

Đây là ví dụ schema inventory nội bộ, không phải định dạng bắt buộc của Prometheus hoặc Grafana. Các URL, tên team và receiver chỉ minh họa. Khi triển khai thực tế, dùng định danh service/owner chuẩn của tổ chức và tham chiếu tới nguồn cấu hình thật.

## 6. Tạo inventory từ nhiều nguồn cấu hình

Inventory ban đầu thường được tổng hợp từ nhiều hệ thống:

1. **Rule repositories:** Prometheus rule files, Grafana provisioning, Terraform và GitOps manifests.
2. **Alerting APIs:** Grafana Alerting API, Prometheus/Alertmanager hoặc ruler API của backend.
3. **Cloud monitoring:** alert policies của cloud provider và dịch vụ managed.
4. **Kubernetes:** operator resources, monitoring CRDs và rule groups.
5. **On-call platform:** schedules, escalation policies, teams và service ownership.
6. **Service catalog:** service ID, owner, criticality, environment và dependency map.
7. **Incident history:** alert nào thực sự đã page, được ACK, gây incident hoặc bị đánh dấu noisy.

Khi nhập dữ liệu, giữ lại source reference để biết bản ghi lấy từ đâu. Nếu hai nguồn có cấu hình khác nhau, không tự chọn một bản làm đúng; ghi nhận conflict để owner xác minh.

### Phân biệt cấu hình mong muốn và trạng thái đang chạy

Git repository có thể mô tả rule mong muốn, nhưng evaluator đang chạy có thể chưa tải phiên bản mới. Ngược lại, rule tạo thủ công trên UI có thể không có trong Git. Vì vậy nên lưu hai khía cạnh:

- **Declared state:** cấu hình trong source of truth như Git, Terraform hoặc provisioning.
- **Observed state:** rule/evaluator/route đang tồn tại và hoạt động trên hệ thống.

Rà soát cần phát hiện drift giữa hai trạng thái. Một rule được khai báo nhưng không được load không bảo vệ dịch vụ; một rule chỉ tồn tại trên UI nhưng không có quản lý thay đổi có thể biến mất sau migration hoặc restore.

## 7. Phân loại và ưu tiên cảnh báo

Không phải mọi alert đều có cùng mức độ quan trọng. Phân loại dựa trên tác động và hành động:

| Mức | Khi dùng | Kênh thường phù hợp | Kỳ vọng phản ứng |
|---|---|---|---|
| Page/P1-P2 | User impact nghiêm trọng, SLO burn nhanh hoặc rủi ro cần phản ứng ngoài giờ | Pager/on-call | ACK và hành động theo response target |
| Warning | Suy giảm có thể tiến triển hoặc giảm redundancy nhưng chưa cần gọi người ngay | Chat/on-call queue/ticket | Điều tra trong thời hạn đã định |
| Ticket | Công việc cần xử lý nhưng không khẩn cấp | Issue tracker/work queue | Xử lý theo backlog và SLA |
| Info | Thông tin trạng thái, thay đổi hoặc sự kiện không cần phản ứng | Dashboard/event log | Theo dõi, không tạo gián đoạn |

Severity phải gắn với policy thực tế của tổ chức. Không dùng `critical` chỉ vì metric vượt ngưỡng lớn; hãy xem user impact, khả năng workaround, độ lan rộng, thời gian và error budget.

Inventory cần ghi lý do chọn severity và ai phê duyệt ngoại lệ. Nếu một cảnh báo chuyển từ page xuống warning, ghi lại bằng chứng và thời điểm để tránh giảm mức độ chỉ vì page gây phiền.

## 8. Vòng đời của một alert trong inventory

Quản lý alert như một tài sản có vòng đời:

```mermaid
flowchart TD
    A[Proposed] --> B[Reviewed and tested]
    B --> C[Active]
    C --> D[Periodic review]
    D --> C
    D --> E[Deprecated]
    E --> F[Retired]
    C --> G[Incident / rule change]
    G --> D
```

Các trạng thái nên được định nghĩa rõ:

- **Proposed:** mới đề xuất, chưa gửi page production.
- **Reviewed:** owner, severity, query, route và runbook đã được kiểm tra.
- **Active:** được evaluator tải và có notification path hoạt động.
- **Deprecated:** không nên tạo mới hoặc mở rộng; đang chờ thay thế/ngừng.
- **Retired:** rule đã được disable/xóa có kiểm soát, lịch sử và lý do vẫn được lưu.
- **Exception:** tạm thời chưa đáp ứng tiêu chuẩn, có owner, lý do và ngày hết hạn.

Không xóa bản ghi retired ngay lập tức. Lịch sử giúp audit, hiểu incident cũ và tránh tạo lại rule trùng. Cần lưu ai quyết định retire, khi nào, rule thay thế là gì và cách rollback nếu phát hiện khoảng trống.

## 9. Lịch rà soát định kỳ theo mức rủi ro

Một lịch cố định cho mọi alert thường không hiệu quả. Cảnh báo page cho luồng thanh toán cần được xem thường xuyên hơn một alert info của môi trường thử nghiệm. Có thể bắt đầu với nhịp tham khảo:

| Nhóm | Chu kỳ gợi ý | Nội dung rà soát |
|---|---|---|
| Page cho dịch vụ critical/SLO quan trọng | Hàng tháng | Firing history, false positive, missed incident, route, ACK, runbook, SLO alignment |
| Warning ảnh hưởng capacity/redundancy | Hàng quý | Threshold, xu hướng, owner, hành động và noise |
| Ticket/Info | Mỗi 6 tháng | Còn cần thiết không, có thể chuyển thành dashboard/event không |
| Dependency/global platform alerts | Hàng tháng hoặc sau incident lớn | Blast radius, failover, shared quota, owner và escalation |
| Telemetry/evaluator/notification pipeline | Hàng tháng | No-data, evaluation failures, delivery failures, fallback path |
| Alert mới hoặc vừa thay đổi | Sau 1-2 tuần vận hành | Kiểm tra firing thực tế, chất lượng query và nội dung notification |
| Alert có ngoại lệ | Trước ngày hết hạn | Xác nhận ngoại lệ còn cần thiết, gia hạn có phê duyệt hoặc khắc phục |

Chu kỳ trên là điểm khởi đầu. Tổ chức cần điều chỉnh theo criticality, tốc độ thay đổi, incident frequency, yêu cầu audit và năng lực đội. Một alert có false positive liên tục hoặc vừa gây missed incident cần được rà soát ngay, không chờ tới lịch định kỳ.

## 10. Các sự kiện kích hoạt review ngoài lịch

Rà soát theo sự kiện (event-driven review) thường phát hiện drift nhanh hơn lịch cố định. Tạo review khi có:

- Incident hoặc near miss liên quan tới alert.
- Service owner, team, lịch trực hoặc escalation policy thay đổi.
- SLO, user journey, criticality hoặc business hours thay đổi.
- Metric name, label schema, instrumentation hoặc scrape interval thay đổi.
- Deployment chuyển evaluator, data source hoặc nền tảng alerting.
- Service được tách/gộp, chuyển region hoặc thay đổi dependency.
- Receiver, webhook, contact point hoặc notification channel đổi.
- Runbook/dashboard bị di chuyển, xóa hoặc thay quyền truy cập.
- Cảnh báo không firing trong thời gian dài dù điều kiện được cho là có thể xảy ra.
- Cảnh báo firing thường xuyên nhưng không tạo hành động có ích.
- Có thay đổi lớn về traffic, seasonality, capacity hoặc quota.

Sau incident, rà soát cả alert đã firing và alert lẽ ra phải firing nhưng không xuất hiện. Khoảng trống phát hiện thường quan trọng hơn việc chỉ điều chỉnh ngưỡng của alert đang gây nhiễu.

## 11. Quy trình một buổi alert review

Một buổi review hiệu quả nên dựa trên dữ liệu và kết thúc bằng quyết định có owner:

1. **Chuẩn bị:** lấy inventory, firing history, page count, incident links, change history và review actions còn mở.
2. **Xác nhận phạm vi:** chọn service/team/alert group và khoảng thời gian.
3. **Kiểm tra ownership:** owner, backup, route, receiver và lịch trực còn đúng không?
4. **Đánh giá tín hiệu:** metric/SLI/SLO, threshold, window, `for`, baseline và data quality còn phù hợp không?
5. **Đánh giá hành động:** người nhận có biết phải làm gì? Alert có dẫn tới mitigation hoặc phát hiện rủi ro hữu ích không?
6. **Đánh giá nhiễu:** số page, duplicate, false positive, auto-resolve, flapping và silence.
7. **Kiểm tra bằng chứng:** runbook/dashboard/query có mở được và tái tạo được điều kiện không?
8. **Quyết định:** giữ nguyên, sửa, gộp, tách, hạ severity, nâng severity, thay owner hoặc retire.
9. **Giao việc:** đặt owner, due date, mức ưu tiên và cách xác minh hoàn tất.
10. **Cập nhật inventory:** ghi ngày review, quyết định, bằng chứng và review kế tiếp.

Không kết thúc buổi review bằng một danh sách nhận xét không có người chịu trách nhiệm. Mỗi thay đổi cần có ticket/PR hoặc change record để theo dõi tới khi triển khai và xác minh.

## 12. Những câu hỏi cần trả lời cho từng alert

### Mục đích và tính hành động

- Alert bảo vệ user journey, SLO, capacity hay dependency nào?
- Khi firing, người trực có hành động cụ thể không?
- Có bằng chứng cho thấy alert phát hiện sự cố trước khi người dùng báo không?
- Alert có thể chuyển thành dashboard hoặc ticket nếu không cần phản ứng ngay không?

### Chất lượng rule và dữ liệu

- Query còn đúng với metric và labels hiện tại không?
- Counter có được xử lý bằng `rate()`/`increase()` đúng cách không?
- Có đủ mẫu, xử lý no-data và mẫu số bằng 0 không?
- Threshold có còn phù hợp với SLO, seasonality và traffic không?
- Có alert flapping, duplicate hoặc cardinality quá cao không?

### Ownership và notification

- Team owner và escalation fallback còn đúng không?
- Receiver và lịch trực có người ACK không?
- Notification có summary, observed value, scope, dashboard và runbook không?
- Silence/inhibition có thể che một alert độc lập không?

### Kiểm thử và vòng đời

- Lần cuối rule và notification được test là khi nào?
- Có test firing, resolved, no-data và receiver failure không?
- Alert có phụ thuộc service đã bị retire hoặc metric đã đổi tên không?
- Có quyết định retire hoặc thay thế rule không còn giá trị không?

## 13. Chỉ số dùng để đánh giá danh mục

Không chỉ đếm số alert. Theo dõi cả coverage, chất lượng và chi phí vận hành:

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Inventory coverage | Tỷ lệ service critical có alert/SLO owner được đăng ký | Tìm dịch vụ chưa được bảo vệ |
| Ownership completeness | Tỷ lệ alert có owner và escalation fallback hợp lệ | Tìm alert mồ côi hoặc route sai |
| Review freshness | Tỷ lệ alert được review đúng hạn | Theo dõi nợ quản trị |
| Runbook coverage | Tỷ lệ page alert có runbook hợp lệ | Cải thiện khả năng phản ứng |
| Test coverage | Tỷ lệ alert quan trọng được test firing/delivery gần đây | Tìm alert chưa được kiểm chứng |
| Actionable page ratio | Tỷ lệ page dẫn tới hành động hoặc phát hiện sự cố có ích | Đánh giá chất lượng page |
| False-positive rate | Tỷ lệ firing không cần hành động | Giảm nhiễu |
| Duplicate notification rate | Số notification trùng trên cùng incident | Cải thiện grouping/inhibition |
| No-ACK/escalation rate | Tỷ lệ page không được ACK đúng hạn | Kiểm tra route và lịch trực |
| Missed detection | Incident không có alert phù hợp | Tìm khoảng trống tín hiệu |
| Retired/stale rules | Rule không còn được dùng hoặc không có owner | Dọn vòng đời có kiểm soát |

Định nghĩa tử số, mẫu số và nguồn dữ liệu cho từng KPI. Ví dụ, actionable page ratio cần quy tắc xác định “hành động có ích”; không nên tự động coi mọi page không mở incident là false positive vì một số cảnh báo giúp ngăn sự cố trước khi xảy ra.

Không tối ưu KPI bằng cách giảm số alert đơn thuần. Số page giảm nhưng missed detection tăng là dấu hiệu xấu. Luôn đọc chỉ số cùng incident review và phản hồi của on-call.

## 14. Tìm cảnh báo lỗi thời, trùng và không còn tác dụng

Một số dấu hiệu giúp phát hiện bản ghi cần xem xét:

- Alert không firing trong nhiều tháng dù điều kiện có thể xảy ra, và chưa có test xác nhận.
- Rule truy vấn metric hoặc label đã bị xóa/đổi tên.
- Owner team, service hoặc receiver không tồn tại.
- Alert trùng cùng metric, threshold, scope và hành động.
- Page thường xuyên được silence mà không có lý do hoặc thời hạn rõ.
- Alert luôn firing nhưng người nhận không có hành động khả thi.
- Alert tự resolve khi series biến mất, khiến trạng thái được hiểu nhầm là phục hồi.
- Dashboard/runbook không truy cập được hoặc hướng dẫn không còn đúng.
- Rule tồn tại trong Git nhưng không được evaluator load, hoặc chỉ có trên UI mà không có source of truth.

Không retire một alert chỉ vì nó hiếm khi firing. Một cảnh báo cho sự cố hiếm nhưng có tác động rất lớn có thể vẫn cần thiết. Thay vào đó, kiểm thử rule bằng dữ liệu tổng hợp hoặc rule unit test, xác minh telemetry và giữ bằng chứng rằng nó có thể phát hiện điều kiện mục tiêu.

## 15. Quyết định giữ, sửa, gộp hoặc retire

| Quyết định | Khi phù hợp | Điều kiện trước khi hoàn tất |
|---|---|---|
| Keep | Rule còn đúng, hữu ích và được kiểm thử | Xác nhận owner, route, runbook và review date |
| Tune | Threshold/window/labels/annotations cần điều chỉnh | Có dữ liệu hỗ trợ, test trước/sau và theo dõi tác động |
| Merge/group | Nhiều alert cùng phản ánh một nguyên nhân hoặc cần chung notification | Không làm mất scope, owner hoặc tín hiệu độc lập |
| Split | Một rule gom nhiều service/region có owner hoặc hành động khác nhau | Có route và runbook riêng cho từng phạm vi |
| Reassign | Ownership hoặc on-call thay đổi | Owner mới ACK, route và escalation được test |
| Downgrade | Tác động thấp hơn hoặc không cần page | Có bằng chứng và phê duyệt theo policy |
| Upgrade | Rủi ro/user impact cao hơn đánh giá trước | Xác nhận severity, receiver và response target |
| Retire | Service/metric không còn tồn tại hoặc alert được thay thế | Disable có kiểm soát, xác nhận không tạo gap và lưu lịch sử |

Khi gộp hoặc retire, kiểm tra inhibition, grouping và notification policy để tránh alert khác bị chặn ngoài ý muốn. Khi thay thế rule, chạy song song có kiểm soát hoặc dùng test receiver để xác nhận rule mới trước khi disable rule cũ.

## 16. Ví dụ lịch rà soát theo tháng và quý

Một lịch tham khảo cho đội vận hành:

| Thời điểm | Hoạt động | Người tham gia | Đầu ra |
|---|---|---|---|
| Hàng tuần | Xem page nổi bật, alert flapping và no-ACK | On-call lead | Danh sách vấn đề cần xử lý ngay |
| Đầu mỗi tháng | Review toàn bộ P1/P2, SLO và dependency alerts | Service owner, SRE, platform | Quyết định tune/keep, action items |
| Giữa mỗi tháng | Kiểm tra receiver, escalation, runbook và test delivery | On-call/platform | Kết quả test và route fixes |
| Cuối mỗi quý | Review warning/ticket, stale rules, coverage và KPI | Alert governance group | Danh mục cập nhật và backlog cải tiến |
| Sau incident lớn | Post-incident alert review | IC, service/dependency owners | Gap/noise analysis, change records |
| Khi owner hoặc platform đổi | Event-driven ownership review | Owner cũ/mới, platform | Handoff và route xác nhận |

Lịch này cần được đồng bộ với lịch trực và năng lực đội. Nếu số alert lớn, chia review theo service domain hoặc criticality; không cần họp toàn tổ chức để duyệt từng rule nhỏ.

## 17. Quản lý action item và bằng chứng review

Mỗi quyết định review nên tạo một bản ghi hành động có:

- ID alert và service liên quan.
- Vấn đề quan sát được và bằng chứng (page history, query, incident, test).
- Quyết định: keep, tune, merge, split, reassign hoặc retire.
- Người chịu trách nhiệm và người phê duyệt nếu cần.
- Due date và mức ưu tiên.
- PR/ticket/change record liên quan.
- Tiêu chí hoàn thành: query test, notification test, owner ACK hoặc KPI thay đổi.
- Ngày xác minh sau triển khai và ngày review tiếp theo.

Không đánh dấu action item hoàn tất chỉ vì PR đã merge. Cần xác minh rule được evaluator load, alert state đúng và notification tới đúng receiver. Nếu thay đổi threshold, theo dõi false positive và missed detection sau rollout.

## 18. Quy trình thay đổi alert an toàn

Khi review dẫn tới chỉnh sửa rule:

1. Xác nhận source of truth và owner của rule.
2. Lưu cấu hình hiện tại và lý do thay đổi.
3. Kiểm tra tác động lên SLO, grouping, inhibition, route và receiver.
4. Sửa trong Git/provisioning/API theo quy trình của nền tảng.
5. Chạy lint/unit test hoặc rule validation phù hợp.
6. Test bằng dữ liệu đại diện và tình huống firing/resolved/no-data.
7. Dùng staging/canary hoặc receiver thử nghiệm nếu thay đổi có rủi ro.
8. Deploy production và xác nhận evaluator đã load phiên bản mới.
9. Gửi test notification được phê duyệt và xác minh ACK/delivery.
10. Cập nhật inventory, change reference, review date và rollback plan.

Nếu thay đổi làm giảm mức bảo vệ, ví dụ tăng threshold hoặc kéo dài `for`, phải ghi rõ rủi ro và có người phê duyệt phù hợp. Không chỉnh rule trực tiếp trên production chỉ để làm page im lặng mà không có review record.

## 19. Ví dụ: review một alert gây nhiễu

Giả sử `CheckoutHigh5xxRate` page 18 lần trong một tháng. Review cho thấy phần lớn page xảy ra trong vài phút khi traffic thấp; chỉ 2 lần trùng với incident thực tế.

Nhóm review kiểm tra:

1. Numerator/denominator có cùng labels và cửa sổ không?
2. Tỷ lệ có được tính khi chỉ có vài request không?
3. Alert có `for` phù hợp với thời gian spike ngắn không?
4. Error ratio có được so với SLO và burn rate không?
5. Các endpoint có đặc tính traffic khác nhau có đang bị gộp không?
6. Runbook có giúp phân biệt lỗi nghiệp vụ và lỗi dependency không?

Quyết định có thể là thêm minimum traffic, tách endpoint có SLO khác nhau, dùng multi-window burn-rate alert và chuyển một anomaly không ảnh hưởng người dùng thành warning. Sau thay đổi, chạy unit test với traffic thấp/cao và kiểm tra notification; theo dõi ít nhất một chu kỳ review để bảo đảm page giảm mà không tăng missed incident.

## 20. Ví dụ: phát hiện khoảng trống trong inventory

Một service `identity` có ba region và là dependency cho login của nhiều sản phẩm. Inventory hiện có alert node và pod nhưng không có service-level SLI cho login success, cũng không có cảnh báo khi identity provider dùng chung không truy cập được.

Review phát hiện:

- Coverage hạ tầng có nhưng coverage user journey thiếu.
- Không có alert cho token issuance latency và success ratio.
- Owner của dependency global chưa được ghi trong inventory.
- Runbook chỉ hướng dẫn restart pod, không có bước kiểm tra shared dependency hoặc failover.

Action items:

- Service owner định nghĩa login SLI và ngưỡng SLO.
- Dependency owner bổ sung availability/latency alert cho provider.
- SRE kiểm tra route, grouping và incident correlation giữa các region.
- On-call diễn tập notification và runbook.
- Inventory cập nhật owner, SLI, route, test status và review date sau khi triển khai.

Ví dụ cho thấy inventory không chỉ giúp làm sạch alert hiện có; nó còn phát hiện những dịch vụ quan trọng chưa có cảnh báo phù hợp.

## 21. Checklist vận hành alert inventory

### Khi tạo bản ghi mới

- [ ] Alert có ID/name ổn định và purpose rõ ràng.
- [ ] Service, environment, scope và dependency được xác định.
- [ ] Owner chính và escalation fallback đã xác nhận.
- [ ] Severity gắn với impact và hành động.
- [ ] Metric/SLI, threshold, query window và `for` được ghi.
- [ ] Evaluation source và Alertmanager/notification path được xác định.
- [ ] Dashboard, runbook và test evidence có liên kết.
- [ ] Lifecycle state, created/updated và review date được đặt.
- [ ] Không lưu secret hoặc dữ liệu cá nhân trong inventory.

### Trong kỳ review

- [ ] Rule còn được evaluator load và dữ liệu đầu vào còn hợp lệ.
- [ ] Threshold/baseline còn phù hợp với SLO và traffic hiện tại.
- [ ] Page history, false positive, duplicate và missed incident được xem xét.
- [ ] Owner, receiver, lịch trực và escalation còn đúng.
- [ ] Runbook/dashboard mở được với quyền của đội trực.
- [ ] Firing, resolved, no-data và notification delivery đã được kiểm tra.
- [ ] Alert lỗi thời/trùng có quyết định và kế hoạch xử lý.
- [ ] Action items có owner, due date và tiêu chí hoàn thành.
- [ ] Inventory và next review date được cập nhật.

## 22. Đo mức trưởng thành của quy trình review

Có thể đánh giá theo các mức sau:

| Mức | Đặc điểm |
|---|---|
| 1 — Ad hoc | Alert nằm rải rác, không có owner hoặc lịch review thống nhất |
| 2 — Cataloged | Có inventory cơ bản, service/team/severity và route được ghi nhận |
| 3 — Reviewed | Có lịch review theo criticality, runbook/test evidence và action tracking |
| 4 — Measured | Theo dõi noise, coverage, ownership completeness, review freshness và missed detection |
| 5 — Continuous | Inventory đồng bộ với source of truth, review theo sự kiện, drift và stale rules được phát hiện tự động |

Không cần đạt mức cao nhất ngay. Bắt đầu bằng cách lập inventory cho các page alerts và service critical, sau đó mở rộng sang warning, dependency, telemetry và các rule ít quan trọng hơn.

## 23. Quy trình duy trì liên tục

Một chu trình đơn giản có thể vận hành lâu dài:

1. **Discover:** thu thập alert từ source of truth và hệ thống đang chạy.
2. **Register:** tạo/cập nhật bản ghi owner, purpose, severity, route, runbook và test status.
3. **Review:** rà soát theo chu kỳ và sự kiện thay đổi.
4. **Decide:** keep, tune, merge, split, reassign hoặc retire.
5. **Change:** thực hiện qua quy trình version control/provisioning có kiểm thử.
6. **Verify:** xác nhận evaluation, state, delivery và hành động của người trực.
7. **Measure:** cập nhật KPI, action items và ngày review tiếp theo.

Danh mục cảnh báo là một phần của vận hành dịch vụ, không phải tài liệu được tạo một lần rồi để quên. Khi mỗi alert có mục đích, owner, bằng chứng, route, runbook và lịch rà soát rõ ràng, tổ chức có thể phát hiện cảnh báo lỗi thời, giảm nhiễu, tìm khoảng trống bảo vệ và duy trì khả năng phản ứng khi dịch vụ hoặc đội ngũ thay đổi.
