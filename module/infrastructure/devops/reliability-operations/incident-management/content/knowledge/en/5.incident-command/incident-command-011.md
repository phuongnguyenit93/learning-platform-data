# Thiết lập người thay thế khi người phụ trách không thể tham gia

Một incident có thể bắt đầu đúng lúc Technical Lead đang ngoài vùng phủ sóng, người trực database đang xử lý sự cố khác hoặc Communications Lead không thể tham gia cuộc gọi. Đội ứng cứu vẫn phải bảo vệ người dùng và dữ liệu, nhưng không thể chỉ viết “đang chờ người phụ trách” rồi ngừng mọi công việc. Ngược lại, tự ý giao vai cho người chưa có năng lực, quyền truy cập hoặc thẩm quyền phê duyệt có thể khiến tình hình tệ hơn.

**Thiết lập người thay thế** (*designated backup / alternate / succession*) là việc xác định **trước sự cố** ai có thể nhận trách nhiệm khi người phụ trách chính không sẵn sàng; quy định **khi nào kích hoạt**, **cách liên hệ và xác nhận**, **phạm vi quyền**, **bằng chứng bàn giao** và **phương án tiếp theo nếu người thay thế cũng vắng mặt**. Người thay thế không chỉ là tên trong danh bạ: họ phải có khả năng thực sự tiếp nhận công việc trong điều kiện khẩn cấp.

Bài học thuộc chương **Tổ chức chỉ huy** trong module **DEVOPS_INCIDENT_MANAGEMENT**. Module phát triển kỹ năng quản lý sự cố từ phát hiện, phân cấp tác động và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Trọng tâm của bài này là **thiết kế cơ chế dự phòng vai trò và năng lực phản hồi**, khác với việc chỉ bàn giao IC khi kết thúc ca. Các mốc thời gian, quyền và cấu hình trực dưới đây là minh họa; phải được điều chỉnh theo chính sách, quy mô và rủi ro của tổ chức.

> **Nguyên tắc chính:** Khi người chính không thể tham gia, phải có **người được chỉ định và đủ điều kiện nhận vai**, cơ chế kích hoạt có giới hạn thời gian, xác nhận trách nhiệm rõ ràng và lối thoát khi không ai đủ điều kiện. **Thiếu người không tự tạo ra quyền phê duyệt hay quyền thao tác production.**

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt người phụ trách chính, người dự phòng, người kế nhiệm, người được ủy quyền làm thay, người phê duyệt dự phòng và người được gọi hỗ trợ chuyên môn.
2. Xác định các vai trò trọng yếu trong Incident Command cần có ít nhất một đường dự phòng, kể cả các vai ngoài đội kỹ thuật.
3. Thiết kế bảng trực và ma trận năng lực–thẩm quyền–khả dụng, không chỉ sao chép tên thành viên.
4. Tạo quy trình **phát hiện vắng mặt → paging → xác nhận → kích hoạt → cập nhật trạng thái → kiểm chứng**, có đường chuyển cấp khi các đầu mối không phản hồi.
5. Bảo đảm một IC đương nhiệm, owner từng workstream và người thực thi thay đổi đủ quyền; giữ nguyên yêu cầu approval và kiểm soát độc lập.
6. Duy trì hành động giảm thiểu **trong phạm vi được phép** khi chưa có người thay thế phù hợp.
7. Diễn tập các trường hợp người trực mất liên lạc, thiếu approver, người dự phòng quá tải, ca trực nhiều múi giờ và khôi phục sau thay thế.

## 1. Khái niệm cơ bản: backup không phải một bản sao con người

| Khái niệm | Ý nghĩa trong ứng cứu | Ví dụ |
| --- | --- | --- |
| **Primary / người phụ trách chính** | Người đang được giao trách nhiệm đầu tiên cho vai hoặc hệ thống. | DBA on-call phụ trách dữ liệu đơn hàng. |
| **Secondary / người dự phòng** | Người được xác định trước để thay hoặc hỗ trợ khi primary không thể đáp ứng. | DBA dự phòng có thể nhận nhiệm vụ sau khi được kích hoạt. |
| **Tertiary / đường dự phòng tiếp** | Lớp hỗ trợ khi cả primary và secondary không sẵn sàng; có thể là nhóm hoặc cấp khác. | Database Platform Lead hoặc on-call từ nhóm liên quan. |
| **Acting owner / người nhận vai tạm thời** | Người được công bố giữ trách nhiệm cụ thể trong một khoảng thời gian. | D trở thành IC tạm thời lúc 02:18 ICT. |
| **Delegate / người được giao việc** | Nhận một công việc hoặc phần trách nhiệm; không mặc nhiên nhận toàn bộ thẩm quyền của người giao. | TL giao kỹ sư kiểm tra trace read-only. |
| **Successor / người kế nhiệm** | Người nhận trách nhiệm điều phối chính thức khi người trước không còn giữ vai. | IC dự phòng tiếp quản từ IC cũ theo policy. |
| **Approver dự phòng** | Người có quyền phê duyệt thay thế theo danh sách ủy quyền hợp lệ. | Emergency Change Approver trực thứ hai. |
| **SME dự phòng** | Chuyên gia đủ năng lực đánh giá kỹ thuật, có thể chưa có quyền thực thi. | DBA khác hỗ trợ đánh giá replication lag. |

**“Người thay thế” là khái niệm theo trách nhiệm, không chỉ theo chức danh.** Một người có thể thay TL để phân tích phương án nhưng không có quyền thay Operator chạy production. Một lãnh đạo có quyền điều phối không mặc nhiên trở thành Data Owner được phép chấp nhận mất dữ liệu. Một peer đủ năng lực giám sát có thể giúp đánh giá, nhưng chưa chắc là approver theo quy định.

### Ba trạng thái khác nhau

- **Được chỉ định:** tên người dự phòng đã nằm trong roster. Chưa có nghĩa họ đã nhận nhiệm vụ ở sự cố hiện tại.
- **Đã xác nhận khả dụng:** người ấy phản hồi, có thể tham gia trong khung thời gian phù hợp; cần kiểm tra điều kiện và quyền.
- **Đã kích hoạt vai:** vai được giao, người nhận readback, mốc hiệu lực và đầu mối liên quan đã được cập nhật.

Bỏ qua bước giữa dễ dẫn tới “backup trên giấy”: người có tên nhưng không biết họ đang được mong chờ làm gì, không vào được dashboard hoặc đang nghỉ phép.

## 2. Vì sao cơ chế thay thế là một kiểm soát độ tin cậy?

Một thành phần có thể có nhiều replica, nhưng quy trình ứng cứu vẫn có **single point of failure ở con người**. Khi chỉ một người biết cách khôi phục, chỉ một người có quyền truy cập hoặc chỉ một approver có thể phê duyệt emergency change, mọi biện pháp dự phòng kỹ thuật đều có thể bị chậm.

### Các rủi ro nếu không có backup

1. **Chậm nhận biết/tuyên bố incident:** không ai có quyền hoặc sẵn sàng nhận vai IC.
2. **Đứt nhánh điều tra:** SME sở hữu công nghệ quan trọng vắng mặt và không ai đủ năng lực đánh giá.
3. **Tắc thay đổi:** phương án đã được đánh giá nhưng thiếu approver/Operator hợp lệ.
4. **Mất nhịp truyền thông:** không có người giữ status page, Support FAQ hoặc mốc khách hàng.
5. **Nguy cơ thao tác sai:** người không đủ kỹ năng tự thử lệnh production vì áp lực khôi phục.
6. **Độ tin cậy thấp sau handoff:** người mới thiếu dữ kiện và làm lại thao tác không idempotent.
7. **Quá tải nhân sự:** cùng một người bị gọi cho nhiều incident, dẫn đến chuyển ngữ cảnh và kiệt sức.

Vì thế mục tiêu không phải “có đủ hai tên trong bảng” mà là **có một đường phản hồi có thể kiểm chứng cho từng chức năng trọng yếu**.

## 3. Vai trò nào cần được chuẩn bị người thay thế?

Không phải mọi vai phải có một người full-time chờ sẵn. Hãy ưu tiên theo **mức ảnh hưởng nếu vai trống**, khả năng tự động hóa an toàn, thời gian cần phản hồi và yêu cầu chuyên môn/quyền hạn.

