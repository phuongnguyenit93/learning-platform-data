# Gom nhóm, khử trùng và giảm nhiễu trong cơn bão cảnh báo

> **Chương:** Phát hiện sự cố  
> **Module:** `DEVOPS_INCIDENT_MANAGEMENT`  
> **Trọng tâm:** Biến nhiều tín hiệu đồng thời thành **một bức tranh tác động đủ tin cậy và một luồng điều phối có thể hành động**, thay vì để số lượng cảnh báo áp đảo người trực. Học cách gom nhóm (*grouping*), khử trùng (*deduplication*), tương quan (*correlation*), ức chế (*inhibition*), tạm im lặng (*silence*) và kiểm soát nhiễu trong vận hành Incident Command mà không che mất sự cố nghiêm trọng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **cơn bão cảnh báo** (*alert storm*) hình thành như thế nào trong hệ phân tán, tại sao nhiều alert không nhất thiết tương ứng nhiều incident, và tác động của nhiễu đối với thời gian phản ứng.
2. Phân biệt chính xác **grouping, deduplication, correlation, routing, inhibition, silencing, rate limiting** và phân loại severity.
3. Thiết kế khóa nhận diện cảnh báo và khóa liên kết incident theo **service, môi trường, vùng, symptom, failure domain và thời gian**, tránh gộp nhầm các sự cố độc lập.
4. Thiết lập ví dụ cấu hình Prometheus Alertmanager: nhóm thông báo, thời gian chờ nhóm, nhịp gửi cập nhật, thông báo lặp lại, tuyến nhận và inhibition có điều kiện.
5. Dùng SLI/SLO, burn rate, kết quả nghiệp vụ và kiểm chứng ngoài vào để **ưu tiên tác động người dùng**, thay vì đánh thức người trực vì mọi triệu chứng tài nguyên.
6. Xử lý an toàn khi một dependency sinh hàng trăm alert, telemetry mất, alert flapping, deploy gây cảnh báo hàng loạt hoặc một nhóm nhỏ người dùng bị lỗi nặng.
7. Đánh giá chất lượng cảnh báo bằng các chỉ số như **alert-to-incident ratio, duplicate notification rate, actionable page rate, detection coverage, MTTD, MTTA** và phản hồi từ on-call.
8. Lập runbook và bài diễn tập cho tình huống alert storm, Incident Command, truyền thông khẩn cấp, xác nhận khôi phục và postmortem không đổ lỗi.

## 2. Cơn bão cảnh báo là gì và nguy hiểm ở đâu?

Một lỗi mạng tới cơ sở dữ liệu có thể đồng thời gây:

- 90 cảnh báo `PodNotReady` ở nhiều replica.
- 50 cảnh báo `HTTP5xxHigh` từ các API phụ thuộc.
- 40 cảnh báo `DependencyTimeout` tại nhiều service.
- 20 cảnh báo `QueueLagHigh` vì consumer chậm.
- 15 cảnh báo `LatencyP99High` ở frontend và backend.
- 5 cảnh báo `CheckoutSLOBurn` vì người dùng không thanh toán được.
- Nhiều thông báo lặp của cùng alert sau mỗi chu kỳ gửi.

Nếu mọi alert đến điện thoại như một sự cố riêng, người trực nhận hàng trăm thông báo trong vài phút. Rủi ro không chỉ là khó chịu: một **cảnh báo thanh toán trùng hoặc sai dữ liệu** có thể bị chìm giữa những thông báo tài nguyên; người trực mất thời gian lần theo từng pod thay vì điều phối phục hồi hành trình thiết yếu.

**Alert storm** là tình huống khối lượng và tần suất tín hiệu/cảnh báo tăng nhanh tới mức vượt khả năng xử lý hiệu quả của kênh vận hành. Một cơn bão có thể do **một sự cố gốc**, nhiều sự cố độc lập trùng thời điểm, lỗi hệ thống thu thập, lỗi cấu hình rule hoặc thao tác deploy.

### 2.1. Alert, notification, incident và event là bốn đối tượng khác nhau

| Đối tượng | Mô tả | Ví dụ |
| --- | --- | --- |
| **Event/observation** | Sự kiện thô hoặc phép đo được ghi nhận | Một request timeout; một node mất kết nối |
| **Alert instance** | Trạng thái do một rule áp dụng với tập label xác định tạo ra | `HTTP5xxHigh{service="checkout",region="a"}` đang firing |
| **Notification** | Thông điệp alert router gửi tới một receiver; có thể chứa nhiều alert | Một trang on-call tổng hợp 12 alerts |
| **Incident** | Vấn đề vận hành đang cần phối hợp khôi phục, có tác động/rủi ro và timeline | `INC-042`: checkout không hoàn tất do dependency |

**Một incident có thể sinh nhiều alert instance; một alert instance có thể được thông báo nhiều lần.** Ngược lại, một notification có thể chứa nhiều alert và không bảo đảm tất cả liên quan đến **cùng một nguyên nhân**.

Do đó, mục tiêu không phải “biến mọi alert thành đúng một incident” bằng thuật toán đơn giản. Mục tiêu là **giảm thông báo trùng, làm nổi bật tác động và giữ khả năng tách các vấn đề độc lập**.

### 2.2. Ba nguồn nhiễu chính

1. **Lặp lại trong cùng tín hiệu:** một alert firing liên tục được gửi nhiều lần; các replica Prometheus/Alertmanager có thể tạo thông báo trùng nếu HA hoặc cấu hình label không được đồng bộ đúng.
2. **Phân mảnh một triệu chứng:** cùng lỗi được báo cho mỗi pod, route, instance, region, version hoặc dependency mà không có nhóm hữu ích.
3. **Tương quan theo chuỗi tác động:** một dependency hỏng sinh timeout, queue lag, CPU tăng, latency tăng và SLO xấu tại nhiều service; các cảnh báo là những biểu hiện liên quan nhưng không đồng nhất.

Không nên xử lý cả ba bằng cách tăng threshold hoặc silence toàn bộ. Mỗi lớp cần biện pháp riêng và kiểm tra nguy cơ che mất tín hiệu.

## 3. Vì sao không thể chỉ “tắt bớt cảnh báo”?

Một rule CPU cao có thể đánh thức sai nhiều lần, nhưng **cảnh báo thiếu dung lượng ổ đĩa trước khi log bị mất** có thể hoàn toàn hữu ích. Một alert lặp có thể vô ích khi người trực đã nhận và đang điều tra, nhưng thông báo nhắc lại **sau nhiều giờ chưa có owner** lại giúp tránh bị quên.

Bài toán có hai lỗi đối nghịch:

- **False positive / non-actionable page:** người trực bị đánh thức nhưng không có hành động khẩn phù hợp hoặc cảnh báo chỉ mô tả triệu chứng đã được xử lý trong incident.
- **False negative / missed incident:** sự cố thực cần ứng phó nhưng bị gộp, ức chế, silence, chặn tần suất hoặc định tuyến sai nên không được phát hiện kịp thời.

**Chi phí bỏ sót không đồng đều.** Sự cố sai quyền truy cập, mất dữ liệu hoặc thanh toán trùng có thể nghiêm trọng dù chỉ một giao dịch; không được che bằng logic “chưa đủ 100 request” hoặc “đã có parent alert nên bỏ mọi child alert”.

Một chiến lược giảm nhiễu cần trả lời đồng thời:

1. **Ai cần nhận thông tin gì để ra quyết định?**
2. **Một người có thể hành động được từ thông tin đó không?**
3. **Nếu cách nhóm/silence sai, lớp kiểm chứng nào sẽ phát hiện sự cố đã bị che?**

## 4. Sáu thao tác dễ nhầm: grouping, dedup, correlation, routing, inhibition, silence

| Cơ chế | Mục tiêu | Cách nhận biết | Rủi ro nếu lạm dụng |
| --- | --- | --- | --- |
| **Grouping** | Gộp nhiều alert vào **một notification** theo các label chung | 20 alert thuộc một service/cluster cùng gửi trong một thông điệp | Nhóm quá rộng làm chìm cảnh báo quan trọng |
| **Deduplication** | Nhận diện **cùng alert** hoặc cùng thông điệp lặp, không báo như sự kiện mới | Một alert vẫn firing qua nhiều chu kỳ không tạo page mới mỗi lần | Khóa quá rộng gộp hai alert khác nhau |
| **Correlation** | Liên hệ các alert có khả năng cùng một incident/nguyên nhân hoặc cùng vùng tác động | DB timeout cùng lúc checkout latency và queue lag | Tương quan thời điểm bị hiểu nhầm thành nhân quả |
| **Routing** | Chuyển cảnh báo tới đúng người/nhóm và mức khẩn | Checkout severity critical tới trực thanh toán | Sai route khiến page không tới owner |
| **Inhibition** | Tạm **ngăn thông báo** của alert mục tiêu khi một alert nguồn đang firing phù hợp | NodeDown ức chế PodDown của cùng node | Parent không đáng tin hoặc selector quá rộng che vấn đề độc lập |
| **Silence** | Tạm chặn notification theo matcher, thời hạn và lý do | Maintenance window 15 phút của một cluster | Silence quá rộng/vô thời hạn làm mất khả năng phát hiện |

