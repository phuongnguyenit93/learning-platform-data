# Theo dõi cảnh báo sai, lặp lại và không có chủ sở hữu

Một hệ thống cảnh báo có thể vẫn hoạt động về mặt kỹ thuật nhưng làm đội trực mất khả năng tập trung. Cảnh báo sai khiến người vận hành điều tra vấn đề không tồn tại; cảnh báo lặp khiến cùng một sự cố tạo ra nhiều lần paging; cảnh báo không có chủ sở hữu bị chuyển qua lại hoặc nằm im trong một kênh không ai theo dõi. Nếu chỉ đo số alert firing hoặc số notification đã gửi, tổ chức không biết cảnh báo nào thực sự giúp giảm thời gian xử lý sự cố.

Bài học này thuộc chương **Đánh giá và cải tiến** của module **DEVOPS_ALERTING_STRATEGY** — thiết kế cảnh báo vận hành có thể hành động dựa trên tín hiệu sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Trọng tâm là xây dựng vòng phản hồi dựa trên dữ liệu để phân loại cảnh báo sai, lặp lại và thiếu owner; sửa nguyên nhân trong rule, metadata hoặc routing; sau đó xác nhận chất lượng có cải thiện mà không làm mất tín hiệu quan trọng.

Sau bài học, người vận hành có thể:

- Phân biệt false positive, duplicate notification, repeat reminder, flapping, symptom alert và incident tái diễn.
- Xây dựng sổ theo dõi alert episode và liên kết alert với notification, incident, owner và hành động xử lý.
- Định nghĩa chỉ số chất lượng cảnh báo có mẫu số rõ ràng và phân tích theo severity, service, team.
- Phát hiện alert thiếu owner, owner không hợp lệ, route sai hoặc runbook không còn dùng được.
- Thực hiện review định kỳ, phân công người sửa và theo dõi hiệu quả sau thay đổi.
- Dùng grouping, inhibition, threshold, duration và SLO burn rate để giảm nhiễu có kiểm soát.
- Kiểm thử lại các tình huống đã từng gây cảnh báo sai hoặc mất cảnh báo.

## 1. Xem chất lượng cảnh báo như một phần của độ tin cậy

Một alert tốt phải giúp người nhận quyết định hoặc hành động. Alert có thể đúng về mặt dữ liệu nhưng vẫn kém chất lượng nếu không có owner, không nêu tác động, không có runbook hoặc lặp lại mà không cung cấp thông tin mới.

Nên đánh giá chất lượng theo bốn câu hỏi:

1. **Đúng:** tín hiệu có phản ánh trạng thái hoặc tác động thực tế không?
2. **Có thể hành động:** người nhận có biết cần kiểm tra hoặc làm gì không?
3. **Đúng người:** alert có tới đội chịu trách nhiệm trong thời gian phù hợp không?
4. **Đúng lúc và đủ một lần:** notification có đến kịp thời, tránh lặp vô ích nhưng vẫn nhắc lại khi sự cố chưa được xử lý không?

Không nên gộp tất cả vấn đề vào một nhãn “noisy”. Một cảnh báo sai do ngưỡng không phù hợp cần cách sửa khác với một alert đúng nhưng được gửi 20 lần, hoặc một alert không có owner. Phân loại chính xác giúp chọn biện pháp sửa đúng.

Một vòng cải tiến điển hình:

~~~mermaid
flowchart LR
  A["Alert và notification events"] --> B["Phân loại / review"]
  B --> C["Xác định nguyên nhân"]
  C --> D["Sửa rule, owner hoặc route"]
  D --> E["Kiểm thử và triển khai"]
  E --> F["Theo dõi chỉ số sau thay đổi"]
  F --> B
~~~

Vòng phản hồi phải có người chịu trách nhiệm, thời hạn và bằng chứng hoàn tất. Nếu chỉ ghi nhận “alert noisy” trong buổi họp mà không có thay đổi cụ thể, chất lượng sẽ không cải thiện.

## 2. Phân biệt các loại nhiễu

### False positive — cảnh báo sai

False positive là alert được phát ra nhưng điều kiện cảnh báo không phản ánh vấn đề mà rule được thiết kế để phát hiện, hoặc không có tác động/điều kiện cần hành động sau khi đã xác minh. Ví dụ:

