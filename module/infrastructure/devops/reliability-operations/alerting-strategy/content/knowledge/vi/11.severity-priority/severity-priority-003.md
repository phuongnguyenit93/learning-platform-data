# Xác định cảnh báo phải gọi trực và cảnh báo tạo công việc

Không phải mọi bất thường đều cần đánh thức người trực. Một cảnh báo nên gọi trực (page) khi tác động đang diễn ra hoặc sắp trở nên nghiêm trọng, cần người có trách nhiệm can thiệp ngay và việc chờ tới giờ làm việc tiếp theo sẽ làm tăng thiệt hại. Cảnh báo nên tạo công việc (ticket) khi vấn đề cần được điều tra hoặc khắc phục nhưng có thể chờ theo thời hạn đã thống nhất mà không gây rủi ro đáng kể trong thời gian chờ.

Trong DEVOPS_ALERTING_STRATEGY, quyết định page hay ticket phải dựa trên sức khỏe dịch vụ, SLO, mức độ ảnh hưởng tới người dùng và hành động mà đội vận hành có thể thực hiện. Severity cho biết hậu quả nghiêm trọng đến đâu; urgency cho biết cần phản ứng nhanh tới mức nào; priority quyết định thứ tự xử lý trong công việc. Tách rõ ba khái niệm này giúp giảm page không cần thiết mà vẫn phát hiện kịp thời các sự cố cần can thiệp ngay.

## 1. Page và ticket phục vụ hai loại phản ứng

**Page** là thông báo gián đoạn công việc, thường được gửi tới người trực qua paging, push, điện thoại hoặc kênh có cơ chế chuyển cấp. Page yêu cầu người nhận chú ý ngay, acknowledge và bắt đầu đánh giá hoặc giảm thiểu tác động. Nó phù hợp khi sự cố không thể chờ.

**Ticket** là một công việc được ghi nhận trong hệ thống quản lý công việc. Ticket có chủ sở hữu, mô tả, mức ưu tiên, thời hạn hoặc mục tiêu xử lý, bằng chứng và tiêu chí hoàn tất. Ticket phù hợp với việc cần xử lý có kế hoạch, điều tra xu hướng hoặc sửa rủi ro trước khi nó trở thành sự cố.

| Tiêu chí | Page người trực | Ticket/công việc |
|---|---|---|
| Thời điểm phản ứng | Ngay trong ca trực hiện tại | Theo lịch làm việc hoặc hạn xử lý đã định |
| Tác động | Đang ảnh hưởng đáng kể hoặc sắp gây hậu quả lớn | Giới hạn, có workaround hoặc chưa gây tác động tức thời |
| Nếu chờ | Thiệt hại, phạm vi hoặc ngân sách lỗi có thể tăng nhanh | Rủi ro có thể kiểm soát trong thời gian chờ |
| Hành động mong đợi | Xác nhận, giảm thiểu, chuyển cấp hoặc điều phối sự cố | Điều tra, sửa cấu hình, lập kế hoạch hoặc loại bỏ rủi ro |
| Người nhận | Người trực và đội sở hữu có khả năng phản ứng | Nhóm backlog/engineering/operations có chủ sở hữu |
| Theo dõi | Acknowledge, escalation, trạng thái incident | Assignment, due date, tiến độ và tiêu chí đóng |

Page và ticket không phải hai mức severity cố định. Một sự cố High có thể cần ticket nếu đã có workaround ổn định và không cần hành động ngoài giờ; một sự kiện chỉ ảnh hưởng một giao dịch nhưng không thể đảo ngược có thể cần page ngay. Hãy quyết định dựa trên hậu quả và thời gian có thể trì hoãn.

## 2. Bắt đầu từ tác động và hành động cần thiết

Trước khi chọn kênh, mô tả tình huống bằng ngôn ngữ người dùng và nghiệp vụ:

- Hành trình nào bị ảnh hưởng: đăng nhập, thanh toán, tìm kiếm, đồng bộ hay xử lý batch?
- Ai bị ảnh hưởng và phạm vi bao nhiêu: toàn dịch vụ, một khu vực, một cohort hay một phụ thuộc?
- SLI/SLO nào đang suy giảm? Tỷ lệ lỗi, độ trễ, tính đúng đắn hoặc freshness đã vượt mục tiêu bao lâu?
- Tình trạng có đang tiếp diễn, đang lan rộng hay đã ổn định nhờ workaround?
- Điều gì sẽ xảy ra nếu không ai hành động trong 15 phút, một giờ hoặc tới ngày làm việc tiếp theo?
- Có hành động an toàn, rõ ràng mà người trực có thể thực hiện ngay không?

Một page tốt phải gắn với một hành động cần người can thiệp. Nếu người nhận không biết phải xác minh hoặc làm gì, có thể cảnh báo đang quá thấp về ngữ cảnh, sai ngưỡng hoặc không nên là page.

Ví dụ, “CPU của một node đạt 90%” chưa đủ để quyết định page. Nếu node vẫn còn headroom, request thành công và autoscaling hoạt động, đây có thể là tín hiệu theo dõi hoặc ticket capacity. Nếu CPU bão hòa làm p95 tăng, tỷ lệ lỗi vượt SLO và người dùng không hoàn tất thanh toán, cần page đội sở hữu dịch vụ.

## 3. Phân biệt severity, urgency và priority

Ba khái niệm cần được định nghĩa độc lập:

- **Severity (mức độ nghiêm trọng):** hậu quả lên người dùng, dữ liệu, doanh thu, an toàn hoặc cam kết dịch vụ lớn tới đâu.
- **Urgency (mức khẩn cấp):** hậu quả sẽ tăng nhanh tới mức nào nếu chưa có hành động.
- **Priority (ưu tiên):** công việc đứng ở vị trí nào so với những việc khác, dựa trên severity, urgency, nghĩa vụ và nguồn lực.

Ví dụ:

| Tình huống | Severity | Urgency | Kênh có thể phù hợp |
|---|---|---|---|
| Thanh toán ngừng trên toàn khu vực, không có workaround | Cao | Ngay lập tức | Page |
| Chứng chỉ sẽ hết hạn sau 20 ngày, đã có lịch thay thế | Trung bình | Có thời hạn nhưng chưa tức thời | Ticket có due date |
| Một giao dịch quan trọng bị ghi nhận sai và không thể tự sửa | Cao | Ngay lập tức | Page tới đội sở hữu nghiệp vụ |
| Dung lượng đĩa tăng đều, còn nhiều headroom và dự báo chạm ngưỡng sau 2 tuần | Trung bình | Có thể lên kế hoạch | Ticket capacity |
| Tỷ lệ lỗi tăng nhẹ, chưa ảnh hưởng SLO và đã tự ổn định | Thấp/trung bình | Thấp | Ticket hoặc theo dõi |
| Pipeline telemetry ngừng thu thập ở hệ thống thiết yếu, không còn tín hiệu thay thế | Có thể chưa xác định tác động người dùng | Cao do mất khả năng phát hiện | Page đội sở hữu monitoring nếu rủi ro mù giám sát tức thời |

Không ánh xạ cứng `severity=critical` thành page và `severity=warning` thành ticket nếu không xét urgency. Một vấn đề nghiêm trọng nhưng đã được kiểm soát có thể chuyển sang ticket hậu kiểm sau khi incident ổn định; một rủi ro chưa gây lỗi nhưng có deadline gần có thể cần ticket ưu tiên cao.

## 4. Quy tắc quyết định page hay ticket

Có thể áp dụng trình tự quyết định sau cho từng alert:

1. **Có tác động người dùng hoặc rủi ro lớn đã được xác nhận không?** Nếu có, xác định phạm vi và mức hậu quả. Nếu chưa, xem đây là tín hiệu sức khỏe hoặc rủi ro cần xác minh.
2. **Tình trạng có cần hành động trước ca làm việc tiếp theo không?** Xem tốc độ suy giảm, tốc độ tiêu thụ ngân sách lỗi, deadline và khả năng lan rộng.
3. **Nếu chờ, có vượt ngưỡng thiệt hại hoặc cam kết không?** Nếu có, page. Nếu không, tạo ticket với thời hạn cụ thể.
4. **Có người trực và runbook có hành động khả thi không?** Nếu page nhưng không có người sở hữu hoặc không có bước xử lý, cần sửa routing/ownership trước khi bật.
5. **Có cảnh báo khác đã đại diện cho cùng sự cố không?** Grouping hoặc inhibition có thể giảm page trùng, nhưng phải giữ cảnh báo độc lập.