Có thể bổ sung **flap control** (giảm bật/tắt liên tục), **notification throttling** (giới hạn số lần gửi) và **aggregation vào incident ticket**. Chúng hỗ trợ giảm nhiễu nhưng không thay thế định nghĩa đúng về tác động và quyền sở hữu.

### 4.1. Grouping không tự biến alerts thành một incident

Giả sử ba alert cùng `service=checkout`:

- `HTTP5xxHigh`: 20% request trả 5xx ở region-a.
- `PaymentCorrectnessViolation`: một giao dịch bị trừ hai lần ở region-b.
- `TelemetryMissing`: exporter region-c biến mất.

Nếu nhóm theo `service` và chỉ gửi một notification, điều đó **không chứng minh** ba tín hiệu có chung nguyên nhân. Grouping là **cấu trúc truyền thông**; correlation và phân tách incident đòi hỏi bằng chứng.

### 4.2. Deduplication không phải luôn đồng nghĩa không gửi lại

Trong nhiều hệ thống alerting, danh tính alert dựa trên **tập label của alert**; một alert đang firing có thể được gửi lặp theo cấu hình `repeat_interval` để nhắc rằng tình huống vẫn tồn tại. Dedup xử lý **alert giống nhau** và trạng thái đã thông báo; nó không cam kết không bao giờ gửi lại hoặc gộp mọi symptom.

Một instance alert mới vì thêm label động (`request_id`, `pod_uid`, timestamp, `error_message`) có thể tạo **fingerprint mới** mỗi lần và phá dedup. Thông tin có cardinality cao phù hợp hơn ở **annotation, logs hoặc traces**; label chỉ nên chứa các chiều ổn định cần route, group và phân tích.

## 5. Chuẩn hóa alert trước khi nhóm

### 5.1. Một bộ nhãn hợp lý

Ví dụ một alert đo tỷ lệ checkout không hoàn tất:

```yaml
alert: CheckoutCompletionDegraded
labels:
  environment: production
  team: payments
  service: checkout
  region: region-a
  journey: checkout_confirmation
  severity: critical
annotations:
  summary: "Checkout không hoàn tất đúng hạn tại region-a"
  description: "Kiểm tra SLI, mẫu số, backlog và kết quả nghiệp vụ."
  dashboard: "https://example.invalid/dashboard/checkout"
  runbook: "https://example.invalid/runbook/checkout"
```

Các liên kết `example.invalid` chỉ là **placeholder tài liệu**, không phải URL thực tế cần truy cập.

**Label** dùng để xác định, lọc, group, route, dedup và inhibit. **Annotation** cung cấp mô tả và ngữ cảnh động; thay đổi annotation thường không nên tạo danh tính alert mới. Phải hiểu semantics của hệ alerting cụ thể trước khi chọn trường.

### 5.2. Các chiều có lợi và có hại

| Chiều | Nên đưa vào label? | Ghi chú |
| --- | --- | --- |
| `environment` | Thường có | Không trộn production và staging |
| `team`, `service` | Thường có | Hữu ích cho owner và routing |
| `region` / `cluster` | Có khi failure domain độc lập | Giữ đủ phạm vi để tránh gộp lỗi khác nhau |
| `alertname`, `severity` | Có | Rule/type và mức khẩn; cân nhắc ảnh hưởng tới grouping |
| `journey` / `provider` | Có nếu số giá trị được kiểm soát | Giữ được tác động theo hành trình hoặc provider |
| `instance` / `pod` | Có thể trong alert hạ tầng | Là nguồn phân mảnh; không luôn đưa vào `group_by` |
| `request_id`, `trace_id`, `session_id` | **Không** | Cardinality rất cao, phá dedup; dùng logs/traces phân quyền |
| Email, token, tên khách hàng nhạy cảm | **Không** | Rủi ro quyền riêng tư/bảo mật; không đưa vào alert chung |
| Timestamp hiện tại, thông điệp exception tự do | **Không** trong danh tính | Tạo alert mới liên tục, khó khử trùng |

### 5.3. Thiết kế khóa alert và khóa incident khác nhau

**Khóa alert** có thể gồm `alertname + environment + service + region + provider` tùy ngữ cảnh. Nếu một rule sinh alert theo mỗi pod, `pod` còn nằm trong danh tính alert instance để nhìn thấy khác biệt kỹ thuật.

**Khóa incident** lại có thể dựa trên **cùng một hành trình bị ảnh hưởng trong một khoảng thời gian và một failure domain đã được kiểm chứng**. Không nên tự tạo incident key chỉ bằng `service` vì hai sự cố không liên quan có thể diễn ra đồng thời tại cùng service.

Một hệ thống correlation tốt cần giữ:

- Tập alert nguồn và khoảng thời gian.
- Tín hiệu tác động/SLI, phạm vi và số người/thao tác.
- Liên hệ dependency hoặc change marker.
- Mức độ chắc chắn về giả thuyết.
- Khả năng **tách/ghép** incident sau khi bằng chứng thay đổi.
- Lịch sử ai hoặc rule nào đã gộp, để kiểm toán và postmortem.

## 6. Kiến trúc điều phối một cơn bão cảnh báo

```mermaid
flowchart LR
    M[Metrics / SLI] --> R[Alert rules]
    L[Logs / events] --> C[Tương quan có kiểm chứng]
    T[Traces / changes] --> C
    U[Synthetic / RUM / domain outcomes] --> C
    R --> N[Normalize labels và severity]
    N --> G[Grouping / dedup]
    G --> I{Inhibit hoặc silence có điều kiện?}
    I -- Không --> O[Routing tới đúng on-call]
    I -- Có --> A[Lưu trạng thái và lý do, không xóa bằng chứng]
    O --> C
    A --> C
    C --> P[Incident triage / Incident Commander]
    P --> S[Giảm thiểu và xác nhận phục hồi]
    S --> Q[Postmortem / cải tiến rule và runbook]
```

Điểm quan trọng: **giảm notification không được làm mất evidence**. Các alert vẫn nên truy vấn được ở hệ thống ghi nhận, ngay cả khi notification bị inhibit/silence theo chính sách. Correlation có thể chạy trước hoặc sau routing tùy kiến trúc thực tế; sơ đồ trên mô tả luồng trách nhiệm, không bắt buộc thứ tự kỹ thuật cho mọi sản phẩm.

### 6.1. Ba tầng ưu tiên

1. **Tác động người dùng (primary signals):** SLI/SLO, completion, correctness, freshness, synthetic E2E, phản ánh khách hàng đáng tin.
2. **Nguyên nhân hoặc rủi ro kỹ thuật (diagnostic/leading signals):** dependency timeout, DB connectivity, node health, queue age, disk saturation.
3. **Tín hiệu nền (context):** deploy, config, autoscaling, retry tăng, error logs, thay đổi lưu lượng.

Cảnh báo primary nên **dễ thấy và được định tuyến chính xác**. Diagnostic có thể gộp vào cùng incident để phục vụ điều tra. Context có thể hiển thị trong timeline mà không nhất thiết phải tạo page.

Không dùng cách phân tầng này để bỏ qua disk gần đầy hoặc certificate sắp hết hạn; một số leading signals cần tuyến phòng ngừa riêng nếu nguy cơ có thể gây hậu quả đáng kể trước khi SLI đỏ.

## 7. Grouping thông báo trong Alertmanager

### 7.1. Chọn `group_by` theo câu hỏi on-call phải xử lý

Nếu alert tới từ 30 pod của cùng một service, grouping theo `environment, team, cluster, service` có thể giúp đội trực xem một nhóm thay vì 30 page riêng.

Ngược lại:

- **Quá hẹp:** thêm `instance`, `pod` vào `group_by` sẽ tạo nhiều nhóm và nhiều thông báo.
- **Quá rộng:** chỉ group theo `environment` có thể trộn 10 service độc lập và che ảnh hưởng nghiêm trọng.
- **Chọn `alertname` vào group key:** giữ từng loại alert trong nhóm riêng; phù hợp với vài mục tiêu nhưng có thể ngăn gộp nhiều triệu chứng của cùng service.
- **Bỏ `region` khi các vùng độc lập:** có thể khiến mức tác động một vùng bị che trong nhóm toàn cục.
- **Bỏ `severity` khỏi group key:** có thể trộn critical và warning trong một nhóm; cần routing và trình bày phù hợp để không làm critical bị trì hoãn hoặc chìm.

Grouping là đánh đổi giữa **số lượng notification** và **khả năng nhìn rõ phạm vi**. Thiết kế nên dựa trên failure domain và chiến lược owner đã được thống nhất.

### 7.2. Ba tham số thời gian quan trọng

