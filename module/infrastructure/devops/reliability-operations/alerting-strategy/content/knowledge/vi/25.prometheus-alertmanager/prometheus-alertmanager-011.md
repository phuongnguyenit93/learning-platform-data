# Kiểm thử toàn luồng từ chỉ số đến thông báo đã kết thúc

Một alert rule chuyển sang firing chưa chứng minh người trực đã nhận được thông báo. Tương tự, một webhook trả HTTP 200 chưa chắc thông báo đã tới đúng kênh, được hiển thị hoặc được người trực xác nhận. Kiểm thử toàn luồng phải đi qua cả đường phát hiện lẫn đường thông báo, sau đó kiểm tra vòng đời kết thúc khi điều kiện phục hồi.

Trong **DEVOPS_ALERTING_STRATEGY**, Prometheus thu thập và đánh giá metric, Alertmanager xử lý grouping, inhibition, silence và routing, còn receiver chuyển thông báo tới hệ thống đích. Một quy trình kiểm thử tốt chứng minh từng chặng hoạt động đúng, xác định được nơi lỗi xảy ra và đo được độ trễ từ lúc metric thay đổi tới lúc thông báo được chấp nhận. Bài học này hướng dẫn thiết kế test cho cả firing và resolved, dùng dữ liệu thử có kiểm soát và lưu bằng chứng có thể đối chiếu.

## 1. Xác định thế nào là kiểm thử toàn luồng đạt yêu cầu

Một lần kiểm thử end-to-end cần chứng minh các điều sau:

1. Metric phản ánh đúng trạng thái thử nghiệm và được scrape vào Prometheus.
2. Prometheus query trả kết quả như dự kiến.
3. Alert rule chuyển Normal → Pending → Firing đúng điều kiện và thời gian.
4. Alert có labels, annotations, severity và identity đúng.
5. Alertmanager nhận alert và áp dụng đúng grouping, inhibition, silence và routing.
6. Receiver đúng được gọi và chấp nhận payload.
7. Kênh đích ghi nhận thông báo hoặc receipt theo khả năng quan sát của hệ thống đó.
8. Khi metric trở lại bình thường, Prometheus chuyển alert sang Resolved.
9. Alertmanager gửi thông báo resolved nếu policy được cấu hình.
10. Receiver và kênh đích phân biệt được thông báo kết thúc với thông báo firing ban đầu.

Không nên gộp tất cả thành một kết quả pass/fail chung. Ghi bằng chứng cho từng chặng để khi test thất bại, đội biết metric chưa tới Prometheus, rule chưa firing, route sai hay receiver không gửi được.

### Phân biệt các trạng thái

| Thành phần | Trạng thái | Ý nghĩa |
|---|---|---|
| Metric | Có mẫu / thiếu mẫu | Exporter có phát dữ liệu và Prometheus có scrape được không |
| Prometheus rule | Normal | Điều kiện alert không đúng |
| Prometheus rule | Pending | Điều kiện đúng nhưng chưa đủ thời gian for |
| Prometheus rule | Firing | Điều kiện đúng đủ thời gian |
| Prometheus rule | Inactive / resolved | Điều kiện không còn đúng |
| Alertmanager | Active alert | Alert đang được xử lý theo policy |
| Alertmanager | Grouped / inhibited / silenced | Thông báo được gom nhóm hoặc bị chặn theo policy |
| Receiver | Accepted / rejected | Endpoint nhận payload hoặc từ chối |
| Notification provider | Accepted / delivered / failed | Provider có thể cung cấp receipt ở từng mức khác nhau |
| On-call | Acknowledged / acted | Người trực đã xác nhận hoặc thực hiện hành động |

Một trạng thái ở chặng trước không chứng minh trạng thái ở chặng sau. Ví dụ Prometheus firing không chứng minh Alertmanager route đúng; Alertmanager gửi webhook không chứng minh chat hoặc paging provider đã giao thông báo.

## 2. Vẽ đường đi của tín hiệu và xác định điểm quan sát

Trước khi viết test, vẽ luồng đang chạy trong môi trường mục tiêu:

~~~text
Application / exporter
        |
        | metric exposition
        v
Prometheus scrape
        |
        | time series
        v
PromQL evaluation
        |
        | alert rule: Normal / Pending / Firing / Resolved
        v
Prometheus alert delivery
        |
        v
Alertmanager
        |
        | labels, grouping, inhibition, silence, routing
        v
Contact point / webhook receiver
        |
        | provider API or internal notification service
        v
Chat / email / paging / ticket system
        |
        | delivery receipt, acknowledgement or action
        v
