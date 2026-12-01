# Kiểm thử đường gửi từ tín hiệu đầu vào đến người nhận

Một alert rule có thể chạy đúng trong Prometheus nhưng người trực vẫn không nhận được page. Metric có thể bị thiếu, rule group có thể đánh giá chậm, Alertmanager có thể chọn sai route, receiver có thể từ chối webhook, paging provider có thể không chuyển tiếp hoặc lịch trực có thể không có người nhận. Vì vậy, kiểm tra riêng biểu thức PromQL hay kiểm tra một webhook thành công chưa đủ để chứng minh hệ thống cảnh báo hoạt động.

Với `DEVOPS_ALERTING_STRATEGY`, cần kiểm thử toàn tuyến từ tín hiệu sức khỏe dịch vụ đến người chịu trách nhiệm và bước xác nhận tiếp nhận. Bài học này trình bày cách chia tuyến thành các chặng có thể quan sát, xây dựng test alert an toàn, kiểm tra từng thành phần và diễn tập lỗi có kiểm soát. Mục tiêu là chứng minh cảnh báo đúng điều kiện, được định tuyến đúng owner, đến được thiết bị/kênh nhận và kích hoạt escalation khi không có acknowledgement.

## 1. Đường đi đầy đủ của một cảnh báo

Một đường gửi phổ biến với Prometheus và Alertmanager có thể mô tả như sau:

```mermaid
flowchart LR
    A[Ứng dụng và exporter] --> B[Prometheus scrape]
    B --> C[Rule evaluation]
    C --> D[Alert pending / firing]
    D --> E[Alertmanager]
    E --> F[Grouping / dedup / inhibition / silence]
    F --> G[Routing policy]
    G --> H[Receiver integration]
    H --> I[Email / chat / paging provider]
    I --> J[Thiết bị hoặc ứng dụng người trực]
    J --> K[Acknowledge]
    K --> L[Incident / hành động]
    I --> M[Timeout / escalation]
    M --> N[Người trực tiếp theo hoặc đội dự phòng]
```

Các chặng cần được xác định rõ:

1. **Tạo tín hiệu:** ứng dụng, exporter hoặc hệ thống tổng hợp phát metric phản ánh lỗi, latency, saturation, SLO hoặc dependency.
2. **Thu thập dữ liệu:** Prometheus scrape target; dữ liệu có timestamp, labels và độ phân giải đúng.
3. **Đánh giá rule:** Prometheus chạy PromQL theo evaluation interval, quản lý trạng thái `pending`, `firing` và `resolved`.
4. **Gửi alert:** Prometheus gửi alert instance tới một hoặc nhiều Alertmanager endpoint.
5. **Xử lý notification:** Alertmanager áp dụng grouping, deduplication, inhibition, silence và notification timing.
6. **Định tuyến:** route chọn receiver theo severity, service, environment, team và các nhãn liên quan.
7. **Giao tới hệ thống nhận:** webhook, email, chat hoặc paging provider nhận payload và xử lý theo giao thức.
8. **Thông báo tới người trực:** provider chuyển page tới người hoặc nhóm đang on-call theo lịch và chính sách.
9. **Xác nhận và hành động:** người trực acknowledge, mở/nhận incident, điều tra và thực hiện runbook.
10. **Chuyển cấp:** nếu không có người nhận trong thời hạn, paging provider hoặc quy trình trực chuyển tới người/đội tiếp theo.

Mỗi chặng cần có kết quả kiểm tra độc lập. Khi kiểm thử thất bại, phải xác định được alert dừng ở đâu, timestamp cuối cùng thành công là gì và thành phần nào chịu trách nhiệm.

## 2. Phân biệt phát hiện, gửi notification và người nhận acknowledge

Ba trạng thái thường bị nhầm lẫn:

| Trạng thái | Bằng chứng | Điều chưa thể kết luận |
| --- | --- | --- |
| Alert firing | Prometheus hiển thị alert instance ở trạng thái firing | Alertmanager đã nhận hoặc người trực đã được thông báo |
| Notification delivered/accepted | Alertmanager ghi nhận gửi thành công hoặc receiver trả response thành công theo giao thức | Ứng dụng người trực đã hiển thị page hoặc con người đã đọc |
| Acknowledged | Paging provider ghi nhận người nhận xác nhận | Sự cố đã được điều tra hoặc giảm thiểu |

HTTP `2xx` từ webhook receiver chỉ chứng minh endpoint đã chấp nhận request theo hợp đồng của endpoint đó. Nó không chứng minh notification đã được hiển thị trên điện thoại, người trực đã đọc hoặc đã nhận trách nhiệm. Tương tự, email server chấp nhận thư không có nghĩa thư vào inbox chính xác hay người nhận đã xem.

Hãy tách các mốc thời gian:

- `signal_at`: lúc tín hiệu bất thường xuất hiện trong nguồn dữ liệu.
- `observed_at`: lúc Prometheus scrape hoặc truy vấn thấy tín hiệu.
- `firing_at`: lúc alert chuyển sang firing.
- `alertmanager_received_at`: lúc Alertmanager nhận alert.
- `notification_sent_at`: lúc Alertmanager bắt đầu gửi notification.
- `receiver_accepted_at`: lúc receiver chấp nhận payload.
- `provider_delivered_at`: lúc provider xác nhận đã chuyển page tới endpoint/thiết bị theo khả năng quan sát của họ.
- `acknowledged_at`: lúc người trực xác nhận.
- `first_action_at`: lúc có hành động điều tra hoặc giảm thiểu đầu tiên.

