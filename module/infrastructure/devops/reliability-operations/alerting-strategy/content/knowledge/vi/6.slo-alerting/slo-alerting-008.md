# Phân tách lỗi cần gọi trực ngay và suy giảm cần lập công việc

Khi một dịch vụ bắt đầu tiêu thụ error budget, đội vận hành cần quyết định mức phản ứng phù hợp. Có tình huống người dùng đang gặp lỗi nghiêm trọng và đội trực phải được đánh thức ngay. Cũng có tình huống SLO đang suy giảm chậm, chưa cần người xử lý ngoài giờ nhưng cần tạo công việc có chủ sở hữu và hạn hoàn thành rõ ràng. Nếu mọi cảnh báo đều gửi page, đội trực nhanh chóng bị quá tải. Nếu mọi cảnh báo chỉ tạo ticket, sự cố đang diễn ra có thể không được xử lý kịp thời.

Trong `DEVOPS_ALERTING_STRATEGY`, phân tách page và ticket là bước biến tín hiệu SLI/SLO thành quyết định vận hành. Việc phân loại cần dựa trên tác động tới người dùng, tốc độ tiêu thụ error budget, mức khẩn cấp, khả năng hành động và thời gian còn lại trước khi SLO bị vi phạm. Mục tiêu là đưa đúng vấn đề tới đúng người theo cách đủ nhanh để giảm thiểu tác động.

## 1. Page và ticket giải quyết hai nhu cầu khác nhau

**Page** là thông báo cần con người phản ứng ngay, thường gửi tới người đang trực qua kênh có khả năng đánh thức họ. Page phù hợp khi một vấn đề đang gây tác động đáng kể hoặc có nguy cơ nghiêm trọng sắp xảy ra, và việc chờ tới giờ làm việc tiếp theo sẽ làm hậu quả tăng lên.

**Ticket** là công việc cần được theo dõi, giao owner và hoàn thành theo thời hạn. Ticket phù hợp khi vấn đề cần điều tra hoặc khắc phục nhưng chưa đòi hỏi người trực phải ngắt công việc hiện tại. Ticket vẫn phải có mức ưu tiên, tác động, hạn xử lý, tiêu chí hoàn thành và liên kết runbook hoặc dashboard.

| Tiêu chí | Page ngay | Tạo ticket |
|---|---|---|
| Tác động | Người dùng đang bị ảnh hưởng đáng kể hoặc sự cố nghiêm trọng sắp xảy ra | Chưa có tác động lớn tức thời; rủi ro cần được xử lý có kế hoạch |
| Tốc độ suy giảm | Nhanh, tiêu thụ error budget mạnh hoặc có thể gây gián đoạn trong thời gian ngắn | Chậm, tích lũy theo thời gian hoặc còn đủ thời gian xử lý |
| Thời gian phản ứng | Phút hoặc ngay lập tức theo chính sách trực | Trong giờ làm việc hoặc theo SLA của ticket |
| Người nhận | Đội trực chịu trách nhiệm khôi phục dịch vụ | Owner của dịch vụ, nền tảng hoặc nhóm kỹ thuật liên quan |
| Hành động | Điều tra và giảm thiểu tác động ngay | Phân tích nguyên nhân, lập kế hoạch sửa và theo dõi tiến độ |
| Ví dụ | Checkout thất bại diện rộng, error budget bị đốt rất nhanh | Error budget giảm từ từ, độ trễ có xu hướng tăng nhưng chưa ảnh hưởng đáng kể |

Page và ticket là hai đường phản ứng, không phải hai mức độ nghiêm trọng tuyệt đối. Một ticket có thể mang ưu tiên cao và hạn xử lý trong ngày. Một page có thể được hạ mức sau khi đội trực xác nhận tác động đã hết. Quan trọng là quy định rõ ai có quyền thay đổi mức phản ứng và điều kiện chuyển đổi.

## 2. Đánh giá theo tác động, tốc độ và khả năng hành động

Trước khi chọn page hay ticket, hãy trả lời năm câu hỏi:

1. **Người dùng có đang bị ảnh hưởng không?** Xem SLI, luồng nghiệp vụ, số người dùng hoặc khu vực bị ảnh hưởng, tỷ lệ request lỗi và độ trễ.
2. **Tác động có nghiêm trọng không?** Xác định chức năng cốt lõi có ngừng hoạt động, dữ liệu có nguy cơ mất hoặc quy trình quan trọng có bị chặn không.
3. **Tình trạng xấu đi nhanh đến mức nào?** Xem burn rate, mức error budget còn lại và xu hướng theo nhiều cửa sổ thời gian.
4. **Có cần người can thiệp ngay không?** Nếu không có hành động khẩn cấp nào làm giảm tác động, page có thể chỉ tạo gián đoạn mà không mang lại lợi ích. Hãy xác định hành động có thể thực hiện và đội sở hữu nó.
5. **Còn bao lâu trước khi hậu quả trở nên không chấp nhận được?** So sánh thời gian còn lại với thời gian phản ứng, điều tra và triển khai biện pháp khắc phục.

Một tín hiệu có tỷ lệ lỗi cao nhưng chỉ có một vài request trong một luồng thử nghiệm có thể không cần page. Ngược lại, một dịch vụ ít traffic nhưng xử lý giao dịch thiết yếu có thể cần page ngay khi giao dịch tổng hợp thất bại. Không nên quyết định chỉ dựa vào một con số phần trăm mà bỏ qua lưu lượng và ý nghĩa nghiệp vụ.

## 3. Dùng SLO và error budget burn rate để phân loại

SLO mô tả mức độ tin cậy mà dịch vụ cam kết trong một kỳ đo. Với SLO availability 99,9%, tỷ lệ lỗi cho phép là 0,1% trong kỳ. Error budget là lượng lỗi còn có thể chấp nhận trước khi vi phạm SLO.

Burn rate cho biết tốc độ tiêu thụ error budget so với tốc độ cho phép:

\[
\text{Burn rate} = \frac{\text{Tỷ lệ lỗi quan sát}}{1 - \text{SLO target}}
\]

Ví dụ, với SLO 99,9%, tỷ lệ lỗi cho phép là 0,001. Nếu tỷ lệ lỗi quan sát là 0,0144 (1,44%), burn rate là 14,4 lần. Nếu mức đó kéo dài một giờ trong kỳ SLO 30 ngày, dịch vụ tiêu thụ khoảng 2% error budget của cả kỳ chỉ trong một giờ:

\[
\frac{14.4 \times 1\text{ giờ}}{30 \times 24\text{ giờ}} = 0.02
\]

Burn rate cao trong thời gian ngắn thường là dấu hiệu cần page. Burn rate thấp hơn nhưng kéo dài có thể phù hợp với ticket, vì đội vẫn còn thời gian xử lý trước khi hết ngân sách. Cần dùng nhiều cửa sổ để tránh phản ứng với một đỉnh rất ngắn hoặc bỏ sót suy giảm dai dẳng.

Với SLO theo cửa sổ 30 ngày, các cặp ngưỡng tham khảo thường được dùng như sau. Đây là điểm khởi đầu để hiệu chỉnh theo dịch vụ, không phải ngưỡng bắt buộc cho mọi hệ thống.

| Phản ứng tham khảo | Burn rate | Cửa sổ dài | Cửa sổ ngắn | Ý nghĩa |
|---|---:|---:|---:|---|
| Page khẩn cấp | 14,4x | 1 giờ | 5 phút | Tiêu thụ khoảng 2% ngân sách trong 1 giờ nếu duy trì mức này |
| Page | 6x | 6 giờ | 30 phút | Suy giảm mạnh và đã kéo dài qua một khoảng đáng kể |
| Ticket ưu tiên cao | 3x | 1 ngày | 2 giờ | Suy giảm chậm hơn nhưng đang tiêu thụ ngân sách nhanh hơn kế hoạch |
| Ticket theo dõi | 1x | 3 ngày | 6 giờ | Tốc độ tiêu thụ ngân sách bằng mức cho phép của SLO |