| Vai cần bảo đảm liên tục | Rủi ro khi vắng mặt | Người thay thế cần đáp ứng |
| --- | --- | --- |
| **Incident Commander** | Không ai giữ mục tiêu chung, ưu tiên, SEV, escalations. | Hiểu quy trình Incident Command, đủ quyền điều phối cho cấp sự cố. |
| **Technical Lead tổng hợp** | Kết luận nhiều nhánh không hội tụ, phương án thiếu đánh giá chuyên môn. | Năng lực phân tích hệ thống, kết nối SME và định nghĩa guardrail. |
| **Service Owner / SME ứng dụng** | Không ai biết dependency, feature flag, runbook, phiên bản. | Hiểu kiến trúc, nguồn telemetry, trạng thái và giới hạn dịch vụ. |
| **DBA / Data Lead** | Rủi ro sai lệch hoặc mất dữ liệu khi rollback/failover/replay. | Có năng lực kiểm tra schema, replication, RPO và đối soát. |
| **Operator / change executor** | Có kế hoạch nhưng không có người được phép thao tác. | Quyền truy cập đúng môi trường, kỹ năng preflight, rollback, audit. |
| **Emergency Change Approver** | Change rủi ro cao chờ vô thời hạn hoặc bị tự ý thực hiện. | Có ủy quyền phê duyệt thực sự, độc lập khi policy yêu cầu. |
| **Security Incident Lead** | Xâm nhập bị xử lý như outage thường, chứng cứ bị phá hủy. | Đúng năng lực/phạm vi phân quyền ứng cứu bảo mật. |
| **Communications Lead** | Thông báo không nhất quán, trễ cam kết với người dùng. | Biết đối tượng nhận, mẫu thông báo và quyền duyệt/phát. |
| **Support / Business / Payments** | Không xác minh tác động và recovery trong luồng người dùng. | Truy cập dữ kiện nghiệp vụ đúng quyền, biết tiêu chí xác nhận. |
| **Scribe / Timekeeper** | Mất timeline, owner, checkpoint, rationale. | Biết record, cách ghi thông tin có nguồn và nhắc cam kết. |
| **Vendor liaison / bên thứ ba** | Không liên lạc được dependency ngoài tổ chức. | Biết hợp đồng hỗ trợ, số ticket/kênh escalation và người dự phòng. |

**Ưu tiên đường dự phòng theo rủi ro**, không mặc định mọi vai đều cần hai người tách biệt ở mọi cấp SEV. Ví dụ ở incident nhỏ, IC có thể kiêm Comms/Scribe tạm thời; nhưng nếu một thao tác đòi phê duyệt độc lập, yêu cầu đó vẫn tồn tại dù đội chỉ có hai người.

## 4. Thiết kế ma trận primary – backup – escalation

Đầu ra quan trọng nhất là **một bảng có người cụ thể, chức năng, phạm vi, quyền và đường tăng viện**. Có thể duy trì trong hệ thống on-call/incident management được phép thay vì một spreadsheet tĩnh.

### Các cột tối thiểu của roster

| Trường | Lý do cần |
| --- | --- |
| Vai / dịch vụ / phạm vi | Backup đang thay đúng phần nào, có bao gồm vùng và ca nào? |
| Primary | Người được gọi đầu tiên; trạng thái trực hiện tại. |
| Secondary | Người được gọi nếu primary không phản hồi hoặc không thể nhận. |
| Tertiary / escalation owner | Đường tiếp khi secondary cũng không khả dụng. |
| Năng lực và quyền | Được phép đánh giá, phê duyệt, thao tác, công bố đến đâu? |
| Kênh liên lạc | Pager/bridge/on-call app, kênh dự phòng, quy tắc bảo mật. |
| Điều kiện kích hoạt | Không phản hồi, từ chối nhận, quá tải, rủi ro mới, xung đột incident. |
| Hạn acknowledgment theo policy | Khi nào chuyển tầng; phân biệt thời hạn ack với thời gian khôi phục. |
| Người xác nhận chuyển vai | IC hoặc người được policy trao quyền kích hoạt kế nhiệm. |
| Trạng thái và lần kiểm thử | Đã kiểm tra pager, quyền, tài liệu và phản hồi gần nhất? |

### Ma trận mẫu — dữ liệu hoàn toàn giả định

| Chức năng | Primary | Secondary | Tertiary / escalation | Lưu ý phân quyền |
| --- | --- | --- | --- | --- |
| IC cho SEV-2 | A | D | Major Incident on-call | D chỉ nhận IC khi được kích hoạt, thông báo mốc hiệu lực. |
| TL checkout | B | H | Checkout Engineering Lead | H đủ đánh giá hệ thống nhưng có thể chưa có quyền deploy. |
| Operator checkout vùng A | C | J | Platform on-call | Người thay phải có quyền vùng A và preflight. |
| DBA/Data | E | K | Database Platform Lead | Không suy từ năng lực DBA thành quyền chấp nhận mất dữ liệu. |
| Change Approver | F | L | Authorized emergency approver roster | Nếu cần độc lập, approver không là operator thực thi. |
| Comms | G | M | Customer Incident Communications | Nội dung đối ngoại theo quy trình duyệt. |
| Payments/Business | N | P | Business incident manager | Xác minh giao dịch và quyền đánh đổi nghiệp vụ có thể là hai vai khác. |

Dùng **người thực sự được phân công theo ca**, không dùng email chung không ai theo dõi. Đồng thời không đưa số điện thoại riêng, tài khoản đặc quyền, mật khẩu hay token vào tài liệu incident có quyền rộng; tham chiếu roster và kênh có kiểm soát.

## 5. Chọn người dự phòng theo năng lực và thẩm quyền

Một tên trong roster có thể tạo cảm giác an toàn giả nếu người đó không vào được môi trường hoặc chưa từng diễn tập. Cần kiểm tra ít nhất năm chiều.

### Ma trận điều kiện đủ

| Chiều | Câu hỏi kiểm tra | Dấu hiệu chưa đạt |
| --- | --- | --- |
| **Khả dụng** | Có nằm trong ca trực, đang nghỉ, đang xử lý incident khác? | Pager không ack, lịch trực lỗi thời. |
| **Năng lực** | Hiểu hệ thống, runbook, cách đọc metric, giới hạn an toàn? | Chỉ biết tên dịch vụ, không hiểu rollback/replication. |
| **Quyền truy cập** | Có thể xem dashboard, log, ticket hoặc thao tác đúng scope? | Không vào được cluster hoặc phải mượn credential. |
| **Thẩm quyền** | Được giao quyền quyết định, phê duyệt hoặc công bố tương ứng? | Một SME bị coi là approver mà không có ủy quyền. |
| **Năng lực vận hành dưới áp lực** | Có biết điều phối, readback, báo blocker, ghi audit? | Chưa được luyện tình huống mất người hoặc nhiều nhóm. |

Một ứng viên phù hợp làm **TL dự phòng** không nhất thiết là **Operator dự phòng**. Một manager đủ quyền phân bổ nguồn lực chưa chắc đủ chuyên môn đánh giá rủi ro dữ liệu. Nếu chưa đủ toàn bộ điều kiện, thiết kế **vai thay thế có giới hạn** và gọi người bổ sung đúng năng lực.

### Không dùng cấp bậc làm phép kiểm tra thay thế

“Người quản lý có quyền cao nhất” hoặc “người ở công ty lâu nhất” không đảm bảo là IC/TL/approver phù hợp. Quy trình nên ghi **tiêu chuẩn năng lực và ủy quyền rõ ràng** thay vì gán vai bằng thâm niên.

## 6. Chuẩn bị trước incident: đừng chờ vắng mặt mới tạo backup

### 6.1. Lập kế hoạch ca trực và vùng giờ

- Xác định primary/secondary cho từng dịch vụ và loại chức năng quan trọng.
- Ghi giờ trực, múi giờ, ngày nghỉ, khoảng không thể liên hệ và tuyến thay thế.
- Tránh đặt cả primary và secondary vào cùng một ca được biết là có nguy cơ vắng mặt chung.
- Có lịch xác minh roster và đầu mối nhận trách nhiệm cập nhật khi đổi nhân sự.
- Bảo đảm các dịch vụ phụ thuộc có on-call hoặc escalation theo thỏa thuận hiện hành.

### 6.2. Chuẩn bị tài liệu và năng lực

- Runbook chứa điều kiện áp dụng, nguồn metric, guardrail, bước rollback/dừng an toàn.
- Kiến trúc phụ thuộc: service, queue, database, payment provider, identity, DNS, network.
- Các hành động thường gặp có mức quyền khác nhau: read-only, thay cấu hình, failover, đổi dữ liệu.
- Hướng dẫn tạo incident record, decision log, change ticket và thông báo đúng kênh.
- Hướng dẫn khi primary không phản hồi: ai gọi ai, mốc nào và khi nào chuyển cấp.

### 6.3. Chuẩn bị truy cập, không chia sẻ bí mật

