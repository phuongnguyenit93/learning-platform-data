# Rà soát thay đổi điều kiện, mức khẩn cấp và kênh nhận

Một thay đổi alert rule có thể làm thay đổi thời điểm phát hiện sự cố, số người bị đánh thức và đội chịu trách nhiệm xử lý. Chỉ sửa một ngưỡng trong PromQL cũng có thể khiến cảnh báo chuyển từ ticket sang page; đổi một label `severity` có thể làm Alertmanager chọn receiver khác; thay `group_by` có thể gom các vùng độc lập vào cùng notification. Vì vậy, review alert-as-code cần xem toàn bộ hành vi từ điều kiện firing tới người nhận cuối cùng.

Trong `DEVOPS_ALERTING_STRATEGY`, mục tiêu của review là xác nhận ba câu hỏi: điều kiện mới có phát hiện đúng tác động không, mức khẩn cấp có tương xứng với hành động cần thiết không, và cảnh báo có tới đúng người qua đúng kênh trong thời gian yêu cầu không. Bài học này hướng dẫn đọc diff, kiểm tra logic và ngưỡng, rà soát severity/urgency, đánh giá route/receiver, viết test, triển khai có kiểm soát và chuẩn bị rollback.

## 1. Review hành vi đầu-cuối, không chỉ dòng PromQL

Một alert thường đi qua nhiều lớp:

1. Metric hoặc log-derived metric được thu thập.
2. Prometheus đánh giá biểu thức và trạng thái pending/firing/resolved.
3. Alert labels và annotations được tạo.
4. Alertmanager áp dụng route, grouping, inhibition và silence.
5. Receiver chuyển notification tới paging provider, chat, email hoặc ticketing.
6. Paging/on-call platform chọn người trực, quản lý acknowledgement và escalation.
7. Người nhận thực hiện triage theo runbook.

Review chỉ biểu thức PromQL mà bỏ qua route và receiver có thể bỏ sót thay đổi nguy hiểm. Ví dụ, biểu thức không đổi nhưng `severity` chuyển từ `warning` sang `critical` có thể bắt đầu page 24/7. Ngược lại, điều kiện được nâng mức nhưng route không có receiver tương ứng có thể vẫn gửi vào digest.

Với mỗi pull request, xác định rõ:

- Alert nào được thêm, sửa, đổi tên hoặc xóa?
- Điều kiện và thời điểm firing/resolved thay đổi thế nào?
- Label nào ảnh hưởng severity, owner, grouping hoặc routing?
- Receiver và kênh nhận nào bị tác động?
- Ai sẽ bị page, trong lịch nào và với response objective nào?
- Có test chứng minh hành vi cũ được giữ hoặc thay đổi có chủ đích không?
- Có cách rollback nhanh nếu page storm hoặc missed detection xuất hiện không?

## 2. Đọc diff theo các vùng có thể thay đổi hành vi

Khi review diff, phân loại thay đổi thay vì chỉ đọc từng dòng riêng lẻ:

| Vùng thay đổi | Điều cần kiểm tra | Rủi ro nếu bỏ sót |
|---|---|---|
| Metric/selector | Tên metric, label selector, đơn vị và nguồn dữ liệu | Rule luôn false, luôn true hoặc đo sai service |
| Aggregation | `sum`, `avg`, `max`, `by`, `without` và vector matching | Gộp nhầm vùng/tenant hoặc che một nhóm bị lỗi |
| Threshold | Giá trị, đơn vị, baseline và SLO | Page quá nhiều hoặc phát hiện muộn |
| Window | Range vector, evaluation interval và `for` | Nhạy với spike hoặc trì hoãn cảnh báo |
| Missing data | Series absent, scrape failure, zero traffic, NaN | Hệ thống mất telemetry nhưng trông như khỏe |
| Alert labels | `severity`, `urgency`, `team`, `service`, `region` | Route sai hoặc fingerprint thay đổi ngoài ý muốn |
| Annotations | Summary, description, runbook, dashboard | Người nhận không biết tác động và hành động |
| Alertmanager route | Matcher, thứ tự, `continue`, time interval | Cảnh báo đi sai hoặc tới nhiều receiver |
| Grouping/inhibition | `group_by`, `group_wait`, `group_interval`, source/target | Notification storm hoặc chặn nhầm page |
| Receiver/channel | Paging, chat, ticket, email, resolved behavior | Không có người nhận hoặc page không được chuyển cấp |