- Một spike ngắn do deploy hoặc scrape jitter kích hoạt alert dù SLO không bị ảnh hưởng.
- Metric thiếu dữ liệu bị diễn giải thành giá trị 0 hoặc một trạng thái lỗi không đúng.
- Ngưỡng cố định không phù hợp với mùa vụ hoặc mức tải bình thường.
- Probe kiểm tra endpoint phụ trợ lỗi nhưng luồng người dùng vẫn hoạt động.
- Alert được kích hoạt bởi dữ liệu thử nghiệm hoặc health check không thuộc tập SLI.

Không kết luận false positive chỉ vì alert tự chuyển resolved trước khi người trực mở dashboard. Sự cố ngắn vẫn có thể ảnh hưởng người dùng. Hãy kiểm tra timestamp, metric, log, trace, deployment, SLO và phản hồi của consumer trước khi phân loại.

### Duplicate notification — thông báo trùng

Duplicate notification là nhiều notification biểu diễn cùng một alert episode hoặc cùng một incident trong khoảng thời gian mà người nhận không có thêm thông tin cần thiết. Ví dụ hai Prometheus replica tạo alert giống nhau, hoặc cùng một nhóm alert được gửi từ nhiều Alertmanager cluster độc lập.

Để xác định duplicate, cần so sánh alert fingerprint, group key, incident ID, trạng thái firing/resolved và thời điểm gửi. Hai alert có cùng tên nhưng khác service hoặc region có thể là hai vấn đề độc lập, không nên gộp chỉ vì nội dung summary giống nhau.

### Repeat reminder — nhắc lại

Alertmanager có thể gửi lại notification theo repeat_interval khi group vẫn firing. Đây là hành vi có chủ đích để nhắc đội trực về sự cố chưa được xử lý. Repeat reminder không tự động là duplicate. Nó trở thành nhiễu khi nhắc quá dày, không thay đổi nội dung, không phản ánh trạng thái acknowledge hoặc không phù hợp với mức nghiêm trọng.

Cần phân biệt notification đầu tiên, cập nhật group, reminder định kỳ và notification do thay đổi trạng thái. Khi review, hãy hỏi reminder có giúp thúc đẩy hành động hoặc chuyển cấp hay chỉ làm tăng số lần ping.

### Flapping — trạng thái dao động

Flapping xảy ra khi alert liên tục chuyển giữa firing và resolved trong một khoảng ngắn. Nguyên nhân có thể là tín hiệu sát ngưỡng, cửa sổ đo quá ngắn, dữ liệu không ổn định hoặc service thực sự dao động. Flapping khác với duplicate vì trạng thái của alert thay đổi nhiều lần.

Có thể giảm flapping bằng cách điều chỉnh cửa sổ đo, yêu cầu điều kiện duy trì trong một khoảng thời gian, dùng hysteresis nếu hệ thống hỗ trợ hoặc thiết kế threshold có khoảng phục hồi riêng. Không tăng thời gian chờ một cách máy móc nếu nó làm chậm phát hiện sự cố nghiêm trọng.

### Symptom alert — cảnh báo triệu chứng

Một dependency lỗi có thể làm nhiều consumer phát cảnh báo latency, error rate hoặc queue backlog. Các alert triệu chứng có thể cùng bắt nguồn từ một sự cố nhưng vẫn hữu ích vì mỗi consumer có mức tác động và SLO riêng.

Dùng dependency metadata, grouping và inhibition có phạm vi hẹp để giảm page trùng. Giữ alert triệu chứng khi nó biểu thị tác động riêng hoặc cần hành động khác với alert gốc.

### Incident tái diễn

Một alert đã resolved rồi firing lại sau một khoảng thời gian có thể là incident mới hoặc sự cố tái diễn. Không coi mọi lần firing lại là duplicate. Liên kết theo incident window và nguyên nhân đã xác nhận; giữ lịch sử để phát hiện lỗi tái diễn sau deploy hoặc sau biện pháp khắc phục.

