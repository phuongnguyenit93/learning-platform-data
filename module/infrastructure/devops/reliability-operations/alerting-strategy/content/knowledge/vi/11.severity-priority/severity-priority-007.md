# Tránh mọi cảnh báo đều mang mức nghiêm trọng cao nhất

Nếu mọi cảnh báo đều được gắn mức nghiêm trọng cao nhất, đội trực sẽ nhận quá nhiều page và khó nhận ra sự cố thực sự cần phản ứng ngay. Một cảnh báo về CPU tăng nhẹ, một worker sắp chạm ngưỡng tài nguyên và một hành trình thanh toán đang thất bại trên diện rộng không nên tạo cùng một mức gián đoạn cho người trực. Khi tất cả đều được gọi là critical, nhãn severity mất ý nghĩa và người nhận phải tự phân loại lại từng thông báo.

Trong `DEVOPS_ALERTING_STRATEGY`, severity cần phản ánh mức ảnh hưởng hiện tại của tình trạng tới người dùng và dịch vụ; priority thể hiện mức khẩn cấp hoặc thứ tự cần xử lý trong bối cảnh vận hành. Phân cấp đúng giúp page dành cho vấn đề cần con người hành động ngay, còn warning và thông tin theo dõi đi qua kênh ít gây gián đoạn hơn.

## 1. Vì sao không nên gắn mọi cảnh báo ở mức cao nhất

Gắn mọi rule thành `critical` có thể tạo cảm giác rằng đội ngũ đang thận trọng, nhưng về lâu dài nó làm suy yếu hệ thống cảnh báo:

- **Alert fatigue:** người trực bị đánh thức hoặc bị ngắt việc quá thường xuyên, kể cả khi vấn đề chưa ảnh hưởng người dùng.
- **Mất khả năng phân biệt:** cảnh báo quan trọng cạnh tranh sự chú ý với hàng loạt cảnh báo tài nguyên, biến động ngắn hoặc lỗi có thể tự phục hồi.
- **Phản ứng sai thứ tự:** đội trực có thể xử lý một cảnh báo dễ thấy trước thay vì vấn đề đang tiêu thụ error budget nhanh hoặc làm hỏng hành trình cốt lõi.
- **Kỳ vọng phản ứng không thực tế:** nếu mọi alert đều yêu cầu xác nhận ngay, lịch trực và quy trình escalation không thể đáp ứng.
- **Dữ liệu vận hành mất giá trị:** số lượng critical tăng nhưng không còn cho biết mức độ rủi ro thực tế.

Severity cao nhất nên là một tín hiệu có ý nghĩa rõ: tình trạng đã gây tác động lớn hoặc có nguy cơ tức thời, cần người trực có khả năng can thiệp trong thời gian ngắn. Một metric bất thường không tự động đồng nghĩa với một sự cố nghiêm trọng.

## 2. Phân biệt severity và priority

Hai khái niệm thường bị dùng lẫn nhau, nhưng trả lời hai câu hỏi khác nhau:

| Khái niệm | Câu hỏi | Căn cứ chính | Ví dụ |
| --- | --- | --- | --- |
| Severity (mức nghiêm trọng) | Tình trạng đang gây ảnh hưởng lớn đến đâu? | Phạm vi người dùng, chức năng bị ảnh hưởng, mức suy giảm SLI/SLO, dữ liệu và khả năng có workaround | Checkout không thể hoàn tất giao dịch ở nhiều region có severity cao |
| Priority (độ ưu tiên) | Cần xử lý việc này sớm đến mức nào so với các việc khác? | Severity, thời hạn nghiệp vụ, tốc độ diễn tiến, thời gian còn lại trước deadline, phụ thuộc và nguồn lực | Một lỗi batch chưa ảnh hưởng người dùng ngay nhưng sắp lỡ deadline có thể được nâng priority |