Không phải provider nào cũng cung cấp đầy đủ các timestamp. Ghi rõ nguồn và mức tin cậy của mỗi mốc, không suy ra `acknowledged_at` từ một response HTTP.

## 3. Xác định hợp đồng kiểm thử trước khi chạy

Mỗi test case nên mô tả đầu vào, điều kiện kích hoạt, kết quả kỳ vọng và bằng chứng quan sát. Tránh kiểm thử kiểu “gửi thử xem có tới không” mà không biết cần so sánh điều gì.

Một test case tối thiểu có các trường:

| Trường | Nội dung |
| --- | --- |
| Test ID | Mã duy nhất của kịch bản |
| Mục tiêu | Chặng hoặc hành vi cần chứng minh |
| Environment | staging, test tenant hoặc môi trường cô lập |
| Alert labels | alertname, service, team, severity, environment và nhãn phân luồng |
| Trigger | Metric/sample hoặc alert payload dùng để tạo tín hiệu |
| Expected route | Receiver, nhóm trực hoặc kênh nhận mong muốn |
| Expected behavior | Notification, grouping, resolved, retry hoặc escalation dự kiến |
| Deadline | Thời gian tối đa cho từng chặng và toàn tuyến |
| Evidence | Log, timestamp, event ID, screenshot hoặc provider delivery record |
| Cleanup | Cách kết thúc alert, hủy test notification và dọn dữ liệu |

Đặt deadline theo mục tiêu vận hành của service. Ví dụ, một page production-critical có thể cần tới Alertmanager trong vài chục giây và tới provider trong vòng một phút. Đây là ngưỡng minh họa; phải đo baseline và thống nhất với SLO/đội trực.

### Tiêu chí đạt toàn tuyến

Một test chỉ PASS khi tất cả điều kiện bắt buộc đã được chứng minh:

- Tín hiệu đầu vào có thể quan sát và đúng nhãn.
- Rule chuyển sang firing đúng thời gian dự kiến.
- Alertmanager nhận alert và không bị silence/inhibition ngoài ý muốn.
- Route chọn đúng receiver theo service/team/severity/environment.
- Receiver xử lý payload thành công và có correlation ID.
- Paging provider chọn đúng lịch trực và người nhận thử nghiệm.
- Người nhận xác nhận được trên kênh thử nghiệm.
- Nếu không acknowledge, escalation tới đúng đích trong thời gian đã định.
- Alert resolved tạo trạng thái kết thúc phù hợp và test được dọn sạch.

Nếu một chặng không có bằng chứng, đánh dấu `INCONCLUSIVE` hoặc `BLOCKED`, không tự coi là PASS.

## 4. Thiết kế môi trường kiểm thử an toàn

Ưu tiên một staging environment hoặc tenant thử nghiệm có receiver và lịch trực giả lập. Không để test alert vô tình đánh thức đội production hoặc tạo incident giả.

Các biện pháp cần có:

- Dùng `environment="staging"` hoặc label riêng như `test_run_id` để phân biệt alert kiểm thử.
- Tạo route riêng tới receiver thử nghiệm, chat room thử nghiệm hoặc paging sandbox.
- Dùng số điện thoại/email/endpoint test do tổ chức kiểm soát; không dùng danh tính người dùng thật khi không cần.
- Đảm bảo matcher của route production không bắt test alert.
- Đặt thời hạn test ngắn và dọn silence, alert, ticket, incident giả sau khi chạy.
- Tắt tích hợp tự động tạo incident production trong môi trường thử.
- Giới hạn quyền và secret của receiver test; không sao chép token production vào log hoặc fixture.
- Thống nhất trước với đội trực nếu diễn tập có thể gửi page thật.

Nếu bắt buộc kiểm tra một thành phần production, dùng test alert có phạm vi rõ, receiver test hoặc lịch trực được chỉ định và thông báo trước. Không phát một alert `severity="page"` tới route mặc định chỉ để kiểm tra.

### Nhãn nhận diện test alert

Ví dụ một tập labels:

```yaml
labels:
  alertname: NotificationPathTest
  service: alerting-platform
  team: sre
  environment: staging
  severity: warning
  test_run_id: pathcheck-2026-12-01-001
```

`test_run_id` giúp liên kết sự kiện giữa Prometheus, Alertmanager, receiver và log kiểm thử. Không đưa ID có cardinality cao vào metric thường xuyên hoặc label của metric sản xuất; chỉ dùng trên alert test có vòng đời ngắn và dọn sau test. Nếu nền tảng không cho phép custom label, dùng annotation hoặc correlation ID trong payload.

## 5. Kiểm tra tín hiệu đầu vào và scrape

Trước khi kiểm tra notification, xác nhận dữ liệu đầu vào tồn tại và đúng.

### Kiểm tra instrumentation

- Metric được phát từ đúng service hoặc exporter.
- Counter, gauge và histogram có semantics đúng; đơn vị đo không bị nhầm.
- Labels `service`, `environment`, `region`, `team` và `severity` được chuẩn hóa.
- Timestamp mới, không bị stale hoặc trễ vượt ngưỡng.
- Metric có đủ sample để query như `rate()` hoặc histogram quantile hoạt động.
- Không có cardinality bùng nổ do request ID, user ID hoặc label thay đổi liên tục.

### Kiểm tra scrape

Trong Prometheus, xem target status và truy vấn các tín hiệu như `up` cùng metric mục tiêu. Xác nhận:

1. Target xuất hiện trong service discovery.
2. Scrape thành công và timestamp sample mới.
3. Labels sau relabeling khớp với alert rule.
4. Scrape interval/timeout phù hợp với độ trễ phát hiện.
5. Target mất kết nối được phát hiện bằng rule phù hợp.

Một lỗi thường gặp là alert query không trả series do label mismatch. Khi đó rule có thể không tạo alert dù metric gốc vẫn có. Kiểm tra truy vấn PromQL trực tiếp trong cùng Prometheus và cùng thời điểm với rule evaluation.

### Kiểm tra dữ liệu thiếu

Không coi “không có series” là hệ thống khỏe. Nếu test làm metric biến mất, xác minh có alert `absent()`/`absent_over_time()` hoặc kiểm tra inventory target để phát hiện. Phân biệt target scrape fail với target bị xóa khỏi service discovery; hai trường hợp có thể tạo dữ liệu khác nhau.

## 6. Kiểm tra Prometheus rule evaluation

Rule test cần chứng minh biểu thức và trạng thái alert hoạt động theo thiết kế.

Các điểm cần xác nhận:

- PromQL trả về đúng vector và nhãn cho test sample.
- `for` làm alert đi qua `pending` và `firing` đúng thời điểm.
- Điều kiện mất trước khi hết `for` làm pending reset.
- Label identity ổn định, không tạo alert instance mới ngoài ý muốn.
- Annotation có summary, description, dashboard và runbook link đúng.
- Severity và team labels được gắn chính xác.
- `keep_firing_for` (nếu dùng) giữ firing sau phục hồi ngắn theo kỳ vọng.
- Rule group không đánh giá chậm hoặc lỗi.

Ví dụ rule thử:

```yaml
groups:
  - name: notification-path-test
    interval: 15s
    rules:
      - alert: NotificationPathTest
        expr: notification_path_test_signal == 1
        for: 15s
        labels:
          service: alerting-platform
          team: sre
          environment: staging
          severity: warning
        annotations:
          summary: "Kiểm tra đường gửi cảnh báo"
          description: "Test run {{ $labels.test_run_id }} đã kích hoạt."
```

Đây là rule minh họa; metric `notification_path_test_signal` cần được tạo riêng trong staging. Nếu dùng `test_run_id` trong labels, phải kiểm soát số lần tạo và dọn dữ liệu sau test. Với rule test tự động, có thể dùng fixture sample thay vì giữ metric test chạy liên tục.

### Dùng promtool

`promtool check rules` kiểm tra cú pháp rule file. `promtool test rules` kiểm tra kết quả biểu thức và trạng thái alert theo chuỗi sample có thời gian xác định. Hai lệnh này kiểm tra rule; chúng không chứng minh Alertmanager hoặc người trực nhận được notification.

Ví dụ luồng kiểm tra:

```bash
promtool check rules notification-path-test.yml
promtool test rules notification-path-test.test.yml
```

Chạy phiên bản `promtool` tương thích với Prometheus đang triển khai. Lưu test fixture cùng rule trong repository, đưa vào CI và yêu cầu test chạy khi thay đổi threshold, labels, `for`, recording rule hoặc alert expression.

## 7. Kiểm tra Prometheus gửi tới Alertmanager

Sau khi alert firing, xác minh Prometheus gửi alert tới endpoint Alertmanager được cấu hình.

Kiểm tra:

- Địa chỉ Alertmanager đúng environment và không trỏ nhầm production.
- Kết nối mạng, DNS, TLS certificate và authentication hoạt động.
- Prometheus có thể kết nối tới tất cả Alertmanager endpoint cần thiết.
- Không có lỗi timeout, TLS handshake, HTTP 4xx/5xx hoặc retry kéo dài.
- Alertmanager nhận đúng labels, annotations, `startsAt`, `endsAt` và generator URL.
- External labels không làm sai route hoặc identity.

Với HA, kiểm tra các Prometheus replica và Alertmanager replica theo kiến trúc thực tế. Xác minh một alert không tạo page trùng chỉ vì nhiều replica gửi cùng dữ liệu. Kiểm tra trạng thái cluster/peer và hành vi khi một replica mất kết nối.

Không chỉ dựa vào metric “số alert gửi” của Prometheus. Đối chiếu log phía Prometheus và Alertmanager, alert state API/UI, timestamp và fingerprint. Nếu Prometheus log lỗi gửi nhưng Alertmanager vẫn nhận từ replica khác, ghi nhận đó là một đường HA hoạt động có điều kiện, không kết luận mọi endpoint đều khỏe.

## 8. Kiểm tra Alertmanager xử lý notification

Alertmanager có thể nhận alert nhưng không gửi notification do chính sách xử lý. Cần kiểm tra từng cơ chế.

### Grouping và deduplication

- Alert cùng group key được gom theo `group_by` dự kiến.
- Alert khác service/region/cluster được tách nếu cần hành động độc lập.
- Notification đầu tiên gửi sau `group_wait`.
- Thay đổi group gửi cập nhật theo `group_interval`.
- Alert vẫn firing được nhắc lại theo `repeat_interval`.
- Alert refresh không tạo notification lặp không cần thiết.

### Inhibition và silence

- Test alert không bị silence production hoặc silence cũ khớp nhầm.
- Source/target inhibition chỉ áp dụng trong cùng dependency scope.
- Target bị inhibition vẫn có thể quan sát trong alert state.
- Khi source resolved, target được đánh giá lại và notification được gửi nếu còn firing theo policy.
- Silence test có matcher hẹp, expiry rõ và được dọn sau test.

