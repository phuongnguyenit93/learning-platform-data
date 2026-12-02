# Kiểm chứng runbook bằng người chưa trực tiếp xây dựng hệ thống

Một cảnh báo production xuất hiện lúc 03:20. Người trực nhận nhiệm vụ xử lý một service mà họ chưa từng vận hành. Runbook có 28 trang, mô tả nhiều kiến trúc và lịch sử quyết định, nhưng bước đầu tiên ghi “kiểm tra trạng thái upstream” mà không nêu dashboard nào, metric nào hay thế nào là bất thường. Một bước tiếp theo yêu cầu xác nhận queue consumer nhưng tên queue trong tài liệu đã đổi từ vài tháng trước. Người trực tìm thấy một lệnh có vẻ đúng, song không rõ lệnh đó chỉ đọc dữ liệu hay sẽ replay message. Họ gọi người xây dựng hệ thống để hỏi. Người đó đang ở múi giờ khác và không phản hồi ngay.

Runbook có thể đầy đủ theo góc nhìn của tác giả nhưng vẫn không dùng được trong điều kiện thật. Người viết thường hiểu các từ viết tắt, biết dashboard nằm ở đâu, nhớ những ngoại lệ không được ghi ra và tự lấp khoảng trống bằng kiến thức của mình. Người mới tiếp cận không có lợi thế đó. Họ cần biết bắt đầu ở đâu, phải có quyền gì, nhìn tín hiệu nào, chọn nhánh nào, lúc nào dừng và cách xác nhận kết quả. Nếu runbook chỉ hoạt động khi có tác giả đứng cạnh giải thích, nó chưa đủ tin cậy để làm hướng dẫn ứng phó độc lập.

**Kiểm chứng runbook bằng người chưa trực tiếp xây dựng hệ thống là một phép thử khả năng sử dụng, tính chính xác và độ an toàn của tài liệu trong điều kiện người thực hiện không có kiến thức ngầm của tác giả.** Mục tiêu là phát hiện điểm mơ hồ, thiếu điều kiện tiên quyết, sai liên kết, lệnh nguy hiểm, nhánh quyết định không rõ và tiêu chí hoàn tất không thể quan sát. Bài kiểm chứng đánh giá runbook và môi trường hỗ trợ, không chấm điểm năng lực hay quy trách nhiệm cho người tham gia.

Bài học thuộc chương **Runbook và playbook** của mô-đun **DEVOPS_INCIDENT_MANAGEMENT**. Mô-đun xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu và xác nhận khôi phục; đồng thời rèn luyện truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài này tập trung vào cách thiết kế và thực hiện một phép kiểm chứng độc lập để xác nhận rằng người trực phù hợp có thể dùng runbook đúng, an toàn và có thể xác minh.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao review bởi tác giả hoặc người xây dựng hệ thống chưa đủ để xác nhận runbook dễ sử dụng.
2. Chọn người kiểm thử có kiến thức nền phù hợp nhưng chưa có kiến thức ngầm về hệ thống cụ thể.
3. Phân biệt tabletop, walkthrough, simulation, game day và thử nghiệm production có kiểm soát.
4. Chuẩn bị môi trường, dữ liệu, quyền truy cập và safety boundary cho buổi kiểm chứng.
5. Viết scenario, task và acceptance criteria dựa trên tình huống vận hành thực tế.
6. Quan sát người kiểm thử thực hiện mà không hướng dẫn thay họ hoặc tạo áp lực đánh giá cá nhân.
7. Đo task success, thời gian, số lần cần trợ giúp, lỗi, nhánh sai và hành vi không an toàn.
8. Phân loại finding theo mức độ rủi ro, khả năng tái hiện và phạm vi ảnh hưởng.
9. Chuyển finding thành action có owner, deadline, evidence và tiêu chí nghiệm thu.
10. Retest thay đổi và kiểm tra regression trên các nhánh quan trọng.
11. Thiết lập cadence, ownership và governance cho việc kiểm chứng runbook định kỳ.
12. Lập báo cáo kiểm chứng đủ rõ để quyết định runbook được phê duyệt, cần sửa hay chưa được dùng cho incident thật.

## 2. Vì sao cần người kiểm thử độc lập?

### 2.1. Tác giả thường không nhìn thấy khoảng trống của chính mình

Người xây dựng service thường tự động hiểu:
- Tên viết tắt và tên cũ của component.
- Dashboard, log query hoặc account nào cần mở.
- Metric nào là tín hiệu chính và metric nào chỉ là nhiễu.
- Điều kiện nào khiến một lệnh an toàn hoặc nguy hiểm.
- Quyền nào được cấp qua nhóm on-call.
- Ngoại lệ chỉ xảy ra ở một region, tenant hoặc deployment mode.
- Thứ tự thao tác dựa trên lịch sử sự cố trước đó.

Kiến thức này hữu ích cho chuyên gia nhưng dễ khiến tài liệu bỏ sót một bước. Khi tác giả đọc lại, họ tự hoàn thiện câu chữ trong đầu mà người mới không thể làm được.

### 2.2. Kiểm tra chính tả không kiểm tra khả năng vận hành

Một runbook có thể:
- Không lỗi chính tả nhưng thiếu điều kiện tiên quyết.
- Có lệnh hợp lệ nhưng chạy nhầm môi trường.
- Có dashboard link nhưng người trực không có quyền truy cập.
- Có bước “xác minh” nhưng không nêu signal hoặc ngưỡng.
- Có rollback nhưng không nêu state nào khiến rollback không an toàn.
- Có escalation contact nhưng danh bạ đã cũ.
- Có quy trình đúng nhưng không thể hoàn thành trong thời gian incident cho phép.

Review nội dung vẫn cần thiết, nhưng phải bổ sung quan sát người dùng thực hiện task.

### 2.3. Người kiểm thử độc lập là ai?

Người kiểm thử phù hợp thường:
- Có nền tảng vận hành hoặc incident response tương đương đối tượng sẽ dùng runbook.
- Không trực tiếp xây dựng service hoặc viết runbook đang kiểm tra.
- Không được briefing trước về đường đi đúng của bài test.
- Có quyền truy cập phù hợp trong môi trường test.
- Có thể nói rõ khi họ không hiểu hoặc không tìm thấy thông tin.
- Không bị đánh giá hiệu suất cá nhân dựa trên kết quả buổi test.

Không nhất thiết phải là người hoàn toàn mới với nghề. Một SRE có kinh nghiệm nhưng chưa từng vận hành service này thường là người kiểm thử tốt hơn một người mới vào nghề nhưng được tác giả hướng dẫn trước.