- Backup cần quyền truy cập đúng nguồn telemetry và công cụ điều phối trong phạm vi chức năng.
- Quyền production phải cấp qua cơ chế hợp lệ; không mượn token/tài khoản của primary.
- Nếu có cơ chế break-glass, phải có điều kiện kích hoạt, thời hạn, audit và hậu kiểm.
- Kiểm tra người dự phòng thực sự có thể đăng nhập, xem cảnh báo, đọc ticket; diễn tập thay đổi nên dùng môi trường an toàn.
- Giữ credential, dữ liệu cá nhân và chứng cứ bảo mật trong hệ thống có phân quyền.

### 6.4. Kiểm thử tính sẵn sàng

Một roster “đã điền đủ” không phải bằng chứng phản hồi. Tổ chức có thể chạy bài thử pager/ack có kiểm soát, tabletop, diễn tập gọi secondary và kiểm tra quy trình cấp quyền. Lần kiểm thử nên ghi **người chịu trách nhiệm sửa lỗi và trạng thái khắc phục**, không chỉ tỷ lệ thành công.

## 7. Khi nào coi primary không thể tham gia?

Không phải lúc nào vắng mặt cũng là “không nghe điện thoại”. Có các dạng:

1. **Không thể liên lạc:** mất kết nối, thiết bị hỏng, không ack theo quy tắc.
2. **Không thể nhận vai:** đang nghỉ, bị ốm, ở tình trạng không an toàn để thao tác.
3. **Đang quá tải:** giữ nhiều incident hoặc nhiều workstream quan trọng.
4. **Không đủ quyền hoặc chuyên môn cho tình huống hiện tại:** thao tác mới vượt phạm vi trách nhiệm.
5. **Xung đột vai hoặc kiểm soát:** cùng một người không thể vừa là approver độc lập vừa là executor nếu policy cấm.
6. **Đã tham gia nhưng tạm mất khả năng thực hiện:** sự cố vào giữa một phiên thao tác hoặc khi đang cần nghỉ/đổi ca.

Đội không nên suy đoán lý do cá nhân của primary trong kênh rộng. Chỉ cần ghi **“không khả dụng cho vai X từ thời điểm Y; đã kích hoạt đường thay thế”** cùng dữ kiện cần thiết để duy trì vận hành.

### Ack khác với nhận trách nhiệm

- **Delivered:** hệ thống đã gửi thông báo.
- **Acknowledged:** có phản hồi đã nhận thông báo.
- **Accepted:** người được gọi xác nhận sẽ nhận vai/công việc, đáp ứng phạm vi và mốc.
- **Activated:** IC hoặc người có quyền công bố sự thay đổi vai, cập nhật roster/timeline.
- **Operational:** người thay thế có tài liệu, quyền cần thiết, đầu mối và đã bắt đầu nhiệm vụ.

Một tin “đã xem” không có nghĩa người đó đủ khả năng điều phối incident, chạy change hoặc duyệt mất dữ liệu.

## 8. Quy trình kích hoạt backup: phát hiện → gọi → xác nhận → nhận vai

### Tám bước vận hành

1. **Nhận diện vai bị trống:** IC/Scribe/TL phát hiện người chính không thể tiếp nhận việc cần làm.
2. **Xác định tác động:** việc nào bị chặn, có rủi ro an toàn hoặc stakeholder nào cần cập nhật?
3. **Kiểm tra roster/ủy quyền:** đúng secondary cho chức năng, vùng, cấp SEV và ca trực?
4. **Gọi theo kênh đã định:** pager, call hoặc hệ thống incident; ghi mốc gửi và ack.
5. **Kích hoạt escalation khi không phản hồi:** theo thời hạn của policy, không chờ vô hạn.
6. **Kiểm tra năng lực/quyền của người nhận:** availability, quyền xem/thao tác/approve, phụ thuộc cần hỗ trợ.
7. **Brief và readback:** tác động, mục tiêu, blocker, quyết định, thay đổi đang chạy, mốc tiếp.
8. **Công bố nhận vai và kiểm chứng:** cập nhật role roster/timeline, thông báo nhóm liên quan, xác minh checkpoint đầu của người mới.

~~~mermaid
flowchart TD
    A["Vai trọng yếu không có người đáp ứng"] --> B["IC/đầu mối xác định tác động và tính khẩn"]
    B --> C["Gọi secondary trong roster theo policy"]
    C --> D{"Secondary ack và nhận được vai?"}
    D -- "Không" --> E["Escalate tertiary / quản lý trực / người được ủy quyền"]
    E --> F{"Có người đủ điều kiện?"}
    F -- "Không" --> G["Giới hạn hành động trong quyền, bảo vệ hệ thống, ghi blocker"]
    G --> E
    F -- "Có" --> H["Kiểm tra quyền, nhiệm vụ, công việc đang chạy"]
    D -- "Có" --> H
    H --> I["Readback tác động, phạm vi, guardrail và checkpoint"]
    I --> J["Công bố người nhận + mốc hiệu lực, cập nhật incident record"]
    J --> K["Kiểm chứng checkpoint đầu và giữ đường dự phòng tiếp"]
~~~

Thời hạn ack nên do **mức độ quan trọng và quy trình của tổ chức** quy định, không dùng một ngưỡng chung cho mọi SEV. Nếu xuất hiện rủi ro dữ liệu/bảo mật rõ ràng, người có quyền có thể báo escalations **ngay** thay vì chờ đủ timeout thông thường.

## 9. Cơ chế paging và escalation đa tầng

Một kế hoạch paging hữu ích không kết thúc ở số điện thoại của secondary. Nó cần một **cây chuyển cấp** có điểm dừng và người chịu trách nhiệm theo dõi.

| Tầng | Khi áp dụng | Mục tiêu | Điều phải ghi |
| --- | --- | --- | --- |
| **Primary** | Vai cần tham gia, người chính được phân ca. | Xác nhận có thể nhận nhiệm vụ. | Lúc gọi, kênh, ack/accept. |
| **Secondary** | Primary không phản hồi hoặc từ chối nhận vì không khả dụng. | Nhận vai hoặc xác định giới hạn. | Người nhận, quyền, thời điểm kích hoạt. |
| **Tertiary / nhóm chuyên trách** | Secondary cũng vắng hoặc thiếu năng lực. | Có người đủ điều kiện ở cấp chuyên môn/điều phối cao hơn. | Blocker, tác động, người đang escalates. |
| **Quản lý trực / major incident path** | Không còn tuyến phù hợp, nhiều dịch vụ bị ảnh hưởng, quyền rủi ro chưa có. | Điều phối năng lực tổ chức và người được ủy quyền. | Quyết định điều phối, đường xử lý an toàn trong lúc chờ. |
| **Vendor / đối tác theo hợp đồng** | Sự cố liên quan dependency bên ngoài. | Kích hoạt hỗ trợ theo quyền và quy trình liên lạc. | Ticket, số tham chiếu, người phụ trách nội bộ và lịch tiếp. |

### Không để đường gọi thành “vòng tròn”

Nếu primary/secondary/tertiary đều trỏ tới cùng một người hoặc nhóm có lịch nghỉ chung, cơ chế dự phòng là giả. Kiểm tra định kỳ xem có **lỗ hổng giờ trực, liên hệ vòng lặp, người thiếu quyền hoặc cùng lúc nhận quá nhiều page** không.

### Một lần page chưa phải là hành động xong

Task Tracker/Scribe phải ghi ai theo dõi đường gọi và **khi nào xét lại**. Không nên ghi “DBA đã được gọi” rồi xem blocker đã giải quyết; trạng thái đúng phải là “DBA đang chờ ack”, “secondary đã nhận”, hoặc “đã escalates cấp kế”.

## 10. Kích hoạt backup cho IC: tránh chỉ huy kép và khoảng trống chỉ huy

Thiếu IC là trường hợp đặc biệt vì không ai giữ bức tranh chung. Cần chỉ định **IC kế nhiệm hoặc IC tạm thời được tổ chức cho phép** theo quy trình.

### Khi IC chính dự kiến vắng

- Chọn IC thay có thẩm quyền theo SEV, xác nhận khả dụng.
- Chuẩn bị incident snapshot, mục tiêu, ưu tiên, quyết định đã chốt, change-in-flight, workstream và lịch Comms.
- IC thay **readback** và xác nhận mốc nhận vai.
- Công bố: “Từ 02:18 ICT, D là IC đương nhiệm; A không còn chỉ huy, chỉ hỗ trợ theo vai được giao.”
- Cập nhật role roster, kênh command, timeline và các đầu mối liên quan.

### Khi IC chính mất liên lạc đột ngột

Không thể yêu cầu người vắng mặt xác nhận. Kích hoạt **succession path đã phê duyệt trước**: người được chỉ định nhận vai, dựa vào Scribe, TL, Comms, Operator và record để dựng lại dữ kiện, công bố hiệu lực, ghi điều chưa xác minh.

