# Giảm mệt mỏi do cảnh báo và bảo vệ khả năng tập trung

Cảnh báo giúp đội vận hành phát hiện sự cố sớm, nhưng mỗi lần page cũng ngắt quãng công việc, buộc người nhận chuyển ngữ cảnh và tiêu tốn sự chú ý. Khi có quá nhiều cảnh báo lặp, ít tác động hoặc không kèm hành động rõ ràng, người trực dần khó phân biệt tín hiệu quan trọng. Đây là mệt mỏi do cảnh báo (alert fatigue): số lượng và chất lượng thông báo khiến con người giảm khả năng phản ứng đúng lúc, kể cả khi sự cố nghiêm trọng thực sự xảy ra.

Trong **DEVOPS_ALERTING_STRATEGY**, cảnh báo cần phản ánh sức khỏe dịch vụ, SLO và tác động tới người dùng. Giảm mệt mỏi không đơn thuần là giảm số thông báo; mục tiêu là để mỗi lần gián đoạn đều có lý do, người nhận phù hợp và bước hành động cụ thể. Bài này trình bày cách đánh giá chất lượng alert, phân biệt page với ticket và tín hiệu quan sát, giảm trùng lặp, thiết kế lịch trực bền vững, bảo vệ thời gian tập trung và cải tiến dựa trên dữ liệu vận hành.

## 1. Mệt mỏi do cảnh báo ảnh hưởng đến khả năng vận hành

Một thông báo chen ngang có chi phí lớn hơn thời gian đọc nó. Người nhận phải dừng công việc hiện tại, hiểu ngữ cảnh mới, quyết định có cần phản hồi hay không, rồi quay lại nhiệm vụ trước đó. Nếu điều này xảy ra liên tục, thời gian tập trung bị chia nhỏ và các công việc cần suy nghĩ sâu khó hoàn thành.

Mệt mỏi do cảnh báo thường biểu hiện qua:

- Người trực nhận nhiều page nhưng phần lớn không cần hành động ngay.
- Cùng một sự cố tạo nhiều alert gần như giống nhau từ nhiều thành phần.
- Alert lặp lại sau khi đã acknowledge hoặc trong lúc incident đang được xử lý.
- Người nhận trì hoãn, bỏ qua hoặc tắt thông báo vì không tin tín hiệu.
- Thời gian acknowledge và engagement tăng dần.
- Page ngoài giờ thường xuyên làm gián đoạn giấc ngủ hoặc thời gian nghỉ.
- Đội vận hành dành nhiều thời gian xử lý notification thay vì khắc phục nguyên nhân.

Hệ quả không chỉ là sự khó chịu của người trực. Khi tín hiệu quan trọng bị chìm trong nhiễu, sự cố ảnh hưởng người dùng có thể được phát hiện hoặc xử lý muộn. Một chính sách cảnh báo tốt phải bảo vệ cả độ tin cậy dịch vụ lẫn khả năng chú ý của con người.

## 2. Một page tốt phải dẫn đến hành động

Không phải mọi bất thường đều cần đánh thức người trực. Một page chỉ nên phát ra khi có người cần hành động trong thời gian ngắn để ngăn tác động tiếp tục hoặc giảm thiểu sự cố.

Trước khi tạo page, hãy kiểm tra:

1. **Có tác động hoặc nguy cơ đáng kể không?** Người dùng, hành trình nghiệp vụ, dữ liệu hay SLO có đang bị ảnh hưởng?
2. **Có cần hành động ngay không?** Nếu chờ đến giờ làm việc, hậu quả có tăng lên hoặc vượt thời hạn chấp nhận không?
3. **Người nhận có thể làm gì?** Có bước điều tra hoặc giảm thiểu cụ thể trong runbook không?
4. **Đúng người nhận chưa?** Alert có owner và receiver phù hợp không?
5. **Thông tin có đủ không?** Payload có service, environment, phạm vi, tín hiệu, thời điểm và liên kết cần thiết không?
6. **Có alert khác đại diện cùng vấn đề không?** Nếu có, grouping hoặc inhibition có thể giảm thông báo trùng không?

Nếu không có hành động tức thời, alert thường phù hợp hơn với ticket, dashboard hoặc log. Một page không có owner, không có runbook và không giải thích điều gì cần làm là dấu hiệu cần sửa thiết kế.