Nếu một pull request thay đổi nhiều lớp, yêu cầu mô tả tác động tổng thể. Tên file hoặc commit message “tune threshold” không đủ để đánh giá nếu PR cũng thay routing và severity.

## 3. Kiểm tra điều kiện PromQL và ý nghĩa dữ liệu

Trước khi đánh giá con số threshold, hãy xác nhận biểu thức đang đo đúng đại lượng:

- Metric là counter, gauge hay histogram component?
- Có dùng `rate()`/`increase()` đúng cho counter không?
- Có reset counter hoặc scrape gap ảnh hưởng kết quả không?
- Đơn vị là giây, mili giây, byte, request/giây hay tỷ lệ phần trăm?
- Mẫu số có thể bằng 0 hoặc không tồn tại không?
- Aggregation có giữ lại các chiều cần phân biệt như service, region và operation không?
- Vector matching có thể ghép nhầm series hoặc loại bỏ series không?
- Dữ liệu có thể bị trễ hoặc được scrape từ cache không?

Ví dụ, nếu metric `http_request_duration_seconds` là histogram, không so sánh trực tiếp `_bucket` với số mili giây. Hãy tính quantile từ bucket hoặc dùng metric phù hợp. Nếu metric tỷ lệ được tính bằng error counter chia request counter, kiểm tra cả volume thấp và trường hợp mẫu số không có.

Một biểu thức có thể syntactically hợp lệ nhưng không có series khi một label mới được thêm hoặc target biến mất. Review cần kiểm tra dữ liệu thật trong Prometheus, không chỉ xác nhận YAML parse được.

## 4. Đánh giá thay đổi threshold bằng SLO và dữ liệu lịch sử

Không chọn threshold chỉ vì con số tròn hoặc vì page gần đây quá nhiều. Hãy liên hệ điều kiện alert với tác động người dùng và response objective.

Với alert availability/error rate, kiểm tra:

- Error ratio có dùng cùng định nghĩa SLI với SLO không?
- Có volume guard phù hợp hay không?
- Cửa sổ ngắn và dài có phát hiện cả suy giảm nhanh lẫn suy giảm kéo dài không?
- Threshold mới có làm alert fire muộn hơn thời điểm cần hành động không?
- Tỷ lệ false positive và missed detection thay đổi thế nào khi replay dữ liệu lịch sử?

Với alert latency, kiểm tra:

- Đang dùng average, p95 hay p99 và vì sao?
- Histogram bucket có đủ độ phân giải quanh ngưỡng không?
- Quantile được tính sau khi tổng hợp bucket đúng cách chưa?
- Traffic thấp có làm percentile dao động quá mạnh không?
- Ngưỡng có dành đủ latency budget cho các dependency khác không?

Với saturation, kiểm tra metric có tương quan với tác động không. CPU cao trong một batch có thể bình thường; CPU cao cùng queue wait, latency và error rate tăng là tín hiệu mạnh hơn.

Hãy replay rule cũ và mới trên các khoảng dữ liệu đại diện: ngày bình thường, traffic cao/thấp, deploy, incident thật và near miss. Ghi rõ alert bắt đầu sớm/muộn bao nhiêu, số page thay đổi và các trường hợp mới bị bỏ sót.

## 5. Review cửa sổ thời gian và trạng thái alert

Các trường thời gian có tác động khác nhau:

