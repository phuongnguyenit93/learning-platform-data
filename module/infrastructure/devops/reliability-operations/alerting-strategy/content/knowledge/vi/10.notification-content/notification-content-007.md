# Thiết kế mẫu thông báo phù hợp điện thoại và kênh trò chuyện

Một cảnh báo có thể được phát hiện đúng nhưng vẫn thất bại trong vận hành nếu người nhận không hiểu nhanh chuyện gì đang xảy ra hoặc cần làm gì. Người trực thường đọc page trên màn hình khóa, đồng hồ hoặc điện thoại khi đang di chuyển. Trong khi đó, kênh trò chuyện có thể hiển thị nhiều thông tin hơn, nhưng người nhận vẫn cần nhận ra mức độ nghiêm trọng, phạm vi ảnh hưởng và bước hành động đầu tiên mà không phải đọc một đoạn văn dài.

Trong `DEVOPS_ALERTING_STRATEGY`, nội dung thông báo là một phần của đường truyền cảnh báo. Mẫu thông báo cần giữ đúng ngữ cảnh từ SLI/SLO, dịch vụ và phạm vi tác động, đồng thời thích ứng với giới hạn của từng kênh. Bài học này hướng dẫn thiết kế nội dung cho push notification, SMS và chat; tổ chức thông tin theo thứ tự ưu tiên; xây template; và kiểm thử thông báo trên thiết bị thực tế.

## 1. Bắt đầu từ quyết định người nhận cần đưa ra

Trước khi viết nội dung, hãy xác định người nhận cần làm gì sau khi đọc thông báo. Page thường yêu cầu xác nhận và giảm thiểu tác động ngay. Ticket hoặc cảnh báo theo dõi yêu cầu xem xét, giao owner và hoàn thành theo thời hạn. Một thông báo chỉ nói “metric vượt ngưỡng” mà không chỉ ra tác động hay hành động sẽ buộc người trực tự tìm ngữ cảnh ở nhiều nơi.

Mỗi thông báo quan trọng nên trả lời các câu hỏi theo thứ tự:

1. **Điều gì đang xảy ra?** Tên cảnh báo và triệu chứng chính.
2. **Dịch vụ nào và ở đâu?** Service, environment, region hoặc route group bị ảnh hưởng.
3. **Mức độ khẩn cấp ra sao?** Page, warning hay ticket; có cần phản ứng ngay không?
4. **Tác động là gì?** SLI/SLO, tỷ lệ lỗi, độ trễ, lượng request hoặc luồng nghiệp vụ bị ảnh hưởng.
5. **Cần làm gì đầu tiên?** Xác minh tác động, kiểm tra dashboard hoặc thực hiện bước giảm thiểu trong runbook.
6. **Ai chịu trách nhiệm và xem thêm ở đâu?** Đội trực, owner, runbook và dashboard.

Không phải mọi kênh đều cần hiển thị toàn bộ các trường này ngay lập tức. Điện thoại cần phần tóm tắt ngắn nhất có thể; chat có thể trình bày chi tiết theo từng khối. Tuy vậy, các kênh phải thống nhất về ý nghĩa của alertname, severity, service, trạng thái và hành động.

## 2. Sắp xếp nội dung theo mức độ ưu tiên

Một mẫu thông báo hiệu quả thường có ba lớp:

- **Lớp nhận biết:** trạng thái, mức độ và tên sự cố. Đây là phần người nhận nhìn thấy đầu tiên.
- **Lớp quyết định:** dịch vụ/vùng, tác động đo được và hành động đầu tiên.
- **Lớp điều tra:** dashboard, runbook, log/trace và metadata bổ sung.

Ví dụ nội dung nhận biết tốt:

```text
[PAGE] Checkout lỗi thanh toán tại ap-southeast-1
```

Ví dụ ít hữu ích:

```text
Alert firing: CheckoutHighErrorRate
```

Ví dụ thứ hai chỉ cho biết rule đang firing. Người nhận vẫn phải tự tìm dịch vụ, phạm vi và mức độ. Tên alert kỹ thuật có thể được giữ ở dòng phụ hoặc metadata để tìm kiếm.