## 3. Phân biệt page, ticket và tín hiệu quan sát

Một hệ thống quan sát nên có nhiều mức thông tin. Nếu tất cả metric vượt ngưỡng đều page, đội trực sẽ nhận quá nhiều gián đoạn.

| Loại | Mục đích | Thời điểm phản hồi | Kênh thường dùng |
|---|---|---|---|
| Page | Yêu cầu người trực hành động ngay | Theo mục tiêu phản hồi on-call, kể cả ngoài giờ | Paging service, cuộc gọi hoặc push khẩn |
| Ticket | Yêu cầu điều tra hoặc khắc phục có thời hạn nhưng có thể trì hoãn | Trong ca làm việc hoặc theo SLA ticket | Issue tracker, queue của đội |
| Dashboard/event | Cung cấp ngữ cảnh và xu hướng để theo dõi | Khi người vận hành chủ động xem | Dashboard, log, event stream |
| Informational notification | Thông báo thay đổi hoặc trạng thái hữu ích | Không yêu cầu ngắt công việc | Chat channel hoặc digest |

Ví dụ:

- Checkout trả lỗi 5xx trên diện rộng và SLO burn nhanh: page đội on-call.
- Một node có CPU cao nhưng dịch vụ vẫn đủ capacity, chưa ảnh hưởng SLI: ticket hoặc dashboard.
- Dung lượng đĩa còn nhiều ngày mới chạm ngưỡng và có quy trình mở rộng tự động: ticket theo dõi, không page ngay.
- Một deployment hoàn tất thành công: event hoặc thông báo thông thường.

Phân loại cần dựa trên tác động, urgency và thời gian còn lại để hành động, không dựa riêng vào tên metric hoặc thời điểm ngày/đêm.

## 4. Dùng SLO và tác động người dùng để ưu tiên tín hiệu

SLO giúp phân biệt một biến động kỹ thuật với suy giảm chất lượng mà người dùng thực sự cảm nhận. Thay vì page khi một metric hạ tầng bất thường, có thể page khi SLI cho thấy dịch vụ vi phạm mục tiêu với tốc độ đáng kể.

Ví dụ, với SLO 99,9% request thành công trong cửa sổ 30 ngày, error budget là 0,1%. Burn rate so sánh tỷ lệ lỗi quan sát với tỷ lệ lỗi được phép. Khi burn rate cao trên cả cửa sổ ngắn và dài, dịch vụ có thể đang tiêu thụ budget quá nhanh và cần phản ứng ngay.

Một chính sách minh họa:

| Tín hiệu | Hành động |
|---|---|
| Fast burn, tác động production rõ và traffic đủ lớn | Page on-call |
| SLI suy giảm kéo dài nhưng budget chưa bị tiêu thụ nhanh | Ticket ưu tiên, theo dõi xu hướng |
| Metric hạ tầng bất thường nhưng SLI và capacity vẫn ổn định | Dashboard hoặc ticket |
| No data trên pipeline giám sát quan trọng | Alert riêng cho telemetry; page nếu mất khả năng phát hiện sự cố nghiêm trọng |
| Một spike ngắn trên lưu lượng rất thấp | Xác minh volume và cửa sổ trước khi page |

Không nên dùng một ngưỡng burn rate cho mọi dịch vụ. Mục tiêu SLO, criticality, traffic, thời gian phản hồi và khả năng giảm thiểu đều ảnh hưởng đến chính sách. SLO cũng không thay thế các cảnh báo an toàn khác như mất dữ liệu, cạn capacity hoặc lỗi bảo mật; chúng cần tiêu chí phản ứng riêng.

## 5. Thiết kế alert có tín hiệu tốt

Một alert có chất lượng thường có các đặc điểm:

- **Có ý nghĩa:** biểu thị một triệu chứng hoặc nguy cơ cần theo dõi.
- **Có thể hành động:** người nhận biết bước tiếp theo.
- **Có owner:** xác định đội chịu trách nhiệm.
- **Có ngưỡng và thời gian hợp lý:** tránh phản ứng với dao động bình thường.
- **Có ngữ cảnh:** liên kết dashboard, runbook, service và phạm vi ảnh hưởng.
- **Có vòng đời rõ:** firing, acknowledge, resolved và repeat không tạo nhiễu không cần thiết.
- **Có kiểm thử:** đã thử cả tình huống bình thường, sự cố và dữ liệu thiếu.

