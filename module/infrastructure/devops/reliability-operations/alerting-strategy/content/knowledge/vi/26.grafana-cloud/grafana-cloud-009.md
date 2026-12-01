# Tránh nhân đôi quy tắc và trách nhiệm khi dùng nhiều nền tảng

Một tổ chức có thể đồng thời dùng Prometheus và Alertmanager, Grafana Cloud, dịch vụ giám sát của nhà cung cấp cloud, nền tảng APM và hệ thống incident management. Mỗi nền tảng có thể thu thập cùng một metric, đánh giá cùng một điều kiện và gửi thông báo tới cùng một đội trực. Nếu không có ranh giới sở hữu rõ ràng, một sự cố có thể tạo ra hai hoặc ba page giống nhau; ngược lại, mỗi đội có thể nghĩ nền tảng khác đang chịu trách nhiệm và không ai xử lý.

Trong DEVOPS_ALERTING_STRATEGY, nhiều nền tảng cần phối hợp quanh cùng mục tiêu: cảnh báo có thể hành động dựa trên sức khỏe dịch vụ, SLO và tác động tới người dùng. Bài học này hướng dẫn cách tránh định nghĩa trùng, xác lập nguồn sự thật cho từng rule, thống nhất metadata, phân định owner giữa đội dịch vụ và đội nền tảng, thiết kế deduplication xuyên hệ thống và chuyển đổi nền tảng an toàn. Mục tiêu là một điều kiện vận hành có một chủ sở hữu chịu trách nhiệm và một luồng page được kiểm soát, dù dữ liệu có thể được quan sát ở nhiều nơi.

## Kết quả cần đạt

Sau bài học, bạn có thể:

- Nhận diện rule trùng giữa Prometheus/Alertmanager, Grafana Cloud và các nền tảng giám sát khác.
- Phân biệt việc thu thập hoặc hiển thị cùng metric với việc đánh giá cùng điều kiện cảnh báo.
- Chọn một nguồn định nghĩa có thẩm quyền cho mỗi alert condition.
- Xác định owner của rule, owner dịch vụ, owner nền tảng và người nhận page.
- Chuẩn hóa labels, severity, routing và khóa tương quan để hỗ trợ grouping/deduplication.
- Hiểu vì sao deduplication trong một nền tảng không tự động loại bỏ notification trùng từ nền tảng khác.
- Chọn nền tảng phù hợp cho từng loại rule và tránh hai hệ thống cùng page.
- Lập kế hoạch migration, shadow mode, cutover và rollback có kiểm soát.
- Kiểm tra coverage, notification delivery và trách nhiệm sau khi thay đổi nền tảng.

## 1. Vì sao nhiều nền tảng dễ tạo cảnh báo trùng?

### Một tín hiệu có thể được đánh giá ở nhiều nơi

Ví dụ, metric tỷ lệ HTTP 5xx của checkout được scrape vào Prometheus. Grafana Cloud cũng nhận metric đó qua remote write hoặc integration. Đội dịch vụ tạo rule CheckoutHighErrorRatio trong Prometheus; đội observability lại tạo một Grafana-managed alert rule với cùng ngưỡng. Cả hai gửi page tới lịch trực Commerce.

Khi tỷ lệ lỗi vượt ngưỡng, hai rule độc lập cùng firing. Mỗi nền tảng có fingerprint, lịch sử trạng thái và notification policy riêng. Việc Alertmanager deduplicate notification của chính nó không có nghĩa Grafana Cloud sẽ biết notification kia đã được gửi.

### Các dạng trùng thường gặp

| Dạng trùng | Ví dụ | Hậu quả |
|---|---|---|
| Trùng rule | Cùng SLI và threshold được khai báo ở Prometheus và Grafana Cloud | Hai alert độc lập cùng firing |
| Trùng nguồn notification | Một alert được gửi tới hai integration cùng page một người | Người trực nhận nhiều page |
| Trùng owner | Hai đội cùng nghĩ mình phải xử lý một alert | Công việc bị đùn đẩy hoặc xử lý song song |
| Trùng escalation | Hai nền tảng có timer gọi primary rồi secondary | Người trực bị gọi lặp, escalation không nhất quán |
| Trùng dashboard và alert logic | Dashboard có threshold riêng, alert rule có threshold khác | Người trực không biết con số nào là chuẩn |
| Trùng migration | Rule cũ chưa tắt sau khi rule mới đã page | Hai luồng cảnh báo tồn tại lâu dài |
| Trùng sự kiện gốc và triệu chứng | Cloud provider báo database unavailable, service platform báo hàng loạt API timeout | Nhiều page cho cùng một nguyên nhân |