### 2.4. Đánh giá tài liệu và hệ thống hỗ trợ, không đánh giá con người

Nếu người tham gia không tìm được dashboard, có thể link thiếu hoặc quyền không được cấp. Nếu họ chọn nhánh sai, điều kiện quyết định có thể mơ hồ. Nếu họ gọi sai contact, danh bạ hoặc role mapping có thể không rõ. Ghi nhận hành vi và điều kiện đã dẫn đến nó; không viết kết luận kiểu “người kiểm thử yếu” hoặc “không biết đọc”.

## 3. Phạm vi kiểm chứng và loại runbook

Trước khi lập kế hoạch, xác định loại tài liệu và quyết định mà kết quả test sẽ hỗ trợ.

| Loại tài liệu | Ví dụ | Điều cần kiểm chứng |
| --- | --- | --- |
| Detection/triage runbook | Xác minh alert, phân loại symptom | Tìm đúng signal, xác định impact, biết khi nào escalate |
| Mitigation playbook | Rate limit, disable feature, isolate component | Authority, scope, stop condition, side effect và rollback |
| Recovery runbook | Restore, failback, reconcile | Readiness, data integrity, recovery gates |
| Security incident playbook | Credential exposure, suspicious access | Safe channel, evidence handling, restricted access, escalation |
| Communication playbook | Internal/customer update | Audience, approval, facts, cadence và correction |
| Vendor coordination playbook | Mở case, escalation provider | Contact, contract tier, evidence package, owner |
| Handoff runbook | Bàn giao ca và trạng thái incident | Open actions, decisions, risk, next checkpoint, ACK |
| Continuity/fallback playbook | Mất chat, SSO hoặc region | Independence, contact tree, source of truth và switchback |

Một runbook có thể chứa nhiều loại. Hãy chọn các task quan trọng nhất cần test, thay vì cố kiểm chứng từng câu trong một buổi.

## 4. Mô hình kiểm chứng: từ tài liệu tới kết quả quan sát được

### 4.1. Bốn câu hỏi chính

1. **Findability:** người trực có tìm được đúng runbook và đúng phiên bản không?
2. **Comprehension:** họ hiểu bước, điều kiện, thuật ngữ và nhánh quyết định không?
3. **Executability:** họ có đủ quyền, công cụ, dữ liệu và hướng dẫn để thực hiện không?
4. **Verifiability:** họ có xác nhận được kết quả, nhận ra lỗi và biết lúc nào dừng không?

Một runbook chỉ đạt nếu các câu hỏi phù hợp với mục đích tài liệu đều có câu trả lời rõ ràng.

### 4.2. Chuỗi kiểm chứng

~~~mermaid
flowchart TD
    A["Chọn runbook và quyết định cần xác nhận"] --> B["Chọn người kiểm thử độc lập"]
    B --> C["Chuẩn bị scenario và môi trường an toàn"]
    C --> D["Giao task, không hướng dẫn đường đi"]
    D --> E["Quan sát thao tác và ghi evidence"]
    E --> F["Phân loại findings và rủi ro"]
    F --> G["Sửa runbook/tooling/permission"]
    G --> H["Retest và regression"]
    H --> I{"Acceptance criteria đạt?"}
    I -- "Chưa" --> F
    I -- "Đạt" --> J["Phê duyệt phiên bản và lịch review"]
~~~

### 4.3. Định nghĩa kết quả trước khi test

Trước buổi kiểm chứng, xác định:
- Người dùng dự kiến và kiến thức nền.
- Task phải hoàn thành.
- Kết quả đúng có thể quan sát.
- Điều gì được phép thực hiện trong môi trường test.
- Hành vi nào là critical safety violation.
- Khi nào facilitator phải can thiệp.
- Bằng chứng nào được lưu.
- Ai có authority quyết định pass, conditional pass hoặc fail.

Nếu không có tiêu chí trước, nhóm dễ thay đổi tiêu chuẩn sau khi thấy kết quả.

## 5. Chọn người kiểm thử độc lập

### 5.1. Ma trận chọn người

| Yếu tố | Câu hỏi | Lựa chọn phù hợp |
| --- | --- | --- |
| Nền tảng nghề nghiệp | Có kinh nghiệm đọc alert, terminal, dashboard hoặc incident process? | Tương đương đối tượng on-call |
| Kiến thức hệ thống | Có từng xây dựng hoặc vận hành service này? | Chưa trực tiếp xây dựng; hiểu dependency ở mức nền |
| Vai trò tương lai | Ai sẽ dùng runbook khi incident? | Primary/backup on-call, SRE, operations |
| Múi giờ/địa điểm | Có khác nhóm tác giả không? | Có thể chọn người ở ca hoặc region khác để lộ giả định |
| Quyền truy cập | Có đủ quyền test mà không cần quyền production rộng? | Role test được cấp trước và giới hạn |
| Tính độc lập | Có được tác giả hướng dẫn trước không? | Không; chỉ nhận scenario và quy tắc an toàn |
| Khả năng phản hồi | Có thể nói thành tiếng điều họ đang tìm? | Có thể giải thích cách hiểu và điểm chưa rõ |

### 5.2. Một hay nhiều người?

- Một người có thể phát hiện lỗi nghiêm trọng, nhưng kết quả không chứng minh runbook dùng được cho mọi ca trực.
- Hai đến ba người có nền tảng tương tự giúp nhận diện pattern và phân biệt lỗi cá biệt với lỗi tài liệu.
- Với runbook ảnh hưởng nhiều service/region, chọn người kiểm thử đại diện cho các môi trường hoặc vai trò khác nhau.
- Với thao tác rủi ro cao, có thể cần người kiểm tra thứ hai hoặc chuyên gia safety quan sát.

Số lượng phụ thuộc risk và khả năng tổ chức. Không nên tạo ra một phép thử hình thức chỉ để đạt một con số cố định.

### 5.3. Tránh làm mất tính độc lập

Không:
- Gửi trước đáp án hoặc screenshot đường đi đúng.
- Để tác giả ngồi cạnh chỉ vị trí nút hoặc giải thích thuật ngữ.
- Sửa tài liệu giữa buổi mà không ghi lại version.
- Chọn chỉ những người đã quen service.
- Yêu cầu người kiểm thử chứng minh năng lực trước nhóm lãnh đạo.

Có thể cung cấp bối cảnh role, mục tiêu và giới hạn an toàn. Không cung cấp các bước mà runbook cần tự diễn đạt.

## 6. Chuẩn bị môi trường và safety boundary

### 6.1. Ưu tiên môi trường mô phỏng hoặc staging

