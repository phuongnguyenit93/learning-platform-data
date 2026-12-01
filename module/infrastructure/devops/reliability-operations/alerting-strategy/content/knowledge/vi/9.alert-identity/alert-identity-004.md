# Gắn chủ sở hữu, mức khẩn cấp và mã tài liệu xử lý

Một cảnh báo có thể phát hiện đúng điều kiện bất thường nhưng vẫn thất bại trong vận hành nếu người nhận không biết đội nào chịu trách nhiệm, cần phản ứng nhanh đến đâu hoặc phải bắt đầu điều tra ở đâu. Một thông điệp chỉ ghi “CPU cao” không cho biết máy chủ thuộc dịch vụ nào, ai sở hữu, có cần đánh thức người trực hay không và runbook nào hướng dẫn xử lý.

Danh tính cảnh báo là tập thông tin ổn định giúp hệ thống và con người nhận diện, phân loại, định tuyến, nhóm và xử lý một cảnh báo. Trong chiến lược **DEVOPS_ALERTING_STRATEGY**, danh tính tốt cần làm rõ ba điều: **ai sở hữu**, **mức phản ứng nào được yêu cầu**, và **tài liệu xử lý nào áp dụng**. Metadata phải nhất quán giữa rule, hệ thống định tuyến, thông báo và runbook.

## 1. Những câu hỏi danh tính cảnh báo phải trả lời

Khi nhận cảnh báo, người trực cần nhanh chóng xác định:

1. Điều gì đang bất thường? Tên cảnh báo và triệu chứng phải cụ thể.
2. Dịch vụ hoặc thành phần nào bị ảnh hưởng? Cần biết service, environment, region hoặc cluster liên quan.
3. Ai chịu trách nhiệm? Có đội sở hữu rõ ràng và đường liên hệ trực phù hợp không?
4. Cần phản ứng nhanh đến đâu? Cảnh báo cần paging ngay, tạo ticket hay chỉ đưa lên dashboard?
5. Bắt đầu xử lý ở đâu? Có runbook, dashboard và bằng chứng liên quan không?
6. Cảnh báo có phải cùng một sự kiện đang được gửi lặp không? Metadata có ổn định để deduplicate và grouping không?

Một alert có thể có dữ liệu kỹ thuật chính xác nhưng thiếu khả năng hành động. Ví dụ, alert tên `HighLatency` nhưng thiếu service và team có thể không định tuyến được. Alert có severity `critical` nhưng không chỉ rõ tác động hoặc hành động cần làm có thể đánh thức đội trực không cần thiết. Alert có runbook URL cũ hoặc không liên quan khiến người nhận mất thời gian tìm hướng dẫn.

## 2. Phân biệt labels và annotations

Trong Prometheus, labels và annotations phục vụ hai mục đích khác nhau:

- **Labels** là metadata có cấu trúc. Chúng tham gia nhận diện alert instance, matching route, grouping, inhibition và lọc truy vấn.
- **Annotations** là nội dung mô tả dành cho con người. Chúng thường chứa tóm tắt, chi tiết triệu chứng, liên kết dashboard và runbook.

Ví dụ:

~~~yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          sum by (service) (
            rate(http_requests_total{service="checkout",status=~"5.."}[5m])
          )
          /
          sum by (service) (
            rate(http_requests_total{service="checkout"}[5m])
          ) > 0.02
        for: 2m
        labels:
          service: checkout
          team: payments
          environment: production
          severity: page
          runbook_id: OPS-RUN-042
        annotations:
          summary: "Tỷ lệ HTTP 5xx của checkout vượt ngưỡng"
          description: "Tỷ lệ lỗi hiện tại vượt 2% trong cửa sổ 5 phút."
          dashboard_url: "https://monitoring.example.invalid/d/checkout"
          runbook_url: "https://docs.example.invalid/runbooks/OPS-RUN-042"
~~~

Các URL trên chỉ là địa chỉ minh họa. Khi triển khai, thay chúng bằng liên kết đã được tổ chức quản lý và kiểm tra quyền truy cập.

Trong ví dụ:

- `service`, `team`, `environment`, `severity` là labels phục vụ nhận diện và định tuyến.
- `runbook_id` là mã ổn định để tra cứu đúng tài liệu xử lý.
- `summary`, `description`, `dashboard_url`, `runbook_url` là annotations phục vụ người nhận.

Không đưa đoạn mô tả dài vào labels. Nội dung thay đổi theo từng lần đánh giá, như giá trị metric hiện tại hoặc mô tả chứa timestamp, thường phù hợp với annotations hơn. Labels nên giữ tập giá trị ổn định và có số lượng biến thể được kiểm soát.

## 3. Thiết kế danh tính ổn định cho alert instance

Trong Prometheus, một alert instance được xác định bởi tên alert cùng tập labels của nó. Nếu label hoặc giá trị label thay đổi, hệ thống có thể xem đó là một alert instance khác. Vì vậy, metadata cần ổn định trong suốt vòng đời của cùng một điều kiện cảnh báo.

Một bộ labels cơ bản thường gồm:

| Label | Mục đích | Ví dụ |
|---|---|---|
| `service` | Dịch vụ chịu ảnh hưởng | `checkout` |
| `team` | Đội sở hữu và xử lý | `payments` |
| `environment` | Môi trường vận hành | `production` |
| `severity` | Mức phản ứng cần thiết | `page`, `ticket`, `warning` |
| `region` | Phạm vi địa lý nếu cần | `ap-southeast-1` |
| `cluster` | Cụm hạ tầng liên quan nếu cần | `prod-a` |
| `runbook_id` | Mã tài liệu xử lý ổn định | `OPS-RUN-042` |

Không phải cảnh báo nào cũng cần tất cả labels này. Chỉ giữ nhãn có ý nghĩa đối với nhận diện, định tuyến, grouping, inhibition hoặc điều tra. Một cảnh báo toàn service có thể không cần instance; một cảnh báo lỗi riêng một vùng cần giữ region để không che mất phạm vi.

### Tránh label gây cardinality cao hoặc identity churn

Không nên đưa các giá trị thay đổi liên tục vào labels:

- Request ID, trace ID hoặc transaction ID.
- User ID, email hoặc session ID.
- Timestamp chính xác hoặc giá trị metric hiện tại.
- Nội dung lỗi tự do.
- URL có query string thay đổi theo request.

Những giá trị này có thể tạo số lượng alert instance rất lớn, làm tăng tải hệ thống và khiến cùng một vấn đề bị tách thành nhiều cảnh báo. Nếu cần hiển thị chúng để điều tra, hãy đưa vào annotations, log hoặc trace được liên kết.

Tên alert nên mô tả điều kiện và đối tượng một cách ổn định, ví dụ `CheckoutHighErrorRatio` hoặc `PaymentsQueueBacklogGrowing`. Tránh tên quá chung như `Alert1`, `Problem` hoặc tên chứa số đo hiện tại.

## 4. Gắn owner rõ ràng và có cơ chế dự phòng

Label `team` nên chỉ tới đội chịu trách nhiệm xử lý dịch vụ hoặc thành phần. Đội sở hữu cần có lịch trực, kênh tiếp nhận và quy trình chuyển cấp đã được duy trì.

Khi chọn owner, hãy phân biệt:

- **Service owner:** đội chịu trách nhiệm về hành vi và chất lượng dịch vụ.
- **Platform owner:** đội quản lý nền tảng hoặc hạ tầng dùng chung.
- **Dependency owner:** đội sở hữu hệ thống phụ thuộc có thể gây ra triệu chứng.
- **Incident coordinator:** người điều phối khi sự cố cần nhiều đội phối hợp.

Một cảnh báo checkout có thể được định tuyến tới đội payments vì họ sở hữu chức năng thanh toán. Nếu bằng chứng chỉ ra lỗi DNS hoặc cụm Kubernetes dùng chung, đội platform có thể tham gia điều tra. Không nên gán owner chỉ dựa trên máy chủ đang phát metric; hãy gắn theo trách nhiệm hành động đầu tiên.

### Không để cảnh báo mất owner