Nếu IC cũ quay lại, **không tự động giành lại chỉ huy**. Người ấy nhận cập nhật và chỉ đổi IC theo handoff mới hoặc chính sách của tổ chức. Một incident không được có hai IC đương nhiệm cùng giao việc trong cùng phạm vi.

### Nếu IC kế nhiệm cũng không sẵn sàng

Kích hoạt cấp dự phòng tiếp/major incident path. Trong khoảng trống, các trưởng nhánh vẫn phải xử lý **nguy cơ an toàn trong quyền đã được trao**, không thực hiện change vượt thẩm quyền; người được policy trao nhiệm vụ điều phối tạm thời phải công bố vai hợp lệ sớm nhất có thể.

## 11. Kích hoạt backup cho TL, trưởng nhánh và chuyên gia kỹ thuật

Một TL dự phòng phải làm nhiều hơn việc “vào call”. Họ cần biết:

- **Tác động:** dịch vụ, vùng, luồng người dùng, metric và nguồn.
- **Giả thuyết:** điều đã kiểm tra, điều bị bác và độ chắc chắn.
- **Phương án:** rollback, feature flag, routing, failover, cô lập; rủi ro và điều kiện tiên quyết.
- **Ranh giới:** hệ thống nào họ phụ trách, chỗ nào cần DBA/Security/Service Owner khác.
- **Thời điểm:** checkpoint, deadline cho approval, lịch thử nghiệm và truyền thông liên quan.
- **Công việc đang chạy:** thay đổi có thể làm metric nhiễu, operator đang giữ quyền điều khiển.

### Chuyển vai khi đang có nhiều nhánh

Giả sử App TL B mất kết nối, nhưng Database Lead và Platform Lead còn hoạt động. IC không tự coi hai người này thay được mọi chức năng App TL. Cần:
1. Chọn App TL dự phòng đủ năng lực ứng dụng, hoặc tạm giao **người tích hợp kỹ thuật** giữ nhịp và gọi SME chuyên sâu.
2. Công bố workstream owner mới và những nhánh phụ thuộc phải báo cho ai.
3. Bàn giao quyết định pending, trace/version, blocker schema, giới hạn thao tác.
4. Kiểm tra tình trạng kỹ thuật trong checkpoint đầu để tránh lặp phép thử hoặc bỏ một giả thuyết quan trọng.

**Backup chuyên môn có giới hạn:** một kỹ sư Platform có thể giúp thu log ứng dụng read-only nếu đủ quyền, nhưng không mặc nhiên được phê duyệt thay đổi database hoặc kết luận tính đúng đắn giao dịch.

## 12. Người thay cho Operator: quyền thực thi là kiểm soát riêng

Operator dự phòng phải có **quyền truy cập đúng tài nguyên, kỹ năng thực hiện change và khả năng ghi audit**. Việc IC/TL giao việc không tạo quyền production mới.

### Trước khi Operator dự phòng chạy thao tác

1. Xác nhận ai đang **giữ điều khiển hiện tại**; không để hai Operator cùng thay cùng tài nguyên thiếu phối hợp.
2. Xác minh change ticket, approval, môi trường, region/cluster, phiên bản, target.
3. Kiểm tra trạng thái bất đồng bộ: lệnh trước đã kết thúc chưa, có an toàn để retry không?
4. Readback điều kiện dừng, guardrail, rollback/fallback và người quan sát telemetry.
5. Kiểm tra tài khoản/role được cấp hợp lệ; không dùng credential của người vắng mặt.
6. Ghi thời điểm nhận thao tác và từng bước thực hiện theo quy trình.

### Khi người đang thực thi mất liên lạc

Một change có thể vẫn chạy dù Operator mất mạng. **Không tự chạy lại chỉ vì terminal không phản hồi**. TL/Operator thay cần kiểm tra trạng thái thực tế từ công cụ triển khai, change log và telemetry, xác định tính idempotent, rồi mới quyết định bước tiếp trong quyền.

Đặc biệt với migration dữ liệu hoặc failover, **tự ngắt hoặc retry giữa chừng có thể làm mất tính nhất quán**. Áp dụng runbook và gọi đúng chuyên gia trước thao tác không thể đảo ngược.

## 13. Người phê duyệt dự phòng: không thay quyền bằng lời nói

Đây là nhóm vai trò phải phân biệt rõ **primary không tham gia** với **approval vẫn chưa tồn tại**.

### Quyền phê duyệt có thể gồm nhiều loại

- Emergency Change Approver: cho phép thay đổi production cụ thể.
- Data Owner: đánh giá hoặc chấp nhận rủi ro dữ liệu theo quyền được giao.
- Business/Risk Owner: chấp nhận đánh đổi kinh doanh hoặc tài chính.
- Security Lead/Approver: cho phép hành động bảo mật nhạy cảm.
- Privacy/Legal/Comms Approver: duyệt nội dung có nghĩa vụ pháp lý hoặc dữ liệu cá nhân.

Một người có thể được tổ chức giao nhiều quyền, nhưng **không suy từ quyền duyệt thay đổi ứng dụng thành quyền chấp nhận mất dữ liệu hay công bố bảo mật**.

### Khi approver chính không phản hồi

~~~text
BLOCKER AP-02 | 02:21 ICT
Hành động: failover database sang vùng B.
Thiếu: phê duyệt rủi ro dữ liệu và emergency change theo policy.
Đã gọi primary: 02:16 | Chưa có acceptance hợp lệ.
Đã gọi secondary: 02:20 | Đang chờ phản hồi.
Nguy cơ: replica lag chưa rõ, có thể thiếu giao dịch mới.
Owner escalations: IC A + DBA Lead E.
Phương án trong quyền: đang đánh giá read-only/cô lập ghi nếu runbook cho phép.
Checkpoint: 02:25 ICT.
Không xem “không phản đối” hoặc “đã nhắn” là APPROVED.
~~~

Nếu cả approver chính và dự phòng không sẵn sàng, hãy dùng **đường escalation chính thức**, hoặc hành động đã được pre-authorized trong runbook khi điều kiện thỏa. **Không dùng mức SEV cao, áp lực doanh thu hay lời chỉ đạo của IC để tự tạo ngoại lệ approval.**

### Phân tách nhiệm vụ

Nếu policy yêu cầu người duyệt **khác** người thực thi, không chọn cùng một người làm “approver dự phòng” và “Operator thay thế” cho cùng hành động. Kiêm nhiệm có thể hợp lệ ở một số trường hợp được chính sách cho phép; nếu không, phải tìm approver độc lập.

## 14. Người thay cho Communications Lead và Support

Khi Comms vắng mặt, sự cố có thể vẫn được xử lý kỹ thuật nhưng stakeholder nhận thông tin trễ hoặc sai. Một Comms dự phòng cần biết **không chỉ viết thông báo**, mà còn quản lý cam kết đã công bố.

### Bàn giao thông tin tối thiểu

| Nội dung | Phải chuyển |
| --- | --- |
| Kênh và nhóm nhận | Status page, Support, khách hàng doanh nghiệp, lãnh đạo; quyền công bố từng kênh. |
| Bản gần nhất | Nội dung, thời điểm, người duyệt, nhóm đã nhận. |
| Lịch hẹn | Bản cập nhật tiếp theo, múi giờ, kênh, owner. |
| Dữ kiện đã xác minh | Tác động, phạm vi, biện pháp thực hiện, kết quả đo. |
| Điều chưa xác minh | Root cause, ETA, dữ liệu giao dịch, nghi vấn bảo mật. |
| Bản chờ duyệt | Ai có quyền duyệt, nội dung nào chưa được phép phát. |
| FAQ và hỗ trợ | Hướng dẫn nào đã kiểm chứng, khi nào cần chuyển ticket cho Payments/Service Owner. |

Nếu chưa có Comms mới, IC hoặc người được phân quyền có thể sử dụng **mẫu cập nhật đã được ủy quyền** trong phạm vi phù hợp. Điều đó không trao quyền công bố rò rỉ dữ liệu, cam kết bồi thường hay ETA không có căn cứ.

### Mẫu thông báo không có người phụ trách cũ

~~~text
INC-052 | 02:25 ICT | Cập nhật người phụ trách truyền thông nội bộ
Comms G không thể tiếp tục vai kể từ 02:22.
M đã xác nhận nhận Comms từ 02:25, dưới cơ chế phê duyệt hiện hành.
Bản status page gần nhất: 02:15, trạng thái investigating.
Bản tiếp theo cần phát: 02:30 ICT; nội dung chờ IC/TL xác minh.
Điều chưa xác nhận: root cause, ETA khôi phục và giao dịch tồn.
Nguồn dữ kiện: incident record [link], người duyệt nội dung [vai trò].
~~~