Điều kiện hai cửa sổ cùng vượt ngưỡng yêu cầu tín hiệu vừa có mức độ cao ở cửa sổ ngắn, vừa duy trì đủ lâu ở cửa sổ dài. Khi dùng các ngưỡng này, hãy xác định chính xác kỳ SLO, loại SLI và mẫu số lưu lượng. Với kỳ SLO khác 30 ngày, cần tính lại ý nghĩa phần error budget bị tiêu thụ.

## 4. Chuẩn bị burn-rate recording rules

Để ví dụ cảnh báo dễ đọc, giả sử pipeline đã chuẩn hóa metric request theo `service`, `slo` và `outcome`, trong đó `outcome="error"` biểu thị request không đạt SLI. Tỷ lệ lỗi phải dùng cùng định nghĩa numerator và denominator với SLO chính thức. Có thể tạo recording rule cho tỷ lệ lỗi và burn rate theo các cửa sổ cần thiết.

Ví dụ cho dịch vụ checkout có SLO availability 99,9%, do đó error ratio cho phép là `0.001`:

```yaml
groups:
  - name: checkout-slo-recording
    rules:
      - record: slo:error_ratio:rate5m
        expr: |
          sum by (service, slo) (rate(http_requests_total{service="checkout", slo="availability", outcome="error"}[5m]))
          /
          clamp_min(sum by (service, slo) (rate(http_requests_total{service="checkout", slo="availability"}[5m])), 1)

      - record: slo:error_ratio:rate1h
        expr: |
          sum by (service, slo) (rate(http_requests_total{service="checkout", slo="availability", outcome="error"}[1h]))
          /
          clamp_min(sum by (service, slo) (rate(http_requests_total{service="checkout", slo="availability"}[1h])), 1)

      - record: slo:burn_rate:rate5m
        expr: slo:error_ratio:rate5m / 0.001

      - record: slo:burn_rate:rate1h
        expr: slo:error_ratio:rate1h / 0.001
```

Đây là ví dụ minh họa. Trong hệ thống thực tế, recording rules nên giữ các label định danh SLO cần thiết, có điều kiện lưu lượng tối thiểu phù hợp và được kiểm thử với dữ liệu thiếu. `clamp_min` tránh chia cho 0 nhưng không tự giải quyết vấn đề ít traffic; nếu mẫu số thấp, tỷ lệ có thể không có ý nghĩa thống kê. Với dịch vụ ít request, hãy bổ sung số lỗi tuyệt đối, synthetic transaction hoặc cách đo phù hợp với luồng nghiệp vụ.

## 5. Ví dụ: page khi burn rate cao và nhanh

Với hai recording rules 5 phút và 1 giờ ở trên, có thể tạo cảnh báo page khi cả hai cửa sổ đều vượt 14,4 lần:

```yaml
groups:
  - name: checkout-slo-page
    rules:
      - alert: CheckoutSLOFastBurnPage
        expr: |
          (slo:burn_rate:rate1h{service="checkout", slo="availability"} > 14.4)
          and on (service, slo)
          (slo:burn_rate:rate5m{service="checkout", slo="availability"} > 14.4)
        for: 1m
        labels:
          service: checkout
          slo: availability
          team: checkout
          notification: page
          severity: critical
        annotations:
          summary: "Checkout đang tiêu thụ error budget rất nhanh"
          description: "Burn rate vượt 14,4x ở cả cửa sổ 1 giờ và 5 phút. Kiểm tra tác động người dùng và khôi phục luồng thanh toán ngay."
          runbook: "/runbooks/checkout/slo-fast-burn"
```

Các recording rules giữ lại label `service` và `slo`; biểu thức alert lọc đúng checkout/availability rồi dùng `and on (service, slo)` để ghép hai cửa sổ của cùng một SLO. Khi mở rộng cho nhiều dịch vụ, có thể bỏ bộ lọc cố định `service="checkout"` và giữ nguyên phép ghép theo các label định danh.