- Range vector như `[5m]` xác định dữ liệu được dùng trong phép tính.
- Evaluation interval xác định tần suất rule được đánh giá.
- `for` yêu cầu điều kiện duy trì trước khi alert chuyển firing.
- `keep_firing_for` giữ alert ở firing thêm một khoảng sau khi điều kiện không còn đúng, nếu phiên bản Prometheus hỗ trợ.
- Alertmanager `group_wait` trì hoãn notification đầu tiên để gom alert liên quan.
- `group_interval` điều tiết cập nhật cho group đã thông báo.
- `repeat_interval` điều tiết notification nhắc lại khi group vẫn firing.

Không nhầm `for` với `group_wait`: `for` ảnh hưởng thời điểm alert firing; `group_wait` chỉ bắt đầu sau khi Alertmanager nhận alert firing. Không dùng `keep_firing_for` để che một điều kiện sai hoặc kéo dài page không có lý do.

Khi thay đổi thời gian, hãy kiểm tra:

1. Thời điểm firing mới so với SLO và thời gian cần phản ứng.
2. Spike ngắn có còn tạo page không.
3. Alert có flapping quanh ngưỡng không.
4. Khi metric biến mất, alert có chuyển trạng thái ngoài dự kiến không.
5. Notification resolved có tới đúng receiver không.
6. Thời gian từ điều kiện sai đến resolved có phù hợp quy trình không.

Ví dụ thay `for: 1m` thành `for: 10m` có thể giảm page do spike nhưng cũng làm phát hiện sự cố kéo dài muộn thêm nhiều phút. PR cần nêu bằng chứng cho trade-off đó.

## 6. Phân biệt severity, urgency và response objective

`severity` mô tả mức độ tác động; `urgency` mô tả mức độ cần hành động ngay; response objective xác định thời gian mục tiêu cho acknowledgement, triage hoặc mitigation. Một nhãn thay đổi có thể làm thay đổi lịch trực và kênh nhận.

Ví dụ mapping tham khảo:

| Phân loại | Tác động | Kênh thường dùng | Kỳ vọng phản ứng |
|---|---|---|---|
| Critical / Immediate | Tác động lớn, cần can thiệp ngay | Paging/mobile push, incident channel | Acknowledge trong vài phút theo chính sách trực |
| High / Urgent | Suy giảm đáng kể, cần xử lý trong ca trực | Priority on-call hoặc paging theo policy | Triage trong thời gian ngắn đã định nghĩa |
| Warning / Business-hours | Có rủi ro nhưng có thể chờ giờ làm việc | Ticket hoặc operations queue | Có owner và deadline theo lịch làm việc |
| Info | Xu hướng hoặc thông tin không cần hành động ngay | Dashboard, digest hoặc chat | Review theo lịch |

Đây là mapping minh họa; tổ chức cần có taxonomy và SLA/OLA chính thức. Không nâng severity chỉ để ép một receiver gửi page nếu tác động thực tế không thay đổi. Nếu cần thay kênh vì owner hoặc response target thay đổi, hãy biểu diễn rõ bằng label/policy có định nghĩa.

Khi review mức khẩn cấp, hỏi:

- Người dùng đang chịu tác động gì và phạm vi bao nhiêu?
- Có workaround không? Rủi ro tăng nhanh tới đâu?
- Có cần đánh thức người trực ngoài giờ không?
- Người nhận có hành động cụ thể trong thời gian yêu cầu không?
- Nếu chờ tới giờ làm việc, hậu quả là gì?
- Alert có đủ bằng chứng để page ngay hay cần xác minh bổ sung?

## 7. Kiểm tra labels ảnh hưởng tới routing

Các label thường dùng để định tuyến:

```yaml
labels:
  service: checkout
  environment: production
  region: ap-southeast-1
  team: payments
  severity: critical
  urgency: immediate
```

Review cần xác nhận:

- Giá trị có nằm trong tập chuẩn đã được route hỗ trợ không?
- `team` có phải owner hiện tại không?
- `environment` có phân biệt production và staging không?
- `region` có cần giữ để chọn đội hoặc tránh gộp phạm vi không?
- Thay đổi label có làm fingerprint đổi và tạo notification mới không?
- Có label động hoặc ID request làm tăng cardinality không?
- Label mới có làm alert không khớp route và rơi về receiver mặc định không?

Giữ labels ổn định và có cardinality giới hạn. Đưa mô tả biến động, giá trị đo, request ID và stack trace vào annotations hoặc log/trace có kiểm soát truy cập.

## 8. Review route tree và thứ tự matcher

Alertmanager route tree quyết định receiver. Route gốc cần có receiver mặc định; route con lọc theo matcher; `continue: true` cho phép tiếp tục xét các route cùng cấp sau khi một route khớp.

Ví dụ:

```yaml
route:
  receiver: operations-chat
  routes:
    - matchers:
        - urgency="immediate"
      receiver: oncall-page
      continue: true

    - matchers:
        - urgency="immediate"
      receiver: incident-chat

    - matchers:
        - urgency="business-hours"
      receiver: work-ticket
```

Alert Immediate khớp route đầu, gửi tới `oncall-page`, rồi tiếp tục route kế tiếp để gửi `incident-chat`. Nếu bỏ `continue: true`, route đầu tiên khớp có thể kết thúc quá trình xét sibling route và alert không tới chat.

Khi review route:

- Kiểm tra route cụ thể và tổng quát có thứ tự hợp lý không.
- Xác nhận `continue` chỉ bật khi thực sự muốn nhiều receiver.
- Kiểm tra nested routes và inherited settings.
- Kiểm tra route mặc định khi thiếu label hoặc giá trị không hợp lệ.
- Kiểm tra time interval, timezone, mute/active interval và behavior ngoài giờ.
- Xác nhận receiver được khai báo và endpoint/credential được quản lý an toàn.

Không suy luận route chỉ từ tên receiver. Hãy mô phỏng hoặc kiểm thử tập label thực tế để xác nhận alert đi tới đâu.

## 9. Đánh giá thay đổi kênh nhận

Mỗi kênh có mức độ gián đoạn, độ tin cậy và khả năng lưu ngữ cảnh khác nhau:

| Kênh | Phù hợp với | Điểm cần review |
|---|---|---|
| Paging/mobile push | Sự cố cần phản ứng ngay | Lịch trực, acknowledgement, escalation và fallback |
| SMS/voice | Fallback theo escalation hoặc page khẩn cấp | Provider quota, chi phí, retry và số điện thoại được quản lý |
| Incident chat | Phối hợp và cập nhật sự cố | Grouping, thread, nội dung, quyền truy cập và người theo dõi |
| Ticket/issue tracker | Công việc có owner/deadline, không cần đánh thức | Dedup, priority mapping, SLA và trạng thái resolved |
| Email/digest | Báo cáo hoặc cảnh báo ít khẩn cấp | Tần suất, danh sách nhận và khả năng bị bỏ qua |
| Dashboard/event stream | Quan sát và điều tra | Retention, quyền truy cập và khả năng tìm kiếm |

Khi chuyển từ chat sang paging, cần xác nhận lịch trực và escalation đã được cấu hình. Khi chuyển từ page sang ticket, phải có owner, deadline và điều kiện nâng cấp nếu tác động tăng. Khi thêm receiver, kiểm tra nguy cơ fan-out và duplicate incident.

## 10. Kiểm tra grouping, inhibition và repeat policy

Một thay đổi `group_by` có thể giảm notification nhưng cũng có thể trộn hai sự cố độc lập. Hãy kiểm tra các label phân biệt owner, service, environment, region hoặc hành động.

Với inhibition, xác nhận source/target matcher và các label `equal` đủ hẹp. Không để một warning chặn critical độc lập. Kiểm thử khi source resolved để đảm bảo target còn firing được thông báo lại.

