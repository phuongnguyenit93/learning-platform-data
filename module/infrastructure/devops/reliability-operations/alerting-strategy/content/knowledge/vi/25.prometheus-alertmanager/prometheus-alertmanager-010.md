# Quan sát trạng thái quy tắc, lỗi đánh giá và lỗi gửi

Một hệ thống cảnh báo có thể im lặng ngay cả khi dịch vụ đang gặp sự cố. Nguyên nhân không nhất thiết nằm ở điều kiện alert: rule có thể không được nạp, evaluation có thể thất bại, group có thể chạy trễ, Prometheus có thể không gửi được alert tới Alertmanager hoặc Alertmanager có thể không giao được notification tới receiver. Nếu chỉ theo dõi trạng thái firing, đội trực sẽ không nhìn thấy những điểm hỏng trong chính đường truyền cảnh báo.

Muốn tin cậy cảnh báo, cần quan sát toàn bộ vòng đời từ rule evaluation đến khi người nhận xác nhận. Mỗi chặng có trạng thái, metric và log riêng. Một rule không có alert firing có thể là bình thường, có thể do expression trả về vector rỗng, hoặc có thể do dữ liệu đầu vào biến mất. Một notification được Alertmanager xử lý cũng chưa chứng minh nhà cung cấp đã giao thành công tới thiết bị, càng chưa chứng minh người trực đã đọc và acknowledge.

Sau bài học này, bạn có thể:

- Theo dõi rule group, trạng thái alert và lỗi evaluation trong Prometheus.
- Phát hiện rule evaluation chậm, bỏ lỡ chu kỳ hoặc liên tục thất bại.
- Phân biệt lỗi expression, dữ liệu thiếu, rule không được nạp và alert không firing.
- Theo dõi việc Prometheus gửi alert tới các Alertmanager.
- Phát hiện notification failure, độ trễ và backlog ở Alertmanager.
- Phân biệt provider acceptance, delivery tới thiết bị và acknowledgement của người trực.
- Xây dashboard, alert cho chính hệ thống cảnh báo và runbook điều tra đầu-cuối.
- Kiểm thử đường truyền bằng alert tổng hợp và receiver thử nghiệm.

## 1. Quan sát toàn bộ vòng đời cảnh báo

Một alert từ Prometheus tới người trực đi qua nhiều thành phần:

~~~mermaid
flowchart TD
    A["Scrape metrics"] --> B["Prometheus rule files loaded"]
    B --> C["Rule group evaluation"]
    C --> D["Alert state: inactive / pending / firing"]
    D --> E["Prometheus notifier queue"]
    E --> F["Alertmanager API"]
    F --> G["Route, group, inhibit, silence"]
    G --> H["Notification queue and receiver"]
    H --> I["Email / chat / pager / webhook"]
    I --> J["Provider delivery"]
    J --> K["Human acknowledgement"]
~~~

Mỗi bước có thể thất bại độc lập:

1. **Scrape:** target down, exporter lỗi hoặc metric không được thu thập.
2. **Load rule:** file sai cú pháp, rule group không được nạp hoặc reload thất bại.
3. **Evaluation:** PromQL lỗi, query vượt giới hạn hoặc group không chạy kịp interval.
4. **Alert state:** expression không trả về series, labels thay đổi hoặc điều kiện chưa đủ thời gian for.
5. **Notifier:** Prometheus không kết nối được Alertmanager hoặc queue gửi bị đầy.
6. **Alertmanager processing:** alert không khớp route, bị silence hoặc inhibition, hoặc cấu hình receiver sai.
7. **Notification:** receiver timeout, provider từ chối, quota hết hoặc mạng lỗi.
8. **Delivery và acknowledgement:** provider nhận yêu cầu nhưng thiết bị/người trực không nhận hoặc không xác nhận.

Đừng dùng một chỉ số “alert count” để đại diện cho toàn bộ đường truyền. Cần theo dõi từng chặng và có tín hiệu độc lập cho khả năng quan sát của chính monitoring stack.

## 2. Phân biệt trạng thái rule và trạng thái alert

Prometheus có hai đối tượng cần quan sát:

- **Rule:** cấu hình được nạp và đánh giá theo lịch của rule group.
- **Alert instance:** kết quả của alerting rule tại một tập labels cụ thể, có trạng thái inactive, pending hoặc firing.

Một rule có thể khỏe và được đánh giá thành công nhưng không tạo alert nào vì điều kiện chưa đúng. Ngược lại, một alert instance có thể đã firing từ lần đánh giá trước trong khi lần đánh giá gần nhất bị lỗi. Vì vậy, cần xem cả rule health, last evaluation và alert state.

### Trạng thái thường gặp

| Trạng thái | Ý nghĩa | Cần kiểm tra |
|---|---|---|
| Rule loaded / healthy | Rule được nạp và lần đánh giá gần nhất không báo lỗi. | Thời gian evaluation, số mẫu và kết quả expression. |
| Rule evaluation error | Prometheus không đánh giá được rule ở lần chạy gần nhất. | lastError, log, PromQL, query timeout và giới hạn tài nguyên. |
| Rule group delayed | Evaluation duration gần hoặc vượt interval, hoặc group bỏ lỡ chu kỳ. | Số rule, query nặng, concurrency và tải Prometheus. |
| Alert inactive | Điều kiện alert không đúng hoặc expression không trả về series. | Metric đầu vào, labels và selector. |
| Alert pending | Điều kiện đúng nhưng chưa đủ thời gian for. | Pending duration và evaluation cadence. |
| Alert firing | Điều kiện đã duy trì đủ lâu theo cấu hình. | Labels, annotations, route và trạng thái gửi. |
| Alert absent | Không có alert instance trong kết quả hiện tại. | Phân biệt không có sự cố với dữ liệu hoặc rule bị mất. |

### Pending và firing không phải lỗi

Ví dụ rule có for: 5m. Khi expression bắt đầu đúng, alert chuyển pending. Chỉ sau khi điều kiện duy trì qua thời gian yêu cầu, alert mới chuyển firing. Nếu metric biến mất, series có thể không còn trong kết quả và alert có thể chuyển trạng thái theo hành vi của Prometheus. Không kết luận evaluation lỗi chỉ vì alert chưa firing.

Một rule không có alert firing cũng không chứng minh rule đang hoạt động tốt. Hãy kiểm tra last evaluation, health và dữ liệu đầu vào.

## 3. Xem trạng thái rule trong Prometheus

Prometheus cung cấp trang Rules trong giao diện web và API HTTP để kiểm tra rule groups.

Các điểm cần xem:

- Rule file và group chứa rule.
- Rule có được nạp hay không.
- Health và lastError của rule.
- Last evaluation timestamp và evaluation duration.
- Alert instance do rule tạo ra.
- Trạng thái pending/firing và labels cuối cùng.
- Recording rule có tạo series mới hay không.

API phổ biến:

~~~text
GET /api/v1/rules
GET /api/v1/alerts
~~~

Endpoint rules trả về các rule group và thông tin như health, lastError, lastEvaluation và evaluationTime tùy loại rule và phiên bản. Endpoint alerts cho biết các alert instance hiện tại. Xem tài liệu của đúng phiên bản Prometheus đang chạy vì cấu trúc response và field có thể thay đổi.

### Phân biệt rule load error và evaluation error

**Load error** xảy ra khi Prometheus không thể parse hoặc nạp rule file. Rule có thể không xuất hiện trong danh sách đang hoạt động. Xem log khi reload và trạng thái reload.

**Evaluation error** xảy ra khi rule đã được nạp nhưng expression không thể thực thi ở một lần evaluation. Ví dụ:

- PromQL sai hoặc tham chiếu metric không hợp lệ theo cú pháp.
- Query vượt query timeout hoặc sample limit.
- Phép toán vector matching không hợp lệ.
- Query engine không đủ tài nguyên.
- Rule phụ thuộc dữ liệu hoặc series không có như giả định.

Metric không tồn tại thường làm expression trả về vector rỗng chứ không nhất thiết tạo evaluation error. Đây là lý do phải kiểm tra cả kết quả expression lẫn health.

## 4. Theo dõi metric đánh giá rule