Thông báo nhân sự nội bộ thường không cần đưa ra khách hàng; người dùng cần tình trạng dịch vụ và mốc cập nhật đúng.

## 15. Khi thiếu Service Owner, Business Owner hoặc Payments Owner

Có thể dịch vụ đã hết lỗi 5xx, nhưng **chưa ai đủ quyền xác nhận giao dịch thực** hoặc chấp nhận rủi ro tồn đọng. Đây không chỉ là khoảng trống vận hành; nó có thể ngăn quyết định recovery/resolved.

Các vai thay thế cần:
1. Hiểu hành trình người dùng và tiêu chí nghiệp vụ của dịch vụ.
2. Có quyền xem nguồn đối soát phù hợp mà không lộ dữ liệu nhạy cảm.
3. Phân biệt trạng thái **giao dịch mới** với **giao dịch cũ chưa giải quyết**.
4. Biết quy trình xử lý ticket, hoàn tiền, thông báo và chấp nhận rủi ro.
5. Biết khi nào cần Data/Risk Owner có quyền cao hơn.

Nếu người thay chỉ có thể **thu thập dữ kiện** nhưng không được chấp nhận đánh đổi tài chính, hãy ghi phạm vi nhận vai rõ. Không suy rằng người biết dùng dashboard được quyền cam kết “mọi khoản tiền đã an toàn”.

## 16. Phụ thuộc bên ngoài: nhà cung cấp và đội khác vùng giờ

Một dịch vụ có thể phụ thuộc payment gateway, cloud provider, identity provider hoặc dịch vụ mạng bên thứ ba. Nhân viên nội bộ thay thế đúng vai vẫn không giúp được nếu không biết **đường liên lạc và quyền hỗ trợ của vendor**.

### Thông tin phải chuẩn bị

- Kênh hỗ trợ, phương thức tạo ticket, cấp độ ưu tiên và yêu cầu cung cấp bằng chứng.
- Người liên hệ primary/backup nội bộ chịu trách nhiệm giữ liên lạc với vendor.
- Quy tắc phân quyền khi chia sẻ log và dữ liệu khách hàng.
- Số tham chiếu ticket, thời điểm mở, người phản hồi, cập nhật tiếp.
- Phương án giảm tác động nội bộ nếu vendor không thể khôi phục ngay.
- Giờ trực và múi giờ của các nhóm tham gia, các kỳ nghỉ tạo nguy cơ thiếu người.

**Vendor liaison không nhất thiết có quyền kỹ thuật hoặc quyền công bố.** Họ truyền thông và theo dõi cam kết. Nếu cần thay đổi production hoặc công bố thông tin hợp đồng, vẫn phải qua vai có thẩm quyền.

## 17. Mô hình “chế độ ứng cứu giới hạn” khi không có người đủ điều kiện

Có trường hợp cả primary, secondary và tertiary đều không thể tham gia, hoặc người có mặt **không đủ quyền** để làm biện pháp đề xuất. Đội phải lựa chọn giữa trì hoãn và hành động có kiểm soát, không phải giữa “làm liều” và “bỏ mặc”.

### Những việc có thể cân nhắc trong quyền

- Thu thập metric, log và dấu hiệu ảnh hưởng bằng quyền read-only được cấp.
- Kích hoạt cảnh báo, ticket, escalation, kênh incident, người dự phòng liên nhóm.
- Áp dụng **runbook giảm thiểu đã được phê duyệt trước** nếu người hiện có đáp ứng đầy đủ điều kiện.
- Tạm dừng **những thay đổi mới chưa được phép**, giữ ổn định hệ thống để tránh nhiễu điều tra.
- Gửi thông báo tình trạng đã xác minh bằng kênh và nội dung được ủy quyền.
- Ghi rõ blocker, tác động tăng/giảm, người cần tham gia và checkpoint.

### Những việc không được tự hợp thức hóa

- Tự cấp quyền admin hoặc mượn credential của người vắng mặt.
- Tự phê duyệt thay người có quyền độc lập khi policy cấm.
- Xóa/replay giao dịch, failover dữ liệu hoặc migration ngoài runbook vì “không còn ai khác”.
- Khẳng định hệ thống đã recovered chỉ vì không có chuyên gia kiểm chứng.
- Công bố kết luận bảo mật hoặc thông tin khách hàng chưa được duyệt.

### Một bản trạng thái trung thực

> “Biện pháp đề xuất đang chờ đánh giá từ DBA có thẩm quyền. Trong thời gian chờ, đội đang theo dõi tác động, duy trì các bước giảm rủi ro đã được phép và chuyển cấp theo quy trình. Chúng tôi chưa xác nhận thời gian khôi phục.”

Thông điệp này phản ánh thực tế mà không đổ lỗi cho cá nhân vắng mặt.

## 18. Tránh một người dự phòng trở thành điểm nghẽn mới

Một số tổ chức có danh sách backup nhưng mọi vai đều trỏ tới một chuyên gia “giải cứu”. Khi nhiều incident xảy ra cùng lúc, chính người này trở thành **single point of failure**.

### Biện pháp giảm nguy cơ

- Lập ma trận backup theo **năng lực và tải**, không chỉ theo mức độ nổi tiếng của chuyên gia.
- Tránh primary và secondary cùng thuộc một tuyến có nguy cơ vắng đồng thời; cân nhắc vùng giờ và lịch nghỉ.
- Có **đường tertiary đủ quyền** cho quyết định rủi ro lớn.
- Đặt giới hạn WIP khi một người bị gọi nhiều incident, dùng IC để xếp ưu tiên liên sự cố.
- Cross-train trên runbook và mô phỏng tình huống, thay vì để kiến thức ở một người.
- Theo dõi backup có thực sự được gọi và nhận vai được không; cập nhật roster khi chuyển nhóm.
- Có người dự phòng cho **người đang giữ Comms và Scribe** nếu sự cố kéo dài nhiều giờ.

Nếu một người được gọi cho hai SEV cùng lúc, họ phải báo khả năng thực tế; IC/Major Incident Lead hoặc người điều phối có quyền phân bổ nguồn lực tìm đường thay thế, không xem hai lượt “đã ack” là hai cam kết hoàn thành đồng thời.

## 19. Tài liệu sống: role roster và activation log

Một cơ chế tốt cần cả **bảng chuẩn bị trước** lẫn **nhật ký kích hoạt thực tế**. Bảng trước sự cố có thể ghi “secondary là D”; activation log phải ghi “D đã nhận IC từ lúc nào”.

### Ví dụ cấu hình roster — dữ liệu giả định

~~~yaml
# Ví dụ tài liệu vận hành; không chứa dữ liệu cá nhân hoặc credential.
service: "checkout-api"
timezone: "Asia/Ho_Chi_Minh"
roles:
  incident_commander:
    primary: "A"
    secondary: "D"
    escalation: "major-incident-oncall"
    required_authority: "incident-command-for-assigned-severity"
  technical_lead:
    primary: "B"
    secondary: "H"
    escalation: "checkout-engineering-lead"
    required_capability: "checkout-architecture-and-mitigation"
  production_operator:
    primary: "C"
    secondary: "J"
    escalation: "platform-oncall"
    required_access: "scoped-production-access"
  change_approver:
    primary: "F"
    secondary: "L"
    escalation: "emergency-change-authorized-roster"
    separation_of_duties: "follow-policy"
  communications:
    primary: "G"
    secondary: "M"
    escalation: "customer-incident-comms"
contact_source: "oncall-platform-with-restricted-access"
ack_policy: "per-severity-and-role; no universal timeout"
last_review: "2026-12-01"
~~~

Đây là **mẫu mô tả logic**, không phải cấu hình chuẩn của một công cụ paging cụ thể. Giữ roster thực tế trong hệ thống có quyền và người chịu trách nhiệm cập nhật.

### Mẫu nhật ký kích hoạt backup

~~~text
INC-052 | ROLE ACTIVATION ACT-03
Vai cần thay: Technical Lead checkout.
Primary B: đang xử lý incident khác, không thể nhận; ghi lúc 02:16 ICT.
Secondary H: được page lúc 02:17, ack 02:18, chấp nhận vai 02:19.
Điều kiện: H đủ kiến thức checkout; quyền xem telemetry hợp lệ.
Giới hạn: H chưa được cấp quyền deploy production; Operator vẫn là C.
Brief: IC A nêu tác động, blocker schema, hai phương án đang đánh giá.
Readback H: nhận TL checkout; kiểm tra feature flag và version,
           checkpoint 02:25; chưa yêu cầu thực thi change.