On-call operator
        |
        | recovery changes metric
        v
Prometheus Resolved -> Alertmanager -> Resolved notification
~~~

Ở mỗi chặng, xác định:

- Dữ liệu vào và dữ liệu ra.
- Định danh để nối cùng một lần test.
- Timestamp và nguồn thời gian.
- Metric hoặc log thể hiện thành công/thất bại.
- Timeout và thời gian tối đa được phép.
- Owner của thành phần.

Nên có một test run ID riêng, ví dụ một giá trị ngẫu nhiên gắn với label có cardinality thấp như test_case. Không đưa UUID mới cho mọi lần chạy vào labels production lâu dài vì sẽ làm tăng cardinality. Trong môi trường test, có thể dùng test ID tạm thời và xóa series sau khi kết thúc.

## 3. Chuẩn bị môi trường và phạm vi an toàn

Kiểm thử end-to-end có thể tạo page, email, ticket hoặc cuộc gọi thật. Trước khi chạy:

- Ưu tiên staging hoặc một Alertmanager/test tenant riêng.
- Dùng receiver giả lập hoặc contact point chỉ tới kênh thử nghiệm.
- Tạo route riêng cho alert có nhãn test.
- Không dùng nhãn test nếu notification policy vẫn route nó tới production on-call.
- Không đưa secret, token hoặc dữ liệu người dùng vào labels/annotations.
- Xác định người phụ trách, thời gian chạy và cách dừng test.
- Có cleanup để xóa metric thử, test alert và tài nguyên tạm.
- Nếu bắt buộc kiểm thử production, dùng canary alert đã được phê duyệt và giới hạn người nhận.

Một test receiver có thể ghi lại payload, timestamp nhận và HTTP response để xác minh Alertmanager đã gọi endpoint. Không dùng receiver thử nghiệm để gửi thông báo tới người dùng hoặc nhóm trực ngoài phạm vi đã định.

## 4. Tạo metric thử nghiệm có thể điều khiển

Để kiểm thử ổn định, cần một tín hiệu mà test có thể chủ động chuyển từ bình thường sang bất thường rồi phục hồi. Có thể dùng:

- Gauge biểu diễn trạng thái của một canary.
- Counter lỗi có thể tăng theo kịch bản.
- Histogram latency trong môi trường thử.
- Synthetic check success/failure.
- Metric từ exporter thử nghiệm hoặc test fixture.

Ví dụ exporter thử nghiệm cung cấp:

~~~text
alert_e2e_test_failure{service="checkout",test_case="delivery-path"} 0
~~~

Khi bắt đầu kịch bản, test harness đặt giá trị thành 1; khi kết thúc, đặt lại 0. Prometheus scrape metric theo chu kỳ đã cấu hình.

Nếu dùng Pushgateway cho batch test, cần quản lý lifecycle của group và xóa metric sau khi chạy xong. Không để metric test cũ tồn tại vô thời hạn vì nó có thể làm alert firing lại hoặc tạo false positive ở lần chạy sau.

### Kiểm tra scrape trước khi kiểm tra rule

Trước tiên, xác minh target và series:

~~~promql
up{job="alert-e2e-test"}
~~~

Kết quả mong đợi là 1 cho target scrape thành công. Sau đó truy vấn metric:

~~~promql
alert_e2e_test_failure{
  service="checkout",
  test_case="delivery-path"
}
~~~

Không bắt đầu đếm thời gian firing cho tới khi xác nhận mẫu mới đã xuất hiện trong Prometheus. Nếu metric chưa tới backend, test rule sẽ cho kết quả sai lệch và không giúp chẩn đoán Alertmanager.

## 5. Tạo alert rule có điều kiện và thời gian rõ ràng

Rule thử nghiệm nên đơn giản, có owner, nhãn nhận diện test và thời gian pending đủ ngắn để kiểm thử nhưng vẫn thể hiện được trạng thái Pending.

Ví dụ:

~~~yaml
groups:
  - name: alert-e2e-test
    interval: 15s
    rules:
      - alert: AlertE2EDeliveryTest
        expr: |
          alert_e2e_test_failure{
            service="checkout",
            test_case="delivery-path"
          } == 1
        for: 30s
        labels:
          service: checkout
          owner_team: platform
          severity: warning
          test_run: alert-e2e
        annotations:
          summary: "Kiểm thử E2E alert delivery"
          description: "Metric thử nghiệm đang ở trạng thái lỗi."
          runbook_url: "https://runbooks.example.invalid/alert-e2e"
~~~