| Tham số Alertmanager | Vai trò | Hậu quả khi đặt không phù hợp |
| --- | --- | --- |
| `group_wait` | Chờ một khoảng sau khi nhóm alert đầu tiên xuất hiện để gom alert đến gần nhau trước notification đầu | Quá dài làm chậm page khẩn; quá ngắn tạo nhiều thông báo rời |
| `group_interval` | Khoảng tối thiểu giữa các cập nhật notification cho nhóm khi có alert mới/đã resolve | Quá ngắn gây spam, quá dài làm chậm cập nhật diễn biến |
| `repeat_interval` | Khoảng lặp lại notification cho một nhóm vẫn còn firing khi không có cập nhật phù hợp | Quá ngắn làm mệt người trực; quá dài khiến tình trạng không owner bị lãng quên |

Các tham số này điều khiển **thông báo**, không làm thay đổi trạng thái firing/resolved của rule. Thời điểm gửi còn phụ thuộc evaluation interval, `for` của rule, route, receiver và tính sẵn sàng của Alertmanager.

### 7.3. Ví dụ cấu hình Alertmanager

```yaml
# Ví dụ minh họa, cần có receiver và secret thực tế mới triển khai.
global:
  resolve_timeout: 5m

route:
  receiver: default-ticket
  group_by: ['environment', 'team', 'cluster', 'service']
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - receiver: urgent-page
      matchers:
        - severity="critical"
      group_by: ['environment', 'team', 'service', 'region']
      group_wait: 10s
      group_interval: 2m
      repeat_interval: 30m

    - receiver: team-ticket
      matchers:
        - severity="warning"
      group_wait: 1m
      group_interval: 15m
      repeat_interval: 12h

receivers:
  - name: default-ticket
    webhook_configs:
      - url: 'https://example.invalid/alerts/default'
        send_resolved: true
  - name: urgent-page
    webhook_configs:
      - url: 'https://example.invalid/alerts/page'
        send_resolved: true
  - name: team-ticket
    webhook_configs:
      - url: 'https://example.invalid/alerts/ticket'
        send_resolved: true
```

**Giải thích:**

- Route gốc nhận những alert không khớp route con; các route con chọn theo `severity`.
- Alert `critical` chờ nhóm 10 giây để gửi nhanh, có thể gom các instance cùng service/region.
- Alert `warning` được gom và gửi đến tuyến ticket, không đánh thức người trực theo cùng mức độ.
- Các URL trên là placeholder; **không** dùng cấu hình này trực tiếp trong production.
- `group_by` làm thay đổi cách gom notification, **không tự đổi danh tính alert**.
- Cấu hình chỉ mô tả Alertmanager; cần rule SLI, Alertmanager HA, hệ receiver/pager thực, on-call schedule, security và test end-to-end.

**Kiểm chứng trước production:** dùng công cụ kiểm tra cấu hình tương thích phiên bản và bài thử định tuyến với alert mẫu; đo notification latency, độ đầy đủ, trùng lặp và khả năng nhận page. Không tự gửi hàng loạt notification thật để thử.

### 7.4. Một nhóm có thể là một cập nhật, không phải một page cho từng alert

Ví dụ 40 pod lỗi trong cùng nhóm, Alertmanager có thể gửi một notification chứa tóm tắt số alert và danh sách/đường dẫn drill-down. Kênh incident nên cung cấp:

- Tên service/vùng và trạng thái tác động.
- Số alert đang firing, số alert mới, số alert đã resolve.
- Triệu chứng chính theo SLI và thời điểm bắt đầu.
- Liên kết dashboard, logs/traces và runbook.
- Owner, người đang điều phối và incident ID nếu có.

Nếu mỗi pod trở thành một tin nhắn riêng dù đã group, cần kiểm tra **cấu hình receiver và template downstream**; grouping ở Alertmanager không bảo đảm hệ chat/pager tiếp tục giữ đúng cấu trúc.

## 8. Deduplication: nhận diện cùng tín hiệu và tránh tạo trang trùng

### 8.1. Fingerprint và vòng đời alert

Trong Prometheus/Alertmanager, một alert instance thường được xác định bởi **tập label của nó**. Khi expression liên tục đúng, alert có thể chuyển trạng thái từ pending sang firing theo rule `for`, duy trì firing, rồi resolved khi điều kiện hết. Alertmanager quản lý các notification theo nhóm, trạng thái và nhịp gửi.

Ví dụ:

```text
T0   HTTP5xxHigh{service="checkout",region="a"} pending
T1   Cùng labels -> firing (đạt điều kiện for)
T2   Rule tiếp tục firing; không phải alert mới chỉ vì lại evaluate
T3   Alertmanager gửi notification theo group_wait/route
T4   Cùng group vẫn firing; có thể gửi nhắc theo repeat_interval
T5   Expression không còn đúng -> resolved; có thể gửi resolved event
```

Các hệ thống khác có thể dùng khóa dedup khác; cần đọc hợp đồng và thử nghiệm thực tế. Không đồng nhất fingerprint, notification group và incident ID.

### 8.2. Lỗi khóa động

Ví dụ rule thêm `request_id` vào label từ một sự kiện log. Mỗi request lỗi tạo fingerprint mới, gây hàng nghìn alert. Để sửa:

- Tính metric tổng hợp theo `service`, `route` đã chuẩn hóa, `region`, `provider` hoặc `error_class` hữu hạn.
- Dùng `trace_id`, mẫu exception và request ID trong logs/traces hoặc annotation liên kết có kiểm soát.
- Tránh đưa timestamp, giá trị counter, UUID pod theo lần restart hoặc thông điệp exception nguyên văn vào **alert identity** nếu không cần.
- Với alert hạ tầng theo pod, giữ label pod nếu cần xác định instance nhưng group notification theo failure domain, không ngụy tạo danh tính alert trùng nhau.

### 8.3. Cảnh báo được giải quyết rồi tái diễn

Một alert có thể resolved rồi firing lại vì:

- Lỗi thực sự lặp.
- Tỷ lệ lỗi dao động quanh threshold.
- Một hệ đo mất mẫu rồi có lại.
- Rule threshold/cửa sổ đo không đủ ổn định.

Không nên dedup vô thời hạn mọi lần tái diễn vì một đợt lỗi mới sau khôi phục có thể cần page. Cần xác định **cửa sổ liên kết**, điều kiện reset, incident timeline và trạng thái owner. Một số hệ thống incident management cho phép nối alert mới vào incident đang mở nếu cùng triệu chứng và thời gian gần nhau, nhưng phải giữ khả năng mở incident riêng khi phạm vi hoặc nguyên nhân khác.

## 9. Correlation: tìm cùng tác động, không đoán nguyên nhân bằng thời gian

### 9.1. Liên hệ theo cấu trúc kỹ thuật

Trong hệ phân tán, các alert có thể liên quan theo:

1. **Topology:** các service cùng phụ thuộc database, message broker, identity provider hoặc mạng.
2. **Failure domain:** cùng cluster, AZ, region, node, DNS resolver hoặc cloud account.
3. **Hành trình người dùng:** đều ảnh hưởng checkout, login hoặc tìm kiếm.
4. **Thời gian:** xuất hiện gần cùng một mốc deploy, failover, certificate change.
5. **Tín hiệu nghiệp vụ:** nhiều cảnh báo cùng đi kèm completion SLI giảm hoặc dữ liệu sai.
6. **Mối liên hệ trong traces/logs:** timeout tại cùng dependency hoặc lỗi schema chung.

**Tương quan không phải nguyên nhân nhân quả.** Hai alert bắt đầu lúc 10:05 có thể cùng bị ảnh hưởng bởi một deploy, nhưng cũng có thể là hai lỗi độc lập. Hãy ghi mức độ chắc chắn và thử giả thuyết.

### 9.2. Bảng chứng cứ cho một nhóm alert

| Alert/nguồn | Thời điểm | Phạm vi | Bằng chứng hỗ trợ liên hệ | Giới hạn |
| --- | --- | --- | --- | --- |
| `DBConnectionUnavailable` | 10:01 | db-primary, region-a | Nhiều request timeout khi nối DB | Có thể là triệu chứng network, chưa chắc DB hỏng |
| `HTTP5xxHigh` | 10:02 | checkout, region-a | Trace lỗi tại DB connect | Cũng có request lỗi do dependency khác |
| `QueueLagHigh` | 10:03 | order-worker, region-a | Consumer đọc DB chậm | Queue lag còn chịu tải đầu vào |
| `CheckoutSLOBurn` | 10:04 | checkout journey, region-a | Domain completion xấu | Đo tác động thực, chưa chỉ rõ nguyên nhân |
| `PaymentCorrectnessViolation` | 10:05 | provider-b, region-b | Một giao dịch có nguy cơ trùng | **Không được tự gộp/inhibit** chỉ vì cùng checkout |

Bốn dòng đầu có giả thuyết cùng một chuỗi tác động ở region-a. Dòng cuối mang rủi ro khác và vùng khác; phải giữ một tuyến kiểm chứng/escalation độc lập.

### 9.3. Một đồ thị tương quan dễ sử dụng

```mermaid
flowchart TD
    A[DB kết nối gián đoạn region-a] -. giả thuyết .-> B[API timeout]
    A -. giả thuyết .-> C[Consumer chậm]
    B --> D[Checkout SLI giảm]
    C --> D
    D --> E[Incident Command: tác động checkout]
    F[Thanh toán trùng provider B region-b] --> G[Đánh giá correctness riêng]
    F -. không tự động gộp .-> E
```