### Nhiều nền tảng quan sát không nhất thiết là sai

Cùng một metric có thể được gửi tới nhiều nơi để lưu trữ, truy vấn, trực quan hóa hoặc phân tích dài hạn. Dashboard ở Grafana Cloud và Prometheus có thể cùng hiển thị một SLI mà không gây vấn đề. Rủi ro xuất hiện khi nhiều hệ thống cùng đánh giá một điều kiện và đều có quyền gửi page mà không có quy tắc phối hợp.

Hãy phân biệt:

- **Nhiều nơi thu thập dữ liệu:** có thể cần cho resilience, retention hoặc phân tích.
- **Nhiều nơi hiển thị dữ liệu:** có thể giúp đội dùng công cụ phù hợp.
- **Nhiều nơi định nghĩa cùng một alert condition:** cần chủ sở hữu và nguồn sự thật rõ ràng.
- **Nhiều nơi gửi page cho cùng một incident:** cần deduplication hoặc một paging authority duy nhất.

## 2. Lập bản đồ nền tảng và luồng cảnh báo hiện tại

Trước khi thay đổi, liệt kê các hệ thống đang tham gia:

- Nơi thu thập metric, log, trace và event.
- Nơi lưu recording rules hoặc metric transformation.
- Nơi định nghĩa alert rules.
- Nơi group, route, inhibit hoặc silence alert.
- Nơi gửi push, voice, chat, email hoặc ticket.
- Nơi quản lý lịch trực, acknowledgement và escalation.
- Nơi lưu incident, postmortem và audit history.

Với từng alert quan trọng, ghi lại đường đi từ nguồn dữ liệu đến người nhận:

~~~text
Metric source
  -> Rule evaluator
  -> Alert aggregation / routing
  -> Notification integration
  -> On-call schedule / incident platform
  -> Responder acknowledgement
~~~

Một dịch vụ có thể có nhiều đường đi. Ví dụ, Prometheus gửi tới Alertmanager rồi tới PagerDuty; Grafana Cloud cũng gửi trực tiếp tới cùng PagerDuty; cloud provider gửi qua webhook tới incident management. Cần vẽ cả các đường đi này để biết page nào được tạo từ rule nào.

### Tạo inventory cho từng điều kiện cảnh báo

Inventory nên ghi:

| Trường | Câu hỏi |
|---|---|
| Canonical alert ID | Điều kiện này có định danh chuẩn nào trong tổ chức? |
| Alert name | Tên rule trên từng nền tảng là gì? |
| Service / SLI | Mục tiêu dịch vụ hoặc hành trình nào được bảo vệ? |
| Source metrics | Dữ liệu đến từ exporter, cloud integration hay event nào? |
| Evaluator | Nền tảng nào thực sự đánh giá điều kiện? |
| Source of truth | File/repository hoặc nơi cấu hình có thẩm quyền là đâu? |
| Paging authority | Hệ thống nào có quyền gửi page? |
| Owner | Ai sửa rule và ai chịu trách nhiệm về dịch vụ? |
| Receiver | Team, schedule hoặc incident queue nào nhận alert? |
| Duplicate candidates | Có rule tương tự ở nền tảng khác không? |
| Runbook / dashboard | Người trực xem bằng chứng và hành động ở đâu? |
| Lifecycle | Active, shadow, migration, deprecated hay disabled? |

Không cần bắt đầu bằng việc xóa rule. Trước hết hãy hiểu rule nào đang hoạt động, nơi nào đang gửi notification và ai đang chịu trách nhiệm.

## 3. Chọn source of truth cho mỗi alert condition

### Một điều kiện cần một định nghĩa có thẩm quyền

Source of truth là nơi mà tổ chức coi là định nghĩa chuẩn của alert condition, gồm biểu thức, ngưỡng, thời gian xác nhận, severity và metadata. Các nền tảng khác có thể nhận dữ liệu hoặc hiển thị trạng thái, nhưng không tự ý tạo bản sao có quyền page nếu chưa được giao.

Một số lựa chọn phổ biến:

| Nơi định nghĩa | Phù hợp khi | Cần lưu ý |
|---|---|---|
| Git-managed Prometheus rules | Rule cần review, version control, promtool và triển khai theo pipeline | Cần quy trình phân phối tới Prometheus/Alertmanager hoặc Grafana Cloud |
| Grafana-managed alert rules | Đội dùng Grafana Cloud làm evaluator chính và cần quản lý rule trong Grafana | Cần quản trị quyền, provisioning, export/backup và review thay đổi |
| Cloud-native monitoring | Alert gắn chặt với dịch vụ managed hoặc metric đặc thù của cloud provider | Cần chuẩn hóa owner, labels và tích hợp incident |
| Central alerting/incident platform | Nền tảng tập trung quản lý routing, acknowledgement và escalation | Không nhất thiết là nơi tốt nhất để tính mọi SLI |

Không có một nền tảng duy nhất phù hợp cho mọi rule. Điều quan trọng là mỗi condition có một nơi định nghĩa chuẩn và có owner chịu trách nhiệm thay đổi.

### Tách nơi tính toán khỏi nơi điều phối

Có thể chọn Prometheus hoặc Grafana Cloud để đánh giá SLI, rồi dùng một nền tảng trung tâm để tiếp nhận, grouping, deduplicate và phân phối incident. Trong mô hình đó:

- Rule evaluator chịu trách nhiệm tính điều kiện.
- Alert router chịu trách nhiệm định tuyến và suppression.
- Incident/on-call system chịu trách nhiệm acknowledgement, escalation và ownership.
- Dashboard platform chịu trách nhiệm trình bày và điều tra.

Một hệ thống có thể đảm nhiệm nhiều vai trò, nhưng cần ghi rõ vai trò nào đang được giao cho nó. Không mặc định nơi hiển thị dashboard cũng là nơi duy nhất đánh giá alert.

### Lưu định nghĩa trong version control khi phù hợp

Với rule quan trọng, lưu cấu hình ở Git hoặc một hệ thống provisioning có lịch sử thay đổi. Review nên thể hiện:

- SLI hoặc điều kiện được bảo vệ.
- Ngưỡng và cửa sổ đánh giá.
- Labels và annotations.
- Owner và receiver.
- Runbook và dashboard.
- Test case và lý do thay đổi.
- Nền tảng triển khai và trạng thái migration.

Nếu dùng Grafana-managed rules, có thể cần quy trình export/provisioning hoặc API automation để giữ lịch sử và khả năng khôi phục. Cách thực hiện phụ thuộc phiên bản và mô hình quản trị Grafana Cloud của tổ chức.

## 4. Phân định trách nhiệm giữa đội dịch vụ và đội nền tảng

### Tách rule ownership khỏi platform operations

Đội dịch vụ hiểu hành vi người dùng, SLI, SLO, dependency và hành động khắc phục. Đội observability/platform hiểu collector, rule evaluator, Alertmanager, integration, quyền truy cập và notification pipeline.

Hai nhóm cần phối hợp nhưng không nên để trách nhiệm mơ hồ:

| Công việc | Service owner | Observability/platform owner | On-call responder |
|---|---|---|---|
| Định nghĩa SLI/SLO | Accountable | Consulted | Consulted |
| Chọn điều kiện và ngưỡng cảnh báo | Accountable | Consulted/reviewer | Consulted |
| Vận hành evaluator, collector và Alertmanager | Consulted | Accountable | Informed |
| Chuẩn hóa label contract | Shared | Shared | Informed |
| Route và integration kỹ thuật | Consulted | Accountable | Consulted |
| Runbook và hành động khắc phục | Accountable | Consulted | Uses and improves |
| Acknowledge và xử lý incident | Supports | Supports platform | Accountable during shift |
| Xóa rule trùng sau migration | Rule owner approves | Executes/validates | Informed |

Ma trận này là gợi ý; tổ chức cần xác nhận một người hoặc vai trò accountable cho từng công việc. Không để cả hai đội cùng chịu trách nhiệm chung mà không có người quyết định cuối cùng.

### Mỗi alert phải có owner có thể liên hệ

Metadata nên chỉ ra:

- Service hoặc capability bị ảnh hưởng.
- Team owner theo danh mục tổ chức.
- Severity và loại phản ứng.
- Runbook.
- Paging receiver hoặc escalation policy.