Hãy đặt thông tin quan trọng nhất ở đầu tiêu đề và phần đầu nội dung. Một số thiết bị hoặc ứng dụng cắt bớt nội dung dài; đừng đặt mức độ khẩn cấp, tên dịch vụ hoặc hành động ở cuối thông báo.

## 3. Thiết kế cho push notification và màn hình điện thoại

Push notification thường chỉ hiển thị một tiêu đề và một vài dòng nội dung. Người nhận có thể xem từ màn hình khóa, nơi diện tích hiển thị nhỏ và nội dung có thể bị ẩn theo cài đặt riêng tư. Vì vậy:

- Tiêu đề nêu mức độ và dịch vụ hoặc triệu chứng chính.
- Dòng đầu tiên nêu vùng/luồng bị ảnh hưởng và chỉ số quan trọng.
- Dùng câu ngắn, động từ rõ và một hành động đầu tiên.
- Đặt liên kết runbook hoặc dashboard ở phần mở rộng nếu kênh hỗ trợ.
- Không yêu cầu người nhận nhớ mã alert hoặc tự tra cứu tên metric mới hiểu được vấn đề.
- Không dựa hoàn toàn vào màu sắc, biểu tượng hoặc emoji để truyền đạt mức độ.

Ví dụ push cho page:

```text
Tiêu đề: [PAGE] Checkout lỗi thanh toán
Nội dung: 5xx đạt 8,2% tại ap-southeast-1 trong 5 phút. Xác nhận tác động và mở runbook Checkout Fast Burn.
```

Ví dụ push cho cảnh báo theo dõi:

```text
Tiêu đề: [WARNING] Checkout tiêu thụ error budget
Nội dung: Burn rate 3,2x trong 2 giờ. Tạo kế hoạch điều tra trong giờ làm việc; xem dashboard SLO.
```

Thông tin về người dùng, giao dịch hoặc nội dung lỗi có thể nhạy cảm khi hiển thị trên màn hình khóa. Chỉ đưa dữ liệu tối thiểu cần thiết; yêu cầu xác thực để xem log, trace hoặc chi tiết incident.

## 4. Thiết kế SMS và nội dung văn bản thuần

SMS có giới hạn độ dài và có thể bị chia thành nhiều phần khi vượt giới hạn của nhà cung cấp hoặc bảng mã ký tự. Tiếng Việt có dấu có thể dùng mã hóa khác với GSM-7, khiến số ký tự mỗi phần thấp hơn. Do đó, không nên dựa vào một giới hạn ký tự duy nhất cho mọi nhà mạng và gateway.

Với SMS:

- Đặt mức độ, dịch vụ và triệu chứng ở đầu.
- Dùng từ viết tắt đã được đội thống nhất; tránh viết tắt nội bộ khó hiểu với người trực.
- Giữ một URL ngắn, ổn định và an toàn nếu thực sự cần liên kết.
- Không gửi toàn bộ stack trace, danh sách instance hoặc payload.
- Bảo đảm thông báo vẫn hiểu được nếu URL bị cắt hoặc người nhận không mở được liên kết.
- Kiểm tra cách hiển thị tiếng Việt, độ dài thực tế và nội dung bị chia đoạn qua gateway.

Ví dụ:

```text
[PAGE] Checkout: lỗi 5xx 8,2% tại ap-southeast-1/5m. Xác minh tác động, mở runbook: ops.example/r/checkout
```

Với kênh văn bản thuần khác, giữ cấu trúc giống push nhưng dùng nhãn trường rõ ràng như `Dịch vụ`, `Phạm vi`, `Tác động`, `Hành động` để người nhận có thể quét nhanh.

## 5. Thiết kế thông báo trong kênh trò chuyện

Kênh chat như Slack, Microsoft Teams hoặc công cụ tương tự có thể hiển thị tiêu đề, trường dữ liệu, liên kết và nút thao tác. Dù có nhiều không gian hơn, không nên biến thông báo thành bản dump của toàn bộ labels hoặc annotations.

Một cấu trúc chat dễ quét gồm:

1. **Header:** trạng thái và tên cảnh báo.
2. **Tóm tắt:** dịch vụ, môi trường, vùng và mức độ.
3. **Tác động:** chỉ số hiện tại, ngưỡng và cửa sổ đánh giá.
4. **Hành động:** bước đầu tiên hoặc yêu cầu xác nhận.
5. **Liên kết:** runbook, dashboard và incident/ticket.
6. **Ngữ cảnh nhóm:** các alert liên quan, số lượng firing/resolved và thời điểm bắt đầu.