Một alert rule ví dụ:

~~~yaml
groups:
  - name: checkout-slo-alerts
    rules:
      - alert: CheckoutErrorBudgetFastBurn
        expr: |
          (
            service:error_ratio:rate1h{service="checkout"} / 0.001 > 14.4
          )
          and on (service)
          (
            service:error_ratio:rate5m{service="checkout"} / 0.001 > 14.4
          )
        for: 1m
        labels:
          service: checkout
          team: commerce-platform
          severity: page
        annotations:
          summary: "Checkout đang tiêu thụ error budget quá nhanh"
          description: "Kiểm tra error ratio, request volume và dependency trong dashboard."
          runbook_url: "https://runbooks.example/checkout/error-budget"
          dashboard_url: "https://monitoring.example/d/checkout"
~~~

Các recording metric, SLO target và ngưỡng trong ví dụ chỉ mang tính minh họa. Điều quan trọng là alert mô tả vấn đề có ảnh hưởng, định tuyến đúng owner và đưa người nhận đến nơi có thể bắt đầu điều tra.

## 6. Giảm alert chập chờn và cảnh báo không ổn định

Một metric có thể dao động quanh ngưỡng khiến alert liên tục chuyển giữa firing và resolved. Điều này tạo nhiều thông báo dù tình trạng dịch vụ không thay đổi đáng kể.

Các cách giảm chập chờn:

- Chọn cửa sổ đánh giá phù hợp với tốc độ thay đổi của tín hiệu.
- Dùng thời gian xác nhận (for) để yêu cầu điều kiện tồn tại đủ lâu trước khi firing.
- Dùng ngưỡng phục hồi riêng hoặc hysteresis khi hệ thống hỗ trợ.
- Kết hợp tỷ lệ với request volume để tránh kết luận từ vài mẫu.
- Không page cho một spike ngắn nếu không có tác động hoặc nguy cơ cần hành động.
- Kiểm tra scrape interval và độ trễ dữ liệu để tránh alert do telemetry đến muộn.

Ví dụ:

~~~yaml
- alert: QueueBacklogHigh
  expr: queue_pending_messages > 10000
  for: 10m
  labels:
    severity: ticket
    team: messaging
  annotations:
    summary: "Hàng đợi có backlog cao kéo dài"
~~~

Thời gian xác nhận giúp tránh firing do một lần đánh giá đơn lẻ, nhưng không nên đặt quá dài cho page critical. Với sự cố có thể gây tác động nghiêm trọng trong vài phút, một khoảng chờ dài sẽ trì hoãn phản ứng. Hãy chọn thời gian dựa trên time-to-impact và độ nhiễu thực tế.

## 7. Giảm thông báo trùng bằng grouping và deduplication

Một nguyên nhân lớn của alert fatigue là một sự cố tạo ra nhiều alert instance gần giống nhau. Ví dụ, 30 pod của cùng service cùng báo CPU cao. Nếu gửi riêng từng alert, người trực phải đọc nhiều thông báo để nhận ra một vấn đề chung.

Grouping gom các alert có cùng ngữ cảnh xử lý thành notification group. Deduplication hạn chế gửi lại cùng trạng thái/nhóm ở mọi lần đánh giá.

Ví dụ Alertmanager:

~~~yaml
route:
  receiver: platform-oncall
  group_by: [alertname, service, environment, cluster, team]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
~~~

Không đưa nhãn biến động như request ID, trace ID hoặc container ID vào group key. Nhãn pod/instance có thể vẫn giữ trên từng alert để điều tra nhưng bỏ khỏi grouping nếu người trực xử lý ở cấp service hoặc cluster.

Các khoảng thời gian là ví dụ. Page khẩn cấp cần group_wait ngắn để không trì hoãn thông báo đầu tiên; ticket có thể chờ lâu hơn để gom đủ ngữ cảnh. Không tăng group_wait chỉ để che một group key thiết kế sai.

Deduplication không biến các alert có identity khác nhau thành một alert. Nếu một sự cố tạo nhiều fingerprint vì nhãn động, cần sửa alert labels và grouping policy ở nguồn.