```mermaid
flowchart TD
    A[Alert condition được xác nhận] --> B{Có tác động đáng kể hoặc rủi ro lớn?}
    B -- Không --> C{Cần xử lý trước hạn gần?}
    C -- Không --> D[Ticket backlog / theo dõi]
    C -- Có --> E[Ticket ưu tiên với due date]
    B -- Có --> F{Chờ tới giờ làm việc có làm tăng thiệt hại?}
    F -- Không --> G[Ticket ưu tiên hoặc xử lý trong ca]
    F -- Có --> H{Có người sở hữu và hành động tức thời?}
    H -- Có --> I[Page người trực]
    H -- Không --> J[Sửa ownership / runbook / routing]
    I --> K[Acknowledge và giảm thiểu]
    K --> L[Ổn định sự cố, tạo follow-up ticket nếu cần]
```

Đây là khung ra quyết định, không phải công thức tự động tuyệt đối. Với giao dịch quan trọng hoặc nghĩa vụ pháp lý, chính sách riêng có thể yêu cầu page ngay cả khi số lượng sự kiện nhỏ.

## 5. Dùng SLO và burn rate để xác định mức khẩn cấp

SLO cung cấp một cách định lượng để biết dịch vụ đang tiêu thụ ngân sách lỗi nhanh đến đâu. Burn rate được tính bằng tỷ lệ sự kiện xấu quan sát được chia cho tỷ lệ lỗi cho phép theo SLO:

\[
\text{Burn rate} = \frac{\text{Observed error ratio}}{1 - \text{SLO}}
\]

Với SLO 99,9%, tỷ lệ lỗi cho phép là 0,1%. Nếu tỷ lệ lỗi trong cửa sổ là 1,44%, burn rate bằng 14,4x. Nếu tốc độ này kéo dài, ngân sách lỗi bị tiêu thụ nhanh và có thể cần page.

Thiết kế multi-window giúp xác nhận sự cố đang diễn ra:

- Cửa sổ dài cho biết ngân sách đã bị tiêu thụ đáng kể.
- Cửa sổ ngắn xác nhận tỷ lệ lỗi vẫn cao tại thời điểm gần nhất.
- Cả hai cùng vượt ngưỡng có thể kích hoạt page nhanh.
- Burn rate thấp hơn nhưng kéo dài có thể tạo ticket để điều tra và giảm rủi ro.

Ví dụ tham khảo cho SLO 30 ngày:

| Mức tín hiệu | Burn rate và cửa sổ minh họa | Hành động gợi ý |
|---|---|---|
| Rất nhanh | 14,4x trên cả 1 giờ và 5 phút | Page nếu tác động và điều kiện SLI hợp lệ |
| Nhanh nhưng kéo dài | 6x trên cả 6 giờ và 30 phút | Page theo chính sách dịch vụ hoặc ticket khẩn nếu đã có workaround |
| Suy giảm đáng kể | 3x trên cả 1 ngày và 2 giờ | Ticket ưu tiên, xử lý theo hạn nội bộ |
| Tiêu thụ chậm | 1x trên cả 3 ngày và 6 giờ | Ticket theo dõi xu hướng hoặc kế hoạch cải thiện |

Các con số chỉ là điểm bắt đầu. Phải tính lại theo kỳ SLO, mức quan trọng của hành trình, lưu lượng, thời gian phản ứng và khả năng khắc phục. Burn rate không thay thế đánh giá tác động: một giao dịch duy nhất có hậu quả lớn có thể cần page dù tỷ lệ tổng chưa vượt ngưỡng.

## 6. Ma trận page/ticket theo ví dụ vận hành