Prometheus tự expose các metric về rule evaluation và rule group. Tên metric có thể thay đổi theo phiên bản; hãy xác minh trên endpoint /metrics của instance đang chạy.

Các metric thường hữu ích:

| Metric | Ý nghĩa | Dùng để phát hiện |
|---|---|---|
| prometheus_rule_evaluations_total | Tổng số lần đánh giá rule. | Rule có thực sự được chạy theo thời gian không. |
| prometheus_rule_evaluation_failures_total | Số lần evaluation thất bại. | Lỗi PromQL, query timeout hoặc giới hạn thực thi. |
| prometheus_rule_group_last_duration_seconds | Thời lượng lần đánh giá gần nhất của group. | Group chạy chậm hoặc tiến sát interval. |
| prometheus_rule_group_interval_seconds | Interval cấu hình của group. | So sánh thời lượng chạy với chu kỳ kỳ vọng. |
| prometheus_rule_group_iterations_missed_total | Số iteration bị bỏ lỡ. | Group không theo kịp lịch đánh giá. |
| prometheus_rule_group_last_evaluation_timestamp_seconds | Thời điểm evaluation gần nhất. | Phát hiện group không được đánh giá gần đây. |
| prometheus_rule_group_last_evaluation_samples | Số mẫu xử lý trong lần evaluation gần nhất. | Phát hiện thay đổi đột ngột về quy mô query. |

Các metric rule group thường có labels nhận diện file hoặc group. Kiểm tra labels thực tế trước khi viết dashboard và alert; không giả định mọi phiên bản đều dùng cùng schema.

### Theo dõi evaluation failure

Ví dụ phát hiện có evaluation failure mới:

~~~promql
sum by (instance) (
  rate(prometheus_rule_evaluation_failures_total[5m])
) > 0
~~~

Biểu thức cho biết instance nào đang ghi nhận lỗi evaluation. Nếu metric không có labels instance trong môi trường của bạn, hãy điều chỉnh aggregation theo labels hiện có.

Không chỉ xem counter tuyệt đối. Dùng rate hoặc increase trong cửa sổ để biết lỗi đang tiếp diễn hay chỉ là một sự kiện cũ.

### Theo dõi thời lượng so với interval

Ví dụ:

~~~promql
prometheus_rule_group_last_duration_seconds
/
prometheus_rule_group_interval_seconds
> 0.8
~~~

Tỷ lệ gần 1 cho thấy group dùng gần hết thời gian giữa hai lần evaluation. Ngưỡng 0.8 là điểm cảnh báo sớm minh họa; điều chỉnh theo tải, độ ổn định và yêu cầu freshness.

Nếu evaluation duration vượt interval, group có thể bỏ lỡ iteration hoặc tạo backlog. Không phải mọi group đều chạy độc lập hoàn toàn; một số giới hạn tài nguyên hoặc concurrency có thể ảnh hưởng các group khác.

### Phát hiện group không được đánh giá gần đây

Có thể so sánh timestamp hiện tại với lần evaluation gần nhất:

~~~promql
time() - prometheus_rule_group_last_evaluation_timestamp_seconds > 2 * prometheus_rule_group_interval_seconds
~~~

Biểu thức minh họa tìm group có last evaluation cũ hơn hai interval. Cần kiểm tra labels, group interval và hành vi khi Prometheus vừa khởi động hoặc group không có dữ liệu. Một group bị pause hoặc không được kỳ vọng chạy cần được loại khỏi phạm vi alert theo chính sách rõ ràng.

## 5. Điều tra lỗi evaluation

Khi rule group báo health err hoặc failure counter tăng, hãy đi theo thứ tự:

1. Xác định rule file, group và alert/recording rule bị ảnh hưởng.
2. Xem lastError và log Prometheus tại thời điểm evaluation.
3. Chạy riêng expression trong expression browser với cùng thời điểm và labels.
4. Kiểm tra metric đầu vào có tồn tại và được scrape mới không.
5. Xem query timeout, sample limit và giới hạn thực thi.
6. Kiểm tra vector matching, cardinality và phép join.
7. So sánh evaluation duration và sample count trước/sau thay đổi.
8. Kiểm tra rule group có quá nhiều rule hoặc query nặng chạy đồng thời không.
9. Dùng promtool check rules và promtool test rules để xác minh cú pháp và hành vi trên dữ liệu mẫu.
10. Sau khi sửa, xác minh rule loaded, health ok và evaluation tiếp theo thành công.