Mối quan hệ nét đứt thể hiện **giả thuyết cần kiểm chứng**, không phải bằng chứng root cause. Đường tác động tới SLI cần có số liệu theo cohort để xác định mức độ và phạm vi.

### 9.4. Correlation thủ công vẫn có giá trị

Không phải tổ chức nào cũng cần hệ AIOps phức tạp. Một bảng sự cố có:

- Thời điểm alert đầu tiên và thời điểm tác động.
- Service, region, dependency, journey.
- Change markers.
- Đường dẫn metrics/logs/traces/synthetic.
- Root hypothesis và mức chắc chắn.
- Incident ID/owner.
- Danh sách alert đã được gộp và những alert **đang bị giữ riêng**.

…đã giúp Incident Commander giảm nhận định sai và ra quyết định tốt hơn nhiều so với việc đọc notification tuần tự.

## 10. Inhibition: ức chế triệu chứng khi có alert cha đáng tin

### 10.1. Nguyên tắc

**Inhibition** ngăn **notification** của alert đích khi một alert nguồn có điều kiện phù hợp đang firing. Ví dụ khi xác nhận một node mất kết nối, các cảnh báo PodDown trên chính node đó có thể không cần page riêng: người trực sẽ xử lý node, không sửa từng pod.

Điều kiện bảo vệ:

- Source phải **đáng tin**, có owner và được phát hiện đủ sớm.
- Source và target phải cùng **failure domain** có thể chứng minh, không chỉ trùng service.
- Target bị inhibit phải là **triệu chứng phụ có thể giải quyết khi xử lý source**.
- Tín hiệu tác động người dùng và correctness nghiêm trọng cần **đường riêng**; đừng mặc định inhibit toàn bộ `critical`.
- Phải có cách thấy **alert bị inhibit** trên dashboard và biết vì sao.
- Nếu source thiếu telemetry, rule inhibit không nên khiến bạn tưởng mọi thứ an toàn.

### 10.2. Ví dụ Alertmanager inhibition có phạm vi

Giả sử cả hai loại alert đều có label `cluster` và `node`, các nhãn đó được chuẩn hóa và không rỗng.

```yaml
inhibit_rules:
  - source_matchers:
      - alertname="NodeUnavailable"
      - severity="critical"
    target_matchers:
      - alertname="PodNotReady"
      - severity="warning"
    equal:
      - cluster
      - node
```

Đây là ví dụ **giới hạn hẹp**: chỉ inhibit `PodNotReady` warning trên đúng node/cluster đang có `NodeUnavailable` critical. Lưu ý quan trọng về triển khai: nhiều phiên bản hệ alerting xử lý **label thiếu như giá trị rỗng** khi so sánh `equal`. Vì thế phải bảo đảm các label dùng so sánh tồn tại và có giá trị ổn định ở **cả source và target**; nếu thiếu, có thể vô tình inhibit nhiều alert ở các node/cluster khác. Kiểm thử tình huống label thiếu trước khi áp dụng.

Không nên đặt:

```text
NodeUnavailable bất kỳ
    => inhibit mọi CheckoutSLOBurn và mọi CorrectnessViolation
```

Lý do: một node lỗi không chứng minh toàn bộ hành trình checkout chỉ hỏng vì node đó; ức chế cảnh báo kết quả nghiệp vụ có thể khiến đội không biết tác động đang nặng hơn dự kiến hoặc còn sự cố khác.

### 10.3. Inhibition khác silencing ở điểm nào?

- **Inhibition:** phụ thuộc **trạng thái firing của alert khác** và ràng buộc nhãn được cấu hình.
- **Silence:** dựa trên **thời gian, matchers và đối tượng người tạo**, không yêu cầu alert cha đang firing.

Hai cơ chế đều có thể làm mất notification nếu cấu hình quá rộng. Cần audit, test, hiển thị số alert đang bị ảnh hưởng và quy trình hết hạn rõ ràng.

## 11. Silence và maintenance window: giảm nhiễu có kiểm soát

### 11.1. Khi nào silence hợp lý?

Ví dụ đội hạ tầng thay node trong cụm staging theo kế hoạch. Một số `PodNotReady` có thể được kỳ vọng trong 10 phút. Có thể tạo silence **chỉ cho staging, cluster và loại alert liên quan**.

Một silence tốt nêu rõ:

- **Người tạo và người chịu trách nhiệm**.
- **Mục đích** và phiếu change/incident liên quan.
- **Thời gian bắt đầu, kết thúc hữu hạn**.
- **Matchers hẹp**, tránh khớp mọi service production.
- **Đường kiểm chứng thay thế** nếu chức năng trọng yếu bị ảnh hưởng.
- **Hành động sau hết hạn** và ai sẽ xóa silence sớm nếu thay đổi đã hoàn tất.

Không dùng silence cho mọi cảnh báo trên production chỉ để “giảm ồn”. Nếu bảo trì có thể gây tác động thực, cần phối hợp thông tin và giữ giám sát các SLI, correctness, an toàn hoặc nguồn ngoài băng phù hợp.

### 11.2. Nguy cơ silence kéo dài và regex quá rộng

| Tình huống | Rủi ro | Phòng ngừa |
| --- | --- | --- |
| Silence `severity=warning` trên toàn production | Che cả cảnh báo sớm về dung lượng và data lag | Giới hạn service/cluster, thời hạn, người duyệt |
| Regex khớp quá nhiều `alertname` | Tắt nhầm cảnh báo thiết yếu | Kiểm tra danh sách alert sẽ khớp trước khi tạo |
| Silence không có ngày kết thúc | Sự cố thực bị bỏ sót sau bảo trì | Bắt buộc expiry, rà soát silences đang hoạt động |
| Silence sai môi trường | Không báo sự cố production | Kiểm tra nhãn environment/region và test |
| Dùng silence thay cho sửa rule nhiễu | Lỗi lặp lại, khó đo false pages | Tạo action item cải tiến instrumentation/threshold |
| Silence nguồn parent của inhibition | Alert con bất ngờ xuất hiện hoặc vẫn có khoảng mù | Kiểm tra hành vi kết hợp silence/inhibition và routing thực tế |

Quy tắc chung: **silence là công cụ có thời hạn**, không phải cách vô hiệu hóa kiểm soát độ tin cậy lâu dài.

## 12. Flapping, ngưỡng và kiểm soát tốc độ thông báo

### 12.1. Alert flapping là gì?

Giả sử SLI 5 phút dao động quanh ngưỡng lỗi 1%:

```text
10:00  0,9%   OK
10:01  1,1%   firing
10:02  0,8%   resolved
10:03  1,2%   firing
10:04  0,9%   resolved
10:05  1,1%   firing
```

Nếu mỗi thay đổi tạo một page, người trực bị đánh thức nhiều lần dù đang điều tra cùng một suy giảm cục bộ. Flapping còn đến từ mất mẫu ngắn, target restart, retry có chu kỳ hoặc threshold đặt đúng baseline.

### 12.2. Các biện pháp và đánh đổi

| Kỹ thuật | Giảm nhiễu như thế nào? | Rủi ro/điểm cần kiểm thử |
| --- | --- | --- |
| `for` trong Prometheus | Điều kiện phải duy trì trước khi alert chuyển firing | Làm chậm page nếu áp dụng cho triệu chứng nghiêm trọng |
| `keep_firing_for` (nếu phiên bản hỗ trợ) | Giữ firing ngắn sau khi expression tạm hết đúng | Có thể kéo dài trạng thái firing sau khi lỗi đã hết |
| Hysteresis | Dùng ngưỡng bật và ngưỡng tắt khác nhau | Cần quy tắc rõ, tránh che suy giảm thật |
| Cửa sổ dài–ngắn / burn rate SLO | Bớt nhiễu một phút, vẫn phát hiện lỗi kéo dài | Cần SLI tốt, số mẫu, kiểm tra độ trễ |
| `group_wait` / `group_interval` | Gom nhiều alert và giảm cập nhật liên tiếp | Notification đến chậm nếu đặt quá lớn |
| `repeat_interval` | Hạn chế nhắc lặp khi alert còn firing | Không được làm alert bị quên |
| Correlation theo incident đang mở | Gắn biến động vào một timeline thay vì incident mới | Không được nuốt sự cố mới khác phạm vi |
| Rate limiting ở receiver | Bảo vệ pager/chat khỏi quá tải | Cần bảo đảm critical không bị drop âm thầm |

**Đừng thay ngưỡng critical chỉ để đạt mục tiêu giảm page.** Cần mô phỏng/replay tình huống thật, đo thời gian phát hiện và kiểm tra các ca mất dữ liệu, thanh toán trùng, outage diện rộng. Những quy tắc chặn thông báo phải có đường ưu tiên hoặc fallback thích hợp cho cảnh báo nguy cơ cao.

### 12.3. Ví dụ Prometheus rule có `for`

