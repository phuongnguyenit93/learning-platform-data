# Phân biệt trạng thái điều kiện với trạng thái gửi thông báo

Một cảnh báo có thể đã hết điều kiện kích hoạt nhưng thông báo vẫn còn trong hệ thống on-call; ngược lại, điều kiện có thể đang firing nhưng người trực chưa nhận được thông báo. Hai việc này thuộc hai vòng đời khác nhau. Trạng thái điều kiện cho biết phép đo của dịch vụ đang ở tình trạng nào. Trạng thái gửi thông báo cho biết hệ thống cảnh báo đã xử lý, định tuyến và chuyển thông tin tới nơi nhận ra sao. Nếu gộp chúng thành một trạng thái duy nhất, đội vận hành khó biết sự cố đã hết, thông báo bị trì hoãn, kênh gửi bị lỗi hay người trực chưa xác nhận.

Trong DEVOPS_ALERTING_STRATEGY, cảnh báo phải có thể hành động dựa trên sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Vì vậy, cần thiết kế riêng trạng thái của alert rule, trạng thái xử lý thông báo của Alertmanager hoặc hệ thống tương đương, và trạng thái tiếp nhận/xử lý incident của nền tảng on-call. Mỗi lớp có trách nhiệm và điều kiện chuyển trạng thái riêng.

## 1. Ba vòng đời cần phân biệt

Một luồng cảnh báo thường có ba lớp:

| Lớp | Câu hỏi được trả lời | Ví dụ trạng thái hoặc sự kiện |
|---|---|---|
| Điều kiện cảnh báo (alert rule) | Điều kiện đo lường có đang đúng không? | Inactive, Pending, Firing; sau đó trở lại inactive/resolved |
| Xử lý thông báo (notification pipeline) | Cảnh báo có đủ điều kiện gửi, được nhóm và chuyển tới receiver chưa? | Được nhận, được group, bị silence/inhibit, gửi thử, gửi thành công hoặc lỗi gửi |
| Incident/on-call | Có người nhận trách nhiệm và đang xử lý chưa? | Được tạo, được giao, acknowledged, escalated, resolved/closed |

Các tên trạng thái ở lớp thứ hai và thứ ba phụ thuộc sản phẩm tích hợp. Không có một bộ trạng thái phổ quát áp dụng cho mọi nền tảng. Điều quan trọng là hợp đồng giữa các lớp phải rõ: lớp nào phát sự kiện, lớp nào giữ trạng thái, ai xác nhận đã nhận việc và điều kiện nào đóng incident.

```mermaid
flowchart TD
    A[Metric và điều kiện alert rule] --> B{Biểu thức có đúng?}
    B -- Không --> C[Inactive]
    B -- Có --> D[Pending nếu còn thời gian for]
    D -->|Đủ thời gian| E[Firing]
    C -->|Điều kiện đúng trở lại| D
    E --> F[Alertmanager nhận firing alert]
    F --> G{Silence hoặc inhibition?}
    G -- Có --> H[Không gửi notification lúc này]
    G -- Không --> I[Grouping và routing]
    I --> J[Notification attempt]
    J --> K{Receiver chấp nhận?}
    K -- Có --> L[Provider/on-call tiếp nhận]
    K -- Không --> M[Lỗi gửi, retry hoặc xử lý theo integration]
    L --> N[Người trực acknowledge và xử lý]
    E -->|Biểu thức hết đúng| O[Resolved alert]
    O --> P[Alertmanager xử lý cập nhật/resolved notification]
    P --> Q[Incident/provider cập nhật theo tích hợp]
```

Sơ đồ mô tả các bước khái quát. Một số hệ thống có thể gửi qua nhiều lớp trung gian, hoặc không có trạng thái delivery chi tiết. Silence/inhibition ngăn thông báo trong phạm vi quy tắc; chúng không làm cho điều kiện đo lường trở thành bình thường.

## 2. Trạng thái của alert rule

Trong Prometheus, một alert rule thường có ba trạng thái chính:

- **Inactive:** biểu thức không trả về chuỗi thời gian thỏa điều kiện cảnh báo. Alert instance không hoạt động.
- **Pending:** biểu thức đang đúng, nhưng thời gian duy trì trong `for` chưa đủ. Hệ thống đang chờ xác nhận tình trạng kéo dài.
- **Firing:** biểu thức vẫn đúng và đã thỏa thời gian `for`; alert được phát đi tới Alertmanager hoặc đầu ra đã cấu hình.