Owner của rule chịu trách nhiệm về logic và chất lượng cảnh báo. Owner dịch vụ chịu trách nhiệm về mục tiêu dịch vụ và cách khắc phục. Đội nền tảng chịu trách nhiệm về hạ tầng chuyển cảnh báo. Người trực nhận trách nhiệm xử lý incident trong ca. Các vai trò này có thể cùng thuộc một đội nhỏ, nhưng cần phân biệt trong quy trình.

### Không dùng tên nền tảng làm owner

Tên như grafana, prometheus hoặc cloud-monitoring mô tả công cụ, không mô tả ai chịu trách nhiệm về dịch vụ. Label team nên là đội vận hành thật; platform/source có thể được lưu ở inventory hoặc annotation.

## 5. Chuẩn hóa metadata để phối hợp đa nền tảng

### Dùng một bộ labels chung

Một contract cơ bản có thể gồm:

| Label | Mục đích | Ví dụ |
|---|---|---|
| alertname | Loại triệu chứng hoặc condition | CheckoutHighErrorRatio |
| service | Dịch vụ bị ảnh hưởng | checkout |
| environment | Môi trường | production |
| team | Đội chịu trách nhiệm | commerce |
| severity | Mức phản ứng | page, warning, info |
| region | Phạm vi vùng | ap-southeast-1 |
| operation | Hành trình hoặc thao tác | place-order |

Chỉ thêm labels có giá trị ổn định và có mục đích rõ ràng. Không thêm request ID, trace ID, user ID, timestamp hoặc giá trị metric vào labels. Những giá trị thay đổi liên tục có thể phá fingerprint và làm grouping không ổn định.

### Dùng annotation cho nguồn và ngữ cảnh

Các trường như source_platform, source_rule_uid, dashboard URL, runbook URL, mô tả ngưỡng và giá trị quan sát thường phù hợp với annotations hoặc inventory. Nếu đưa source_platform vào khóa deduplication, hai bản sao từ hai nền tảng sẽ có identity khác nhau và khó hợp nhất. Chỉ đưa nguồn vào khóa khi muốn giữ riêng các sự kiện có ý nghĩa khác nhau.

Ví dụ metadata:

~~~yaml
labels:
  alertname: CheckoutHighErrorRatio
  service: checkout
  environment: production
  team: commerce
  severity: page
  region: ap-southeast-1

annotations:
  summary: "Checkout error ratio exceeds the SLO guardrail"
  description: "5xx ratio is above 5% for the 5-minute window."
  source_platform: "prometheus"
  source_rule_uid: "checkout-error-ratio-v3"
  runbook_url: "https://runbooks.example.invalid/checkout/errors"
  dashboard_url: "https://grafana.example.invalid/d/checkout-sli"
~~~

URL dùng miền example.invalid chỉ là placeholder. Thay bằng URL thật có kiểm soát truy cập trước khi triển khai.

### Chuẩn hóa severity và routing

Nếu một nền tảng dùng critical, nền tảng khác dùng P1 và hệ thống incident dùng SEV1, cần bảng ánh xạ được quản lý tập trung. Không ánh xạ chỉ dựa vào tên có vẻ tương tự; xác định thời gian phản ứng, acknowledgement target và escalation tương ứng.

Ví dụ:

| Canonical response class | Prometheus/Grafana label | Incident priority | Hành vi |
|---|---|---|---|
| PAGE | page | P1/P2 theo impact | On-call app/voice, acknowledgement bắt buộc |
| WARNING | warning | P3 | Chat hoặc ticket có owner |
| INFO | info | P4 hoặc không tạo incident | Digest/dashboard |

Bảng này chỉ là mẫu. Mức priority cuối cùng phải theo chính sách incident của tổ chức và tác động thực tế.

## 6. Deduplication xuyên nền tảng: điều gì hoạt động và điều gì không?

### Dedup trong một hệ thống không phải dedup toàn tổ chức

Alertmanager có thể gom nhóm và deduplicate các alert theo labels trong chính luồng mà nó quản lý. Grafana Cloud có cơ chế grouping hoặc notification policy riêng. Nhưng nếu hai hệ thống gửi hai event độc lập tới cùng một receiver, chúng không tự động biết event kia đại diện cho cùng một incident.

Không giả định rằng hai alert có cùng alertname sẽ tự động thành một notification. Khác biệt về labels, external labels, cluster, replica, rule UID hoặc integration payload có thể tạo hai event khác nhau. Ngược lại, nếu khóa dedup quá rộng, hai sự cố thật độc lập có thể bị gộp nhầm.

