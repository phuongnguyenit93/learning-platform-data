# Vai trò của cảnh báo trong độ tin cậy và vận hành dịch vụ

Cảnh báo vận hành biến tín hiệu quan sát được thành một yêu cầu hành động đúng lúc. Khi một dịch vụ chậm, lỗi hoặc không thể phục vụ người dùng, hệ thống cần phát hiện vấn đề, xác định đội chịu trách nhiệm và cung cấp đủ ngữ cảnh để người trực bắt đầu xử lý. Một hệ thống cảnh báo tốt giúp rút ngắn thời gian phát hiện và khôi phục sự cố; một hệ thống cảnh báo kém có thể làm đội vận hành bỏ lỡ sự cố giữa hàng loạt thông báo không cần thiết.

Trong module `DEVOPS_ALERTING_STRATEGY`, cảnh báo được thiết kế dựa trên sức khỏe dịch vụ, SLO và mức độ ảnh hưởng tới người dùng. Ngưỡng, grouping, inhibition, định tuyến, runbook và kiểm thử đường truyền đều phục vụ mục tiêu chung: mỗi thông báo cần có người nhận, lý do rõ ràng và bước hành động phù hợp.

## 1. Cảnh báo nằm ở đâu trong vận hành độ tin cậy?

Một dịch vụ tạo ra nhiều loại tín hiệu: metrics cho biết xu hướng và số đo, logs ghi lại sự kiện, traces thể hiện đường đi của một yêu cầu qua nhiều thành phần. Dashboard giúp con người khám phá các tín hiệu đó. Cảnh báo dùng một tập tín hiệu đã chọn để nhận biết tình trạng cần chú ý và chủ động thông báo cho người hoặc hệ thống có trách nhiệm.

Có thể hình dung vòng lặp vận hành như sau:

1. **Đo lường:** thu thập tín hiệu về lưu lượng, lỗi, độ trễ, mức sử dụng tài nguyên và các thao tác nghiệp vụ.
2. **Đánh giá:** tính các SLI và so sánh với mục tiêu SLO hoặc ngưỡng vận hành đã thống nhất.
3. **Phát hiện:** quy tắc cảnh báo xác định một điều kiện bất thường đủ quan trọng.
4. **Thông báo và định tuyến:** hệ thống gom các cảnh báo liên quan, áp dụng quy tắc ức chế và chuyển thông báo tới đội trực phù hợp.
5. **Phản ứng:** người trực xác nhận, đánh giá phạm vi ảnh hưởng, giảm thiểu tác động và khôi phục dịch vụ.
6. **Học hỏi:** sau sự cố, đội ngũ xem lại tín hiệu, ngưỡng, nội dung thông báo và runbook để cải thiện khả năng phát hiện.

Cần phân biệt một số khái niệm thường bị dùng lẫn:

| Khái niệm | Vai trò | Ví dụ |
|---|---|---|
| Monitoring (giám sát) | Thu thập và theo dõi trạng thái theo thời gian | Dashboard hiển thị tỷ lệ lỗi HTTP |
| Alerting (cảnh báo) | Phát tín hiệu khi điều kiện cần hành động xảy ra | Báo đội trực khi tỷ lệ lỗi vượt ngưỡng đủ lâu |
| SLI (Service Level Indicator) | Số đo thực tế phản ánh chất lượng dịch vụ | Tỷ lệ yêu cầu thành công, độ trễ p95 |
| SLO (Service Level Objective) | Mục tiêu chất lượng trong một cửa sổ thời gian | 99,9% yêu cầu hợp lệ thành công trong 30 ngày |
| Runbook | Hướng dẫn người xử lý điều tra và ứng phó | Các bước kiểm tra khi tỷ lệ lỗi checkout tăng |

Dashboard trả lời câu hỏi “điều gì đang diễn ra?”; cảnh báo cần trả lời thêm “ai cần làm gì và khi nào?”. Không phải mọi biểu đồ đáng quan sát đều cần tạo thông báo.