Nếu không khai báo `for`, alert có thể chuyển từ inactive sang firing ngay khi biểu thức đúng tại lần đánh giá. `for` không phải thời gian gửi thông báo; nó là điều kiện giữ biểu thức đúng trước khi alert chuyển sang firing.

Ví dụ rule:

```yaml
groups:
  - name: checkout-alerts
    interval: 30s
    rules:
      - alert: CheckoutHighErrorRatio
        expr: checkout:error_ratio:rate5m > 0.05
        for: 2m
        keep_firing_for: 1m
        labels:
          severity: page
          service: checkout
        annotations:
          summary: "Tỷ lệ lỗi checkout vượt ngưỡng"
```

Trong ví dụ, rule được đánh giá mỗi 30 giây. Khi tỷ lệ lỗi vượt 5%, alert chuyển sang pending. Nếu điều kiện tiếp tục đúng đủ 2 phút, alert chuyển sang firing. `keep_firing_for: 1m` giữ alert ở trạng thái firing thêm tối đa một phút sau khi biểu thức không còn đúng, giúp tránh dao động ngắn làm alert đóng/mở liên tục. Tính năng này cần được kiểm tra theo phiên bản Prometheus và cấu hình thực tế.

### Chuyển trạng thái và thời điểm bắt đầu

Thời điểm alert bắt đầu firing không nhất thiết là thời điểm người dùng bắt đầu bị ảnh hưởng. Nếu biểu thức dùng cửa sổ 5 phút, scrape mỗi 30 giây và có `for: 2m`, phát hiện có thể trễ so với thời điểm lỗi đầu tiên. Thời gian gửi qua Alertmanager và provider on-call còn cộng thêm độ trễ khác.

Khi điều kiện trở lại bình thường, Prometheus có thể chuyển alert về inactive sau khi xét `keep_firing_for` nếu được cấu hình. Một số rule có thể mất dữ liệu hoặc không có chuỗi thời gian; trường hợp này cần được phân biệt với giá trị đo bằng 0. Không nên mặc định “không có alert instance” nghĩa là dịch vụ khỏe nếu pipeline telemetry có thể bị mất dữ liệu.

## 3. Trạng thái của thông báo không phải trạng thái của điều kiện

Khi alert firing được gửi tới Alertmanager, Alertmanager xử lý nó theo các chính sách như grouping, routing, silencing và inhibition. Nó quyết định notification nào cần gửi tới receiver và khi nào gửi. Việc này có thể trì hoãn hoặc loại bỏ một notification mà không thay đổi trạng thái firing của alert rule.

Ví dụ:

- Alert rule đang firing nhưng bị silence trong thời gian bảo trì. Điều kiện vẫn đang đúng; thông báo bị chặn theo silence.
- Một cảnh báo con bị inhibition vì cảnh báo cấp cao hơn đang hoạt động. Alert con vẫn có thể firing; thông báo con không được gửi trong phạm vi inhibition.
- Nhiều alert firing được group thành một notification. Số alert instance đang hoạt động có thể lớn hơn số thông báo được gửi.
- Alertmanager đã gửi notification tới webhook và nhận phản hồi HTTP thành công. Điều đó chứng minh receiver đã chấp nhận request, nhưng chưa chắc người trực đã đọc hoặc acknowledge incident.
- Receiver lỗi hoặc timeout. Alert rule vẫn firing dù thông báo chưa được chuyển thành công.

Do đó, dashboard vận hành nên hiển thị riêng số alert firing, số notification gửi thành công/thất bại, số alert đang bị silence/inhibit và số incident chưa được acknowledge. Một con số “active alerts” duy nhất không đủ để xác định tình trạng đầu cuối.

## 4. Grouping, deduplication và thời gian gửi

Alertmanager thường gom các alert có chung một tập nhãn thành notification group. Cấu hình `group_by` xác định các nhãn dùng để phân nhóm. Grouping giúp nhiều alert cùng một sự cố được trình bày trong một thông báo thay vì gửi một tin cho mỗi instance.

Một số thời gian quan trọng:

| Cấu hình | Vai trò | Tác động tới vòng đời thông báo |
|---|---|---|
| `group_wait` | Chờ một khoảng sau khi group mới xuất hiện trước khi gửi notification đầu tiên | Cho các alert liên quan đến cùng sự cố có thời gian tham gia group |
| `group_interval` | Khoảng chờ trước khi gửi cập nhật tiếp theo cho một group đã được thông báo | Giới hạn tần suất gửi thay đổi mới của group |
| `repeat_interval` | Khoảng thời gian trước khi nhắc lại notification nếu group vẫn còn firing | Nhắc lại cảnh báo chưa được giải quyết theo chu kỳ |