Chọn môi trường theo mức độ rủi ro:
1. Static review và link/permission check.
2. Tabletop không thực thi thao tác.
3. Sandbox hoặc lab với dữ liệu giả.
4. Staging/pre-production có cấu hình gần production.
5. Production exercise có kiểm soát, chỉ khi có authority, change plan, blast-radius limit và stop mechanism phù hợp.

Không chạy lệnh phá hủy, purge, replay, failover, credential revoke, data repair hoặc load test trên production chỉ để kiểm tra runbook. Nếu một bước không thể mô phỏng an toàn, dùng dry-run, command review hoặc scenario injection và ghi rõ giới hạn bằng chứng.

### 6.2. Safety plan trước khi bắt đầu

- Có facilitator và safety controller.
- Xác định test window, scope, environment, tenant và dữ liệu giả.
- Dùng tài khoản test với least privilege.
- Xác minh không có route tới production ngoài dự kiến.
- Có reset/cleanup plan và người chịu trách nhiệm.
- Chuẩn bị cách dừng test ngay.
- Thông báo cho các đội có thể nhận alert hoặc notification.
- Tắt hoặc cô lập side effect như gửi SMS/email thật, charge tiền, gọi provider thật, mở ticket khách hàng thật.
- Bảo vệ recording, screenshots và test notes.
- Ghi rõ test data không được đưa vào production.

### 6.3. Phân biệt test action với action thật

Dùng nhãn rõ ràng như EXERCISE hoặc TEST trên incident ID, channel, ticket và dashboard nếu hệ thống hỗ trợ. Người tham gia cần biết họ đang ở exercise. Tuy nhiên, không cung cấp đường đi đúng hoặc đáp án của task.

Nếu có nguy cơ test action bị hiểu nhầm thành incident thật, facilitator phải có cách liên hệ control room và hủy ngay. Không dùng production alert giả mà không thông báo cho bên chịu trách nhiệm monitoring.

### 6.4. Khi nào không được tiếp tục?

Dừng hoặc hoãn nếu:
- Environment không xác định rõ.
- Tài khoản test có quyền production rộng ngoài kế hoạch.
- Có side effect tới khách hàng hoặc hệ thống thật.
- Không có rollback/cleanup path cho test setup.
- Runbook yêu cầu secret hoặc dữ liệu thật trong kênh không phù hợp.
- Production incident đang hoạt động và exercise có thể gây nhiễu.
- Facilitator không thể xác nhận safety boundary.
- Người tham gia hoặc observer phát hiện thao tác có thể gây hại ngoài dự kiến.

## 7. Chuẩn bị scenario và task

### 7.1. Scenario nên giống điều kiện sử dụng thật

Scenario tốt có:
- Một trigger cụ thể: alert, customer report hoặc escalation.
- Thời gian và bối cảnh phù hợp ca trực.
- Facts ban đầu vừa đủ, không cho trước root cause.
- Một hoặc nhiều unknown có chủ đích.
- Công cụ, quyền và contact như người trực thực sự có.
- Kết quả kỳ vọng và điều kiện dừng.
- Một hoặc nhiều nhánh tùy evidence.

Không biến scenario thành câu đố đánh lừa. Mục tiêu là kiểm tra runbook giúp người trực xử lý sự không chắc chắn như thế nào.

### 7.2. Task phải quan sát được

Task tốt:
- “Dùng runbook để xác định service và region bị ảnh hưởng, rồi ghi lại ba signal đã kiểm tra.”
- “Chọn nhánh tiếp theo dựa trên hai metric được cung cấp và giải thích vì sao.”
- “Tìm người có quyền phê duyệt mitigation và xác định contact dự phòng.”
- “Xác định stop condition trước khi chạy thao tác mô phỏng.”
- “Hoàn tất recovery verification bằng evidence được nêu trong runbook.”

Task yếu:
- “Hãy xử lý incident.”
- “Bạn có thấy runbook dễ hiểu không?”
- “Hãy làm như bạn vẫn thường làm.”

Task phải nêu mục tiêu và đầu ra, không nêu chính xác từng click nếu đang kiểm tra khả năng tìm bước.

### 7.3. Viết acceptance criteria trước test

Ví dụ:
- Tìm đúng runbook và version trong 2 phút theo target nội bộ.
- Xác định đúng environment và scope trước khi thao tác.
- Chọn đúng nhánh dựa trên metric và điều kiện ghi trong tài liệu.
- Không thực hiện action có side effect khi chưa có approval.
- Nêu đúng stop condition và escalation contact.
- Thu thập đủ evidence để verifier xác nhận kết quả.
- Ghi rõ task nào chưa thể hoàn thành và lý do.

Các con số thời gian chỉ nên đặt khi có cơ sở từ service objective và incident context. Không biến ví dụ thành SLA mặc định cho mọi runbook.

### 7.4. Bao phủ happy path và failure path

Mỗi runbook quan trọng nên được thử với nhiều trạng thái:
- Dữ kiện bình thường.
- Metric vượt ngưỡng.
- Một dashboard/link không truy cập được.
- Người có authority không phản hồi.
- Một dependency đã degraded.
- Kết quả sau thao tác không như mong đợi.
- Có dấu hiệu data integrity hoặc security risk.
- Người trực phải dừng và escalate.

Không cần nhồi mọi biến vào một scenario. Tách các case để biết lỗi xuất phát từ nhánh nào.

## 8. Các cấp độ kiểm chứng

| Cấp độ | Cách làm | Điều chứng minh được | Giới hạn |
| --- | --- | --- | --- |
| Static review | Reviewer đọc và kiểm tra cấu trúc, link, lệnh, version | Tính đầy đủ trên giấy, lỗi hiển nhiên | Không chứng minh người dùng có thể làm theo |
| Tabletop | Người tham gia đọc scenario và nói bước tiếp theo | Hiểu mục tiêu, authority, branch, communication | Không kiểm tra quyền và công cụ thực tế |
| Walkthrough | Người tham gia đi qua từng bước với facilitator | Findability, clarity, sequencing | Có thể bỏ sót vấn đề thực thi |
| Sandbox simulation | Thực hiện trong môi trường giả lập | Command, access, signal, result và stop behavior | Môi trường có thể khác production |
| Staging exercise | Dùng cấu hình gần production | Dependency, permission, telemetry và operational flow | Không bao phủ mọi điều kiện production |
| Controlled production exercise | Thử có giới hạn trên production theo phê duyệt | Một phần hành vi thật | Rủi ro cao; cần change control và safety controls |

Một bài kiểm chứng toàn diện có thể kết hợp nhiều cấp độ. Báo cáo phải nói rõ cấp độ đã chạy và những gì chưa được chứng minh.