Các giá trị interval và for chỉ là ví dụ. Hãy chọn theo scrape interval, evaluation interval và thời gian test cần quan sát. Không dùng rule thử nghiệm để thay đổi SLO hoặc policy production.

### Kiểm tra cú pháp và hành vi rule

Trước khi nạp rule:

~~~bash
promtool check rules alert-e2e-test.yml
~~~

Có thể dùng unit test của Prometheus để xác minh biểu thức và trạng thái theo thời gian. Một test fixture đơn giản:

~~~yaml
rule_files:
  - alert-e2e-test.yml

evaluation_interval: 15s

tests:
  - interval: 15s
    input_series:
      - series: 'alert_e2e_test_failure{service="checkout",test_case="delivery-path"}'
        values: '0 0 1 1 1 1 0 0'
    alert_rule_test:
      - eval_time: 45s
        alertname: AlertE2EDeliveryTest
        exp_alerts: []
      - eval_time: 75s
        alertname: AlertE2EDeliveryTest
        exp_alerts:
          - exp_labels:
              service: checkout
              owner_team: platform
              severity: warning
              test_run: alert-e2e
              test_case: delivery-path
            exp_annotations:
              summary: "Kiểm thử E2E alert delivery"
              description: "Metric thử nghiệm đang ở trạng thái lỗi."
              runbook_url: "https://runbooks.example.invalid/alert-e2e"
~~~

Đây là mẫu minh họa; thời điểm eval_time phải khớp chính xác chuỗi sample, evaluation interval và for trong rule thực tế. Chạy:

~~~bash
promtool test rules alert-e2e-test-test.yml
~~~

Unit test chứng minh logic rule với dữ liệu giả lập. Nó chưa chứng minh scrape, Prometheus-to-Alertmanager, routing hay notification provider hoạt động.

## 6. Xác minh Prometheus chuyển đúng trạng thái

Khi test harness đổi metric từ 0 sang 1:

1. Exporter trả giá trị mới.
2. Prometheus scrape thành công.
3. Query alert trả về series có giá trị 1.
4. Rule chuyển Pending.
5. Sau thời gian for, rule chuyển Firing.
6. Prometheus gửi alert tới Alertmanager.

Theo dõi trạng thái bằng trang Rules của Prometheus hoặc API phù hợp với phiên bản triển khai. Xác nhận:

- Alert name đúng.
- Labels và annotations đúng.
- ActiveAt hoặc thời điểm bắt đầu pending đúng với dự kiến.
- Thời điểm firing không sớm hơn và không trễ quá objective.
- Alertmanager URL trong cấu hình là endpoint thực tế.

Nếu rule firing nhưng không thấy alert ở Alertmanager, kiểm tra cấu hình alerting, kết nối, DNS, TLS, network policy và log của Prometheus. Không chuyển sang kiểm tra contact point trước khi xác nhận Alertmanager đã nhận alert.

## 7. Kiểm tra cấu hình Alertmanager

Alertmanager nhận alert và áp dụng policy. Một cấu hình test có thể route alert thử nghiệm tới receiver riêng:

~~~yaml
route:
  receiver: default
  group_by: [alertname, service, test_run]
  group_wait: 5s
  group_interval: 30s
  repeat_interval: 1h
  routes:
    - matchers:
        - test_run="alert-e2e"
      receiver: e2e-webhook
      group_by: [alertname, service, test_run]
      group_wait: 2s
      group_interval: 10s
      repeat_interval: 1h
      continue: false

receivers:
  - name: default
  - name: e2e-webhook
    webhook_configs:
      - url: http://alert-test-receiver:8080/alerts
        send_resolved: true
~~~

Đây là cấu hình minh họa, cần ghép với các receiver và route hiện có theo cách triển khai. Không thay toàn bộ cấu hình production bằng đoạn ví dụ này.

### Kiểm tra route và grouping

Xác minh:

- Matcher test_run khớp đúng alert.
- Alert được chuyển tới receiver thử nghiệm.
- Grouping key không gộp hai test run hoặc hai service khác nhau.
- Group wait tạo độ trễ nằm trong budget.
- Group interval và repeat interval không làm mất thông báo thay đổi trạng thái.
- Continue không làm alert đi tiếp tới receiver production ngoài ý muốn.

Alertmanager có thể chờ group_wait trước khi gửi notification đầu tiên. Vì vậy, thời điểm alert firing và thời điểm webhook nhận không nhất thiết trùng nhau.

### Kiểm tra inhibition và silence

Trong test:

- Xác minh không có silence cũ match nhãn test.
- Kiểm tra inhibition rule không vô tình suppress alert thử nghiệm.
- Nếu test inhibition, tạo source alert và inhibited alert có labels được thiết kế rõ.
- Xác minh alert bị suppress vẫn tồn tại ở trạng thái phù hợp trong Alertmanager nhưng không tạo notification theo policy.
- Xóa silence và alert fixture sau khi hoàn thành.

Không dùng production silence hoặc inhibition rule rộng để làm test pass. Test phải chứng minh policy đang hoạt động đúng, không che giấu đường gửi bị lỗi.

## 8. Kiểm tra receiver và nội dung notification

Receiver test cần lưu lại tối thiểu:

- Thời gian nhận request.
- HTTP method và endpoint.
- Header cần thiết sau khi đã loại bỏ secret.
- Số alert trong group.
- Alert name, status, labels và annotations.
- External URL hoặc generator URL nếu được gửi.
- Kết quả xác minh chữ ký nếu receiver yêu cầu.
- Response code và thời gian xử lý.

Alertmanager webhook payload thường có trường status ở cấp group và mảng alerts chứa từng alert. Mỗi alert có thể có status firing hoặc resolved. Cần kiểm tra cả cấp group lẫn từng alert thay vì giả định toàn bộ group chỉ có một trạng thái.

### Ví dụ payload webhook rút gọn

~~~json
{
  "receiver": "e2e-webhook",
  "status": "firing",
  "groupLabels": {
    "alertname": "AlertE2EDeliveryTest",
    "service": "checkout",
    "test_run": "alert-e2e"
  },
  "commonLabels": {
    "severity": "warning",
    "owner_team": "platform"
  },
  "alerts": [
    {
      "status": "firing",
      "labels": {
        "alertname": "AlertE2EDeliveryTest",
        "service": "checkout",
        "test_case": "delivery-path"
      },
      "annotations": {
        "summary": "Kiểm thử E2E alert delivery"
      }
    }
  ]
}
~~~

Payload thật có thêm các trường và có thể thay đổi theo phiên bản. Dùng schema chính thức của Alertmanager và kiểm tra phiên bản đang chạy.

### HTTP 2xx chứng minh điều gì?

HTTP 2xx từ webhook receiver chứng minh endpoint đã chấp nhận request ở tầng HTTP. Nó không tự chứng minh:

- Notification provider đã nhận nội dung.
- Chat/email/paging service đã giao tới tài khoản đích.
- Thiết bị của người trực đã hiển thị thông báo.
- Người trực đã đọc hoặc acknowledge.

Nếu cần chứng minh tới từng chặng, receiver phải phát receipt hoặc metric sau khi provider chấp nhận, provider phải có delivery status phù hợp, và hệ thống on-call phải có acknowledgement event. Ghi riêng các mốc này; không đặt tên một HTTP 200 là human delivery.

## 9. Kiểm thử toàn bộ firing notification

Thực hiện kịch bản firing:

1. Tạo test run ID và lưu thời điểm bắt đầu.
2. Xác minh metric ban đầu bằng 0.
3. Xác minh target up và query có series.
4. Chuyển metric sang 1.
5. Chờ scrape và xác nhận query đổi giá trị.
6. Quan sát rule chuyển Pending.
7. Chờ đủ for và xác nhận Firing.
8. Xác nhận Alertmanager nhận alert.
9. Xác nhận route và receiver đúng.
10. Xác nhận receiver trả phản hồi thành công.
11. Xác nhận provider receipt hoặc trạng thái delivery nếu tích hợp có hỗ trợ.
12. Xác nhận thông báo chứa summary, severity, service, owner và runbook link đúng.
13. Lưu timeline và bằng chứng cho test run.

Nếu một bước thất bại, dừng tại đó và ghi rõ chặng đầu tiên không đạt. Không tiếp tục tạo nhiều alert hoặc retry thủ công liên tục vì có thể làm nhiễu kết quả.

## 10. Kiểm thử resolved notification

Thông báo resolved rất quan trọng vì người trực cần biết sự cố đã phục hồi. Một test chỉ xác nhận firing sẽ bỏ qua nửa vòng đời.

Sau khi firing notification được ghi nhận:

1. Chuyển metric thử nghiệm từ 1 về 0.
2. Xác nhận Prometheus scrape giá trị 0.
3. Xác nhận biểu thức alert không còn đúng.
4. Quan sát alert rời firing và chuyển sang resolved/inactive theo rule lifecycle.
5. Xác nhận Prometheus gửi trạng thái kết thúc tới Alertmanager.
6. Xác nhận Alertmanager nhận resolved update.
7. Xác nhận receiver nhận notification có trạng thái resolved nếu send_resolved được bật.
8. Xác nhận provider hoặc kênh đích cập nhật đúng thread/incident nếu hỗ trợ.
9. Xác nhận không còn notification firing lặp lại từ test run.
10. Lưu thời gian phục hồi và receipt cuối cùng.