| Phân loại | Dấu hiệu | Cách xử lý đầu tiên |
|---|---|---|
| False positive | Điều kiện không phản ánh vấn đề cần phát hiện sau khi xác minh | Kiểm tra metric, threshold, window và tập dữ liệu |
| Duplicate notification | Cùng alert episode/incident bị gửi nhiều lần không có giá trị mới | Kiểm tra fingerprint, group key, HA và receiver |
| Repeat reminder | Notification lặp theo chính sách khi alert vẫn firing | Kiểm tra repeat_interval, acknowledge và escalation |
| Flapping | Firing/resolved luân phiên nhanh | Kiểm tra độ ổn định tín hiệu, cửa sổ và hysteresis |
| Symptom alert | Nhiều consumer cùng phản ánh một dependency lỗi | Liên kết dependency, grouping và inhibition đúng phạm vi |
| Incident tái diễn | Sự cố đã kết thúc rồi xuất hiện lại | Giữ lịch sử, tìm nguyên nhân tái phát và đo recurrence |

## 3. Thu thập dữ liệu đủ để review

Không thể cải tiến nếu chỉ có danh sách alert hiện tại. Cần lưu sự kiện vòng đời và kết quả xử lý ở mức alert episode và notification.

Một bản ghi review hữu ích có thể gồm:

| Trường | Ý nghĩa |
|---|---|
| alert_fingerprint | Danh tính ổn định của alert theo label set |
| alertname | Tên rule tạo alert |
| service / route / region | Phạm vi kỹ thuật hoặc người dùng bị ảnh hưởng |
| severity | Mức độ phản hồi mong đợi |
| owner_team | Đội chịu trách nhiệm |
| owner_status | assigned, unresolved hoặc invalid |
| group_key | Nhóm notification mà Alertmanager gửi |
| incident_id | Sự cố liên quan nếu đã được tạo |
| first_firing_at / last_firing_at | Thời điểm bắt đầu và gần nhất của episode |
| notification_count | Số notification đã phát cho episode/group |
| acknowledged_at | Thời điểm người trực xác nhận |
| disposition | actionable, false_positive, duplicate, flapping, stale hoặc unowned |
| evidence | Liên kết dashboard, log, trace, deployment hoặc incident |
| review_owner / action_due | Người sửa và hạn hoàn thành |

Giữ label set và group key để phân biệt alert identity với notification group. Không dùng request_id, user_id, trace_id hoặc dữ liệu nhạy cảm làm nhãn metric. Các thông tin chi tiết nên được tham chiếu qua log, trace hoặc incident record có kiểm soát truy cập.

Nên kết hợp ít nhất bốn nguồn dữ liệu:

- **Alert events:** firing, resolved, labels, annotations, fingerprint và thời gian.
- **Notification events:** receiver, group key, send attempt, kết quả gửi và repeat.
- **On-call/incident events:** acknowledge, escalation, incident ID, người xử lý và disposition.
- **Ownership catalog:** owner hiện tại, escalation policy, runbook và trạng thái còn hiệu lực.

Nếu các nguồn dùng ID khác nhau, tạo quy tắc liên kết rõ ràng. Ví dụ, notification group có thể chứa nhiều alert fingerprint; một incident có thể liên kết nhiều group. Không ép một incident thành một alert hoặc một notification nếu quan hệ thực tế là nhiều-nhiều.

### Phân biệt episode và notification

Một alert episode là khoảng thời gian một alert ở trạng thái firing, từ lần bắt đầu đến khi resolved. Một episode có thể tạo notification ban đầu, notification cập nhật và nhiều reminder. Một notification có thể chứa nhiều alert trong cùng group.

Do đó, số notification cao không nhất thiết đồng nghĩa với số sự cố cao. Khi báo cáo, luôn ghi rõ đơn vị đếm: alert rule, alert fingerprint, firing episode, notification, incident hay page tới con người.

## 4. Định nghĩa chỉ số chất lượng cảnh báo

Mỗi chỉ số phải có tử số, mẫu số, phạm vi và cửa sổ thời gian. Không so sánh tỷ lệ giữa các đội nếu cách phân loại hoặc mức độ lấy mẫu khác nhau.

| Chỉ số | Công thức gợi ý | Ý nghĩa |
|---|---|---|
| False positive rate | Episode được xác minh false positive / episode đã review | Tỷ lệ cảnh báo sai trong mẫu đã đánh giá |
| Actionable rate | Episode cần hành động / episode đã review | Tỷ lệ alert giúp người nhận thực hiện hành động |
| Duplicate notification ratio | Notification trùng được xác nhận / tổng notification | Mức lặp vô ích trong luồng gửi |
| Flapping rate | Episode có số lần đổi trạng thái vượt ngưỡng / episode đã review | Mức dao động trạng thái |
| Owner coverage | Alert rule production có owner hợp lệ / tổng alert rule production | Mức đầy đủ ownership |
| Correct routing rate | Notification đến đúng owner ngay lần đầu / notification cần định tuyến | Độ chính xác của route |
| Acknowledge within target | Critical page được acknowledge trong mục tiêu / critical page cần acknowledge | Khả năng phản hồi của đội trực |
| Recurrence rate | Incident tái diễn cùng nguyên nhân trong cửa sổ / incident đã đóng có theo dõi | Mức tái phát sau khắc phục |