Kích hoạt: A công bố H nhận TL từ 02:20 ICT.
Timeline/role roster: đã cập nhật; nhánh App và DB đã được thông báo.
Người theo dõi checkpoint đầu: Scribe F.
~~~

**Chấp nhận vai** và **có quyền thực thi** được ghi riêng để tránh hiểu nhầm.

## 20. Closed-loop: giao vai phải có xác nhận

Một thông điệp kiểu “D xử lý giúp nhé” dễ bị bỏ sót. Dùng chuỗi bốn bước:

1. **Giao rõ:** “D, bạn nhận IC cho INC-052 từ 02:20 ICT theo policy?”
2. **Người nhận nhắc lại:** “Tôi nhận IC từ 02:20; TL là H, Operator là C; checkpoint 02:25 và update status 02:30.”
3. **Người có quyền xác nhận:** “Đúng, D là IC. Kênh command và roster được cập nhật.”
4. **Báo tình trạng sau nhận:** “Checkpoint đầu hoàn tất; blocker approval AP-02 đã được chuyển cấp.”

### Với chuyên gia dự phòng

~~~text
IC: H, bạn có nhận vai TL checkout đến hết checkpoint 02:30 không?
H: Tôi nhận vai TL, có quyền đọc dashboard/trace, chưa có quyền deploy.
IC: Đã rõ. C vẫn là Operator; đừng triển khai nếu chưa có approval.
H: Tôi sẽ trả đánh giá rollback/flag và rủi ro dữ liệu lúc 02:25.
Scribe: Đã cập nhật role roster, phạm vi H và checkpoint.
~~~

Một người “ack trang pager” mà không nói **có thể nhận vai** phải được đánh dấu là *acknowledged, acceptance pending* cho đến khi rõ.

## 21. Tình huống xuyên suốt: checkout lỗi và các người phụ trách vắng mặt

*Tình huống giả định để diễn tập. Mốc giờ, SEV, kiến trúc và quyền chỉ minh họa, không phải chuẩn chung.*

### 21.1. Bối cảnh

Hệ thống thương mại điện tử có checkout-api, database đơn hàng, queue sự kiện và payment provider. Lúc **02:05 ICT**, lỗi 5xx checkout vùng A tăng từ **0,2% lên 22%**, p95 latency tăng từ 400 ms lên 3,8 giây. Support nhận phản ánh “thanh toán đã trừ nhưng chưa có đơn”. Một release mới r42 vừa triển khai, nhưng chưa đủ dữ kiện kết luận nguyên nhân.

A được xác định là IC. B là TL checkout primary, H là secondary. C là Operator vùng A; J là secondary. DBA chính E và DBA dự phòng K. Emergency Change Approver chính F, dự phòng L. G giữ Comms, M có thể thay.

### 21.2. Diễn biến nhiều thiếu hụt đồng thời

| Giờ ICT | Sự kiện | Hành động điều phối / kiểm soát |
| --- | --- | --- |
| **02:08** | IC A tuyên bố SEV-2 tạm thời theo policy. | Công bố một IC, mục tiêu giảm lỗi mà bảo toàn giao dịch, mở record. |
| **02:11** | TL chính B báo đang ứng cứu incident khác. | A page TL dự phòng H; ghi B không thể nhận vai, không coi B vẫn là owner. |
| **02:14** | H ack và nhận TL; có quyền đọc trace nhưng không deploy. | A công bố H/TL, C vẫn là Operator; H readback và đặt checkpoint 02:20. |
| **02:16** | H phát hiện rollback r42 chưa rõ tương thích dữ liệu. | Ghi blocker kỹ thuật, gọi DBA E, không ép rollback. |
| **02:18** | DBA E không phản hồi theo ngưỡng của tình huống. | Gọi K/DBA dự phòng và ghi đường escalation; chưa kết luận DB an toàn. |
| **02:21** | K nhận nhiệm vụ, cung cấp trạng thái migration. | K đánh giá schema, H tổng hợp; A chọn ưu tiên kiểm tra flag. |
| **02:23** | C/Operator mất kết nối trước thao tác. | Không để H tự chạy vì chưa có quyền; gọi J/Operator dự phòng. |
| **02:25** | J nhận vai, xác minh quyền vùng A và preflight. | Ghi rõ J kiểm soát thay đổi; chưa có approval nên chưa thực hiện. |
| **02:27** | Approver F không phản hồi; L là approver dự phòng hợp lệ. | A kích hoạt L theo policy, gửi decision brief có scope, rủi ro và guardrail. |
| **02:30** | L phê duyệt tắt flag F chỉ vùng A. | L không đồng thời là Operator; J readback đúng target và điều kiện dừng. |
| **02:32** | J thực thi flag; G/Comms cập nhật đang giảm thiểu. | Có audit, không khẳng định đã recovered chỉ từ lệnh. |
| **02:38** | 5xx giảm còn 0,9% nhưng queue lag vẫn cao. | H cùng K và Payments kiểm chứng dữ liệu; A giữ trạng thái monitoring có điều kiện. |
| **02:43** | G báo không thể tiếp tục Comms. | M được kích hoạt, nhận lịch status page, thông điệp đã duyệt và FAQ. |
| **02:50** | Ticket giao dịch tồn được giao Payments Owner và Support. | A chỉ xem xét resolved khi tiêu chí kỹ thuật/nghiệp vụ và policy được đáp ứng. |

### 21.3. Vì sao mô hình có hiệu lực?

- Vai nào thiếu đều có **owner thay thế và mốc nhận**, không để công việc “nằm giữa B và H”.
- H/TL có quyền đánh giá nhưng **không được biến thành Operator** chỉ vì C mất mạng.
- Approval từ L **đúng phạm vi**, không phải do F im lặng.
- K/DBA quyết định đánh giá tương thích chuyên môn; IC vẫn điều phối ưu tiên và mốc.
- M/Comms nhận cả lịch cập nhật, không chỉ tài khoản để đăng bài.
- Phục hồi được chứng minh bằng **trạng thái giao dịch**, không chỉ 5xx.

### 21.4. Nếu cả H và J đều không có mặt

A kích hoạt tertiary và major incident escalation theo policy, ghi rõ các việc bị chặn. Nhóm tiếp tục giám sát, phối hợp Support/Payments và dùng biện pháp an toàn đã được cho phép nếu có; **không tự mượn credential hoặc chạy rollback không đủ người có quyền**. Đây là tình huống phải cải tiến roster sau sự cố.

## 22. Tình huống 2: IC chính mất liên lạc giữa lúc thay đổi đang chạy

Lúc 14:20 ICT, IC A mất kết nối; D là IC dự phòng. Operator C đang chạy rollout có kiểm soát, kết quả chưa hoàn tất. Comms E đã hứa bản cập nhật lúc 14:30.

### Các bước nên thực hiện

1. Theo succession policy, xác minh A không phản hồi qua kênh cần thiết và kích hoạt D.
2. TL và Operator báo **thao tác đang chạy, target, approval, guardrail, trạng thái bất đồng bộ**, không làm thay đổi chỉ huy đồng nghĩa chuyển quyền terminal.
3. E chuyển mốc cập nhật 14:30 vào packet; Scribe cung cấp timeline và quyết định chưa xong.
4. D readback ưu tiên, rủi ro, người sở hữu change và thời gian checkpoint.
5. D công bố nhận vai IC từ **14:24 ICT** theo quy trình, không chờ A xác nhận khi A không thể liên lạc.
6. C tiếp tục hoặc dừng theo runbook kỹ thuật được phép, không retry chỉ vì D mới đến.
7. Khi A trở lại, D vẫn là IC tới khi có handoff mới.

**Điểm học:** backup IC giải quyết **trống quyền điều phối**, không tự thay trách nhiệm chuyên môn hoặc quyền kiểm soát thay đổi. Bài chi tiết về handoff có kế hoạch được áp dụng bổ sung khi có IC cũ tham gia chuyển giao.

## 23. Tình huống 3: cần phê duyệt dữ liệu, nhưng chỉ còn một kỹ sư đủ quyền production

Một queue thanh toán tích tụ; TL đề xuất replay message. Operator C có quyền chạy script. Data Owner chính đang nghỉ, approver dự phòng chưa đáp ứng. Một quản lý sản phẩm yêu cầu làm ngay để giảm khiếu nại.

Điều phải làm:

- Cùng Payments/Data SME kiểm tra idempotency, trạng thái giao dịch, nguy cơ ghi trùng và đường đối soát.
- Dùng read-only/dry-run **chỉ nếu runbook và quyền cho phép**; chưa replay production.
- Gọi Data Owner/approver dự phòng rồi tertiary theo chính sách; ghi blocker và mốc.
- Phân biệt quản lý sản phẩm đồng ý về **mục tiêu kinh doanh** với phê duyệt **thay đổi dữ liệu**.
- Không để Operator tự làm approver độc lập nếu policy yêu cầu tách vai.
- Sau thao tác được phép, xác minh số đơn, giao dịch trùng, queue lag, trạng thái payment và ticket khách.