```yaml
groups:
  - name: checkout-slo
    interval: 30s
    rules:
      - alert: CheckoutCompletionDegraded
        expr: |
          (
            sum by (service, region) (
              rate(checkout_outcomes_total{result="bad"}[5m])
            )
            /
            sum by (service, region) (
              rate(checkout_outcomes_total[5m])
            )
          ) > 0.01
        for: 2m
        labels:
          severity: critical
          team: payments
        annotations:
          summary: "Checkout quá hạn/lỗi tại {{ $labels.region }}"
          description: "Đối chiếu SLI, số mẫu, pending và synthetic."
```

**Rule minh họa; chưa sẵn sàng production.** Nó giả định counter `checkout_outcomes_total` phát đúng một kết quả `good/bad` cho mỗi thao tác logic đã đến hạn. Phải xử lý series `bad` không tồn tại, mẫu số bằng 0, low traffic, metric missing, lỗi correctness không thể đảo ngược, nhóm nhãn, thời hạn thực tế và độ trễ tổng của `for + evaluation + group_wait + notification`.

### 12.4. Đừng nhầm severity với số notification

Một alert `critical` nên phản ánh tác động/rủi ro khẩn cần page; `warning` có thể cần ticket hoặc điều tra có hạn. Nhưng severity không phải công tắc duy nhất. Sự cố **nhà cung cấp thanh toán trùng tiền** có thể nghiêm trọng dù tỷ lệ lỗi nhỏ; một lỗi `CPUOver90` ở staging có thể không yêu cầu page.

Điều phối severity theo **hành trình, số người, mức độ hậu quả, khả năng lan rộng, workaround và policy**, không đếm số alert firing để tự động gán SEV1.

## 13. Ưu tiên alert gắn với SLI/SLO và tác động thực

Trong một cơn bão, alert nguyên nhân thường xuất hiện trước alert ảnh hưởng. Tuy vậy, quá trình xử lý nên ưu tiên theo **rủi ro và hành trình người dùng**.

| Tín hiệu | Cách dùng | Có nên page riêng? |
| --- | --- | --- |
| Checkout completion SLI giảm mạnh | Đo người dùng không nhận kết quả đúng hạn | Thường là tín hiệu page khi đủ tác động/ngưỡng |
| Tính tiền sai hoặc charge trùng | Có nguy cơ gây tổn thất khó đảo ngược | Escalate chuyên biệt dù ít mẫu |
| Cơ sở dữ liệu mất kết nối trong production | Giúp khoanh dependency và blast radius | Có thể page theo rủi ro, có thể gộp với incident tác động |
| `PodNotReady` ở 80 replica do cùng một node | Triệu chứng hạ tầng; cần owner thích hợp | Nên group/inhibit có điều kiện, không 80 page |
| Tăng CPU nhẹ, SLI vẫn ổn | Chỉ báo rủi ro/dung lượng | Theo dõi/ticket tùy policy |
| Synthetic E2E từ một vùng fail | Có thể là lỗi người dùng cục bộ hoặc probe | Kiểm chứng nhanh; page nếu rủi ro và bằng chứng đủ |
| Telemetry mất ở một cohort | Không thể tin dashboard xanh | Cần tuyến giám sát và kiểm chứng ngoài |
| Một provider webhook treo và queue age quá deadline | Đo khả năng hoàn tất nghiệp vụ | Page nếu ảnh hưởng/rủi ro đáng kể |

### 13.1. Burn rate hỗ trợ phát hiện, không thay severity

Giả sử checkout có SLO **99,9% thao tác hợp lệ hoàn tất đúng trong 2 phút**. Với tỷ lệ lỗi 1,5%:

\[
\mathrm{burn\ rate}=\frac{0.015}{1-0.999}=15\times
\]

Một cặp cửa sổ dài–ngắn, ví dụ 1 giờ và 5 phút, có thể phát hiện suy giảm vẫn đang diễn ra. Khi cùng lúc 100 alert container firing, một alert SLO có thể giúp xác định **tác động quan trọng cần điều phối**.

Tuy nhiên, khi một cohort rất nhỏ bị sai dữ liệu nghiêm trọng, SLI toàn cục có thể chưa vượt ngưỡng. Cần giữ **đường cảnh báo correctness, security, data loss** riêng, không để inhibition hoặc group_by rộng che mất.

### 13.2. Cảnh báo có thể hành động

Một notification hữu ích tối thiểu cho biết:

- **Triệu chứng và phạm vi:** dịch vụ, vùng, hành trình, nhóm ảnh hưởng, môi trường.
- **Bằng chứng tác động:** SLI/burn rate, số thao tác lỗi, mẫu số, synthetic/domain outcome.
- **Thời điểm:** bắt đầu phát hiện, khoảng đo, độ mới telemetry.
- **Mức khẩn và owner:** nhóm trực, route, incident ID nếu đã có.
- **Thông tin điều tra:** những alert đồng thời, dependency, thay đổi gần nhất, dashboard/trace/runbook.
- **Bước kế tiếp:** xác minh tác động, giảm thiểu an toàn và nhịp cập nhật.

Đừng biến notification thành hàng nghìn dòng log. Tóm tắt tác động ở đầu; thông tin chi tiết truy cập qua dashboard/log có quyền phù hợp.

## 14. Một cơn bão không chỉ có một sự cố: bảo vệ ranh giới

Một trong những lỗi nguy hiểm của giảm nhiễu là **gộp nhầm** (*over-correlation*).

### 14.1. Bốn dấu hiệu nên giữ incident hoặc đường escalation riêng

1. **Khác failure domain:** một vùng lỗi DNS và một vùng khác sai logic tính tiền.
2. **Khác rủi ro:** login latency tăng và lỗi phân quyền đọc dữ liệu tenant khác.
3. **Khác thời điểm đã phục hồi:** sự cố A được xác nhận hết, sự cố B bắt đầu sau khi A đóng.
4. **Khác hành trình và bằng chứng:** lỗi webhook provider B không liên hệ với mất index tìm kiếm, dù cùng thời điểm deploy.

### 14.2. Không để correlation che sự cố lan rộng

Giả sử lúc đầu chỉ `region-a` bị lỗi database, 10 phút sau `region-b` cũng suy giảm. Có thể là **cùng nguyên nhân lan rộng** hoặc **một lỗi độc lập**. Cần cập nhật blast radius, severity và thông điệp. Không chỉ append thông báo mới vào một nhóm chat cũ rồi bỏ qua việc tác động đang tăng.

Nên theo dõi:

- Số cohort/vùng mới xuất hiện.
- Tỷ lệ lỗi/SLI ở từng cohort.
- Người dùng và giao dịch bị ảnh hưởng thực tế.
- Thời gian từ thay đổi tới triệu chứng.
- Các triệu chứng **không khớp giả thuyết gốc**.
- Quyết định tách incident nếu điều phối hoặc mục tiêu giảm thiểu khác nhau.

### 14.3. Mất telemetry làm inhibition nguy hiểm hơn

Nếu parent `NodeUnavailable` không còn được đánh giá vì monitoring lỗi, một số child sẽ xuất hiện trở lại; nếu hệ thống xử lý sai trạng thái và tiếp tục inhibit dựa trên nguồn không đáng tin, có thể tạo khoảng mù. Tương tự, nếu source alert quá rộng hoặc label thiếu bị coi là trùng, nhiều child không liên quan có thể bị chặn.

Kết hợp **watchdog alert delivery, expected target inventory, no-data alerts và synthetic/business outcomes độc lập** để phát hiện lúc giảm nhiễu đi quá xa. “Không có page” chỉ tốt khi **có khả năng quan sát và kiểm chứng đáng tin**.

## 15. Quy trình xử lý alert storm trong 15 phút đầu

> Khung 15 phút dưới đây dùng để luyện tập; dấu hiệu mất dữ liệu, thanh toán trùng hoặc rủi ro an toàn cần được xử lý khẩn theo policy, không chờ hết khung thời gian.

```mermaid
flowchart TD
    A[Hàng chục/hàng trăm alert trong thời gian ngắn] --> B[Đảm bảo kênh thông tin và owner]
    B --> C[Chuẩn hóa service, region, severity, timestamp]
    C --> D[Kiểm tra chất lượng telemetry và đường alert]
    D --> E[Nhận diện nhóm lặp và cùng failure domain]
    E --> F[Đối chiếu SLI, RUM, synthetic, domain outcomes]
    F --> G{Có nhiều tác động / nguyên nhân khác nhau?}
    G -- Có hoặc chưa rõ --> H[Giữ các luồng escalation riêng]
    G -- Có thể chung --> I[Tập hợp chứng cứ, đặt giả thuyết]
    H --> J[IC phân công điều tra, giảm thiểu, truyền thông]
    I --> J
    J --> K[Áp dụng group/inhibit/silence có kiểm soát khi phù hợp]
    K --> L[Theo dõi tác động và các alerts bị ức chế]
    L --> M{Kết quả user và dữ liệu còn tồn đã phục hồi?}
    M -- Chưa --> J
    M -- Có --> N[Đóng incident, đo nhiễu và hậu kiểm]
```

### 15.1. Thứ tự thực hành

**Bước 1 — Giữ một kênh điều phối chung.** Chỉ định Incident Commander khi mức độ/rủi ro phù hợp; ghi incident ID, người trực và thời điểm bắt đầu. Tránh nhiều đội cùng rollback độc lập mà không biết nhau.

