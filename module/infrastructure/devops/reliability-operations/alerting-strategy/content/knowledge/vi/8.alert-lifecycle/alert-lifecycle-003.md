# Thiết kế chuyển trạng thái khi điều kiện xuất hiện và biến mất

Trong **DEVOPS_ALERTING_STRATEGY**, một cảnh báo vận hành có vòng đời bắt đầu khi điều kiện giám sát xuất hiện, tiếp tục trong thời gian sự cố cần được chú ý và kết thúc khi dịch vụ phục hồi hoặc điều kiện không còn đúng. Thiết kế vòng đời tốt giúp người trực biết lúc nào cần hành động, tránh page do dao động ngắn và nhận được thông báo rõ ràng khi sự cố đã kết thúc.

Một alert rule cần trả lời bốn câu hỏi: điều kiện nào làm cảnh báo bắt đầu, phải kéo dài bao lâu mới được xem là sự cố, điều kiện nào xác nhận phục hồi và hệ thống gửi thông báo ở những thời điểm chuyển trạng thái nào. Các câu trả lời này phải nhất quán với mức độ ảnh hưởng tới người dùng, SLO và khả năng hành động của đội trực.

## 1. Phân biệt trạng thái cảnh báo và thông báo

Trạng thái cảnh báo mô tả kết quả đánh giá điều kiện giám sát. Thông báo là hành động gửi thông tin tới người hoặc hệ thống nhận. Hai việc có liên quan nhưng không đồng nhất:

- Alert rule đánh giá biểu thức theo chu kỳ và xác định cảnh báo đang inactive, pending hay firing.
- Alert manager nhận các alert đang hoạt động, gom nhóm, khử trùng lặp, định tuyến và gửi thông báo.
- Khi alert hết hoạt động, alert manager có thể gửi thông báo resolved nếu receiver được cấu hình gửi thông báo kết thúc.

Một alert chuyển từ firing sang resolved không có nghĩa incident đã được đóng trong hệ thống quản lý sự cố. Đội trực có thể vẫn cần xác minh tác động, hoàn tất khôi phục hoặc cập nhật incident. Tương tự, việc gửi một notification không làm thay đổi trạng thái của alert rule.

## 2. Các trạng thái cơ bản của một alert rule

Trong mô hình phổ biến của Prometheus, một alert rule có ba trạng thái đánh giá chính:

| Trạng thái | Ý nghĩa | Điều kiện chuyển tiếp |
|---|---|---|
| Inactive | Biểu thức không trả về điều kiện cảnh báo đang đúng | Chuyển sang pending khi biểu thức bắt đầu đúng |
| Pending | Điều kiện đang đúng nhưng chưa đủ thời gian duy trì `for` | Chuyển sang firing nếu điều kiện tiếp tục đúng hết thời gian `for`; quay về inactive nếu điều kiện không còn đúng |
| Firing | Điều kiện đã đúng liên tục đủ thời gian quy định | Trở về inactive khi điều kiện hết đúng và thời gian `keep_firing_for` (nếu có) đã kết thúc |

**Resolved** thường là trạng thái kết thúc được truyền tới alert manager hoặc người nhận sau khi một alert từng firing không còn hoạt động. Trong giao diện hoặc hệ thống khác, trạng thái này có thể được hiển thị như một trạng thái riêng; cần hiểu cách nền tảng đang dùng thuật ngữ.

Ví dụ, một rule có `for: 5m`:

1. Lúc 10:00, tỷ lệ lỗi vượt ngưỡng. Alert chuyển từ inactive sang pending.
2. Nếu tỷ lệ lỗi giảm xuống dưới ngưỡng lúc 10:03, alert quay về inactive. Chưa có page vì điều kiện không kéo dài đủ 5 phút.
3. Nếu tỷ lệ lỗi tiếp tục vượt ngưỡng tới 10:05, alert chuyển sang firing và có thể được gửi tới đội trực.
4. Khi tỷ lệ lỗi phục hồi, alert kết thúc theo điều kiện resolve và `keep_firing_for` nếu được cấu hình.

Sơ đồ vòng đời:

```mermaid
stateDiagram-v2
    [*] --> Inactive
    Inactive --> Pending: Điều kiện bắt đầu đúng
    Pending --> Inactive: Điều kiện hết đúng trước for
    Pending --> Firing: Điều kiện đúng liên tục đủ for
    Firing --> Inactive: Điều kiện hết đúng và hết keep_firing_for
    Inactive --> Pending: Điều kiện xuất hiện lại
```

