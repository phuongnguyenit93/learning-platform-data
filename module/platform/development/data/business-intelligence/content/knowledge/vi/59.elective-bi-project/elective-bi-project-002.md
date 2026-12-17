# Tableau · Chuẩn hóa vòng đời yêu cầu hỗ trợ và định nghĩa thời gian xử lý

## Mục tiêu bài học

Một nhóm hỗ trợ khách hàng có thể nhận hàng trăm yêu cầu mỗi ngày qua email, biểu mẫu, điện thoại, chat hoặc cổng dịch vụ. Nếu mỗi kênh dùng một cách ghi trạng thái và thời gian khác nhau, dashboard sẽ khó trả lời những câu hỏi cơ bản: yêu cầu nào đang tồn, nhân viên phản hồi lần đầu sau bao lâu, yêu cầu mất bao lâu để giải quyết, thời gian chờ khách hàng có được tính vào SLA hay không và nhóm nào đang cần thêm năng lực.

Tableau có thể phân tích vòng đời yêu cầu hỗ trợ khi dữ liệu nguồn đã mô tả rõ sự kiện, trạng thái, người phụ trách và các mốc thời gian. Tableau không thể tự suy ra chính xác thời gian làm việc chỉ từ hai timestamp nếu doanh nghiệp có giờ làm việc, ngày nghỉ, nhiều múi giờ hoặc quy tắc tạm dừng SLA. Những quy tắc đó phải được chuẩn hóa trước trong data model hoặc lớp chuẩn bị dữ liệu.

Bài học này hướng dẫn **chuẩn hóa vòng đời yêu cầu hỗ trợ và định nghĩa thời gian xử lý bằng Tableau**. Bạn sẽ thiết kế lifecycle event model, phân biệt thời gian phản hồi, thời gian giải quyết, thời gian chờ và thời gian nhân viên thực sự làm việc; chuẩn hóa SLA calendar; chuẩn bị dữ liệu theo grain; xây calculated fields và LOD expressions; thiết kế dashboard vận hành; kiểm tra số liệu và chuyển kết quả thành quyết định cải thiện dịch vụ.

Sau bài học, bạn có thể:

- Xác định vòng đời và các trạng thái hợp lệ của một yêu cầu hỗ trợ.
- Thiết kế event log có timestamp, actor, trạng thái trước/sau và nguồn thay đổi.
- Phân biệt first response, first resolution, final resolution, elapsed time và active handling time.
- Định nghĩa thời gian làm việc, ngày nghỉ, múi giờ và pause rule cho SLA.
- Xây dựng mô hình dữ liệu ticket, event, assignment và work log.
- Tính thời gian theo lịch thực tế thay vì dùng phép trừ timestamp đơn giản.
- Dùng Tableau relationships, LOD và calculated fields để phân tích ticket.
- Tính SLA attainment, backlog aging, reopen rate và resolution time.
- Thiết kế dashboard theo dõi lifecycle, SLA, backlog và năng suất.
- Kiểm tra duplicate event, timestamp sai, trạng thái không hợp lệ và lỗi join.
- Đối soát chỉ số với hệ thống ticket nguồn và xử lý ngoại lệ.
- Xây dựng quy trình review và cải thiện chất lượng hỗ trợ.

Bài thuộc chương **Dự án BI tự chọn** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

> **Tình huống minh họa:** Bộ phận Customer Support muốn xây dashboard Tableau theo dõi yêu cầu hỗ trợ. Nhóm cần đo thời gian phản hồi lần đầu và thời gian giải quyết theo lịch làm việc 09:00–17:00 từ thứ Hai đến thứ Sáu, loại trừ ngày lễ. Thời gian chờ khách hàng có thể tạm dừng đồng hồ SLA nếu chính sách dịch vụ cho phép; thời gian chờ nội bộ vẫn tiếp tục tính. Nhóm cũng cần tách yêu cầu đã mở lại và yêu cầu chưa được xử lý khỏi các ticket đã hoàn tất.

## 1. Xác định câu hỏi nghiệp vụ

### 1.1. Dashboard cần hỗ trợ quyết định nào?

Các câu hỏi phổ biến:

- Bao nhiêu yêu cầu mới được tạo trong ngày, tuần hoặc tháng?
- Bao nhiêu yêu cầu đang mở và đã quá hạn?
- Khách hàng chờ phản hồi đầu tiên bao lâu?
- Thời gian giải quyết trung vị và phân vị 90 là bao nhiêu?
- Tỷ lệ đáp ứng SLA thay đổi theo mức ưu tiên như thế nào?
- Nhóm sản phẩm hoặc kênh nào có backlog tăng?
- Ticket nào bị mở lại nhiều lần?
- Thời gian chờ khách hàng và thời gian chờ nội bộ chiếm bao nhiêu?
- Nhân viên đang xử lý bao nhiêu ticket và dành bao nhiêu thời gian làm việc thực tế?
- Vấn đề nào thường xuyên kéo dài thời gian giải quyết?

Mỗi câu hỏi cần gắn với hành động. Ví dụ, backlog tăng ở nhóm thanh toán có thể cần bổ sung ca trực, cải thiện tài liệu tự phục vụ hoặc xử lý nguyên nhân gốc trong quy trình thanh toán.

### 1.2. Phân biệt số lượng, thời gian và chất lượng

| Nhóm | Chỉ số ví dụ | Quyết định hỗ trợ |
|---|---|---|
| Volume | Tickets created, resolved, reopened | Phân bổ năng lực |
| Responsiveness | First response time, response SLA | Điều chỉnh trực và phân luồng |
| Resolution | Resolution time, resolution SLA | Tìm điểm nghẽn xử lý |
| Backlog | Open tickets, aging buckets | Ưu tiên xử lý tồn |
| Waiting | Customer wait, internal wait | Cải thiện handoff |
| Quality | Reopen rate, repeat contact | Cải thiện chất lượng giải pháp |
| Effort | Agent handling time | Lập kế hoạch năng lực |
| Experience | CSAT, complaint rate | Đánh giá trải nghiệm |

Không dùng một chỉ số thay cho chỉ số khác. Thời gian ticket tồn tại không phải thời gian nhân viên thực sự làm việc; tỷ lệ giải quyết trong SLA không tự động chứng minh khách hàng hài lòng.

### 1.3. Chốt phạm vi báo cáo

Trước khi xây Tableau workbook, thống nhất:

- Loại yêu cầu được tính.
- Kênh hỗ trợ nằm trong phạm vi.
- Ticket test, spam hoặc duplicate có bị loại không.
- Mức ưu tiên và SLA policy.
- Múi giờ nghiệp vụ.
- Ngày bắt đầu và kết thúc kỳ báo cáo.
- Đơn vị đếm là ticket, conversation hay case.
- Cách xử lý ticket chuyển nhóm, mở lại và gộp ticket.

Nếu một yêu cầu được tạo qua chat rồi chuyển thành ticket, phải quyết định đó là một case có nhiều channel touchpoint hay hai đối tượng riêng.

## 2. Chuẩn hóa vòng đời yêu cầu hỗ trợ

### 2.1. Trạng thái chuẩn

Một lifecycle tham khảo:

| Trạng thái chuẩn | Ý nghĩa |
|---|---|
| NEW | Đã tiếp nhận, chưa phân loại hoặc giao xử lý |
| OPEN | Đã ghi nhận và đang chờ xử lý |
| IN_PROGRESS | Nhân viên đang xử lý |
| PENDING_CUSTOMER | Đang chờ thông tin hoặc hành động từ khách hàng |
| PENDING_INTERNAL | Đang chờ bộ phận nội bộ |
| PENDING_VENDOR | Đang chờ nhà cung cấp bên ngoài |
| RESOLVED | Đã đưa ra giải pháp và đánh dấu giải quyết |
| CLOSED | Đã đóng theo quy tắc xác nhận/auto-close |
| REOPENED | Khách hàng phản hồi hoặc vấn đề tái xuất hiện sau giải quyết |
| CANCELLED | Yêu cầu bị hủy theo lý do hợp lệ |
| SPAM | Yêu cầu không hợp lệ hoặc spam |