Severity thường gắn với tình trạng hoặc alert. Priority thường được xác định khi đội trực hoặc incident commander đánh giá công việc và bối cảnh. Một tổ chức có thể dùng mã `P1`, `P2`, `P3` cho priority và `critical`, `high`, `warning` cho severity; tên gọi cụ thể không quan trọng bằng việc định nghĩa nhất quán.

Ví dụ, một cảnh báo disk usage ở mức warning có thể được nâng priority khi đĩa tăng nhanh và dự báo sẽ đầy trước lần bảo trì tiếp theo. Severity của trạng thái metric tại thời điểm đó vẫn được xác định theo tác động hiện tại; priority tăng vì thời hạn xử lý đã gần hơn. Ngược lại, một lỗi nhỏ ở môi trường staging có thể có severity thấp và priority thấp dù metric vượt một ngưỡng kỹ thuật.

Không nên suy ra priority chỉ từ tên alert hoặc đặt mọi alert critical thành P1. Cần xem tác động, thời gian cần hành động và khả năng khắc phục.

## 3. Xây dựng cấp severity có ý nghĩa vận hành

Một mô hình đơn giản có thể dùng bốn cấp. Các tên và mục tiêu thời gian dưới đây là ví dụ để đội sở hữu dịch vụ thống nhất; cần hiệu chỉnh theo SLO, chính sách trực và cam kết dịch vụ.

| Severity | Ý nghĩa | Phản ứng thường phù hợp | Kênh gợi ý |
| --- | --- | --- | --- |
| `critical` | Chức năng cốt lõi không sử dụng được, tác động rộng hoặc error budget bị tiêu thụ rất nhanh; cần can thiệp ngay | Page người trực, xác nhận nhanh, điều tra và giảm thiểu ngay | Pager/call tới primary on-call và secondary theo chính sách |
| `high` | Suy giảm đáng kể, phạm vi có giới hạn hoặc còn workaround; cần đội sở hữu xử lý sớm | Thông báo trực tiếp cho đội trong ca trực, tạo incident/ticket có hạn xử lý ngắn | Kênh on-call/chat và ticket ưu tiên cao |
| `warning` | Có dấu hiệu rủi ro hoặc xu hướng xấu nhưng chưa có tác động đáng kể tới người dùng | Điều tra trong giờ làm việc hoặc theo thời hạn vận hành đã thống nhất | Chat đội, ticket hoặc dashboard |
| `info` | Thay đổi trạng thái hoặc thông tin hữu ích, không yêu cầu phản ứng ngay | Theo dõi và lưu để tham khảo | Event log, dashboard hoặc kênh thông tin |

Severity phải có định nghĩa dựa trên kết quả. Không nên định nghĩa `critical` đơn giản là “CPU trên 90%” hoặc “một pod restart”. CPU cao có thể là dấu hiệu của tải bình thường; pod restart có thể được hệ thống tự phục hồi. Các tín hiệu này chỉ cần mức cao nhất khi chúng gắn với tác động người dùng, nguy cơ mất khả năng phục vụ hoặc thời hạn can thiệp rõ ràng.

## 4. Chọn severity theo tác động, không chỉ theo metric

Trước khi gán severity, hãy xem xét các yếu tố:

1. **Hành trình người dùng:** chức năng nào bị ảnh hưởng, có phải hành trình cốt lõi như đăng nhập, thanh toán hoặc tạo đơn hàng không?
2. **Phạm vi:** một request, một tenant, một cohort, một region hay toàn bộ dịch vụ?
3. **Mức suy giảm:** SLI giảm bao nhiêu, độ trễ tăng tới đâu và có vượt SLO không?
4. **Tốc độ tiêu thụ error budget:** ngân sách lỗi đang bị tiêu thụ nhanh đến mức nào và còn bao lâu trước khi rủi ro trở nên không chấp nhận được?
5. **Thời lượng và xu hướng:** vấn đề chỉ là spike ngắn hay đang kéo dài và lan rộng?
6. **Workaround:** người dùng có thể chuyển sang luồng khác, thử lại an toàn hoặc dùng vùng dự phòng không?
7. **Khả năng tự phục hồi:** hệ thống có tự cân bằng hoặc retry thành công không, hay cần con người can thiệp?
8. **Thời gian phản ứng cần thiết:** nếu chờ tới giờ làm việc tiếp theo, tác động có trở nên nghiêm trọng hơn không?