## 8. Dùng inhibition để chặn triệu chứng thứ cấp

Khi một nguyên nhân gốc gây nhiều triệu chứng, người trực có thể nhận một loạt alert thứ cấp. Ví dụ, database ngừng hoạt động làm API timeout, queue backlog tăng và latency cao. Nếu alert nguồn đã cho biết database down, có thể inhibition các cảnh báo thứ cấp cùng phạm vi để giảm thông báo lặp.

Ví dụ:

~~~yaml
inhibit_rules:
  - source_matchers:
      - alertname="DatabaseDown"
    target_matchers:
      - alertname=~"HighApiLatency|QueueBacklogHigh"
    equal:
      - environment
      - region
      - dependency
~~~

Cần gắn cùng nhãn dependency="database" vào alert nguồn và các alert đích liên quan; khi đó các nhãn equal gồm environment, region và dependency xác định đúng phạm vi phụ thuộc chung dù service của nguồn và đích khác nhau. Chọn nhãn equal đủ chặt để chỉ ức chế alert có cùng phạm vi. Kiểm tra nhãn bắt buộc có mặt ở cả alert nguồn và đích; thiếu nhãn có thể làm inhibition rộng hơn dự kiến. Alert đích vẫn có thể firing; inhibition chỉ chặn notification khi quy tắc áp dụng.

Không dùng inhibition để che một vấn đề độc lập hoặc alert có hành động riêng. Nếu API timeout vẫn cần rollback ngay cả khi database down, cần cân nhắc giữ thông báo hoặc thể hiện nó trong cùng incident context thay vì ức chế hoàn toàn.

## 9. Đặt ngưỡng page dựa trên khả năng hành động

Mỗi page nên gắn với một quyết định vận hành cụ thể. Có thể xây chính sách theo các câu hỏi:

| Câu hỏi | Nếu câu trả lời là có |
|---|---|
| Người dùng đang bị ảnh hưởng đáng kể? | Xem xét page |
| SLO burn nhanh hoặc error budget sắp cạn? | Xem xét page theo chính sách SLO |
| Có hành động giảm thiểu cần thực hiện ngay? | Page owner có quyền thực hiện |
| Có thể chờ đến giờ làm việc mà không tăng rủi ro? | Chuyển ticket |
| Không có người nhận hoặc không có runbook? | Sửa ownership và readiness trước khi page rộng |
| Alert chỉ cung cấp thông tin? | Đưa vào dashboard hoặc digest |

Không nên page chỉ vì một chỉ số vượt một ngưỡng kỹ thuật nếu không có bằng chứng tác động hoặc hành động. Ngược lại, một alert về mất khả năng phục vụ, dữ liệu hoặc security có thể cần page ngay cả khi SLO tổng hợp chưa phản ánh đủ tác động.

## 10. Bảo vệ thời gian tập trung của đội phát triển và vận hành

Không phải mọi người trong đội đều cần nhận mọi alert. Nên thiết kế vai trò và kênh sao cho chỉ người chịu trách nhiệm trực tiếp bị ngắt quãng khi có page.

Các thực hành hữu ích:

- Chỉ primary on-call nhận page đầu tiên; secondary là đường dự phòng khi primary không acknowledge.
- Các thành viên còn lại theo dõi incident channel hoặc ticket, không nhận cùng một page nếu không cần thiết.
- Dùng ticket/digest cho việc cần điều tra nhưng có thể gom theo lô.
- Dành khung giờ tập trung cho công việc không khẩn cấp và chuyển các thông báo thường sang kênh không interrupt.
- Chỉ gọi specialist khi incident cần chuyên môn hoặc quyền hạn của họ.
- Có người điều phối incident để kỹ sư xử lý nguyên nhân không phải liên tục trả lời nhiều kênh.
- Dùng handoff có cấu trúc khi chuyển ca để người mới không phải dựng lại ngữ cảnh từ đầu.

Một kênh chat chung không nên trở thành nơi mọi alert đều ping toàn đội. Kênh chung có thể lưu thông tin và cập nhật, còn paging service chịu trách nhiệm gọi đúng người đang trực.

## 11. Lịch trực bền vững và cơ chế dự phòng