Ví dụ cấu hình:

```yaml
route:
  receiver: default
  group_by: [alertname, service, environment]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - severity="page"
      receiver: oncall-pager
    - matchers:
        - severity="ticket"
      receiver: operations-ticket
```

Các giá trị chỉ mang tính minh họa. `group_wait` có thể trì hoãn page đầu tiên; phải chọn đủ ngắn để không làm chậm phản ứng với sự cố nghiêm trọng. `group_interval` và `repeat_interval` cần phù hợp với cách provider xử lý cập nhật và nhắc lại. Nên cấu hình `repeat_interval` theo bội số hợp lý của `group_interval`; Alertmanager có thể làm tròn thời gian lặp theo chu kỳ group.

Deduplication giúp tránh gửi lại cùng một notification khi trạng thái group không thay đổi. Nó dựa trên fingerprint và trạng thái đã gửi của group, vì vậy việc thay đổi nhãn định danh alert có thể tạo fingerprint mới và phát sinh notification khác. Tránh đưa nhãn biến động như request ID hoặc pod UID vào danh tính cảnh báo nếu không thực sự cần.

Grouping và deduplication chỉ kiểm soát thông báo. Chúng không gộp các alert rule thành một điều kiện đo lường và không làm giảm số lỗi thực tế.

## 5. Silence và inhibition tác động ở đâu?

**Silence** là quy tắc tạm thời chặn notification dựa trên các matcher nhãn, thường có thời điểm bắt đầu, kết thúc và người tạo. Silence hữu ích trong bảo trì đã lên lịch hoặc khi đội trực đã có kế hoạch xử lý một tình huống đã biết. Nó không thay đổi biểu thức alert rule và không xác nhận sự cố đã phục hồi.

**Inhibition** là quy tắc chặn notification của alert đích khi alert nguồn thỏa điều kiện và các nhãn `equal` được khớp. Ví dụ, cảnh báo mất kết nối từng instance có thể bị inhibit khi cảnh báo toàn vùng mất kết nối đang firing. Alert đích vẫn tồn tại; chỉ notification bị ngăn trong phạm vi quy tắc.

| Tình huống | Trạng thái alert rule | Trạng thái notification |
|---|---|---|
| Alert firing bình thường | Firing | Được group và gửi theo route |
| Alert firing trong silence | Firing | Bị silence, không gửi trong thời gian khớp |
| Alert con firing khi alert nguồn inhibit | Firing | Bị inhibition trong phạm vi nhãn khớp |
| Alert firing nhưng webhook lỗi | Firing | Notification attempt thất bại; xử lý retry tùy integration |
| Alert đã resolved | Không còn firing | Alertmanager xử lý cập nhật/resolved notification theo cấu hình receiver |

Silence nên có lý do, người sở hữu, thời gian hết hạn và phạm vi hẹp. Không dùng silence dài hạn để che một cảnh báo thường xuyên gây nhiễu; hãy sửa ngưỡng hoặc logic cảnh báo. Inhibition cần được kiểm thử để không chặn một sự cố độc lập chỉ vì nó trùng một vài nhãn chung.

## 6. Gửi thành công không đồng nghĩa người trực đã acknowledge

Khi Alertmanager gọi webhook, email, chat hoặc một integration on-call, phản hồi thành công thường chỉ cho biết endpoint nhận request. Nó không nhất thiết chứng minh thông báo đã tới thiết bị, được hiển thị, được đọc hoặc được một người nhận trách nhiệm.

Nên phân biệt các mốc sau:

1. **Notification được tạo:** hệ thống quyết định cần gửi một thông báo cho group.
2. **Delivery attempt:** hệ thống gọi receiver hoặc nhà cung cấp.
3. **Receiver accepted:** endpoint trả phản hồi cho biết đã nhận request theo giao thức tích hợp.
4. **Provider delivered:** nhà cung cấp xác nhận thông báo đã tới đích theo khả năng quan sát của họ, nếu có hỗ trợ trạng thái này.
5. **Acknowledged:** một người trực xác nhận đã nhận trách nhiệm xử lý incident.
6. **Resolved/closed:** điều kiện sự cố đã phục hồi và incident được đóng theo quy trình.