### Timing và resolved notification

- `group_wait`, `group_interval` và `repeat_interval` phù hợp với mục tiêu gửi.
- Receiver có `send_resolved` theo yêu cầu; xác minh notification resolved có được gửi hay không.
- Notification không bị trì hoãn quá lâu vì group chờ hoặc route mute timing.
- Thời gian gửi được đo riêng với thời gian người trực acknowledge.

Ví dụ cấu hình minh họa:

```yaml
route:
  receiver: default-test
  group_by: [environment, service, team]
  group_wait: 10s
  group_interval: 1m
  repeat_interval: 30m
  routes:
    - matchers:
        - environment="staging"
        - test_run_id!=""
      receiver: notification-test
      group_wait: 5s

receivers:
  - name: default-test
    webhook_configs:
      - url: "https://receiver.example.invalid/default"
        send_resolved: true
  - name: notification-test
    webhook_configs:
      - url: "https://receiver.example.invalid/test"
        send_resolved: true
```

Các URL `.example.invalid` là placeholder. Cấu hình thật phải dùng endpoint test do tổ chức quản lý, xác thực và TLS phù hợp. Đảm bảo route test được đặt đúng vị trí trong cây route, matcher chính xác và không có route production bắt test alert trước đó. Xác nhận cú pháp bằng công cụ kiểm tra cấu hình của phiên bản Alertmanager đang chạy.

## 9. Kiểm tra receiver và webhook contract

Receiver là điểm nối giữa Alertmanager và hệ thống tiếp nhận. Một receiver tốt cần xử lý payload đúng, trả response đúng giao thức, ghi log đủ để điều tra và tránh tạo hành động trùng khi Alertmanager retry.

### Kiểm tra payload

Đối với webhook Alertmanager, kiểm tra các trường phổ biến:

- `receiver`, `status`, `groupKey` và `externalURL`.
- `groupLabels`, `commonLabels`, `commonAnnotations`.
- Mảng `alerts` gồm labels, annotations, `startsAt`, `endsAt`, generator URL, fingerprint và status.
- `status` của notification và trạng thái từng alert.
- Các trường nội bộ do gateway bổ sung như correlation ID hoặc test run ID.

Không giả định mọi alert trong group có chung annotation hoặc cùng trạng thái. Template nên xử lý trường hợp một alert, nhiều alert, firing và resolved.

### Response và timeout

- Receiver trả status code theo hợp đồng; lỗi được ghi nhận và có khả năng retry theo chính sách.
- Timeout đủ ngắn để Alertmanager không bị treo, nhưng đủ cho thao tác receiver cần thực hiện.
- Receiver không chờ con người acknowledge trước khi trả HTTP response.
- Payload được xác thực nguồn gửi; endpoint không nhận webhook tùy tiện từ Internet.
- Secret được lưu trong secret manager hoặc cơ chế an toàn, không ghi vào log.
- Body quá lớn, payload thiếu trường và ký tự Unicode được xử lý đúng.

### Idempotency và retry

Webhook có thể được gửi lại khi timeout hoặc lỗi mạng. Receiver nên xử lý idempotent: cùng một notification/event ID hoặc cùng khóa group/status không tạo ticket, incident hoặc chat message trùng không cần thiết. Không dùng timestamp thay đổi liên tục làm khóa idempotency.

Kiểm thử các trường hợp:

- Receiver trả `2xx` nhanh.
- Receiver trả `5xx` tạm thời rồi phục hồi.
- Receiver timeout sau khi đã xử lý payload nhưng trước khi response tới Alertmanager.
- Receiver trả `4xx` do payload không hợp lệ hoặc auth thất bại.
- Receiver nhận payload trùng lặp.
- Receiver không khả dụng và trở lại sau một khoảng thời gian.

Ghi nhận số lần retry, số sự kiện dedup, thời gian phục hồi và kết quả cuối cùng. Tránh retry vô hạn hoặc retry đồng thời quá lớn làm receiver quá tải khi có alert storm.

## 10. Kiểm tra paging provider và lịch trực

Một webhook thành công mới chỉ là điểm giao cho provider. Cần kiểm tra tiếp logic người nhận.

- Receiver map đúng `service`, `team`, `severity` và escalation policy.
- Lịch trực hiện tại có người nhận hợp lệ.
- Timezone và lịch ngày nghỉ được áp dụng đúng.
- Người trực có thiết bị/kênh đang hoạt động và quyền nhận page.
- Fallback recipient hoặc backup team được cấu hình.
- Quiet hours hoặc notification preference không chặn page khẩn cấp trái chính sách.
- Provider ghi nhận delivery attempt, delivery result và acknowledgement.
- Nếu primary không nhận hoặc không acknowledge, escalation chuyển tới đúng người tiếp theo.

Dùng test schedule hoặc sandbox user để kiểm tra. Nếu cần xác nhận trên lịch trực production, thông báo trước cho các bên liên quan và dùng test alert có nhãn, receiver hoặc policy riêng để tránh incident giả.

### Acknowledgement và escalation

Đặt một deadline rõ ràng từ lúc provider xác nhận page đã được gửi tới lúc người nhận acknowledge. Ví dụ, page SEV1 có thể yêu cầu acknowledge trong 5 phút và chuyển cấp sau đó; thời gian thực tế phải theo chính sách trực của tổ chức.

Kiểm thử cả hai nhánh:

1. **Có acknowledgement:** primary nhận page, acknowledge đúng hạn, escalation dừng hoặc được đánh dấu đã tiếp nhận theo policy.
2. **Không acknowledgement:** primary không xác nhận, provider chuyển cấp tới backup/Incident Commander, và sự kiện escalation được ghi lại.

Không nhầm Alertmanager `repeat_interval` với acknowledgement timeout. Alertmanager nhắc lại notification khi alert còn firing; paging provider quản lý acknowledgement và escalation theo lịch trực. Nếu cả hai cùng nhắc, người trực có thể nhận nhiều page; cần kiểm tra phối hợp để tránh trùng lặp.

## 11. Kiểm tra kênh email, chat và các tích hợp phụ

Mỗi kênh có cách xác nhận khác nhau.

| Kênh | Điều cần kiểm tra | Bằng chứng tối thiểu |
| --- | --- | --- |
| Email | SMTP/API acceptance, địa chỉ người nhận, spam/quarantine, template và link | Message ID, provider delivery status, mailbox test nhận thư |
| Chat | Bot/token, channel ID, quyền post, rate limit, format và link | Message ID, channel test thấy message, log API |
| Webhook | TLS, authentication, schema, response, timeout, retry | Request ID, response code, receiver log và idempotency record |
| Mobile/paging app | Device registration, push token, app permission, provider delivery | Delivery status, test device nhận push và acknowledgement |
| SMS/voice | Số test, quốc gia/format, nhà cung cấp, quiet hours, retry và fallback | Provider message/call ID, delivery status hoặc xác nhận trên thiết bị test |

Không dùng một kênh phụ làm bằng chứng duy nhất cho page quan trọng. Nếu policy yêu cầu nhiều kênh, kiểm tra thứ tự, song song hay fallback theo đúng cấu hình. Kiểm tra rate limit và giới hạn gửi để alert storm không làm hệ thống thông báo bị khóa hoặc chậm.

## 12. Fault injection: chứng minh đường gửi khi có lỗi

Kiểm thử đường tốt là cần thiết nhưng chưa đủ. Cần mô phỏng các lỗi có khả năng xảy ra để chứng minh hệ thống phát hiện, retry, fallback hoặc chuyển cấp đúng.

| Tình huống | Cách mô phỏng an toàn | Kết quả mong đợi |
| --- | --- | --- |
| Metric không xuất hiện | Dừng exporter test hoặc bỏ sample trong staging | Missing telemetry alert hoặc test thất bại được phát hiện |
| Scrape timeout | Giới hạn network/response của target test | Prometheus ghi scrape error; alert test theo policy firing |
| Rule evaluation lỗi | Dùng rule fixture sai trong CI/staging | Validation thất bại, không deploy rule lỗi |
| Prometheus không kết nối Alertmanager | Chặn endpoint test tạm thời | Send error được ghi, retry hoặc HA endpoint khác hoạt động theo thiết kế |
| Một Alertmanager replica down | Dừng replica staging | Replica còn lại tiếp tục nhận và gửi notification theo HA design |
| Silence ngoài ý muốn | Tạo silence test khớp alert test | Watchdog phát hiện suppression; test xác nhận alert state vẫn tồn tại |
| Inhibition sai | Tạo source/target với labels mismatch và match | Chỉ target đúng phạm vi bị ức chế |
| Route không có receiver | Dùng label test không có route phù hợp | Fallback hoặc route validation phát hiện, không mất âm thầm |
| Receiver trả 500 | Cấu hình receiver test trả lỗi tạm thời | Retry/backoff và recovery được ghi nhận |
| Receiver timeout | Làm receiver test chậm hơn timeout | Lỗi timeout được quan sát, retry không tạo duplicate action |
| Provider không gửi push | Dùng sandbox device không nhận push | Provider báo failure hoặc chuyển kênh/fallback |
| Người trực không acknowledge | Không ack trong paging sandbox | Escalation tới backup đúng deadline |
| Lịch trực trống | Tạo test schedule không có primary | Fallback/on-call manager được kích hoạt hoặc cấu hình lỗi được cảnh báo |
| Alert resolved | Làm điều kiện test trở lại bình thường | Resolved notification gửi nếu `send_resolved` được bật |

Fault injection cần có thời hạn, owner, rollback và cleanup. Chỉ làm trên staging/sandbox hoặc môi trường production được phê duyệt với phạm vi cực hẹp. Không cố tình ngắt Alertmanager, receiver hoặc lịch trực production trong giờ vận hành chỉ để thử nghiệm.

## 13. Đo độ trễ từng chặng và toàn tuyến

Một test có thể đến được người nhận nhưng chậm hơn deadline. Hãy đo từng khoảng:

\[
T_{end-to-end} = T_{acknowledged} - T_{signal}
\]

Và phân rã:

\[
T_{end-to-end} = D_{scrape} + D_{evaluation} + D_{for} + D_{prometheus\rightarrow AM} + D_{group} + D_{receiver} + D_{provider} + D_{human}
\]

Trong đó:

- `D_scrape`: tín hiệu xuất hiện tới lúc Prometheus có sample.
- `D_evaluation`: chờ lần đánh giá rule đầu tiên nhìn thấy điều kiện.
- `D_for`: thời gian pending đã cấu hình.
- `D_prometheus→AM`: thời gian gửi alert sang Alertmanager.
- `D_group`: thời gian grouping/mute policy trước notification.
- `D_receiver`: thời gian receiver xử lý và phản hồi.
- `D_provider`: thời gian provider chuyển page tới người nhận.
- `D_human`: thời gian từ khi người nhận có thể thấy page tới lúc acknowledge.