Tên trạng thái nguồn có thể khác. Cần mapping từ trạng thái nguồn sang trạng thái chuẩn và giữ giá trị nguồn để audit.

### 2.2. State transition

Không phải mọi chuyển đổi đều hợp lệ. Ví dụ:

- NEW → OPEN.
- OPEN → IN_PROGRESS.
- IN_PROGRESS → PENDING_CUSTOMER.
- PENDING_CUSTOMER → IN_PROGRESS.
- IN_PROGRESS → RESOLVED.
- RESOLVED → REOPENED.
- REOPENED → IN_PROGRESS.
- RESOLVED → CLOSED.

Các chuyển đổi như CLOSED → IN_PROGRESS có thể bị cấm hoặc cần quy trình reopen riêng. Quy tắc phụ thuộc hệ thống ticket và chính sách vận hành.

### 2.3. Lifecycle event

Thay vì chỉ lưu trạng thái hiện tại, nên lưu event cho mỗi lần thay đổi:

| Trường | Ý nghĩa |
|---|---|
| Event ID | Khóa duy nhất của sự kiện |
| Ticket ID | Khóa yêu cầu hỗ trợ |
| Event At | Thời điểm nghiệp vụ xảy ra |
| Received At | Thời điểm kho dữ liệu nhận event |
| Old Status | Trạng thái trước thay đổi |
| New Status | Trạng thái sau thay đổi |
| Actor ID | Người hoặc hệ thống thực hiện |
| Actor Type | Agent, Customer, System, Bot |
| Event Type | Created, Status Changed, Message Sent, Assigned |
| Visibility | Public hoặc Internal |
| Source System | Hệ thống phát sinh |
| Reason Code | Lý do thay đổi nếu có |

Event At và Received At cần tách biệt. Event đến muộn không được làm thay đổi thứ tự nghiệp vụ theo thời điểm nhận dữ liệu.

### 2.4. Giữ lịch sử thay đổi

Không ghi đè trạng thái cũ trong bảng ticket rồi kỳ vọng có thể tái tạo thời gian chờ. Cần lưu event history hoặc interval history để biết ticket ở từng trạng thái trong khoảng nào.

Nếu nguồn không có lịch sử trạng thái, dữ liệu chỉ cho biết trạng thái hiện tại; không thể tính chính xác thời gian từng giai đoạn trong quá khứ. Hãy ghi rõ giới hạn này thay vì ước lượng như dữ liệu quan sát thực tế.

## 3. Chuẩn hóa các mốc thời gian

### 3.1. Các timestamp cốt lõi

| Timestamp | Định nghĩa cần thống nhất |
|---|---|
| Created At | Thời điểm ticket được tiếp nhận hợp lệ |
| First Human Response At | Phản hồi công khai đầu tiên do nhân viên thực hiện |
| First Assigned At | Lần đầu được giao cho nhóm hoặc agent |
| First In Progress At | Lần đầu bắt đầu trạng thái xử lý |
| First Resolved At | Lần đầu chuyển sang RESOLVED |
| Last Reopened At | Lần mở lại gần nhất |
| Final Resolved At | Lần giải quyết cuối sau lần mở lại gần nhất |
| Closed At | Thời điểm đóng theo quy tắc hệ thống |
| Last Updated At | Lần cập nhật gần nhất |
| As Of At | Mốc thời gian dùng để tính backlog/aging |

### 3.2. Định nghĩa first human response

First Human Response At không nên tính:
- Email xác nhận tự động.
- Tin nhắn chatbot tự động nếu policy không coi là phản hồi của nhân viên.
- Ghi chú nội bộ.
- Event phân công.
- Trạng thái hệ thống tự đổi.

Có thể tính một phản hồi công khai của agent hoặc nhóm hỗ trợ theo chính sách. Nếu bot được tính là phản hồi, hãy tạo metric riêng như First Automated Acknowledgement để không trộn với thời gian phản hồi của con người.

### 3.3. First resolution và final resolution

- First Resolution: lần đầu ticket chuyển sang RESOLVED.
- Reopened: ticket được mở lại sau lần giải quyết.
- Final Resolution: lần RESOLVED cuối cùng sau lần mở lại gần nhất.
- Closed: ticket kết thúc theo quy tắc đóng, có thể sau một khoảng xác nhận.

Không ghi đè First Resolved At khi ticket mở lại. Giữ cả lần giải quyết đầu và lần giải quyết cuối để đo chất lượng giải pháp và thời gian hoàn tất cuối cùng.

### 3.4. Lưu timestamp theo UTC

Khuyến nghị lưu timestamp kỹ thuật theo UTC và chuyển sang timezone nghiệp vụ khi hiển thị hoặc áp dụng lịch làm việc.

Cần ghi:
- Source timezone.
- Chuẩn timezone trong warehouse.
- Quy tắc xử lý daylight saving time nếu có.
- Timezone của lịch SLA.
- Timezone dashboard hiển thị.

Không giả định timestamp không có offset luôn là UTC. Nếu nguồn gửi giờ địa phương nhưng không kèm timezone, cần xác định timezone theo nguồn hoặc region.

## 4. Định nghĩa các loại thời gian xử lý

### 4.1. Elapsed time

Elapsed Time là thời gian thực trôi qua giữa hai mốc, không loại giờ nghỉ hoặc ngày lễ.

Ví dụ:
- Ticket tạo 16:30 thứ Hai.
- Phản hồi 09:15 thứ Ba.
- Elapsed time là 16 giờ 45 phút.

Chỉ số này hữu ích để mô tả thời gian khách hàng thực sự chờ theo đồng hồ liên tục, nhưng không phải lúc nào cũng phù hợp với SLA làm việc.

### 4.2. Business elapsed time

Business Elapsed Time là tổng thời gian giao nhau giữa khoảng ticket và các khoảng mở cửa của lịch hỗ trợ. Nó loại thời gian ngoài giờ và ngày nghỉ theo calendar.

Ví dụ:
- Thứ Hai làm việc 09:00–17:00.
- Ticket tạo 16:30 thứ Hai.
- Phản hồi 09:15 thứ Ba.
- Business elapsed = 30 phút thứ Hai + 15 phút thứ Ba = 45 phút.

### 4.3. SLA clock time

SLA Clock Time là thời gian được tính theo hợp đồng hoặc chính sách SLA. Nó có thể tạm dừng ở một số trạng thái.

Ví dụ:
- PENDING_CUSTOMER: tạm dừng nếu SLA policy quy định.
- PENDING_INTERNAL: tiếp tục tính nếu nội bộ chịu trách nhiệm.
- PENDING_VENDOR: tùy hợp đồng; không tự động tạm dừng.
- RESOLVED/CLOSED: đồng hồ giải quyết dừng theo định nghĩa.
- REOPENED: bắt đầu lại hoặc tiếp tục đồng hồ theo policy.

SLA clock time thường là business elapsed time sau khi áp dụng pause rules.

### 4.4. Active handling time

Active Handling Time là tổng thời gian nhân viên thực sự dành để xử lý ticket, thường lấy từ work log hoặc agent activity interval đã được chuẩn hóa.

Không suy ra active handling time bằng cách lấy thời gian ticket tồn tại trừ thời gian chờ. Nhân viên có thể xử lý nhiều ticket xen kẽ; ticket có thể ở IN_PROGRESS nhưng agent không làm việc liên tục.

