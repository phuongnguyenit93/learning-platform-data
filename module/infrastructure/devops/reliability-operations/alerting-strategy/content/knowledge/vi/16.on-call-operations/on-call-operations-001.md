# Xác định lịch trực chính, trực dự phòng và điểm liên hệ

Một cảnh báo chỉ có giá trị khi nó đến được người có trách nhiệm xử lý tại thời điểm sự cố xảy ra. Nếu lịch trực không rõ ràng, người trực chính đang nghỉ nhưng chưa bàn giao, người dự phòng không biết khi nào cần tham gia, hoặc số liên hệ đã lỗi thời, một alert có thể firing đúng nhưng không ai phản ứng. Thiết kế lịch trực vì vậy là một phần của chiến lược cảnh báo vận hành, không phải công việc hành chính tách rời kỹ thuật.

Trong DEVOPS_ALERTING_STRATEGY, lịch trực cần gắn quyền sở hữu dịch vụ với một chuỗi liên hệ có thể kiểm chứng: người trực chính, người trực dự phòng, người điều phối hoặc cấp escalation, cùng các kênh liên hệ hoạt động. Lịch phải thể hiện múi giờ, thời điểm bắt đầu và kết thúc ca, ngày nghỉ, quy tắc đổi ca, cách xác nhận tiếp nhận và phương án khi một người không thể phản hồi. Mục tiêu là bảo đảm mọi alert cần người xử lý đều có một đích đến rõ ràng và có đường dự phòng.

Sau bài học này, bạn có thể:

- Phân biệt trách nhiệm của primary on-call và secondary on-call.
- Thiết kế lịch trực có độ phủ liên tục theo múi giờ và ngày nghỉ.
- Xây dựng chuỗi escalation và quy định khi nào gọi người dự phòng.
- Quản lý điểm liên hệ theo vai trò, dịch vụ và ca trực.
- Tổ chức bàn giao giữa các ca và xử lý thay đổi lịch.
- Kết nối Alertmanager với hệ thống on-call để định tuyến tới người đang trực.
- Kiểm thử đường truyền từ alert firing tới người nhận và xác nhận acknowledge.
- Theo dõi tải trực, sự cố bỏ lỡ và chất lượng thông tin liên hệ.

## 1. Lịch trực là một phần của quyền sở hữu dịch vụ

Mỗi dịch vụ production cần có một owner chịu trách nhiệm về sức khỏe, cảnh báo và khả năng phục hồi. Lịch trực chuyển trách nhiệm đó thành người hoặc vai trò cụ thể theo từng thời điểm.

Một lịch trực hữu ích phải trả lời được:

- Ai là người đầu tiên nhận page cho dịch vụ này ngay lúc này?
- Nếu người đó không phản hồi, ai là người tiếp theo?
- Ai có quyền điều phối khi sự cố vượt phạm vi một dịch vụ?
- Kênh nào được dùng để page, gọi điện và gửi cập nhật?
- Lịch hiện tại áp dụng cho service, environment, region hay nhóm dịch vụ nào?
- Khi nào ca trực bắt đầu, kết thúc và bàn giao?
- Ai thay thế khi người trực nghỉ phép, ốm hoặc mất khả năng kết nối?
- Làm thế nào xác nhận lịch và điểm liên hệ vẫn hoạt động?

Không nên chỉ ghi một tên đội chung như platform-team rồi giả định alert sẽ tự tìm đúng người. Cần có một lịch hoặc nhóm on-call đang hoạt động, một chính sách escalation và một kênh liên hệ được kiểm thử.

Lịch trực nên được quản lý ở hệ thống on-call hoặc hệ thống lịch có kiểm soát quyền truy cập. Alert rule chỉ cần xác định service và team routing; việc chọn cá nhân đang trực nên được thực hiện qua lịch động của nền tảng on-call. Cách này giúp đổi ca mà không phải sửa từng alert rule hoặc triển khai lại Alertmanager.

## 2. Primary on-call và secondary on-call

Primary và secondary là hai vai trò khác nhau trong cùng một ca trực.