## 2. Cảnh báo tốt bắt đầu từ ảnh hưởng tới người dùng

Một chỉ số thay đổi chưa chắc là sự cố. CPU của một máy có thể tăng trong lúc tải tăng bình thường; một pod có thể khởi động lại trong khi các bản sao còn lại vẫn phục vụ tốt. Nếu mỗi biến động đều gửi thông báo khẩn, người trực sẽ dần mất niềm tin vào hệ thống.

Hãy bắt đầu bằng câu hỏi: **người dùng hoặc một cam kết dịch vụ đang bị ảnh hưởng như thế nào?**

Các tín hiệu thường hữu ích gồm:

- **Availability:** yêu cầu hợp lệ có được phục vụ thành công không?
- **Latency:** người dùng phải chờ bao lâu? Nên quan sát percentile như p95 hoặc p99 thay vì chỉ nhìn giá trị trung bình.
- **Traffic:** lưu lượng có thay đổi bất thường, mất đột ngột hoặc tăng vượt năng lực dự kiến không?
- **Errors:** tỷ lệ và số lượng lỗi có tăng đến mức ảnh hưởng luồng nghiệp vụ không?
- **Saturation:** tài nguyên hoặc hàng đợi có tiến gần giới hạn khiến dịch vụ không còn khả năng tiếp nhận tải không?

Bốn câu hỏi giúp quyết định một điều kiện có nên trở thành cảnh báo hay không:

1. Điều kiện này có chỉ ra ảnh hưởng hiện tại hoặc nguy cơ gần tới người dùng, SLO hay một chức năng quan trọng không?
2. Có hành động cụ thể cần người trực thực hiện ngay không?
3. Tín hiệu có đủ tin cậy, có cửa sổ đánh giá phù hợp và hạn chế dao động nhất thời không?
4. Đã xác định đội sở hữu, mức độ ưu tiên và hướng dẫn xử lý chưa?

Nếu không cần người trực can thiệp ngay, điều kiện đó có thể phù hợp hơn với dashboard, báo cáo định kỳ hoặc ticket có mức ưu tiên thấp. Cảnh báo dạng page nên dành cho tình huống cần phản ứng nhanh; nếu mọi cảnh báo đều là page thì không cảnh báo nào còn thể hiện được mức khẩn cấp.

### Liên hệ SLI, SLO và error budget

SLI mô tả điều người dùng thực sự trải nghiệm. SLO xác định mức chất lượng mà dịch vụ cam kết hướng tới trong một cửa sổ thời gian. Với SLO availability 99,9%, ngân sách lỗi (error budget) là 0,1% số yêu cầu trong cửa sổ đó. Khi dịch vụ tiêu thụ ngân sách lỗi quá nhanh, đội ngũ có lý do để ưu tiên điều tra và giảm thiểu rủi ro.

Một cách nhìn hữu ích là **burn rate**:

`burn rate = tỷ lệ lỗi quan sát được / tỷ lệ lỗi cho phép theo SLO`

Ví dụ, với SLO availability 99,9%, tỷ lệ lỗi cho phép là 0,1%. Nếu tỷ lệ lỗi quan sát được là 2% trong cửa sổ đang xét, burn rate là 20 lần tốc độ tiêu thụ ngân sách lỗi cho phép. Đây là tín hiệu mạnh hơn một ngưỡng CPU đơn lẻ vì nó liên hệ trực tiếp với mục tiêu độ tin cậy.

Trong thực tế, nên kết hợp cửa sổ ngắn và dài. Cửa sổ ngắn phát hiện sự cố nghiêm trọng đang diễn ra; cửa sổ dài giúp tránh phản ứng thái quá trước một đợt dao động rất ngắn. Ngưỡng cụ thể cần dựa trên SLO, lưu lượng, đặc tính nghiệp vụ và mức độ chấp nhận rủi ro của dịch vụ.

## 3. Đặt ngưỡng để phát hiện vấn đề có ý nghĩa

Ngưỡng là điều kiện kích hoạt, không phải con số chọn tùy ý. Một quy tắc cần xác định rõ:

- **Chỉ số và phạm vi:** đo tỷ lệ lỗi của dịch vụ nào, môi trường nào, vùng nào hoặc luồng nghiệp vụ nào.
- **Điều kiện:** giá trị, tỷ lệ, percentile hoặc burn rate cần vượt giới hạn nào.
- **Cửa sổ đánh giá:** dùng khoảng thời gian đủ dài để giảm nhiễu nhưng đủ ngắn để phát hiện kịp thời.
- **Thời gian duy trì:** điều kiện phải tồn tại bao lâu trước khi chuyển sang trạng thái firing.
- **Ngoại lệ dữ liệu:** xử lý lưu lượng thấp, mẫu số bằng không, mất dữ liệu và khoảng thời gian không có yêu cầu.
- **Mức độ và chủ sở hữu:** xác định thông báo là page hay ticket và đội nào nhận.

Ví dụ, quy tắc dưới đây minh họa cách cảnh báo khi tỷ lệ phản hồi lỗi 5xx của dịch vụ checkout vượt 2% liên tục trong 5 phút. Tên metric và label cần được điều chỉnh theo hệ thống thực tế:

```yaml
groups:
  - name: checkout-reliability
    rules:
      - alert: CheckoutHighErrorRate
        expr: |
          sum(rate(http_requests_total{service="checkout",status=~"5.."}[5m]))
          /
          clamp_min(sum(rate(http_requests_total{service="checkout"}[5m])), 0.000001)
          > 0.02
        for: 5m
        labels:
          severity: page
          service: checkout
          team: payments
        annotations:
          summary: "Tỷ lệ lỗi checkout vượt 2%"
          description: "Tỷ lệ phản hồi 5xx đã vượt 2% trong ít nhất 5 phút."
          runbook_url: "https://runbooks.example/checkout/high-error-rate"
```

Đây là ví dụ cấu hình, không phải ngưỡng mặc định cho mọi dịch vụ. Cần kiểm tra cách hệ thống đặt tên metric và label, đơn vị đo, lưu lượng tối thiểu cũng như cách xử lý khi không có dữ liệu. Trong môi trường ít lưu lượng, một vài lỗi có thể làm tỷ lệ tăng đột biến; khi đó cần thêm điều kiện về số yêu cầu tối thiểu hoặc dùng tín hiệu khác phù hợp hơn.

Trường `for: 5m` yêu cầu điều kiện duy trì trước khi cảnh báo chuyển sang firing. Nó giúp lọc các đợt tăng ngắn, nhưng cũng làm tăng độ trễ phát hiện. Với sự cố mất hoàn toàn khả năng phục vụ, thời gian chờ dài có thể không phù hợp. Vì vậy, hãy chọn cửa sổ và thời gian duy trì theo mức độ tác động, không sao chép một giá trị cho mọi quy tắc.

Cũng cần phân biệt **không có lỗi** với **không có dữ liệu**. Nếu pipeline thu thập metrics ngừng hoạt động, một biểu thức không trả về chuỗi thời gian có thể không kích hoạt cảnh báo lỗi như mong đợi. Hệ thống nên có kiểm tra riêng cho tình trạng mất telemetry, scrape thất bại hoặc dịch vụ không gửi heartbeat.

## 4. Phân cấp và định tuyến cảnh báo

Mức độ nghiêm trọng nên thể hiện tốc độ phản ứng cần thiết và phạm vi ảnh hưởng, thay vì chỉ phản ánh loại metric. Một ví dụ phân cấp:

| Mức | Khi nào dùng | Cách xử lý thường gặp |
|---|---|---|
| Critical / Page | Dịch vụ ngừng hoạt động, luồng quan trọng hỏng hoặc SLO đang bị tiêu thụ với tốc độ nguy hiểm | Gọi đội on-call, xác nhận và điều tra ngay |
| Warning / Ticket | Có xu hướng suy giảm hoặc nguy cơ cần xử lý, nhưng chưa cần đánh thức người trực | Tạo ticket hoặc gửi tới kênh vận hành trong giờ làm việc |
| Info | Thông tin phục vụ theo dõi, thay đổi trạng thái hoặc phân tích | Ghi nhận trên dashboard hoặc kênh thông tin |