Nếu không có người có quyền chấp nhận rủi ro, tiếp tục giảm thiểu trong **phạm vi được phép** và chuyển cấp, không tự tạo approval vì “đội đang thiếu người”.

## 24. Chỉ số đánh giá sức khỏe cơ chế dự phòng

Đo lường giúp phát hiện “backup trên giấy”, nhưng không nên tạo động cơ để mọi người ack ngay cả khi không thể thực hiện.

| Chỉ số hoặc kiểm tra | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| **Coverage theo vai và ca** | Có primary/secondary và đường tertiary cho chức năng trọng yếu không? | Kiểm tra cả năng lực và quyền, không chỉ tên. |
| **Thời gian ack và accept** | Mất bao lâu để có người thật sự nhận nhiệm vụ? | Ack đơn thuần chưa là availability. |
| **Tỷ lệ kích hoạt thành công** | Backup được gọi có nhận và xử lý được không? | Đọc kèm độ khó, nguyên nhân thất bại. |
| **Thời gian vai trống** | Incident thiếu IC/TL/Operator/Comms trong bao lâu? | Cần định nghĩa rõ “trống vai”. |
| **Lỗ hổng approval** | Có change nào bị chặn vì không có approver hợp lệ? | Không sửa bằng cách bỏ policy. |
| **Kiểm thử quyền truy cập** | Backup có đủ telemetry và quyền theo scope không? | Dùng diễn tập an toàn, không chạy production bừa. |
| **Độ rõ handoff/activation log** | Có biết ai nhận vai ở mốc nào và giới hạn gì? | Đánh giá khả năng ca sau dựng lại quyết định. |
| **Trễ thông báo sau thay người** | Cam kết Comms có bị mất khi chuyển vai? | Không đánh đồng giờ thông báo với ETA. |
| **Phân bố tải dự phòng** | Có một người bị gọi cho nhiều vai/incident? | Cần đào tạo chéo và roster thay thế thực chất. |

Các ngưỡng phù hợp tùy loại vai và SEV. Mục tiêu đo là **tìm lỗ hổng năng lực tổ chức**, không phạt người phải báo mình không thể nhận việc.

## 25. Anti-pattern và biện pháp khắc phục

| Anti-pattern | Vì sao nguy hiểm | Biện pháp |
| --- | --- | --- |
| Backup là tên một người đã rời nhóm. | Không ai thật sự nhận cảnh báo. | Đối soát roster với lịch trực và review định kỳ. |
| Backup “có mặt trên chat” nhưng chưa nhận vai. | Owner vẫn mơ hồ. | Acceptance, readback, activation có mốc hiệu lực. |
| Cùng một người là backup của mọi vai. | Điểm nghẽn con người khi nhiều sự cố đồng thời. | Phân tải, tertiary độc lập và đào tạo chéo. |
| Chọn người không có quyền production làm Operator dự phòng. | Áp lực dùng credential trái phép. | Ma trận năng lực/quyền, cơ chế IAM và người thực thi được cấp quyền. |
| Người có chuyên môn bị coi là approver. | Quyết định vượt ủy quyền. | Tách technical recommendation khỏi risk/change approval. |
| Approver không phản hồi được coi là đồng ý. | Thay đổi không hợp lệ. | Gọi approver dự phòng, escalation, không bỏ guardrail. |
| IC cũ quay lại và tự nắm chỉ huy. | Hai IC phát lệnh trái nhau. | Công bố một IC đương nhiệm, handoff có xác nhận. |
| Không bàn giao change đang chạy. | Retry trùng, thao tác sai target. | Readback operator/target/trạng thái bất đồng bộ. |
| Comms dự phòng chỉ nhận tài khoản đăng status. | Không biết bản đã gửi và lời hẹn mới. | Bàn giao communication obligations, fact/unknown/approval. |
| Chỉ dựa vào dashboard 5xx để resolved. | Bỏ sót giao dịch và backlog. | Kiểm chứng kỹ thuật và nghiệp vụ với owner phù hợp. |
| Không có đường khi tertiary cũng vắng. | Blocker vô hạn hoặc tự ý vượt quyền. | Kích hoạt major incident path, chế độ hành động giới hạn. |
| Diễn tập chỉ gọi điện mà không kiểm tra quyền/runbook. | Backup trên giấy vẫn không thể ứng cứu. | Game day end-to-end và thử tài liệu, quyền trong môi trường an toàn. |

## 26. Checklist triển khai chương trình backup vai trò

### Trước incident — Service Owner và người quản lý vận hành

- [ ] Đã xác định các vai trọng yếu cần đường dự phòng theo rủi ro.
- [ ] Mỗi vai có primary, secondary, tertiary/escalation rõ, không trỏ vòng.
- [ ] Người dự phòng có năng lực, thẩm quyền và truy cập theo đúng phạm vi.
- [ ] Tách yêu cầu approver độc lập khỏi Operator và TL khi policy bắt buộc.
- [ ] Roster phản ánh nghỉ phép, vùng giờ, incident đồng thời, liên hệ và lịch trực.
- [ ] Có runbook, dashboard, incident record, mẫu change và communication.
- [ ] Có chính sách ack/accept/escalation theo mức sự cố và vai trò.
- [ ] Đã kiểm thử paging, quyền, khả năng readback và ghi nhận lỗ hổng.

### Khi phát hiện người chính không thể tham gia — IC / Task Tracker

- [ ] Tôi đã ghi vai bị trống, ảnh hưởng, thời điểm và owner theo dõi.
- [ ] Tôi đã gọi secondary và biết trạng thái **page/ack/accept/activate**.
- [ ] Nếu không phản hồi, tôi đã escalates theo ngưỡng và tìm tertiary.
- [ ] Tôi xác nhận người thay có năng lực/quyền, không gán chức danh thay quyền.
- [ ] Tôi bàn giao bối cảnh, quyết định, change-in-flight và lịch thông báo.
- [ ] Người nhận đã readback và một thông báo chuyển vai có timestamp được phát.
- [ ] Người chính nếu trở lại không tự lấy lại vai đang do người khác giữ.
- [ ] Không có hành động nguy hiểm được thực hiện ngoài approval/runbook.

### Sau khi kích hoạt — Người thay thế

- [ ] Tôi biết mục tiêu, tác động, metric và điều chưa được chứng minh.
- [ ] Tôi biết vai nào mình nhận, phạm vi nào không thuộc quyền mình.
- [ ] Tôi đã nhận các việc, blocker, checkpoint và người cần liên hệ.
- [ ] Tôi biết ai là IC, TL, Operator, Comms và approver đương nhiệm.
- [ ] Tôi hiểu thay đổi đang chạy, các thao tác không an toàn để retry và guardrail.
- [ ] Tôi đã báo kết quả checkpoint đầu và ghi các khoảng trống quyền/năng lực.
- [ ] Tôi xác nhận điều kiện phục hồi bằng nguồn kỹ thuật/nghiệp vụ phù hợp.

### Sau incident — Postmortem / Runbook Owner

- [ ] Mọi vai trống hoặc paging thất bại có mốc, tác động và nguồn ghi.
- [ ] Phân tích nguyên nhân hệ thống, không đổ lỗi cá nhân không thể phản hồi.
- [ ] Roster, đường dự phòng, hướng dẫn, cấp quyền và diễn tập được cập nhật.
- [ ] Mỗi action có owner, hạn, điều kiện hoàn tất và phép kiểm thử lại.

## 27. Bài tập ứng dụng và diễn tập

### Bài tập A — Chọn backup đúng chức năng

Đội có A là IC, B là TL ứng dụng, C là Operator, D là DBA và E là Business Owner. B mất liên lạc. Người duy nhất sẵn sàng ngay là C, hiểu thao tác deploy nhưng chưa từng thiết kế phương án rollback; H là TL dự phòng có thể phản hồi qua pager.

**Yêu cầu:** Có nên công bố C là TL? Viết trình tự điều phối thay người với mốc và phạm vi.

*Gợi ý:* C có thể giữ Operator, hỗ trợ thu dữ kiện được phép nhưng không tự nhận toàn bộ TL. Gọi H theo roster, xác nhận năng lực và quyền, giao vai rõ, readback và cập nhật IC. Nếu H chưa phản hồi, dùng tertiary và ghi blocker; không ép C đưa quyết định ngoài năng lực.

### Bài tập B — Phân biệt ack và acceptance