| Vai trò | Trách nhiệm chính | Khi nào tham gia |
|---|---|---|
| Primary on-call | Nhận page đầu tiên, xác minh alert, bắt đầu xử lý, cập nhật trạng thái và điều phối bước đầu | Ngay khi alert được định tuyến tới lịch |
| Secondary on-call | Hỗ trợ primary, thay thế khi primary không thể phản hồi, bổ sung chuyên môn hoặc xử lý song song | Khi được primary yêu cầu, khi escalation policy kích hoạt hoặc khi sự cố vượt năng lực một người |
| Incident commander | Điều phối sự cố có nhiều đội hoặc tác động lớn; phân công vai trò và giữ nhịp cập nhật | Khi severity hoặc phạm vi đạt điều kiện kích hoạt incident process |
| Service owner / SME | Cung cấp kiến thức sâu về dịch vụ, dependency và quyết định kỹ thuật | Khi primary hoặc incident commander cần chuyên môn |
| Manager on-call | Hỗ trợ quyết định nguồn lực, liên hệ lãnh đạo hoặc xử lý rào cản tổ chức | Theo chính sách escalation của tổ chức |

Primary không nên phải tự giải quyết mọi vấn đề. Trách nhiệm đầu tiên là xác nhận alert, đánh giá tác động, khởi động runbook và gọi đúng người hỗ trợ.

Secondary không nên chỉ là một cái tên trong danh sách. Cần định nghĩa rõ khi nào secondary được page tự động, khi nào primary chủ động gọi và kỳ vọng phản hồi của người dự phòng.

Có hai mô hình thường dùng:

- **Primary trước, secondary sau:** secondary chỉ được page nếu primary không acknowledge trong thời hạn hoặc yêu cầu hỗ trợ. Mô hình này giảm số người bị đánh thức khi sự cố nhỏ.
- **Primary và secondary cùng nhận:** cả hai nhận page ngay đối với mức nghiêm trọng cao hoặc dịch vụ có yêu cầu phản ứng song song. Mô hình này tăng khả năng có người phản hồi nhanh nhưng có thể tăng tải trực.

Có thể kết hợp hai mô hình theo severity. Ví dụ P1 page đồng thời primary và secondary; P2 page primary trước rồi escalation tới secondary nếu không acknowledge. Quy tắc phải được viết rõ để mọi người biết họ có cần theo dõi alert ngay cả khi chưa được gọi trực tiếp hay không.

## 3. Thiết kế lịch trực có độ phủ liên tục

Một lịch trực phải bao phủ toàn bộ khoảng thời gian dịch vụ cần được hỗ trợ. Độ phủ cần xét:

- 24 giờ mỗi ngày hay chỉ ngoài giờ làm việc.
- Ngày trong tuần, cuối tuần và ngày lễ.
- Múi giờ của đội trực và khu vực người dùng.
- Thời gian bàn giao giữa các ca.
- Các khoảng thời gian người trực có thể không sẵn sàng.
- Số người đủ năng lực để xoay vòng mà không gây quá tải.

Ví dụ một lịch trực theo tuần:

| Thời gian | Primary | Secondary | Escalation |
|---|---|---|---|
| Thứ Hai 09:00 đến Thứ Hai tuần sau 09:00, giờ Asia/Ho_Chi_Minh | Kỹ sư A | Kỹ sư B | Incident commander |
| Tuần kế tiếp | Kỹ sư B | Kỹ sư C | Incident commander |
| Tuần tiếp theo | Kỹ sư C | Kỹ sư A | Incident commander |

Bảng chỉ minh họa cách luân phiên. Lịch thật phải xác định timestamp và múi giờ cụ thể, tránh ghi “9 giờ sáng” mà không nói theo giờ địa phương nào.

### Chọn độ dài ca trực

Ca quá ngắn làm tăng số lần bàn giao và rủi ro bỏ sót ngữ cảnh. Ca quá dài có thể gây mệt mỏi, giảm khả năng tập trung và ảnh hưởng đời sống cá nhân. Độ dài phù hợp phụ thuộc số người trong vòng trực, tần suất page, độ phức tạp dịch vụ và quy định lao động.

Một số nguyên tắc:

- Luân phiên đủ người để không ai phải trực quá thường xuyên.
- Tránh xếp một người làm primary liên tiếp nhiều ca nếu chưa có thỏa thuận và phương án nghỉ bù.
- Bảo đảm primary và secondary đều có năng lực tối thiểu để tiếp nhận sự cố.
- Có overlap ngắn để bàn giao trước khi ca cũ kết thúc.
- Không tạo khoảng trống giữa hai lịch khi đổi tuần hoặc đổi múi giờ.
- Công bố lịch đủ sớm để mọi người sắp xếp nghỉ phép và công việc.