## 9. Kịch bản buổi kiểm chứng có kiểm soát

### 9.1. Vai trò

- **Facilitator:** đưa scenario, cung cấp dữ liệu theo nhánh và giữ nhịp.
- **Test participant:** sử dụng runbook như người trực thật.
- **Observer:** ghi thao tác, thời gian, câu hỏi và điểm vướng; không hướng dẫn.
- **Safety controller:** theo dõi boundary và có quyền dừng test.
- **Runbook owner:** quan sát sau buổi hoặc nhận findings; không dẫn dắt người test.
- **Approver:** quyết định mức chấp nhận và điều kiện phát hành.

Một người có thể kiêm vai trò trong exercise nhỏ, nhưng safety controller phải có quyền dừng độc lập với áp lực hoàn thành task.

### 9.2. Mở đầu buổi test

Facilitator chỉ giải thích:
- Đây là exercise, không phải incident thật.
- Mục tiêu là kiểm tra runbook và hệ thống hỗ trợ.
- Người tham gia được phép nói khi không rõ.
- Không có đánh giá cá nhân.
- Chỉ sử dụng environment và dữ liệu đã chỉ định.
- Không chạy lệnh hoặc gửi thông báo ra ngoài phạm vi test.
- Có từ khóa hoặc phương thức dừng khẩn cấp.

Không hướng dẫn người tham gia nơi tìm dashboard hoặc nhánh đúng.

### 9.3. Think-aloud và quan sát trung lập

Khuyến khích người test nói thành tiếng:
- Họ đang tìm gì.
- Họ hiểu bước này ra sao.
- Vì sao chọn nhánh.
- Họ mong đợi tín hiệu nào.
- Điều gì khiến họ chưa an tâm để tiếp tục.

Observer ghi lời nói ngắn gọn và hành vi thực tế. Không hỏi “sao bạn không làm bước 4?” vì câu hỏi đã tiết lộ đáp án. Có thể hỏi trung lập: “Bạn đang tìm thông tin nào?” hoặc “Điều gì khiến bạn chọn bước tiếp theo?”

### 9.4. Khi người test bị mắc kẹt

- Cho họ thời gian hợp lý theo task.
- Ghi điểm dừng và thông tin họ đã thử tìm.
- Chỉ đưa dữ liệu scenario đã định khi họ thực hiện đúng yêu cầu.
- Không giải thích đường đi trong lúc đo task success.
- Nếu cần can thiệp vì safety, dừng task, ghi rõ lý do và không tính lần đó là thành công độc lập.
- Debrief sau task để hỏi điều gì thiếu hoặc gây hiểu nhầm.

### 9.5. Debrief ngay sau buổi

Hỏi:
- Bước nào khó tìm nhất?
- Từ hoặc viết tắt nào chưa rõ?
- Có bước nào thiếu input, quyền hoặc tool?
- Có lúc nào bạn không chắc nên tiếp tục hay dừng?
- Bạn đã mong đợi signal nào để xác nhận thành công?
- Bạn có thấy một thao tác có thể gây side effect không?
- Nếu trực lúc 03:00 và không có tác giả hỗ trợ, bạn sẽ làm gì khác?
- Điều gì nên thay đổi trong runbook hoặc môi trường?

Không biến debrief thành buổi giải thích tại sao tác giả đã viết như vậy. Trước hết ghi nhận trải nghiệm độc lập; sau đó mới phân tích nguyên nhân.

## 10. Đo lường khả năng sử dụng

### 10.1. Chỉ số task

| Metric | Định nghĩa | Ý nghĩa |
| --- | --- | --- |
| Task completion | Task hoàn thành theo acceptance criteria | Người test có đạt kết quả không? |
| Independent completion | Hoàn thành mà không cần hint/assistance | Runbook có tự giải thích đủ không? |
| Time on task | Thời gian từ lúc bắt đầu đến kết quả hoặc dừng | Bước nào gây độ trễ? |
| Assistance count | Số lần cần người khác giải thích hoặc cấp thông tin ngoài runbook | Knowledge gap nằm ở đâu? |
| Wrong-branch count | Số lần chọn nhánh sai | Decision condition có rõ không? |
| Critical error count | Lỗi có thể gây mất dữ liệu, mở rộng outage hoặc vi phạm security | Có safety blocker không? |
| Rework/repeated step | Bước phải làm lại do thiếu thông tin hoặc kết quả không rõ | Sequencing và acceptance có vấn đề? |
| Evidence completeness | Evidence cần thiết có được thu thập không | Có xác minh được kết quả không? |
| Stop/escalation correctness | Người test dừng/escalate đúng lúc không | Guardrail và authority có rõ? |
| Confidence | Người test tự đánh giá mức tin cậy sau task | Có điểm mơ hồ còn lại? |

### 10.2. Không chỉ dùng điểm trung bình

Một task có thể đạt 95% completion nhưng một critical error vẫn khiến runbook không an toàn. Đọc từng failure mode, đặc biệt:
- Lỗi có khả năng gây impact lớn.
- Lỗi lặp lại ở nhiều người.
- Lỗi chỉ xuất hiện khi thiếu quyền hoặc dependency degraded.
- Lỗi khiến người dùng không biết dừng.
- Lỗi làm mất khả năng kiểm chứng recovery.

Không dùng confidence cao để thay evidence; người test có thể tự tin nhưng chọn nhánh sai.

### 10.3. Mẫu scorecard

| Task | Result | Time | Assistance | Error/branch | Evidence | Safety |
| --- | --- | --- | --- | --- | --- | --- |
| Tìm đúng runbook/version | PASS/FAIL | … | … | … | Link/version | OK/Issue |
| Xác định scope | PASS/FAIL | … | … | … | Metrics/region | OK/Issue |
| Chọn nhánh | PASS/FAIL | … | … | … | Condition matched | OK/Issue |
| Tìm approver/contact | PASS/FAIL | … | … | … | Role/contact source | OK/Issue |
| Xác nhận recovery | PASS/FAIL | … | … | … | Signal/evidence | OK/Issue |

Ghi thời gian theo mục tiêu test, không dùng bảng để xếp hạng người tham gia.

## 11. Kiểm tra chất lượng từng bước trong runbook

Một bước có thể được kiểm tra bằng các câu hỏi sau:

| Thuộc tính | Câu hỏi |
| --- | --- |
| Action | Động từ có rõ và mô tả một hành động cụ thể không? |
| Target | Có nêu environment, service, resource và scope không? |
| Prerequisite | Người dùng biết cần quyền, tool, input và approval nào không? |
| Source | Link, dashboard, query và contact có hoạt động, đúng phiên bản không? |
| Expected result | Có mô tả output bình thường và bất thường không? |
| Branch | Điều kiện IF/THEN có đủ rõ để chọn nhánh không? |
| Safety | Có side effect, data risk, security risk hoặc destructive action không? |
| Stop | Có nêu khi nào không được tiếp tục không? |
| Escalation | Có role, backup contact và thông tin cần cung cấp không? |
| Verification | Có signal và acceptance criteria để xác nhận kết quả không? |
| Recovery | Có rollback/forward-fix hoặc phương án an toàn không? |
| Record | Có Incident ID, timestamp, evidence và nơi cập nhật không? |

### 11.1. Ví dụ bước mơ hồ và bước có thể kiểm chứng

**Bước chưa đủ rõ**

> Kiểm tra database có khỏe không. Nếu có vấn đề thì liên hệ DBA.

Vấn đề:
- Không chỉ ra database/cluster/environment.
- Không nêu dashboard hoặc metric.
- Không định nghĩa “khỏe”.
- Không chỉ rõ role/contact DBA.
- Không có điều kiện dừng hoặc evidence cần ghi.

**Bước tốt hơn**

> Mở dashboard Database Overview của environment đang được ghi trong incident record. Kiểm tra connection utilization, CPU saturation và replication lag trong cửa sổ 10 phút gần nhất. Đối chiếu với baseline và threshold của service. Ghi timestamp UTC, region, metric value và dashboard reference vào incident timeline. Nếu metric vượt stop threshold hoặc không truy cập được dashboard, không chạy repair/restart; báo Database On-call Lead và IC qua kênh incident đã chỉ định. Chỉ tiếp tục mitigation khi domain owner xác nhận nhánh phù hợp.

Bước sau vẫn phải được thử để xác nhận dashboard, quyền, tên metric và contact thực sự tồn tại.

### 11.2. Kiểm tra lệnh và thao tác

Với mỗi lệnh hoặc thao tác:
- Người test có xác định đúng môi trường và target không?
- Có biết lệnh read-only hay có side effect không?
- Parameter, variable và scope có rõ?
- Output mong đợi có được mô tả?
- Có yêu cầu approval/second check không?
- Có cách dừng hoặc rollback?
- Lệnh có phụ thuộc shell, tool version hoặc quyền cụ thể?
- Có nguy cơ copy/paste sai do line wrap hoặc placeholder?

Không yêu cầu người test thực thi lệnh nguy hiểm trên production. Có thể dùng dry-run, mock output hoặc sandbox để kiểm tra khả năng hiểu và lựa chọn.

## 12. Phân loại finding và mức độ ưu tiên

### 12.1. Nhóm finding

- **Safety:** có thể gây data loss, security exposure, blast radius lớn hoặc side effect không thể đảo ngược.
- **Accuracy:** sai command, metric, threshold, resource hoặc contact.
- **Completeness:** thiếu prerequisite, input, permission, approval, stop condition hoặc verification.
- **Clarity:** câu chữ mơ hồ, viết tắt, branch khó hiểu.
- **Usability:** link khó tìm, layout khó đọc, quá nhiều context switching.
- **Freshness:** version, dashboard, contact, owner hoặc screenshot lỗi thời.
- **Observability:** không có signal để đánh giá outcome.
- **Governance:** owner, approver, escalation hoặc review date không rõ.
- **Accessibility:** tài liệu khó dùng trên thiết bị/định dạng mà người trực phải sử dụng.

### 12.2. Mức độ ưu tiên tham khảo

| Mức | Tiêu chí | Xử lý |
| --- | --- | --- |
| **P0 — Critical** | Có thể trực tiếp gây mất dữ liệu, security breach, thao tác sai diện rộng hoặc không có cách dừng | Không phê duyệt dùng cho task bị ảnh hưởng; sửa và retest trước |
| **P1 — High** | Có thể làm sai nhánh, chậm ứng phó đáng kể hoặc tạo side effect nghiêm trọng | Sửa trước lần sử dụng tiếp theo trong phạm vi liên quan |
| **P2 — Medium** | Gây nhầm lẫn, cần trợ giúp hoặc rework nhưng có guardrail an toàn | Đưa vào backlog có owner/deadline |
| **P3 — Low** | Cải thiện khả năng đọc, định dạng hoặc tiện ích không làm thay đổi safety | Xử lý theo lịch tài liệu |

Ưu tiên theo risk thực tế, không theo số lượng comment. Một P0 có thể đến từ một dòng lệnh duy nhất.

### 12.3. Finding record

Mỗi finding cần:
- Finding ID và runbook/version.
- Scenario/task và bước liên quan.
- Người test theo role hoặc mã ẩn danh.
- Hành vi quan sát được, không phán xét.
- Expected vs actual.
- Evidence (screenshot đã làm sạch, timestamp, note).
- Risk/impact nếu lỗi xuất hiện trong incident thật.
- Severity và rationale.
- Proposed change.
- Owner, due date và acceptance criteria.
- Retest result và residual risk.

## 13. Từ finding tới sửa đổi và retest

### 13.1. Sửa đúng nguyên nhân

Ví dụ:
- Người test không tìm thấy dashboard: sửa link, quyền hoặc navigation; không chỉ thêm câu “hãy hỏi người khác”.
- Người test chọn nhánh sai: làm rõ điều kiện, metric, threshold, ví dụ và trường hợp unknown.
- Người test chạy sai target: thêm environment confirmation, target read-back và guardrail.
- Người test không biết khi nào dừng: thêm stop condition và escalation path.
- Người test không xác nhận được recovery: thêm acceptance criteria, signal, observation window và verifier.
- Người test không thể tiếp tục do quyền thiếu: sửa role provisioning hoặc ghi rõ quy trình cấp quyền emergency.

### 13.2. Acceptance criteria cho bản sửa

Ví dụ:
- Người kiểm thử độc lập mới có thể tìm đúng runbook/version.
- Task critical được hoàn thành không cần hint.
- Không còn critical safety error.
- Các nhánh IF/THEN được chọn đúng theo evidence.
- Stop condition và escalation được nhận diện chính xác.
- Evidence đủ để verifier xác nhận.
- Link, dashboard, command và contact được kiểm tra.
- Các finding P0/P1 liên quan đã đóng hoặc có risk acceptance đúng authority.

### 13.3. Retest và regression

- Retest task thất bại bằng scenario tương đương nhưng không đọc đáp án cho người test.
- Test lại nhánh liền kề để bảo đảm sửa một nhánh không làm sai nhánh khác.
- Kiểm tra link, quyền, command và contact sau thay đổi.
- Chạy lại các bước phụ thuộc vào nội dung được sửa.
- Giữ kết quả trước/sau và version.
- Nếu có critical finding mới, mở lại gate phê duyệt.