### Chọn một paging authority

Một cách đơn giản và an toàn là chỉ định một hệ thống có quyền gửi page cho mỗi condition hoặc nhóm dịch vụ. Nền tảng khác có thể:

- Gửi warning/ticket thay vì page.
- Gửi alert vào một receiver trung tâm để correlation.
- Chỉ lưu metric và hiển thị dashboard.
- Chạy shadow rule nhưng không gửi notification tới người trực.

Nếu nhiều evaluator đều cần gửi event, hãy đưa chúng qua một incident platform hoặc correlation layer có khóa dedup chung và hành vi đã kiểm thử.

### Thiết kế khóa correlation

Khóa dedup/correlation nên đại diện cho cùng một điều kiện vận hành trên các nền tảng. Có thể xây từ:

- Canonical alert ID hoặc condition ID.
- Service.
- Environment.
- Operation hoặc component nếu tạo ra incident riêng.
- Region nếu sự cố từng vùng cần được xử lý độc lập.
- Incident generation hoặc fingerprint ổn định.

Ví dụ:

~~~text
condition=checkout-high-error-ratio|service=checkout|env=production|region=ap-southeast-1
~~~

Đừng đưa source platform, notification timestamp hoặc current metric value vào khóa nếu mục tiêu là gộp bản sao của cùng condition. Lưu nguồn gốc riêng để người điều tra biết event đến từ đâu.

### Kiểm tra khả năng dedup của receiver

Một số incident platform hỗ trợ dedup key hoặc alias; một số integration chỉ tạo event mới. Cần xác minh:

- Trường nào được dùng làm dedup key.
- Event update có cập nhật incident hiện có hay tạo incident mới.
- Resolved từ một nguồn có thể đóng incident do nguồn khác vẫn firing hay không.
- Một nguồn gửi resolved trong khi nguồn kia vẫn firing thì trạng thái cuối được tính thế nào.
- Dedup key có giới hạn độ dài, charset hoặc retention không.
- Alert labels/annotations nào được giữ lại khi nhiều nguồn được gộp.

Nếu receiver không hỗ trợ correlation đủ tin cậy, chỉ định một paging authority duy nhất cho condition đó. Đừng tự giả định một integration sẽ xử lý được các semantics không được tài liệu hóa.

## 7. Chọn nền tảng theo loại trách nhiệm

Nhiều nền tảng có thể cùng tham gia, nhưng cần một ranh giới rõ:

| Nhu cầu | Cách phân công gợi ý |
|---|---|
| SLI ứng dụng và PromQL phức tạp | Prometheus hoặc Grafana Cloud evaluator theo source of truth |
| Metric managed service đặc thù | Cloud-native monitoring nếu metric chỉ có ở provider |
| Dashboard liên dịch vụ | Grafana hoặc nền tảng visualization tập trung |
| Grouping và route trung tâm | Một Alertmanager hoặc notification/correlation layer được chỉ định |
| Lịch trực, acknowledgement và escalation | Một incident/on-call platform có thẩm quyền |
| Audit và quản trị rule | Git/provisioning repository hoặc catalog có version |

Không nhất thiết mọi cảnh báo phải đi qua cùng evaluator. Tuy nhiên, với mỗi service và mỗi condition, cần biết nơi nào có quyền page và nơi nào là nơi có thẩm quyền thay đổi rule.

### Chia theo loại tín hiệu

Một mô hình có thể là:

- Application SLO: rule được quản lý trong Git và đánh giá ở Prometheus hoặc Grafana Cloud theo quyết định của service owner.
- Managed database health: rule dùng metric đặc thù ở cloud monitoring, route tới cùng owner database.
- Infrastructure telemetry: platform team sở hữu rule và page cho platform on-call.
- Incident correlation: event từ các nguồn đi vào một incident system với dedup key chuẩn.
- Dashboards: có thể hiển thị dữ liệu tổng hợp từ nhiều nguồn mà không tạo rule page trùng.

Ranh giới cần dựa trên quyền sở hữu và semantics dữ liệu, không chỉ dựa trên công cụ đang được cấp license.

## 8. Quy trình phát hiện rule trùng

### So sánh condition, không chỉ so sánh tên

Hai rule có tên khác nhau vẫn có thể trùng nếu chúng đo cùng SLI, cùng phạm vi, cùng ngưỡng và cùng hành động. Hai rule có tên giống nhau có thể không trùng nếu một rule theo region và rule kia theo toàn service.