Sơ đồ mô tả vòng đời đánh giá ở mức khái quát. Hệ thống có thể giữ lịch sử chuyển trạng thái hoặc phát sự kiện resolved riêng khi alert từng firing.

## 3. Dùng `for` để lọc dao động ngắn

`for` là khoảng thời gian điều kiện phải liên tục đúng trước khi alert chuyển sang firing. Nó giúp loại bỏ các đỉnh ngắn do tải tăng đột ngột, scrape lệch thời điểm hoặc dao động tạm thời.

Ví dụ, nếu tỷ lệ lỗi vượt 5% trong 20 giây rồi phục hồi, `for: 3m` sẽ giữ alert ở pending và không page. Nếu tỷ lệ lỗi duy trì trên 5% đủ 3 phút, alert mới chuyển sang firing.

Chọn `for` theo đặc tính của tín hiệu:

- **Tín hiệu nhanh và nghiêm trọng:** lỗi toàn bộ luồng thanh toán, mất kết nối dịch vụ cốt lõi hoặc nguy cơ mất dữ liệu có thể cần `for` rất ngắn hoặc không trì hoãn.
- **Tín hiệu dễ dao động:** CPU, độ dài hàng đợi hoặc tỷ lệ lỗi có biến động tự nhiên có thể cần thời gian duy trì để xác nhận xu hướng.
- **Tín hiệu SLO:** cân nhắc cửa sổ đo, burn rate và thời gian ảnh hưởng. Cửa sổ truy vấn đã làm mượt dữ liệu thì không nên cộng thêm `for` quá dài khiến cảnh báo đến muộn.

`for` không phải thời gian chờ cố định kể từ lúc có metric bất kỳ. Điều kiện phải tiếp tục đúng qua các lần đánh giá rule. Nếu một lần đánh giá không còn thỏa điều kiện, bộ đếm pending có thể bị đặt lại. Vì vậy, cần tính cả scrape interval, rule evaluation interval và độ trễ dữ liệu khi ước lượng thời gian page thực tế.

## 4. Dùng `keep_firing_for` để tránh resolve quá sớm

`keep_firing_for` giữ alert ở trạng thái firing thêm một khoảng sau khi biểu thức không còn đúng. Nó hữu ích khi tín hiệu phục hồi chập chờn hoặc metric có thể dao động sát ngưỡng, khiến alert liên tục firing rồi resolved.

Ví dụ:

- Điều kiện lỗi vượt ngưỡng và kéo dài đủ `for: 3m`, alert bắt đầu firing.
- Tỷ lệ lỗi giảm nhẹ dưới ngưỡng trong 20 giây rồi tăng lại.
- Nếu `keep_firing_for: 2m`, alert tiếp tục firing trong khoảng duy trì đó; một lần phục hồi rất ngắn không lập tức tạo chu kỳ resolve rồi page lại.
- Nếu điều kiện tiếp tục bình thường hết thời gian duy trì, alert mới kết thúc.

`for` và `keep_firing_for` giải quyết hai thời điểm khác nhau:

| Tham số | Tác động | Câu hỏi trả lời |
|---|---|---|
| `for` | Trì hoãn chuyển sang firing | Điều kiện xấu phải kéo dài bao lâu trước khi đánh thức người trực? |
| `keep_firing_for` | Trì hoãn kết thúc firing sau khi điều kiện hết đúng | Điều kiện tốt phải ổn định bao lâu trước khi thông báo phục hồi? |

Không đặt `keep_firing_for` quá dài chỉ để giảm số notification. Nếu dịch vụ đã phục hồi rõ ràng, việc giữ alert firing quá lâu làm người trực hiểu sai trạng thái hiện tại. Chọn thời gian đủ để chống dao động và phù hợp với thời gian ổn định cần thiết của dịch vụ. Tham số này cần phiên bản Prometheus hỗ trợ; xác nhận phiên bản triển khai trước khi sử dụng.

## 5. Phân biệt thời gian duy trì với hysteresis

`for` lọc điều kiện đúng liên tục trong một khoảng thời gian. `keep_firing_for` trì hoãn resolve. Cả hai không hoàn toàn thay thế **hysteresis**.