`for: 1m` là thời gian duy trì bổ sung, có thể bỏ hoặc điều chỉnh nếu hai cửa sổ đã đủ ổn định và yêu cầu phát hiện rất nhanh. Mức `critical` và label `notification: page` là quy ước nội bộ minh họa; Alertmanager phải được cấu hình để định tuyến label đó tới hệ thống gọi trực.

## 6. Ví dụ: tạo ticket khi ngân sách suy giảm chậm

Giả sử burn rate của checkout vượt 3x ở cửa sổ một ngày và hai giờ. Đây là dấu hiệu error budget đang bị tiêu thụ nhanh hơn kế hoạch, nhưng nếu không có tác động khẩn cấp thì đội có thể lập công việc điều tra trong giờ làm việc.

```yaml
groups:
  - name: checkout-slo-ticket
    rules:
      - alert: CheckoutSLOSlowBurnTicket
        expr: |
          (slo:burn_rate:rate1d > 3)
          and on (service, slo)
          (slo:burn_rate:rate2h > 3)
        for: 10m
        labels:
          service: checkout
          slo: availability
          team: checkout
          notification: ticket
          severity: warning
        annotations:
          summary: "Checkout đang tiêu thụ error budget nhanh hơn kế hoạch"
          description: "Burn rate vượt 3x ở cửa sổ 1 ngày và 2 giờ. Điều tra xu hướng, xác định nguyên nhân và đề xuất biện pháp trước khi ngân sách tiếp tục giảm."
          runbook: "/runbooks/checkout/slo-slow-burn"
```

Rule này giả định các recording rules `slo:burn_rate:rate1d` và `slo:burn_rate:rate2h` đã được tạo tương tự ví dụ trước. Ticket nên chứa ít nhất:

- Dịch vụ, SLO và khoảng thời gian bị ảnh hưởng.
- Burn rate hiện tại, error budget còn lại và xu hướng so với kỳ trước.
- Dashboard, truy vấn, log hoặc trace liên quan.
- Owner chịu trách nhiệm, mức ưu tiên và hạn xử lý.
- Runbook, tiêu chí hoàn thành và điều kiện cần nâng thành page.

Không nên tạo ticket lặp lại mỗi lần rule được đánh giá. Hệ thống nhận ticket cần có cơ chế deduplicate hoặc cập nhật ticket đang mở theo khóa ổn định như `service + slo + alertname`. Khi alert resolved, có thể cập nhật trạng thái ticket hoặc thêm thông tin phục hồi theo quy trình của tổ chức.

## 7. Quyết định page hay ticket khi SLO và tác động không cùng chiều

Burn rate là tín hiệu quan trọng nhưng không thay thế đánh giá tác động. Có những trường hợp cần điều chỉnh phản ứng:

| Tình huống | Phản ứng phù hợp | Lý do |
|---|---|---|
| Burn rate rất cao, lỗi checkout đang ảnh hưởng nhiều người dùng | Page | Tác động đang diễn ra và cần giảm thiểu ngay |
| Burn rate cao nhưng traffic rất thấp, chỉ có một request lỗi | Xác minh bằng synthetic check hoặc số lỗi tuyệt đối; chưa page chỉ dựa trên tỷ lệ | Mẫu nhỏ có thể làm tỷ lệ mất ý nghĩa |
| Burn rate trung bình kéo dài, error budget còn giảm đều | Ticket có hạn xử lý rõ ràng | Có thời gian điều tra nhưng cần ngăn suy giảm tiếp diễn |
| SLO còn trong ngân sách nhưng một thao tác dữ liệu không thể phục hồi đã thất bại | Page hoặc quy trình khẩn cấp tương ứng | Hậu quả nghiệp vụ có thể nghiêm trọng dù chưa phản ánh vào SLI tổng hợp |
| SLI không có dữ liệu hoặc exporter ngừng gửi | Cảnh báo chất lượng telemetry tới owner; xác minh dịch vụ bằng nguồn độc lập | Không có dữ liệu không có nghĩa là dịch vụ khỏe mạnh |
| Ticket đang mở nhưng tình trạng chuyển thành tác động diện rộng | Nâng thành page và liên kết incident với ticket | Mức khẩn cấp đã thay đổi |