Nếu hai agent cùng làm một ticket trong cùng khoảng thời gian, tổng labor effort có thể lớn hơn elapsed time. Đây không phải lỗi nếu mục tiêu là đo tổng công sức nhân sự.

### 4.5. Waiting time

Tách ít nhất:
- Customer Waiting Time.
- Internal Waiting Time.
- Vendor Waiting Time.
- Queue Waiting Time.

Mỗi loại có thể có cách tính SLA khác nhau. Một trạng thái PENDING_INTERNAL có thể là thời gian chờ giữa hai nhóm nhưng vẫn nằm trong trách nhiệm tổ chức.

## 5. Định nghĩa SLA và pause rules

### 5.1. Hai SLA thường gặp

First Response SLA: thời gian tối đa từ lúc ticket đủ điều kiện được tiếp nhận đến phản hồi công khai đầu tiên của nhân viên.

Resolution SLA: thời gian tối đa từ lúc ticket đủ điều kiện đến khi đạt trạng thái giải quyết theo policy.

Hai SLA có thể dùng target khác nhau theo priority, channel, customer contract hoặc service calendar.

### 5.2. SLA target theo priority

Ví dụ policy minh họa:

| Priority | First response target | Resolution target |
|---|---:|---:|
| P1 Critical | 15 business minutes | 120 business minutes |
| P2 High | 60 business minutes | 240 business minutes |
| P3 Normal | 240 business minutes | 1.440 business minutes |
| P4 Low | 480 business minutes | 2.400 business minutes |

Đây chỉ là số giả định để minh họa. Doanh nghiệp phải lấy target từ hợp đồng, quy định dịch vụ và năng lực vận hành được phê duyệt.

### 5.3. Pause rule

Mỗi SLA policy cần ghi rõ:
- Trạng thái nào tạm dừng.
- Trạng thái nào tiếp tục tính.
- Thời điểm pause bắt đầu.
- Thời điểm resume.
- Có giới hạn thời gian chờ không.
- Có yêu cầu bằng chứng gửi yêu cầu cho khách hàng không.
- Ticket mở lại có reset hay tiếp tục đồng hồ.
- Priority thay đổi giữa vòng đời thì target áp dụng ra sao.

Không tự tạm dừng SLA vì ticket chuyển sang PENDING_INTERNAL. Nếu tổ chức chịu trách nhiệm nội bộ, việc tạm dừng sẽ làm đẹp chỉ số nhưng che giấu thời gian xử lý thực tế.

### 5.4. SLA policy version

Policy có thể thay đổi theo thời gian. Lưu:
- SLA Policy ID.
- Version.
- Effective From/To.
- Priority.
- Service Calendar ID.
- Response Target.
- Resolution Target.
- Pause Status Set.
- Reopen Rule.

Gắn policy version tại thời điểm ticket được áp dụng hoặc theo quy tắc hợp đồng. Không tính lại lịch sử bằng policy mới nếu không có yêu cầu restatement được phê duyệt.

## 6. Chuẩn hóa lịch làm việc

### 6.1. Business calendar

Một calendar cần có:
- Timezone.
- Ngày làm việc.
- Giờ mở và đóng.
- Ca làm việc nếu có nhiều ca.
- Ngày nghỉ lễ.
- Ngày nghỉ đặc biệt.
- Lịch riêng theo region hoặc hợp đồng.
- Effective date.

Ví dụ lịch minh họa:
- Thứ Hai đến thứ Sáu: 09:00–17:00.
- Thứ Bảy, Chủ Nhật: nghỉ.
- Ngày lễ theo lịch công ty: nghỉ.
- Không có ca qua đêm trong ví dụ cơ bản.

### 6.2. Calendar interval table

Để tính chính xác business minutes, nên tạo bảng có một dòng cho mỗi khoảng làm việc:

| Calendar ID | Open At UTC | Close At UTC | Work Date | Timezone |
|---|---|---|---|---|
| VN_STD | 2026-03-02 02:00 | 2026-03-02 10:00 | 2026-03-02 | Asia/Ho_Chi_Minh |
| VN_STD | 2026-03-03 02:00 | 2026-03-03 10:00 | 2026-03-03 | Asia/Ho_Chi_Minh |
| VN_STD | 2026-03-04 02:00 | 2026-03-04 10:00 | 2026-03-04 | Asia/Ho_Chi_Minh |

Các timestamp UTC ở bảng là ví dụ cho giờ 09:00–17:00 tại Việt Nam (UTC+7). Ngày nghỉ không có interval. Nếu một ngày có hai ca, lưu hai interval riêng.

### 6.3. Vì sao không dùng DATEDIFF đơn giản?

DATEDIFF('minute', [Created At], [Resolved At]) đo khoảng cách phút theo timestamp, không tự biết:
- Giờ mở cửa.
- Ngày lễ.
- Cuối tuần.
- Ca làm việc.
- Pause status.
- Timezone hoặc daylight saving.
- Lịch riêng theo hợp đồng.

Một calculated field đơn giản chỉ phù hợp với elapsed time. Business/SLA minutes nên được tính ở warehouse/ETL bằng cách giao khoảng thời gian ticket với calendar intervals.

### 6.4. Xử lý thay đổi lịch

Khi lịch hỗ trợ thay đổi, lưu effective date và version. Nếu lịch lịch sử bị sửa ngược, KPI cũ có thể thay đổi. Hãy giữ snapshot hoặc version calendar để tái tạo kết quả đã công bố.

## 7. Mô hình dữ liệu cho Tableau

### 7.1. Các bảng chính và grain

| Bảng | Grain | Nội dung |
|---|---|---|
| Fact Ticket | Một dòng mỗi Ticket ID | Ngày tạo, priority, channel, current status, summary metrics |
| Fact Ticket Event | Một dòng mỗi event | Lifecycle, message, assignment và timestamp |
| Fact Status Interval | Một dòng mỗi khoảng trạng thái của ticket | Start/end, status, clock category |
| Fact Work Log | Một dòng mỗi work interval của agent | Agent, ticket, start/end, effort |
| Fact Ticket Snapshot | Một dòng mỗi ticket tại mỗi snapshot time | Backlog lịch sử |
| Dim Agent | Một dòng mỗi agent version | Team, role, manager |
| Dim Priority | Một dòng mỗi priority | Mức ưu tiên |
| Dim Channel | Một dòng mỗi channel | Email, chat, phone, portal |
| Dim Product/Service | Một dòng mỗi dịch vụ | Product, service line |
| Dim SLA Policy | Một dòng mỗi policy version | Target và pause rules |
| Dim Business Calendar | Một dòng mỗi working interval | Open/close time, timezone, holiday |

### 7.2. Fact Ticket

Bảng ticket giúp phân tích ở grain ticket và tránh đếm lặp khi join event. Có thể chứa:
- Ticket ID.
- Created At.
- First Human Response At.
- First Resolved At.
- Final Resolved At.
- Closed At.
- Current Status.
- Priority.
- Channel.
- Assigned Team.
- SLA Policy Version.
- First Response Business Minutes.
- Resolution SLA Clock Minutes.
- Current Backlog Age Business Minutes.

Các trường tổng hợp cần có lineage về nguồn và logic tính.

### 7.3. Fact Ticket Event

Event table phục vụ phân tích lifecycle và truy nguyên:
- Ticket ID.
- Event ID.
- Event At.
- Event Type.
- Old/New Status.
- Actor.
- Visibility.
- Assignment/team change.
- Reason code.

Không join Fact Ticket với Fact Ticket Event rồi cộng các measure ticket-level mà không xét fanout. Một ticket có nhiều event; một dòng ticket có thể bị nhân thành nhiều dòng.