**Bước 2 — Chụp bức tranh ảnh hưởng.** Chọn SLI/end-to-end outcome cho hành trình quan trọng, lưu số mẫu, cohort, độ mới telemetry; nhận thông tin từ support và đối tác. Không đánh giá chỉ theo alert count.

**Bước 3 — Lọc trùng và phân mảnh.** Đếm alert theo `alertname, service, region, cluster, severity`; tìm hàng trăm `PodDown` trên cùng node hoặc một error class bị tạo fingerprint mới liên tục.

**Bước 4 — Phân nhóm giả thuyết.** Đối chiếu dependency graph, change timeline và logs/traces. Viết rõ điều đã xác minh và điều còn là giả thuyết.

**Bước 5 — Giữ cảnh báo nguy hiểm nổi bật.** Bảo vệ correctness, security, data loss, SLO người dùng và các ca failover không an toàn khỏi inhibition quá rộng.

**Bước 6 — Quyết định giảm nhiễu có owner.** Áp dụng grouping/routing dự kiến; nếu phải thêm silence tạm thời, đặt matcher hẹp, expiry, lý do và phương án kiểm chứng thay thế.

**Bước 7 — Chọn giảm thiểu tác động.** Rollback, chuyển tuyến, giảm rollout, giới hạn retry hoặc tách dependency theo runbook đã được đánh giá; tránh thao tác hàng loạt có thể làm tăng mất dữ liệu.

**Bước 8 — Kiểm chứng và cập nhật.** Theo dõi SLI/burn rate, synthetic, domain outcomes, backlog, vùng mới; ghi thay đổi người dùng và quyết định tiếp theo.

**Bước 9 — Kiểm tra notification delivery.** Khi cảnh báo nhiều bất thường, kiểm tra các kênh page/chat có bị rate limit/drop hay không; dùng kênh dự phòng nếu cần.

**Bước 10 — Chỉ đóng khi hậu quả tồn đã rõ.** Các triệu chứng mới hết chưa đủ nếu còn giao dịch pending, dữ liệu sai, DLQ hoặc người dùng cần hỗ trợ.

### 15.2. Một bảng “top signals” cho phòng incident

| Ưu tiên vận hành | Nguồn | Câu hỏi |
| --- | --- | --- |
| 1 | Domain SLI / synthetic | Người dùng không làm được việc gì, tỷ lệ và quy mô ra sao? |
| 2 | Correctness / security | Có hậu quả khó đảo ngược, trùng tiền, sai quyền, mất dữ liệu không? |
| 3 | Failure domain / dependency | Tín hiệu nào liên quan tới cùng node/cluster/region/provider? |
| 4 | Recent changes | Deploy, config, certificate, traffic route, scale event nào diễn ra trước tác động? |
| 5 | Notification health | Có alert đang firing mà người cần nhận chưa được báo? |
| 6 | Hidden/muted alerts | Có cảnh báo bị inhibit/silence có nội dung khác giả thuyết không? |

Cần trình bày **số lượng + nội dung + xu hướng**. Một giao dịch thanh toán trùng đáng được chú ý hơn một nghìn `PodRestart` nếu chính sách xác định hậu quả cao.

## 16. Case study: một database mất kết nối, hàng trăm alerts

### 16.1. Bối cảnh giả định

Ứng dụng thương mại điện tử có các service `checkout`, `catalog`, `orders`, `payments` và một cụm database phục vụ nhiều hành trình. Khi sự cố mạng ở region-a xuất hiện, mỗi replica, route và dependency bắt đầu phát alert. Một nhóm `payments` còn báo nguy cơ callback lặp.

**Các mốc, số liệu và tên alert dưới đây đều giả định để học tập.**

| Mốc | Bằng chứng | Quyết định đúng hướng |
| --- | --- | --- |
| **09:00** | SLI checkout 99,95%, synthetic pass | Baseline |
| **09:04** | Network policy change tại region-a | Ghi change marker, chưa kết luận nguyên nhân |
| **09:05** | 1 `DBConnectionUnavailable`, 40 `PodNotReady`, 30 `DependencyTimeout` | Nhận diện failure domain; chưa xử lý từng alert một |
| **09:06** | 60 `HTTP5xxHigh` trên 5 service, 15 `QueueLagHigh` | Group theo service/cluster, bảo toàn dữ kiện |
| **09:07** | `CheckoutSLOBurn` firing, synthetic checkout fail 4/5 lần | Có tác động người dùng thực, đánh giá severity |
| **09:08** | Hơn 200 notification do route theo pod và repeat quá ngắn | Xác định thiết kế routing tạo bão; IC lập luồng điều phối |
| **09:10** | Traces cho thấy DB connection timeouts tập trung region-a | Củng cố giả thuyết lỗi network/DB |
| **09:12** | Một `PaymentCorrectnessViolation` tại region-b | Không inhibit; kiểm chứng riêng rủi ro trùng tiền |
| **09:15** | Route grouped, PodNotReady trên node đã xác minh bị inhibit có kiểm soát | Giảm số thông báo mà vẫn giữ alert data/SLI |
| **09:23** | Rollback network policy sau kiểm tra tác động, timeout giảm | Xem SLI, synthetic, queue và error count |
| **09:35** | Checkout SLI ngắn hạn phục hồi; queue vẫn còn tồn | Chưa đóng incident |
| **09:48** | Queue được xử lý an toàn, đối soát payments hoàn tất; correctness case có kết luận riêng | Xác nhận phục hồi người dùng và xử lý hậu quả |
| **10:05** | Thử lại route/page, kiểm tra nhóm alert đã resolve, tổng hợp timeline | Kết thúc incident theo policy, chuẩn bị postmortem |

### 16.2. Tính toán nhiễu

Trước giảm nhiễu, trong 10 phút có 240 **notification** liên quan tới cùng vùng, nhưng chỉ 35 alert instance độc lập theo rule/labels sau khi bỏ các lần gửi lặp. Giả sử 30 trong 35 liên hệ đáng tin với cùng sự cố DB/network, 5 còn lại cần kiểm tra riêng.

- Không nên tuyên bố “240 sự cố đã được giảm thành một”: 240 là **notifications**, 35 là **alerts**, còn số incident phải được xác minh theo tác động và nguyên nhân.
- Sau grouping/inhibition, nếu chỉ còn 4 notification có ý nghĩa cho on-call và kênh impact, đó là cải thiện về **khối lượng trang báo**, không chứng minh hệ thống phát hiện tốt hơn nếu một `PaymentCorrectnessViolation` bị che.
- Nếu thời gian phát hiện checkout suy giảm tăng do `group_wait` quá dài, mức giảm nhiễu chưa chắc đáng giá.

**Chỉ số kiểm chứng quan trọng:** tác động được phát hiện sau bao lâu, đúng owner có nhận page không, có alert critical bị drop/over-inhibit không, và số thao tác người dùng bị lỗi trong quá trình ứng phó.

### 16.3. Tách hai luồng tác động

**Luồng A — mất kết nối database region-a:** Alert Pod/DB/HTTP/queue cùng hướng tới một giả thuyết, SLI checkout bị ảnh hưởng; có thể có một incident phối hợp nhiều service.

**Luồng B — correctness tại region-b:** Dù phát sinh gần cùng thời điểm, chưa có chứng cứ liên quan tới luồng A. IC cần giao owner kiểm tra, bảo vệ dữ liệu và giữ đường escalation riêng. Nếu sau này xác minh cùng một thay đổi gây cả hai, có thể liên kết timeline, nhưng không xoá dấu vết hay che alert trong lúc chưa rõ.

### 16.4. Postmortem không đổ lỗi

Các câu hỏi cải tiến:

1. Vì sao mỗi pod/route tạo notification riêng? Có thể group theo failure domain mà vẫn nhìn rõ service?
2. Rule nào có label động phá dedup?
3. Parent dependency alert có đủ tin cậy để inhibit child alerts hạ tầng, hay sẽ có khả năng missing telemetry?
4. SLI checkout có phát hiện kịp hơn/đủ rõ so với hàng trăm symptoms?
5. Receiver/on-call có giới hạn tốc độ, mất thông báo hoặc thiếu ACK?
6. Có cơ chế bảo vệ correctness/security không bị silence hoặc inhibit do chiến dịch giảm nhiễu?
7. Những lần thay đổi routing/silence trong incident có được audit và thu hồi sau đó?
8. Có thể diễn tập alert storm để kiểm tra policy, không cần làm hỏng dịch vụ thật?

Mỗi cải tiến cần owner, hạn và điều kiện nghiệm thu rõ; hậu kiểm tập trung vào **hệ thống và điều kiện ra quyết định**, không quy lỗi cho người đã bị ngập trong hàng trăm page.

## 17. Những anti-pattern dễ làm giảm chất lượng phát hiện