Với `group_wait`, `group_interval` và `repeat_interval`, xác nhận thời gian gửi phù hợp urgency. Không dùng `repeat_interval` thay cho escalation policy của paging provider. Nếu receiver đã acknowledge, kiểm tra hệ thống có tiếp tục gửi reminder ngoài ý muốn không.

Mọi thay đổi suppression cần có metric/log để biết alert nào được group, inhibit, silence, defer hoặc drop. Không chấp nhận thay đổi làm mất khả năng truy vết.

## 11. Kiểm tra nội dung notification và resolved behavior

Người nhận cần hiểu ngay:

- Điều gì đang xảy ra?
- Dịch vụ, môi trường, vùng và phạm vi nào bị ảnh hưởng?
- Mức độ và hành động đầu tiên là gì?
- Ai là owner và response target nào áp dụng?
- Runbook và dashboard ở đâu?

Review annotations và template trên đúng kênh thực tế. Một template có thể hoạt động trong email nhưng bị cắt trên push hoặc lỗi định dạng trong chat. Không đưa secret, token, dữ liệu cá nhân hoặc payload nhạy cảm vào notification.

Kiểm tra cả firing và resolved. Nếu bật `send_resolved`, receiver có hỗ trợ không? Resolved của một alert member có bị diễn đạt nhầm thành toàn dịch vụ phục hồi không? Incident có thể vẫn mở dù metric đã resolved; nội dung cần phân biệt hai trạng thái.

## 12. Kiểm thử bằng promtool và công cụ cấu hình

Với Prometheus rule files, tối thiểu chạy kiểm tra cú pháp:

```bash
promtool check rules path/to/alerts.yml
```

Khi thay đổi điều kiện, viết hoặc cập nhật unit test:

```bash
promtool test rules path/to/alerts_test.yml
```

Test nên bao gồm:

- Điều kiện bình thường không firing.
- Ngưỡng vừa vượt và vượt kéo dài.
- Spike ngắn không được page nếu policy yêu cầu `for`.
- Traffic thấp hoặc mẫu số bằng 0.
- Series absent, scrape failure và counter reset.
- Label output, severity, team và annotation đúng.
- Alert firing và resolved ở đúng thời điểm.

Với Alertmanager, kiểm tra cấu hình bằng công cụ phù hợp phiên bản, ví dụ:

```bash
amtool check-config path/to/alertmanager.yml
```

Ngoài parse check, cần test route matching với các tập label đại diện: critical production, warning production, staging, thiếu team, urgency không hợp lệ và region khác. Xác nhận receiver thực tế cho từng trường hợp. Cú pháp và khả năng test route có thể khác theo phiên bản Alertmanager; dùng đúng phiên bản đang triển khai.

## 13. Ví dụ test rule cho threshold và severity

Giả sử alert cần firing khi error ratio vượt 5% liên tục 3 phút. Test file có thể mô tả chuỗi sample và trạng thái mong đợi:

```yaml
rule_files:
  - alerts.yml

evaluation_interval: 1m

tests:
  - interval: 1m
    input_series:
      - series: 'api_requests_total{service="checkout",result="error"}'
        values: '0+10x8'
      - series: 'api_requests_total{service="checkout",result="all"}'
        values: '0+100x8'
    alert_rule_test:
      - eval_time: 5m
        alertname: ApiErrorRatioHigh
        exp_alerts: []
```

Đây là khung minh họa để cho thấy test cần khai báo input series và thời điểm đánh giá; biểu thức rule, counter values và expected labels phải được đồng bộ với metric thực tế. Một test hoàn chỉnh cần có case dưới ngưỡng, vượt ngưỡng đủ lâu, vượt ngưỡng ngắn hơn `for`, và resolved sau khi metric phục hồi. Không sao chép test mẫu mà không kiểm tra semantics của counter và `rate()`.

## 14. Review thay đổi nhiều rule và phụ thuộc chung

Một PR có thể sửa recording rule được nhiều alert sử dụng. Khi đó, kiểm tra tác động lan truyền:

- Rule downstream nào dùng recording metric này?
- Đơn vị hoặc label schema có thay đổi không?
- Có dashboard, SLO query hoặc autoscaling policy nào dùng chung không?
- Rule evaluation order có phụ thuộc group hoặc file load order không?
- Có khoảng thời gian hai phiên bản rule cùng tồn tại và tạo duplicate alert không?
- Rename alert có ảnh hưởng dashboard, silence, inhibition, route hoặc tài liệu runbook không?

Thay đổi tên alert có thể tạo fingerprint mới và notification mới. Nếu rename là cần thiết, ghi rõ migration impact và thời điểm triển khai. Đừng xóa rule cũ trước khi các tham chiếu và silence liên quan được kiểm tra.

## 15. Review security và cấu hình receiver

Alert-as-code có thể chứa webhook URL, secret reference, credential hoặc thông tin nội bộ. Review cần bảo đảm:

- Không commit token, password hoặc API key dạng plaintext.
- Secret được tham chiếu từ secret manager hoặc cơ chế an toàn của môi trường.
- Receiver endpoint dùng TLS và xác thực theo yêu cầu.
- Notification không chứa dữ liệu nhạy cảm.
- Route không gửi alert production tới kênh thử nghiệm hoặc bên ngoài ngoài ý muốn.
- Thay đổi quyền truy cập channel và danh sách người nhận được xem xét.
- Retry/timeout không tạo request storm hoặc gửi lặp side effect.

Nếu thay endpoint, kiểm tra môi trường, authentication, timeout, retry và behavior khi endpoint trả lỗi. Một receiver có cấu hình hợp lệ vẫn có thể không giao được notification; cần kiểm thử delivery thật ở staging.

## 16. Triển khai có kiểm soát và phương án rollback

Với thay đổi có thể ảnh hưởng nhiều người trực, nên có kế hoạch triển khai:

1. Chạy syntax check và unit test trước merge.
2. Replay dữ liệu lịch sử để so sánh rule cũ/mới.
3. Deploy vào staging hoặc route thử nghiệm với receiver không page production.
4. Xác nhận firing, resolved, grouping, route và nội dung notification.
5. Triển khai production theo phạm vi phù hợp, có người theo dõi.
6. Theo dõi page volume, actionable rate, missed detection, delivery latency và SLO impact.
7. Rollback nếu có page storm, route sai, critical bị chặn hoặc phát hiện muộn ngoài giới hạn.

Rollback cần biết rõ phiên bản rule/config trước đó và các thay đổi phụ thuộc. Nếu đã đổi severity hoặc route, rollback cả hai lớp liên quan; chỉ revert PromQL có thể không khôi phục đúng kênh nhận.

Không để một alert rule mới page toàn bộ đội ngay lần đầu nếu chưa test. Có thể dùng receiver staging hoặc route shadow để xác minh điều kiện, nhưng phải bảo đảm shadow không tạo duplicate incident hoặc che khuất alert production hiện hữu.

## 17. Những tình huống bắt buộc phải kiểm tra trước khi approve

Với thay đổi threshold/condition:

- Dưới ngưỡng, vừa vượt ngưỡng và vượt kéo dài.
- Spike ngắn, flapping và metric absent.
- Traffic thấp, không có traffic và counter reset.
- Một region/instance lỗi trong khi phần còn lại khỏe.
- Label mới, label thiếu và vector matching không có series.

Với thay đổi severity/urgency:

- Alert critical có thật sự cần phản ứng ngoài giờ không?
- Warning có thể chờ giờ làm việc và có ticket owner/deadline không?
- Severity escalation có tạo page mới ngay không?
- Alert resolved có giữ đúng ý nghĩa và không đóng nhầm incident không?

Với thay đổi channel/route:

- Alert production tới đúng team và lịch trực không?
- Route mặc định xử lý alert thiếu label thế nào?
- `continue` có gây gửi trùng ngoài dự kiến không?
- Paging provider có acknowledgement/escalation không?
- Receiver outage có được phát hiện và có fallback không?
- Notification có đủ thông tin trên thiết bị thực tế không?