Ví dụ thông báo chat cho page:

```text
🚨 PAGE — CheckoutHighErrorRate

Dịch vụ: checkout (production)
Phạm vi: ap-southeast-1 / payment
Tác động: HTTP 5xx = 8,2% (ngưỡng 2%) trong 5 phút
Bắt đầu: 10:24 ICT

Hành động đầu tiên:
1. Xác nhận tỷ lệ lỗi và traffic trên dashboard SLO.
2. Kiểm tra dependency payment gateway và lần triển khai gần nhất.
3. Thực hiện bước giảm thiểu theo runbook.

Owner: Payments on-call
Runbook: https://ops.example/runbooks/checkout/high-error-rate
Dashboard: https://metrics.example/d/checkout-slo
Incident: https://incidents.example/INC-2048
```

Ví dụ ticket theo dõi:

```text
🟡 WARNING — CheckoutSLOSlowBurn

Dịch vụ: checkout (production)
Tác động: burn rate 3,2x trong 1 ngày; chưa có page condition
Xu hướng: error budget giảm nhanh hơn kế hoạch

Việc cần làm: điều tra nguyên nhân, kiểm tra latency theo route và đề xuất biện pháp.
Owner: Payments team
Hạn xử lý: theo SLA ticket ưu tiên cao
Ticket: https://issues.example/OPS-582
Dashboard: https://metrics.example/d/checkout-slo
```

Khi một nhóm có nhiều alert, hãy hiển thị số lượng và các phạm vi quan trọng trước. Nếu liệt kê từng alert, giới hạn số dòng đầu tiên và cung cấp liên kết tới trang chi tiết cho phần còn lại.

## 6. Phân biệt page, warning và resolved

Trạng thái phải thể hiện rõ bằng từ ngữ, không chỉ bằng màu hoặc biểu tượng:

| Trạng thái | Cách thể hiện | Ý nghĩa với người nhận |
|---|---|---|
| Page / critical firing | `[PAGE]` hoặc `CẦN PHẢN ỨNG NGAY` | Xác nhận và hành động theo quy trình trực |
| Warning firing | `[WARNING]` hoặc `CẦN THEO DÕI` | Điều tra hoặc tạo công việc theo thời hạn |
| Ticket created/updated | `[TICKET]` | Có công việc cần owner và hạn hoàn thành |
| Resolved | `[RESOLVED]` hoặc `ĐÃ PHỤC HỒI` | Điều kiện cảnh báo đã hết; kiểm tra trạng thái incident nếu còn việc hậu kiểm |
| Silenced / inhibited | Hiển thị trong giao diện quản lý alert nếu cần | Thông báo đang bị tạm ngừng hoặc bị quy tắc inhibition chặn |

Không gửi một thông báo resolved với nội dung giống hệt firing mà không nói rõ dịch vụ đã phục hồi. Nếu một alert được giải quyết nhưng incident vẫn đang mở, nội dung cần phân biệt trạng thái metric với trạng thái incident.

## 7. Template cho Alertmanager

Alertmanager cung cấp dữ liệu của notification group cho template. Các trường thường dùng gồm `.Status`, `.CommonLabels`, `.CommonAnnotations`, `.Alerts.Firing`, `.Alerts.Resolved`, `.GroupLabels` và thông tin thời gian của từng alert. Template cần phù hợp với receiver và cách receiver hiển thị nội dung.

Ví dụ template văn bản thuần cho thông báo chat:

```gotemplate
{{ define "ops.chat.message" -}}
{{- if eq .Status "firing" -}}
[FIRING]
{{- else -}}
[RESOLVED]
{{- end }} {{ .CommonLabels.alertname }}

Dịch vụ: {{ .CommonLabels.service }}
Môi trường: {{ .CommonLabels.environment }}
Mức độ: {{ .CommonLabels.severity }}
{{- if .CommonLabels.region }}
Vùng: {{ .CommonLabels.region }}
{{- end }}

{{- if .CommonAnnotations.summary }}
Tóm tắt: {{ .CommonAnnotations.summary }}
{{- end }}
{{- if .CommonAnnotations.description }}
Chi tiết: {{ .CommonAnnotations.description }}
{{- end }}
{{- if .CommonAnnotations.runbook }}
Runbook: {{ .CommonAnnotations.runbook }}
{{- end }}

Firing: {{ len .Alerts.Firing }} | Resolved: {{ len .Alerts.Resolved }}
{{- range .Alerts.Firing }}
- Bắt đầu: {{ .StartsAt }}
  {{- if .Annotations.summary }} {{ .Annotations.summary }}{{ end }}
{{- end }}
{{- end }}
```