Các chỉ số này cần được xem cùng nhau. False positive rate thấp nhưng owner coverage thấp vẫn có thể khiến alert quan trọng không ai xử lý. Duplicate ratio cao có thể đến từ repeat policy được cấu hình có chủ ý hoặc từ HA dedup bị lỗi; cần xem phân loại và group context trước khi kết luận.

### Ví dụ tính toán

Trong 30 ngày, một đội review 200 alert episode:

- 24 episode được xác minh false positive.
- 130 episode cần hành động.
- 46 episode là thông tin hợp lệ nhưng không cần paging.

False positive rate trong mẫu review là 24/200 = 12%. Actionable rate là 130/200 = 65%. 46 episode còn lại cần phân loại cụ thể, ví dụ informational, expected hoặc symptom đã được incident khác bao phủ.

Giả sử có 500 notification, trong đó 40 notification được xác minh là duplicate không mang thêm thông tin. Duplicate notification ratio là 40/500 = 8%. Nếu có thêm 90 repeat reminder hợp lệ theo chính sách, không cộng chúng vào duplicate count chỉ vì nội dung giống notification đầu tiên.

Khi số lượng lớn, lấy mẫu theo severity, service và team. Công bố cỡ mẫu và độ bao phủ review. Nếu chỉ review alert của một đội hoặc chỉ review các alert gây khó chịu, tỷ lệ tổng hợp có thể bị lệch.

## 5. Phân tích cảnh báo sai và lặp lại

Một review tốt đi từ bằng chứng tới nguyên nhân, sau đó mới thay đổi rule hoặc route.

### Phân tích false positive

Với từng episode được đánh dấu false positive:

1. Xác định chính xác điều kiện alert và metric đã kích hoạt.
2. Kiểm tra scrape freshness, missing data, reset counter, label cardinality và thay đổi instrument.
3. Đối chiếu với SLI/SLO, traffic và tác động người dùng.
4. Xác định threshold, window, for duration hoặc mẫu số có phù hợp không.
5. Kiểm tra deployment, batch job, maintenance window hoặc synthetic test có làm sai tín hiệu không.
6. Ghi rõ thay đổi dự kiến và test case để chứng minh false positive giảm mà không làm chậm phát hiện sự cố thật.

Ví dụ, p99 tăng trong một phút do lưu lượng rất thấp có thể không ổn định. Có thể bổ sung điều kiện số mẫu tối thiểu hoặc dùng tỷ lệ yêu cầu chậm trong cửa sổ dài hơn. Tuy nhiên, nếu endpoint có ít traffic nhưng mỗi yêu cầu rất quan trọng, không được loại bỏ cảnh báo chỉ vì lưu lượng thấp; cần tín hiệu nghiệp vụ riêng.

### Phân tích duplicate notification

Đối chiếu:

- Alert fingerprint trước và sau relabeling.
- External labels của các Prometheus replicas.
- Alertmanager cluster membership và notification log.
- Group key, group_by, group_interval và repeat_interval.
- Receiver retry, timeout và idempotency behavior.
- Số notification được provider chấp nhận so với số notification gateway gửi.

Nếu hai Prometheus replica thêm nhãn replica khác nhau vào alert, chuẩn hóa label set theo thiết kế HA. Nếu hai Alertmanager cluster độc lập cùng gửi tới một receiver, cần một kiến trúc dedup chung hoặc receiver idempotent. Nếu notification lặp là reminder đúng chính sách, điều chỉnh tần suất theo severity và acknowledgement thay vì xóa reminder hoàn toàn.

### Phân tích flapping

Vẽ timeline firing/resolved cùng metric gốc. Xác định tín hiệu dao động quanh threshold hay có những đợt sự cố thật. Kiểm tra scrape interval, evaluation interval, rate window và thời gian duy trì điều kiện. Nếu có ngưỡng phục hồi riêng, chọn hysteresis để alert chỉ resolved khi tín hiệu đã ổn định dưới ngưỡng phục hồi.