### 7.4. Fact Status Interval

Từ event log, tạo khoảng trạng thái:
- Ticket ID.
- Status.
- Segment Start.
- Segment End.
- Duration Elapsed Seconds.
- Business Minutes.
- SLA Clock Category.
- SLA Policy Version.

Mỗi interval bắt đầu ở một event trạng thái và kết thúc ở event tiếp theo hoặc As Of At cho ticket đang mở.

### 7.5. Tableau relationships và joins

Ưu tiên logical relationships khi các bảng có grain khác nhau và Tableau cần giữ aggregation ở từng logical table. Physical join chỉ dùng khi hiểu rõ cardinality và kết quả nhân dòng.

Kiểm tra:
- Ticket ID có duy nhất trong Fact Ticket không?
- Event ID có duy nhất trong Fact Ticket Event không?
- Mỗi interval có đúng một Ticket ID và một khoảng thời gian không?
- Work log có thể chồng lấn không?
- Relationship có làm tăng số ticket hoặc tổng effort không?

Sau khi kết nối, so sánh COUNTD(Ticket ID), event count và tổng duration với nguồn trước khi xây dashboard.

## 8. Tạo status intervals và tính business minutes

### 8.1. Từ event sang interval

Giả sử event log có các dòng trạng thái theo thứ tự thời gian. Dùng LEAD để lấy event tiếp theo làm thời điểm kết thúc interval hiện tại.

### 8.2. SQL ví dụ tạo khoảng trạng thái và giao với lịch làm việc

Ví dụ PostgreSQL dưới đây giả định:
- Event timestamp và calendar interval đều được lưu dưới dạng timestamptz UTC.
- ticket_status_events chỉ chứa status transition đã chuẩn hóa.
- business_calendar_intervals chỉ chứa khoảng mở cửa hợp lệ, không có ngày nghỉ.
- new_status là trạng thái bắt đầu tại event_at.
- SLA pause ở PENDING_CUSTOMER; PENDING_INTERNAL vẫn tiếp tục tính.
- RESOLVED, CLOSED và CANCELLED dừng đồng hồ giải quyết.
- event_id là khóa dùng để sắp xếp ổn định khi hai event có cùng timestamp.

~~~sql
WITH params AS (
    SELECT TIMESTAMPTZ '2026-03-05 05:00:00+00' AS as_of_utc
),
ordered_events AS (
    SELECT
        ticket_id,
        event_id,
        new_status,
        event_at AS segment_start,
        COALESCE(
            LEAD(event_at) OVER (
                PARTITION BY ticket_id
                ORDER BY event_at, event_id
            ),
            (SELECT as_of_utc FROM params)
        ) AS segment_end
    FROM ticket_status_events
    WHERE event_type IN ('TICKET_CREATED', 'STATUS_CHANGED')
      AND event_at <= (SELECT as_of_utc FROM params)
),
classified_segments AS (
    SELECT
        ticket_id,
        new_status,
        segment_start,
        segment_end,
        CASE
            WHEN new_status = 'PENDING_CUSTOMER' THEN 'PAUSED'
            WHEN new_status IN ('RESOLVED', 'CLOSED', 'CANCELLED') THEN 'STOPPED'
            ELSE 'RUNNING'
        END AS sla_clock_state
    FROM ordered_events
    WHERE segment_end > segment_start
),
calendar_overlap AS (
    SELECT
        s.ticket_id,
        s.sla_clock_state,
        GREATEST(s.segment_start, c.open_at_utc) AS overlap_start,
        LEAST(s.segment_end, c.close_at_utc) AS overlap_end
    FROM classified_segments s
    JOIN business_calendar_intervals c
      ON c.calendar_id = 'VN_STD'
     AND c.open_at_utc < s.segment_end
     AND c.close_at_utc > s.segment_start
),
ticket_clock AS (
    SELECT
        ticket_id,
        SUM(
            CASE
                WHEN sla_clock_state = 'RUNNING'
                THEN EXTRACT(EPOCH FROM (overlap_end - overlap_start)) / 60.0
                ELSE 0
            END
        ) AS running_business_minutes,
        SUM(
            CASE
                WHEN sla_clock_state = 'PAUSED'
                THEN EXTRACT(EPOCH FROM (overlap_end - overlap_start)) / 60.0
                ELSE 0
            END
        ) AS paused_business_minutes
    FROM calendar_overlap
    WHERE overlap_end > overlap_start
    GROUP BY ticket_id
)
SELECT
    ticket_id,
    running_business_minutes,
    paused_business_minutes
FROM ticket_clock
ORDER BY ticket_id;
~~~

Đây là ví dụ minh họa logic interval. Trong production cần xử lý ticket chưa có status event đầu tiên, ticket chưa đóng, calendar theo từng ticket/region/contract, priority change, event đến muộn và status transition bị trùng. as_of_utc phải là mốc snapshot được cố định cho một lần chạy báo cáo; không nên dùng một timestamp khác nhau cho từng dòng trong cùng một lần đối soát. Nguồn phải ghi một event TICKET_CREATED với new_status ban đầu cho mỗi ticket; nếu nguồn không có event này, cần tạo trạng thái mở đầu từ bảng ticket trước khi chạy LEAD. Ví dụ này dùng một calendar VN_STD chung cho tất cả ticket; production phải chọn calendar theo SLA policy của từng ticket.

### 8.3. Tính first response business minutes

First response business minutes được tính bằng tổng phần giao giữa khoảng [Created At, First Human Response At] và calendar intervals tương ứng.

Với ticket chưa có phản hồi, dùng As Of At để tính thời gian đã chờ; đồng thời giữ First Human Response At là null. Không ghi một timestamp giả để làm cho ticket trông như đã được phản hồi.

### 8.4. Tính SLA due time

Due time có thể được tính bằng cách cộng target business minutes vào thời điểm bắt đầu SLA, bỏ qua khoảng ngoài giờ và áp dụng pause rules. Với ticket có nhiều lần pause/resume, due time phải phản ánh các interval thực tế.

Nên tính và lưu:
- First Response Due At.
- Resolution Due At.
- SLA Clock Minutes.
- SLA Policy Version.
- As Of At.

Tableau có thể hiển thị và phân tích các trường này. Việc tính due time theo calendar phức tạp nên được thực hiện ở lớp dữ liệu có thể kiểm thử.

## 9. Chuẩn hóa bộ KPI thời gian

### 9.1. First Response Time

First Response Time = First Human Response At − Created At.

Báo cáo cả:
- Elapsed minutes.
- Business minutes.
- SLA clock minutes nếu response SLA có pause rule riêng.

Không dùng timestamp auto acknowledgement thay cho first human response.

### 9.2. Resolution Time

Cần nêu rõ đang đo:
- Time to First Resolution.
- Time to Final Resolution.
- Cumulative SLA Clock Time across reopen cycles.
- Wall-clock time from creation to final resolution.

Một ticket được giải quyết, mở lại và giải quyết lần nữa có nhiều mốc. Một con số duy nhất không thể diễn tả hết chất lượng xử lý.

### 9.3. Backlog Age

Backlog Age là thời gian từ Created At đến As Of At đối với ticket chưa ở trạng thái kết thúc. Có thể hiển thị:
- Calendar age.
- Business age.
- SLA clock age.

Không dùng Resolved At của ticket đã hoàn tất để tính backlog hiện tại.

### 9.4. Active Handling Time

Active Handling Time = Tổng thời lượng work interval hợp lệ của agent gắn với ticket.

Nếu agent work log có interval chồng lấn của cùng agent trên cùng ticket, cần deduplicate hoặc hợp nhất khoảng trước khi cộng. Nếu nhiều agent làm song song, tổng effort có thể lớn hơn elapsed duration; cần nêu rõ đơn vị là agent-minutes.