### Múi giờ và chuyển đổi giờ mùa hè

Lưu lịch bằng múi giờ có tên như Asia/Ho_Chi_Minh hoặc America/Los_Angeles thay vì chỉ lưu offset UTC cố định nếu đội hoạt động ở khu vực có daylight saving time. Offset cố định có thể làm ca trực lệch một giờ khi địa phương đổi giờ.

Thông báo lịch nên hiển thị cả giờ địa phương và UTC khi các đội ở nhiều khu vực. Hệ thống lịch cần xử lý đúng các thời điểm chuyển đổi giờ và tránh tạo khoảng trống hoặc ca chồng lấn ngoài ý muốn.

## 4. Quy tắc đổi ca, nghỉ phép và thay thế

Lịch trực chỉ đáng tin khi có quy trình thay đổi. Một người không thể trực vì nghỉ phép, ốm hoặc tình huống cá nhân cần có cách chuyển trách nhiệm rõ ràng.

Quy tắc tối thiểu:

1. Người cần đổi ca gửi yêu cầu qua hệ thống lịch chính thức.
2. Người thay thế xác nhận nhận ca.
3. Hệ thống cập nhật lịch và escalation target.
4. Primary và secondary mới kiểm tra kênh liên hệ và quyền truy cập.
5. Người đang giữ ca bàn giao các incident còn mở và thay đổi gần đây.
6. Đội liên quan được thông báo nếu lịch thay đổi ảnh hưởng tới phạm vi hỗ trợ.

Không nên chỉ nhắn trong chat “tôi nghỉ, nhờ bạn trực thay” rồi coi trách nhiệm đã chuyển. Lịch chính thức và hệ thống định tuyến phải phản ánh người đang trực.

Với ngày lễ hoặc thời gian nhiều người nghỉ, cần có kế hoạch coverage trước. Nếu vòng trực thiếu người, đội quản lý cần xác định dịch vụ nào cần hỗ trợ liên tục, bổ sung người đủ năng lực hoặc điều chỉnh kế hoạch phát hành và vận hành theo quy trình tổ chức.

## 5. Xây dựng chuỗi escalation

Escalation xác định ai được gọi tiếp theo và điều kiện chuyển cấp. Nó cần phân biệt việc không có người acknowledge với việc sự cố cần thêm chuyên môn.

Ví dụ một chính sách:

| Mốc | Điều kiện | Hành động | Người nhận |
|---|---|---|---|
| T0 | Alert P1 firing | Page ngay | Primary và secondary |
| T+5 phút | Chưa có acknowledge | Gọi lại qua kênh thứ hai | Primary và secondary |
| T+10 phút | Chưa có người tiếp nhận | Chuyển cấp | Manager on-call hoặc incident commander |
| Khi cần | Primary đã acknowledge nhưng cần chuyên môn | Mời người hỗ trợ | Service SME / dependency owner |
| Khi phạm vi tăng | Nhiều service hoặc region bị ảnh hưởng | Kích hoạt incident process | Incident commander và các đội liên quan |

Mốc thời gian chỉ là ví dụ. Cần dựa trên severity, SLO, thời gian người dùng có thể chịu ảnh hưởng và năng lực thực tế của đội.

### Acknowledge không có nghĩa sự cố đã được giải quyết

Acknowledge chỉ xác nhận một người đã nhận trách nhiệm xem xét alert. Nó không chứng minh:

- Nguyên nhân đã được tìm ra.
- Người dùng đã hết bị ảnh hưởng.
- Workaround đã có hiệu lực.
- Incident đã được đóng.

Sau acknowledge, người trực cần cập nhật trạng thái và thực hiện bước đầu trong runbook. Nếu người trực không thể xử lý hoặc cần thêm chuyên môn, họ phải gọi secondary hoặc owner phù hợp thay vì chờ hết thời gian escalation tiếp theo.

### Escalation theo năng lực và theo thời gian

Có hai lý do chính để escalation:

- **Theo thời gian:** không ai acknowledge hoặc không có tiến triển trong thời hạn.
- **Theo năng lực/phạm vi:** primary đã nhận nhưng sự cố cần người có quyền hoặc chuyên môn khác, chẳng hạn database owner, security responder hoặc incident commander.

Không nên đợi hết bộ đếm thời gian nếu đã biết sự cố cần đội khác. Ngược lại, không page toàn bộ danh sách chỉ vì một alert warning nhỏ. Chính sách cần ánh xạ severity và loại sự cố tới người nhận phù hợp.

## 6. Quản lý điểm liên hệ

Điểm liên hệ là phương tiện để hệ thống hoặc người trực tiếp cận đúng vai trò. Nó có thể gồm:

- Tài khoản người dùng trong nền tảng on-call.
- Số điện thoại dùng cho voice hoặc SMS page.
- Ứng dụng push notification đã đăng ký thiết bị.
- Email công việc.
- Kênh chat dành cho đội trực.
- Bridge hoặc số hội nghị cho incident nghiêm trọng.
- Địa chỉ liên hệ của service owner hoặc manager on-call.
- Runbook và dashboard tương ứng.

Một điểm liên hệ chỉ có giá trị khi được cập nhật, có người kiểm soát và được thử định kỳ.

### Lưu điểm liên hệ ở đúng nơi

Không nhúng số điện thoại cá nhân hoặc địa chỉ email của từng kỹ sư vào Prometheus label, alert annotation hay file cấu hình được commit vào repository. Thay vào đó:

- Dùng tên team hoặc service ổn định làm routing label.
- Định tuyến tới schedule hoặc escalation policy của hệ thống on-call.
- Quản lý thông tin liên hệ cá nhân trong hệ thống có xác thực và phân quyền.
- Dùng secret store cho integration key hoặc token.
- Hạn chế người có quyền xem hoặc sửa lịch trực.
- Có audit log cho thay đổi người nhận và chính sách escalation.

Ví dụ, alert chỉ cần mang nhãn team:

    labels:
      service: checkout
      team: checkout-oncall
      severity: page
      environment: production

Alertmanager route theo team tới receiver đã tích hợp với nền tảng on-call. Nền tảng đó xác định primary hiện tại và các bước escalation. Khi đổi ca, lịch được cập nhật ở một nơi và route không cần đổi.

### Dữ liệu liên hệ cần được kiểm tra

Mỗi người trong vòng trực nên xác minh:

- Tài khoản nền tảng on-call còn hoạt động.
- Số điện thoại và email công việc đúng.
- Thiết bị nhận push đã đăng ký và cho phép notification.
- Ứng dụng có quyền gửi notification và không bị chặn bởi chế độ tiết kiệm pin hoặc focus mode ngoài chính sách.
- Người trực có thể truy cập VPN, dashboard, log, runbook và công cụ triển khai cần thiết.
- Kênh chat và bridge vẫn tồn tại, có owner và quyền truy cập.

Không nên lưu dữ liệu nhạy cảm trong tài liệu lịch trực công khai rộng rãi. Chỉ lưu những thông tin cần cho mục đích vận hành và giới hạn quyền truy cập phù hợp.

## 7. Kết nối Alertmanager với lịch trực

Alertmanager thường định tuyến alert tới một receiver hoặc integration. Lịch trực và escalation policy thường nằm trong nền tảng on-call. Alertmanager không nên tự quản lý danh sách cá nhân đang thay ca.

Ví dụ cấu trúc định tuyến:

    route:
      receiver: default
      routes:
        - matchers:
            - 'team="checkout-oncall"'
          receiver: checkout-oncall

    receivers:
      - name: checkout-oncall
        pagerduty_configs:
          - routing_key_file: /etc/alertmanager/secrets/checkout-routing-key
            send_resolved: true

Đây là ví dụ minh họa cho một integration; tên trường và cách nạp secret phải được xác nhận theo phiên bản Alertmanager và nhà cung cấp đang dùng. Không đưa routing key thật vào YAML hoặc repository. Routing key cần được lưu trong secret manager hoặc cơ chế bảo vệ tương đương.

Ở nền tảng on-call, cấu hình tương ứng cần có:

- Schedule checkout primary.
- Schedule checkout secondary hoặc escalation target.
- Escalation policy cho từng severity.
- Quy tắc acknowledge và repeat.
- Người hoặc vai trò nhận khi không có ai đang trong lịch.
- Receiver dự phòng khi integration chính lỗi.