Không tăng thời gian chờ quá dài chỉ để làm dashboard đẹp. Thời gian chờ phải nằm trong ngân sách phát hiện và phù hợp mức ảnh hưởng của alert.

## 6. Phát hiện alert không có chủ sở hữu

Một alert không có owner là lỗi của hệ thống quản trị cảnh báo. Có thể xảy ra khi:

- Thiếu label owner_team hoặc label không khớp catalog.
- Team đã đổi tên, giải thể hoặc chuyển trách nhiệm.
- Service không còn owner rõ ràng.
- Route không có receiver fallback.
- Alert đi vào default receiver nhưng kênh đó không có người trực.
- Runbook hoặc escalation policy đã bị xóa hoặc hết hiệu lực.

### Ownership contract

Mỗi alert production cần có metadata tối thiểu:

- service hoặc dependency ID ổn định.
- owner_team khớp service catalog.
- severity và chính sách phản hồi.
- runbook URL đang truy cập được.
- receiver hoặc escalation policy hợp lệ.
- thông tin vùng hoặc phạm vi ảnh hưởng khi có ý nghĩa.

Không coi việc có nhãn owner_team là bằng chứng ownership hợp lệ. Phải kiểm tra nhãn có trỏ tới đội tồn tại, có lịch trực và có quyền xử lý loại sự cố đó hay không.

Ví dụ một alert có metadata định tuyến:

~~~yaml
labels:
  service: checkout-api
  owner_team: checkout-platform
  severity: critical
  alert_family: availability
annotations:
  summary: "Tỷ lệ yêu cầu lỗi cao trên checkout-api"
  description: "Tỷ lệ lỗi vượt ngưỡng trong cửa sổ đánh giá; kiểm tra dashboard và SLO."
  runbook_url: "REPLACE_WITH_CHECKOUT_RUNBOOK"
~~~

Đây là mẫu minh họa. Tên team, severity, threshold và runbook phải lấy từ catalog và chính sách trực của tổ chức. Không dùng giá trị placeholder trong cấu hình production.

### Fallback cho owner thiếu hoặc sai

Alert không có owner phải đi tới một đội fallback được chỉ định, ví dụ nhóm nền tảng hoặc nhóm quản trị service catalog. Fallback phải có người trực và quy trình phân loại. Không được drop alert vì thiếu nhãn owner.

Có thể dùng nhãn được pipeline enrichment tạo ra:

~~~yaml
route:
  receiver: platform-alert-triage
  routes:
    - matchers:
        - owner_status="unresolved"
      receiver: platform-alert-triage
      continue: false
    - matchers:
        - owner_team="checkout-platform"
      receiver: checkout-platform-oncall
    - matchers:
        - owner_team="identity-platform"
      receiver: identity-platform-oncall
~~~

Ví dụ dùng owner_status để biểu diễn kết quả kiểm tra catalog. Pipeline enrichment cần đặt owner_status="unresolved" khi owner_team rỗng hoặc không hợp lệ. Alertmanager không tự tra service catalog chỉ từ tên team; nếu cần route động cho nhiều đội, dùng cấu hình được sinh từ catalog hoặc một routing gateway có kiểm soát.

Theo dõi riêng số alert đi qua fallback. Nếu tỷ lệ tăng, cần sửa ownership catalog hoặc pipeline enrichment, không chỉ tăng nhân lực cho fallback team.

## 7. Giảm nhiễu bằng thay đổi có kiểm soát

Không xử lý mọi vấn đề bằng cách tăng threshold hoặc tạo silence. Chọn biện pháp theo nguyên nhân:

| Nguyên nhân | Biện pháp phù hợp | Điều cần bảo vệ |
|---|---|---|
| Threshold quá nhạy | Hiệu chỉnh threshold theo baseline và SLO | Không bỏ lỡ tác động thật |
| Spike ngắn | Dùng cửa sổ đo hoặc thời gian duy trì phù hợp | Không làm tăng detection latency quá mức |
| Thiếu mẫu | Điều kiện traffic tối thiểu hoặc tín hiệu nghiệp vụ | Không bỏ qua endpoint ít traffic nhưng critical |
| Nhiều alert cùng sự cố | Grouping và correlation theo incident/dependency | Giữ alert riêng có hành động riêng |
| Symptom alert trùng nguyên nhân | Inhibition có scope theo dependency/service/region | Không che sự cố độc lập |
| Reminder quá dày | Điều chỉnh repeat_interval và escalation theo acknowledge | Vẫn nhắc khi sự cố chưa được xử lý |
| Alert không owner | Sửa catalog, enrichment và fallback route | Không drop alert |
| Alert flapping | Hysteresis, window và điều kiện phục hồi | Không trì hoãn page critical |