Hysteresis dùng ngưỡng kích hoạt và ngưỡng phục hồi khác nhau để tránh trạng thái bật/tắt liên tục khi metric dao động quanh một ngưỡng. Ví dụ:

- Kích hoạt khi CPU vượt 85%.
- Chỉ coi là phục hồi khi CPU giảm xuống dưới 70%.
- Trong vùng 70–85%, giữ trạng thái trước đó.

Nếu dùng cùng một ngưỡng 85% cho cả kích hoạt và phục hồi, CPU dao động 84–86% có thể làm cảnh báo liên tục chuyển trạng thái. Khoảng trễ giữa hai ngưỡng tạo vùng ổn định.

Với hệ thống đánh giá biểu thức không lưu trạng thái trước đó, hysteresis cần được triển khai bằng logic có trạng thái ở tầng metric/ứng dụng hoặc cơ chế alerting hỗ trợ rõ ràng. Không nên giả định rằng hai alert rule độc lập với hai ngưỡng sẽ tự tạo thành một state machine an toàn. Hãy xác định rõ ai giữ trạng thái, cách reset và cách xử lý khi tiến trình khởi động lại.

## 6. Ví dụ rule với vòng đời hoàn chỉnh

Ví dụ sau dùng Prometheus alerting rule để phát hiện tỷ lệ lỗi 5xx của dịch vụ checkout trong production:

```yaml
groups:
- name: checkout-alert-lifecycle
  interval: 30s
  rules:
  - alert: CheckoutHighErrorRate
    expr: |
      (
        sum(rate(http_requests_total{
          service="checkout",
          environment="production",
          status=~"5.."
        }[5m]))
        /
        sum(rate(http_requests_total{
          service="checkout",
          environment="production"
        }[5m]))
      ) > 0.05
    for: 3m
    keep_firing_for: 2m
    labels:
      severity: page
      service: checkout
      team: commerce
    annotations:
      summary: "Tỷ lệ lỗi checkout vượt 5%"
      description: "Điều kiện đã duy trì đủ lâu để cần đội trực kiểm tra."
      runbook_url: "https://runbooks.example.invalid/checkout"
```

Rule minh họa sử dụng cửa sổ tỷ lệ lỗi 5 phút, yêu cầu điều kiện đúng liên tục 3 phút trước khi firing và giữ firing thêm 2 phút sau khi biểu thức phục hồi. Các giá trị phải được điều chỉnh theo lưu lượng, SLO, thời gian phản ứng và phiên bản Prometheus của hệ thống. Cần bổ sung điều kiện mẫu request tối thiểu và cảnh báo no-data riêng để tỷ lệ không bị đánh giá sai khi mẫu số bằng 0 hoặc metric biến mất.

Nếu sự cố cần page ngay khi toàn bộ request thất bại, hãy tạo điều kiện riêng có độ nhạy phù hợp thay vì dùng chung `for: 3m` cho mọi tình huống. Mức độ nghiêm trọng và thời gian trì hoãn phải phản ánh tác động thực tế.

## 7. Xử lý no-data và lỗi truy vấn như một nhánh riêng

Không có dữ liệu không đồng nghĩa với điều kiện đã phục hồi. Một query trả về vector rỗng có thể khiến alert không còn được đánh giá là firing, dù dịch vụ thực tế đang lỗi hoặc pipeline metric đã ngừng hoạt động.

Phân biệt ít nhất ba tình huống:

1. **Condition false:** dữ liệu vẫn có, truy vấn hợp lệ và giá trị cho thấy dịch vụ đã trở lại bình thường.
2. **No data:** không có mẫu hoặc series cần thiết để kết luận. Có thể do dịch vụ không có traffic, target biến mất hoặc instrumentation ngừng gửi.
3. **Query/evaluation error:** hệ thống không thể đánh giá biểu thức do lỗi truy vấn, timeout hoặc lỗi datasource.

Với Prometheus, có thể tạo alert riêng khi không còn scrape series trong một khoảng:

```yaml
- alert: CheckoutMetricsMissing
  expr: absent_over_time(up{job="checkout", environment="production"}[5m])
  for: 1m
  labels:
    severity: warning
    service: checkout
    team: platform
  annotations:
    summary: "Không nhận được metric scrape của checkout"
    description: "Kiểm tra target, exporter, scrape config và đường truyền telemetry."
```