| Tín hiệu | Điều kiện thực tế | Quyết định | Lý do |
|---|---|---|---|
| Tỷ lệ lỗi thanh toán tăng nhanh | Burn rate cao trên nhiều cửa sổ, người dùng không hoàn tất giao dịch | Page | Tác động đang diễn ra và cần giảm thiểu ngay |
| p95 latency tăng nhẹ | SLO vẫn đạt, không có lỗi, xu hướng kéo dài nhưng còn headroom | Ticket | Cần điều tra capacity/performance nhưng chưa cần đánh thức người trực |
| Hàng đợi tăng nhanh | Tuổi job cũ nhất tiến gần deadline nghiệp vụ, worker không theo kịp | Page hoặc ticket khẩn tùy thời gian còn lại | Nếu deadline sắp bị lỡ thì cần hành động ngay |
| Hàng đợi tăng chậm | Có đủ headroom và dự báo xử lý xong trước deadline | Ticket | Có thể lập kế hoạch tăng worker hoặc tối ưu consumer |
| Một instance restart | Replica khác vẫn phục vụ, tự phục hồi và không ảnh hưởng SLI | Ticket hoặc chỉ theo dõi | Chưa có tác động yêu cầu phản ứng ngoài giờ |
| Toàn bộ region mất kết nối | Người dùng không truy cập được, không có failover | Page | Tác động lớn, cần điều phối sự cố |
| Chứng chỉ sắp hết hạn | Còn 30 ngày, owner đã biết, quy trình gia hạn rõ | Ticket có due date | Rủi ro có thời hạn nhưng chưa cần phản ứng tức thời |
| Chứng chỉ đã hết hạn | API thiết yếu bị lỗi xác thực | Page | Tác động đang xảy ra |
| Telemetry mất ở một dashboard phụ | Có nguồn đo thay thế, SLI vẫn quan sát được | Ticket | Có thể khôi phục trong giờ làm việc |
| Telemetry mất ở hệ thống thiết yếu | Không còn khả năng phát hiện sự cố và không có probe thay thế | Page đội monitoring | Rủi ro mù giám sát có thể che một sự cố nghiêm trọng |

## 7. Điều kiện để một page có chất lượng

Trước khi cấu hình alert route tới paging, kiểm tra các điều kiện sau:

- **Có tác động hoặc rủi ro tức thời:** alert không chỉ phản ánh một metric kỹ thuật bất thường chưa có liên hệ với người dùng.
- **Có bằng chứng đủ tin cậy:** SLI, synthetic probe, trạng thái nghiệp vụ hoặc tín hiệu độc lập xác nhận tình trạng.
- **Có hành động ngay:** người nhận có thể xác minh, rollback, failover, giới hạn tác động hoặc gọi đúng đội phụ thuộc.
- **Có owner rõ ràng:** một đội chịu trách nhiệm chính, có lịch trực và đường chuyển cấp.
- **Có runbook:** bước xác nhận, dashboard, truy vấn, biện pháp giảm thiểu và điều kiện phục hồi.
- **Có tiêu chí đóng:** biết khi nào alert resolved và khi nào incident có thể đóng.
- **Có kiểm soát trùng lặp:** grouping, deduplication và inhibition đã được thiết kế để page không bị nhân lên theo từng instance.

Nếu thiếu owner hoặc không có người trực, page có thể chỉ tạo ra tiếng ồn. Hãy sửa ownership và routing trước khi bật. Với sự cố lớn, page có thể được gửi tới đội điều phối incident và đội kỹ thuật cùng lúc theo chính sách, nhưng phải phân vai rõ ai điều phối và ai xử lý kỹ thuật.

## 8. Điều kiện để một cảnh báo tạo ticket

Ticket cần chứa đủ thông tin để người nhận có thể xử lý mà không phải tái tạo toàn bộ quá trình phát hiện:

- Mô tả vấn đề và lý do cần xử lý.
- Dịch vụ, môi trường, cohort hoặc phụ thuộc liên quan.
- SLI/metric, giá trị hiện tại, ngưỡng và cửa sổ quan sát.
- Bằng chứng: dashboard, log, trace, event hoặc liên kết incident.
- Tác động hiện tại và rủi ro nếu không xử lý trước hạn.
- Owner, priority, due date hoặc SLA nội bộ.
- Hành động đề xuất và tiêu chí hoàn tất.