### Ví dụ cải tiến rule

Rule ban đầu có thể kích hoạt ngay khi tỷ lệ lỗi vượt ngưỡng trong một cửa sổ ngắn:

~~~yaml
- alert: CheckoutErrorRateHigh
  expr: |
    sum(rate(http_requests_total{service="checkout",status=~"5.."}[1m]))
    /
    sum(rate(http_requests_total{service="checkout"}[1m]))
    > 0.05
  labels:
    severity: warning
~~~

Rule này có thể dao động khi lưu lượng thấp, không có nhãn owner và không có hướng dẫn xử lý. Một phiên bản được quản lý tốt hơn cần có điều kiện lưu lượng, thời gian duy trì, owner và annotation:

~~~yaml
- alert: CheckoutErrorRateHigh
  expr: |
    (
      sum by (service) (
        rate(http_requests_total{service="checkout",status=~"5.."}[5m])
      )
      /
      sum by (service) (
        rate(http_requests_total{service="checkout"}[5m])
      )
    ) > 0.05
    and on (service)
    (
      sum by (service) (
        rate(http_requests_total{service="checkout"}[5m])
      ) > 2
    )
  for: 5m
  labels:
    severity: warning
    owner_team: checkout-platform
    alert_family: availability
  annotations:
    summary: "Tỷ lệ lỗi checkout vượt 5%"
    description: "Điều kiện duy trì trong 5 phút; kiểm tra SLO và dashboard của checkout."
    runbook_url: "REPLACE_WITH_CHECKOUT_RUNBOOK"
~~~

Đây vẫn là ví dụ minh họa. Cần kiểm tra metric có tồn tại, nhãn status có đúng, đơn vị là request/second và điều kiện traffic phù hợp với service. Nếu không có traffic, phép chia có thể không tạo chuỗi thời gian; cần một alert riêng cho thiếu telemetry hoặc không có traffic bất thường. Ngưỡng 5% và 2 request/giây không phải giá trị mặc định cho mọi API.

Sau khi sửa rule, kiểm tra cả hai nhóm: dữ liệu đã gây false positive và dữ liệu đại diện cho sự cố thật. So sánh detection latency, false positive rate, actionable rate và số alert bị bỏ lỡ trong test.

## 8. Xây dựng quy trình review định kỳ

Review nên diễn ra theo nhịp rõ ràng và có đầu ra cụ thể. Ví dụ:

- **Hàng tuần:** xem top alert theo số page, repeat, flapping, fallback và false positive mới được xác minh.
- **Hàng tháng:** review owner coverage, route accuracy, runbook validity, SLO và các alert ít hoặc không có hành động.
- **Sau incident lớn:** kiểm tra alert nào phát hiện đúng, alert nào đến muộn, bị lặp, thiếu owner hoặc không tạo notification.
- **Sau thay đổi tổ chức hoặc kiến trúc:** rà soát service catalog, team labels, escalation policy và receiver.

Mỗi review cần một danh sách hành động có:

| Trường | Nội dung |
|---|---|
| Finding | Vấn đề đã xác minh |
| Evidence | Alert episode, notification, incident hoặc dashboard liên quan |
| Root cause | Nguyên nhân thuộc rule, instrumentation, owner, routing hay provider |
| Action | Thay đổi cụ thể cần làm |
| Owner | Người/đội chịu trách nhiệm |
| Due date | Hạn hoàn thành |
| Test | Tình huống phải kiểm tra trước khi đóng |
| Outcome | Chỉ số trước/sau và kết quả |

Ưu tiên theo tác động tới người dùng và rủi ro bỏ lỡ cảnh báo. Một alert critical không có owner hoặc bị gửi sai đội cần xử lý sớm hơn một warning có vài reminder dư thừa.

Không xóa alert rule chỉ vì ít khi firing. Một alert ít xảy ra có thể bảo vệ một failure mode nghiêm trọng. Trước khi xóa, xác nhận tín hiệu được thay thế ở đâu, ai chấp nhận rủi ro và test nào chứng minh coverage vẫn còn.