Nếu Alertmanager receiver không bật send_resolved, không thể mong đợi webhook nhận resolved notification. Cần xác định rõ yêu cầu của từng receiver; một số tích hợp xử lý resolved theo cách riêng.

### Không nhầm resolved với acknowledgement

Resolved có nghĩa điều kiện alert đã hết theo evaluator. Acknowledged có nghĩa người trực đã xác nhận thông báo. Một incident có thể được acknowledge nhưng vẫn firing; cũng có thể alert tự resolved trước khi người trực acknowledge. Theo dõi hai trạng thái riêng.

Nếu hệ thống chat hoặc paging dùng thread, kiểm tra notification resolved có cập nhật đúng thread hoặc đóng đúng incident ID. Đừng chỉ xác nhận có một tin nhắn thứ hai xuất hiện.

## 11. Đo độ trễ theo từng chặng

Định nghĩa các timestamp:

- T0: metric bất thường được tạo tại exporter.
- T1: Prometheus scrape mẫu bất thường.
- T2: rule bắt đầu Pending.
- T3: rule Firing.
- T4: Alertmanager nhận alert.
- T5: Alertmanager gửi notification.
- T6: receiver chấp nhận webhook.
- T7: provider báo accepted hoặc delivered.
- T8: on-call acknowledge, nếu hệ thống có ghi nhận.

Các khoảng thời gian:

| Khoảng | Ý nghĩa |
|---|---|
| T1 − T0 | Độ trễ scrape/ingestion |
| T2 − T1 | Độ trễ evaluation tới pending |
| T3 − T2 | Pending period thực tế |
| T4 − T3 | Độ trễ Prometheus gửi và Alertmanager nhận |
| T5 − T4 | Độ trễ xử lý policy/group wait |
| T6 − T5 | Độ trễ network và receiver |
| T7 − T6 | Độ trễ provider delivery |
| T8 − T7 | Thời gian người trực phản hồi |

Tổng độ trễ từ tín hiệu tới người nhận không chỉ là for. Nó còn gồm scrape interval, evaluation interval, group_wait, network, provider và thiết bị đích.

### Ví dụ ngân sách độ trễ

Giả sử:

- Scrape interval: 15 giây.
- Evaluation interval: 15 giây.
- for: 30 giây.
- group_wait: 5 giây.
- Receiver xử lý: tối đa 2 giây.
- Provider nhận: tối đa 5 giây.

Ngân sách xấp xỉ từ lúc metric đổi đến provider nhận có thể lên tới khoảng 72 giây trong trường hợp lệch pha bất lợi, chưa tính retry hoặc outage. Đây là phép ước lượng cho thiết kế; đo timestamp thực tế để xác nhận.

Nếu objective yêu cầu phát hiện trong 60 giây, cấu hình trên có thể không đạt. Điều chỉnh scrape/evaluation, for hoặc group_wait dựa trên độ ổn định và mức nhiễu; không chỉ giảm mọi timer xuống mức nhỏ nhất.

## 12. Ma trận tình huống kiểm thử

Một bộ test tối thiểu nên bao gồm:

| Tình huống | Kết quả mong đợi | Chặng cần quan sát |
|---|---|---|
| Metric bình thường | Rule Normal, không gửi notification | Exporter, Prometheus |
| Metric vượt ngưỡng ngắn hơn for | Pending rồi trở lại Normal, không page | Rule state |
| Metric vượt ngưỡng đủ for | Firing và notification tới receiver thử | Prometheus, Alertmanager, receiver |
| Metric phục hồi | Resolved notification nếu cấu hình | Prometheus, Alertmanager, receiver |
| Target scrape down | Telemetry/target alert hoạt động theo policy | Scrape, missing series |
| Query trả No Data | Không bị xem nhầm là Normal | Rule evaluation |
| Data source/evaluation error | Error signal hoặc alert riêng | Rule engine |
| Alertmanager không khả dụng | Prometheus retry hoặc báo lỗi theo cơ chế triển khai | Prometheus logs/metrics |
| Receiver trả 5xx | Delivery failure được ghi nhận và retry theo policy | Alertmanager, receiver |
| Receiver chậm | Timeout/latency được đo, không tạo retry storm | Notification pipeline |
| Route label sai | Test phát hiện receiver không đúng | Alertmanager |
| Silence match ngoài ý muốn | Test phát hiện notification bị suppress | Alertmanager |
| Inhibition match ngoài ý muốn | Test phát hiện alert bị chặn | Alertmanager |
| Alert group có nhiều instance | Group payload và labels đúng | Alertmanager, receiver |
| Firing và resolved đến gần nhau | Trạng thái cuối cùng chính xác, không đóng nhầm incident mới | Receiver, incident system |
| Duplicate delivery | Consumer idempotent, không tạo incident trùng | Receiver/provider |