Ví dụ này giả định notification group chứa các alert có chung `service`, `environment` và `severity`; nếu group chứa nhiều giá trị khác nhau, các trường đó có thể không xuất hiện trong `.CommonLabels`. Hãy cấu hình `group_by` phù hợp hoặc duyệt từng alert để hiển thị label riêng. Các template function và field cần được kiểm tra theo phiên bản Alertmanager đang chạy.

Receiver cụ thể có thể yêu cầu một trường `title`, `text`, `message` hoặc payload JSON riêng. Tách template nội dung khỏi cấu hình receiver giúp tái sử dụng cùng ngữ nghĩa cho chat và văn bản thuần, nhưng vẫn cho phép định dạng phù hợp với từng tích hợp.

## 8. Giữ thông báo nhóm dễ đọc

Alertmanager grouping giúp gom nhiều alert cùng sự cố vào một notification group. Nội dung template nên phân biệt dữ liệu chung với dữ liệu riêng từng alert:

- `.CommonLabels` và `.CommonAnnotations` chỉ chứa các giá trị chung của tất cả alert trong nhóm.
- `.GroupLabels` mô tả các label dùng để tạo nhóm.
- `.Alerts.Firing` chứa alert đang firing trong nhóm.
- `.Alerts.Resolved` chứa alert đã resolved được gửi trong notification.

Ví dụ nếu `group_by` là `[alertname, service, region]`, một thông báo có thể tóm tắt nhiều instance/pod trong cùng service và region. Nếu bỏ `region`, một notification có thể bao gồm nhiều vùng; template cần liệt kê region theo từng alert để không che mất phạm vi tác động.

Không lặp lại toàn bộ phần tóm tắt chung cho từng alert. Đưa thông tin chung lên đầu, sau đó liệt kê các alert khác biệt như route, instance hoặc error class. Nếu nhóm quá lớn, hiển thị số lượng, một số mục tiêu biểu và liên kết tới giao diện alert chi tiết.

## 9. Dùng thời gian và múi giờ rõ ràng

Thông báo cần giúp người trực xác định sự cố bắt đầu lúc nào và đã kéo dài bao lâu. Hãy thống nhất cách hiển thị:

- Dùng timestamp có múi giờ hoặc ghi rõ timezone, ví dụ `10:24 ICT (UTC+7)`.
- Nếu đội trực phân tán nhiều quốc gia, ưu tiên ISO 8601 hoặc hiển thị cả UTC và múi giờ địa phương theo lịch trực.
- Phân biệt `startsAt` của alert với thời điểm notification được gửi.
- Khi hiển thị thời lượng, ghi rõ đơn vị như `12 phút` hoặc `1 giờ 5 phút`.
- Tránh đưa thời gian hiện tại vào label; thời gian thuộc nội dung hoặc trường timestamp.

Không giả định mọi người nhận đều ở cùng timezone. Nếu công cụ trực có thể hiển thị thời gian theo timezone của người dùng, hãy giữ timestamp gốc có offset để hệ thống chuyển đổi chính xác.

## 10. Đặt liên kết đúng nơi và đúng phạm vi

Một thông báo tốt không cần nhúng toàn bộ dữ liệu điều tra. Nó cần đưa người nhận tới đúng nguồn:

- **Runbook:** bước xác minh và giảm thiểu đầu tiên.
- **Dashboard SLI/SLO:** metric, error budget, traffic và latency trong khoảng thời gian phù hợp.
- **Log/trace query:** bộ lọc theo service, region, route group và thời gian.
- **Incident hoặc ticket:** nơi ghi nhận owner, cập nhật và quyết định.
- **Lịch trực:** xác định đội/người chịu trách nhiệm hiện tại nếu chính sách cho phép.