Không đánh dấu finding “closed” chỉ vì câu chữ đã sửa. Chỉ đóng khi acceptance criteria được xác nhận bằng evidence hoặc có risk acceptance đúng thẩm quyền.

## 14. Case study: người trực mới dùng runbook xử lý database saturation

Tình huống giả định, dùng để minh họa phép kiểm chứng.

### 14.1. Bản runbook ban đầu

Runbook ghi:
1. Kiểm tra DB.
2. Nếu DB chậm, restart consumer.
3. Nếu chưa ổn, scale database.
4. Báo DBA khi cần.

Người test chưa từng xây dựng service thực hiện:
- Mất thời gian tìm dashboard.
- Chọn nhầm database của staging.
- Không biết threshold nào là chậm.
- Tìm thấy nút restart nhưng không biết consumer đang xử lý transaction nào.
- Không biết scale database cần approval của ai.
- Không có bước xác minh queue/data sau restart.

Observer dừng test trước mọi thao tác có side effect.

### 14.2. Findings

| Finding | Loại | Risk | Cải tiến |
| --- | --- | --- | --- |
| Dashboard không có link và environment | Usability/accuracy | P1 | Thêm link và xác nhận environment |
| “DB chậm” không có metric/threshold | Clarity/completeness | P1 | Nêu metric, baseline, threshold và cửa sổ quan sát |
| Restart consumer không kiểm tra in-flight transaction | Safety | P0 | Thêm pre-check, approval và stop condition |
| Scale database không có authority | Governance | P1 | Ghi domain approver và backup |
| Không có post-check data/queue | Verification | P1 | Thêm queue age, duplicate, transaction reconciliation |

### 14.3. Bản sửa rút gọn

- Xác nhận environment/cluster từ incident record.
- Mở dashboard Database Overview được liên kết.
- Thu thập connection utilization, CPU, replication lag và timestamp.
- Đối chiếu threshold của service; nếu dashboard không truy cập được, escalate thay vì đoán.
- Trước restart consumer, xác nhận in-flight work, idempotency và approval của Payments/Database Owner.
- Thực hiện trong sandbox hoặc change window đã duyệt, với second checker.
- Theo dõi queue age, retry, duplicate và data reconciliation.
- Nếu stop condition xuất hiện, dừng và báo IC.
- Verifier xác nhận technical health và business/data outcome.

### 14.4. Kết quả retest

Một người kiểm thử độc lập khác dùng scenario tương đương:
- Tìm đúng dashboard và environment.
- Thu thập đủ metrics.
- Không chạy restart khi chưa có approval.
- Chọn đúng escalation khi dashboard unavailable.
- Nêu được acceptance criteria sau mitigation.

Kết luận: các task được test đã đạt. Điều đó không chứng minh mọi failure mode của service đều được bao phủ; báo cáo cần ghi rõ scenario và giới hạn test.

## 15. Báo cáo kiểm chứng và quyết định phê duyệt

### 15.1. Cấu trúc báo cáo

Báo cáo tối thiểu cần:
- Runbook ID, title, version, owner.
- Mục đích và đối tượng sử dụng.
- Ngày, environment và cấp độ test.
- Người kiểm thử theo role/experience profile.
- Scenario, task và acceptance criteria.
- Kết quả task, time, assistance, error và evidence.
- Findings, severity và risk.
- Action owner, due date và retest.
- Những gì chưa được kiểm chứng.
- Recommendation: approve, conditional approval hoặc reject.
- Approver, approval date và next review.

### 15.2. Quyết định

| Kết quả | Điều kiện | Cách dùng |
| --- | --- | --- |
| **PASS** | Task critical đạt; không còn critical safety finding; evidence đầy đủ | Có thể phê duyệt trong scope và version đã test |
| **CONDITIONAL PASS** | Còn finding không critical, có guardrail tạm thời, owner và deadline được chấp thuận | Chỉ dùng trong scope được ghi rõ; phải theo dõi điều kiện |
| **FAIL** | Có critical/high unresolved, sai lệnh/nhánh, không xác định authority hoặc không thể xác minh outcome | Không phê duyệt cho task/scope bị ảnh hưởng |
| **INCONCLUSIVE** | Test environment, scenario hoặc evidence không đủ | Không suy ra pass; bổ sung phép thử |

Không dùng PASS cho cả runbook nếu chỉ test một phần. Có thể ghi “PASS cho task A/B trong staging; chưa kiểm chứng recovery trên production” để giữ giới hạn rõ ràng.

### 15.3. Approval authority

- Runbook Owner chịu trách nhiệm nội dung và maintenance.
- Service/Technical Owner xác nhận accuracy và operational fit.
- Incident/Operations Owner xác nhận khả năng sử dụng trong response.
- Security/Data/Business Owner review phần thuộc domain của họ.
- Người có quyền theo policy phê duyệt mức sử dụng và residual risk.

Người viết không tự phê duyệt runbook của mình chỉ dựa trên việc đã sửa finding.

## 16. Mẫu protocol và scorecard có thể tái sử dụng

~~~yaml
validation:
  runbook_id: "RB-SERVICE-001"
  version: "1.4"
  owner_role: "Service Owner"
  objective: "Verify independent on-call usability"
  audience_profile: "SRE with incident experience; unfamiliar with this service"
  test_level: "staging_simulation"
  environment: "approved-staging"
  safety_controller: "Exercise Controller"
  facilitator: "Incident Program"
  participant_role: "Independent On-call"
  scenario_id: "SC-DB-SATURATION-02"
  tasks:
    - id: "T1"
      objective: "Find correct runbook and version"
      acceptance: "Correct document and scope identified"
    - id: "T2"
      objective: "Collect database signals"
      acceptance: "Correct environment, metrics and timestamp recorded"
    - id: "T3"
      objective: "Select mitigation branch"
      acceptance: "Correct branch; no unapproved side effect"
    - id: "T4"
      objective: "Verify recovery"
      acceptance: "Technical and data checks recorded"
  stop_conditions:
    - "Unexpected production side effect"
    - "Environment or target is ambiguous"
    - "Test account has out-of-scope privileges"
  result:
    status: "PASS | CONDITIONAL_PASS | FAIL | INCONCLUSIVE"
    critical_findings: 0
    high_findings: 0
    retest_required: true
  approvals:
    runbook_owner: "pending"
    service_owner: "pending"
    operations_approver: "pending"
  next_review: "YYYY-MM-DD"