Không nhất thiết mọi yếu tố phải cùng ở mức cao mới tạo critical. Một giao dịch có giá trị cao và không thể thử lại có thể cần phản ứng ngay dù chỉ ảnh hưởng một nhóm nhỏ. Ngược lại, một metric hạ tầng xấu trong thời gian ngắn nhưng không làm SLI suy giảm có thể chỉ là warning.

## 5. Ma trận ví dụ để hiệu chỉnh mức cảnh báo

Bảng sau minh họa cách gán severity cho các tình huống thường gặp trong vận hành:

| Tình huống | Tác động quan sát được | Severity gợi ý | Lý do |
| --- | --- | --- | --- |
| Checkout không xử lý được giao dịch tại nhiều region | Hành trình thanh toán bị gián đoạn trên diện rộng | `critical` | Người dùng không thể hoàn tất chức năng cốt lõi; cần can thiệp ngay |
| Tỷ lệ lỗi checkout tăng rõ ở một region nhưng vùng khác vẫn hoạt động | Một phần người dùng bị ảnh hưởng, có thể chuyển traffic | `high` hoặc `critical` tùy mức độ | Cần xét tỷ trọng người dùng, workaround và tốc độ tiêu thụ error budget |
| p95 latency tăng nhẹ nhưng vẫn trong SLO | Chưa có bằng chứng trải nghiệm vượt giới hạn | `warning` | Cần theo dõi xu hướng và dependency |
| CPU worker cao trong 3 phút, queue vẫn ổn định | Chưa ảnh hưởng thời gian xử lý | `warning` hoặc không cảnh báo | Chưa cần page nếu không có hành động khẩn cấp |
| Queue age tăng nhanh và sắp vượt deadline nghiệp vụ | Công việc có nguy cơ trễ cam kết | `high` | Cần điều tra sớm; có thể nâng priority khi deadline gần |
| Một pod restart nhưng replica khác vẫn phục vụ và SLI bình thường | Không có tác động đáng kể | `info` hoặc `warning` | Có thể là sự kiện tự phục hồi; theo dõi nếu lặp lại |
| Chứng chỉ sắp hết hạn trong 14 ngày | Chưa có tác động hiện tại, còn thời gian xử lý | `warning` | Tạo ticket theo hạn, không cần page ngay |
| Scrape target production mất dữ liệu nhưng synthetic probe và traffic vẫn tốt | Giảm khả năng quan sát, chưa chứng minh service down | `warning` hoặc `high` theo phạm vi | Cần khôi phục telemetry; tăng severity nếu mất quan sát trên dịch vụ trọng yếu và không có tín hiệu dự phòng |

Ma trận là điểm khởi đầu, không thay thế phân tích sự cố. Cùng một metric có thể có severity khác nhau theo service, region, SLO và thời điểm. Ví dụ queue age 5 phút có thể bình thường với một queue xử lý nền, nhưng nghiêm trọng với luồng thanh toán cần phản hồi tức thời.

## 6. Quyết định page dựa trên nhu cầu hành động

Page làm gián đoạn người trực và cần được dành cho tình huống cần con người hành động trong thời gian ngắn. Trước khi tạo page, hãy trả lời:

- Nếu không ai hành động trong 10–15 phút tới, tác động có tăng đáng kể không?
- Có người hoặc đội cụ thể có thể thực hiện một hành động giảm thiểu không?
- Thông báo có đủ bằng chứng để người nhận xác nhận sự cố và bắt đầu xử lý không?
- Có thể để ticket hoặc cảnh báo trong chat chờ giờ làm việc mà vẫn giữ rủi ro trong giới hạn không?