Đây là cách phân rã ngân sách, không phải tất cả thành phần đều có timestamp trực tiếp hoặc cộng đơn giản trong mọi kiến trúc. Nếu gửi song song nhiều kênh, tổng thời gian tới người nhận có thể là thời gian của nhánh nhanh nhất. Ghi rõ cách đo và dùng correlation ID để nối sự kiện.

Theo dõi p50, p90/p95 và tỷ lệ vượt deadline. Trung bình có thể che giấu những lần webhook hoặc provider bị chậm kéo dài. Phân tích theo severity, service, receiver và kênh để tìm chặng có độ trễ cao.

### Ví dụ ngân sách

Giả sử mục tiêu test là người trực sandbox acknowledge trong 90 giây kể từ lúc tín hiệu xuất hiện:

| Chặng | Ngân sách minh họa |
| --- | ---: |
| Scrape | 15 giây |
| Evaluation và `for` | 20 giây |
| Prometheus tới Alertmanager | 5 giây |
| Group wait | 5 giây |
| Receiver/provider | 15 giây |
| Người nhận acknowledge | 30 giây |
| **Tổng** | **90 giây** |

Nếu thực tế p95 của receiver/provider là 35 giây, phải tìm nguyên nhân hoặc phân bổ lại ngân sách. Không giảm `for` nếu độ trễ nằm ở provider; cũng không tăng repeat interval để che một webhook gửi chậm.

## 14. Quan sát và log cần có để điều tra

Mỗi chặng nên tạo dấu vết có thể liên kết. Một bộ bằng chứng tối thiểu:

| Thành phần | Bằng chứng |
| --- | --- |
| Exporter/target | Metric sample, scrape status, scrape duration, target labels |
| Prometheus | Rule evaluation status, alert state, fingerprint, startsAt, send error |
| Alertmanager | Alert received, group key, route/receiver, silence/inhibition match, notification attempt |
| Receiver | Request ID, payload schema validation, response status, processing duration |
| Provider | Delivery ID, target schedule/user, delivery status, retry, acknowledgement và escalation |
| On-call workflow | Incident ID, actor, ack timestamp, first action và outcome |

Dùng một `test_run_id` hoặc correlation ID xuyên suốt nếu các thành phần hỗ trợ. Nếu không thể truyền cùng ID qua mọi hệ thống, tạo mapping giữa fingerprint, group key, notification ID và provider delivery ID.

Không log token, webhook secret, password, nội dung message nhạy cảm hoặc thông tin cá nhân không cần thiết. Có thể log receiver name, credential ID, HTTP status, latency và event ID để điều tra mà không làm lộ bí mật.

### Theo dõi chính hệ thống cảnh báo

Alerting pipeline cần có health check riêng:

- Prometheus target health và rule evaluation errors.
- Alertmanager availability, cluster peer status và notification failures.
- Queue hoặc backlog xử lý webhook ở receiver.
- Provider API error rate, delivery failures và rate limit.
- Tuổi của event cuối cùng tới từng receiver test/health check.
- Tình trạng lịch trực, primary/backup coverage và escalation test.
- Tình trạng audit log và pipeline telemetry độc lập.

Không để một hệ thống alerting tự giám sát hoàn toàn chính nó qua cùng một receiver duy nhất. Cần ít nhất một health signal hoặc watchdog ở ngoài tuyến đang được kiểm tra.

## 15. Kiểm thử thay đổi cấu hình và hồi quy

Mỗi thay đổi alert rule, route hoặc receiver có thể làm hỏng một phần tuyến đã hoạt động. Đưa kiểm thử phù hợp vào CI/CD.

### Khi thay đổi Prometheus rule

- Chạy `promtool check rules`.
- Chạy `promtool test rules` với spike, kéo dài, resolve và thiếu dữ liệu.
- So sánh labels, annotations, severity, `for` và runbook link.
- Kiểm tra metric và recording rule đầu vào.

### Khi thay đổi Alertmanager

- Kiểm tra cấu hình bằng công cụ tương ứng với phiên bản.
- Kiểm tra cây route và receiver được chọn cho từng bộ labels mẫu.
- Kiểm tra group key, group timing, repeat và send_resolved.
- Test silence/inhibition và trường hợp labels thiếu/mismatch.
- Test receiver payload, timeout, retry và idempotency.

### Khi thay đổi paging provider

- Test schedule, primary, backup, timezone và ngày nghỉ.
- Test push/email/SMS/voice theo chính sách.
- Test acknowledgement, timeout và escalation.
- Test provider outage và fallback channel.

### Hợp đồng test theo lớp

Một pipeline CI có thể chia thành:

1. Unit test PromQL và alert state.
2. Config test cho Alertmanager.
3. Integration test Prometheus → Alertmanager.
4. Contract test Alertmanager → receiver.
5. Integration test receiver → provider sandbox.
6. End-to-end exercise tới test user và escalation schedule.

Không cần chạy diễn tập tới điện thoại thật ở mọi commit. Unit/config/contract tests có thể chạy thường xuyên; end-to-end tới sandbox chạy theo lịch, trước đợt phát hành lớn hoặc sau thay đổi receiver, credential và on-call policy.

## 16. Test matrix cho toàn tuyến

Ma trận dưới đây là bộ kịch bản nền tảng để đội vận hành tùy chỉnh theo kiến trúc.