Lịch trực cần phân bổ công bằng và có đủ thời gian phục hồi. Một lịch không bền vững làm tăng nguy cơ bỏ sót alert, sai quyết định và kiệt sức.

Khi thiết kế rota:

- Xác định primary và secondary rõ ràng cho từng ca.
- Tránh giao ca chồng lấn không đủ thời gian bàn giao.
- Hạn chế ca trực liên tiếp hoặc thời lượng kéo dài quá mức theo chính sách lao động và tổ chức.
- Có quy tắc nghỉ bù sau incident ban đêm hoặc sự cố kéo dài.
- Có backup khi người trực nghỉ phép, ốm hoặc mất khả năng liên lạc.
- Định kỳ xem lại số page và thời gian xử lý theo từng người/ca để phân bổ lại tải.
- Công bố lịch và cập nhật thay đổi sớm; kiểm tra timezone và ngày nghỉ.

Không đặt một giới hạn page cứng cho mọi đội nếu mức độ criticality và traffic khác nhau. Hãy dùng dữ liệu thực tế để xác định tải trực chấp nhận được, rồi bổ sung người hoặc giảm nhiễu ở nguồn khi vượt mức đó.

## 12. Quy trình acknowledge và điều phối incident

Một page cần có vòng đời rõ ràng để nhiều người không cùng điều tra một việc hoặc giả định người khác đã xử lý.

Một quy trình cơ bản:

1. Alert firing và được gửi đến primary on-call.
2. Primary acknowledge trong mục tiêu phản hồi của severity.
3. Người nhận đọc summary, dashboard và runbook; xác định tác động.
4. Nếu cần, mở incident và chỉ định incident lead/commander.
5. Gọi secondary hoặc specialist theo tiêu chí escalation.
6. Ghi lại hành động, giả thuyết và trạng thái trong một nơi chung.
7. Khi giảm thiểu, xác nhận SLI và dịch vụ phục hồi.
8. Đóng hoặc chuyển giao incident; tạo follow-up cho nguyên nhân gốc và việc giảm nhiễu.

Acknowledge không có nghĩa sự cố đã được xử lý. Cần phân biệt thời gian nhận page, bắt đầu điều tra, giảm thiểu và phục hồi. Nếu primary acknowledge nhưng không có engagement, quy trình cần có nhắc hoặc escalation.

## 13. Runbook ngắn gọn giúp giảm tải nhận thức

Trong sự cố, người trực thường phải đọc nhanh. Runbook cần đưa thông tin quan trọng lên đầu và tránh bắt đầu bằng phần giải thích dài.

Một runbook tốt có:

- **Tác động:** dịch vụ và hành trình người dùng nào có thể bị ảnh hưởng.
- **Điều kiện firing:** metric/SLI, ngưỡng, cửa sổ và ý nghĩa.
- **Mức phản hồi:** khi nào page, khi nào ticket, khi nào gọi escalation.
- **Kiểm tra đầu tiên:** dashboard, log, trace, dependency và thay đổi gần đây.
- **Hành động an toàn:** rollback, giảm tải, failover hoặc workaround đã được phê duyệt.
- **Điều không nên làm:** thao tác rủi ro hoặc bước cần phê duyệt.
- **Điều kiện phục hồi:** SLI và service health cần trở lại mức nào.
- **Owner và liên hệ:** đội chịu trách nhiệm và đường escalation.

Ví dụ phần đầu runbook:

~~~text
Alert: CheckoutErrorBudgetFastBurn
Mức phản hồi: Page
Tác động: Request checkout có tỷ lệ lỗi tăng; giao dịch có thể thất bại.
Kiểm tra đầu tiên:
1. Mở dashboard checkout và xác nhận error ratio, request volume.
2. Kiểm tra dependency payment gateway và database.
3. Đối chiếu deployment gần nhất.
Hành động giảm thiểu:
- Nếu bắt đầu ngay sau deployment và runbook cho phép, thực hiện rollback theo quy trình.
- Nếu dependency ngoài hệ thống lỗi, kích hoạt phương án liên lạc/giảm tải đã phê duyệt.
Phục hồi:
- Error ratio trở về dưới ngưỡng và ổn định qua cửa sổ xác nhận.
- Synthetic checkout và các SLI liên quan hoạt động bình thường.
~~~