Liên kết nên mở đúng service, region và khoảng thời gian của alert. Tránh link chung tới trang chủ monitoring khiến người trực phải tự chọn lại bộ lọc. Không đưa token, mật khẩu hoặc thông tin xác thực vào URL. Tôn trọng quyền truy cập của người nhận; một link không có quyền xem sẽ làm chậm phản ứng.

## 11. Nội dung an toàn và bảo vệ dữ liệu

Thông báo thường được chuyển tiếp, lưu trong chat hoặc hiển thị trên màn hình khóa. Hãy chỉ gửi dữ liệu cần thiết cho hành động:

- Không gửi access token, API key, mật khẩu, cookie hoặc header xác thực.
- Không đưa payload request, thông tin thanh toán hoặc dữ liệu cá nhân vào push/chat.
- Không đưa toàn bộ stack trace hoặc câu lỗi chứa ID động vào tiêu đề.
- Dùng `error_class` ổn định thay cho nội dung exception tự do.
- Dùng liên kết tới log/trace có kiểm soát truy cập khi cần điều tra chi tiết.
- Kiểm tra xem receiver bên ngoài có lưu trữ nội dung theo chính sách dữ liệu của tổ chức hay không.

Nếu phải che thông tin nhạy cảm, hãy thực hiện ở nguồn hoặc lớp xử lý notification trước khi gửi ra kênh. Không dựa vào việc người nhận sẽ không chuyển tiếp tin nhắn.

## 12. Khả năng đọc, khả năng truy cập và bản địa hóa

Thông báo cần đọc được trên màn hình nhỏ và không phụ thuộc cách hiển thị của một ứng dụng:

- Dùng tiêu đề ngắn, nhãn trường rõ và câu chủ động.
- Không dùng màu đỏ/vàng/xanh làm tín hiệu duy nhất; ghi rõ `PAGE`, `WARNING` hoặc `RESOLVED`.
- Emoji chỉ là tín hiệu phụ; nội dung phải hiểu được khi emoji không hiển thị.
- Tránh chữ in hoa toàn bộ và chuỗi viết tắt không giải thích.
- Dùng cùng thuật ngữ cho service, region, error budget, burn rate và runbook trong mọi kênh.
- Giữ tiếng Việt tự nhiên, nhưng không dịch tên metric, label hoặc alertname cần tra cứu kỹ thuật.
- Kiểm tra font, dấu tiếng Việt, xuống dòng và link trên ứng dụng điện thoại.

Nếu tổ chức có đội trực đa ngôn ngữ, có thể tạo phiên bản thông báo theo locale, nhưng các trường máy đọc như `alertname`, `service`, `severity` và label định tuyến cần giữ nguyên giá trị chuẩn.

## 13. Không để thông báo lặp làm mất tín hiệu

Nội dung tốt vẫn gây mệt mỏi nếu cùng một sự cố gửi quá nhiều lần. Kết hợp nội dung với cấu hình grouping và nhịp gửi:

- Dùng `group_by` để gom alert có cùng phạm vi và nguyên nhân vận hành.
- Chọn `group_wait` đủ để các alert liên quan cùng xuất hiện trong thông báo đầu tiên, nhưng không trì hoãn page quá lâu.
- Dùng `group_interval` để gửi cập nhật khi nhóm thay đổi.
- Dùng `repeat_interval` để nhắc lại alert vẫn firing theo chính sách.
- Dùng inhibition có phạm vi rõ để giảm thông báo phụ khi alert cấp cao hơn đã giải thích sự cố.
- Dùng silence có thời hạn và owner; thông báo hoặc giao diện cần cho biết alert đang bị silence khi điều đó ảnh hưởng quyết định trực.

Không dùng việc rút ngắn nội dung để che giấu alert spam. Nếu một nhóm có hàng trăm alert instance, hãy kiểm tra label identity, grouping và chất lượng rule. Thông báo cần tóm tắt đúng quy mô thay vì lặp cùng một câu hàng trăm lần.

## 14. Ví dụ cấu hình route theo kênh

Ví dụ Alertmanager route tách page và cảnh báo theo dõi:

```yaml
route:
  receiver: chat-default
  group_by: [alertname, service, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - severity="page"
      receiver: mobile-oncall
      group_wait: 10s
      repeat_interval: 30m
    - matchers:
        - severity="warning"
      receiver: chat-operations
      repeat_interval: 8h
```