Alertmanager gửi alert tới service integration; nền tảng on-call tra lịch hiện tại và chọn người nhận. Điều này tách logic phát hiện khỏi quản lý lịch và giúp thay đổi nhân sự mà không sửa alert rule.

## 8. Bàn giao giữa các ca trực

Bàn giao là thời điểm có rủi ro mất ngữ cảnh. Người trực mới cần biết sự cố nào còn mở, thay đổi nào vừa triển khai, cảnh báo nào đang bị silence và việc gì cần theo dõi.

Một bản bàn giao nên gồm:

- Incident đang mở, severity và incident commander.
- Alert đang firing hoặc vừa resolved nhưng cần theo dõi.
- Tác động đã xác nhận và phạm vi chưa rõ.
- Hành động đã thực hiện, kết quả và quyết định rollback nếu có.
- Workaround đang dùng và rủi ro còn lại.
- Thời điểm cần cập nhật tiếp theo.
- Silence đang hoạt động, người tạo, lý do và thời điểm hết hạn.
- Thay đổi triển khai, bảo trì hoặc dependency có thể ảnh hưởng.
- Link dashboard, runbook, log và incident timeline.
- Người hoặc đội đã được liên hệ và phản hồi của họ.

Ví dụ mẫu bàn giao:

    Ca trực: 09:00–17:00, Asia/Ho_Chi_Minh
    Người bàn giao: Primary A
    Người nhận: Primary B

    Incident đang mở:
    - INC-2048, SEV-2, Checkout latency
    - Tác động: p95 cao tại region ap-southeast-1
    - Đã rollback phiên bản 2026.12.01-rc2
    - p95 đang giảm, cần theo dõi thêm 15 phút

    Việc tiếp theo:
    - Xác nhận error ratio và queue age
    - Cập nhật incident timeline lúc 17:30
    - Liên hệ database owner nếu connection wait tăng

    Silence:
    - Không có

    Dashboard / Runbook:
    - <dashboard-link>
    - <runbook-link>

Bàn giao cần có xác nhận của người nhận. Nếu ca mới chưa nhận hoặc không thể liên hệ, ca hiện tại phải kích hoạt phương án thay thế theo chính sách; không để incident mở mà không có owner.

## 9. Chuẩn bị cho ca trực

Người trực cần chuẩn bị quyền truy cập và kiến thức trước khi nhận ca, không đợi tới khi page mới cài ứng dụng hoặc xin quyền.

Checklist trước ca:

- Xác nhận mình là primary hoặc secondary trong lịch chính thức.
- Kiểm tra lịch có đúng múi giờ và thời gian ca không.
- Kiểm tra thiết bị, mạng và kênh notification.
- Đăng nhập nền tảng on-call và xác minh số liên hệ.
- Kiểm tra quyền truy cập dashboard, log, runbook và incident platform.
- Đọc bàn giao và danh sách incident đang mở.
- Biết cách gọi secondary, incident commander và service owner.
- Xác nhận có người dự phòng nếu bản thân mất kết nối.
- Kiểm tra maintenance window và silence đang hoạt động.

Trong ca, người trực nên giữ kênh liên hệ sẵn sàng, theo dõi incident đang mở và ghi lại hành động có ảnh hưởng tới trạng thái dịch vụ. Không cần liên tục nhìn mọi dashboard nếu alerting và escalation hoạt động đúng, nhưng phải biết cách truy cập nhanh khi page đến.

## 10. Đánh giá tải trực và sức khỏe vòng trực

Một lịch có đủ tên người chưa chắc là lịch bền vững. Cần xem số lần page, thời gian bị đánh thức, số alert không hành động được và mức phân bố công việc giữa các thành viên.

Các chỉ số có thể theo dõi:

- Số page mỗi người trong một tuần hoặc tháng.
- Tỷ lệ page ngoài giờ.
- Số alert lặp lại cho cùng nguyên nhân.
- Tỷ lệ page được acknowledge trong mục tiêu.
- Thời gian từ page tới acknowledge và hành động đầu tiên.
- Số lần escalation vì không có người phản hồi.
- Số ca phải đổi gấp hoặc không có secondary.
- Số alert không có runbook hoặc owner rõ ràng.
- Số lần thông tin liên hệ không hoạt động.