## 18. Checklist review pull request

Trước khi approve, xác nhận các mục sau:

- [ ] Mô tả PR nêu lý do thay đổi và hành vi trước/sau.
- [ ] Metric, đơn vị, selector và aggregation đúng với SLI.
- [ ] Threshold có căn cứ từ SLO, baseline hoặc incident evidence.
- [ ] Range window, `for` và các timer khác phù hợp response objective.
- [ ] Missing data, low traffic và telemetry failure có hành vi rõ ràng.
- [ ] Labels ổn định, cardinality giới hạn và owner chính xác.
- [ ] Severity/urgency mapping tương xứng với tác động và hành động.
- [ ] Route tree, matcher, `continue` và default receiver đã được kiểm tra.
- [ ] Channel có lịch trực, acknowledgement, escalation và fallback phù hợp.
- [ ] Grouping, inhibition, silence và repeat behavior không chặn nhầm page.
- [ ] Firing/resolved notification và nội dung runbook đã được kiểm thử.
- [ ] `promtool`/`amtool` checks và test cases phù hợp đã chạy.
- [ ] Có replay hoặc so sánh lịch sử cho thay đổi threshold đáng kể.
- [ ] Receiver/security config không lộ secret hoặc gửi sai môi trường.
- [ ] Có rollout, theo dõi sau triển khai và rollback plan.

## 19. Những lỗi review thường gặp

- **Chỉ xem threshold mới:** bỏ qua label severity hoặc route có thể làm thay đổi người nhận.
- **Chỉ xem severity:** không xác minh matcher và receiver thực tế.
- **Coi `promtool check rules` là đủ:** parse thành công không chứng minh logic đúng hoặc page tới đúng người.
- **Không test missing series:** metric mất có thể làm alert biến mất thay vì firing.
- **Đổi tên alert tùy tiện:** fingerprint mới có thể tạo notification mới và làm silence cũ không còn khớp.
- **Gom quá rộng:** giảm số notification nhưng che mất region hoặc owner độc lập.
- **Đẩy warning thành page để tăng chú ý:** làm giảm chất lượng paging và gây mệt mỏi cho người trực.
- **Chuyển page thành ticket không có SLA:** cảnh báo có thể không bao giờ được xử lý.
- **Không replay lịch sử:** thay đổi giảm false positive ở một incident nhưng làm missed detection ở trường hợp khác.
- **Không chuẩn bị rollback:** khi page storm xảy ra, đội không biết khôi phục cả rule và route thế nào.

## 20. Danh sách kiểm tra sau khi triển khai

Sau khi merge/deploy, theo dõi:

- Số lần firing và số notification theo alert/urgency/channel.
- Tỷ lệ page actionable và no-action.
- Thời gian từ condition true tới firing, gửi notification và acknowledgement.
- Số alert rơi vào default/fallback receiver.
- Số notification bị inhibition, silence, defer hoặc retry.
- Missed detection, incident phát hiện từ nguồn khác và SLO/error-budget impact.
- Tỷ lệ receiver delivery failure và escalation do không acknowledge.
- Phản hồi của người trực trong các ca đầu tiên sau thay đổi.

Nếu kết quả khác dự đoán, ghi nhận bằng chứng và rollback hoặc mở follow-up có owner. Không chờ tới kỳ review tháng nếu critical page bị chặn hoặc alert mới gây storm ngay sau deploy.

Rà soát thay đổi điều kiện, mức khẩn cấp và kênh nhận giúp bảo đảm alert-as-code phản ánh đúng chính sách vận hành. Khi review toàn bộ đường đi từ metric tới receiver, kiểm chứng bằng test và dữ liệu lịch sử, rồi theo dõi sau triển khai với phương án rollback rõ ràng, đội có thể thay đổi alert một cách có kiểm soát mà vẫn bảo vệ tín hiệu khẩn cấp và tránh làm quá tải người trực.