Định tuyến cần dựa trên nhãn nhất quán như `service`, `team`, `severity`, `environment` và đôi khi là `region`. Mỗi cảnh báo page phải đến được đội đang chịu trách nhiệm cho dịch vụ đó. Cần có tuyến dự phòng nếu receiver chính lỗi hoặc không có người xác nhận trong thời hạn quy định.

Một cấu hình Alertmanager rút gọn có thể minh họa cách gom và chuyển cảnh báo:

```yaml
route:
  receiver: default
  group_by: ["alertname", "service", "cluster"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - 'severity="page"'
        - 'team="payments"'
      receiver: payments-oncall

receivers:
  - name: default
    # Khai báo kênh nhận mặc định theo môi trường triển khai.
  - name: payments-oncall
    # Khai báo integration tới hệ thống trực của đội Payments.
```

Các receiver trong ví dụ là tên minh họa; cần khai báo integration thực tế theo môi trường triển khai. Một cấu hình định tuyến có trách nhiệm phải có tuyến mặc định và quy trình xử lý khi không khớp được nhãn. Nếu nhãn `team` bị thiếu hoặc sai chính tả, cảnh báo không được rơi vào trạng thái không ai nhận.

## 5. Giảm nhiễu bằng grouping, deduplication và inhibition

Một sự cố ở tầng dùng chung có thể làm nhiều dịch vụ hoặc nhiều instance phát cảnh báo cùng lúc. Nếu gửi từng thông báo riêng, người trực phải đọc nhiều bản tin mô tả cùng một nguyên nhân. Ba cơ chế dưới đây giải quyết các phần khác nhau của vấn đề:

- **Grouping:** gom các cảnh báo có thuộc tính chung thành một nhóm thông báo. Chọn khóa như tên cảnh báo, dịch vụ và cluster để người nhận thấy một sự kiện tổng hợp thay vì hàng chục thông báo giống nhau.
- **Deduplication:** nhận diện các cảnh báo lặp lại có cùng định danh trong các lần đánh giá hoặc gửi thông báo, tránh gửi lại cùng một nội dung liên tục.
- **Inhibition:** tạm ngăn thông báo của cảnh báo mức thấp khi một cảnh báo mức cao hơn đã xác nhận cùng phạm vi sự cố. Ví dụ, khi toàn bộ cluster mất kết nối, cảnh báo “một số replica không phản hồi” có thể bị ức chế bởi cảnh báo “cluster không khả dụng”.

Ví dụ inhibition trong Alertmanager:

```yaml
inhibit_rules:
  - source_matchers:
      - 'severity="critical"'
    target_matchers:
      - 'severity="warning"'
    equal: ["service", "cluster"]
```

Quy tắc trên chỉ có ý nghĩa khi nhãn và phân cấp severity được chuẩn hóa. Nó ngăn thông báo warning cùng dịch vụ và cluster khi có critical tương ứng. Nếu thiếu nhãn trong danh sách `equal`, hoặc phạm vi ghép quá rộng, một cảnh báo có thể vô tình ức chế cảnh báo của dịch vụ khác.

Grouping và inhibition không thay thế việc điều tra nguyên nhân. Cần bảo đảm thông báo tổng hợp vẫn cho phép mở danh sách cảnh báo thành viên, xem các instance bị ảnh hưởng và nhận ra khi có một vấn đề độc lập. Sau khi sự cố mức cao được xử lý, các cảnh báo mức thấp còn tồn tại phải có thể được gửi hoặc đánh giá lại theo cấu hình.

## 6. Nội dung cảnh báo và runbook phải hỗ trợ hành động

Một thông báo hữu ích giúp người trực hiểu tình hình mà không phải đoán. Tối thiểu nên có:

- Tên dịch vụ, môi trường, vùng hoặc thành phần bị ảnh hưởng.
- Triệu chứng và phạm vi ảnh hưởng đã biết; phân biệt dữ kiện với giả thuyết về nguyên nhân.
- Giá trị hiện tại, ngưỡng, cửa sổ đánh giá và thời điểm bắt đầu.
- Severity, đội sở hữu và tuyến nhận thông báo.
- Liên kết tới dashboard, truy vấn logs/traces liên quan và runbook.
- Một bước kiểm tra đầu tiên an toàn, nếu có thể xác định trước.

Runbook nên được viết cho người trực đang chịu áp lực thời gian. Một cấu trúc thực tế gồm:

1. **Mục đích và phạm vi:** cảnh báo biểu thị điều gì, áp dụng cho dịch vụ/môi trường nào.
2. **Xác nhận ảnh hưởng:** kiểm tra SLI, dashboard, tỷ lệ lỗi theo vùng và luồng nghiệp vụ.
3. **Khoanh vùng:** xem thay đổi triển khai gần đây, dependency, logs, traces, hàng đợi và trạng thái hạ tầng.
4. **Giảm thiểu:** nêu các biện pháp đã được phê duyệt, điều kiện áp dụng và tác động có thể xảy ra.
5. **Escalation:** chỉ rõ khi nào cần gọi đội phụ thuộc, người phụ trách hoặc chỉ huy sự cố.
6. **Xác nhận khôi phục:** kiểm tra SLI trở lại mức chấp nhận được và cảnh báo đã hết firing.
7. **Theo dõi sau sự cố:** ghi lại mốc thời gian, hành động, nguyên nhân đã xác minh và việc cần làm tiếp.

Không nên đặt thông tin bí mật, token hoặc thông tin xác thực trong nội dung cảnh báo hay runbook. Các liên kết phải có quyền truy cập phù hợp với người trực và được kiểm tra định kỳ.

## 7. Kiểm thử toàn bộ đường truyền cảnh báo

Một rule hợp lệ về cú pháp chưa chứng minh thông báo sẽ đến đúng người. Cần kiểm tra từ nguồn tín hiệu đến nơi người trực nhận được thông báo:

```text
Metric / telemetry
       |
       v
Rule evaluation
       |
       v
Alert state (pending -> firing)
       |
       v
Alertmanager
  | grouping / dedup / inhibition
  | routing
       v
Notification receiver
       |
       v
On-call acknowledgement and response
```

Các lớp kiểm thử nên bao gồm:

- **Kiểm tra cấu hình:** xác thực cú pháp và rule trước khi triển khai. Với Prometheus, có thể dùng `promtool check rules rules.yml`; với Alertmanager, dùng `amtool check-config alertmanager.yml` theo phiên bản công cụ đang chạy.
- **Kiểm thử biểu thức:** xác nhận truy vấn trả về đúng chuỗi thời gian, đơn vị, nhãn và hành vi ở trường hợp biên như lưu lượng bằng không hoặc thiếu dữ liệu.
- **Kiểm thử rule:** dùng dữ liệu mẫu để xác minh điều kiện firing, thời gian duy trì và trạng thái phục hồi. Prometheus hỗ trợ `promtool test rules` với file kiểm thử tương ứng.
- **Kiểm thử định tuyến:** gửi cảnh báo thử nghiệm trong môi trường an toàn để xác nhận đúng receiver, đúng đội và đúng mức độ.
- **Kiểm thử grouping và inhibition:** tạo nhiều cảnh báo cùng nhóm, cảnh báo lặp và cặp critical/warning để xác minh số thông báo cũng như hành vi ức chế.
- **Kiểm thử vận hành:** xác nhận người trực nhận được thông báo, có thể mở dashboard/runbook, xác nhận đã nhận và thực hiện escalation khi không có phản hồi.
- **Kiểm thử khôi phục:** làm cho điều kiện hết đúng và xác minh thông báo resolved hoặc trạng thái đóng được truyền theo quy ước của hệ thống.