## 9. Theo dõi hiệu quả sau thay đổi

Mọi thay đổi về threshold, grouping, inhibition, owner hoặc repeat policy đều có thể làm thay đổi khả năng phát hiện. Vì vậy cần so sánh trước/sau trong khoảng thời gian đủ đại diện.

Nên phân tích theo:

- Severity: critical, warning, info.
- Service hoặc dependency.
- Owner team và receiver.
- Region hoặc môi trường.
- Alert family: availability, latency, dependency, capacity, watchdog.
- Disposition: actionable, false positive, duplicate, flapping, unowned, stale.

Một ví dụ metric tùy chỉnh cho hệ thống review:

~~~promql
sum(increase(alert_review_events_total{disposition="false_positive"}[30d]))
/
sum(increase(alert_review_events_total[30d]))
~~~

Metric alert_review_events_total là metric do pipeline review tự instrument, không phải metric mặc định có sẵn trong Prometheus hoặc Alertmanager. Chỉ số này biểu thị tỷ lệ false positive trong các episode đã được review trong 30 ngày; cần ghi rõ sampling coverage và không coi nó là tỷ lệ toàn bộ alert nếu chỉ review một mẫu thiên lệch.

Ví dụ đo owner coverage từ catalog exporter:

~~~promql
sum(alert_rule_inventory{owner_status="valid"})
/
sum(alert_rule_inventory)
~~~

alert_rule_inventory là gauge tùy chỉnh, mỗi alert rule production được biểu diễn bằng một series với giá trị 1. Nếu không có rule nào trong mẫu, tỷ lệ không xác định; dashboard cần hiển thị trạng thái “không có dữ liệu” thay vì mặc định 100%.

Khi xem kết quả, đừng chỉ tìm số giảm. Số notification giảm có thể do grouping tốt hơn, nhưng cũng có thể do route bị lỗi. Cần đối chiếu với số incident thật, detection latency, delivery success, acknowledgement và các bài test. Mục tiêu là giảm nhiễu trong khi giữ hoặc cải thiện khả năng phát hiện và phản hồi.

## 10. Runbook xử lý alert sai, lặp và không owner

Một runbook review có thể theo quy trình sau:

1. **Chọn episode:** lấy alert có nhiều notification, false positive, flapping, route fallback hoặc không có acknowledge.
2. **Xác minh sự kiện:** kiểm tra fingerprint, group key, firing/resolved timestamps, metric, log, trace và incident liên quan.
3. **Phân loại:** chọn false positive, duplicate, repeat hợp lệ, flapping, symptom, recurrence, stale hoặc unowned.
4. **Xác định nguyên nhân:** rule threshold/window, instrumentation, external labels, Alertmanager grouping, provider retry, owner catalog hoặc receiver.
5. **Đánh giá rủi ro:** xác định thay đổi có thể che sự cố thật, kéo dài detection latency hoặc gửi nhầm đội không.
6. **Tạo action:** chỉ định owner, due date, test case và cách đo kết quả.
7. **Triển khai:** thay đổi rule/config/catalog theo quy trình review và rollout của tổ chức.
8. **Kiểm thử:** chạy rule tests, route tests, receiver tests và các tình huống hồi quy.
9. **Theo dõi:** so sánh chỉ số trước/sau và kiểm tra các incident mới.
10. **Đóng review:** lưu evidence, kết quả và quyết định giữ, sửa hoặc loại alert.

Khi alert critical không có owner, xử lý như lỗi routing có nguy cơ mất cảnh báo: chuyển tới fallback on-call, xác minh owner catalog và ghi nhận người tiếp nhận. Không chờ buổi review định kỳ mới xử lý.

## 11. Kiểm thử chất lượng cảnh báo