Nếu label `team` thiếu hoặc không khớp route nào, Alertmanager có thể gửi cảnh báo về route mặc định. Cấu hình route mặc định cần có người hoặc nhóm tiếp nhận rõ ràng, chẳng hạn hàng đợi vận hành trung tâm. Cảnh báo rơi vào route mặc định nên được theo dõi để sửa metadata nguồn.

Quy tắc dự phòng cần xác định:

1. Route mặc định nào nhận cảnh báo thiếu owner?
2. Ai rà soát và phân công lại?
3. Sau bao lâu cần escalation nếu không có người nhận?
4. Làm sao phát hiện team label sai hoặc đội không còn lịch trực?

Không hard-code tên một cá nhân làm owner dài hạn. Lịch trực và nhóm chịu trách nhiệm có thể thay đổi; dùng team hoặc service ownership registry để phân giải người trực hiện tại.

## 5. Phân biệt severity, urgency và priority

Các tổ chức có thể đặt tên trường khác nhau, nhưng nên tách ba khái niệm:

- **Severity (mức độ nghiêm trọng):** mức tác động hoặc thiệt hại của tình huống đối với người dùng, dữ liệu, chức năng và SLO.
- **Urgency (mức khẩn cấp):** thời gian còn lại trước khi cần hành động để tránh tác động tăng lên.
- **Priority (thứ tự ưu tiên):** thứ tự xử lý khi so sánh nhiều công việc, thường kết hợp severity, urgency và nguồn lực.

Một lỗi có severity cao nhưng đã được giảm thiểu có thể không còn cần paging tức thời. Một cảnh báo severity trung bình nhưng đang tăng nhanh và sắp vượt ngưỡng SLO có thể cần xử lý gấp. Nếu chỉ có một label `severity`, hãy định nghĩa rõ nó điều khiển mức phản ứng nào; đừng dùng cùng một giá trị cho cả tác động và thời gian.

### Ví dụ mức phản ứng

| Mức | Ý nghĩa vận hành | Kênh thường dùng |
|---|---|---|
| `info` | Thông tin hữu ích, chưa cần điều tra ngay | Dashboard hoặc bản tin |
| `warning` | Có bất thường cần theo dõi hoặc điều tra trong giờ làm việc | Chat đội hoặc dashboard |
| `ticket` | Cần công việc có người nhận và deadline nhưng không cần đánh thức ngay | Ticket hoặc hàng đợi công việc |
| `page` | Cần người trực phản ứng trong thời gian ngắn vì tác động hoặc nguy cơ đáng kể | Paging tới lịch trực |
| `critical` | Tác động nghiêm trọng, thường cần quy trình ứng phó sự cố | Paging khẩn cấp và điều phối incident |

Đây là một quy ước minh họa. Có nơi dùng P1–P4 hoặc critical/high/medium/low. Điều quan trọng là có định nghĩa và hành động tương ứng cho từng mức.

### Xây ma trận severity theo tác động

Khi định nghĩa severity, xem xét:

- Số lượng người dùng hoặc tenant bị ảnh hưởng.
- Chức năng cốt lõi có còn sử dụng được không.
- Có mất dữ liệu, sai dữ liệu hoặc rủi ro bảo mật không.
- SLI/SLO nào đang suy giảm và ngân sách lỗi còn lại bao nhiêu.
- Tác động có đang lan rộng hoặc tăng nhanh không.
- Có biện pháp giảm thiểu an toàn nào đang khả dụng không.

Không dùng CPU 90% hoặc memory 85% làm severity cao theo mặc định. Cùng một mức tài nguyên có thể bình thường với workload batch nhưng nguy hiểm với dịch vụ latency-sensitive. Severity nên phản ánh tác động hoặc nguy cơ tới dịch vụ.

## 6. Gắn runbook ID và liên kết tài liệu xử lý

Runbook là hướng dẫn giúp người nhận bắt đầu điều tra và thực hiện hành động an toàn. Một cảnh báo cần tham chiếu tới tài liệu phù hợp với điều kiện cụ thể.

Nên có hai dạng tham chiếu:

- **Runbook ID:** mã ổn định, dễ tìm kiếm, có thể dùng trong hệ thống quản lý tài liệu hoặc ownership registry.
- **Runbook URL:** liên kết trực tiếp tới trang hướng dẫn, thuận tiện khi mở từ thông báo.

Mã runbook nên ổn định qua việc đổi tiêu đề hoặc di chuyển thư mục. URL có thể thay đổi theo hệ thống tài liệu; vì vậy nên có quy trình chuyển hướng hoặc kiểm tra liên kết khi di chuyển.

Một runbook tốt cho alert nên có:

1. Triệu chứng và ý nghĩa của cảnh báo.
2. Phạm vi dịch vụ, thành phần và mức tác động có thể gặp.
3. Dashboard, truy vấn và log cần kiểm tra.
4. Các bước xác minh ban đầu theo thứ tự.
5. Hành động giảm thiểu hoặc khôi phục đã được phê duyệt.
6. Điều kiện cần escalation và đội cần phối hợp.
7. Cách xác nhận phục hồi và đóng cảnh báo.
8. Người hoặc đội sở hữu tài liệu, ngày rà soát và phiên bản.

Không nên để runbook chỉ chứa một câu “kiểm tra dashboard”. Hãy chỉ rõ dashboard nào, panel nào, truy vấn nào và dấu hiệu nào quyết định bước tiếp theo.

### Metadata runbook trong alert

~~~yaml
labels:
  service: checkout
  team: payments
  severity: page
  runbook_id: OPS-RUN-042
annotations:
  summary: "Checkout có tỷ lệ lỗi cao"
  runbook_url: "https://docs.example.invalid/runbooks/OPS-RUN-042"
  dashboard_url: "https://monitoring.example.invalid/d/checkout"
~~~

Nếu tổ chức có nhiều phiên bản tài liệu, có thể đưa version hoặc revision vào annotation. Không nên tạo label mới cho từng lần sửa nội dung runbook nếu điều đó làm thay đổi danh tính alert instance mà không có lý do vận hành.

## 7. Kết hợp metadata với routing

Alertmanager thường chọn route dựa trên labels. Vì vậy, labels phải thống nhất với quy ước của cấu hình định tuyến.

Ví dụ cấu trúc route minh họa:

~~~yaml
route:
  receiver: operations-default
  group_by: [alertname, service, environment, severity]
  routes:
    - matchers:
        - team="payments"
        - severity="page"
      receiver: payments-oncall
    - matchers:
        - team="payments"
        - severity="ticket"
      receiver: payments-work-queue
    - matchers:
        - team="platform"
      receiver: platform-oncall
~~~

Đây là ví dụ khái niệm; cấu hình thực tế cần tuân theo phiên bản Alertmanager đang dùng. Route mặc định `operations-default` là đường dự phòng khi labels thiếu hoặc không khớp route cụ thể.

Khi thiết kế route:

- Dùng team và severity để chọn người nhận và kênh.
- Dùng service, environment, region hoặc cluster để xác định phạm vi.
- Dùng group_by để gộp những alert instance cần được xử lý cùng nhau.
- Kiểm tra thứ tự route và hành vi continue nếu một cảnh báo cần đi qua nhiều nhánh.
- Đảm bảo route mặc định có người chịu trách nhiệm.
- Có cơ chế escalation nếu không có acknowledgement theo thời hạn.

Đừng đưa mọi label vào group_by. Nếu group_by gồm instance, pod hoặc request path có nhiều giá trị, một sự cố có thể tạo hàng trăm nhóm thông báo. Chọn các trường thể hiện cùng một sự kiện vận hành, thường là alertname, service, environment và đôi khi region hoặc severity.

## 8. Ảnh hưởng của labels tới grouping và inhibition

Grouping gom nhiều alert instance có cùng các nhãn nhóm thành một thông báo. Inhibition có thể ngăn cảnh báo phụ khi một cảnh báo nguyên nhân đã hoạt động. Cả hai cơ chế đều phụ thuộc vào metadata ổn định.

Ví dụ, khi toàn bộ checkout mất kết nối tới database, nhiều alert về timeout, connection pool và query failure có thể cùng xuất hiện. Grouping theo service và environment giúp người trực nhận một nhóm thông báo có bối cảnh chung.