Không tạo ticket mới mỗi lần một alert evaluation vẫn đúng. Cần deduplicate theo fingerprint, service, alert type hoặc incident reference; cập nhật ticket đang mở khi có dữ liệu mới. Khi alert resolved, ticket có thể vẫn cần được giữ để xử lý nguyên nhân gốc hoặc công việc phòng ngừa. Alert resolved không tự động đồng nghĩa ticket hoàn tất.

### Phân biệt ticket khắc phục và ticket hậu kiểm

Sau một page, đội trực có thể ổn định dịch vụ trước rồi tạo follow-up ticket để xử lý nguyên nhân gốc, cải thiện telemetry, bổ sung test hoặc sửa runbook. Ticket hậu kiểm cần liên kết incident gốc, ghi rõ hành động còn lại, owner và hạn hoàn tất. Không đóng ticket chỉ vì alert đã hết firing.

## 9. Đặt priority và thời hạn xử lý cho ticket

Ticket cũng cần phân cấp để công việc có thể được sắp xếp. Một ma trận tham khảo:

| Priority | Ví dụ | Kỳ vọng xử lý |
|---|---|---|
| P1 | Rủi ro cao có deadline gần, workaround sắp hết hiệu lực hoặc có thể gây sự cố nghiêm trọng | Chủ động phân công ngay trong giờ vận hành; cân nhắc page nếu không thể chờ |
| P2 | Suy giảm có tác động giới hạn, cần khắc phục sớm nhưng có workaround | Lên lịch trong chu kỳ gần nhất theo chính sách nhóm |
| P3 | Nợ kỹ thuật hoặc xu hướng cần cải thiện, chưa có tác động hiện tại | Đưa vào backlog và xem xét theo kế hoạch |
| P4 | Tối ưu hoặc cải tiến tùy chọn | Thực hiện khi có năng lực phù hợp |

Không gắn thời hạn cụ thể nếu tổ chức chưa thống nhất SLA xử lý. Ticket phải có due date hoặc mốc xem xét có ý nghĩa; ticket không có owner và không có hạn sẽ dễ trở thành nơi lưu cảnh báo vô thời hạn.

## 10. Routing, grouping và inhibition

Routing nên phân loại theo các nhãn ổn định như `severity`, `service`, `environment`, `team` hoặc `region`. Ví dụ, `severity=page` chuyển tới receiver on-call, còn `severity=ticket` chuyển tới integration tạo công việc. Cần bảo đảm mọi alert có route cuối cùng; route mặc định không nên vô tình gửi tất cả cảnh báo tới paging.

Grouping gom nhiều alert của cùng một sự cố thành một notification. Chọn các nhãn có ý nghĩa hành động như `alertname`, `service`, `environment` và `region`. Tránh group quá rộng làm hai sự cố độc lập bị trộn lẫn hoặc quá hẹp khiến mỗi instance tạo một page.

Inhibition có thể chặn cảnh báo phụ khi một cảnh báo cấp cao hơn đang hoạt động, ví dụ alert mất kết nối từng pod bị inhibit khi cả region đã mất kết nối. Inhibition chỉ giảm notification trùng; nó không thay đổi điều kiện alert. Không dùng inhibition để che một cảnh báo có tác động độc lập hoặc nghĩa vụ xử lý riêng.

Khi page đã được tạo cho một incident, cảnh báo lặp liên quan có thể cập nhật incident hiện tại thay vì tạo page mới. Cần giữ thông tin phạm vi mới hoặc severity tăng để người trực không bỏ lỡ diễn biến quan trọng.

## 11. Escalation và trách nhiệm nhận page

Một page chỉ có tác dụng khi có người nhận và quy trình chuyển cấp. Chính sách on-call cần xác định:

1. Người trực chính nhận page đầu tiên.
2. Thời gian acknowledge mục tiêu theo chính sách đã phê duyệt.
3. Người trực dự phòng hoặc trưởng nhóm nhận escalation nếu không có acknowledge.
4. Đội phụ thuộc hoặc incident commander được gọi khi phạm vi vượt quyền xử lý của đội đầu tiên.
5. Cách xử lý khi provider gửi page thất bại hoặc lịch trực không có người nhận.