Không phải mọi kênh đều cung cấp đủ sáu mốc. Webhook tự xây có thể chỉ ghi nhận HTTP 2xx; email thường không cung cấp bằng chứng người nhận đã đọc; nền tảng on-call có thể có trạng thái delivered, acknowledged và escalated riêng. Cần ghi rõ mức bằng chứng mà mỗi integration cung cấp.

### Acknowledgment không làm alert tự hết

Khi người trực bấm acknowledge, họ xác nhận đã nhận trách nhiệm hoặc đang xử lý. Thao tác này thường dừng/escalate nhắc nhở theo chính sách on-call, nhưng không thay đổi metric và không làm Prometheus chuyển alert sang inactive. Nếu điều kiện vẫn đúng, alert vẫn firing và có thể tiếp tục được gửi lại theo cấu hình.

Ngược lại, alert rule chuyển sang resolved không đảm bảo incident đã được người trực xác nhận hoặc đã hoàn tất hậu kiểm. Một integration có thể tự đóng incident khi nhận resolved event; integration khác giữ incident mở cho tới khi người xử lý đóng thủ công. Phải cấu hình và kiểm thử hành vi này thay vì giả định mọi hệ thống đồng bộ giống nhau.

## 7. Resolved notification và đóng incident

Khi biểu thức không còn đúng, Prometheus phát cập nhật alert đã resolved theo chu kỳ gửi alert. Alertmanager tiếp nhận cập nhật này và xử lý notification group. Receiver có thể được cấu hình gửi thông báo resolved, ví dụ trong cấu hình webhook hoặc tích hợp tương ứng có tùy chọn `send_resolved`.

Nếu resolved notification bị tắt, người nhận có thể chỉ thấy thông báo firing ban đầu mà không nhận được tin báo tình trạng đã phục hồi. Khi đó, dashboard hoặc hệ thống on-call vẫn cần nguồn dữ liệu để xác định alert đã hết. Nếu bật resolved notification, cần xác nhận provider có cập nhật đúng incident cũ thay vì tạo một incident mới.

Đóng incident nên xét nhiều điều kiện:

- Điều kiện SLI/SLO đã trở lại mức chấp nhận được trong khoảng phục hồi đã định.
- Dữ liệu telemetry tiếp tục được thu thập; trạng thái thiếu dữ liệu không bị hiểu nhầm là khỏe.
- Hành động giảm thiểu đã hoàn tất và tác động còn tồn đọng được kiểm tra.
- Giao dịch, hàng đợi hoặc dữ liệu bị ảnh hưởng đã được xử lý nếu cần.
- Người sở hữu xác nhận incident có thể đóng theo quy trình của tổ chức.

Một alert resolved chỉ xác nhận điều kiện của rule đã hết theo logic hiện tại. Nó không tự chứng minh nguyên nhân đã được loại bỏ, dữ liệu đã được sửa hoặc mọi người dùng đã phục hồi.

## 8. Theo dõi và chẩn đoán sự cố trong đường truyền thông báo

Để tìm đúng điểm nghẽn, hãy lưu các mốc thời gian và định danh xuyên suốt:

| Mốc | Dữ liệu nên ghi |
|---|---|
| Điều kiện bắt đầu đúng | Thời điểm bắt đầu, rule, labels, giá trị SLI và cửa sổ đánh giá |
| Alert chuyển firing | Thời điểm firing, thời gian `for`, fingerprint và trạng thái rule |
| Alertmanager nhận alert | Thời điểm nhận, receiver/route, group key và trạng thái firing/resolved |
| Notification được lên lịch | Group, lý do chờ `group_wait` hoặc `group_interval`, silence/inhibition nếu có |
| Delivery attempt | Thời điểm thử, receiver, HTTP/status hoặc lỗi integration |
| Provider tiếp nhận | ID incident hoặc message nếu được trả về |
| Acknowledgment | Người nhận, thời điểm, escalation state |
| Resolved/closed | Thời điểm điều kiện hết, resolved notification và thời điểm incident đóng |

Các metric vận hành hữu ích gồm số alert firing theo service/severity, số notification attempt, số lỗi gửi, độ trễ từ firing tới attempt, độ trễ tới receiver, số incident chưa acknowledge và số lần escalation. Tên metric phụ thuộc sản phẩm; cần tránh đưa fingerprint hoặc định danh cá nhân có cardinality cao thành nhãn không kiểm soát.