Dùng dữ liệu này để cải thiện alert quality, tăng automation, bổ sung người đủ năng lực và điều chỉnh rotation. Không dùng số page thấp như mục tiêu duy nhất; một đội có thể nhận ít page vì hệ thống không giám sát đủ tốt. Kết hợp số page với sự cố bị bỏ lỡ, thời gian phát hiện và phản hồi người dùng.

### Ngăn mệt mỏi do trực

Nếu một người thường xuyên bị đánh thức vì alert nhiễu, chất lượng phản ứng sẽ giảm. Các biện pháp:

- Loại alert không cần page khỏi kênh khẩn cấp.
- Dùng grouping và inhibition đúng phạm vi.
- Điều chỉnh threshold, pending duration và repeat interval.
- Tạo runbook và tự động hóa thao tác lặp lại.
- Bảo đảm thời gian nghỉ sau ca có nhiều sự cố.
- Luân phiên công bằng và không để một cá nhân giữ quá nhiều dịch vụ không liên quan.
- Đánh giá tải trước khi mở rộng phạm vi trách nhiệm của vòng trực.

Nếu số người đủ năng lực quá ít để bảo đảm coverage, cần đưa rủi ro này lên owner và quản lý vận hành thay vì che bằng một lịch trực không có backup thực tế.

## 11. Kiểm thử toàn bộ đường liên hệ

Không nên chỉ kiểm tra rằng alert xuất hiện trong Prometheus hoặc Alertmanager. Cần xác minh toàn bộ đường đi tới người nhận.

Một bài kiểm thử định kỳ nên bao gồm:

1. Tạo alert thử trong môi trường không ảnh hưởng production.
2. Xác nhận alert có đúng service, team, severity và environment labels.
3. Xác nhận Alertmanager chọn đúng receiver.
4. Xác nhận nền tảng on-call tra đúng schedule hiện tại.
5. Kiểm tra primary nhận được push, SMS hoặc voice theo chính sách.
6. Xác nhận primary acknowledge và trạng thái được cập nhật.
7. Mô phỏng primary không acknowledge để kiểm tra secondary escalation.
8. Kiểm tra cấp tiếp theo nếu secondary cũng không phản hồi.
9. Xác nhận resolved notification tới đúng nơi nếu integration hỗ trợ.
10. Ghi lại thời gian từng bước và xử lý điểm trễ hoặc thất bại.

Ma trận kiểm thử:

| Tình huống | Kết quả mong đợi |
|---|---|
| Primary đang trong ca | Primary nhận page qua kênh chính |
| Primary không acknowledge | Secondary được gọi theo thời hạn |
| Primary nghỉ và lịch đã đổi | Người thay thế nhận page |
| Không có người trong schedule | Receiver fallback hoặc manager on-call được gọi |
| Alert P1 | Primary và secondary nhận theo chính sách khẩn cấp |
| Alert P2 | Primary nhận trước; secondary chỉ được gọi khi cần |
| Push notification thất bại | Kênh voice/SMS dự phòng được thử |
| Đổi ca giữa hai múi giờ | Không có khoảng trống hoặc định tuyến nhầm |
| Receiver integration lỗi | Có cảnh báo giao nhận và đường liên hệ dự phòng |
| Alert resolved | Trạng thái kết thúc được gửi theo cấu hình và người nhận hiểu đúng phạm vi |

Thử nghiệm phải dùng alert thử, lịch thử hoặc quy trình diễn tập được phê duyệt. Không tạo page giả trên lịch production ngoài kế hoạch vì có thể đánh thức người trực không cần thiết.

## 12. Runbook khi không liên hệ được người trực

Nếu page không đến hoặc không có người acknowledge, cần có quy trình rõ:

- Kiểm tra alert có firing và route có chọn đúng receiver không.
- Kiểm tra integration health và log giao nhận.
- Thử kênh liên hệ dự phòng theo escalation policy.
- Gọi secondary hoặc manager on-call.
- Nếu sự cố nghiêm trọng, kích hoạt bridge và liên hệ incident commander qua danh bạ dự phòng.
- Ghi lại thời điểm, kênh đã thử và kết quả.
- Sau sự cố, sửa nguyên nhân: lịch thiếu coverage, thông tin liên hệ sai, quyền bị thu hồi hoặc integration lỗi.