Phải phân biệt `delivered`, `acknowledged` và `resolved`. Provider nhận webhook thành công không có nghĩa người trực đã acknowledge. Acknowledge cũng không làm điều kiện SLI tự phục hồi. Nếu chưa acknowledge, escalation phải tiếp tục theo chính sách; nếu alert đã resolved trước khi có người nhận, hệ thống vẫn cần lưu lịch sử và quyết định có cần thông báo resolved hay không.

## 12. Ví dụ cấu hình Prometheus và Alertmanager

Prometheus alert rule có thể gắn nhãn để định tuyến:

```yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutErrorBudgetBurnFast
        expr: |
          (checkout:error_ratio:rate5m / 0.001 > 14.4)
          and
          (checkout:error_ratio:rate1h / 0.001 > 14.4)
        labels:
          severity: page
          service: checkout
          team: checkout-oncall
        annotations:
          summary: "Checkout đang tiêu thụ nhanh ngân sách lỗi"
          description: "Tỷ lệ lỗi vượt ngưỡng trên cửa sổ ngắn và dài."
          runbook_url: "https://runbooks.example/checkout-slo"

      - alert: CheckoutLatencyTrend
        expr: checkout:p95_latency_seconds:rate30m > 0.5
        for: 15m
        labels:
          severity: ticket
          service: checkout
          team: checkout-platform
        annotations:
          summary: "p95 latency checkout tăng kéo dài"
          description: "SLO hiện chưa vi phạm; cần điều tra xu hướng latency."
          runbook_url: "https://runbooks.example/checkout-latency"
```

Đây là ví dụ minh họa. Các recording rule, ngưỡng, metric và labels phải được kiểm chứng với SLI thực tế. Không dùng `severity=page` chỉ vì burn rate vượt ngưỡng nếu alert không có owner hoặc không có hành động phù hợp; cần xác nhận chính sách dịch vụ.

Alertmanager có thể route theo severity:

```yaml
route:
  receiver: operations-ticket
  group_by: [alertname, service, environment]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - severity="page"
      receiver: oncall-pager
      continue: false
    - matchers:
        - severity="ticket"
      receiver: operations-ticket
      continue: false

receivers:
  - name: oncall-pager
    webhook_configs:
      - url: https://oncall.example/api/alerts
        send_resolved: true
  - name: operations-ticket
    webhook_configs:
      - url: https://tickets.example/api/alerts
        send_resolved: true
```

URL chỉ là địa chỉ minh họa. Trong production, endpoint cần xác thực, TLS, retry/timeout phù hợp và quan sát lỗi gửi. Cấu hình route mặc định về ticket nhằm tránh một alert chưa phân loại vô tình đánh thức người trực; tổ chức cũng có thể chọn route mặc định khác nhưng phải chủ động kiểm tra mọi alert có nhãn và route hợp lệ.

## 13. Các lỗi phân loại thường gặp

- **Page mọi warning:** người trực nhận quá nhiều thông báo và dần bỏ qua page thật.
- **Ticket cho sự cố cần can thiệp ngay:** tác động tiếp tục tăng trong khi công việc chờ backlog.
- **Chỉ dựa vào severity:** bỏ qua urgency, deadline, tốc độ burn và khả năng workaround.
- **Dùng CPU/RAM làm đại diện tác động:** tài nguyên tăng nhưng trải nghiệm vẫn tốt, hoặc người dùng lỗi vì phụ thuộc ngoài dù tài nguyên bình thường.
- **Không có owner:** page hoặc ticket không có đội chịu trách nhiệm và không có escalation.
- **Ticket trùng lặp:** mỗi lần evaluation tạo một ticket mới thay vì cập nhật cùng một vấn đề.
- **Đóng ticket khi alert resolved:** nguyên nhân gốc và công việc phòng ngừa chưa được xử lý.
- **Inhibition quá rộng:** cảnh báo sự cố độc lập bị chặn cùng cảnh báo cấp cao.
- **Không kiểm tra ngoài giờ:** page chỉ được thử trong giờ làm việc nên lịch trực hoặc kênh dự phòng chưa được xác minh.