System báo “pager delivered 02:10, ack 02:12”. IC công bố secondary đã nhận vai. Đến 02:18, secondary nói đang tham gia một SEV-1 khác nên không thể tiếp tục. Quy trình thiếu bước nào?

*Gợi ý:* Thiếu **xác nhận khả dụng và chấp nhận vai**, phạm vi và checkpoint. IC phải ghi secondary không thể nhận, kích hoạt tertiary, công bố owner mới và xem lại cải tiến roster.

### Bài tập C — Không có change approver

Một thay đổi liên quan failover có nguy cơ mất dữ liệu. DBA đã đánh giá kỹ thuật; Change Approver chính và secondary chưa phản hồi. IC là người có cấp bậc cao nhất trong cầu thoại. Có thể cho Operator chạy không?

*Gợi ý:* Không tự suy rằng có quyền duyệt. Kiểm tra pre-approved runbook và điều kiện; nếu cần approval thì ghi PENDING, escalates đúng người, chọn biện pháp trong quyền và cập nhật stakeholder. Nếu yêu cầu Data Owner chấp nhận rủi ro, đó còn là một lớp quyết định riêng.

### Bài tập D — Backup có quyền đọc nhưng không có quyền chạy

TL checkout dự phòng H có thể xem trace và xác định flag F có thể giảm lỗi, nhưng không được deploy. Operator chính C mất kết nối, J là Operator dự phòng. H có được dùng tài khoản C không?

*Gợi ý:* Không. H giữ đánh giá chuyên môn và đề xuất; gọi J, xác minh quyền và approval rồi J mới thao tác với audit riêng. Không chia sẻ credential.

### Bài tập E — Comms vắng ngay trước mốc cập nhật

Status page đã hẹn 03:00 ICT. Communications Lead G không thể tham gia từ 02:55, M là backup. Viết một bản activation log 6 dòng và mô tả cách bảo toàn cam kết.

*Gợi ý:* Ghi nguồn thông tin cuối, bản đã duyệt, bản đang chờ, giờ 03:00, người có quyền phê duyệt nội dung và M xác nhận nhận vai. Nếu chưa có ETA, vẫn cập nhật trạng thái đã kiểm chứng đúng giờ theo policy.

### Bài tập F — Người chính quay lại sau khi đã được thay

IC A mất kết nối; D nhận quyền lúc 01:20. A quay lại 01:28 và gửi ngay yêu cầu rollback. Bạn là Operator. Phản ứng phù hợp?

*Gợi ý:* Xác nhận D là IC đương nhiệm, báo A và D về thông tin mới, không thực hiện yêu cầu chỉ dựa trên chức danh cũ. Bất kỳ rollback nào vẫn cần đánh giá TL và approval/target phù hợp. Chỉ đổi IC khi có thủ tục bàn giao mới.

### Bài tập G — Game day 30 phút, nhiều đường dự phòng thất bại

Thiết kế ca diễn tập với các vai IC, TL, DBA, Operator, Change Approver, Communications, Scribe và Payments. Người điều phối đưa sự kiện theo từng mốc:

1. Phút 0: checkout 5xx tăng; có giao dịch mơ hồ.
2. Phút 4: TL chính không thể nhận vì đang ứng cứu incident khác.
3. Phút 7: TL secondary ack nhưng không có quyền production.
4. Phút 10: Operator chính mất mạng trong lúc chuẩn bị preflight.
5. Phút 13: DBA chính không phản hồi; tertiary có chuyên môn nhưng chưa biết incident.
6. Phút 16: Change Approver chính không có mặt, người dự phòng ở múi giờ khác.
7. Phút 20: Operator mới phát hiện target CLI không khớp approval.
8. Phút 24: biện pháp hợp lệ đã được thực thi; metric API tốt hơn nhưng queue lag còn cao.
9. Phút 27: Communications Lead phải rời vai trước giờ hẹn status.
10. Phút 30: IC kiểm tra owner phần tồn và checkpoint tiếp.

Người quan sát chấm:
- Có ghi trạng thái delivered, ack, accepted và activated riêng không?
- Ai có quyền điều phối, chuyên môn, duyệt, thực thi và xác minh?
- Có việc nào trống owner, chỉ có “người đang được gọi” không?
- Có thao tác nào dùng credential người khác hoặc approval sai scope không?
- Có người dự phòng thực sự quá tải hoặc thiếu kỹ năng không?
- Lịch cập nhật người dùng có được giữ không?
- Metric giảm có được xác minh bằng giao dịch thực không?
- Có action cải tiến roster và runbook sau game day không?

## 28. Postmortem không đổ lỗi: tìm điểm yếu của hệ thống dự phòng

Việc người phụ trách **không thể tham gia** không tự chứng minh họ thiếu trách nhiệm: có thể lịch trực sai, kênh paging lỗi, trùng incident, quyền thiếu, ca trực kéo dài hoặc phụ thuộc một chuyên gia duy nhất. Hậu kiểm nên xem **cơ chế tổ chức và công cụ**.

### Câu hỏi phân tích

1. Vai nào từng không có người, kéo dài bao lâu và tác động đến quyết định gì?
2. Primary đã được gọi đúng kênh, đúng ca và đúng ngưỡng chưa?
3. Secondary có thật sự nhận trách nhiệm hay chỉ ack?
4. Người dự phòng có đủ tài liệu, quyền truy cập và năng lực không?
5. Đường tertiary có độc lập và được kiểm thử chưa?
6. Có người bị gọi cho quá nhiều incident hoặc nhiều vai xung đột cùng lúc không?
7. Approval/kiểm soát độc lập có bị nhầm với việc “có đủ hai người” không?
8. Role roster và activation log có ghi mốc hiệu lực rõ không?
9. Thay người có khiến status page trễ hoặc recovery bị kết luận sớm không?
10. Diễn tập và runbook thiếu điều kiện nào khiến người thay phải đoán?

### Biến phát hiện thành thay đổi kiểm chứng được

| Phát hiện | Cải tiến | Cách kiểm chứng |
| --- | --- | --- |
| Secondary ack nhưng đang bận incident khác. | Thêm bước xác nhận availability/acceptance và tertiary tự động. | Game day hai incident đồng thời. |
| TL dự phòng không vào được dashboard. | Rà soát truy cập, runbook và quyền quan sát định kỳ. | Diễn tập đọc telemetry bằng tài khoản backup hợp lệ. |
| Không rõ ai có quyền duyệt failover. | Cập nhật ma trận emergency approver và đường Data/Risk Owner. | Diễn tập approver chính vắng mặt. |
| Operator dự phòng muốn mượn credential. | Chuẩn hóa quyền riêng, audit, quy trình truy cập khẩn cấp. | Tabletop sai quyền và preflight. |
| Hai IC cùng đưa chỉ đạo sau khi người cũ trở lại. | Bổ sung activation/handoff có mốc hiệu lực và quy tắc reentry. | Diễn tập IC mất kết nối rồi quay lại. |
| Comms thay nhưng quên mốc status page. | Thêm communication obligations vào packet. | Diễn tập người Comms rời trước hạn cập nhật. |
| Một chuyên gia là backup cho bốn dịch vụ. | Cross-train, chia tải và thêm tuyến dự phòng độc lập. | Diễn tập nhiều cảnh báo cùng thời điểm. |
| API cải thiện nhưng đơn còn treo. | Bổ sung Payments/Support backup và DoD nghiệp vụ. | Game day metric xanh nhưng queue lag cao. |

Mỗi action cần **owner, hạn, điều kiện hoàn thành và bài kiểm thử lại**. Không biến postmortem thành đánh giá lỗi cá nhân vì họ không thể thức dậy, thiếu sóng hoặc đang xử lý một sự cố nghiêm trọng khác; mục đích là thiết kế khả năng phản hồi có độ tin cậy cao hơn.

## Ghi nhớ

**Người thay thế chỉ hữu ích khi được chọn trước, đủ năng lực và thẩm quyền, có đường gọi rõ, xác nhận nhận vai và biết phải làm gì sau khi kích hoạt.** Mỗi chức năng quan trọng của Incident Command cần cơ chế primary–secondary–escalation phù hợp với rủi ro. Phải phân biệt **đã gửi page, đã ack, đã chấp nhận và đã nhận vai**; công bố một IC đương nhiệm, owner từng nhánh và mốc bàn giao. Thiếu người không hợp thức hóa việc bỏ approval, chia sẻ quyền production hoặc kết luận phục hồi khi chưa có chứng cứ. Nhờ chuẩn bị roster, readback, giới hạn hành động trong quyền và diễn tập cả tình huống mất nhiều đầu mối, đội ứng cứu có thể duy trì điều phối liên tục, giảm thiểu an toàn và học từ sự cố bằng postmortem không đổ lỗi.