Một quy tắc inhibition có thể dùng alert cấp service làm source để tạm ngăn các cảnh báo phụ cùng service và environment. Cần bảo đảm:

- Source và target có labels khớp theo đúng phạm vi.
- Inhibition chỉ áp dụng khi có quan hệ nguyên nhân/phụ thuộc hợp lý.
- Cảnh báo độc lập hoặc có tác động khác không bị che.
- Metadata không thiếu hoặc đổi giá trị khiến inhibition không khớp.

Không dùng severity làm label duy nhất để nhóm mọi cảnh báo. Hai cảnh báo `page` có thể thuộc hai service và hai đội hoàn toàn khác nhau. Cũng không dùng runbook_id làm group key nếu các alert khác nhau cần được gộp theo cùng một sự kiện.

## 9. Những lỗi metadata thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Thiếu `team` | Cảnh báo rơi vào route mặc định hoặc không ai nhận | Kiểm tra owner bắt buộc trong CI và có default receiver |
| Sai `severity` | Paging quá mức hoặc không paging khi cần | Dùng enum được định nghĩa và kiểm tra schema |
| `team` không khớp tên route | Định tuyến sai hoặc rơi vào fallback | Dùng danh mục team chuẩn, không tự do viết tên |
| Runbook ID không tồn tại | Người trực không tìm được hướng dẫn | Kiểm tra mã tài liệu và liên kết định kỳ |
| URL runbook lỗi quyền hoặc đã di chuyển | Người trực không mở được tài liệu | Kiểm tra quyền truy cập và redirect |
| Đưa request ID vào label | Cardinality và số alert instance tăng mạnh | Đưa giá trị động vào annotation hoặc log |
| Label thay đổi liên tục | Alert instance bị thay danh tính, grouping không ổn định | Chỉ dùng metadata ổn định |
| Summary quá chung | Người nhận không biết triệu chứng | Nêu service, triệu chứng và điều kiện |
| Runbook không có bước xác minh | Hành động sai hoặc mất thời gian | Viết bước kiểm tra và tiêu chí quyết định cụ thể |

## 10. Kiểm tra chất lượng danh tính cảnh báo

Trước khi triển khai một rule, hãy kiểm tra metadata như một phần của chất lượng rule:

1. **Tên alert:** có mô tả rõ triệu chứng và phạm vi không?
2. **Owner:** có team hợp lệ và lịch trực hoặc hàng đợi nhận không?
3. **Severity:** giá trị có nằm trong danh mục cho phép và ánh xạ đúng kênh không?
4. **Service/environment:** có nhãn đủ để xác định phạm vi và tránh trộn production với staging không?
5. **Runbook ID:** mã có tồn tại, đúng cảnh báo và có người sở hữu không?
6. **Runbook URL:** liên kết có mở được từ môi trường của người trực không?
7. **Annotations:** summary và description có giải thích điều kiện, giá trị quan sát và bước đầu tiên không?
8. **Cardinality:** labels có chứa giá trị động hoặc thông tin nhạy cảm không?
9. **Grouping/inhibition:** metadata có tạo nhóm hợp lý và không che cảnh báo độc lập không?
10. **Fallback:** nếu team hoặc route thiếu, cảnh báo đi tới đâu và ai xử lý?

Có thể dùng schema validation, lint rule hoặc kiểm tra trong CI để bắt thiếu label, severity không hợp lệ và runbook ID không tồn tại trước khi triển khai. Với Prometheus, `promtool check rules` giúp kiểm tra cú pháp rule; nó không tự xác minh owner, URL hoặc chất lượng nội dung runbook. Những kiểm tra metadata cần được bổ sung bằng quy tắc riêng.

Sau triển khai, thử phát một alert mẫu cho từng severity và team. Xác nhận người nhận, nội dung, grouping, escalation và đường dẫn runbook hoạt động như dự kiến. Một rule hợp lệ về cú pháp vẫn có thể thất bại nếu receiver không tồn tại hoặc đội không còn trực.

## 11. Ví dụ hoàn chỉnh: cảnh báo queue của payments