Ví dụ này phát hiện series `up` không xuất hiện trong cửa sổ 5 phút. Nếu target vẫn tồn tại nhưng `up == 0`, cần một rule riêng cho scrape failure. Trong thực tế, bộ lọc label và cách phát hiện mất target phải khớp với topology giám sát; `absent_over_time` không tự biết một target kỳ vọng nếu không có cách biểu diễn kỳ vọng đó.

Khi query error hoặc no-data, không gửi thông báo “dịch vụ đã phục hồi”. Hãy định tuyến tới đội sở hữu telemetry hoặc nền tảng quan sát, đính kèm tên query/datasource và thời điểm dữ liệu cuối cùng. Nếu mất dữ liệu khiến không thể xác minh dịch vụ cốt lõi, cần có quy trình xác minh độc lập.

## 8. Điều khiển notification theo các chuyển trạng thái

Khi alert chuyển sang firing, alert manager tiếp nhận và quyết định gửi notification theo route. Khi alert chuyển sang resolved, nó có thể gửi thông báo kết thúc nếu receiver bật `send_resolved`. Ví dụ cấu hình receiver:

```yaml
receivers:
- name: checkout-oncall
  webhook_configs:
  - url: "https://notify.example.invalid/checkout"
    send_resolved: true
```

Đường dẫn URL chỉ là giá trị minh họa; hệ thống thực tế cần dùng endpoint được quản lý an toàn. Không đưa token hoặc thông tin xác thực vào annotation hay file rule công khai.

Các tham số notification phổ biến cần được hiểu đúng:

- `group_by`: nhóm các alert cùng service, cluster hoặc incident để tránh gửi một thông báo cho từng instance.
- `group_wait`: thời gian chờ gom các alert mới trước notification đầu tiên, giúp các cảnh báo liên quan xuất hiện cùng nhau.
- `group_interval`: khoảng chờ trước khi gửi cập nhật tiếp theo cho một nhóm đã tồn tại.
- `repeat_interval`: khoảng thời gian gửi nhắc lại khi alert vẫn firing.
- `send_resolved`: có gửi notification khi alert kết thúc hay không.

Các khoảng chờ này điều khiển notification, không thay thế `for` hoặc `keep_firing_for` của alert rule. `for` quyết định lúc alert bắt đầu firing; `group_wait` quyết định lúc nhóm alert được thông báo. Nếu cộng các thời gian này mà không tính toán, người trực có thể nhận page muộn hơn mục tiêu phản ứng.

Nên giữ label định danh ổn định trong suốt vòng đời alert. Nếu label thay đổi theo mỗi lần đánh giá, hệ thống có thể coi đó là alert mới, tạo nhiều notification và khó ghép sự cố. Đưa thông tin biến động như giá trị metric hoặc timestamp vào annotation thay vì label định danh nếu không cần dùng để routing hoặc grouping.

## 9. Giảm flapping và tránh thông báo gây nhiễu

Flapping xảy ra khi alert liên tục chuyển giữa firing và resolved trong thời gian ngắn. Nó khiến người trực nhận nhiều thông báo, khó biết trạng thái hiện tại và có thể bỏ lỡ sự cố nghiêm trọng.

Các cách xử lý phù hợp gồm:

- Điều chỉnh ngưỡng dựa trên phân bố bình thường của metric, không chọn một con số tùy ý.
- Dùng `for` để lọc đỉnh ngắn và `keep_firing_for` để tránh resolve quá sớm.
- Dùng hysteresis khi cần ngưỡng kích hoạt và phục hồi khác nhau.
- Chọn cửa sổ đo phù hợp, tránh cửa sổ quá ngắn với metric nhiễu.
- Dùng grouping và deduplication để gom alert cùng sự cố.
- Chọn `repeat_interval` phù hợp để nhắc lại nhưng không spam.
- Theo dõi tỷ lệ alert flapping, số lần resolve/re-fire và số notification không dẫn tới hành động.

Không giải quyết flapping bằng cách tăng mọi thời gian chờ lên mức rất dài. Điều đó có thể che giấu phục hồi hoặc làm chậm page thật. Hãy xác định nguồn dao động: tín hiệu, ngưỡng, độ trễ telemetry, label thay đổi hay chính sách notification.

## 10. Kiểm thử vòng đời trước khi đưa vào production

Mỗi alert rule cần được kiểm tra qua các tình huống chuyển trạng thái, không chỉ kiểm tra biểu thức có trả về true hay không.