### 9.5. Waiting Time

Tách ít nhất:
- Customer Waiting Time.
- Internal Waiting Time.
- Vendor Waiting Time.
- Queue Waiting Time.

Tổng waiting time không nhất thiết bằng elapsed resolution time nếu ngoài giờ, resolved intervals hoặc các trạng thái khác bị loại theo policy.

## 10. Phân tích reopen, transfer và priority change

### 10.1. Reopen rate

Reopen Rate = Số ticket đã resolved nhưng có ít nhất một lần chuyển sang REOPENED / Số ticket đã resolved trong population được chọn × 100%.

Định nghĩa cần chốt:
- Một ticket mở lại nhiều lần chỉ đếm một lần hay nhiều lần?
- Reopen do khách hàng hay do agent?
- Reopen trong bao nhiêu ngày sau resolve?
- Ticket reopen có được xem là một vòng resolution mới không?

### 10.2. Transfer

Ticket có thể chuyển team hoặc agent nhiều lần. Nên lưu Assignment Event/Interval để đo:
- Số lần chuyển.
- Thời gian trong queue.
- Thời gian chờ assignment.
- Team đầu tiên và team cuối.
- Team chịu trách nhiệm tại từng interval.

Không reset Created At hoặc ticket age khi chuyển nhóm. Nếu có SLA riêng theo team, phải tách SLA của ticket và SLA nội bộ của từng queue.

### 10.3. Priority change

Nếu priority thay đổi, cần policy:
- Target được cố định tại lúc tạo ticket.
- Target thay đổi từ thời điểm priority mới có hiệu lực.
- Recalculate due time từ đầu theo policy.

Không chọn cách tính sau khi xem kết quả. Lưu priority history và policy version để giải thích SLA.

### 10.4. Merge và duplicate ticket

Nếu ticket được gộp, giữ mapping ticket gốc và ticket đích. Xác định:
- Ticket nào là đơn vị đếm.
- Created At lấy từ ticket đầu hay ticket còn hiệu lực.
- Event lịch sử được giữ ra sao.
- Thời gian xử lý được gộp hay tách.

Không tự loại duplicate chỉ dựa trên subject giống nhau.

## 11. Tạo calculated fields trong Tableau

### 11.1. First Human Response At bằng FIXED LOD

Giả sử nguồn event có:
- Ticket ID.
- Event At.
- Event Type.
- Actor Type.
- Visibility.
- Is Automated.

Calculated field First Human Response At:

~~~tableau
{ FIXED [Ticket ID] :
    MIN(
        IF [Event Type] = "MESSAGE_SENT"
            AND [Actor Type] = "AGENT"
            AND [Visibility] = "PUBLIC"
            AND NOT [Is Automated]
        THEN [Event At]
        END
    )
}
~~~

LOD lấy thời điểm sớm nhất thỏa điều kiện ở cấp Ticket ID. Điều kiện phải khớp định nghĩa first human response của tổ chức. Nếu event nguồn ghi loại phản hồi khác, thay bằng mapping chuẩn.

### 11.2. First Response Elapsed Minutes

~~~tableau
IF ISNULL([First Human Response At]) THEN
    NULL
ELSE
    DATEDIFF(
        'second',
        [Created At],
        [First Human Response At]
    ) / 60.0
END
~~~

Dùng giây rồi chia 60 để tránh việc DATEDIFF('minute') chỉ đếm ranh giới phút. Đây là elapsed minutes, chưa loại giờ nghỉ.

### 11.3. First Response Business Minutes

Nếu nguồn đã chuẩn hóa business minutes:

~~~tableau
[First Response Business Minutes]
~~~

Đây là field được nạp từ warehouse/ETL. Không tạo field này bằng cách trừ hai timestamp nếu SLA dùng lịch làm việc, ngày lễ hoặc pause rules.

### 11.4. Resolution SLA Clock Minutes

~~~tableau
[Resolution SLA Clock Minutes]
~~~

Trường này nên được tính từ status intervals và SLA policy. Với ticket đang mở, giá trị là clock đã tích lũy đến As Of At; với ticket đã resolve, giá trị kết thúc theo rule reopen/close đã thống nhất.

### 11.5. Ticket Age Elapsed Minutes

Có thể dùng parameter As Of Timestamp để kết quả tái lập:

~~~tableau
IF [Current Status] IN ("RESOLVED", "CLOSED", "CANCELLED", "SPAM") THEN
    NULL
ELSE
    DATEDIFF(
        'second',
        [Created At],
        [As Of Timestamp]
    ) / 60.0
END
~~~

Không dùng NOW() nếu cần tái tạo chính xác báo cáo lịch sử. Nếu dùng NOW(), kết quả thay đổi mỗi lần workbook được mở hoặc refresh và có thể phụ thuộc timezone của môi trường thực thi.

### 11.6. First Response SLA Eligible

Ticket đã phản hồi hoặc đã đến hạn phản hồi được đưa vào mẫu số:

~~~tableau
NOT ISNULL([First Human Response At])
OR [As Of Timestamp] >= [First Response Due At]
~~~

Ticket chưa phản hồi nhưng vẫn còn trong thời hạn SLA chưa nên được tính là fail. Khi đã quá due time mà chưa phản hồi, ticket trở thành eligible và không đạt SLA.

### 11.7. First Response SLA Met

~~~tableau
IF ISNULL([First Human Response At]) THEN
    FALSE
ELSE
    [First Response Business Minutes]
        <= [First Response Target Minutes]
END
~~~

Nếu tổ chức có response pause rule, dùng trường SLA clock minutes tương ứng thay cho business minutes thuần.

### 11.8. First Response SLA Attainment

Dùng COUNTD ở cấp ticket để tránh đếm một ticket nhiều lần khi workbook kết nối event-level data:

~~~tableau
IF COUNTD(
    IF [First Response SLA Eligible]
    THEN [Ticket ID]
    END
) = 0 THEN
    NULL
ELSE
    COUNTD(
        IF [First Response SLA Eligible]
            AND [First Response SLA Met]
        THEN [Ticket ID]
        END
    )
    /
    COUNTD(
        IF [First Response SLA Eligible]
        THEN [Ticket ID]
        END
    )
END
~~~

Định dạng kết quả thành percentage. Nếu mẫu số bằng 0, nên xử lý trường hợp không có ticket đủ điều kiện bằng BLANK hoặc thông báo phù hợp, không hiển thị 0% gây hiểu nhầm.

### 11.9. Resolution SLA Eligible và Met

Resolution SLA Eligible:

~~~tableau
NOT ISNULL([Final Resolved At])
OR [As Of Timestamp] >= [Resolution Due At]
~~~

Resolution SLA Met:

~~~tableau
IF ISNULL([Final Resolved At]) THEN
    FALSE
ELSE
    [Resolution SLA Clock Minutes]
        <= [Resolution Target Minutes]
END
~~~

Resolution Due At và Resolution SLA Clock Minutes phải dùng cùng pause/reopen policy. Không so một due time không pause với clock time đã pause.

### 11.10. Median và percentile

Các chỉ số nên hiển thị median và percentile cùng average khi phân phối lệch:

~~~tableau
MEDIAN([First Response Business Minutes])
~~~

Tùy connector và nguồn dữ liệu, MEDIAN có thể được xử lý khác nhau hoặc không được hỗ trợ trong một số chế độ. Kiểm tra khả năng của data source; nếu cần percentile chính xác trên dữ liệu lớn, cân nhắc tính ở warehouse hoặc dùng aggregate phù hợp.

## 12. Thứ tự filter và LOD trong Tableau

### 12.1. FIXED LOD và dimension filter