| Anti-pattern | Hậu quả | Hướng khắc phục |
| --- | --- | --- |
| Group tất cả production alerts thành một nhóm | Che service và rủi ro độc lập | Group theo owner/service/failure domain, kiểm chứng priority |
| Group theo `instance` hoặc `pod_uid` cho mọi alert | Một lỗi node sinh hàng trăm trang | Giữ nhãn cho drill-down, group notification theo cluster/node/service |
| Đưa timestamp, request ID vào label | Fingerprint thay đổi liên tục, dedup thất bại | Dùng annotation hoặc logs/traces phân quyền |
| Silence toàn bộ critical trong maintenance | Người dùng lỗi nhưng không ai biết | Matchers hẹp và giữ SLI/correctness tuyến riêng |
| Inhibit mọi symptom khi có `DatabaseDown` | Che lỗi thuộc vùng/provider khác | So khớp failure domain, thử thiếu label, giữ alert tác động |
| Tự gộp mọi alert cùng phút thành một incident | Nhầm tương quan với nguyên nhân | Kiểm chứng topology, cohort, kết quả nghiệp vụ |
| Giảm threshold/giãn cửa sổ chỉ để bớt page | Tăng thời gian phát hiện outage thật | Replay incident, đo latency và false negatives |
| Tắt cảnh báo do on-call phản ánh ồn | Không có kế hoạch đánh giá rủi ro | Ưu tiên sửa label/routing/grouping, có owner/test |
| Mất telemetry được xử lý như success | Dashboard xanh giả và không có page | UNKNOWN, absent/inventory/watchdog, nguồn ngoài |
| Gửi full log và PII trong page | Lộ dữ liệu, khó đọc thông điệp chính | Tóm tắt tác động; links kiểm soát quyền |
| Chỉ tối ưu số notification | Che sự cố mới và tác động lan rộng | Đo precision/recall, coverage, MTTD/MTTA và missed incidents |
| Không kiểm tra đường thông báo | Alert firing nhưng không đến người trực | Canary từ rule đến receiver, test on-call/ACK |
| Không hết hạn silence sau incident | Alert thật tiếp tục bị chặn | Audit expiry, owner và hậu kiểm |

## 18. Đo hiệu quả giảm nhiễu bằng dữ liệu

### 18.1. Chỉ số cấp notification và alert

| Chỉ số | Định nghĩa minh họa | Câu hỏi cần trả lời |
| --- | --- | --- |
| **Notifications per incident** | Tổng thông báo giao on-call / số incident đã được đánh giá | Mỗi incident làm mất bao nhiêu lần chú ý? |
| **Duplicate notification rate** | Tỷ lệ notification chỉ lặp lại cùng tập alert/trạng thái không có thay đổi cần hành động | Kênh đang spam do cấu hình nào? |
| **Alerts per incident** | Số alert instance liên kết / số incident | Instrumentation tạo nhiều triệu chứng tới đâu? |
| **Actionable page rate** | Page thực sự cần hành động khẩn / tổng page | Bao nhiêu lần đánh thức có giá trị? |
| **Unrouted / dropped notifications** | Số notification lỗi delivery, timeout hoặc không có owner | Có khoảng mù thông báo không? |
| **Inhibited/silenced alert count** | Số alert được giữ lại nhưng không giao notification | Có đang giảm nhiễu quá mạnh hoặc sai phạm vi? |
| **Flap count** | Số lần firing↔resolved của cùng alert trong khoảng | Rule có dao động quanh ngưỡng không? |

Đếm “một notification trùng” cần quy ước: một lần nhắc hữu ích cho incident chưa có owner có thể là hành động phù hợp, không nhất thiết là nhiễu. Ngược lại, số notification giảm mạnh không phải thành công nếu các page quan trọng bị loại bỏ.

### 18.2. Chỉ số cấp phát hiện và incident

| Chỉ số | Cách dùng | Lưu ý |
| --- | --- | --- |
| **MTTD** — mean time to detect | Khoảng trung bình từ bắt đầu tác động đến phát hiện | Mốc bắt đầu có thể ước lượng sau điều tra |
| **MTTA** — mean time to acknowledge | Từ thông báo có ý nghĩa đến khi người có trách nhiệm xác nhận | Cần phân biệt ack notification với thực sự bắt đầu điều tra |
| **Time to first useful action** | Từ nhận tín hiệu đến biện pháp/kiểm chứng tạo tiến triển | Có thể phản ánh tốt hơn chỉ số “nhận page” |
| **Alert precision** | Trong các alert được đánh giá, tỷ lệ liên quan incident/tác động thật | Phụ thuộc định nghĩa nhãn và cách dedup |
| **Detection recall/coverage** | Trong các incident cần phát hiện, bao nhiêu được phát hiện kịp | Missed incidents khó đếm; phải kết hợp support/postmortem |
| **Impact escalation latency** | Từ xác nhận tác động đến khi IC/owner cần thiết được triệu tập | Đo sự hiệu quả của routing và trách nhiệm |
| **Incident split/merge corrections** | Số lần gộp/tách do giả thuyết sai và hậu quả | Giúp điều chỉnh quy tắc tương quan |

### 18.3. Ví dụ đánh giá trước–sau

Giả sử trong một tháng:

| Chỉ số | Trước cải tiến | Sau cải tiến | Nhận xét |
| --- | ---: | ---: | --- |
| Notification tới on-call | 1.200 | 350 | Giảm 70,8% số notification |
| Số incident có tác động được xác minh | 30 | 28 | Chỉ để mô tả kỳ đo; hai kỳ không hoàn toàn tương đương |
| Median thời gian phát hiện | 6 phút | 5 phút | Tạm thời không xấu đi |
| Incident cần page nhưng bị bỏ sót | 1 | 0 | Tín hiệu tích cực, còn cần theo dõi dài hạn |
| Alert correctness bị inhibit nhầm | 0 | 0 | Kiểm tra có bị che khuất trong đánh giá không |
| Notification delivery fail | 5 | 0 | Kiểm chứng đường nhận tốt hơn |

Giảm từ 1.200 xuống 350 là **850 notification**, tương đương khoảng **70,8%**. Nhưng không được tuyên bố “đã cải thiện độ tin cậy 70,8%”: đây chỉ là mức giảm **số lần gửi**, không phải chất lượng dịch vụ hay recall. So sánh hai kỳ cần xét lưu lượng, số sự cố, deploy, lịch trực và quy tắc đếm.

### 18.4. Một ngưỡng kiểm soát hai chiều

Khi tinh chỉnh alerting, theo dõi **hai trục cùng lúc**:

- **Noise giảm:** fewer non-actionable pages, ít duplicate, nội dung rõ hơn, đúng owner hơn.
- **Detection được giữ hoặc tốt hơn:** không tăng missed critical incidents, không kéo dài MTTD/MTTA, vẫn phát hiện lỗi cohort nhỏ/correctness và monitoring loss.

Nếu giảm noise nhưng missed incidents tăng, cần xem lại group/inhibit/threshold và đường kiểm chứng độc lập.

## 19. Bài thực hành: thiết kế chính sách giảm nhiễu cho checkout

### 19.1. Đề bài

Một nền tảng checkout có 3 region, 5 service và 2 provider thanh toán. Trong 10 phút:

- 75 alert `PodNotReady` trên 3 node thuộc cluster-a, region-a.
- 20 alert `HTTP5xxHigh` trên checkout và orders ở region-a.
- 18 alert `DependencyTimeout` đều trỏ tới database region-a.
- 8 alert `QueueLagHigh` ở order-worker region-a.
- 2 alert `CheckoutSLOBurn`: một ở region-a, một ở region-b.
- 1 alert `PaymentCorrectnessViolation` ở provider-b region-b.
- 1 alert `TelemetryMissing` của exporter region-c.
- Hơn 200 notification vì `group_by` đang chứa `instance` và một số alert có label timestamp động.

Bằng chứng ngoài vào: checkout synthetic fail 4/5 lần tại region-a; synthetic region-b qua 5/5 lần, nhưng đối soát thanh toán region-b phát hiện một giao dịch có trạng thái trùng đáng tin; region-c đang thiếu telemetry nên kết quả chất lượng chưa đủ chắc.

**Nhiệm vụ:**

1. Phân biệt **số alert instance** với **số incident**. Nêu tại sao không thể khẳng định chỉ có một incident.
2. Đề xuất `group_by` theo owner/service/failure domain, không gộp rủi ro correctness ở region-b vào triệu chứng node ở region-a.
3. Chỉ ra những alert có thể được gộp notification và một cặp alert hạ tầng có thể inhibition an toàn **nếu** label node được xác minh đầy đủ.
4. Quyết định tuyến page/ticket cho SLO, PodNotReady, correctness, telemetry missing.
5. Viết mẫu notification ngắn cho Incident Commander gồm tác động, bằng chứng, owner, giới hạn và hành động.
6. Mô tả biện pháp xử lý cơn bão mà không cần silence toàn bộ production.
7. Đặt tiêu chí phục hồi và ba chỉ số kiểm tra chất lượng giảm nhiễu sau incident.

### 19.2. Gợi ý đáp án