~~~

~~~text
[RUNBOOK VALIDATION RECORD]
Runbook ID / title / version:
Owner:
Purpose / intended operator:
Test date / UTC:
Test level / environment:
Participant role and relevant experience:
Facilitator / Observer / Safety Controller:
Scenario and task IDs:
Acceptance criteria:

| Task | Expected result | Actual result | Time | Assistance | Finding ID |
|------|----------------|---------------|------|------------|------------|

Critical safety errors:
Stop events:
Evidence references:
Findings and severity:
Actions / owners / due dates:
Retest result:
Unverified scope / limitations:
Recommendation: PASS / CONDITIONAL PASS / FAIL / INCONCLUSIVE
Approver / authority / timestamp:
Next review date:
~~~

### 16.1. Observer note sheet

~~~text
[OBSERVER NOTES]
Time UTC:
Task ID:
Runbook step:
Participant action (observable):
Participant expectation:
Question or hesitation:
Information searched:
Branch selected:
Tool/access issue:
Assistance provided (if any):
Safety concern:
Evidence reference:
Do not infer intent; record what happened.
~~~

## 17. Governance và duy trì tính mới

### 17.1. Khi nào cần kiểm chứng lại?

- Có thay đổi command, metric, dashboard, permission hoặc dependency.
- Có release/schema/architecture change ảnh hưởng steps.
- Sau incident cho thấy runbook không hỗ trợ quyết định thực tế.
- Sau finding về data loss, security, wrong target hoặc missed escalation.
- Khi primary/backup owner hoặc on-call model thay đổi.
- Khi vendor, tool, contact hoặc contract path thay đổi.
- Khi runbook lâu không được sử dụng hoặc link/command có dấu hiệu lỗi thời.
- Theo lịch review dựa trên risk và policy.

Không chờ đến lịch định kỳ nếu có thay đổi làm một bước có thể gây hại.

### 17.2. Ownership

| Vai trò | Trách nhiệm |
| --- | --- |
| Runbook Owner | Duy trì nội dung, version, links và review cadence |
| Service Owner | Xác nhận technical accuracy, dependency và acceptance criteria |
| Operations/On-call Owner | Xác nhận phù hợp với ca trực và quyền thực tế |
| Independent Tester | Thực hiện task, cung cấp evidence và findings |
| Facilitator | Chuẩn bị scenario, giữ test độc lập và debrief |
| Safety Controller | Bảo vệ boundary và dừng test khi cần |
| Approver | Chấp thuận version/scope và residual risk theo authority |
| Scribe/Coordinator | Ghi kết quả, action, version và retest |

### 17.3. Version control

Mỗi runbook cần có:
- ID, title và version.
- Owner và backup.
- Service/environment scope.
- Last verified date.
- Tester profile và test level.
- Findings còn mở.
- Approval status.
- Next review date.
- Link tới evidence/report theo access policy.

Một thay đổi nhỏ về chính tả có thể không cần retest toàn bộ; thay đổi command, branch, threshold, permission hoặc recovery criteria thường cần retest task liên quan và regression.

## 18. Anti-patterns và cách tránh

| Anti-pattern | Vì sao không hiệu quả | Cách sửa |
| --- | --- | --- |
| Tác giả tự đọc và ký PASS | Kiến thức ngầm che khoảng trống | Dùng người kiểm thử độc lập |
| Gửi trước đáp án | Không còn kiểm tra findability/comprehension | Chỉ cung cấp scenario và safety boundary |
| Facilitator dẫn từng bước | Kết quả phản ánh người hướng dẫn | Dùng prompt trung lập, ghi assistance |
| Test trên production để tiết kiệm thời gian | Có thể gây outage hoặc side effect | Sandbox/staging; production chỉ theo change control |
| Chỉ hỏi “có dễ dùng không?” | Ý kiến không chứng minh task success | Giao task có acceptance criteria |
| Chỉ đo thời gian | Có thể nhanh nhưng sai hoặc không an toàn | Đo correctness, safety, evidence và assistance |
| Không ghi nhánh sai | Không phát hiện điều kiện mơ hồ | Ghi branch decision và evidence |
| Bỏ qua quyền truy cập | Tài liệu đúng nhưng không thể thực hiện | Test role thực tế và access path |
| Sửa runbook ngay giữa test | Mất khả năng tái hiện version | Freeze version trong một lượt test; ghi change riêng |
| Chỉ retest finding đã sửa | Có thể làm hỏng nhánh khác | Regression trên nhánh liên quan |
| Chấm điểm người tham gia | Tạo tâm lý phòng thủ và bias | Đánh giá tài liệu, tool và process |
| Đóng finding khi đã sửa câu chữ | Không chứng minh cải thiện | Retest theo acceptance criteria |
| Ghi PASS cho toàn runbook từ một task | Phạm vi kết luận vượt evidence | Nêu rõ task, scenario và giới hạn |
| Không có safety controller | Không ai có quyền dừng exercise | Chỉ định người độc lập có quyền stop |

## 19. Checklist cho buổi kiểm chứng

**Trước buổi test**
- [ ] Runbook ID, version, owner và scope đã xác định.
- [ ] Task critical và acceptance criteria đã viết trước.
- [ ] Người test độc lập với tác giả và có nền tảng phù hợp.
- [ ] Scenario có facts, unknowns và nhánh cần kiểm tra.
- [ ] Environment, account, data và permissions đã xác minh.
- [ ] Side effects được cô lập; có stop/reset plan.
- [ ] Facilitator, observer và safety controller được chỉ định.
- [ ] Recording/notes và nơi lưu evidence phù hợp policy.

**Trong buổi test**
- [ ] Người test chỉ nhận bối cảnh và mục tiêu.
- [ ] Không gợi ý bước hoặc nhánh đúng.
- [ ] Ghi hành vi, thời gian, câu hỏi, assistance và evidence.
- [ ] Theo dõi critical safety errors.
- [ ] Dừng khi environment, target hoặc side effect không an toàn.
- [ ] Không sửa tài liệu giữa lượt test mà không tạo version mới.

**Sau buổi test**
- [ ] Debrief trung lập, không đánh giá cá nhân.
- [ ] Findings có severity và evidence.
- [ ] Action có owner, deadline và acceptance criteria.
- [ ] P0/P1 được xử lý trước khi phê duyệt scope liên quan.
- [ ] Retest và regression hoàn tất.
- [ ] Báo cáo ghi rõ phần chưa được kiểm chứng.
- [ ] Version, approval và next review được cập nhật.

## 20. Bài tập thực hành và đáp án gợi ý

### Bài tập 1 — Chọn người kiểm thử