| ID | Đầu vào | Chặng trọng tâm | Kết quả mong đợi |
| --- | --- | --- | --- |
| TP-01 | Metric vượt ngưỡng đủ `for` | Exporter → Prometheus → Alertmanager | Alert firing, đúng labels và route |
| TP-02 | Spike ngắn hơn `for` | Rule evaluation | Không page; pending reset đúng |
| TP-03 | Metric biến mất | Scrape/absence detection | Missing telemetry được phát hiện theo policy |
| TP-04 | Alert có test label | Route | Chỉ receiver sandbox nhận |
| TP-05 | Hai alert cùng group | Grouping | Một notification group với đủ alert |
| TP-06 | Alert cùng identity refresh | Dedup | Không tạo page lặp ngoài policy |
| TP-07 | Source và target inhibition | Inhibition | Target notification bị chặn đúng phạm vi |
| TP-08 | Silence hết hạn | Silence lifecycle | Notification trở lại sau expiry |
| TP-09 | Receiver trả 500 rồi phục hồi | Retry | Gửi lại theo policy, không tạo duplicate action |
| TP-10 | Receiver trả 2xx | Webhook contract | Alertmanager ghi nhận accepted, receiver lưu event ID |
| TP-11 | Provider sandbox gửi page | Provider delivery | Test user nhận notification |
| TP-12 | Test user acknowledge | Ack | Provider ghi timestamp và dừng escalation |
| TP-13 | Không acknowledge | Escalation | Backup nhận page đúng hạn |
| TP-14 | Alert resolved | Resolved delivery | Receiver nhận resolved nếu được bật |
| TP-15 | Một Alertmanager replica down | HA | Replica còn lại tiếp tục phục vụ theo thiết kế |
| TP-16 | Receiver timeout sau khi xử lý | Idempotency | Retry không tạo ticket/incident trùng |
| TP-17 | Route không match | Default route | Fallback đúng hoặc config test phát hiện lỗi |
| TP-18 | Lịch trực trống | On-call schedule | Fallback/manager được thông báo |
| TP-19 | Credential hết hạn | Authentication | Lỗi được quan sát và cảnh báo qua kênh độc lập |
| TP-20 | Audit pipeline mất heartbeat | Independent monitoring | Watchdog phát hiện mất dấu vết |

Mỗi test case cần lưu `test_run_id`, cấu hình phiên bản, timestamp, kết quả và bằng chứng. Nếu một test phụ thuộc vào người thật, dùng lịch sandbox hoặc người tham gia đã đồng ý trước.

## 17. Ví dụ diễn tập toàn tuyến

Giả sử đội SRE cần kiểm tra cảnh báo lỗi API của `checkout` từ metric đến người trực sandbox.

### Chuẩn bị

- Prometheus staging có metric `notification_path_test_signal`.
- Alert rule `NotificationPathTest` có `for: 15s`.
- Alertmanager staging có route cho `environment=staging` và `test_run_id`.
- Receiver webhook test ghi request ID và trả response theo contract.
- Paging provider sandbox có user `oncall-test-primary` và backup `oncall-test-backup`.
- Lịch test có acknowledgement timeout 30 giây và escalation sau timeout.

### Thực hiện

1. Tạo test run ID duy nhất và đặt metric test thành 1.
2. Xác nhận Prometheus scrape sample và rule chuyển pending.
3. Sau `for`, xác nhận alert firing với `service`, `team`, `severity`, `environment` và `test_run_id` đúng.
4. Xác nhận Alertmanager nhận alert, chọn route `notification-test` và tạo group.
5. Receiver test ghi payload, trả `2xx` và lưu correlation ID.
6. Provider sandbox gửi page tới primary.
7. Primary acknowledge trong nhánh test thứ nhất; xác nhận escalation dừng.
8. Chạy nhánh test thứ hai với user không acknowledge; xác nhận backup nhận page sau 30 giây.
9. Đặt metric về 0, xác nhận alert resolved và resolved notification được xử lý.
10. Xóa test event, ticket/incident giả và dữ liệu test theo retention.

### Đánh giá

Đối chiếu timeline từng chặng, kiểm tra deadline và xác nhận không có notification nào đi tới receiver production. Nếu provider nhận webhook nhưng test user không nhận page, lỗi nằm sau receiver; không sửa PromQL. Nếu Alertmanager chọn sai receiver, kiểm tra labels và route trước khi kiểm tra provider.

## 18. Xử lý lỗi theo điểm cuối cùng thành công

Khi một test thất bại, tìm chặng cuối cùng có bằng chứng thành công rồi kiểm tra chặng kế tiếp.

| Bằng chứng cuối cùng | Khả năng lỗi tiếp theo | Hướng điều tra |
| --- | --- | --- |
| Metric sample có mặt | Rule không trả alert | PromQL, label matcher, evaluation, `for`, rule error |
| Alert firing trong Prometheus | Alertmanager không thấy alert | Endpoint, DNS, TLS, network, send error, HA configuration |
| Alertmanager nhận alert | Không có notification | Silence, inhibition, route, group wait, mute timing |
| Notification attempt được tạo | Receiver không nhận | URL, TLS, auth, timeout, DNS, firewall |
| Receiver trả 2xx | Provider không gửi | Mapping receiver, provider API, credentials, rate limit |
| Provider ghi delivered | Thiết bị không hiển thị | Push token, app permission, device state, carrier/provider status |
| Người nhận thấy page nhưng không ack | Ack workflow lỗi hoặc hướng dẫn không rõ | Provider action, link, quyền ứng dụng, escalation policy |
| Primary không ack nhưng backup không nhận | Escalation lỗi | Schedule, timeout, timezone, fallback recipient |