Giả sử queue thanh toán tăng liên tục và tuổi tác vụ cũ nhất vượt ngưỡng. Người trực cần biết đội payments sở hữu cảnh báo, mức phản ứng là page và tài liệu xử lý liên quan tới backlog.

~~~yaml
groups:
  - name: payments-queue
    rules:
      - alert: PaymentsQueueBacklogGrowing
        expr: |
          max by (service) (
            queue_oldest_message_age_seconds{service="payments"}
          ) > 300
        for: 3m
        labels:
          service: payments
          team: payments
          environment: production
          severity: page
          runbook_id: OPS-RUN-057
        annotations:
          summary: "Tác vụ thanh toán đang chờ quá lâu"
          description: "Tuổi tác vụ cũ nhất vượt 300 giây trong ít nhất 3 phút."
          dashboard_url: "https://monitoring.example.invalid/d/payments-queue"
          runbook_url: "https://docs.example.invalid/runbooks/OPS-RUN-057"
~~~

Ngưỡng 300 giây và thời gian duy trì 3 phút chỉ là ví dụ. Cần chọn theo deadline nghiệp vụ và SLO xử lý tác vụ. Metadata cho biết service, team, environment, severity và runbook ID; annotations cho biết triệu chứng và các liên kết hỗ trợ.

Khi nhận alert, người trực có thể:

1. Mở dashboard để xem backlog, tuổi tác vụ và throughput.
2. Mở runbook OPS-RUN-057 để kiểm tra consumer, broker và lỗi phụ thuộc.
3. Xác minh tác vụ có đang tăng, bị retry hay bị dead-letter.
4. Thực hiện hành động giảm thiểu đã được runbook phê duyệt.
5. Escalate tới đội platform nếu có bằng chứng broker hoặc hạ tầng dùng chung gặp lỗi.
6. Xác nhận tuổi tác vụ giảm và throughput trở lại trước khi đóng cảnh báo.

## 12. Bài tập tự kiểm tra

Một alert về độ trễ API có metadata sau:

~~~yaml
labels:
  service: catalog
  severity: critical
  request_id: "req-7f91..."
annotations:
  summary: "Latency high"
  runbook_url: "https://docs.example.invalid/runbooks/old-catalog"
~~~

**Câu hỏi 1:** Metadata còn thiếu gì để định tuyến và xử lý?

**Đáp án:** Cần team owner, environment và runbook ID ổn định. Summary nên nêu rõ độ trễ, phạm vi và ngưỡng; description có thể nêu giá trị quan sát và cửa sổ.

**Câu hỏi 2:** Vì sao `request_id` không nên là label?

**Đáp án:** Request ID thay đổi theo từng request, tạo cardinality cao và làm mỗi sự kiện thành một alert instance riêng. Nếu cần truy vết, đưa ID vào annotation hoặc liên kết trace.

**Câu hỏi 3:** `critical` có chắc chắn đồng nghĩa với page không?

**Đáp án:** Không nếu tổ chức chưa định nghĩa mapping. Severity mô tả mức tác động; routing cần quy ước rõ giá trị nào gửi page, ticket hay dashboard. Nếu dùng critical để paging, phải có tiêu chí tác động cụ thể.

**Câu hỏi 4:** Runbook URL cũ nhưng runbook ID vẫn hợp lệ thì xử lý thế nào?

**Đáp án:** Cập nhật URL hoặc tạo redirect, kiểm tra quyền truy cập và giữ mã ID ổn định để người trực vẫn tra cứu được tài liệu đúng.

## Ghi nhớ

Danh tính cảnh báo phải giúp xác định điều gì xảy ra, dịch vụ nào bị ảnh hưởng, đội nào sở hữu, cần phản ứng nhanh đến đâu và runbook nào hướng dẫn xử lý. Dùng labels ổn định cho owner, service, environment, severity và các khóa định tuyến; dùng annotations cho triệu chứng, dashboard và liên kết runbook. Định nghĩa rõ severity và hành động tương ứng, giữ fallback route có người tiếp nhận, tránh label động gây cardinality cao, và kiểm tra metadata cùng runbook trước khi paging.