So sánh các yếu tố:

1. Metric/SLI và định nghĩa sự kiện tốt/xấu.
2. PromQL hoặc query expression.
3. Scope: service, environment, region, operation, tenant.
4. Threshold, window, for duration và recovery behavior.
5. Severity và response target.
6. Owner và runbook.
7. Receiver và escalation path.
8. Thời điểm rule được triển khai và lịch sử thay đổi.

### Tìm các bản sao qua inventory

Một quy trình định kỳ có thể:

- Export danh sách rule từ Prometheus.
- Export hoặc lấy danh sách Grafana-managed alert rules qua provisioning/API theo quyền được cấp.
- Lấy alert policy và receiver từ các nền tảng cloud/APM khác.
- Chuẩn hóa metadata thành canonical fields.
- So sánh theo SLI, scope, threshold, window và owner.
- Đánh dấu candidate duplicate để người sở hữu xác nhận.

Không xóa tự động chỉ vì tên hoặc biểu thức gần giống. Một rule có thể là fallback độc lập, có scope khác hoặc có yêu cầu compliance riêng.

### Ghi rõ trạng thái vòng đời

Mỗi rule trong catalog nên có một trạng thái:

- ACTIVE: được phép gửi notification theo policy.
- SHADOW: đánh giá và ghi kết quả nhưng không page.
- MIGRATING: đang chuyển evaluator hoặc receiver.
- DEPRECATED: không còn được dùng và có ngày kết thúc.
- DISABLED: đã tắt, có lý do và owner xác nhận.

Tránh trạng thái mơ hồ như “maybe duplicate” mà không có owner và deadline quyết định.

## 9. Migration rule giữa các nền tảng

Không bật rule mới có quyền page trước khi xác định rule cũ sẽ được xử lý thế nào. Một migration an toàn có thể theo trình tự:

1. Chọn một condition và ghi source of truth, owner, scope, threshold, labels và receiver hiện tại.
2. Chuyển logic sang nền tảng mới, giữ nguyên semantics SLI và cửa sổ đánh giá.
3. Chạy shadow mode hoặc gửi tới test receiver; so sánh firing/resolved timeline.
4. Kiểm tra chênh lệch do scrape interval, evaluation interval, missing data, query engine hoặc label mapping.
5. Xác nhận route, notification payload, runbook và acknowledgement.
6. Chọn thời điểm cutover và thông báo cho service owner/on-call.
7. Chuyển paging authority sang nền tảng mới.
8. Tắt notification của rule cũ hoặc chuyển rule cũ sang shadow/disabled.
9. Theo dõi một khoảng thời gian đã định trước để phát hiện page trùng hoặc alert bị mất.
10. Đóng migration record và cập nhật inventory.

### Không để hai rule cùng page trong thời gian shadow

Shadow mode cần được cấu hình thực sự không gửi tới receiver production. Chỉ đổi tên hoặc thêm annotation “shadow” không ngăn notification nếu route vẫn gửi page. Có thể route tới test receiver, tắt contact point hoặc dùng môi trường staging theo khả năng nền tảng.

### Giữ semantics khi chuyển evaluator

Prometheus và Grafana Cloud có thể khác nhau về:

- Evaluation interval và cách xử lý missing/no-data.
- Query engine, metric labels và external labels.
- Pending period hoặc for duration.
- Keep firing/resolved behavior.
- Reduce expressions hoặc multi-dimensional alert instances.
- Timezone, notification grouping và repeat interval.

Không coi việc biểu thức có vẻ giống nhau là đủ. Chạy song song ở chế độ shadow trên dữ liệu thực tế và so sánh thời điểm firing/resolved, số instance và phạm vi.

### Chuẩn bị rollback

Trước cutover, ghi:

- Điều kiện để rollback.
- Ai có quyền chuyển lại paging authority.
- Cách bật lại rule cũ.
- Cách tắt page của rule mới để tránh overlap.
- Cách xác nhận receiver và lịch trực hoạt động.
- Cách lưu incident/event trong khoảng chuyển đổi.

Rollback phải là chuyển quyền có kiểm soát, không bật cả hai hệ thống page vô thời hạn.

## 10. Ví dụ: Prometheus và Grafana Cloud cùng theo dõi checkout