## 14. Kiểm thử quyết định page hay ticket

Trước khi bật routing, hãy diễn tập các trường hợp sau:

1. **Sự cố diện rộng:** tạo lỗi SLI trên nhiều khu vực và burn rate cao; xác nhận page tới đúng đội trực.
2. **Spike ngắn:** làm tỷ lệ lỗi tăng trong thời gian ngắn rồi tự phục hồi; xác nhận không page nếu điều kiện duy trì/multi-window chưa thỏa.
3. **Suy giảm chậm:** làm p95 hoặc dung lượng tăng dần nhưng còn headroom; xác nhận tạo ticket có owner và due date.
4. **Rủi ro có deadline:** mô phỏng chứng chỉ sắp hết hạn; xác nhận ticket có thời hạn trước khi rủi ro trở thành sự cố.
5. **Tác động nhỏ nhưng không thể đảo ngược:** mô phỏng giao dịch quan trọng bị sai; xác nhận quy tắc nghiệp vụ riêng có thể page dù số mẫu thấp.
6. **Mất telemetry:** làm mất tín hiệu ở một dịch vụ thiết yếu; xác nhận page hoặc ticket theo mức rủi ro mất khả năng quan sát.
7. **Không có owner:** thử một alert thiếu team; xác nhận kiểm tra cấu hình phát hiện và không âm thầm gửi vào route sai.
8. **Ticket deduplication:** giữ alert firing qua nhiều lần đánh giá; xác nhận một ticket được cập nhật thay vì tạo nhiều ticket.
9. **Grouping/inhibition:** tạo nhiều alert liên quan và một alert độc lập; xác nhận page trùng được giảm nhưng cảnh báo độc lập vẫn đến nơi.
10. **Acknowledge và escalation:** không acknowledge page đầu tiên; xác nhận chuyển cấp. Sau đó acknowledge nhưng giữ điều kiện firing; xác nhận incident vẫn mở cho tới khi phục hồi.
11. **Resolved và follow-up:** làm alert resolved; xác nhận ticket hậu kiểm còn mở nếu vẫn có công việc cần hoàn thành.
12. **Kênh dự phòng:** làm provider paging lỗi; xác nhận lỗi gửi được quan sát và đường dự phòng hoạt động.

Sau diễn tập, đo số page ngoài giờ, tỷ lệ page không cần hành động, số ticket không có owner/quá hạn, thời gian acknowledge, số lần escalation và số sự cố người dùng không được page kịp. Điều chỉnh ngưỡng và quy tắc theo bằng chứng, không theo mong muốn giảm số thông báo đơn thuần.

## 15. Mẫu đặc tả quyết định page/ticket

Sử dụng mẫu sau khi một cảnh báo được đưa vào vận hành:

```text
Tên alert và dịch vụ:
Hành trình/tác động người dùng:
Phạm vi và số lượng bị ảnh hưởng:
SLI/SLO, error ratio và burn rate:
Mức severity:
Mức urgency:
Điều gì xảy ra nếu chờ tới giờ làm việc tiếp theo:
Có workaround không và còn hiệu lực bao lâu:
Kênh: page / ticket / theo dõi:
Người nhận và đội sở hữu:
Hành động đầu tiên:
Mục tiêu acknowledge hoặc due date:
Điều kiện escalation:
Grouping, deduplication và inhibition:
Dashboard, bằng chứng và runbook:
Điều kiện resolved/đóng ticket:
Kịch bản kiểm thử và kết quả:
Người phê duyệt và ngày xem xét lại:
```

Trước khi chấp nhận quyết định, hãy xác nhận page chỉ được dùng khi cần người can thiệp ngay và có người chịu trách nhiệm; ticket luôn có owner, hạn xử lý và tiêu chí hoàn tất; severity phản ánh hậu quả, urgency phản ánh thời gian có thể chờ, còn priority phản ánh thứ tự công việc. Khi các quy tắc này được kiểm thử cùng routing, grouping, inhibition và escalation, đội vận hành có thể phản ứng nhanh với sự cố thực sự khẩn cấp mà vẫn duy trì được một backlog rõ ràng cho các rủi ro cần xử lý có kế hoạch.