Kiểm thử cần bao phủ cả nội dung alert và đường gửi:

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| Điều kiện thật vượt threshold đủ lâu | Alert firing và gửi tới đúng owner |
| Spike ngắn dưới thời gian duy trì | Không tạo page nếu chính sách yêu cầu ổn định |
| Thiếu dữ liệu scrape | Có cảnh báo telemetry riêng; không hiểu nhầm là service khỏe |
| Hai replica cùng tạo alert | Cùng identity và không tạo notification trùng ngoài dự kiến |
| Nhiều alert cùng incident | Grouping/correlation giảm page nhưng giữ thông tin từng alert |
| Critical source và symptom alert | Inhibition chỉ áp dụng đúng dependency/service/region |
| Owner rỗng hoặc không hợp lệ | Fallback nhận alert và tạo action phân loại |
| Receiver chính lỗi | Fallback hoặc escalation hoạt động |
| Alert vẫn firing | Reminder theo repeat policy và escalation có ý nghĩa |
| Alert chuyển resolved | Notification kết thúc đúng vòng đời |
| Incident tái diễn sau khi đóng | Được ghi nhận là recurrence, không bị gộp nhầm vào episode cũ |
| Runbook URL không truy cập được | Kiểm tra chất lượng metadata thất bại và có owner sửa |

Có thể dùng promtool check rules và promtool test rules để kiểm tra rule syntax và điều kiện firing/resolved. Kiểm tra Alertmanager config bằng amtool check-config theo phiên bản đang triển khai. Sau đó tạo alert thử trong staging để xác nhận owner, route, grouping, inhibition, receiver và notification lifecycle. Kiểm tra đường gửi thực tế; test cú pháp không chứng minh người trực nhận được notification.

## 12. Những sai lầm khi cải tiến alert

- **Đánh dấu mọi alert tự resolved là false positive:** bỏ qua sự cố ngắn đã ảnh hưởng người dùng. Kiểm tra metric và SLO trong đúng khoảng thời gian.
- **Đếm notification như số incident:** reminder và grouping làm sai lệch số lượng. Tách alert episode, notification và incident.
- **Coi mọi notification lặp là duplicate:** có thể loại bỏ reminder cần thiết. Phân biệt duplicate, update và repeat theo group state.
- **Tăng threshold để giảm page:** có thể che sự cố thật. Kiểm tra detection latency và recall bằng test case.
- **Silence alert không owner:** làm mất tín hiệu và che lỗi catalog. Dùng fallback owner và sửa metadata.
- **Gộp tất cả alert cùng alertname:** có thể trộn service hoặc region độc lập. Giữ các nhãn cần thiết trong identity và group theo hành động.
- **Inhibition quá rộng:** chặn symptom alert cần hành động riêng. Ràng buộc theo dependency và phạm vi.
- **Không kiểm tra route sau khi đổi team:** notification có thể rơi vào default receiver. Chạy routing test và kiểm tra owner coverage.
- **Review không có action owner:** vấn đề lặp lại qua nhiều kỳ. Gắn người chịu trách nhiệm và hạn hoàn thành.
- **Đóng action khi số page giảm:** có thể là route lỗi hoặc alert bị drop. Đối chiếu incident, delivery và canary.

## 13. Checklist cải tiến liên tục

- [ ] Có định nghĩa thống nhất cho alert episode, notification, reminder và incident.
- [ ] False positive, duplicate, flapping, symptom, recurrence và unowned được phân loại riêng.
- [ ] Có dữ liệu firing/resolved, fingerprint, group key, receiver và acknowledgement.
- [ ] Các chỉ số có tử số, mẫu số, cửa sổ và phạm vi rõ ràng.
- [ ] Báo cáo tách theo severity, service, owner team và region.
- [ ] Mỗi alert production có owner hợp lệ, escalation policy và runbook.
- [ ] Owner thiếu hoặc sai được chuyển tới fallback có người trực.
- [ ] Review có evidence, root cause, action owner, due date và test.
- [ ] Mọi thay đổi rule, grouping, inhibition và repeat policy có kiểm thử hồi quy.
- [ ] Theo dõi chỉ số trước/sau và xác nhận không tăng missed alert hoặc detection latency.
- [ ] Alert critical không owner hoặc route sai được xử lý ngay, không chờ kỳ review.
- [ ] Có lịch review định kỳ và review sau incident lớn hoặc thay đổi tổ chức.

Theo dõi cảnh báo sai, lặp lại và không có chủ sở hữu giúp tổ chức nhìn thấy chất lượng vận hành qua trải nghiệm của đội trực. Khi phân biệt đúng alert episode với notification, gắn disposition với bằng chứng, quản lý owner như dữ liệu có kiểm soát và đo kết quả sau mỗi thay đổi, việc giảm nhiễu sẽ không đánh đổi khả năng phát hiện sự cố quan trọng.