Nếu primary đã acknowledge nhưng mất kết nối giữa chừng, secondary cần có cách tiếp quản incident và truy cập timeline. Không nên phụ thuộc vào một thiết bị hoặc một kênh duy nhất.

## 13. Những sai lầm thường gặp

- **Chỉ có primary, không có backup.** Một người không sẵn sàng có thể khiến alert không được xử lý.
- **Không rõ điều kiện gọi secondary.** Người dự phòng không biết khi nào phải tham gia.
- **Lịch không có múi giờ.** Ca trực có thể bị lệch khi đội ở nhiều khu vực.
- **Đổi ca qua chat nhưng không cập nhật schedule.** Hệ thống vẫn page người cũ.
- **Không có overlap bàn giao.** Incident đang mở mất owner hoặc ngữ cảnh.
- **Hardcode số điện thoại vào alert rule.** Đổi nhân sự phải sửa cấu hình và có nguy cơ lộ dữ liệu cá nhân.
- **Không kiểm tra điểm liên hệ.** Push bị tắt, số điện thoại sai hoặc tài khoản không còn quyền.
- **Nhầm acknowledge với resolved.** Alert được nhận nhưng chưa có hành động hoặc bằng chứng phục hồi.
- **Escalation chỉ dựa trên thời gian.** Sự cố cần chuyên môn khác nhưng phải chờ hết timeout mới gọi.
- **Lịch có tên nhưng không có năng lực.** Người trực không có quyền truy cập hoặc không biết runbook.
- **Không đo tải trực.** Alert fatigue kéo dài và phân bố ca không công bằng.
- **Chỉ kiểm tra Alertmanager.** Notification đã tới receiver nhưng chưa chắc tới được người trực.

## 14. Tự kiểm tra

1. Primary on-call và secondary on-call có trách nhiệm khác nhau như thế nào?
2. Khi nào nên page primary và secondary đồng thời?
3. Vì sao lịch trực phải dùng múi giờ có tên thay vì chỉ ghi offset?
4. Đổi ca cần cập nhật những hệ thống và thông tin nào?
5. Acknowledge khác resolved ở điểm nào?
6. Vì sao nên định tuyến theo team/schedule thay vì hardcode cá nhân trong alert rule?
7. Một bản bàn giao cần có những thông tin gì?
8. Làm thế nào kiểm thử trường hợp primary không phản hồi?
9. Những chỉ số nào giúp đánh giá tải và sức khỏe vòng trực?
10. Cần làm gì nếu không có người trong schedule hoặc integration page bị lỗi?

**Gợi ý trả lời:** Primary nhận và điều phối bước đầu; secondary hỗ trợ hoặc thay thế theo escalation policy. P1 có thể page đồng thời hai người khi yêu cầu phản ứng song song; mức khác có thể gọi primary trước. Múi giờ có tên xử lý đúng lịch địa phương và daylight saving time. Đổi ca phải được xác nhận trong hệ thống lịch, cập nhật escalation target và bàn giao incident. Acknowledge chỉ xác nhận đã nhận trách nhiệm; resolved cần điều kiện cảnh báo kết thúc và bằng chứng phục hồi theo chính sách. Định tuyến qua team/schedule giúp thay ca mà không sửa rule và bảo vệ dữ liệu liên hệ. Bàn giao gồm incident, tác động, hành động, rủi ro, silence, người đã liên hệ và bước tiếp theo. Kiểm thử bằng cách mô phỏng không acknowledge và xác nhận secondary nhận page. Theo dõi page volume, after-hours pages, acknowledge time, escalation, missed pages và tải phân bố. Khi không có người hoặc integration lỗi, dùng receiver fallback, secondary, manager on-call và quy trình liên hệ dự phòng.

Lịch trực chính, trực dự phòng và điểm liên hệ cần được xem như một chuỗi vận hành có thể kiểm thử. Khi lịch có độ phủ liên tục, vai trò rõ ràng, thay ca được xác nhận, thông tin liên hệ được bảo vệ và đường escalation được diễn tập, cảnh báo có thể đến đúng người vào đúng thời điểm để dịch vụ được xử lý kịp thời.