### Một số lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Rule không xuất hiện trong trang Rules | File không được nạp, sai đường dẫn hoặc reload lỗi. | Startup/reload logs, flags cấu hình và trạng thái reload. |
| Health err, lastError có nội dung | Expression lỗi hoặc query không thực thi được. | lastError, PromQL và log. |
| Evaluation duration tăng | Cardinality, range quá dài, join hoặc subquery nặng. | Samples, query stats và selector. |
| Missed iterations tăng | Group chạy lâu hoặc Prometheus quá tải. | Duration/interval, CPU, memory và concurrency. |
| Rule healthy nhưng alert biến mất | Expression trả vector rỗng, labels đổi hoặc input stale. | Query result, scrape health và labels. |
| Recording rule không có series | Rule không chạy, expression rỗng hoặc output labels đổi. | Rule status và metric đầu vào. |

### Dùng promtool

Kiểm tra cú pháp rule:

~~~bash
promtool check rules /etc/prometheus/rules/*.yml
~~~

Kiểm thử alert/recording rule với dữ liệu mẫu:

~~~bash
promtool test rules /etc/prometheus/tests/rules_test.yml
~~~

Đường dẫn trong ví dụ phụ thuộc cách triển khai. Chạy promtool tương thích với phiên bản Prometheus của môi trường. Kiểm tra cú pháp không chứng minh query chạy tốt trên dữ liệu production; vẫn cần quan sát evaluation duration và failure rate sau deploy.

## 6. Theo dõi alert từ Prometheus tới Alertmanager

Sau khi alert firing, Prometheus phải gửi alert tới các Alertmanager được cấu hình và phát hiện. Việc này có thể thất bại dù rule evaluation hoàn toàn khỏe.

Các metric thường được dùng ở phía Prometheus:

| Metric | Ý nghĩa |
|---|---|
| prometheus_notifications_alertmanagers_discovered | Số Alertmanager được service discovery phát hiện. |
| prometheus_notifications_alertmanagers | Số Alertmanager hiện được xem là khả dụng/được sử dụng theo trạng thái notifier. |
| prometheus_notifications_sent_total | Số notification request đã gửi. |
| prometheus_notifications_errors_total | Số lỗi khi gửi notification. |
| prometheus_notifications_dropped_total | Số notification bị loại bỏ. |
| prometheus_notifications_queue_length | Độ dài queue notification đang chờ gửi. |

Tên và semantics metric có thể khác giữa các phiên bản hoặc cấu hình notifier. Hãy kiểm tra /metrics và tài liệu phiên bản trước khi đưa vào dashboard.

### Các dấu hiệu gửi tới Alertmanager bị lỗi

- Số Alertmanager discovered bằng 0 hoặc giảm đột ngột.
- Notification error tăng liên tục.
- Queue length tăng nhưng sent rate không tăng tương ứng.
- Log có connection refused, timeout, TLS error, DNS failure hoặc HTTP status bất thường.
- Prometheus gửi tới một số Alertmanager nhưng không gửi được tới các endpoint khác.
- Alert firing trong Prometheus nhưng không xuất hiện trong Alertmanager.

Ví dụ truy vấn lỗi gửi:

~~~promql
sum by (instance) (
  rate(prometheus_notifications_errors_total[5m])
) > 0
~~~

Theo dõi queue:

~~~promql
prometheus_notifications_queue_length > 0
~~~

Queue có giá trị lớn kéo dài đáng quan tâm hơn một spike ngắn. Cần xem queue capacity, send rate, error rate và trạng thái Alertmanager cùng lúc.

### Xác minh alert đã tới Alertmanager

Kiểm tra theo từng bước:

1. Alert instance đang firing trong Prometheus.
2. Prometheus có Alertmanager endpoint discovered và notifier không báo lỗi.
3. Notification sent counter tăng hoặc log cho thấy request gửi thành công.
4. Alert xuất hiện trong trang Alerts hoặc API của Alertmanager.
5. Labels nhận được có đúng như labels cuối cùng từ Prometheus không.

API Alertmanager phổ biến:

~~~text
GET /api/v2/alerts
GET /api/v2/status
~~~

Kiểm tra tài liệu phiên bản và authentication/proxy của môi trường. Alert có thể đã tới Alertmanager nhưng bị silence hoặc inhibition ở giai đoạn notification; nó vẫn có thể hiện trong danh sách alert.

## 7. Theo dõi lỗi notification ở Alertmanager

Alertmanager nhận alert, áp dụng route, grouping, inhibition và silence, sau đó gửi notification qua receiver. Một alert có thể không tạo notification vì:

- Không khớp route mong muốn hoặc rơi vào receiver mặc định.
- Bị silence đang hoạt động.
- Bị inhibition bởi source alert phù hợp.
- Được group vào notification đã gửi trước đó và chưa đến thời điểm cập nhật/nhắc lại.
- Receiver không được cấu hình hoặc integration không hợp lệ.
- Provider hoặc mạng từ chối request.

Các metric thường hữu ích ở Alertmanager:

| Metric | Ý nghĩa |
|---|---|
| alertmanager_notifications_total | Số notification được xử lý/gửi theo semantics của phiên bản. |
| alertmanager_notifications_failed_total | Số lần notification thất bại. |
| alertmanager_notification_latency_seconds | Độ trễ xử lý/gửi notification. |
| alertmanager_notifications_queue_length | Độ dài queue notification nếu phiên bản expose metric này. |
| alertmanager_dispatcher_aggregation_groups | Số aggregation group đang được quản lý. |
| alertmanager_alerts_received_total | Số alert được nhận, nếu metric có trong phiên bản. |

Tên metric và labels integration/receiver cần được xác minh trên endpoint /metrics của Alertmanager thực tế. Một số metric hoặc label có thể khác giữa các phiên bản.

### Theo dõi notification failure

Ví dụ:

~~~promql
sum by (integration) (
  rate(alertmanager_notifications_failed_total[5m])
) > 0
~~~

Nếu phiên bản không có label integration, hãy thay bằng labels hiện có hoặc bỏ grouping. Không tự tính failure ratio bằng cách chia failed cho notifications_total nếu chưa xác minh mẫu số có bao gồm lần thất bại hay chỉ lần thành công. Có thể theo dõi counter failed và total riêng, sau đó xác định tỷ lệ theo semantics chính xác của phiên bản.

### Theo dõi độ trễ gửi

Histogram latency có thể được phân tích theo phân vị nếu metric được expose dưới dạng bucket:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, integration) (
    rate(alertmanager_notification_latency_seconds_bucket[5m])
  )
)
~~~

Nếu phiên bản expose latency dưới dạng summary hoặc metric khác, query trên sẽ không phù hợp. Hãy xem các series thực tế trước khi dùng histogram_quantile.

## 8. Phân biệt routing, suppression và delivery failure

Một alert không tạo notification không đồng nghĩa receiver gửi thất bại. Hãy xác định alert dừng ở chặng nào.

| Quan sát | Khả năng | Kiểm tra tiếp |
|---|---|---|
| Alert không có trong Prometheus | Rule chưa firing, input thiếu hoặc rule lỗi. | Rule health, expression và scrape. |
| Alert firing trong Prometheus nhưng không có trong Alertmanager | Prometheus notifier lỗi, endpoint sai hoặc network/TLS. | Prometheus notification metrics/logs và Alertmanager endpoint. |
| Alert có trong Alertmanager nhưng không có notification | Silence, inhibition, grouping/dedup hoặc route không như dự kiến. | Alert labels, route tree, active silences và inhibition. |
| Notification failure counter tăng | Receiver/provider từ chối hoặc không phản hồi. | Alertmanager logs, receiver config, provider status và credentials. |
| Provider chấp nhận request nhưng người trực không nhận | Delivery, thiết bị, mạng hoặc danh bạ lỗi. | Delivery receipt, thiết bị và on-call contact. |
| Người trực nhận nhưng không acknowledge | Nội dung, escalation hoặc quy trình con người có vấn đề. | Page policy, roster, timeout và acknowledgement workflow. |

### Kiểm tra route và receiver

Xác minh:

- Labels của alert có khớp matcher của route không.
- Route có continue hay dừng sau nhánh phù hợp.
- Receiver thực tế được chọn là receiver nào.
- Grouping key có gom alert vào notification group khác không.
- Silence/inhibition có đang áp dụng không.
- Template có lỗi render hoặc thiếu field không.
- Receiver có URL, token và cấu hình đúng không.

Không đưa secret của receiver vào dashboard hoặc log debug. Nếu nghi ngờ credential sai, kiểm tra secret reference và trạng thái xác thực qua cơ chế được phê duyệt.

## 9. Provider accepted, delivered và acknowledged

Đây là ba trạng thái khác nhau:

| Trạng thái | Ý nghĩa | Nguồn xác minh |
|---|---|---|
| Accepted | Provider nhận request và chấp nhận xử lý. | HTTP response hoặc API response từ provider. |
| Delivered | Thông báo tới được đích như thiết bị hoặc mailbox theo khả năng provider báo cáo. | Delivery receipt hoặc provider event. |
| Acknowledged | Người trực xác nhận đã nhận trách nhiệm xử lý. | Paging/on-call platform hoặc incident system. |

Alertmanager thường chỉ biết receiver request thành công hay thất bại theo phản hồi của integration. Nó không thể chứng minh một người đã đọc email, nhìn thấy push hay nhận cuộc gọi. Với page khẩn cấp, cần tích hợp paging service có acknowledgement và escalation.

Webhook cũng có thể được xử lý thành công ở phía receiver nhưng response bị mất trên mạng. Alertmanager retry có thể khiến receiver nhận cùng notification nhiều lần. Receiver nên idempotent, dùng page/group identity hoặc event ID làm khóa chống side effect lặp.

## 10. Xây dashboard cho sức khỏe của hệ thống cảnh báo

Một dashboard vận hành nên có các hàng theo pipeline thay vì chỉ liệt kê số alert firing.

### Hàng 1: Rule loading và evaluation

- Số rule groups đang được nạp.
- Rule groups có health err.
- Evaluation failure rate.
- Evaluation duration so với interval.
- Missed iterations.
- Last evaluation age.
- Samples xử lý theo group.

### Hàng 2: Alert state và notifier

- Alert instances theo inactive/pending/firing.
- Số alert firing theo service/severity.
- Alertmanager endpoints discovered.
- Notification send errors.
- Notifier queue length.
- Alert firing trong Prometheus nhưng chưa thấy ở Alertmanager.

### Hàng 3: Alertmanager và receiver

- Notification total và failed theo integration.
- Notification latency p50/p95 nếu metric hỗ trợ.
- Queue length.
- Aggregation groups.
- Receiver error theo provider.
- Số lần retry hoặc timeout trong log.

### Hàng 4: Delivery và con người

- Provider accepted/delivered.
- Delivery latency.
- Page acknowledgement latency.
- Escalation count.
- Unreachable on-call rate.
- Synthetic notification test success.

Hàng delivery và con người thường cần dữ liệu từ paging provider hoặc incident platform, không thể lấy đầy đủ chỉ từ Prometheus/Alertmanager.

## 11. Tạo alert cho chính hệ thống cảnh báo

Monitoring stack cần tự giám sát, nhưng tránh tạo vòng lặp khi cảnh báo của monitoring stack cũng phụ thuộc chính stack đó.

Một số rule minh họa:

~~~yaml
groups:
  - name: prometheus-rule-health
    rules:
      - alert: PrometheusRuleEvaluationFailures
        expr: |
          sum by (instance) (
            rate(prometheus_rule_evaluation_failures_total[5m])
          ) > 0
        for: 5m
        labels:
          severity: page
          team: observability
        annotations:
          summary: "Prometheus rule evaluation đang thất bại"
          description: "Instance {{ $labels.instance }} ghi nhận evaluation failure."

      - alert: PrometheusRuleGroupsRunningSlow
        expr: |
          prometheus_rule_group_last_duration_seconds
          /
          prometheus_rule_group_interval_seconds
          > 0.8
        for: 10m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Rule group gần chạm evaluation interval"
          description: "Kiểm tra query nặng, số mẫu và tải Prometheus."
~~~

Metric labels và tên metric phải được xác minh trên phiên bản thực tế. Có thể cần lọc group hoặc loại bỏ rule groups không thuộc phạm vi.

Ví dụ theo dõi lỗi gửi từ Prometheus:

~~~yaml
groups:
  - name: prometheus-notifier-health
    rules:
      - alert: PrometheusAlertmanagerSendErrors
        expr: |
          sum by (instance) (
            rate(prometheus_notifications_errors_total[5m])
          ) > 0
        for: 5m
        labels:
          severity: page
          team: observability
        annotations:
          summary: "Prometheus không gửi được alert ổn định"
          description: "Kiểm tra Alertmanager discovery, network, TLS và notifier queue."
~~~

Alertmanager cũng cần được giám sát từ một hệ thống độc lập hoặc một đường kiểm tra ngoài băng. Nếu mọi alert về Alertmanager đều chỉ được gửi qua chính Alertmanager đang lỗi, đội trực có thể không nhận được cảnh báo. Dùng synthetic check từ bên ngoài, provider status monitoring hoặc kênh khẩn cấp độc lập theo mức độ rủi ro.

## 12. Kiểm thử end-to-end bằng synthetic alert

Một synthetic alert kiểm tra đường truyền từ Prometheus tới receiver và có thể tới acknowledgement. Nó cần được thiết kế để không gây nhầm với incident production.

Quy trình gợi ý:

1. Tạo rule test với nhãn rõ ràng như alert_type=synthetic và severity=info.
2. Route tới receiver thử nghiệm, không route vào paging production nếu chưa được phê duyệt.
3. Xác nhận rule loaded và evaluation thành công.
4. Xác nhận alert chuyển firing.
5. Xác nhận Prometheus gửi alert tới Alertmanager.
6. Xác nhận Alertmanager chọn đúng receiver và tạo notification.
7. Xác nhận provider accepted và delivered nếu có receipt.
8. Acknowledge trên paging test endpoint hoặc người thử nghiệm được chỉ định.
9. Resolve alert và xác nhận trạng thái resolved được truyền qua.
10. Ghi lại thời gian ở từng chặng và báo lỗi riêng nếu một bước không hoàn tất.

Synthetic test nên chạy định kỳ và sau thay đổi rule, route, receiver, credential hoặc provider. Cần có watchdog độc lập để phát hiện chính synthetic test bị mất; nếu test không chạy thì “không có lỗi” không có nghĩa pipeline khỏe.

### Kiểm thử failure mode có kiểm soát

Trong staging hoặc receiver test, mô phỏng:

- Alertmanager endpoint unreachable.
- Receiver trả HTTP 5xx hoặc timeout.
- Provider credential hết hạn.
- Notification queue tăng.
- Route không khớp.
- Silence hoặc inhibition vô tình match.
- Template thiếu annotation.
- Provider accepted nhưng không có delivery receipt.
- Receiver nhận trùng webhook.

Xác minh từng trường hợp tạo ra metric, log hoặc trạng thái phù hợp. Không làm hỏng provider hoặc route production chỉ để thử.

## 13. Quy trình điều tra khi không nhận được cảnh báo

1. **Xác định incident:** dịch vụ có thực sự gặp sự cố và alert condition có đúng không?
2. **Kiểm tra scrape:** metric đầu vào có mới và có series không?
3. **Kiểm tra rule load:** rule có xuất hiện trong /api/v1/rules và không có load error?
4. **Kiểm tra evaluation:** health, lastError, lastEvaluation, duration và missed iterations.
5. **Kiểm tra alert state:** instance có inactive, pending hay firing? Labels cuối cùng là gì?
6. **Kiểm tra Prometheus notifier:** Alertmanager discovered, send errors, queue và log.
7. **Kiểm tra Alertmanager:** alert có được nhận không, route/receiver nào được chọn?
8. **Kiểm tra suppression:** silence hoặc inhibition có áp dụng? Grouping/dedup có trì hoãn notification theo cấu hình?
9. **Kiểm tra receiver:** integration có lỗi xác thực, timeout, quota hoặc template không?
10. **Kiểm tra provider:** request accepted, delivered hay bị từ chối?
11. **Kiểm tra người nhận:** thiết bị, mạng, lịch trực và acknowledgement.
12. **Khôi phục và xác minh:** gửi synthetic alert qua cùng đường và ghi lại thời gian từng chặng.

### Mẫu incident note

~~~text
Alert:
- Alertname:
- Service / environment:
- First firing time:
- Prometheus instance:

Rule:
- Rule file / group:
- Health / lastError:
- Last evaluation:
- Evaluation duration:

Prometheus -> Alertmanager:
- Discovered endpoints:
- Send errors:
- Queue length:
- Alert visible in Alertmanager:

Alertmanager -> Receiver:
- Matched route / receiver:
- Silence or inhibition:
- Notification failed:
- Provider accepted / delivered:

Human response:
- On-call recipient:
- Acknowledged at:
- Escalation:

Conclusion:
- Failed stage:
- Evidence:
- Recovery action:
~~~

Ghi dữ liệu và timestamp cho từng chặng giúp tránh tranh luận dựa trên một dòng log rời rạc.

## 14. Các lỗi thường gặp

- Chỉ theo dõi alert firing mà không theo dõi rule health.
- Coi rule không tạo alert là evaluation failure.
- Nhầm vector rỗng do metric thiếu với expression error.
- Không theo dõi last evaluation timestamp và missed iterations.
- Không phát hiện group evaluation duration gần vượt interval.
- Coi Prometheus gửi request thành công là người trực đã nhận thông báo.
- Không phân biệt lỗi Prometheus-to-Alertmanager với lỗi Alertmanager-to-receiver.
- Coi alert không có notification là receiver failure trong khi nó bị silence hoặc inhibition.
- Tính failure ratio với denominator sai semantics.
- Dùng query histogram cho metric thực tế là summary hoặc gauge.
- Không giám sát queue và retry.
- Chỉ dùng Alertmanager để cảnh báo khi Alertmanager gặp sự cố.
- Không kiểm thử provider delivery và human acknowledgement.
- Receiver webhook không idempotent nên retry tạo ticket hoặc incident trùng.

## 15. Checklist trước khi đưa monitoring pipeline vào production

- [ ] Rule files được kiểm tra bằng promtool trước khi reload.
- [ ] Rule groups có health, last evaluation và lastError được quan sát.
- [ ] Có alert cho evaluation failure và missed iterations.
- [ ] Có theo dõi evaluation duration so với interval.
- [ ] Có kiểm tra scrape health và missing series.
- [ ] Alert state pending/firing được phân biệt rõ.
- [ ] Prometheus Alertmanager discovery và notifier errors được theo dõi.
- [ ] Notification queue có ngưỡng và owner.
- [ ] Alertmanager route, receiver, silence và inhibition có thể kiểm tra.
- [ ] Notification failure và latency được theo dõi theo integration nếu metric hỗ trợ.
- [ ] Metric names/labels được xác minh trên phiên bản đang chạy.
- [ ] Provider accepted, delivered và acknowledged được phân biệt.
- [ ] Có synthetic alert định kỳ qua đường thử nghiệm.
- [ ] Có watchdog hoặc kênh độc lập để phát hiện monitoring stack bị mất.
- [ ] Receiver xử lý retry theo cơ chế idempotency.
- [ ] Runbook ghi rõ điểm kiểm tra theo từng chặng.
- [ ] Đã diễn tập lỗi rule, notifier, Alertmanager và provider trong môi trường kiểm thử.

## Kết luận

Độ tin cậy của cảnh báo phụ thuộc vào toàn bộ pipeline, từ scrape và rule loading đến evaluation, notifier, Alertmanager, receiver, provider delivery và acknowledgement. Hãy theo dõi riêng trạng thái rule, lastError, evaluation duration, missed iterations, notifier queue, send failures và notification failures. Khi không nhận được alert, xác định chặng cuối cùng đã thành công rồi điều tra bước kế tiếp. Synthetic notification cùng một đường giám sát độc lập giúp phát hiện sớm khi hệ thống cảnh báo không còn khả năng báo về chính sự cố của nó.