Không đặt bí mật, token hoặc dữ liệu cá nhân trong annotation hay runbook công khai. Alert nên liên kết tới tài liệu có phân quyền phù hợp.

## 14. Quản lý bảo trì và thời gian yên tĩnh có kiểm soát

Maintenance window có thể giảm thông báo do thay đổi đã lên lịch, nhưng silence quá rộng dễ che sự cố thật. Chỉ silence đúng alert, service, environment và khoảng thời gian cần thiết.

Nguyên tắc:

- Silence phải có người tạo, lý do, phạm vi matcher và thời điểm hết hạn.
- Không dùng silence vô thời hạn cho alert production.
- Không silence toàn bộ dịch vụ khi chỉ bảo trì một instance hoặc một route.
- Có ngoại lệ cho tín hiệu critical không thuộc phạm vi bảo trì.
- Sau bảo trì, xác nhận silence hết hạn và alert hoạt động lại.
- Theo dõi các alert firing trong lúc bị silence để không bỏ qua sự cố đồng thời.

Quiet hours nên áp dụng cho thông báo không khẩn cấp, ticket hoặc digest. Page đáp ứng tiêu chí sự cố nghiêm trọng phải đi qua lịch on-call đã công bố, kể cả ngoài giờ.

## 15. Đo lường alert fatigue

Không thể cải thiện nếu chỉ đếm tổng số alert. Cần đo cả tải nhận thông báo, chất lượng tín hiệu và kết quả phản hồi.

| Chỉ số | Ý nghĩa | Cách dùng |
|---|---|---|
| Pages per on-call shift | Số lần page mỗi ca | Phát hiện ca có tải interrupt quá cao |
| Actionable page ratio | Tỷ lệ page dẫn đến hành động cần thiết | Đánh giá chất lượng page |
| Non-actionable page rate | Tỷ lệ page không cần hành động tức thời | Tìm rule nên chuyển thành ticket hoặc dashboard |
| Duplicate notification rate | Tỷ lệ thông báo lặp hoặc cùng incident | Cải thiện grouping/dedup/inhibition |
| Acknowledgement time | Thời gian từ notification đến acknowledge | Đánh giá khả năng tiếp nhận |
| Time to engage | Thời gian đến khi bắt đầu điều tra/hành động | Phát hiện page được acknowledge nhưng không xử lý |
| After-hours page count | Số page ngoài giờ | Đánh giá ảnh hưởng đến thời gian nghỉ |
| Repeat page count | Số lần nhắc lại cho cùng incident | Kiểm tra repeat interval và cập nhật trạng thái |
| Alert-to-incident ratio | Số alert instance trên mỗi incident | Nhận diện một nguyên nhân tạo quá nhiều alert |
| SLO impact during response | Tác động SLO trong thời gian xử lý | Đảm bảo giảm page không làm chậm khắc phục |

Nên phân đoạn theo service, severity, team, ca trực và nguyên nhân. Một đội có nhiều page chưa chắc có alert kém nếu dịch vụ thực sự gặp nhiều sự cố; cần xem tỷ lệ page có hành động và tác động người dùng.

Không dùng chỉ số để đổ lỗi cho người trực. Nếu acknowledge chậm, cần xem lịch trực, tải công việc, đường gửi notification, thời gian ngủ và mức độ rõ ràng của alert trước khi kết luận về hiệu suất cá nhân.

## 16. Quy trình rà soát và loại bỏ alert không còn hữu ích

Mỗi alert nên được xem như một phần của sản phẩm vận hành, có owner và vòng đời. Sau incident hoặc theo chu kỳ, đội sở hữu nên hỏi:

1. Alert có phát hiện một vấn đề thật không?
2. Người nhận có cần hành động ngay không?
3. Có alert nào khác đã báo cùng nguyên nhân?
4. Điều kiện firing có quá nhạy hoặc quá chậm không?
5. Nhãn, grouping và inhibition có tạo thông báo trùng không?
6. Runbook có giúp xử lý nhanh không?
7. Receiver có đúng người và đúng lịch trực không?
8. Có thể chuyển alert thành ticket, dashboard hoặc bỏ hẳn không?