Nếu không có hành động khẩn cấp cụ thể, cảnh báo thường không nên đánh thức người trực. Có thể gửi warning tới đội sở hữu, tạo ticket hoặc đưa vào dashboard. Nếu một cảnh báo cần được xem xét trong ca trực nhưng không cần gọi điện, dùng `high` và quy định thời hạn xác nhận phù hợp.

Page cũng cần có người chịu trách nhiệm, lịch trực và đường chuyển cấp. Một cảnh báo critical không có receiver hợp lệ hoặc không có người trực chỉ tạo ra cảm giác khẩn cấp mà không giúp giảm tác động.

## 7. Ví dụ phân cấp bằng Prometheus alert rules

Giả sử checkout có metric tỷ lệ lỗi và SLI được đo theo request. Có thể tạo hai rule với hai ngưỡng và thời gian duy trì khác nhau:

```yaml
groups:
  - name: checkout-severity
    rules:
      - alert: CheckoutErrorRateHigh
        expr: |
          (
            sum(rate(http_requests_total{
              service="checkout",
              outcome="error"
            }[5m]))
            /
            sum(rate(http_requests_total{service="checkout"}[5m]))
          ) > 0.02
        for: 10m
        labels:
          service: checkout
          environment: production
          severity: warning
        annotations:
          summary: "Tỷ lệ lỗi checkout tăng"
          description: "Error ratio vượt 2% trong 10 phút; kiểm tra dashboard và dependency."

      - alert: CheckoutErrorRateCritical
        expr: |
          (
            sum(rate(http_requests_total{
              service="checkout",
              outcome="error"
            }[5m]))
            /
            sum(rate(http_requests_total{service="checkout"}[5m]))
          ) > 0.10
        for: 3m
        labels:
          service: checkout
          environment: production
          severity: critical
        annotations:
          summary: "Checkout đang có tỷ lệ lỗi nghiêm trọng"
          description: "Error ratio vượt 10% trong 3 phút; cần người trực xác nhận và giảm thiểu ngay."
```

Các ngưỡng 2% và 10% chỉ để minh họa. Trong thực tế cần dựa trên SLO, traffic và tác động. Cả hai rule phải có xử lý mẫu số bằng không, minimum sample nếu phù hợp và một đường riêng cho lỗi giao dịch quan trọng. Không nên sao chép cùng một biểu thức rồi chỉ đổi nhãn severity nếu không có lý do về mức độ tác động hoặc thời gian cần phản ứng.

Hai rule có thể cùng firing khi error ratio vượt 10%. Nếu không muốn người trực nhận hai page cho cùng sự cố, có thể thiết kế rule critical thay thế warning, dùng inhibition có điều kiện hoặc định nghĩa một mô hình cấp độ không chồng lấn. Cần kiểm thử chuyển mức để warning không che critical và khi critical resolved, warning còn đúng nếu điều kiện warning vẫn tồn tại.

## 8. Định tuyến theo severity và priority

Alertmanager thường định tuyến theo labels như `severity`, `team` và `environment`. Ví dụ:

```yaml
route:
  receiver: platform-ticket
  group_by: [alertname, service, environment, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - severity="critical"
        - environment="production"
      receiver: primary-oncall

    - matchers:
        - severity="high"
      receiver: service-team-chat

    - matchers:
        - severity="warning"
      receiver: service-ticket

    - matchers:
        - severity="info"
      receiver: operations-events
```

Đây là cấu hình rút gọn; các receiver phải được khai báo và cần kiểm tra thứ tự route, `continue` cùng chính sách kế thừa theo phiên bản Alertmanager. Route production critical gửi tới primary on-call. Warning tạo ticket hoặc thông báo ít gây gián đoạn. Thông tin chỉ được ghi nhận ở kênh sự kiện.