FIXED LOD được tính trước dimension filters trong Tableau order of operations, trừ khi filter được thêm vào context hoặc được xử lý ở lớp dữ liệu. Điều này có thể làm First Human Response At không đổi khi người dùng lọc một thuộc tính event.

### 12.2. Khi nào dùng context filter?

Nếu nghiệp vụ muốn FIXED LOD chỉ tính trên một tập event sau khi lọc, có thể thêm filter liên quan vào context. Tuy nhiên, không đưa mọi filter vào context một cách tùy tiện vì sẽ làm thay đổi phạm vi LOD và hiệu năng.

Với first response per ticket, thường nên xác định event eligibility trong nguồn hoặc calculated field ổn định và dùng ticket-level summary. Khi cần filter theo event class, phải test rõ hành vi.

### 12.3. INCLUDE và EXCLUDE

- FIXED: tính theo dimension được chỉ định, độc lập với các dimension khác trong view.
- INCLUDE: thêm dimension chi tiết vào phép tính.
- EXCLUDE: bỏ dimension khỏi phép tính so với view.

Không chọn LOD chỉ theo cú pháp ngắn. Hãy xác định grain mong muốn, filter order và cách aggregate kết quả.

### 12.4. Tránh nhân bản khi kết hợp fact

Nếu Tableau kết hợp Fact Ticket, Fact Event và Fact Work Log:
- Không kéo event detail vào view rồi SUM ticket-level SLA minutes.
- Dùng relationships hoặc summary table phù hợp.
- Dùng COUNTD(Ticket ID) cho số ticket.
- Dùng LOD hoặc pre-aggregated fact để giữ grain.
- Đối soát số ticket và tổng effort sau khi thêm dimension.

## 13. Thiết kế Tableau dashboard

### 13.1. Trang Service Overview

KPI cards:
- Tickets Created.
- Tickets Resolved.
- Open Backlog.
- First Response Median.
- Resolution Median.
- First Response SLA Attainment.
- Resolution SLA Attainment.
- Reopen Rate.

Bên dưới có trend theo ngày/tuần và breakdown theo priority, channel, team.

### 13.2. Trang SLA Performance

Hiển thị:
- SLA attainment theo priority.
- SLA breach count.
- Near-breach queue.
- First response distribution.
- Resolution distribution.
- Breach reason hoặc category.
- Service calendar và policy version.

Không chỉ hiển thị phần trăm. Cần kèm denominator và số ticket đủ điều kiện.

### 13.3. Trang Backlog and Aging

Nhóm backlog theo:
- 0–4 business hours.
- 4–8 business hours.
- 1–2 business days.
- 3–5 business days.
- Trên 5 business days.

Các ngưỡng là ví dụ; cần điều chỉnh theo SLA và loại dịch vụ. Hiển thị current status, priority, owner team, last update và SLA due time.

### 13.4. Trang Lifecycle and Waiting

Hiển thị:
- Thời gian ở từng trạng thái.
- Customer waiting.
- Internal waiting.
- Vendor waiting.
- Số lần transfer.
- Số lần reopen.
- Tỷ lệ ticket bị mắc ở từng transition.

Trang này giúp tìm bottleneck trong quy trình thay vì chỉ xếp hạng agent.

### 13.5. Trang Agent/Team Workload

Hiển thị:
- Ticket assigned.
- Active backlog.
- New assignments.
- Resolved tickets.
- Work log minutes.
- Handling effort.
- Reassignment count.

Không xếp hạng agent chỉ theo số ticket đóng. Cần xét độ phức tạp, priority, channel, ticket mix và chất lượng giải quyết.

### 13.6. Thiết kế filter và interaction

Các filter thường cần:
- Created Date.
- Priority.
- Channel.
- Product/Service.
- Region.
- Team.
- Agent.
- SLA Policy.

Ghi rõ date basis: filter theo Created At, Resolved At hay Event At. Một dashboard có thể có nhiều trang với date basis khác nhau; tiêu đề hoặc subtitle cần nói rõ.

## 14. Đọc và diễn giải kết quả

### 14.1. SLA attainment giảm

Kiểm tra:
- Ticket volume tăng hay không.
- Priority mix có thay đổi không.
- Staffing và coverage.
- Calendar hoặc policy version.
- Tỷ lệ ticket chờ nội bộ.
- Tỷ lệ ticket chưa có response.
- Event tracking có thiếu không.

Không kết luận agent làm việc kém chỉ từ SLA giảm.

### 14.2. Resolution time tăng nhưng first response ổn định

Có thể điểm nghẽn nằm sau bước phản hồi:
- Thiếu quyền xử lý.
- Chờ nhóm chuyên môn.
- Chờ vendor.
- Thiếu thông tin khách hàng.
- Quy trình escalation.
- Sản phẩm có lỗi phức tạp.

Phân tích status intervals và handoff để xác định nguyên nhân.

### 14.3. Reopen rate tăng

Kiểm tra:
- Giải pháp chưa xử lý nguyên nhân gốc.
- Hướng dẫn khách hàng chưa rõ.
- Ticket bị đóng quá sớm.
- Nhóm hỗ trợ có tiêu chí resolved khác nhau.
- Bug tái xuất hiện.

Reopen rate là tín hiệu chất lượng cần điều tra, không tự chứng minh một agent hoặc team có lỗi.

### 14.4. Backlog tăng

Phân tích:
- Inflow so với outflow.
- Aging distribution.
- Priority mix.
- Queue wait.
- Assignment delay.
- Ticket reopened.
- Capacity theo ca.

Backlog tăng khi inflow vượt outflow trong một khoảng thời gian, nhưng cần xem cả mức độ nghiêm trọng và tuổi tồn.

## 15. Ví dụ thực hành: tính thời gian theo lịch làm việc

### 15.1. Giả định chung

Dùng lịch:
- Thứ Hai–Thứ Sáu, 09:00–17:00.
- Thứ Bảy và Chủ Nhật nghỉ.
- Không có ngày lễ trong các ngày ví dụ.
- Timezone: Asia/Ho_Chi_Minh.
- First response target: 60 business minutes.
- Resolution target: 240 business minutes.
- PENDING_CUSTOMER tạm dừng resolution SLA.
- PENDING_INTERNAL tiếp tục tính.
- First response clock không pause trong ví dụ.
- As Of At: 2026-03-05 12:00 ICT cho ticket chưa hoàn tất.

### 15.2. Dữ liệu ticket minh họa

| Ticket | Created At | First Human Response | Các mốc chính |
|---|---|---|---|
| T-101 | Mon 02 Mar 08:50 | Mon 02 Mar 09:10 | Pending customer 09:40; resume Tue 10:00; resolved Tue 11:00 |
| T-102 | Mon 02 Mar 16:30 | Tue 03 Mar 09:15 | Pending internal Tue 10:00–11:00; resolved Tue 12:00 |
| T-103 | Mon 02 Mar 10:00 | Chưa có | Vẫn OPEN tại Thu 05 Mar 12:00 |
| T-104 | Tue 03 Mar 15:30 | Tue 03 Mar 15:45 | First resolved Tue 16:15; reopened Wed 09:30; final resolved Wed 10:30 |
| T-105 | Tue 03 Mar 16:50 | Wed 04 Mar 09:20 | Resolved Wed 10:10 |

Tất cả thời điểm trong bảng là giờ Việt Nam. Các khoảng trạng thái và event cần có trong nguồn để tính chính xác.

### 15.3. First response business minutes