Kiểm thử cần bao gồm cả đường đi thành công và lỗi của chính hệ thống cảnh báo: receiver không khả dụng, thông tin định tuyến thiếu, mất telemetry, thông báo bị lặp hoặc cảnh báo không tự phục hồi. Nên dùng receiver thử nghiệm và dữ liệu tổng hợp để tránh đánh thức đội trực ngoài ý muốn. Sau khi thay đổi rule, nhãn, receiver hoặc chính sách inhibition, chạy lại các trường hợp liên quan.

## 8. Đánh giá chất lượng và cải tiến

Số lượng cảnh báo thấp không tự động có nghĩa là hệ thống tốt; có thể hệ thống đang bỏ sót sự cố. Ngược lại, phát hiện mọi biến động cũng không phải mục tiêu. Cần đánh giá cả khả năng phát hiện lẫn chất lượng hành động:

- **Time to detect:** mất bao lâu từ lúc ảnh hưởng bắt đầu đến lúc cảnh báo được phát.
- **Time to acknowledge:** người có trách nhiệm mất bao lâu để xác nhận.
- **Time to mitigate/recover:** mất bao lâu để giảm thiểu và khôi phục dịch vụ.
- **Tỷ lệ cảnh báo có hành động:** bao nhiêu thông báo thực sự cần can thiệp.
- **Cảnh báo trùng hoặc nhiễu:** thông báo nào bị lặp, bị ức chế sai hoặc thường xuyên bị bỏ qua.
- **Sự cố bị bỏ lỡ:** sự cố người dùng gặp phải nhưng không có cảnh báo phù hợp.

Sau mỗi sự cố và mỗi đợt rà soát định kỳ, hãy hỏi: tín hiệu có phát hiện đủ sớm không, ngưỡng có phản ánh SLO không, thông báo có tới đúng đội không, runbook có giúp xử lý không, grouping/inhibition có che mất thông tin quan trọng không? Từ đó cập nhật quy tắc, nhãn, tuyến nhận hoặc hướng dẫn xử lý. Các thay đổi cần được kiểm thử lại và có chủ sở hữu duy trì.

## 9. Quy trình thiết kế một cảnh báo có thể hành động

Khi bổ sung cảnh báo cho một dịch vụ, có thể đi theo trình tự sau:

1. Chọn hành vi người dùng hoặc cam kết SLO cần bảo vệ.
2. Xác định SLI phản ánh hành vi đó và nguồn telemetry đáng tin cậy.
3. Xác định mức ảnh hưởng cần phản ứng, cửa sổ đo, ngưỡng và thời gian duy trì.
4. Quyết định severity, đội sở hữu và điều kiện escalation.
5. Viết thông báo có ngữ cảnh cùng runbook và các liên kết cần thiết.
6. Thiết lập grouping, deduplication và inhibition để giảm thông báo trùng mà vẫn giữ được khả năng quan sát.
7. Kiểm thử rule, routing, notification, acknowledgement và recovery trong môi trường an toàn.
8. Theo dõi chất lượng sau triển khai và điều chỉnh khi SLO, kiến trúc hoặc hành vi tải thay đổi.

Hãy dùng một tiêu chuẩn đơn giản khi review: người trực nhận cảnh báo có thể hiểu dịch vụ nào đang gặp vấn đề, mức độ ảnh hưởng, vì sao cần phản ứng vào lúc này, ai chịu trách nhiệm và nên bắt đầu từ đâu hay không? Nếu chưa trả lời được các câu hỏi đó, cảnh báo chưa hoàn chỉnh.

Cảnh báo là một phần của năng lực vận hành độ tin cậy. Nó kết nối tín hiệu kỹ thuật với mục tiêu SLO và hành động của con người. Khi được thiết kế theo ảnh hưởng người dùng, định tuyến rõ ràng, giảm nhiễu có kiểm soát và kiểm thử xuyên suốt, cảnh báo giúp đội ngũ phát hiện sớm, phản ứng nhất quán và cải thiện dịch vụ qua từng sự cố.