Khi SLO chưa bị vi phạm nhưng xu hướng cho thấy sẽ hết error budget trước cuối kỳ, ticket có thể cần ưu tiên cao và thời hạn ngắn. Khi một lỗi nghiệp vụ có hậu quả lớn mà SLI hiện tại chưa đo được, chính sách vận hành cần có tín hiệu riêng để page. Không nên để một SLO tổng hợp che mất các luồng quan trọng có lưu lượng thấp.

## 8. Cấu hình định tuyến page và ticket

Prometheus alert rule chỉ tạo alert và gửi nó tới Alertmanager. Việc tạo ticket hoặc gọi trực cần receiver và tích hợp được cấu hình ở Alertmanager hoặc hệ thống điều phối bên ngoài. Label như `notification: page` và `notification: ticket` là quy ước do đội thiết kế; chúng không tự tạo ra hành động nếu chưa có route tương ứng.

Ví dụ cấu hình route:

```yaml
route:
  receiver: default
  group_by: [alertname, service, slo]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - notification="page"
      receiver: oncall-page
      group_wait: 10s
    - matchers:
        - notification="ticket"
      receiver: slo-ticket
      group_wait: 1m
```

`oncall-page` và `slo-ticket` là tên receiver minh họa; phải khai báo cấu hình tích hợp tương ứng trong Alertmanager. Receiver page có thể kết nối với hệ thống paging của lịch trực. Receiver ticket có thể gọi webhook hoặc connector tạo/cập nhật issue. Cần xác định retry, xác nhận giao nhận, xử lý lỗi tích hợp và cách tránh tạo nhiều ticket cho cùng một alert.

Grouping giúp gom các alert liên quan theo dịch vụ và SLO. Tuy nhiên, không gom quá rộng đến mức một ticket hoặc page đại diện cho nhiều dịch vụ không liên quan. Inhibition có thể ngăn cảnh báo phụ khi một incident nghiêm trọng hơn đã được xác nhận, nhưng phải giới hạn theo đúng quan hệ phụ thuộc. Không để inhibition che mất cảnh báo ticket cần theo dõi sau khi incident page đã được giải quyết.

## 9. Chuyển ticket thành page và ngược lại

Mức phản ứng cần được đánh giá lại khi tình hình thay đổi:

- **Ticket nâng thành page:** SLI chuyển xấu nhanh, burn rate vượt ngưỡng page, phạm vi người dùng mở rộng, dữ liệu có nguy cơ mất hoặc thời gian còn lại trước vi phạm SLO ngắn hơn thời gian xử lý dự kiến.
- **Page hạ xuống theo dõi/ticket:** tác động đã được giảm thiểu, SLI trở lại ổn định, burn rate không còn ở mức khẩn cấp và không cần người trực tiếp tục hành động ngay. Việc hạ mức cần có xác nhận của incident commander hoặc owner theo chính sách.
- **Ticket đóng:** nguyên nhân hoặc rủi ro đã được xử lý, tiêu chí hoàn thành được kiểm chứng, dashboard không còn cho thấy xu hướng xấu và mọi hành động tiếp theo đã được ghi nhận.

Ticket liên quan đến một incident page nên được liên kết với incident để giữ lịch sử điều tra và các công việc hậu kiểm. Không đóng ticket chỉ vì alert đã resolved: alert có thể hết firing trong khi nguyên nhân gốc hoặc biện pháp phòng ngừa vẫn chưa được xử lý.

## 10. Viết nội dung cảnh báo và runbook theo hành động

Một page cần giúp người trực trả lời nhanh: dịch vụ nào đang gặp sự cố, ai bị ảnh hưởng, mức độ khẩn cấp ra sao, dashboard ở đâu và bước giảm thiểu đầu tiên là gì. Annotation nên nêu rõ SLI/SLO, burn rate, cửa sổ đo, điều kiện lưu lượng và liên kết runbook.