Khi thay đổi rule, cần cập nhật test và tài liệu. Alert không còn giá trị nên được retire có kiểm soát, không chỉ silence mãi mãi. Với alert thường xuyên bị bỏ qua, phải xác định nguyên nhân: false positive, thiếu owner, không có hành động, thiếu ngữ cảnh hay mức độ quá thấp/cao.

## 17. Kịch bản kiểm thử khả năng bảo vệ sự tập trung

Kiểm thử không chỉ xác nhận alert firing; cần chứng minh hệ thống không đánh thức sai người, không gửi trùng và không chặn page quan trọng.

| Kịch bản | Kết quả mong đợi | Điều cần xác minh |
|---|---|---|
| Fast burn trên dịch vụ production | Page primary on-call | Đúng severity, owner và receiver |
| Suy giảm nhẹ có thể chờ | Tạo ticket hoặc cập nhật dashboard | Không gửi page |
| Nhiều pod cùng một sự cố | Một notification group theo service/cluster | Vẫn liệt kê được instance bị ảnh hưởng |
| Alert nguồn và triệu chứng thứ cấp cùng firing | Inhibition chỉ chặn alert thứ cấp cùng phạm vi | Alert độc lập vẫn được gửi |
| Alert dao động quanh ngưỡng | Không tạo firing/resolved liên tục ngoài ý muốn | for, cửa sổ và hysteresis |
| Primary không acknowledge | Gọi secondary theo thời hạn | Escalation và backup hoạt động |
| Page trong maintenance window | Chỉ alert thuộc phạm vi được silence | Page critical ngoài phạm vi vẫn gửi |
| Silence hết hạn | Alert tiếp tục được thông báo nếu còn firing | Hết hạn và delivery |
| Ticket ngoài giờ | Ticket được lưu với owner và thời hạn tiếp nhận | Không đánh thức on-call |
| Người trực chuyển ca | Người mới nhận incident context đầy đủ | Handoff và trạng thái alert |
| Receiver lỗi | Delivery failure được phát hiện và fallback hoạt động | Không mất page quan trọng |
| Alert được retire | Không còn notification từ rule đã ngừng | Cấu hình và lịch sử thay đổi |

Nên thử bằng receiver test hoặc môi trường staging. Ghi timestamp firing, notification, acknowledge, engagement và resolved để đo độ trễ. Kiểm tra cả trường hợp no data và telemetry stale để tránh hiểu nhầm mất quan sát là dịch vụ khỏe.

## 18. Checklist trước khi đưa chính sách vào vận hành

- [ ] Mỗi page có tác động hoặc nguy cơ đáng kể và yêu cầu hành động trong thời gian ngắn.
- [ ] Page có owner, runbook, dashboard và receiver hợp lệ.
- [ ] Alert không hành động ngay được chuyển sang ticket hoặc dashboard.
- [ ] SLO và error budget được dùng để ưu tiên suy giảm dịch vụ.
- [ ] Có volume guard, cửa sổ đánh giá và thời gian xác nhận phù hợp.
- [ ] Grouping gom alert liên quan nhưng giữ chi tiết instance cần điều tra.
- [ ] Deduplication và inhibition được kiểm thử với phạm vi nhãn chính xác.
- [ ] Page chỉ đến primary on-call; secondary và escalation là đường dự phòng rõ ràng.
- [ ] Lịch trực có bàn giao, backup và thời gian phục hồi phù hợp.
- [ ] Quiet hours và maintenance silence không che page critical.
- [ ] Runbook ngắn gọn, có bước kiểm tra và hành động an toàn.
- [ ] Có chỉ số đo actionable page, duplicate, acknowledge, engagement và tải ngoài giờ.
- [ ] Alert được rà soát định kỳ, có owner và quy trình retire.
- [ ] Đã diễn tập các tình huống page, ticket, escalation, silence, receiver failure và shift handoff.

Giảm mệt mỏi do cảnh báo là công việc liên tục giữa thiết kế tín hiệu, chính sách phản hồi và tổ chức trực vận hành. Khi page chỉ dành cho vấn đề cần hành động ngay, thông báo trùng được gom đúng cách, runbook cung cấp ngữ cảnh và lịch trực bảo vệ khả năng phục hồi, đội vận hành có thể giữ sự tập trung cho công việc quan trọng mà vẫn phản ứng nhanh trước sự cố ảnh hưởng người dùng.