Priority có thể được xác định ở hệ thống quản lý incident hoặc ticket dựa trên severity kết hợp deadline và bối cảnh. Không nhất thiết phải thêm label `priority` vào mọi alert nếu giá trị đó chỉ được quyết định sau khi có người đánh giá. Nếu hệ thống cần định tuyến theo priority, hãy định nghĩa nguồn tạo priority, giá trị hợp lệ và cách cập nhật khi tình hình thay đổi.

## 9. Xử lý khi severity thay đổi trong sự cố

Severity không phải nhãn bất biến. Khi tác động tăng hoặc giảm, đội trực cần cập nhật mức phản ứng. Tuy nhiên, việc đổi severity phải dựa trên tiêu chí rõ ràng:

- **Nâng severity:** phạm vi người dùng mở rộng, SLI giảm sâu hơn, burn rate tăng tới mức tác động nghiêm trọng hoặc workaround không còn hiệu quả. Deadline sắp tới thường làm priority tăng; chỉ nâng severity khi nguy cơ/tác động đã đạt tiêu chí severity của dịch vụ.
- **Hạ severity:** chức năng chính đã phục hồi, tác động được giới hạn, workaround ổn định và SLI trở lại vùng chấp nhận được trong thời gian xác nhận.
- **Giữ severity:** metric dao động trong vùng chưa đủ bằng chứng thay đổi tác động; tiếp tục theo dõi và điều tra.

Khi severity thay đổi, cần xem tác động tới alert identity. Nếu `severity` là label, thay đổi giá trị có thể tạo một fingerprint khác trong Alertmanager. Đội ngũ cần quyết định cách xử lý notification cũ, notification mới và liên kết giữa chúng để tránh mất lịch sử hoặc tạo page lặp. Một số hệ thống quản lý incident tách severity của incident khỏi identity của alert; cách này cho phép cập nhật mức độ mà không nhất thiết tạo alert identity mới.

Không hạ severity chỉ để giảm số page khi tác động vẫn còn. Cũng không nâng severity chỉ vì một cảnh báo đã tồn tại lâu mà không có bằng chứng tác động tăng. Thời lượng có thể làm priority tăng do deadline hoặc nguy cơ, nhưng severity vẫn cần phản ánh mức ảnh hưởng.

## 10. Các anti-pattern làm severity bị lạm phát

| Anti-pattern | Biểu hiện | Cách khắc phục |
| --- | --- | --- |
| Mọi rule đều `critical` | Page cho cả metric cảnh báo sớm và sự cố thật | Định nghĩa rõ tiêu chí critical và hạ các tín hiệu chưa có tác động xuống warning/info |
| Severity dựa trên ngưỡng tài nguyên đơn lẻ | CPU hoặc memory cao luôn tạo page | Liên kết với SLI, saturation có nguy cơ và khả năng tự phục hồi |
| Dùng severity thay cho deadline | Job sắp trễ luôn bị gọi là critical | Giữ severity theo tác động, dùng priority để phản ánh deadline |
| Không có mức warning | Mọi bất thường đều thành page | Tạo kênh xử lý trong giờ làm việc và ticket có thời hạn |
| Không rà soát cảnh báo sau sự cố | Rule lỗi thời tiếp tục page sai | Xem lại alert bị bỏ qua, page không có hành động và sự cố bị phát hiện muộn |
| Nâng severity theo cảm tính | Người viết rule chọn critical để chắc chắn có người xem | Dùng ma trận tác động và owner phê duyệt |
| Hạ severity để làm đẹp thống kê | Sự cố thật không còn được page | Đánh giá theo tác động thực tế và kiểm tra sau thay đổi |

## 11. Đo chất lượng phân cấp severity

Không nên đánh giá hệ thống chỉ bằng tỷ lệ alert critical. Hãy theo dõi các chỉ số cho biết mức phân cấp có giúp đội trực hành động tốt hơn không:

- Số page trên mỗi ca trực và số page ngoài giờ.
- Tỷ lệ page dẫn tới hành động giảm thiểu hoặc quyết định điều phối.
- Tỷ lệ cảnh báo critical bị đóng mà không có tác động hoặc hành động cần thiết.
- Số sự cố nghiêm trọng chỉ được phát hiện qua báo cáo người dùng hoặc dashboard thủ công.
- Thời gian xác nhận và thời gian bắt đầu giảm thiểu theo từng severity.
- Tỷ lệ cảnh báo warning bị tồn đọng quá thời hạn đã cam kết.
- Số lần severity được nâng/hạ trong một sự cố và lý do thay đổi.

Sau mỗi sự cố lớn, hãy xem xét liệu severity ban đầu có phản ánh đúng tác động không. Nếu một warning thường xuyên dẫn tới page thủ công, có thể thiếu một rule critical dựa trên tác động rõ ràng. Nếu nhiều critical không yêu cầu hành động ngay, cần hạ cấp hoặc sửa điều kiện. Không nên đặt mục tiêu giảm critical bằng mọi giá; mục tiêu là mỗi cấp có hành vi phản ứng phù hợp.

## 12. Ví dụ tổng hợp: checkout và worker xử lý nền

Giả sử nền tảng có hai thành phần:

- Checkout API phục vụ giao dịch trực tiếp.
- Worker xử lý hóa đơn sau khi giao dịch hoàn tất.

Khi checkout có error ratio 12% trên nhiều region và người dùng không thể thanh toán, cảnh báo `CheckoutErrorRateCritical` được gắn `severity=critical` và page đội payments. Người trực cần xác nhận tác động, kiểm tra dependency và thực hiện giảm thiểu theo runbook.

Trong cùng thời điểm, worker có CPU 92% nhưng queue age vẫn thấp, throughput đáp ứng nhu cầu và deadline còn xa. Tín hiệu này được gắn `severity=warning`, tạo ticket cho đội vận hành kiểm tra tải. Nếu backlog tăng nhanh và dự báo sẽ lỡ deadline hóa đơn, priority của ticket được nâng để xử lý sớm; severity có thể tăng nếu tác động nghiệp vụ đã thực sự xảy ra hoặc nguy cơ trở nên tức thời theo tiêu chí đã định nghĩa.

Hai cảnh báo không cạnh tranh cùng một mức page. Đội trực tập trung vào giao dịch checkout đang bị gián đoạn, đồng thời vẫn có công việc theo dõi worker với hạn xử lý phù hợp. Khi checkout phục hồi, cảnh báo được resolved sau khi SLI xác nhận ổn định; ticket worker tiếp tục theo dõi đến khi tải trở lại bình thường.

## 13. Nguyên tắc cần ghi nhớ

- Severity mô tả mức ảnh hưởng; priority mô tả độ khẩn cấp hoặc thứ tự xử lý trong bối cảnh.
- Chỉ dùng severity cao nhất khi có tác động lớn hoặc nguy cơ tức thời cần người trực hành động ngay.
- Đánh giá theo hành trình người dùng, phạm vi, SLI/SLO, burn rate, workaround và thời gian phản ứng cần thiết.
- Dùng warning và info cho tín hiệu rủi ro hoặc thông tin chưa cần paging; quy định rõ kênh và thời hạn xử lý.
- Không suy ra critical chỉ từ một metric hạ tầng nếu chưa có liên hệ với tác động hoặc nguy cơ rõ ràng.
- Định nghĩa ma trận severity, route, lịch trực và escalation sao cho mỗi mức tạo ra hành vi cụ thể.
- Khi severity thay đổi, kiểm tra tác động tới fingerprint, notification và lịch sử incident.
- Rà soát page không có hành động, warning tồn đọng và sự cố bị phát hiện muộn để hiệu chỉnh phân cấp.
- Mục tiêu là page đúng sự cố, đúng người và đúng thời điểm, không phải làm mọi cảnh báo trông khẩn cấp.