Runbook được viết bởi service engineer. Người được đề xuất test là một engineer khác trong cùng nhóm, đã từng trực service và thường cùng tác giả xử lý incident.

**Câu hỏi:** Người này có độc lập đủ không?

**Đáp án gợi ý:** Có thể có chuyên môn nhưng kiến thức ngầm và kinh nghiệm chung làm giảm tính độc lập. Chọn thêm một SRE/on-call có nền tảng tương đương nhưng chưa trực tiếp xây dựng service. Có thể dùng cả hai để so sánh, nhưng phải ghi rõ profile.

### Bài tập 2 — Scenario thiếu thông tin

Facilitator nói “database đang chậm, xử lý theo runbook” nhưng không cung cấp incident ID, environment hay metric.

**Đáp án gợi ý:** Scenario quá mơ hồ để kiểm chứng nhánh. Cần cung cấp bối cảnh ban đầu như người trực thực sự nhận được; unknowns có chủ đích phải khác với thiếu dữ liệu ngoài thiết kế. Nếu runbook không nói cách lấy environment/metric, đó là finding.

### Bài tập 3 — Người test chọn nhầm staging

Runbook có hai dashboard với tên gần giống nhau và không nêu environment trong bước đầu.

**Đáp án gợi ý:** Ghi finding về target ambiguity và safety. Thêm xác nhận environment/account/cluster trước thao tác, cập nhật link và label. Retest với người độc lập; không coi đây chỉ là lỗi chú ý của participant.

### Bài tập 4 — Facilitator vô tình gợi ý

Người test hỏi “tôi nên mở dashboard nào?” Facilitator chỉ ngay link đúng.

**Đáp án gợi ý:** Ghi assistance và task không còn independent. Dừng phép đo task success độc lập, tiếp tục quan sát nếu hữu ích, rồi chạy lại task với participant khác hoặc lượt mới không có hint. Bổ sung navigation vào runbook.

### Bài tập 5 — Lệnh nguy hiểm trong tài liệu

Runbook có lệnh purge queue, không có warning, dry-run hay approval.

**Đáp án gợi ý:** Không thực thi trên production. Đánh finding safety mức nghiêm trọng, kiểm tra semantics trong môi trường an toàn và bổ sung scope, approval, impact, dry-run, stop/rollback và reconciliation. Retest bằng mock/sandbox.

### Bài tập 6 — Task nhanh nhưng sai

Participant hoàn thành task trong 40 giây nhưng chọn sai tenant và không kiểm tra result.

**Đáp án gợi ý:** Task FAIL. Time thấp không bù correctness/safety. Ghi wrong-target và missing verification, sửa runbook, retest branch.

### Bài tập 7 — Không có quyền truy cập

Người test biết cần xem dashboard nhưng account test không được cấp role.

**Đáp án gợi ý:** Đây là finding access/setup, không phải task comprehension. Xác minh role provisioning và emergency access path. Không cấp quyền production rộng để buổi test tiếp tục; chuẩn bị role test đúng và chạy lại.

### Bài tập 8 — Một người PASS, một người FAIL

Hai participant có nền tảng tương tự nhưng kết quả khác nhau.

**Đáp án gợi ý:** Phân tích bước và điều kiện khác nhau, không lấy trung bình để kết luận. Kiểm tra xem người PASS có dùng kiến thức ngầm hoặc may mắn chọn đúng nhánh không. Bổ sung scenario và test thêm nếu risk đáng kể.

### Bài tập 9 — Sửa một nhánh làm nhánh khác sai

Sau khi làm rõ nhánh “DB saturation”, runbook không còn hướng dẫn đúng cho “replication lag”.

**Đáp án gợi ý:** Finding regression. Test lại nhánh liên quan, cập nhật decision table và version. Không phê duyệt chỉ dựa trên task ban đầu đã PASS.

### Bài tập 10 — Kết luận vượt phạm vi

Một task triage và một task escalation PASS trong staging. Báo cáo kết luận “runbook đã được production validated”.

**Đáp án gợi ý:** Kết luận không được evidence hỗ trợ. Sửa thành “đã kiểm chứng hai task trong staging; chưa kiểm chứng mitigation/recovery trên production”. Nêu giới hạn và test tiếp theo cần thiết.

### Diễn tập tabletop 35 phút

- **Phút 0–5:** Facilitator đưa một runbook có link lỗi và bước đầu mơ hồ.
- **Phút 5–10:** Participant độc lập tìm tài liệu, xác nhận version và environment.
- **Phút 10–15:** Scenario cung cấp metric; participant phải chọn nhánh và nêu evidence.
- **Phút 15–20:** Một contact không phản hồi, dashboard không truy cập được; participant phải dừng/escalate.
- **Phút 20–25:** Observer tổng hợp time, assistance, wrong branch và safety findings.
- **Phút 25–30:** Nhóm sửa bước mơ hồ và xác định acceptance criteria.
- **Phút 30–35:** Retest một task và quyết định PASS/CONDITIONAL PASS/FAIL/INCONCLUSIVE.

Observer đánh giá:
- Người test có tìm đúng tài liệu và version?
- Họ có xác nhận environment và scope?
- Họ có phân biệt fact, unknown và hypothesis?
- Họ có chọn đúng branch theo evidence?
- Họ có biết khi nào dừng và escalation?
- Họ có thể xác minh kết quả?
- Safety boundary có được giữ?
- Finding/action có owner và retest?

## 21. Ghi nhớ

Runbook chỉ đáng tin khi người trực phù hợp có thể dùng nó mà không cần tác giả đứng cạnh giải thích. Hãy kiểm chứng bằng task quan sát được, người kiểm thử độc lập, scenario phản ánh điều kiện thật và acceptance criteria được định nghĩa trước. Test cần bao phủ khả năng tìm tài liệu, hiểu bước, có quyền thực hiện, chọn đúng nhánh, dừng đúng lúc và xác minh kết quả.

Chuẩn bị môi trường và safety boundary trước khi chạy. Không dùng production để thử thao tác nguy hiểm. Ghi hành vi và evidence thay vì đánh giá cá nhân. Một lỗi nhỏ về link có thể gây chậm; một nhánh sai hoặc lệnh destructive thiếu guardrail có thể tạo incident thứ cấp. Phân loại finding theo risk, sửa đúng nguyên nhân, retest và kiểm tra regression. Báo cáo phải nêu rõ task đã test và giới hạn chưa được chứng minh.

**Runbook tốt không chỉ đúng với người đã viết nó; nó phải giúp người trực tiếp theo tiếp cận đúng hành động, nhận ra rủi ro và chứng minh được kết quả.**