Với các tình huống lỗi, ghi rõ expected behavior: retry, no retry, dead-letter, page telemetry owner hay tạo incident. Không phải mọi lỗi đều nên tạo page cho cùng một đội.

## 13. Kiểm tra retry, duplicate và thứ tự sự kiện

Notification pipeline có thể retry khi receiver timeout hoặc trả lỗi. Một request có thể được gửi nhiều lần. Hệ thống đích cần idempotency để không tạo nhiều ticket hoặc incident cho cùng một alert event.

Kiểm tra:

- Cùng group fingerprint và trạng thái lặp lại không tạo nhiều incident ngoài policy.
- Receiver có idempotency key hoặc logic dedup phù hợp.
- Retry có backoff và giới hạn.
- Delivery ID hoặc fingerprint được ghi nhận để đối chiếu.
- Resolved cũ không đóng incident mới nếu cùng alert name đã firing lại.
- Alert generation hoặc timestamp được dùng để phân biệt các vòng firing.

Nếu receiver xử lý bất đồng bộ, cần durable queue hoặc inbox. Chỉ trả HTTP 2xx sau khi payload được lưu bền vững. Worker có thể retry việc gửi tới provider, nhưng phải đảm bảo side effect không lặp.

## 14. Kiểm tra cấu hình và công cụ

Một số lệnh thường dùng trong quy trình:

~~~bash
# Kiểm tra cú pháp rule files
promtool check rules rules/*.yml

# Chạy unit tests cho rule
promtool test rules tests/alert-rules.test.yml

# Kiểm tra cấu hình Alertmanager
amtool check-config alertmanager.yml

# Liệt kê alert đang được Alertmanager quản lý
amtool alert query --alertmanager.url=http://alertmanager:9093
~~~

Tên option và khả năng có thể khác theo phiên bản công cụ. Chạy lệnh với phiên bản được pin trong CI hoặc container triển khai. Các lệnh này kiểm tra cấu hình và trạng thái; chúng không thay thế test receiver thực tế.

### Phân chia tầng test

| Tầng | Mục tiêu | Công cụ/bằng chứng |
|---|---|---|
| Static validation | Cú pháp và schema hợp lệ | promtool, amtool, config linter |
| Rule unit test | Query và trạng thái pending/firing | promtool test rules |
| Integration test | Prometheus gửi alert tới Alertmanager | Local/test stack, API và logs |
| Routing test | Matcher, grouping, inhibition, silence | Alertmanager test config và receiver |
| Delivery test | Receiver/provider chấp nhận thông báo | Webhook stub, provider sandbox receipt |
| End-to-end test | Firing và resolved đi hết đường | Synthetic metric, test receiver và timeline |
| Continuous canary | Định kỳ xác minh đường gửi còn hoạt động | Test alert và independent watchdog |

CI nên chạy static validation và unit test cho mọi thay đổi rule. Integration/E2E có thể chạy trong pipeline riêng hoặc lịch định kỳ để tránh gửi thông báo thật cho mỗi commit.

## 15. Thiết kế receiver test và bằng chứng

Receiver thử nghiệm nên cung cấp một endpoint có thể:

- Nhận webhook từ Alertmanager.
- Parse payload theo schema.
- Ghi event vào storage hoặc log an toàn.
- Trả mã HTTP có thể cấu hình để thử thành công/thất bại.
- Mô phỏng độ trễ và timeout.
- Phát receipt có test run ID, fingerprint, status và timestamp.
- Cho phép truy vấn lịch sử firing/resolved.

Receipt tối thiểu:

~~~json
{
  "test_run_id": "alert-e2e-2026-001",
  "alert_fingerprint": "example-fingerprint",
  "receiver": "e2e-webhook",
  "status": "accepted",
  "received_at": "2026-12-01T10:00:42Z",
  "alert_status": "firing"
}
~~~

Receipt này chứng minh receiver test đã nhận và lưu payload. Nó không chứng minh một người đã đọc. Nếu cần xác minh acknowledgement, lấy event từ hệ thống on-call và liên kết bằng incident ID hoặc fingerprint.

Không ghi payload đầy đủ nếu chứa thông tin nhạy cảm. Chỉ giữ các trường cần cho test và áp dụng retention ngắn cho dữ liệu thử.

## 16. Continuous test và Dead Man's Switch

Một test E2E chạy một lần chỉ chứng minh đường gửi hoạt động tại thời điểm đó. Để phát hiện sự cố về sau, có thể chạy canary alert định kỳ:

1. Job test tạo metric heartbeat hoặc canary event.
2. Prometheus scrape và đánh giá rule canary.
3. Alertmanager route tới receiver test.
4. Receiver ghi receipt độc lập với Prometheus.
5. Watchdog kiểm tra receipt có đến trước deadline không.
6. Nếu thiếu receipt, watchdog gửi cảnh báo qua một kênh độc lập.

Dead Man's Switch là tín hiệu định kỳ mà hệ thống giám sát kỳ vọng luôn nhận. Nếu tín hiệu biến mất, chính việc không nhận được tín hiệu tạo cảnh báo. Watchdog không nên phụ thuộc hoàn toàn vào cùng Alertmanager/receiver đang được kiểm tra, nếu không một lỗi chung có thể làm cả test lẫn watchdog im lặng.

Canary cần có tên, owner, cadence, deadline và runbook riêng. Không gộp nó vào SLI người dùng hoặc báo cáo availability production.

## 17. Runbook khi test không đi hết đường

Khi E2E thất bại, chẩn đoán từ chặng đầu tiên không đạt:

**Không thấy metric mới**

- Kiểm tra exporter, target discovery, scrape error và labels.
- Kiểm tra network, authentication và scrape interval.
- Xác nhận query dùng đúng metric name và label set.

**Metric có nhưng rule không firing**

- Chạy query trực tiếp.
- Kiểm tra threshold, for, evaluation interval và rule group.
- Kiểm tra No Data/Error và rule load status.
- So sánh timestamp sample với thời điểm test.

**Prometheus firing nhưng Alertmanager không nhận**

- Kiểm tra alerting endpoint và cấu hình Prometheus.
- Kiểm tra kết nối, TLS, DNS và log gửi alert.
- Kiểm tra retry queue hoặc lỗi network.

**Alertmanager nhận nhưng không gửi receiver**

- Kiểm tra matcher, route tree, grouping và continue.
- Kiểm tra silence/inhibition.
- Kiểm tra group_wait và notification timing.
- Kiểm tra contact point và receiver health.

**Receiver nhận nhưng provider không giao**

- Kiểm tra provider API, credential, quota và response.
- Kiểm tra retry/backoff và provider delivery receipt.
- Phân biệt accepted với delivered.

**Firing gửi được nhưng resolved không tới**

- Kiểm tra rule đã thực sự resolved chưa.
- Kiểm tra send_resolved hoặc cấu hình tương đương.
- Kiểm tra receiver/provider có hỗ trợ cập nhật resolved không.
- Kiểm tra resolved có bị grouping, inhibition hoặc policy xử lý khác không.

Không tắt rule, signature, inhibition hoặc kiểm soát xác thực chỉ để làm test pass. Ghi rõ bằng chứng, owner và chặng lỗi trước khi thay đổi cấu hình.

## 18. Tiêu chí pass/fail và báo cáo test

Một lần test được xem là PASS khi:

- Metric thử được scrape và query trả đúng giá trị.
- Rule chuyển Pending/Firing/Resolved đúng theo contract.
- Labels, annotations và fingerprint đúng.
- Alertmanager áp dụng đúng grouping, routing và suppression policy.
- Receiver chấp nhận firing và resolved theo yêu cầu.
- Provider receipt hoặc acknowledgement được xác minh ở mức mà integration hỗ trợ.
- Độ trễ nằm trong objective.
- Không có duplicate side effect.
- Test fixture được cleanup và không để alert firing sót.

Dùng INCONCLUSIVE nếu thiếu bằng chứng ở một hệ thống ngoài phạm vi quan sát, chẳng hạn provider không cung cấp delivery receipt. Không ghi PASS chỉ dựa trên HTTP 2xx ở webhook.

Mẫu báo cáo:

| Trường | Giá trị |
|---|---|
| Test run ID | Định danh duy nhất của lần test |
| Environment | Staging, test tenant hoặc canary production được duyệt |
| Rule / Alertmanager | Phiên bản và cấu hình |
| Metric source | Exporter/job và scrape interval |
| Trigger time | T0 |
| Pending / Firing | T2 / T3 |
| Alertmanager receive | T4 |
| Receiver accepted | T6 |
| Provider delivered | T7 hoặc không hỗ trợ |
| Resolved received | Timestamp resolved |
| End-to-end latency | Các khoảng đo và tổng |
| Result | PASS / FAIL / INCONCLUSIVE |
| First failed stage | Chặng đầu tiên không đạt |
| Evidence | Query, logs, receipt và incident/test ID |
| Cleanup | PASS/FAIL |

## 19. Checklist vận hành

### Metric và rule

- [ ] Metric test có thể điều khiển và có owner.
- [ ] Target scrape thành công và series có đúng labels.
- [ ] Rule query được kiểm tra trực tiếp.
- [ ] promtool check rules và promtool test rules đã chạy.
- [ ] Pending, firing và resolved được quan sát.
- [ ] No Data, Error và scrape failure được thử riêng.

### Alertmanager và receiver

- [ ] Alertmanager nhận đúng alert và fingerprint.
- [ ] Route, grouping, inhibition và silence đúng kỳ vọng.
- [ ] Test alert không tới production receiver ngoài ý muốn.
- [ ] Receiver nhận firing và resolved payload.
- [ ] HTTP acceptance được phân biệt với provider delivery.
- [ ] Retry và duplicate được kiểm thử.

### Kết thúc test

- [ ] Metric được reset hoặc xóa.
- [ ] Test alert đã resolved.
- [ ] Không còn silence, test route hoặc receiver tạm ngoài dự kiến.
- [ ] Receipt và timeline được lưu.
- [ ] Độ trễ được so với objective.
- [ ] Runbook và owner được cập nhật nếu phát hiện gap.
- [ ] Continuous canary hoặc lịch test tiếp theo đã được xác định.

## 20. Bài tập tự kiểm tra

Một test alert có cấu hình for 30 giây, scrape interval 15 giây, evaluation interval 15 giây và Alertmanager group_wait 10 giây. Metric được chuyển từ 0 sang 1. Prometheus báo Firing sau khoảng 45 giây. Alertmanager nhận alert và webhook receiver trả HTTP 200. Không có receipt từ hệ thống paging. Sau đó metric về 0 và Prometheus chuyển Resolved, nhưng receiver không ghi nhận resolved notification.

**Câu hỏi 1:** Có thể kết luận đường cảnh báo đã PASS vì Prometheus Firing và webhook trả 200 không?

**Đáp án gợi ý:** Chưa. HTTP 200 chỉ chứng minh webhook receiver chấp nhận request. Cần receipt từ paging provider hoặc bằng chứng tương đương để xác nhận chặng tiếp theo.

**Câu hỏi 2:** Vì sao firing sau 45 giây không nhất thiết là lỗi?

**Đáp án gợi ý:** Scrape và evaluation interval có thể làm trễ thời điểm phát hiện; for yêu cầu điều kiện duy trì 30 giây. Cần so với ngân sách độ trễ đã định và timestamp thực tế của từng chặng.

**Câu hỏi 3:** Cần kiểm tra gì khi không nhận được resolved notification?

**Đáp án gợi ý:** Xác nhận rule đã resolved, cấu hình send_resolved, trạng thái Alertmanager, receiver/provider support, grouping và policy. Kiểm tra log/receipt thay vì giả định resolved tự động được gửi.

**Câu hỏi 4:** Nếu test receiver nhận cùng firing payload ba lần thì sao?

**Đáp án gợi ý:** Kiểm tra retry, group notification, timeout và idempotency. Consumer cần deduplicate theo fingerprint/event identity và không tạo ba incident cho cùng một alert episode.

**Câu hỏi 5:** Làm thế nào biết đường gửi vẫn hoạt động vào ngày mai?

**Đáp án gợi ý:** Chạy canary định kỳ có receipt và watchdog độc lập. Nếu receipt không tới trước deadline, watchdog báo qua kênh khác với đường đang được kiểm tra.

## Ghi nhớ

Kiểm thử toàn luồng phải chứng minh metric được scrape, rule được đánh giá, alert chuyển Pending/Firing, Alertmanager route đúng, receiver chấp nhận, kênh đích có receipt phù hợp và trạng thái Resolved được chuyển khi metric phục hồi. Tách từng chặng bằng timestamp, test run ID và bằng chứng độc lập. Dùng promtool cho cú pháp và unit test, test stack cho integration, receiver riêng cho delivery và canary định kỳ cho kiểm tra liên tục. HTTP 2xx không đồng nghĩa người trực đã nhận hoặc acknowledge. Chỉ kết luận PASS khi toàn bộ mức bằng chứng đã cam kết được xác minh, cleanup hoàn tất và độ trễ nằm trong objective.