**Câu 1:** Tổng số alert ở dữ liệu ví dụ là \(75+20+18+8+2+1+1=125\) alert instances, nhưng hơn 200 notification là do lặp gửi và phân mảnh nhóm. Có khả năng một incident ảnh hưởng DB/network region-a, một luồng điều tra correctness region-b và một sự cố/mất khả năng quan sát region-c. **Số incident thực** chỉ được quyết định sau kiểm chứng tác động, phạm vi và mối liên hệ nguyên nhân.

**Câu 2:** Với alerts hạ tầng, có thể group theo `environment, team, cluster, service`; với SLI trọng yếu, group theo `environment, team, service, region` để giữ rõ vùng tác động. Không đặt `instance` hoặc timestamp vào group key. Có thể cần route riêng cho `severity=critical` và type correctness/security.

**Câu 3:** `PodNotReady` của cùng node có thể group thành một notification theo node/cluster; `DependencyTimeout` và HTTP 5xx cùng service/vùng có thể trình bày liên kết trong incident. Nếu có alert `NodeUnavailable` được xác minh và cả source/target có label `cluster,node` đầy đủ, có thể inhibit `PodNotReady` warning trên node đó. Không inhibit `PaymentCorrectnessViolation` hoặc `CheckoutSLOBurn` theo cách “cứ có NodeUnavailable”.

**Câu 4:** Page cho checkout SLO region-a khi tác động đáng kể, page/escalate correctness region-b theo policy rủi ro, và cảnh báo telemetry missing region-c theo tuyến observability kèm nguồn ngoài. PodNotReady diagnostic nên group/inhibit có điều kiện; không page 75 lần. Không bác bỏ correctness chỉ vì synthetic login/checkout region-b thành công trên 5 phép thử: synthetic đó có thể không chạm trường hợp giao dịch sai.

**Câu 5 — mẫu tóm tắt:**

```text
Incident: checkout suy giảm tại region-a
Đã xác minh:
- Synthetic checkout fail 4/5 phép thử region-a.
- Checkout SLO đang burn nhanh; HTTP 5xx và timeout tăng.
- 75 PodNotReady tập trung trên 3 node cluster-a.

Đang điều tra:
- Tình trạng database/network region-a sau thay đổi gần đây.
- Phạm vi người dùng và giao dịch pending.

Cảnh báo song song cần owner riêng:
- Correctness violation provider-b region-b (rủi ro tài chính).
- TelemetryMissing region-c (chưa xác minh user impact).

Hành động:
- IC điều phối service/db, theo dõi SLI và tác động.
- Tạo grouping/inhibition hạ tầng phạm vi hẹp; giữ tuyến
  correctness/SLI độc lập, đối soát giao dịch tồn.
Cập nhật tiếp: [thời điểm, timezone].
```

**Câu 6:** Sửa label động; group theo failure domain, route critical ưu tiên; áp dụng inhibition hẹp cho symptom trên node đã biết lỗi; giới hạn thông báo lặp với cấu hình hợp lý; nếu cần silence tạm chỉ chọn đối tượng, expiry và owner. Theo dõi dashboard alert bị inhibit/silence và điều kiện thiếu telemetry.

**Câu 7:** Xác nhận SLI theo vùng, synthetic, correctness, queue/backlog, telemetry region-c và đường notification hoạt động. Đo notification/incident, actionable-page rate, MTTD/MTTA và missed critical incidents. Trong postmortem, kiểm tra các thay đổi routing có làm chậm page hoặc bỏ sót vùng mới không.

### 19.3. Câu hỏi mở rộng

Nếu sau khi group theo `service`, một incident mới về **sai quyền truy cập** phát sinh trong cùng service đang outage, làm sao bảo đảm cảnh báo này không bị chìm?

**Gợi ý:** giữ tuyến escalation chuyên biệt cho security/correctness với severity và routing phù hợp; không inhibit theo nhãn service quá rộng. Hiển thị alert type mới, change in scope và rủi ro riêng. Incident Commander có thể lập luồng điều tra hay incident riêng, kể cả khi notification đến cùng một kênh điều phối.

## 20. Runbook mẫu: ứng phó cơn bão cảnh báo

```text
TRIGGER
- Số lượng notification/alert tăng nhanh hoặc pager/chat quá tải
- Nhiều alerts hạ tầng đồng thời với SLO/user-facing failures
- Cảnh báo lặp qua nhiều chu kỳ hoặc đổi fingerprint liên tục
- Alert router/page delivery có dấu hiệu drop, retry hay timeout

STABILIZE
1. Chỉ định on-call lead / Incident Commander phù hợp severity.
2. Xác minh paging delivery còn hoạt động; mở kênh dự phòng nếu cần.
3. Bảo vệ tín hiệu user impact, correctness, security, data loss.
4. Chốt timeline, cohort ảnh hưởng, owner và triệu chứng chính.

NORMALIZE & CORRELATE
5. Đếm alert instance khác notification; nhận diện fingerprint động.
6. Group theo environment/team/service/cluster/region hợp lý.
7. Phân tích dependency, node, AZ, recent change và traces/logs.
8. Ghi rõ evidence, hypothesis, unknown; không suy root cause từ thời gian.
9. Kiểm tra service SLI, synthetic, RUM, domain outcomes và số mẫu.

CONTROL NOISE
10. Áp dụng grouping/routing dựa theo cấu hình đã kiểm thử.
11. Chỉ inhibit child có parent đáng tin và failure domain trùng.
12. Silence hẹp, có owner, lý do và thời hạn nếu cần bảo trì.
13. Kiểm tra alerts bị inhibit/silence không chứa tác động khác.
14. Duy trì đường cảnh báo và telemetry độc lập khi monitoring lỗi.

MITIGATE & VERIFY
15. Chọn rollback/failover/giảm tải an toàn theo tác động.
16. Theo dõi SLI theo cohort, phạm vi vùng mới, backlog, correctness.
17. Xác nhận notification tới đúng on-call, không bị drop.
18. Đóng incident khi user impact, hậu quả tồn và telemetry đạt điều kiện.

POSTMORTEM
19. Báo số notifications, unique alerts, incident, MTTD/MTTA.
20. Tìm rule có label động, flap, route quá nhỏ/rộng, silence rộng.
21. Giao owner sửa alert/routing/runbook, xác định test nghiệm thu.
22. Diễn tập bão alert có correctness độc lập và mất telemetry.
```

### Checklist kiểm tra trước khi giảm nhiễu trong production

- [ ] Mọi alert trọng yếu có owner, mục tiêu và hành động kỳ vọng.
- [ ] Phân biệt số alert instances, notification gửi ra và incident thực tế.
- [ ] Có nhãn ổn định cho environment, team, service, cluster/region; không dùng ID động trong fingerprint.
- [ ] Đã thử `group_by` đủ hẹp để không trộn impact độc lập nhưng đủ rộng để giảm per-pod noise.
- [ ] `group_wait` không làm chậm critical page quá mức; `repeat_interval` phù hợp nhịp điều phối.
- [ ] Inhibition chỉ dùng với parent có thật, cùng failure domain và label `equal` không thiếu/rỗng.
- [ ] Không inhibit mọi SLI/correctness/security chỉ vì dependency alert đang firing.
- [ ] Silence có owner, matcher hẹp, lý do, thời hạn và đường kiểm chứng thay thế.
- [ ] Có dashboard xem alert bị inhibit/silence, không xóa bằng chứng.
- [ ] Có cơ chế nhận diện service/region mới bị ảnh hưởng và tách incident khi cần.
- [ ] Đã kiểm tra no-data/telemetry missing, watchdog và alert delivery tới người trực.
- [ ] Notification ưu tiên tác động người dùng, số mẫu, thời điểm, on-call và runbook.
- [ ] Có kế hoạch so sánh trước–sau về noise **và** missed incidents/MTTD/MTTA.
- [ ] Đã diễn tập tình huống root cause chung nhưng xuất hiện thêm lỗi correctness khác vùng.
- [ ] Postmortem không đổ lỗi ghi lại thay đổi cấu hình tạm thời và hành động hoàn tác sau incident.

## 21. Ghi nhớ

**Giảm nhiễu không phải là tắt cảnh báo, mà là tổ chức thông tin để người trực nhận đúng tín hiệu cần hành động, đúng lúc và đúng người.** Grouping giảm số thông báo; deduplication nhận diện thông báo và alert lặp; correlation giúp kiểm chứng khả năng nhiều triệu chứng liên quan; inhibition và silence chỉ được dùng khi phạm vi, owner và nguy cơ che mất tín hiệu đã được kiểm soát. Hãy ưu tiên SLI/SLO, kết quả nghiệp vụ và phản ánh người dùng để đánh giá tác động, giữ đường cảnh báo riêng cho correctness, security và mất dữ liệu. Một cơn bão cảnh báo có thể chứa **nhiều incident khác nhau**, và một dashboard im lặng cũng có thể là monitoring failure. Incident Commander cần duy trì khả năng tách vấn đề, giảm thiểu an toàn, truyền thông trung thực và xác nhận khôi phục cả **chất lượng dịch vụ, dữ liệu tồn và đường cảnh báo**. Giá trị của việc giảm nhiễu chỉ được chứng minh khi số notification không hữu ích giảm **mà không làm tăng thời gian phát hiện hay số sự cố nghiêm trọng bị bỏ sót**.