Một số cách chẩn đoán:

- **Alert firing nhưng không có notification:** kiểm tra route, matcher, group wait, silence, inhibition và trạng thái Alertmanager.
- **Notification attempt có lỗi:** kiểm tra DNS, TLS, xác thực, rate limit, timeout và phản hồi receiver.
- **Receiver trả thành công nhưng không có incident:** kiểm tra mapping payload, quyền tích hợp, quy tắc tạo incident và log phía provider.
- **Incident được tạo nhưng không acknowledge:** kiểm tra lịch trực, phân công, kênh đẩy, escalation policy và người nhận dự phòng.
- **Alert đã resolved nhưng incident còn mở:** kiểm tra `send_resolved`, webhook cập nhật, ánh xạ fingerprint/incident ID và chính sách đóng incident.
- **Incident đã đóng nhưng alert vẫn firing:** kiểm tra xem người trực đóng thủ công mà điều kiện chưa hết, hoặc provider có đóng incident mà không phản hồi về hệ thống cảnh báo hay không.

## 9. Ví dụ đầu cuối: cảnh báo tỷ lệ lỗi checkout

Giả sử Prometheus theo dõi tỷ lệ lỗi checkout trên cửa sổ 5 phút. Rule yêu cầu tỷ lệ lỗi lớn hơn 5% liên tục trong 2 phút trước khi firing.

**Bước 1 — Điều kiện chuyển pending.** Lúc 10:00, tỷ lệ lỗi vượt 5%. Alert rule chuyển từ inactive sang pending. Chưa có alert firing gửi tới Alertmanager.

**Bước 2 — Điều kiện chuyển firing.** Tới 10:02, biểu thức vẫn vượt ngưỡng đủ thời gian `for`. Alert chuyển sang firing và được gửi tới Alertmanager.

**Bước 3 — Xử lý notification.** Alertmanager nhận alert, áp dụng route theo `severity=page`, group theo `service` và `environment`, rồi chờ `group_wait` 30 giây. Nếu không bị silence hoặc inhibition, notification được gửi tới receiver on-call.

**Bước 4 — Provider và người trực.** Webhook trả HTTP 2xx lúc 10:02:35, cho biết endpoint đã nhận request. Nền tảng on-call tạo incident và đẩy tới người trực. Người trực acknowledge lúc 10:03. Alert rule vẫn firing vì tỷ lệ lỗi chưa phục hồi.

**Bước 5 — Khắc phục và resolved.** Đội trực rollback phiên bản gây lỗi. Tới 10:08, biểu thức không còn đúng; sau khi xét `keep_firing_for` nếu có, alert chuyển resolved. Alertmanager nhận cập nhật và gửi resolved notification nếu receiver bật `send_resolved`.

**Bước 6 — Đóng incident.** Provider cập nhật incident theo tích hợp. Người trực xác nhận SLI đã phục hồi, không còn giao dịch tồn đọng và đóng incident lúc 10:10. Thời điểm alert resolved và thời điểm incident đóng được lưu riêng để tính thời gian khôi phục.

Nếu webhook bị lỗi ở bước 4, alert rule vẫn firing. Đường truyền thông báo cần có retry, metric lỗi gửi và kênh dự phòng theo chính sách. Nếu người trực acknowledge nhưng tỷ lệ lỗi vẫn cao, hệ thống không được tự coi alert đã resolved.

## 10. Thiết kế nội dung thông báo cho từng trạng thái

Thông báo firing cần cung cấp thông tin để bắt đầu hành động:

- Tên alert, service, environment, severity và phạm vi bị ảnh hưởng.
- Giá trị SLI hiện tại, ngưỡng, cửa sổ và thời điểm bắt đầu.
- Burn rate hoặc phần ngân sách lỗi đã tiêu thụ nếu cảnh báo theo SLO.
- Dashboard, truy vấn logs/traces và liên kết runbook.
- Đội sở hữu và hành động đầu tiên.

Thông báo cập nhật nên nêu điều gì đã thay đổi, chẳng hạn có thêm instance hoặc khu vực bị ảnh hưởng. Thông báo resolved cần nêu thời điểm điều kiện hết, giá trị SLI gần nhất và trạng thái dữ liệu. Không nên gửi resolved message nếu điều kiện hết chỉ vì telemetry mất mà chưa xác minh được dịch vụ khỏe.