`mobile-oncall`, `chat-operations` và `chat-default` là tên receiver minh họa; mỗi receiver cần được cấu hình tích hợp thực tế. Chính sách lặp lại cần phù hợp với công cụ paging và quy trình acknowledgement. Không phải mọi receiver đều hỗ trợ cùng field hoặc cùng định dạng nội dung.

Nếu một alert cần gửi đồng thời tới nhiều kênh, cấu hình route hoặc hệ thống điều phối cần bảo đảm cùng một alert không tạo nhiều incident trùng nhau. Hãy xác định kênh nào dùng để đánh thức, kênh nào dùng để lưu ngữ cảnh và kênh nào dùng để trao đổi điều tra.

## 15. Kiểm thử thông báo trên thiết bị và kênh thực tế

Kiểm thử template trong editor là chưa đủ. Hãy gửi thử qua receiver staging tới các thiết bị và kênh mà đội trực thực sự dùng.

Các trường hợp tối thiểu:

1. Page có tiêu đề dài: thông tin mức độ và service vẫn xuất hiện khi bị cắt.
2. Nội dung tiếng Việt có dấu: push, SMS và chat hiển thị đúng font, dấu và xuống dòng.
3. Nội dung SMS vượt giới hạn: kiểm tra cách chia đoạn, bảng mã và chi phí gửi.
4. Alert group có nhiều region: thông báo vẫn nêu rõ vùng của từng alert.
5. Alert resolved: trạng thái phục hồi được thể hiện rõ và không nhầm với incident đã đóng.
6. Notification group thiếu một common label: template không hiển thị nội dung sai hoặc trường rỗng gây hiểu nhầm.
7. Link runbook/dashboard: mở đúng bộ lọc và người nhận có quyền truy cập.
8. Màn hình khóa: không lộ request payload, ID nhạy cảm hoặc thông tin xác thực.
9. Kênh chat không hỗ trợ block/format: plain-text fallback vẫn đọc được.
10. Receiver lỗi hoặc timeout: retry, trạng thái giao nhận và cảnh báo lỗi notification được quan sát.
11. Alert lặp lại hoặc nhóm thay đổi: người nhận phân biệt được page mới, cập nhật và nhắc lại.
12. Người trực acknowledgement: xác nhận được alert/incident theo đúng quy trình và có dấu vết.

Nên lưu ảnh chụp hoặc bản ghi của thông báo thử nghiệm để review với người trực. Kiểm tra cả iOS/Android nếu tổ chức dùng nhiều loại thiết bị, vì độ dài preview và cách hiển thị có thể khác nhau.

## 16. Danh sách kiểm tra trước khi phát hành template

Với mỗi kênh thông báo, hãy xác nhận:

- Tiêu đề có nêu trạng thái, mức độ và dịch vụ/triệu chứng không?
- Phần preview có đủ thông tin để người nhận quyết định hành động không?
- Phạm vi service, environment, region hoặc route group có rõ ràng không?
- Tác động có giá trị đo, ngưỡng, cửa sổ và đơn vị phù hợp không?
- Page có hành động đầu tiên, owner và runbook không?
- Ticket có owner, ưu tiên, hạn xử lý và liên kết issue không?
- Resolved có phân biệt rõ với incident đã đóng không?
- Grouped notification có phân biệt common fields và từng alert không?
- Thời gian có timezone; link có đúng phạm vi và không chứa secret không?
- Nội dung có bảo vệ dữ liệu, đọc được trên điện thoại và có plain-text fallback không?
- Template đã được gửi thử qua receiver và thiết bị thật chưa?
- Repeat, grouping, inhibition và acknowledgement có hành vi phù hợp không?

Thiết kế mẫu thông báo phù hợp điện thoại và kênh trò chuyện giúp người trực nắm được sự cố trong vài giây đầu, hiểu phạm vi và biết bước hành động tiếp theo. Khi nội dung được sắp xếp theo mức độ ưu tiên, rút gọn đúng cho từng kênh, giữ ngữ cảnh nhóm và bảo vệ dữ liệu, thông báo trở thành một phần đáng tin cậy của quy trình xử lý sự cố.