- T-101: ticket tạo trước giờ mở cửa; đồng hồ bắt đầu lúc 09:00, phản hồi 09:10 → 10 phút.
- T-102: thứ Hai 16:30–17:00 = 30 phút; thứ Ba 09:00–09:15 = 15 phút → 45 phút.
- T-103: chưa phản hồi; đến As Of At, business elapsed = thứ Hai 10:00–17:00 (420 phút) + thứ Ba 09:00–17:00 (480 phút) + thứ Tư 09:00–17:00 (480 phút) + thứ Năm 09:00–12:00 (180 phút) = 1.560 phút.
- T-104: 15 phút.
- T-105: thứ Ba 16:50–17:00 (10 phút) + thứ Tư 09:00–09:20 (20 phút) = 30 phút.

T-103 chưa có response nhưng đã vượt target 60 phút. Khi tính SLA attainment tại As Of At, ticket này đủ điều kiện vào mẫu số và được tính là không đạt.

### 15.4. Resolution SLA clock minutes

- T-101: thứ Hai 09:00–09:40 = 40 phút; PENDING_CUSTOMER pause; thứ Ba 10:00–11:00 = 60 phút → 100 phút.
- T-102: thứ Hai 16:30–17:00 = 30 phút; thứ Ba 09:00–12:00 = 180 phút, bao gồm PENDING_INTERNAL → 210 phút.
- T-103: chưa resolve; đến As Of At đã tích lũy 1.560 phút và vượt target.
- T-104: từ tạo đến first resolved = 45 phút; sau reopen thứ Tư 09:30–10:30 = 60 phút; cumulative active SLA clock = 105 phút nếu policy dừng clock trong trạng thái RESOLVED và tiếp tục khi REOPENED.
- T-105: thứ Ba 16:50–17:00 = 10 phút; thứ Tư 09:00–10:10 = 70 phút → 80 phút.

### 15.5. Bảng kết quả

| Ticket | First response business min | Resolution SLA clock min | Response SLA | Resolution SLA |
|---|---:|---:|---|---|
| T-101 | 10 | 100 | Met | Met |
| T-102 | 45 | 210 | Met | Met |
| T-103 | Chưa phản hồi; age 1.560 | Chưa resolve; age 1.560 | Breached | Breached |
| T-104 | 15 | 105 | Met | Met |
| T-105 | 30 | 80 | Met | Met |

Với target response 60 phút và resolution 240 phút, 4/5 ticket đủ điều kiện đạt mỗi SLA → attainment 80%. Ticket T-103 đã quá hạn tại As Of At nên được tính là breach, dù chưa có mốc hoàn tất.

Trong bốn ticket đã phản hồi, first response business minutes là 10, 45, 15 và 30; median = (15 + 30) / 2 = 22,5 phút. Không đưa T-103 vào median response của ticket đã có phản hồi; theo dõi riêng số ticket chưa phản hồi và overdue.

Trong bốn ticket đã resolve, resolution clock minutes là 100, 210, 105 và 80; median = (100 + 105) / 2 = 102,5 phút. Không đưa ticket chưa resolve vào median resolution time; theo dõi backlog age và overdue riêng.

## 16. Kiểm tra chất lượng và đối soát

### 16.1. Kiểm tra lifecycle

- Event ID duy nhất.
- Ticket ID tồn tại.
- Event At không null.
- Event sequence xác định được khi timestamp trùng.
- State transition hợp lệ.
- Không có Created At sau First Response At.
- Không có Final Resolved At trước Last Reopened At.
- Closed ticket có mốc đóng hợp lệ.
- Current Status khớp event cuối cùng theo policy.

### 16.2. Kiểm tra thời gian

- Duration không âm.
- Segment End lớn hơn Segment Start.
- Status intervals không chồng lấn bất thường.
- Work log interval có start/end hợp lệ.
- Calendar intervals không chồng nhau.
- Ngày lễ không có business interval.
- Timezone được xác định.
- Pause/resume không bị thiếu event.
- Event đến muộn được xử lý theo quy tắc restatement.

### 16.3. Kiểm tra join và aggregation

Sau khi kết nối Tableau:
- So COUNTD(Ticket ID) với nguồn.
- So event count với event source.
- So tổng work minutes với work log source.
- So số ticket theo status.
- So tổng SLA clock minutes trước và sau join.
- Kiểm tra ticket có nhiều event hoặc nhiều work log.
- Xác nhận measure ticket-level không bị nhân dòng.

### 16.4. Đối soát SLA

Chọn một mẫu ticket:
1. Mở lịch sử event gốc.
2. Xác nhận Created At và First Human Response At.
3. Xác nhận trạng thái pause/resume.
4. Tính business minutes thủ công theo calendar.
5. So với warehouse field.
6. So với Tableau view.
7. Ghi lại chênh lệch và nguyên nhân.

Không chỉ đối soát tổng SLA attainment. Một tỷ lệ tổng có thể đúng tình cờ dù nhiều ticket bị tính sai theo hai hướng ngược nhau.

### 16.5. Xử lý event đến muộn

Event có thể được nhận sau khi dashboard đã công bố. Cần:
- Lưu Event At và Received At.
- Xác định thời gian chờ cho late-arriving event.
- Recompute các interval bị ảnh hưởng.
- Ghi version hoặc last recalculated at.
- Hiển thị Data As Of.
- Có quy tắc restatement cho báo cáo đã phát hành.

## 17. Quản trị metric và vận hành dashboard

### 17.1. Metric catalogue

Mỗi KPI cần:
- Metric name.
- Business definition.
- Numerator/denominator.
- Grain.
- Date basis.
- Calendar ID.
- SLA policy version.
- Pause rule.
- Source tables.
- Owner.
- Refresh frequency.
- Effective date.
- Known limitations.

### 17.2. Ownership

Phân công:
- Support Operations: định nghĩa trạng thái và quy trình.
- SLA/Service Owner: target và pause policy.
- Data Engineering: event pipeline, interval calculation và quality tests.
- BI Developer: Tableau model, calculated fields và dashboard.
- Team Lead: review backlog và hành động vận hành.

### 17.3. Refresh và freshness

Dashboard cần hiển thị:
- Last successful refresh.
- Data As Of.
- Late event count.
- Missing event count.
- SLA policy version.
- Calendar version.
- Data quality status.

Không để người dùng hiểu dữ liệu chưa refresh là trạng thái hiện tại.

### 17.4. Phân quyền

Ticket có thể chứa email, số điện thoại, nội dung khiếu nại và dữ liệu cá nhân. Cần:
- Chỉ hiển thị trường cần cho quyết định.
- Mask nội dung nhạy cảm.
- Phân quyền agent/team/manager.
- Kiểm soát export.
- Dùng Tableau user filters hoặc entitlement model khi phù hợp.
- Kiểm tra row-level security bằng tài khoản test.
- Không coi ẩn worksheet là biện pháp bảo mật.

## 18. Checklist nghiệm thu

### Lifecycle và timestamps

- [ ] Trạng thái chuẩn có mapping từ hệ thống nguồn.
- [ ] State transition được tài liệu hóa.
- [ ] Event ID và Ticket ID có quy tắc duy nhất.
- [ ] Event At và Received At tách biệt.
- [ ] First Human Response loại auto reply và internal note.
- [ ] First Resolution và Final Resolution được phân biệt.
- [ ] Reopen và transfer được giữ lịch sử.

### Time and SLA

- [ ] Elapsed, business, SLA clock và active handling time được phân biệt.
- [ ] Calendar có timezone, giờ làm và ngày nghỉ.
- [ ] Pause rules được owner phê duyệt.
- [ ] Target theo priority/contract có version.
- [ ] Ticket chưa phản hồi nhưng đã quá hạn được tính đúng.
- [ ] Ticket chưa resolve được theo dõi trong backlog, không bị loại khỏi breach.
- [ ] Reopen rule và due time được thống nhất.

### Tableau model and dashboard