Một ticket cần giúp người nhận lập kế hoạch: vấn đề đã tồn tại bao lâu, error budget đang giảm ra sao, điều gì cần điều tra, ai chịu trách nhiệm và hạn xử lý là khi nào. Tránh tạo ticket chỉ với nội dung chung chung như “SLO warning”.

Runbook cho page nên ưu tiên xác minh tác động, giảm thiểu và khôi phục dịch vụ. Runbook cho ticket nên tập trung vào phân tích xu hướng, tìm nguyên nhân gốc, cải thiện instrumentation, điều chỉnh capacity hoặc sửa lỗi trước khi nó trở thành incident. Cả hai cần chỉ ra cách xác minh kết quả sau hành động.

## 11. Kiểm thử chính sách page/ticket

Trước khi phát hành, hãy mô phỏng các tình huống sau:

1. Burn rate tăng nhanh ở cả cửa sổ ngắn và dài: alert phải tới đúng lịch trực và tạo page duy nhất cho cùng sự cố.
2. Burn rate tăng chậm qua nhiều giờ: alert phải tạo hoặc cập nhật ticket với owner, mức ưu tiên và hạn xử lý.
3. Một đỉnh ngắn vượt ngưỡng nhưng nhanh chóng phục hồi: không được tạo page nếu chính sách yêu cầu điều kiện duy trì.
4. Traffic rất thấp: volume guard hoặc synthetic check phải ngăn tỷ lệ nhiễu tạo page giả, đồng thời không bỏ sót luồng nghiệp vụ ít traffic.
5. SLI mất dữ liệu: cảnh báo telemetry phải tới owner phù hợp và không mặc định dịch vụ khỏe mạnh.
6. Ticket đang mở chuyển thành incident: quy trình nâng cấp phải tạo page và liên kết hai bản ghi.
7. Incident phục hồi: page phải resolve đúng lúc; ticket hậu kiểm vẫn được giữ cho tới khi hoàn thành.
8. Receiver ticket hoặc paging gặp lỗi: hệ thống phải có retry, quan sát lỗi giao nhận và cơ chế xử lý thủ công.
9. Nhiều alert cùng một nguyên nhân: grouping và deduplication phải giảm trùng lặp mà không che mất tín hiệu độc lập.

Kiểm thử cả nội dung thông báo, route, người nhận, runbook và thời gian end-to-end. Một rule đúng về toán học nhưng không tạo đúng hành động ở hệ thống nhận thông báo vẫn chưa đáp ứng mục tiêu vận hành.

## 12. Danh sách kiểm tra trước khi phát hành

Với mỗi SLO alert, hãy xác nhận:

- Điều kiện nào cần page và điều kiện nào chỉ cần ticket đã được định nghĩa rõ?
- Tác động người dùng, mức nghiêm trọng, burn rate và thời gian còn lại có được đánh giá cùng nhau không?
- SLI, error budget và các cửa sổ burn rate có cùng định nghĩa không?
- Điều kiện traffic thấp, dữ liệu thiếu và luồng nghiệp vụ ít request được xử lý ra sao?
- Page có người trực nhận, hành động khẩn cấp và runbook rõ ràng không?
- Ticket có owner, ưu tiên, hạn xử lý, tiêu chí hoàn thành và cơ chế deduplicate không?
- Route, receiver, grouping và inhibition có đúng phạm vi không?
- Có quy trình nâng ticket thành page, hạ page và đóng ticket không?
- Đường truyền từ Prometheus tới người nhận cuối cùng đã được kiểm thử chưa?

Phân tách page và ticket dựa trên tác động, tốc độ tiêu thụ error budget và thời gian phản ứng giúp đội vận hành dành sự chú ý tức thời cho sự cố cần khôi phục ngay, đồng thời vẫn theo dõi có trách nhiệm những suy giảm cần xử lý theo kế hoạch. Mỗi cảnh báo phải dẫn tới một hành động, một owner và một mốc thời gian rõ ràng; đó là điều giúp SLO trở thành công cụ điều hành dịch vụ thay vì chỉ là con số trên dashboard.