Giả sử Prometheus hiện đánh giá CheckoutHighErrorRatio và Alertmanager gửi page tới Commerce on-call. Grafana Cloud cũng ingest cùng metric, đội observability tạo một alert rule tương tự và gửi tới cùng lịch trực.

### Trạng thái ban đầu

~~~text
Prometheus rule
  -> Alertmanager
  -> Commerce on-call

Grafana Cloud rule
  -> Grafana notification policy
  -> Commerce on-call
~~~

Hai hệ thống cùng page. Người trực nhận hai thông báo với nội dung gần giống nhưng hai alert ID và lịch sử khác nhau.

### Quyết định kiến trúc

Đội chọn Prometheus rule trong Git làm source of truth cho SLI này. Grafana Cloud tiếp tục hiển thị dashboard và nhận metric, nhưng rule Grafana chuyển sang shadow mode. Alertmanager vẫn là paging path cho condition này. Grafana Cloud không gửi page độc lập.

### Metadata chuẩn

~~~yaml
canonical_condition:
  id: checkout-high-error-ratio
  service: checkout
  environment: production
  owner_team: commerce
  source_of_truth: git-prometheus-rules
  evaluator: prometheus
  paging_authority: alertmanager
  shadow_evaluators:
    - grafana-cloud
  receiver: commerce-oncall
  lifecycle: ACTIVE
  runbook: "https://runbooks.example.invalid/checkout/errors"
~~~

Inventory trên là tài liệu quản trị minh họa, không phải schema của Grafana Cloud. Thay URL placeholder và tên receiver bằng giá trị thật của tổ chức.

### Kiểm tra sau cutover

- Chỉ một page được tạo khi điều kiện vượt ngưỡng.
- Grafana dashboard vẫn hiển thị SLI và lịch sử metric.
- Shadow rule có thể so sánh kết quả nhưng không gửi page.
- Runbook, team owner và region labels nhất quán.
- Khi Prometheus/Alertmanager gặp sự cố, có fallback đã được thiết kế và kiểm thử, không phải một rule page trùng chạy thường trực.

## 11. Xử lý trường hợp cần hai nền tảng cùng phát hiện

Có những trường hợp hai hệ thống phát hiện các phần khác nhau của cùng một incident. Ví dụ cloud provider báo database failover, còn application SLO báo checkout error ratio tăng. Đây không nhất thiết là rule trùng: hai tín hiệu có thể bổ sung bằng chứng cho cùng sự cố.

Hãy chọn một trong các cách:

- Một alert là page chính; alert còn lại chỉ enrich incident bằng event hoặc context.
- Cả hai gửi tới correlation layer với khóa incident/service phù hợp.
- Alert gốc được route tới database owner, alert triệu chứng tới service owner, nhưng incident commander điều phối một incident chung.

Không gộp hai alert chỉ vì cùng xuất hiện gần thời điểm. Nếu chúng yêu cầu hai đội hành động độc lập hoặc có blast radius khác nhau, có thể cần hai incident liên kết với nhau.

### Phân biệt duplicate với related alert

| Tiêu chí | Duplicate | Related |
|---|---|---|
| Điều kiện | Cùng một SLI/condition và scope | Tín hiệu khác nhau nhưng có thể cùng nguyên nhân |
| Hành động | Thường cùng một người/đội và cùng runbook | Có thể cần các đội hoặc hành động khác nhau |
| Correlation | Có thể dùng chung dedup key | Dùng incident link hoặc correlation ID, không nhất thiết dedup |
| Notification | Một page chính; nguồn khác enrich hoặc shadow | Có thể page tới owner khác theo policy |

## 12. Quản trị thay đổi và quyền truy cập

Khi có nhiều nền tảng, nguy cơ rule được tạo trực tiếp từ UI mà không qua review tăng lên. Cần:

- Quy định ai được tạo hoặc sửa rule có quyền page.
- Dùng role/permission tách editor, approver và administrator.
- Yêu cầu owner và ticket/change reference cho thay đổi production.
- Lưu lịch sử và audit log.
- Review định kỳ rule không có owner, receiver không còn tồn tại hoặc runbook lỗi.
- Thu hồi quyền và cập nhật routing khi đội hoặc nhân sự thay đổi.
- Có quy trình emergency change với hậu kiểm.

Không để mọi người có quyền tạo page trực tiếp tới lịch on-call production mà không có naming convention, owner và review.

### Ngăn dashboard alert và rule production lệch nhau