- [ ] Grain của từng bảng được ghi.
- [ ] Relationships không làm nhân bản measure.
- [ ] LOD và filter order được kiểm tra.
- [ ] COUNTD Ticket ID khớp nguồn.
- [ ] Dashboard có date basis và Data As Of.
- [ ] Có denominator cho SLA attainment.
- [ ] Backlog, reopen, waiting và effort có trang phù hợp.
- [ ] RLS và quyền export được kiểm tra.

### Quality and operations

- [ ] Timestamp và duration tests đạt.
- [ ] Calendar interval không overlap.
- [ ] Late-arriving event có quy tắc.
- [ ] Có sample ticket reconciliation.
- [ ] Có metric owner và runbook.
- [ ] Có quy trình restatement và xử lý incident.

## 19. Bài tập thực hành

Dùng tình huống Customer Support và lịch 09:00–17:00 từ thứ Hai đến thứ Sáu ở phần 15.

### Bài 1 — Chuẩn hóa lifecycle

Tạo mapping từ trạng thái nguồn sang trạng thái chuẩn. Đề xuất ít nhất sáu transition hợp lệ và hai transition cần chặn hoặc review.

### Bài 2 — Thiết kế event schema

Thiết kế event table cho Created, Message Sent, Status Changed, Assigned và Reopened. Giải thích vì sao cần Event At, Received At, Actor Type và Visibility.

### Bài 3 — Phân biệt thời gian

Giải thích khác nhau giữa elapsed time, business elapsed time, SLA clock time và active handling time. Nêu một tình huống mà active handling time lớn hơn elapsed time.

### Bài 4 — Tính first response

Tính business first response minutes cho T-101, T-102, T-103, T-104 và T-105. Nêu cách xử lý T-103 khi chưa có response.

### Bài 5 — Tính resolution SLA

Tính resolution SLA clock minutes cho các ticket đã giải quyết. Giải thích pause ở PENDING_CUSTOMER và vì sao PENDING_INTERNAL vẫn tính trong ví dụ.

### Bài 6 — Thiết kế Tableau LOD

Viết calculated field FIXED LOD để tìm first public human response theo Ticket ID. Nêu điều kiện để loại auto reply và internal note.

### Bài 7 — Tạo SLA attainment

Viết công thức eligible, met và SLA attainment bằng COUNTD. Giải thích vì sao ticket chưa đến due time chưa nên vào mẫu số.

### Bài 8 — Thiết kế dashboard và kiểm soát

Đề xuất bốn trang dashboard, các KPI trên từng trang và ít nhất năm test đối soát trước khi publish.

## 20. Gợi ý tự đối chiếu

### Bài 1

Một mapping có thể là:
- New/Submitted → NEW.
- Assigned/Open → OPEN.
- Working → IN_PROGRESS.
- Waiting for customer → PENDING_CUSTOMER.
- Waiting for internal team → PENDING_INTERNAL.
- Solved → RESOLVED.
- Archived/Closed → CLOSED.
- Reopened → REOPENED.
- Cancelled → CANCELLED.

Transition cần review: CLOSED → IN_PROGRESS nếu không có event reopen; RESOLVED → RESOLVED lặp lại không có reason hoặc event ID khác. Cần quy định theo hệ thống nguồn.

### Bài 2

Event schema cần Event ID, Ticket ID, Event At, Received At, Event Type, Old/New Status, Actor ID/Type, Visibility, Source System và Reason Code. Event At sắp thứ tự nghiệp vụ; Received At đo độ trễ ingestion. Actor Type và Visibility giúp phân biệt phản hồi nhân viên công khai với bot hoặc ghi chú nội bộ.

### Bài 3

Elapsed time chạy liên tục. Business elapsed loại ngoài giờ và ngày nghỉ. SLA clock time áp dụng thêm pause rules. Active handling time là tổng work log của nhân viên. Hai agent làm đồng thời 30 phút trên cùng ticket có thể tạo 60 agent-minutes trong 30 phút elapsed.

### Bài 4

- T-101: 10 business minutes.
- T-102: 45 business minutes.
- T-103: chưa có response; business age đến As Of At là 1.560 phút, đã breach target 60 phút.
- T-104: 15 business minutes.
- T-105: 30 business minutes.

T-103 không được gán timestamp response giả; tính vào mẫu số SLA khi due time đã qua và đánh dấu không đạt.

### Bài 5

- T-101: 40 phút trước pause + 60 phút sau resume = 100.
- T-102: 30 phút thứ Hai + 180 phút thứ Ba = 210. PENDING_INTERNAL tiếp tục tính theo policy.
- T-104: 45 phút đến first resolve + 60 phút sau reopen = 105 cumulative clock minutes nếu resolved interval dừng SLA clock.
- T-105: 10 phút cuối ngày thứ Ba + 70 phút sáng thứ Tư = 80.
- T-103: chưa resolve; age 1.560 phút và breach tại As Of At.

PENDING_CUSTOMER tạm dừng vì ví dụ giả định hợp đồng cho phép. PENDING_INTERNAL vẫn tính vì tổ chức chịu trách nhiệm xử lý.

### Bài 6

Dùng:
~~~tableau
{ FIXED [Ticket ID] :
    MIN(
        IF [Event Type] = "MESSAGE_SENT"
            AND [Actor Type] = "AGENT"
            AND [Visibility] = "PUBLIC"
            AND NOT [Is Automated]
        THEN [Event At]
        END
    )
}
~~~

Cần xác nhận giá trị event type, actor type và visibility đã được chuẩn hóa ở nguồn.

### Bài 7

Eligible = đã có response hoặc As Of At đã qua First Response Due At. Met = đã có response và First Response Business Minutes không vượt target. SLA attainment = COUNTD ticket eligible và met chia COUNTD ticket eligible. Nếu denominator bằng 0, trả BLANK hoặc trạng thái không có dữ liệu.

### Bài 8

Bốn trang có thể là:
1. Service Overview: created, resolved, backlog, response/resolution median, SLA attainment.
2. SLA Performance: breach, near-breach, attainment theo priority và team.
3. Backlog & Lifecycle: aging, status duration, waiting, transfer, reopen.
4. Team Workload: assignment, handling effort, workload và output có điều chỉnh theo ticket mix.

Test đối soát: ticket count; first response sample; resolution clock sample có pause; calendar holiday; duplicate event; join fanout; RLS; refresh freshness.

## Ghi nhớ để áp dụng

Một dashboard hỗ trợ cần bắt đầu từ lifecycle event có lịch sử, không chỉ từ current status. Chuẩn hóa trạng thái, event time, actor, visibility, assignment và các mốc first response/first resolution/final resolution. Giữ Event At khác Received At để xử lý event đến muộn.

Luôn tách elapsed time, business elapsed time, SLA clock time, waiting time và active handling time. Lịch làm việc, ngày nghỉ, timezone và pause rules quyết định SLA; DATEDIFF giữa hai timestamp chỉ đo elapsed time. Hãy tính business minutes và due time ở lớp dữ liệu có thể kiểm thử, rồi đưa kết quả vào Tableau.

Trong Tableau, chọn grain phù hợp, dùng relationships/LOD có chủ đích, tránh fanout và kiểm tra FIXED LOD với filter order. SLA attainment cần denominator rõ, bao gồm ticket đã phản hồi hoặc đã đến hạn; ticket chưa đến hạn không nên bị tính là fail, còn ticket chưa phản hồi nhưng quá hạn phải được tính là breach.

Trước khi publish, hãy xác nhận: **trạng thái có mapping rõ không? first response có loại auto reply không? calendar và pause rule có được owner duyệt không? ticket reopen được tính nhất quán không? SLA denominator có đúng không? sample ticket đã đối soát từ event nguồn đến Tableau chưa?**