| Kịch bản | Kết quả mong đợi |
|---|---|
| Điều kiện không bao giờ vượt ngưỡng | Alert ở inactive, không có notification |
| Điều kiện đúng ngắn hơn `for` | Alert pending rồi quay về inactive, không page |
| Điều kiện đúng liên tục lâu hơn `for` | Alert chuyển firing và gửi notification theo route |
| Điều kiện phục hồi ổn định | Alert kết thúc sau `keep_firing_for` và gửi resolved nếu được cấu hình |
| Điều kiện chập chờn quanh ngưỡng | Không tạo chuỗi firing/resolved quá dày; hysteresis hoặc thời gian duy trì hoạt động đúng |
| Metric biến mất | Alert no-data/telemetry missing được kích hoạt; không giả định dịch vụ đã khỏe |
| Query hoặc datasource lỗi | Có tín hiệu lỗi đánh giá và route tới chủ sở hữu telemetry |
| Nhiều instance cùng gặp sự cố | Notification được grouping hợp lý, vẫn giữ đủ thông tin phạm vi ảnh hưởng |
| Alert vẫn firing lâu | Nhắc lại theo `repeat_interval` và escalation theo chính sách trực |

Có thể kiểm thử bằng dữ liệu giả lập, rule unit test hoặc môi trường staging. Với Prometheus, `promtool test rules` cho phép xác minh trạng thái alert theo chuỗi mẫu thời gian; cần kiểm tra cả thời điểm bắt đầu pending, firing và resolve. Sau đó kiểm thử đường truyền notification tới kênh nhận, bao gồm xác nhận, escalation và resolved message.

Checklist trước khi bật rule:

- [ ] Có định nghĩa rõ điều kiện bắt đầu và điều kiện phục hồi.
- [ ] `for` phù hợp với độ nhiễu và mục tiêu thời gian phản ứng.
- [ ] `keep_firing_for` không giữ cảnh báo firing lâu hơn mức cần thiết.
- [ ] Có hysteresis khi metric dao động sát ngưỡng.
- [ ] No-data và query error được phân biệt với condition false.
- [ ] Alert có owner, severity, dashboard và runbook.
- [ ] Grouping, repeat và resolved notification đã được kiểm thử.
- [ ] Đã xác minh thời gian từ lúc sự cố xuất hiện tới lúc người trực nhận page.
- [ ] Có cách đo flapping và rà soát cảnh báo không tạo hành động.

## 11. Theo dõi và cải tiến vòng đời sau triển khai

Sau khi rule chạy production, theo dõi các chỉ số vận hành của chính hệ thống cảnh báo:

- **Thời gian phát hiện:** từ lúc điều kiện thực tế xuất hiện tới lúc alert chuyển firing.
- **Thời gian thông báo:** từ lúc firing tới lúc notification được gửi và nhận.
- **Thời gian phục hồi được ghi nhận:** từ lúc dịch vụ thực tế phục hồi tới lúc alert resolve.
- **Tỷ lệ flapping:** số lần một alert re-fire trong khoảng ngắn sau khi resolve.
- **Tỷ lệ notification không cần hành động:** cảnh báo được gửi nhưng không yêu cầu xử lý hoặc không giúp ích cho người nhận.
- **Tỷ lệ no-data:** mức độ thường xuyên pipeline không cung cấp đủ dữ liệu để đánh giá.

Nếu alert thường firing quá muộn, xem lại `for`, cửa sổ truy vấn và chu kỳ đánh giá. Nếu alert resolve quá muộn, xem lại `keep_firing_for` và độ ổn định của tín hiệu. Nếu notification đến muộn dù alert đã firing đúng lúc, kiểm tra `group_wait`, route, receiver và kênh giao nhận. Nếu không có dữ liệu, điều tra pipeline riêng thay vì nới ngưỡng của alert dịch vụ.

Vòng đời cảnh báo được thiết kế tốt giúp đội vận hành nhìn thấy một chuỗi trạng thái có ý nghĩa: điều kiện xuất hiện, được xác nhận đủ lâu, cần hành động, rồi phục hồi có căn cứ. Khi mỗi chuyển trạng thái có quy tắc và thông báo rõ ràng, hệ thống cảnh báo sẽ đáng tin cậy hơn và người trực có thể tập trung vào sự cố thực sự ảnh hưởng tới người dùng.