Không nhảy thẳng tới chỉnh threshold khi lỗi nằm ở route hoặc provider. Cũng không kết luận “người trực bỏ lỡ page” nếu chưa có bằng chứng provider đã giao thành công tới thiết bị/kênh nhận.

## 19. Bảo mật và độ tin cậy của đường gửi

Notification payload có thể chứa tên service, môi trường, lỗi, URL dashboard và thông tin vận hành. Cần bảo vệ cả đường truyền lẫn endpoint.

- Dùng TLS cho webhook và API; xác thực nguồn gửi bằng cơ chế được tổ chức hỗ trợ.
- Giới hạn quyền token theo receiver và environment; luân chuyển credential theo chính sách.
- Không ghi secret, token hoặc payload nhạy cảm vào log.
- Validate payload, giới hạn kích thước và rate limit endpoint.
- Chống replay hoặc request giả nếu receiver có thể bị gọi từ bên ngoài.
- Phân tách test và production credentials, endpoint và channel.
- Có retry/backoff nhưng tránh tạo retry storm.
- Bảo vệ audit event và lưu lịch sử thay đổi receiver/route.
- Kiểm tra quyền truy cập runbook/dashboard để người trực mở được khi cần.

Nếu notification chứa dữ liệu người dùng hoặc thông tin bảo mật, chỉ gửi phần tối thiểu cần cho triage và dẫn tới hệ thống có phân quyền để xem chi tiết. Không đưa nội dung request, token hoặc dữ liệu cá nhân vào labels dùng để routing.

## 20. Lịch kiểm thử và tiêu chí vận hành

Không nên chỉ kiểm tra đường gửi khi mới cài đặt. Credential hết hạn, lịch trực thay đổi, endpoint đổi, certificate hết hạn hoặc quyền bot bị thu hồi có thể làm tuyến hỏng sau nhiều tháng.

Một lịch tham khảo:

| Tần suất | Nội dung |
| --- | --- |
| Mỗi commit thay rule | PromQL/rule unit test và config lint |
| Mỗi thay đổi route/receiver | Config test, contract test và routing integration test |
| Hàng ngày | Health check endpoint, queue, provider API và audit heartbeat |
| Hàng tuần | Synthetic alert tới receiver sandbox và kiểm tra delivery |
| Hàng tháng | Diễn tập acknowledgement/escalation với lịch test |
| Trước release lớn | Full end-to-end test và fault injection trong staging |
| Sau thay đổi credential, on-call policy hoặc provider | Test ngay kênh và escalation liên quan |

Tiêu chí vận hành nên gồm:

- Tỷ lệ test end-to-end PASS theo kỳ.
- p50/p95 thời gian từ firing tới receiver acceptance và provider delivery.
- p50/p95 thời gian tới acknowledgement.
- Tỷ lệ route đúng receiver.
- Tỷ lệ receiver/provider lỗi và thời gian phục hồi.
- Tỷ lệ escalation thành công khi không acknowledge.
- Tỷ lệ alert resolved được xử lý đúng.
- Số lần test vô tình gửi tới production receiver (mục tiêu bằng 0).

Đặt ngưỡng theo severity và cam kết của từng service. Một test thành công trong staging không đảm bảo production có cùng DNS, credential, rate limit hoặc on-call schedule; cần có health check production không gây page và diễn tập có kiểm soát theo quy trình.

## 21. Checklist trước khi xác nhận đường gửi hoạt động

- [ ] Đã xác định đầy đủ các chặng từ metric tới acknowledgement và escalation.
- [ ] Test có ID, environment, labels, deadline, receiver kỳ vọng và cleanup plan.
- [ ] Test alert được cô lập khỏi route production mặc định.
- [ ] Metric và scrape có dữ liệu mới, labels chính xác.
- [ ] Prometheus rule chuyển pending/firing/resolved đúng theo test.
- [ ] Prometheus gửi được alert tới Alertmanager endpoint cần thiết.
- [ ] Alertmanager grouping, dedup, inhibition, silence và route đúng policy.
- [ ] Receiver validate payload, response, timeout, retry và idempotency.
- [ ] Provider chọn đúng lịch trực, primary, backup và kênh nhận.
- [ ] Đã kiểm tra cả nhánh acknowledge và không acknowledge.
- [ ] Escalation chuyển cấp đúng người trong thời gian quy định.
- [ ] Resolved notification được xử lý đúng nếu receiver yêu cầu.
- [ ] Có timestamp, correlation ID và evidence cho từng chặng.
- [ ] Đã diễn tập ít nhất một lỗi receiver/provider trong sandbox.
- [ ] Test data, silence, ticket và incident giả được dọn sau khi chạy.
- [ ] Có health check độc lập để phát hiện chính đường gửi bị lỗi.

Kiểm thử đường gửi từ tín hiệu đầu vào đến người nhận là cách chứng minh hệ thống cảnh báo có thể hỗ trợ người trực khi sự cố xảy ra. Bằng cách tách các chặng, đo thời gian, kiểm tra từng hợp đồng tích hợp và diễn tập cả nhánh lỗi, đội vận hành biết alert có được phát hiện, gửi, định tuyến, giao tới người nhận và chuyển cấp đúng hay không. Một tuyến chỉ được coi là sẵn sàng khi có bằng chứng từ đầu vào tới acknowledgement, cùng cơ chế độc lập để phát hiện khi chính tuyến thông báo bị gián đoạn.