Nội dung acknowledgment thuộc hệ thống on-call: cần biết ai nhận trách nhiệm, thời điểm nhận và escalation có được dừng hay không. Nội dung đóng incident nên lưu người xác nhận, thời điểm, nguyên nhân và hành động khắc phục để phục vụ hậu kiểm.

## 11. Kiểm thử riêng từng vòng đời

Không chỉ kiểm tra biểu thức PromQL. Cần thử từ lúc điều kiện đúng tới lúc incident được xử lý:

1. **Inactive → Pending:** tạo dữ liệu vừa vượt ngưỡng; xác nhận `for` chưa đủ thì alert chưa firing.
2. **Pending → Inactive:** làm điều kiện hết đúng trước khi `for` hoàn tất; xác nhận alert không phát firing notification.
3. **Pending → Firing:** giữ điều kiện đúng đủ thời gian; xác nhận alert được gửi tới Alertmanager.
4. **Firing và group:** tạo nhiều alert cùng service; xác nhận grouping, `group_wait` và `group_interval` đúng như cấu hình.
5. **Silence:** tạo silence có matcher và thời hạn; xác nhận alert vẫn firing nhưng notification bị chặn trong phạm vi khớp.
6. **Inhibition:** tạo alert nguồn và alert đích; xác nhận alert đích vẫn tồn tại nhưng notification bị inhibit đúng nhãn.
7. **Delivery failure:** làm receiver trả lỗi hoặc timeout trong môi trường thử; xác nhận metric/log lỗi gửi và cơ chế retry hoặc kênh dự phòng.
8. **Provider accepted nhưng chưa acknowledge:** xác nhận trạng thái nhận request không bị hiển thị nhầm là người trực đã nhận việc; escalation vẫn hoạt động.
9. **Acknowledgment:** acknowledge incident; xác nhận escalation theo chính sách dừng hoặc đổi trạng thái nhưng alert rule vẫn firing nếu điều kiện còn đúng.
10. **Resolved notification:** làm điều kiện hết đúng; xác nhận resolved alert được gửi và provider cập nhật đúng incident nếu `send_resolved` bật.
11. **Mất telemetry:** dừng scrape hoặc exporter; xác nhận trạng thái thiếu dữ liệu không tự đóng incident như một lần phục hồi thật.
12. **Incident close:** xác nhận đóng incident lưu người đóng, thời điểm và liên kết alert; alert mới cùng fingerprint có thể tạo incident mới theo chính sách.

Sau kiểm thử, đo riêng thời gian phát hiện, thời gian từ firing tới notification attempt, thời gian receiver chấp nhận, thời gian acknowledge và thời gian resolved/closed. Các khoảng này giúp phân biệt chậm ở phép đo, Alertmanager, nhà cung cấp hay phản ứng của đội trực.

## 12. Mẫu đặc tả vòng đời cảnh báo

Sử dụng mẫu sau khi thiết kế một alert mới hoặc tích hợp một receiver:

```text
Tên alert và service:
SLI/SLO và biểu thức điều kiện:
Ngưỡng, cửa sổ và thời gian for:
keep_firing_for (nếu dùng):
Điều kiện chuyển inactive / pending / firing / resolved:
Labels định danh và fingerprint:
Grouping keys và group_wait:
group_interval và repeat_interval:
Route và receiver:
Quy tắc silence và người sở hữu:
Quy tắc inhibition và nhãn equal:
Receiver có gửi resolved notification không:
Delivery success/failure được quan sát bằng cách nào:
Provider incident ID và trạng thái acknowledgment:
Escalation policy khi chưa acknowledge:
Điều kiện đóng incident:
Metric/log theo dõi notification pipeline:
Dashboard, runbook và kênh dự phòng:
Kịch bản kiểm thử đầu cuối:
Chủ sở hữu và ngày xem xét lại:
```

Trước khi đưa cảnh báo vào production, hãy xác nhận mỗi trạng thái có một ý nghĩa và chủ sở hữu rõ ràng: alert rule quyết định điều kiện đang đúng hay không; notification pipeline quyết định thông báo được nhóm, lọc, định tuyến và gửi ra sao; hệ thống on-call theo dõi việc tiếp nhận, acknowledge, escalation và đóng incident. Khi ba vòng đời được quan sát riêng và liên kết bằng định danh cùng mốc thời gian, đội vận hành có thể biết chính xác sự cố đang ở đâu và hành động tiếp theo thuộc về ai.