Dashboard có thể có threshold line để tham khảo, nhưng không nên trở thành một định nghĩa thứ hai không được quản lý. Nếu dashboard mô tả SLO hoặc threshold, liên kết tới source of truth hoặc dùng provisioning để giữ đồng bộ. Ghi rõ threshold trên dashboard là target, warning threshold hay page threshold.

## 13. Đo hiệu quả của mô hình đa nền tảng

Theo dõi:

- Số canonical conditions và số candidate duplicate.
- Tỷ lệ alert có owner, runbook và source of truth.
- Số notification trùng trên cùng incident.
- Số incident bị route sai hoặc không có owner.
- Thời gian từ firing tới acknowledgement.
- Số rule thay đổi ngoài Git/provisioning workflow.
- Số alert shadow khác với alert active và nguyên nhân khác biệt.
- Số migration hoàn tất và số rule cũ còn gửi notification.
- Tỷ lệ page dẫn tới hành động thực tế.
- Số incident bị bỏ lỡ trong cutover hoặc do dedup quá rộng.

Đánh giá cùng service owner và on-call team. Mục tiêu không phải ép mọi tín hiệu vào một nền tảng, mà là bảo đảm quyền định nghĩa, quyền gửi page và trách nhiệm xử lý luôn rõ ràng.

## 14. Checklist trước khi thêm nền tảng hoặc rule mới

- [ ] Đã tìm rule hiện có theo SLI, service, scope và hành động, không chỉ theo tên.
- [ ] Đã chỉ định source of truth và owner cho condition.
- [ ] Đã xác định evaluator và paging authority.
- [ ] Labels và severity theo contract chung.
- [ ] Có runbook, dashboard và receiver hợp lệ.
- [ ] Đã quyết định rule mới là active, shadow hay chỉ dashboard.
- [ ] Có dedup/correlation strategy nếu nhiều nguồn gửi event.
- [ ] Đã kiểm tra semantics của resolved và alert update ở receiver.
- [ ] Không có hai escalation policy độc lập cùng page một người cho cùng condition.
- [ ] Có migration/cutover/rollback plan nếu thay rule hiện tại.
- [ ] Có audit, version history và quyền thay đổi rõ.
- [ ] Có người chịu trách nhiệm rà soát rule sau khi triển khai.

## 15. Bài tập thực hành

Một service API được giám sát bởi ba nền tảng:

- Prometheus/Alertmanager đánh giá error ratio trên 5% trong 5 phút và page team API.
- Grafana Cloud đánh giá cùng metric trên 5% trong 5 phút và gửi page tới cùng lịch trực.
- Cloud provider gửi alert database connection saturation tới Platform on-call.

Trong một incident, hai page API xuất hiện cùng lúc; database alert xuất hiện sau đó hai phút.

Hãy thiết kế lại:

1. Xác định hai alert API là duplicate hay có khác biệt thực sự về scope/semantics.
2. Chọn source of truth và paging authority cho error ratio.
3. Quyết định Grafana Cloud nên làm evaluator active, shadow hay chỉ dashboard.
4. Xác định database alert là duplicate hay related signal; ai sở hữu hành động database?
5. Chuẩn hóa labels và annotation fields để route và correlation.
6. Thiết kế dedup key cho bản sao của cùng condition; giải thích vì sao không đưa source platform vào khóa.
7. Lập migration plan có shadow mode, cutover và rollback.
8. Xác định cách xử lý nếu một nguồn gửi resolved trong khi nguồn khác vẫn firing.
9. Viết checklist để chứng minh sau migration chỉ có một paging path cho condition API.

Nhờ một người khác đóng vai service owner và một người đóng vai observability owner. Họ có thể chỉ ra ai được quyền sửa rule, ai chịu trách nhiệm SLI, ai vận hành routing và ai nhận page không? Nếu câu trả lời khác nhau, inventory và RACI cần được làm rõ trước cutover.

Một tổ chức có thể dùng nhiều nền tảng mà không nhân đôi trách nhiệm nếu mỗi alert condition có source of truth, owner và paging authority rõ ràng. Chuẩn hóa metadata giúp các hệ thống phối hợp; correlation/dedup chỉ hoạt động khi receiver hỗ trợ semantics đã kiểm chứng. Migration cần shadow, cutover và rollback có kiểm soát để người trực nhận đúng một luồng page cho cùng điều kiện mà vẫn giữ được các tín hiệu liên quan cần thiết.
