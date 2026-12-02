# Xác nhận người chịu trách nhiệm cho từng công việc tiếp theo

Khi một sự cố đã được giảm thiểu và dịch vụ quan trọng hoạt động ổn định, đội ứng trực thường còn một danh sách dài: khôi phục job nền, đối soát giao dịch, gỡ feature flag, xử lý ticket khách hàng, triển khai bản sửa triệt để, bổ sung cảnh báo, viết postmortem và diễn tập phương án ứng cứu. Nếu danh sách ấy chỉ được ghi trong một kênh chat với những câu như **“đội backend sẽ xử lý”**, **“SRE theo dõi thêm”** hoặc **“sẽ mở ticket sau”**, rất dễ xảy ra tình trạng công việc không có người nhận, hai nhóm cùng tưởng nhóm kia phụ trách, hoặc một biện pháp tạm tồn tại nhiều tháng không ai dám gỡ.

**Xác nhận người chịu trách nhiệm cho từng công việc tiếp theo** là bước chuyển từ điều phối sự cố theo thời gian thực sang **quản lý trách nhiệm có thể truy vết**. Mỗi việc còn lại phải có kết quả cần đạt, một đầu mối chịu trách nhiệm cuối cùng, các bên phối hợp, thời hạn hoặc mốc đánh giá, bằng chứng nghiệm thu, điều kiện cảnh báo và nơi theo dõi bền vững. Quan trọng hơn, **người nhận phải biết và chấp nhận trách nhiệm**; chỉ nhập tên họ vào một biểu mẫu chưa hoàn tất việc bàn giao.

Trong chương **Đóng sự cố** của module `DEVOPS_INCIDENT_MANAGEMENT`, năng lực này nối chuỗi phát hiện, phân cấp mức ảnh hưởng, tổ chức *Incident Command*, điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp với postmortem không đổ lỗi, cải tiến runbook và diễn tập. Đóng Incident Command không có nghĩa mọi việc đều xong; nó có nghĩa **không còn nhiệm vụ cấp bách nào bị bỏ rơi và các việc sau sự cố đã có hệ thống chịu trách nhiệm tiếp tục thực hiện**.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt người chịu trách nhiệm cuối cùng (*accountable owner/DRI*), người thực thi (*assignee/implementer*), người phê duyệt, người cần tham vấn và người dự phòng.
2. Chuyển các kết luận của incident log, mitigation inventory, residual-risk register và postmortem thành những công việc tiếp theo có phạm vi rõ.
3. Viết một *follow-up item* có owner xác nhận, ưu tiên theo rủi ro, hạn, phụ thuộc, tiêu chí hoàn tất và bằng chứng kiểm chứng.
4. Xử lý việc liên nhóm, phụ thuộc nhà cung cấp, đổi ca, nghỉ phép, chuyển đội và người được giao không thể nhận việc.
5. Đặt cơ chế giám sát và escalations cho hậu quả còn tồn, đặc biệt với dữ liệu, bảo mật, backlog và workaround chưa gỡ.
6. Quyết định những việc nào có thể chuyển sang quy trình thường trực và những việc nào **chưa đủ an toàn để đóng sự cố**.

## 1. Vì sao “đã tạo ticket” chưa có nghĩa “đã có owner”?

Một ticket có thể tồn tại nhưng vẫn thất bại về trách nhiệm khi:

- Chỉ gán cho **một team chung** mà không có người hoặc vai trò trực chịu trách nhiệm thực tế.
- Người được gán chưa nhận thông tin, không có quyền truy cập, không có năng lực hoặc không có thời gian hoàn thành.
- Ticket ghi “Fix retry” nhưng không nêu **kịch bản lỗi, phạm vi, tiêu chí nghiệm thu**.
- Công việc đang bị chặn bởi vendor hoặc nhóm khác mà không có người chủ động theo dõi và thúc đẩy.
- Không có **due date/review date**, trong khi queue sắp hết retention hoặc một flag đã OFF quá lâu.
- Không có cảnh báo cho rủi ro còn diễn tiến sau khi Incident Command giải tán.
- Ticket ở trạng thái `Done` vì đã merge code, nhưng chưa kiểm chứng production hoặc dữ liệu đã được đối soát.

**Owner** không chỉ là tên trên công cụ. Owner phải chịu trách nhiệm **giữ tiến độ, gỡ trở ngại, huy động người liên quan, đưa vấn đề lên cấp phù hợp khi cần và cung cấp bằng chứng kết quả cuối**. Họ không nhất thiết tự viết mọi dòng code hay thực hiện mọi thao tác vận hành.

### Một ví dụ ngắn

| Cách ghi mơ hồ | Cách ghi có thể hành động |
|---|---|
| “Backend xử lý vấn đề retry.” | “**Owner:** người phụ trách Checkout được xác nhận tại bàn giao. **Kết quả:** giới hạn retry và deadline phù hợp với API Inventory, không tăng attempts/original khi downstream quá tải. **Nghiệm thu:** test lỗi phụ thuộc, canary production và SLI/data guardrails đạt. **Hạn:** theo change ticket, có người theo dõi khi bị chặn.” |
| “Theo dõi hàng đợi báo cáo.” | “**Owner:** Reporting on-call nhận việc. **Kết quả:** xử lý hết hoặc bàn giao an toàn các job đã nhận trước hạn. **Bằng chứng:** accepted–completed–failed reconciliation, oldest age, DLQ và backlog drain. **Cảnh báo:** escalations khi nguy cơ vượt retention/deadline.” |
| “Tắt tạm gợi ý, bật lại sau.” | “**Owner:** Product API owner. **MIT:** flag gợi ý OFF trong phạm vi đã ghi. **Điều kiện gỡ:** dependency khỏe, canary ON có guardrails, không tăng checkout latency/retry. **Mốc review:** đã định và được người nhận chấp thuận.” |

Không có “hạn chuẩn” cho mọi follow-up. Thời hạn phải xuất phát từ **mức độ rủi ro, nghĩa vụ nghiệp vụ, độ phức tạp và thẩm quyền ưu tiên công việc**.

## 2. Phân biệt vai trò: ai chịu trách nhiệm, ai làm, ai duyệt?

### 2.1. Bốn vai trò hay bị nhập làm một

| Vai trò | Trách nhiệm chính | Ví dụ trong công việc sửa retry |
|---|---|---|
| **Accountable Owner / DRI** (*Directly Responsible Individual*) | Một đầu mối chịu trách nhiệm đảm bảo đầu ra được hoàn tất hoặc escalated, kể cả khi giao nhiều người làm | Checkout Technical Owner theo sát đến lúc fix được xác minh |
| **Assignee / Implementer** | Thực hiện một phần việc cụ thể, tạo artifact/đo/triển khai | Backend engineer sửa code, SRE chạy canary |
| **Approver / Risk Authority** | Có quyền chấp thuận thay đổi, rủi ro hoặc điều kiện nghiệm thu theo policy | Change approver, Data/Security owner, Product owner |
| **Consulted / Informed** | Cung cấp đầu vào chuyên môn hoặc cần được cập nhật | Inventory owner được tham vấn, Support nhận hướng dẫn |

Trong thực tế, một người có thể giữ nhiều vai trò. Điều quan trọng là **không tự động biến người làm thành người được phép chấp thuận rủi ro**. Ví dụ SRE có thể gỡ feature flag theo runbook, nhưng việc chấp nhận một chức năng vẫn suy giảm vượt cam kết có thể cần Product/Business owner.

### 2.2. Một công việc, một đầu mối accountable

Nguyên tắc hữu ích: mỗi *deliverable* nên có **một DRI rõ** để tránh “trách nhiệm tập thể không ai nắm”. Có thể có nhiều assignees, reviewers và nhóm tham gia. Nếu công việc quá rộng đến mức hai team cùng phải hoàn thành hai kết quả độc lập, hãy **tách thành hai item** có DRI riêng và liên kết bằng dependencies.

Ví dụ việc “khôi phục thanh toán” quá rộng:

1. **PAY-01:** Payment owner đối soát giao dịch chưa rõ với nhà cung cấp.
2. **PAY-02:** Checkout owner sửa cơ chế idempotency/retry và kiểm thử.
3. **PAY-03:** Support owner xác nhận xử lý các trường hợp khách hàng cần hỗ trợ.

Một **integration owner** (chẳng hạn IC chỉ định trong giai đoạn bàn giao, sau đó là một người vận hành thường trực) có thể theo dõi **điều kiện tổng thể** giữa ba việc. Tuy nhiên, mỗi việc phải có người accountable cho đầu ra tương ứng; không tạo thêm vai trò điều phối để che các item không có owner.

### 2.3. RACI chỉ là công cụ hỗ trợ

RACI là một cách mô tả: **R – Responsible** (thực hiện), **A – Accountable** (chịu trách nhiệm cuối), **C – Consulted** (tham vấn), **I – Informed** (được thông báo). Một ví dụ:

| Hoạt động | IC | Service Owner | Data Owner | Communications | SRE/On-call |
|---|---|---|---|---|---|
| Chốt follow-up register trước closure | A | R | C | C | R |
| Triển khai fix ứng dụng | I | A/R | C khi liên quan dữ liệu | I | R khi triển khai |
| Đối soát giao dịch chưa rõ | I | C | A/R | I | C |
| Gỡ giới hạn worker an toàn | I | A | C | I | R |
| Phê duyệt residual risk vượt giới hạn thường trực | Theo policy | R/C | A hoặc C tùy loại rủi ro | I | C |
| Phát hành thông báo cuối | A về trạng thái incident | C | C | R theo quy trình | I |

Bảng chỉ minh họa, **không áp đặt cơ cấu quyền hạn** của mọi tổ chức. IC có thể chốt điều phối nhưng không có quyền chấp nhận rủi ro tài chính, an ninh hoặc pháp lý thay owner chuyên môn. Nếu cùng một ô “A” cho nhiều nhóm mà không có quyết định cụ thể, phải xác định lại phạm vi hoặc người accountable.

## 3. Phân loại công việc tiếp theo để không bỏ sót

Sau giảm thiểu, hãy kiểm kê từ **incident timeline, action log, dashboard, change record, sổ workaround, danh sách rủi ro và những cuộc trao đổi với khách hàng**. Không chỉ hỏi “cần sửa bug nào?”.

| Nhóm công việc | Kết quả cần đạt | Ví dụ | Khi nào đặc biệt khẩn cấp? |
|---|---|---|---|
| **Hậu quả người dùng/dữ liệu** | Đối soát, phục hồi hoặc xử lý đúng quyền lợi/nghĩa vụ | Thanh toán pending, đơn trùng, report thiếu | Có thiệt hại đang diễn ra, tác dụng khó đảo ngược |
| **Backlog và công việc chưa hoàn tất** | Job/event đã nhận được xử lý đúng hoặc chuyển giao an toàn | Resume report, xử lý DLQ, backfill | Sắp vượt TTL, retention, RPO/RTO hoặc SLA |
| **Gỡ biện pháp tạm** | Khôi phục luồng bình thường có kiểm chứng | Bật flag, nới rate limit, failback vùng | Workaround làm suy giảm vượt mức cho phép |
| **Sửa lỗi triệt để** | Cơ chế gây lỗi được loại bỏ/kiểm soát, có bằng chứng production | Retry budget, query/index, sửa memory leak | Có nguy cơ tái phát ngay khi workaround gỡ |
| **Khả năng quan sát** | Lỗi tương tự được phát hiện sớm và đúng phạm vi | Alert business completion, queue oldest age | Đang không thấy một guardrail an toàn quan trọng |
| **Kiến trúc và capacity** | Giảm khả năng lỗi lan rộng hoặc nghẽn chung | Tách pool, bulkhead, isolation, quota | Dư sức tải thấp, mất khả năng DR |
| **Vận hành và runbook** | Thao tác kiểm chứng được, có đường rollback và owner | Sửa quy trình failover, bổ sung bước validation | Cần thao tác lặp trong khi nguy cơ còn hiện hữu |
| **Thông báo và hỗ trợ** | Người dùng/bên liên quan nhận thông tin đúng, case được xử lý | Status page, danh sách hỗ trợ, hướng dẫn tra cứu | Người dùng có thể retry gây giao dịch trùng |
| **Postmortem và học tập** | Điều tra không đổ lỗi, xác định điều kiện tái diễn và biện pháp phòng ngừa | Review SEV, timeline, action items | Khi policy yêu cầu review trong hạn |
| **Diễn tập/xác nhận năng lực** | Kiểm tra hướng dẫn và năng lực phục hồi trong kịch bản lỗi | Chaos/failure injection có giới hạn | Khi mitigation/failover chưa từng được kiểm thử |

**Thứ tự ưu tiên không phụ thuộc tên nhóm.** Một việc “chỉnh alert” có thể cấp thiết hơn sửa một bug giao diện nếu hiện tại không có cảnh báo cho sai lệch thanh toán. Một postmortem cần deadline theo policy nhưng không nên chiếm nguồn lực trước việc đang ngăn dữ liệu mất thêm.

## 4. Viết công việc theo kết quả, không theo hoạt động

Một item tốt không dừng ở động từ “kiểm tra”, “tối ưu”, “theo dõi”. Nó xác định **đầu ra có thể nghiệm thu**.

### 4.1. Cấu trúc chuẩn của một follow-up item

| Trường | Câu hỏi cần trả lời |
|---|---|
| **ID / incident link** | Việc này phát sinh từ sự cố nào, liên hệ FIX/MIT/RISK nào? |
| **Vấn đề và lý do** | Điều gì chưa an toàn/đầy đủ? Bằng chứng liên quan là gì? |
| **Outcome/deliverable** | Kết quả cụ thể nào phải có, không chỉ hoạt động? |
| **Scope** | Dịch vụ, region, endpoint, dataset, tenant hoặc thời kỳ nào? |
| **Accountable Owner** | Một người/role được xác định, có quyền và đã nhận việc? |
| **Implementers & reviewers** | Ai làm và ai kiểm chứng chuyên môn? |
| **Priority/risk** | Hậu quả khi chậm, giới hạn an toàn, mức ảnh hưởng? |
| **Due/review** | Hạn hoàn tất, mốc đánh giá tiến độ hoặc điều kiện phụ thuộc? |
| **Dependencies** | Việc nào phải xong trước, ai theo dõi nếu bị chặn? |
| **Acceptance criteria** | Điều gì chứng minh hoàn tất và dữ liệu vẫn đúng? |
| **Evidence** | Link test, canary, SLI, audit, reconciliation, báo cáo? |
| **Escalation** | Khi nào tăng mức ưu tiên, gọi on-call hoặc mở lại incident? |
| **Current status / as-of** | Trạng thái hiện tại được xác nhận lúc nào? |

Không phải tất cả item đều cần một biểu mẫu dài trong SEV nhỏ. Tuy vậy, **owner, outcome, hạn/review, nghiệm thu và cơ chế escalation** là những phần tối thiểu đối với việc còn rủi ro.

### 4.2. Ví dụ trước–sau

**Cách ghi chưa đủ:** “Fix Inventory retry, Backend team, ưu tiên cao.”

**Cách ghi sử dụng được:**

> **ID:** ACT-INV-12. **Lý do:** Checkout v2 đã tạo retry amplification khi Inventory trả lỗi tạm, góp phần tăng áp lực database. **Outcome:** triển khai chính sách retry có ngân sách, deadline và idempotency phù hợp cho lời gọi liên quan. **DRI:** Checkout Technical Owner đã xác nhận. **Reviewer:** Inventory Owner/SRE. **Nghiệm thu:** bài thử lỗi hạ nguồn cho thấy attempts/original trong ngân sách, checkout valid completion không suy giảm ở canary production và không có giao dịch trùng theo phạm vi đối soát; rollback/stop condition rõ. **Phụ thuộc:** có môi trường failure injection và dashboard retry. **Mốc:** gắn với change ticket, review hằng ngày khi rủi ro tái phát còn cao.

Ở đây, “retry có ngân sách” là mục tiêu kỹ thuật; **khả năng hoàn tất checkout hợp lệ và tính đúng đắn** mới là tiêu chí người dùng. Không mặc định một số retry hoặc thời hạn cụ thể phù hợp với mọi dịch vụ.

### 4.3. Chia nhỏ công việc lớn

“Cải thiện độ tin cậy hệ thống thanh toán” quá rộng để có ngày hoàn tất rõ. Có thể chia:

- Thiết kế và kiểm tra idempotency key cho giao dịch viết.
- Bổ sung reconciliation dashboard cho trạng thái chưa rõ.
- Thử nghiệm lỗi timeout sau commit nhưng trước response.
- Kiểm tra cơ chế webhook delivery và redelivery.
- Cập nhật runbook xử lý pending/duplicate cùng hỗ trợ khách hàng.

Các phần này có thể có owner khác nhau, nhưng cần **một kết quả tổng hợp được theo dõi**, không để năm ticket rời rạc khiến rủi ro chính không ai chốt.

## 5. Xác nhận owner là một cuộc bàn giao hai chiều

Việc gán tên bằng API không chứng minh người nhận biết mình đang chịu trách nhiệm. Một bàn giao đúng có thể dùng quy trình:

1. **Người giao** trình bày vấn đề, phạm vi, ảnh hưởng, liên kết incident và các rủi ro còn tồn.
2. **Người nhận** xác nhận mình là DRI, có khả năng truy cập artifact/dashboard và biết tiêu chí nghiệm thu.
3. Hai bên thống nhất **mốc review và mức ưu tiên**, các phụ thuộc, quyền ra quyết định và nơi cập nhật.
4. **Người nhận** xác nhận kênh escalation nếu blocked, vắng mặt, deadline sắp vi phạm hoặc vấn đề tái diễn.
5. **Người giao/IC** kiểm tra tên owner, trạng thái xác nhận và evidence handoff đã được ghi trong hệ thống bền vững.

### Ma trận xác nhận việc bàn giao

| Mức xác nhận | Dấu hiệu | Có thể coi đã chuyển ownership? |
|---|---|---|
| **Proposed** | Người giao gợi ý tên một owner | **Chưa** |
| **Assigned, not acknowledged** | Ticket có tên nhưng người nhận chưa phản hồi | **Chưa chắc; cần xác nhận hoặc escalations** |
| **Accepted** | Người nhận đồng ý và hiểu kết quả, hạn, rủi ro | Có thể, nếu quyền/năng lực thực tế phù hợp |
| **Accepted with dependencies** | Người nhận đồng ý nhưng cần quyền truy cập/vendor/nhóm khác | Có thể, nếu blocker có owner và kế hoạch |
| **Rejected / unable to accept** | Người nhận nói không đúng phạm vi hoặc không có capacity | Phải tìm chủ sở hữu mới; **không** coi việc đã bàn giao |
| **Reassigned and accepted** | Owner cũ giao bằng chứng, owner mới tiếp nhận rõ | Đã chuyển khi có xác nhận và audit trail |

**Không ép người nhận “đồng ý” với deadline phi thực tế.** Mục tiêu là làm rõ trách nhiệm và nhu cầu nguồn lực. Nếu rủi ro đòi hỏi hành động sớm hơn năng lực nhóm hiện có, IC hoặc người quản lý phù hợp cần **escalate để ưu tiên lại nguồn lực**, không chỉ thay ngày trong ticket cho đẹp.

### Mẫu xác nhận nhanh qua incident channel

> “ACT-17 — Reporting backlog drain. Tôi nhận vai trò DRI cho kết quả accepted jobs được xử lý/đối soát đúng trong hạn; sẽ cập nhật trong ticket liên kết. Báo cáo queue oldest age/DLQ được theo dõi bởi Reporting on-call. Nếu tốc độ drain không đáp ứng hạn nghiệp vụ hoặc DB saturation tăng, tôi sẽ escalate theo runbook. Việc mở lại concurrency phải được kiểm chứng cùng DB owner.”

Không bắt buộc dùng đúng lời văn này. Điều cần có là **tín hiệu nhận trách nhiệm có thể truy lại**, không chỉ biểu tượng reaction hoặc một nhãn team.

## 6. Nếu owner là một nhóm hoặc nhà cung cấp bên ngoài?

### 6.1. Team owner không đủ cho nhiệm vụ cấp bách

Trong hệ thống công việc, team có thể là *nhóm bảo trì lâu dài*, nhưng một item rủi ro cần DRI cụ thể hoặc **vai trò trực có cơ chế phân công đến người hiện tại**. Ghi “@platform” khi queue sắp hết TTL không bảo đảm ai sẽ đọc thông báo trước hạn.

Giải pháp:

- DRI là **người giữ vai trò on-call hiện tại** nếu trách nhiệm ngắn hạn, kèm lịch bàn giao và secondary escalation.
- DRI là **service owner được chỉ định** nếu công việc kéo dài nhiều sprint, có deputy và cơ chế thay thế khi vắng mặt.
- Nhóm được ghi thêm như **owning team**, nhưng không thay thế việc xác nhận đầu mối.

### 6.2. Phụ thuộc vendor vẫn phải có owner nội bộ

Nếu chờ cloud provider sửa quota hoặc Payment Gateway trả lời case, **vendor không phải toàn bộ ownership** của việc bảo vệ người dùng. Cần một người nội bộ chịu trách nhiệm:

1. Mở case và giữ ID, hạn phản hồi hoặc quy trình follow-up.
2. Theo dõi trạng thái dịch vụ và tác động người dùng trong khi chờ.
3. Có phương án giảm thiểu/đổi nhà cung cấp hoặc từ chối an toàn nếu cần.
4. Escalate khi case quá hạn, không chờ email tự tới.
5. Xác minh giải pháp của vendor **trong hệ thống của mình**, không coi “vendor resolved” tự động bằng “user recovered”.

### 6.3. Ownership khi giao nhiều đội

Ví dụ sửa replication lag cần DBA và Network team. **Outcome** là “khả năng đồng bộ đạt ngưỡng và writer/reader đúng”. Nếu hai nhóm có các deliverable riêng, tạo hai item với DRI riêng, dependencies và một đầu mối điều phối tổng. Đừng gán “DBA + Network” làm owner cuối mà không ai chịu trách nhiệm xác minh hệ thống phục hồi.

### 6.4. Đổi ca hoặc người nghỉ phép

Owner không thể biến mất khi đổi ca. Handoff cần ít nhất:

- Trạng thái đến mốc nào, phép thử và thay đổi đã thực hiện.
- Bằng chứng, link nguồn, những giả thuyết chưa xác minh.
- Các tác vụ đang in-flight và deadline/retention sắp tới.
- Tín hiệu gọi lại Incident Command và kênh escalation.
- Người nhận mới **xác nhận đã tiếp quản**, có timestamp và người giao.

Nếu DRI dài hạn nghỉ phép, phải chỉ định delegate theo chính sách và ghi cơ chế thay thế; **ticket vẫn gắn tên người nghỉ** không phải phương án kiểm soát rủi ro.

## 7. Ưu tiên theo rủi ro và thời hạn, không theo độ “dễ làm”

Một follow-up quan trọng là việc ngăn tác hại tái phát hoặc khôi phục một nghĩa vụ còn mở, không nhất thiết là việc có thể hoàn thành nhanh.

### Bảng xếp ưu tiên theo điều kiện

| Điều kiện | Cách xử lý khuyến nghị | Ví dụ |
|---|---|---|
| **Có dấu hiệu hại đang tiếp diễn** | Không chuyển sang backlog thường; duy trì ứng cứu/containment và escalations | Thu tiền trùng, truy cập trái quyền, mất job đã nhận |
| **Có nguy cơ vi phạm hạn cứng** | Owner xác nhận ngay, alert/trigger và kế hoạch trước thời hạn | Queue gần TTL, chứng chỉ sắp hết hạn, RPO giảm |
| **Có thể tái phát khi workaround được gỡ** | Fix có ưu tiên rõ và liên kết điều kiện gỡ mitigation | Retry bug chưa sửa, flag đang OFF |
| **Thiếu khả năng phát hiện một bất biến cốt lõi** | Bổ sung telemetry/đối soát sớm, giữ biện pháp bảo vệ khi chưa đủ | Không biết giao dịch đã commit hay chưa |
| **Phòng ngừa dài hạn không còn tác động đang diễn ra** | Quản lý qua backlog/sprint với owner, hạn và tiêu chí nghiệm thu | Nâng cấp kiến trúc isolation, diễn tập DR |
| **Tác vụ học tập/viết tài liệu theo policy** | Lên lịch và người chịu trách nhiệm; không bị bỏ quên vì “hết SEV” | Postmortem, runbook, tabletop exercise |

Không gán một bảng màu Severity vào mọi việc như thể đó là quy định. Ngưỡng và thẩm quyền chọn ưu tiên phải theo SLO, hợp đồng khách hàng, nghĩa vụ pháp lý, mức độ ảnh hưởng và quy trình của tổ chức.

### 7.1. Due date khác review date

- **Due date:** hạn phải có kết quả cuối, nếu đạt theo kế hoạch.
- **Review date:** mốc cần đánh giá lại tiến độ, rủi ro hoặc giả định; có thể sớm hơn hạn hoàn thành.
- **Trigger-based deadline:** sự kiện khiến cần đánh giá hoặc hành động ngay, như queue oldest age chạm ngưỡng, vendor deadline hoặc failure tái xuất hiện.
- **Acceptance expiration:** thời điểm quyết định chấp nhận rủi ro hết hiệu lực, phải xin lại hoặc giảm rủi ro.

Với công việc chưa ước lượng được, có thể đặt **mốc làm rõ kế hoạch** và người chịu trách nhiệm, không bỏ trống mãi. Nếu deadline được đề xuất nhưng owner không chấp nhận, phải điều phối lại nguồn lực hoặc giảm phạm vi, không báo “confirmed owner” như thể đã đồng thuận đầy đủ.

### 7.2. Tính toán minh họa cho backlog

Giả sử queue còn 120.000 công việc; producer tạo 250 job/giây và consumer có công suất an toàn 450 job/giây. Nếu tốc độ ổn định và \(\mu>\lambda\):

\[
T_{\mathrm{drain}}\approx\frac{B}{\mu-\lambda}
=\frac{120.000}{450-250}
=600\text{ giây}.
\]

Đây là **ước lượng tuyến tính**, chưa tính job nặng, retries, DLQ, quotas và tải biến động. DRI của backlog cần xác minh **oldest message age, retention/TTL, số job completed thật và khả năng duy trì công suất an toàn**. Đừng đặt hạn “10 phút” chỉ từ phép chia này nếu loại job và hệ thống chưa được kiểm thử.

## 8. Tiêu chí nghiệm thu và người xác minh độc lập khi cần

Không nên đóng công việc chỉ vì assignee nói “đã làm”, CI xanh hoặc một deployment đã chạy. Định nghĩa **Definition of Done (DoD)** theo ảnh hưởng nghiệp vụ.

| Công việc | Đầu ra và tiêu chí nghiệm thu | Nguồn bằng chứng |
|---|---|---|
| **Sửa retry storm** | Attempts/original có giới hạn khi phụ thuộc lỗi, deadline/latency phù hợp, không gây thao tác trùng | Failure injection, trace, canary production, reconciliation |
| **Gỡ feature flag OFF** | Phụ thuộc khỏe, luồng chính không suy giảm, tính năng hoạt động đúng ở cohort/region cần thiết | Rollout audit, SLI người dùng, trace và data checks |
| **Khôi phục report queue** | Job đã nhận được hoàn tất hoặc phân loại có phương án, backlog age/TTL an toàn, không mất/trùng | Accepted–completed ledger, DLQ, oldest age và customer status |
| **Sửa lỗi dữ liệu** | Phạm vi record sai đã đối soát, correction/compensation đúng, không phá ghi hợp lệ | Ledger và truy vấn đối soát có phân quyền, audit |
| **Bổ sung alert** | Có SLI/cảnh báo với noise budget phù hợp, thử kích hoạt và đường đến on-call đúng | Alert rule, test notification, runbook link |
| **Nâng capacity/isolations** | Hệ thống giữ luồng chính dưới kịch bản tải/lỗi đã định, không khuếch đại DB/quota | Load test có kịch bản lỗi, business SLI và saturation |
| **Cập nhật runbook** | Các bước có owner, precondition, rollback, validation và đã được diễn tập/đọc thử phù hợp | Review, exercise outcome, action items |
| **Postmortem** | Có timeline/evidence, phân tích hệ thống không đổ lỗi, action items có DRI/hạn/nghiệm thu | Hồ sơ review và tracker liên kết |

### Người viết code có thể không phải người nghiệm thu

Đối với giao dịch tài chính, dữ liệu, bảo mật, DR hoặc quyền lợi khách hàng, cần **domain owner** xác minh nội dung thuộc trách nhiệm họ. DRI vẫn có trách nhiệm đưa item đến trạng thái nghiệm thu, nhưng không tự cấp quyền chấp thuận vượt policy.

### Việc “theo dõi thêm” phải có điểm kết thúc

Một item “Watch checkout SLI” nên nói rõ:

- SLI nào và nhóm traffic nào được theo dõi.
- Cửa sổ cần đủ những chu kỳ lỗi/tải nào.
- Điều kiện cảnh báo phải escalate, ai nhận và làm gì.
- Khi nào item có thể đóng hoặc chuyển sang monitoring thường trực.

Nếu không có tiêu chí, “theo dõi thêm” có thể trở thành công việc vô hạn và khó bàn giao.

## 9. Quy trình xác nhận owner trong Incident Command

```mermaid
flowchart TD
    A["Core service đã được xác minh phục hồi"] --> B["IC kiểm kê hành động, residual risk, MIT và dữ liệu còn tồn"]
    B --> C["Chia thành các deliverable có outcome và DoD"]
    C --> D["Đề xuất một DRI/owner, implementers và approvers"]
    D --> E{"DRI xác nhận nhận việc và năng lực?"}
    E -->|Không| F["Escalate hoặc phân bổ lại / tách phạm vi"]
    F --> D
    E -->|Có| G["Chốt priority, hạn/review, dependencies và trigger"]
    G --> H["Ghi ticket bền vững, link evidence, MIT/RISK và incident"]
    H --> I{"Có hại đang diễn ra hoặc gate an toàn chưa đạt?"}
    I -->|Có| J["Giữ ứng cứu / containment; không biến thành backlog thường"]
    J --> B
    I -->|Không| K["Owner xác nhận handoff; IC review closure gates"]
    K --> L["Quyết định closure theo policy, cập nhật truyền thông"]
    L --> M["Theo dõi thường trực, nghiệm thu, gỡ MIT và đóng action"]
```

### Bước 1 — Thu tất cả nguồn công việc

Không bắt đầu bằng “ai đang rảnh?”, mà bằng **“còn điều gì chưa được xử lý hoặc chưa được chứng minh an toàn?”**. Nguồn gồm:

1. Incident log: những hành động bị hoãn, giả thuyết chưa kiểm chứng.
2. Timeline/impact scope: khách hàng, region, operation còn bị ảnh hưởng.
3. Mitigation inventory: config khác chuẩn, flag OFF, worker pause, traffic shift, rollback cần xem xét.
4. Risk register: điều kiện tái phát, rủi ro còn chưa được chấp thuận, cảnh báo thiếu.
5. Data reconciliation: giao dịch pending, duplicate/missing, job chưa hoàn tất.
6. Communication/support: khách hàng chưa nhận cập nhật, hướng dẫn cần chuẩn hóa.
7. Postmortem plan: giả định kiến trúc, bài kiểm thử, runbook và diễn tập.

### Bước 2 — Tách việc cần kết quả riêng

Một kết luận như “khả năng quan sát kém khiến detection chậm” có thể sinh nhiều công việc: thêm SLI ở edge, alert theo business completion, thử đường notify, sửa runbook triage. Nếu từng việc có **owner, kỳ hạn và nghiệm thu** khác nhau, nên tách rồi liên kết với cùng một finding.

### Bước 3 — Đề xuất owner theo quyền sở hữu thật

Người chịu trách nhiệm nên phù hợp với **dịch vụ, dữ liệu, quyền quyết định và nguồn lực**. Đừng gán fix database cho người chỉ có quyền đọc dashboards, hoặc giao xử lý khách hàng cho kỹ sư không có kênh liên hệ và authority. Nếu chưa xác định được owner phù hợp, **đánh dấu unowned/blocker và escalate**, không điền tên ngẫu nhiên để checklist thành xanh.

### Bước 4 — Lấy xác nhận hai chiều

Thông tin xác nhận gồm:

- “Tôi nhận vai trò accountable DRI cho item này.”
- “Tôi hiểu kết quả và điều kiện nghiệm thu, đã xem bằng chứng hiện tại.”
- “Tôi có/đã yêu cầu quyền và nguồn lực cần thiết.”
- “Tôi đồng ý với deadline/review hoặc đã nêu trở ngại cần giải quyết.”
- “Tôi biết ngưỡng escalation và người nhận trong trường hợp vắng mặt.”

Nếu chờ vendor hoặc một đội khác, DRI vẫn theo dõi và cập nhật, không chỉ đổi trạng thái `Blocked` rồi im lặng.

### Bước 5 — Kiểm tra item nguy hiểm trước closure

IC và các owner kiểm tra xem có **bất biến an toàn chưa đạt** hay không: thu tiền trùng đang tiếp diễn, job đã tiếp nhận đang mất, quyền truy cập trái phép, writer split-brain, data corruption chưa được chặn. Những tình huống như vậy cần containment và quyết định chuyên môn trước closure; **không được coi việc có owner là đủ để đóng**.

### Bước 6 — Phê duyệt bàn giao và công bố

IC hoặc người được ủy quyền xác nhận tất cả việc còn lại đã được phân loại, có owner, mốc, dấu hiệu rủi ro và cơ chế theo dõi; các residual risk cần chấp thuận đã có quyết định. Communications nêu trạng thái phục hồi và chức năng còn suy giảm; không công bố “fully restored” chỉ vì action list đã được tạo.

## 10. Vòng đời công việc và quy tắc cập nhật trạng thái

```mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> OwnerPending: Đề xuất DRI và scope
    OwnerPending --> Accepted: DRI xác nhận nhận việc
    OwnerPending --> Reassign: Không phù hợp / không có capacity
    Reassign --> OwnerPending
    Accepted --> Planned: Chốt kết quả, ưu tiên, hạn, DoD
    Planned --> InProgress: Bắt đầu xử lý
    InProgress --> Blocked: Phụ thuộc chưa được giải quyết
    Blocked --> InProgress: Có giải pháp hoặc escalations
    InProgress --> ReadyForReview: Có artifact và bằng chứng
    ReadyForReview --> VerifiedDone: Người có thẩm quyền xác minh DoD
    ReadyForReview --> InProgress: Chưa đạt DoD
    VerifiedDone --> Reopened: Phát hiện hồi quy / bằng chứng mới
    Reopened --> InProgress
```

Đây là mô hình minh họa; công cụ thật có thể dùng trạng thái khác. Các nguyên tắc cốt lõi:

- **Assigned ≠ accepted:** một người được gán tên chưa chứng minh họ nhận việc.
- **Implemented ≠ verified:** PR merged, deploy succeeded hoặc script exited 0 chưa đủ bằng chứng outcome.
- **Blocked ≠ ownerless:** vẫn có người chủ động theo dõi và escalations.
- **Done ≠ risk disappeared:** với một số rủi ro, có thể cần giám sát tiếp sau nghiệm thu.
- **Reopened không phải “lỗi cá nhân”:** bằng chứng muộn hoặc hồi quy có thể khiến item cần mở lại một cách minh bạch.

### Bảng trạng thái mẫu

| Status | Điều kiện vào | Người có trách nhiệm cập nhật | Điều kiện rời |
|---|---|---|---|
| Proposed | Xác định việc còn tồn | IC/scribe/technical lead | Có scope và người nhận đề xuất |
| Owner pending | Đã đề xuất DRI | Người giao/IC | Người nhận đồng ý hoặc escalate |
| Accepted | DRI nhận trách nhiệm | DRI | Hạn, nghiệm thu, dependencies được chốt |
| In progress | Đã có kế hoạch và nguồn lực | DRI/implementer | Có kết quả hoặc blocker |
| Blocked | Có phụ thuộc ngăn tiến độ | DRI | Escalation và workaround hoặc phụ thuộc được giải |
| Ready for verification | Có artifact/evidence | DRI | Reviewer xác minh DoD |
| Verified done | DoD đạt, có bằng chứng | Reviewer/authority phù hợp | Đóng item hoặc tiếp tục watch theo policy |

## 11. Tình huống xuyên suốt: checkout hồi phục, công việc tiếp theo phân tán

**Bối cảnh giả định:** Một release Checkout gây retry amplification khi Inventory chậm; nhóm rollback và giảm concurrency worker báo cáo. Sau mitigations, đặt hàng chính hoạt động lại, nhưng một số thanh toán cũ chưa rõ trạng thái, report backlog còn lớn, flag gợi ý OFF và bản sửa retry chưa rollout production.

Số liệu dưới đây chỉ **minh họa cách bàn giao**, không phải trạng thái hệ thống thực hoặc hạn áp dụng chung.

### 11.1. Tình hình tại buổi review closure

| Hạng mục | Trạng thái đã biết | Vấn đề còn lại |
|---|---|---|
| Checkout | Valid completion và latency đạt ngưỡng đã chốt trong cửa sổ hiện tại | Fix retry dài hạn chưa production |
| Payment | 24 logical operations pending ở snapshot đã ghi | Cần đối soát vendor và ledger, tránh retry trùng |
| Report queue | 36.000 jobs tồn; sự kiện nguồn bền vững theo kiểm tra hiện tại | Cần drain trước hạn và không làm quá tải DB |
| Recommendation | Feature flag OFF giúp cắt đường phụ không thiết yếu | Chưa có bằng chứng bật lại an toàn |
| Alerting | Có metric 5xx nhưng thiếu cảnh báo attempts/original | Có thể không phát hiện retry storm sớm |
| Runbook | Rollback đã hữu ích nhưng chưa mô tả kiểm tra tác dụng phụ | Cần bổ sung validation/stop condition |

### 11.2. Follow-up register minh họa

| ID | Outcome cần đạt | Accountable DRI | Phối hợp | Tiêu chí nghiệm thu | Rủi ro và ngưỡng |
|---|---|---|---|---|---|
| **PAY-01** | Đối soát 24 payment operations đang pending và xử lý ngoại lệ | Payment Domain Owner | Vendor liaison, Support | Ledger/vender result khớp; ngoại lệ có xử lý và audit | Nếu phát hiện duplicate charge hoặc trạng thái sai mới: containment/escalation |
| **REP-02** | Drain hoặc chuyển giao an toàn 36.000 report jobs trước deadline | Reporting Owner | DBA/SRE | Accepted–completed reconciled, oldest age & DLQ trong giới hạn | Cảnh báo khi queue age tiến gần TTL/SLA |
| **FIX-03** | Sửa retry budget và deadline của Checkout | Checkout Technical Owner | Inventory Owner, QA/SRE | Failure test, canary prod, business SLI và data guardrails đạt | Dừng rollout nếu attempts/saturation tăng |
| **MIT-04** | Gỡ flag gợi ý an toàn sau FIX phù hợp | Product API Owner | Checkout/SRE | Canary ON, recommender khỏe, không ảnh hưởng checkout | Nếu dependency chậm: giữ OFF, review theo mốc |
| **OBS-05** | Phát hiện retry storm bằng signal có thể hành động | Observability Owner | Checkout Owner | Alert được thử, route đến đúng on-call, runbook có link | Mất telemetry quan trọng phải escalated |
| **RUN-06** | Bổ sung rollback/runbook kiểm soát side effect | SRE Operations Owner | Data/Product | Runbook review và diễn tập trên môi trường an toàn | Chưa được thử không tự ghi “verified” |
| **PM-07** | Tổ chức postmortem không đổ lỗi và chốt action items | Postmortem Facilitator được chỉ định | Các owner liên quan | Timeline/evidence, findings, items có DRI/hạn/DoD | Theo hạn và policy review |

Tên role trong bảng là **ví dụ vị trí**, không thay thế xác nhận người nhận thực tại doanh nghiệp. Khi dùng công cụ thật, phải điền DRI cụ thể hoặc lịch on-call có người nhận tại thời điểm bàn giao, kèm link acknowledgement.

### 11.3. Phụ thuộc giữa các item

```mermaid
flowchart LR
    I["Checkout incident: core recovered"] --> P["PAY-01: reconcile pending payments"]
    I --> R["REP-02: drain report backlog"]
    I --> F["FIX-03: fix retry budget"]
    I --> O["OBS-05: alert retry amplification"]
    I --> U["RUN-06: update runbook"]
    I --> M["PM-07: blameless postmortem"]
    F --> G["MIT-04: safe enable recommendation"]
    O -. "Guardrail cho rollout" .-> F
    R -. "Phụ thuộc" .-> D["DB headroom / quota"]
    P -. "Tham vấn" .-> V["Vendor status & transaction ledger"]
```

**Thứ tự không phải “chạy hết mọi ticket rồi mới close”**. Trong ví dụ, PAY-01 phải được đánh giá xem còn **nguy cơ thanh toán sai đang diễn ra** không; nếu có, việc chỉ gán DRI chưa đủ để đóng. Nếu pending được cách ly an toàn và có quy trình chấp thuận residual, một tổ chức có thể đóng ứng cứu chủ động trong khi PAY-01 tiếp tục theo owner, nhưng thông điệp phải phản ánh ngoại lệ thật.

### 11.4. Bản bàn giao mẫu

> “Checkout hiện phục hồi trên revision an toàn. PAY-01 do Payment Domain Owner nhận đối soát; kết quả chưa rõ không được retry mù quáng. REP-02 do Reporting Owner nhận, có dashboard oldest queue age, DLQ và điều kiện giảm/khôi phục concurrency. FIX-03 do Checkout Technical Owner nhận, chưa deploy production; MIT-04 chỉ được gỡ sau kiểm chứng liên quan. OBS-05 và RUN-06 đã có owner và mốc review; PM-07 có facilitator. Mỗi item có ticket và acknowledgement, thẩm quyền chấp thuận residual risk được ghi riêng. Trạng thái closure do IC quyết định theo các gate bắt buộc.”

### 11.5. Điều gì xảy ra nếu Reporting Owner từ chối nhận?

Giả sử người được đề xuất không quản lý queue thực tế hoặc không có quyền chỉnh worker. Cách xử lý:

1. Để `Owner pending`, **không** tự đổi thành Accepted.
2. Xác định owner đúng của pipeline hoặc yêu cầu quản lý phân bổ nguồn lực.
3. Trong lúc chưa bàn giao, **IC/current on-call vẫn bảo đảm có người theo dõi queue age và deadline**; không được bỏ theo dõi chỉ vì tranh ownership.
4. Escalate nếu không tìm được DRI trước khi rủi ro vượt ngưỡng.
5. Chỉ khi người mới nhận và có quyền/handoff đầy đủ, mới chuyển item sang Accepted.

### 11.6. Điều gì xảy ra nếu đến hạn mà fix chưa xong?

DRI phải **báo sớm trước deadline**, đưa bằng chứng phần đã làm, trở ngại và rủi ro mới, đề xuất thay đổi kế hoạch hoặc biện pháp bảo vệ. Người có thẩm quyền quyết định ưu tiên lại, gia hạn có lý do hoặc giữ chế độ hạn chế; không âm thầm đẩy hạn rồi để feature flag OFF vĩnh viễn. Nếu triệu chứng tái phát hoặc guardrail dữ liệu thất bại, kích hoạt quy trình ứng cứu ngay, không đợi cuộc họp follow-up tiếp theo.

## 12. Case study: rủi ro dữ liệu không thể chỉ “gán ticket”

**Bối cảnh giả định:** Trong outage Payment Gateway, client timeout sau khi gửi yêu cầu thu tiền. Worker retry thiếu bảo vệ, tạo khả năng gửi lệnh trùng. Đội đã tắt retry, nhưng một số trạng thái không rõ và không có bằng chứng đầy đủ về giao dịch bên ngoài.

### Cách làm không an toàn

> “PAY-02: Dữ liệu thanh toán sẽ được team Payments rà soát; gán ticket, đóng incident.”

Câu này không trả lời: **đã ngăn nguy cơ thu tiền trùng chưa, ai kiểm tra vendor status, khách hàng cần làm gì, ai được quyền duyệt hoàn tiền, còn bao nhiêu trạng thái chưa rõ, khi nào phải escalated?**

### Cách chuyển giao có kiểm soát

| Trách nhiệm | Owner phù hợp | Bằng chứng/giới hạn |
|---|---|---|
| **Ngăn nguồn gây hại** | Payment on-call/IC trong giai đoạn active | Retry thực sự ngừng trên mọi tầng; không chỉ tắt một worker |
| **Đối soát kết quả** | Payment Domain DRI | Transaction ledger, idempotency keys, trạng thái vendor, callbacks |
| **Xử lý ngoại lệ/bù trừ** | Owner nghiệp vụ và data/finance theo policy | Approval và audit; không tự phát hành refund hàng loạt |
| **Truyền thông hỗ trợ** | Customer Support DRI | Hướng dẫn tra cứu trạng thái; không khuyến khích thanh toán lại |
| **Sửa nguyên nhân dài hạn** | Checkout/Payment Technical DRI | Kiểm thử timeout-after-commit, retry/idempotency, canary |
| **Chấp thuận phần rủi ro còn lại** | Người có thẩm quyền riêng | Mức phơi nhiễm, giới hạn, trigger và expiration |

Nếu không xác nhận được nguy cơ đang tiếp diễn đã bị chặn, **không lấy có DRI làm bằng chứng đủ để đóng**. Incident Command cần duy trì containment/escalation phù hợp trước khi giao sang công việc thường nhật.

## 13. Case study: failover region còn nợ DR và người chịu trách nhiệm

**Bối cảnh giả định:** Region B đã được promote thành writer khi A gặp lỗi. B phục vụ tốt, nhưng A chưa được đồng bộ để làm vùng dự phòng. Nếu không ghi rõ owner, một người có thể đảo route về A lúc đổi ca chỉ vì nhìn thấy A trở lại Healthy.

Follow-up nên tách:

- **DB-01 — Xác minh writer fencing và dữ liệu:** DRI là Data Platform Owner, reviewer theo policy, không cho A nhận ghi trước khi có bằng chứng.
- **DR-02 — Khôi phục DR readiness:** DRI là DR/Platform Owner, acceptance gồm replication, backup/log retention, RPO/RTO và diễn tập an toàn.
- **NET-03 — Kiểm tra traffic/failback:** DRI là Network/Traffic Owner, chỉ thực thi sau khi DB-01/DR-02 đạt điều kiện và có phê duyệt.
- **COMMS-04 — Cập nhật trạng thái rủi ro còn giảm dự phòng:** DRI là Communications/Product Owner theo policy.

Một item tổng hợp có thể ghi **khả năng dự phòng đang suy giảm**, ai được quyền chấp nhận tạm và điều kiện tăng mức ứng cứu. Không để câu “Region A up” thay thế xác minh writer ownership hoặc phục hồi dữ liệu.

## 14. Quản lý phụ thuộc và trạng thái Blocked

Trong thực tế, follow-up thường phụ thuộc các đội khác, lịch triển khai, quyền truy cập, vendor và môi trường thử nghiệm. **Blocked** phải là một trạng thái có hành động, không phải “đợi vô thời hạn”.

### Một Blocked item phải có

1. **Nguyên nhân bị chặn:** chờ quota, reviewer, schema migration, vendor case hay quyết định nghiệp vụ.
2. **Người sở hữu blocker:** tên/role và kênh liên hệ, khác với DRI của outcome.
3. **Hành động tháo gỡ:** ticket/approval/call cụ thể, không chỉ “follow up”.
4. **Mốc cần phản hồi:** hạn hoặc ngày review, có người kiểm tra.
5. **Rủi ro nếu chậm:** điều gì xảy ra với người dùng, dữ liệu, workaround hoặc deadline.
6. **Đường thay thế:** giữ mitigation, giảm phạm vi, tăng nguồn lực hoặc giải pháp khác.
7. **Escalation:** ai quyết định khi phụ thuộc không được xử lý.

### Ví dụ

> “FIX-09 đang Blocked vì vendor chưa cung cấp khả năng truy vấn idempotency state cho trường hợp response timeout. Payment DRI vẫn chịu trách nhiệm end-to-end. Vendor case X có người liên hệ nội bộ và mốc phản hồi; trong thời gian chờ, các operation unknown được giữ trong danh sách đối soát, retry mù quáng bị chặn. Nếu số operation pending vượt ngưỡng nghiệp vụ hoặc phát sinh duplicate charge, escalate ngay.”

Như vậy, trách nhiệm **không chuyển hoàn toàn sang vendor** chỉ vì một phần việc bên ngoài.

## 15. Mẫu runbook YAML: follow-up ownership handoff

Mẫu dưới đây là **tài liệu ghi trách nhiệm minh họa**, không phải cấu hình tự thực thi hoặc mẫu bắt buộc của bất kỳ nền tảng incident nào. Điền tên người thật, deadline, quyền quyết định và acceptance criteria theo quy trình nội bộ; các giá trị placeholders không được coi là đã xác nhận.

```yaml
incident:
  id: "INC-EXAMPLE-2404"
  service: "DEVOPS_INCIDENT_MANAGEMENT"
  chapter: "Đóng sự cố"
  subject: "Xác nhận người chịu trách nhiệm cho từng công việc tiếp theo"
  phase: "closure-handoff"
  as_of: "2026-11-20T10:30:00Z"
  record_version: 1
  incident_commander: "IC được chỉ định"
  core_service_state: "RECOVERED_WITH_EVIDENCE"
  closure_approval: "PENDING_UNTIL_REQUIRED_GATES_PASS"

ownership_policy:
  rule: "One accountable DRI per deliverable"
  acknowledgment_required: true
  owning_team_alone_is_not_acknowledgment: true
  domain_approval_required_for:
    - "Thanh toán / dữ liệu / phân quyền khi ảnh hưởng bất biến"
    - "Rủi ro vượt giới hạn cần người có quyền chấp thuận"
  oncall_handoff:
    - "Owner mới xác nhận tiếp nhận"
    - "Ghi thời gian, nguồn bằng chứng và trách nhiệm còn lại"

follow_ups:
  - id: "PAY-01"
    type: "DATA_RECONCILIATION"
    incident_finding: "Payment operations timeout có kết quả chưa rõ"
    desired_outcome: "Phân loại và đối soát mọi operation trong cohort đã xác định"
    scope: "Tập operation pending theo snapshot đã ghi"
    accountable_owner: "Payment Domain Owner cần xác nhận tên cụ thể"
    owner_acknowledged: false
    acknowledgment_evidence: "Chưa có; phải điền trước bàn giao"
    implementers: ["Payment engineer", "Vendor liaison"]
    consulted: ["Data/Finance owner", "Customer Support"]
    acceptance:
      - "Ledger và trạng thái vendor đối chiếu theo operation ID"
      - "Không có retry không được bảo vệ với giao dịch chưa rõ"
      - "Ngoại lệ được phân loại, có quyền phê duyệt các action bù"
    evidence: ["Link reconciliation có phân quyền"]
    priority_basis: "Rủi ro tác dụng phụ tài chính khó đảo"
    due_at: "Hạn do owner và authority thống nhất"
    review_at: "Mốc trước deadline đã cam kết"
    dependencies: ["Vendor status lookup"]
    safeguards: ["Idempotency", "Ngăn retry mù quáng"]
    escalation:
      trigger: "Phát hiện duplicate charge hoặc dữ liệu đang sai"
      route: "Payment on-call + IC theo policy"
    status: "OWNER_PENDING"

  - id: "REP-02"
    type: "BACKLOG_RECOVERY"
    incident_finding: "Report consumer bị giảm concurrency bảo vệ DB"
    desired_outcome: "Job đã tiếp nhận được hoàn tất đúng và đúng hạn"
    scope: "Report queue, DLQ và oldest message"
    accountable_owner: "Reporting Owner cần xác nhận tên cụ thể"
    owner_acknowledged: false
    implementers: ["Reporting On-call"]
    consulted: ["Database Owner", "SRE"]
    acceptance:
      - "Accepted/completed/failed đối soát"
      - "Oldest queue age và DLQ trong ngưỡng đã phê duyệt"
      - "Không gây quá tải database khi resume"
    evidence: ["Queue/dashboard link", "Job ledger link"]
    due_at: "Theo retention và deadline nghiệp vụ"
    review_at: "Mốc ngắn hơn deadline cứng"
    dependencies: ["DB headroom", "Safe concurrency plan"]
    escalation:
      trigger: "Nguy cơ vượt retention, SLA hoặc lỗi dữ liệu"
      route: "Reporting on-call + Data owner"
    related_mitigation: "MIT-report-concurrency"
    status: "OWNER_PENDING"

  - id: "FIX-03"
    type: "PERMANENT_FIX"
    incident_finding: "Retry amplification khi Inventory chậm"
    desired_outcome: "Fix retry policy đã kiểm chứng ở production"
    scope: "Checkout -> Inventory critical calls"
    accountable_owner: "Checkout Technical Owner cần xác nhận"
    owner_acknowledged: false
    implementers: ["Checkout engineers"]
    consulted: ["Inventory Owner", "SRE", "QA"]
    acceptance:
      - "Failure injection chứng minh attempts được giới hạn"
      - "Production canary đạt valid-completion SLI và dữ liệu đúng"
      - "Không tăng downstream saturation và có rollback plan"
    evidence: ["Commit/digest", "Test report", "Canary dashboard"]
    due_at: "Theo change plan sau khi owner xác nhận"
    review_at: "Theo trạng thái rủi ro tái phát"
    dependencies: ["Failure test environment", "Retry metrics"]
    linked_risks: ["RISK-retry-recurrence"]
    status: "OWNER_PENDING"

  - id: "PM-04"
    type: "BLAMELESS_POSTMORTEM"
    incident_finding: "Sự cố lộ điểm yếu retry/monitoring và handoff"
    desired_outcome: "Review không đổ lỗi và action plan có thể nghiệm thu"
    accountable_owner: "Postmortem Facilitator cần xác nhận"
    owner_acknowledged: false
    acceptance:
      - "Timeline và impact có nguồn, uncertainty rõ"
      - "Findings phân tích điều kiện hệ thống và quyết định"
      - "Action items có DRI, deadline và kiểm chứng"
    due_at: "Theo policy postmortem"
    review_at: "Lịch review được xác nhận"
    dependencies: ["Incident evidence", "Owner availability"]
    status: "OWNER_PENDING"

residual_risks:
  - id: "RISK-retry-recurrence"
    scenario: "Bật lại release/path trước khi fix retry được kiểm chứng"
    impact: "Checkout có thể tái nghẽn qua shared DB"
    controls: ["Rollback giữ v1", "Feature flag", "Alert attempts/original"]
    accountable_owner: "Service owner cần xác nhận"
    detection: "Checkout valid completions, retry ratio, DB pool"
    escalation: "Gọi on-call và kích hoạt lại ứng cứu khi vượt guardrail"
    acceptance:
      status: "PENDING"
      authorized_by: "Chỉ điền sau phê duyệt đúng policy"
      expires_at: "Mốc xem xét rủi ro"

closure_handoff:
  must_confirm:
    - "Các follow-up không có owner pending quan trọng"
    - "Owner đã nhận và có quyền/năng lực theo dõi"
    - "Hạn, trigger, DoD, dependencies và link evidence rõ"
    - "Không còn dữ liệu sai hoặc hại tiếp diễn chưa được kiểm soát"
    - "Residual risk được xem và chấp thuận đúng thẩm quyền"
    - "On-call/watch và communications sẵn sàng"
  decision: "PENDING_HUMAN_REVIEW"
  authorized_by: "IC hoặc vai trò được ủy quyền"
  decision_at: "Timestamp sau khi được duyệt"
  handoff_target: "Hệ thống issue tracker/runbook được tổ chức dùng"
  next_review: "Thời điểm owner xác nhận"
  amendment_policy: "Ghi version, thời gian, người cập nhật và bằng chứng"
```

Các giá trị `owner_acknowledged: false` và `PENDING` được **cố ý** để biểu diễn việc chưa bàn giao hoàn tất; không đổi thành true chỉ vì có trường `accountable_owner`. Trong dữ liệu thật, cần link acknowledgement hoặc bằng chứng tương đương, kiểm tra quyền truy cập và đặt thời hạn được chấp thuận.

## 16. Kiểm tra tính đầy đủ trước khi đóng: mã giả

Đoạn dưới chỉ mô tả **kiểm tra cấu trúc**; không được coi là thuật toán phê duyệt closure, chấp nhận rủi ro, sửa dữ liệu hoặc thay thế quyết định của Incident Commander.

```python
def audit_handoff(items, residual_risks, incident_state):
    blockers = []

    if not incident_state.get("core_recovery_evidence"):
        blockers.append("Missing verified core-user recovery evidence")

    if not incident_state.get("data_safety_verified"):
        blockers.append("Data safety not verified")

    for item in items:
        item_id = item.get("id", "<unknown>")
        required = (
            "outcome", "accountable_owner", "acceptance_criteria",
            "review_at", "escalation_route", "tracking_link",
        )
        for field in required:
            if not item.get(field):
                blockers.append(f"{item_id}: missing {field}")

        if item.get("owner_acknowledged") is not True:
            blockers.append(f"{item_id}: DRI has not acknowledged handoff")

        if item.get("status") == "BLOCKED" and not item.get("blocker_owner"):
            blockers.append(f"{item_id}: blocker has no active owner")

    for risk in residual_risks:
        risk_id = risk.get("id", "<unknown risk>")
        if not risk.get("scenario") or not risk.get("detection"):
            blockers.append(f"{risk_id}: risk scenario/detection unclear")
        if risk.get("approval_required") and not risk.get("approval_evidence"):
            blockers.append(f"{risk_id}: required risk approval missing")

    return {
        "ready_for_human_closure_review": len(blockers) == 0,
        "blockers": blockers,
    }
```

**Giới hạn của ví dụ:** một record có thể chứa giá trị giả hoặc owner đã nghỉ; một acknowledgment có thể được đánh dấu mà người nhận chưa hiểu quyền hạn; điều kiện dữ liệu và rủi ro cần kiểm tra thực tế. Kể cả trả về `ready_for_human_closure_review=true`, chỉ người có thẩm quyền theo policy mới được quyết định đóng.

## 17. Từ follow-up register đến tiến độ có thể nhìn thấy

**Theo dõi sau closure phải sống trong hệ thống thường trực**, không chỉ trong bản PDF postmortem hoặc tin nhắn của IC. Một cách vận hành:

1. Scribe/IC công bố danh sách follow-up đã thống nhất cùng link tới tracker.
2. Mỗi DRI cập nhật trạng thái, dependency, dự kiến và bằng chứng theo nhịp đã được xác nhận.
3. Owner của residual risk xem **guardrail và expiration**, không chỉ xem thanh tiến độ triển khai code.
4. Review liên nhóm xử lý các item blocked, thiếu capacity hoặc vượt deadline.
5. Khi item ready, reviewer/authority xác minh DoD và trạng thái người dùng/dữ liệu.
6. Khi fix đủ điều kiện, gỡ MIT từng bước, theo dõi hồi quy và cập nhật rủi ro.
7. Bản chốt incident giữ **snapshot as-of**; tracker ghi lịch sử thay đổi về sau.

### 17.1. Không để metric công việc đánh lừa

“10/12 tickets đã đóng” có thể là chỉ số quản trị, nhưng hai ticket còn lại có thể chính là **xử lý dữ liệu thanh toán và khôi phục DR**. Không đánh giá độ an toàn chỉ bằng % ticket hoàn tất. Cần xem:

- **Tác động/rủi ro của item đang mở**, đặc biệt những bất biến không được phá.
- **Tuổi của residual risk**, workaround active và thời điểm phê duyệt hết hiệu lực.
- **Công việc blocked quá hạn**, chưa xác nhận owner hoặc thiếu quyền.
- **Bằng chứng nghiệm thu** của item Done, không chỉ nhãn trạng thái.
- **Tái phát** hoặc số lần phải gỡ/đặt lại mitigation.

### 17.2. Khi kế hoạch phải đổi

Một action item có thể cần đổi scope hoặc deadline sau khi tìm được bằng chứng mới. DRI ghi:

> “Đã đổi từ sửa retry ở một client sang chính sách chung tại gateway vì trace cho thấy retry lồng nhau. Phạm vi được mở rộng và cần thêm test; workaround hiện vẫn giữ. Deadline mới phải được review với owner phụ thuộc; rủi ro tái phát và ngưỡng cảnh báo không thay đổi cho tới khi có phê duyệt.”

Tránh sửa tiêu chí nghiệm thu xuống thấp hơn chỉ để đánh dấu Done. Nếu phải đổi phạm vi, giữ liên kết finding gốc và giải thích **điều gì đã thay đổi, vì sao, ai phê duyệt**.

## 18. Truyền thông sau bàn giao

### 18.1. Với đội trực kỹ thuật

Thông điệp cần có:

> “Incident được xem xét closure sau khi checkout luồng chính phục hồi. Worker báo cáo còn giới hạn và Recommendation đang OFF. FIX-03 về retry chưa được kiểm chứng production. Reporting DRI theo dõi oldest age/DLQ, Product DRI kiểm tra điều kiện gỡ flag, Payment DRI đối soát giao dịch pending. Các ngưỡng escalation và link runbook nằm trong từng ticket. Nếu phát hiện giao dịch trùng, DB quá tải hoặc luồng chính tái lỗi, kích hoạt ứng cứu theo policy.”

### 18.2. Với Customer Support và Product

Chỉ nói điều **đã có bằng chứng**, nêu tính năng còn suy giảm và cách khách hàng được hỗ trợ. Không chuyển danh sách việc nội bộ thành lời hứa ETA khi chưa được xác nhận.

> “Chức năng đặt hàng chính đã được xác minh hoạt động trở lại trong phạm vi giám sát hiện tại. Một số cập nhật báo cáo có thể chậm do biện pháp bảo vệ tạm thời. Đội phụ trách đã tiếp nhận phần công việc tồn và theo dõi hạn xử lý; khách hàng có giao dịch chưa rõ trạng thái nên tra cứu qua kênh hỗ trợ tin cậy trước khi gửi lại.”

### 18.3. Với lãnh đạo và owner quản lý

Nên tóm tắt **trách nhiệm và rủi ro**, không chỉ một danh sách PR:

> “Ứng cứu chủ động đang được chuyển giao. Có các follow-up về phục hồi dữ liệu, sửa cơ chế retry, gỡ hạn chế nền, bổ sung cảnh báo và postmortem. Mỗi đầu ra trọng yếu cần một DRI đã xác nhận, hạn/review, điều kiện nghiệm thu và escalation. Việc chưa có đủ owner hoặc rủi ro dữ liệu chưa kiểm soát là blocker closure, không phải công việc quản trị có thể bỏ qua.”

## 19. Những lỗi thường gặp trong phân công và xác nhận

| Sai lầm | Vì sao nguy hiểm | Cách xử lý đúng |
|---|---|---|
| “Team X sẽ làm” | Không ai chịu trách nhiệm trực tiếp | Một DRI được xác nhận, thêm owning team và người dự phòng |
| Gán ticket rồi coi đã bàn giao | Người nhận chưa biết hoặc không đủ quyền | Owner acknowledgement và kiểm tra capacity/quyền |
| Một item có ba DRI ngang nhau | Mọi người đều nghĩ người khác chốt | Tách deliverables hoặc một accountable owner tổng |
| DRI là vendor | Không ai nội bộ quản trị rủi ro khi vendor chậm | Nội bộ chịu trách nhiệm outcome và vendor escalation |
| Không có hạn vì “chưa estimate” | Rủi ro treo vô thời hạn | Mốc review/plan trước, due date sau khi có thông tin |
| Owner nhận nhưng không có nghiệm thu | PR merged được xem là Done dù production lỗi | DoD và evidence theo user SLI, safety, data |
| Blocked và ngừng cập nhật | Phụ thuộc không được tháo, mitigation hết hạn | Blocker owner, mốc follow-up và escalation |
| Gỡ workaround khi fix vừa merged | Lỗi tái phát vì chưa kiểm thử production | Điều kiện gỡ phụ thuộc fix verified và canary |
| Đóng incident vì “mọi item đã gán” | Bất biến dữ liệu có thể vẫn bị phá | Kiểm tra closure gates độc lập với giao việc |
| Đổi ca không có người nhận | Rủi ro không ai xem dashboard/queue | Handoff hai chiều, timestamp và owner mới xác nhận |
| Ticket Done không kèm evidence | Không thể biết kết quả thật | Reviewer xác nhận acceptance criteria |
| Quản trị bằng % ticket đóng | Che những item dữ liệu/DR nguy hiểm còn mở | Xem rủi ro, deadline, MIT và hậu quả tồn |
| Ghi risk accepted bởi on-call không có quyền | Phê duyệt không hợp lệ | Theo authority của Product/Data/Security/Business |
| Postmortem chỉ có “nhắc cẩn thận hơn” | Không tạo thay đổi hệ thống đo được | Action cụ thể, DRI, kiểm thử và acceptance |
| Lưu giao dịch nhạy cảm vào ticket công khai | Rò rỉ thông tin cá nhân/tài chính | Link nguồn có phân quyền, aggregate trong incident |

## 20. Bài tập tình huống và gợi ý giải quyết

**Tình huống A — “SRE team theo dõi thêm.”** Sau failover, nhóm SRE nhận lời theo dõi region B nhưng không có người trực tiếp quản lý alert, không có mốc review và không rõ ai quyết định failback.

*Gợi ý:* Xác định DRI/on-call được nhận việc, alert route, review date, vùng ảnh hưởng và owner database/writer. Failback cần runbook dữ liệu riêng; SRE có thể thực thi routing nhưng không tự quyết định quyền ghi.

**Tình huống B — Hai đội cùng nhận “sửa checkout”.** Checkout team và Inventory team đều được gán item “fix retry storm”, nhưng mỗi nhóm tưởng nhóm kia sẽ kiểm thử.

*Gợi ý:* Tách deliverables: chính sách retry/deadline tại Checkout do Checkout DRI; bảo vệ load/concurrency ở Inventory do Inventory DRI; một integration outcome với người điều phối và acceptance đầu cuối. Không để hai tên DRI ngang nhau cho một kết quả duy nhất.

**Tình huống C — PR đã merged.** Assignee báo Done vì code retry budget đã merged; dashboard production chưa có phiên bản này.

*Gợi ý:* Trạng thái là implementation/pre-prod verified nếu có bằng chứng, **chưa** production verified. DRI vẫn chịu trách nhiệm rollout và nghiệm thu SLI, data guardrails; giữ workaround tới khi an toàn.

**Tình huống D — Queue gần hết TTL.** Report queue còn 200.000 job và oldest age gần giới hạn. Ticket đã có owner nhưng DRI chỉ dự định xem sau một tuần.

*Gợi ý:* Đây là rủi ro có deadline cứng có thể yêu cầu hành động sớm/duy trì ứng cứu; phải escalated, tính khả năng drain trong quota an toàn, kiểm tra DLQ/accepted–completed và điều chỉnh nguồn lực. Có owner không biến việc mất job tiềm tàng thành an toàn.

**Tình huống E — Vendor chưa trả lời.** Payment Gateway đang chậm xác nhận giao dịch. Owner nội bộ nói “đã mở case, chờ vendor”, còn người dùng tiếp tục retry.

*Gợi ý:* DRI nội bộ phải kiểm soát retry/idempotency, đối soát trạng thái, hướng dẫn hỗ trợ, mốc vendor escalation và guardrail. Không đóng chỉ vì case được gửi khi rủi ro thu tiền trùng vẫn diễn ra.

**Tình huống F — Owner từ chối nhận việc.** SRE được gán sửa dữ liệu nhưng chỉ có quyền xem logs, không có quyền thay record; họ nêu rằng Data Platform phải sở hữu.

*Gợi ý:* Giữ Owner pending và điều phối người đúng. Data Domain DRI có quyền và quy trình correction, SRE có thể consulted/implementer monitoring. Không ép tên assignee để “pass checklist”.

**Tình huống G — Owner nghỉ giữa tuần.** Một fix đã có DRI nhưng người đó nghỉ phép trước rollout. Ticket không cập nhật, workaround đang còn ON.

*Gợi ý:* Chỉ định delegate hoặc on-call owner, handoff trạng thái, test/evidence, due và rollback, người nhận mới xác nhận; nếu không đủ người, escalated priority/risk trước khi đến hạn.

**Tình huống H — Nhiều item nhỏ che rủi ro lớn.** 14 ticket trong postmortem: 12 tài liệu đã Done, 2 việc còn mở là idempotency và đối soát giao dịch. Dashboard báo “86% completed”.

*Gợi ý:* Không dùng tỷ lệ ticket để đánh giá an toàn. Hai item còn lại có thể là rủi ro cứng; tiếp tục containment/escalation theo evidence và owner, chỉ tuyên bố trạng thái đã xác minh.

**Tình huống I — Rủi ro đã chấp thuận hết hạn.** Product owner đã chấp thuận tạm thời tắt gợi ý đến cuối tuần. Hết hạn, dependency vẫn chưa khỏe nhưng hệ thống không có review.

*Gợi ý:* Cần alert/review trước expiration và chủ động xin quyết định mới theo policy. Không tự bật lại flag để “trả về bình thường”, cũng không im lặng kéo dài acceptance đã hết hiệu lực.

**Tình huống J — Postmortem trễ vì thiếu lịch.** Incident đã đóng, timeline đủ nhưng không ai nhận trách nhiệm tổ chức postmortem theo policy.

*Gợi ý:* Giao một facilitator/DRI có mốc review và đầu ra rõ; không dùng “mọi team sẽ tham dự” thay owner. Khi có kết luận, mỗi action item cần DRI, nghiệm thu, hạn và tracker liên kết.

## 21. Checklist xác nhận trước khi giải tán Incident Command

**Kiểm kê việc còn lại**

- [ ] Đã đối chiếu incident timeline, mitigation inventory, residual risks, backlog và tác động khách hàng.
- [ ] Các việc liên quan an toàn/dữ liệu đang gây hại đã được containment hoặc giữ trong ứng cứu phù hợp, không đẩy sang ticket thường.
- [ ] Mỗi việc có outcome, phạm vi, liên kết finding và acceptance criteria rõ.
- [ ] Những công việc quá lớn đã được chia thành deliverables có owner riêng.

**Xác nhận trách nhiệm**

- [ ] Có **một accountable DRI** cho mỗi đầu ra, không chỉ tên team hoặc vendor.
- [ ] Người nhận đã **acknowledge** và biết quyền, nghĩa vụ, bằng chứng cần xem.
- [ ] Có implementer/reviewer/approver phù hợp cho dữ liệu, bảo mật, nghiệp vụ và thay đổi production.
- [ ] Có người thay thế/đường escalation khi owner vắng mặt hoặc đổi ca.
- [ ] Item bị từ chối nhận chưa bị đánh dấu Accepted; đã có người điều phối tìm owner.

**Kế hoạch, nghiệm thu và rủi ro**

- [ ] Priority theo ảnh hưởng/rủi ro chứ không theo số ticket; due/review có căn cứ.
- [ ] Dependencies có owner, mốc và phương án nếu blocked.
- [ ] Từng mitigation active có điều kiện gỡ, người chịu trách nhiệm, guardrail và cách dừng.
- [ ] Residual risks có trigger, owner, khả năng phát hiện, giới hạn và phê duyệt đúng thẩm quyền.
- [ ] DoD có bằng chứng nghiệp vụ và dữ liệu, không chỉ PR merged hay deploy succeeded.
- [ ] Có cơ chế reopen/escalation nếu lỗi tái phát hoặc phát hiện sai dữ liệu.

**Bàn giao và closure**

- [ ] Follow-up register đã được lưu trong tracker có thể truy cập và truy vết, không nằm riêng trong chat.
- [ ] Snapshot thời điểm closure, link incident, owner acknowledgements và người phê duyệt được ghi.
- [ ] Ca trực sau biết rủi ro còn lại, dashboard, runbook, thời hạn và đường liên lạc.
- [ ] Thông báo nội bộ/khách hàng phản ánh đúng trạng thái khôi phục và phần suy giảm.
- [ ] Postmortem không đổ lỗi, cập nhật runbook và diễn tập có owner và lịch theo policy.
- [ ] IC/người được ủy quyền đã xác minh các gate đóng sự cố, **không chỉ việc đã phân công xong**.

## Ghi nhớ

**Một công việc tiếp theo chỉ thật sự có chủ khi có một người chịu trách nhiệm cuối cùng đã nhận việc, biết kết quả phải đạt, có quyền/nguồn lực để điều phối, có hạn hoặc mốc review, và có đường cảnh báo nếu kế hoạch thất bại.** Người đó không nhất thiết tự làm tất cả; nhiệm vụ của họ là bảo đảm kết quả được hoàn tất hoặc được escalated một cách minh bạch.

Trong Incident Command, hãy chuyển những kết luận sau giảm thiểu thành **follow-up register với outcome – DRI – acceptance – due/review – dependency – risk trigger – evidence**. Đừng coi việc gán ticket là nghiệm thu; đừng coi việc có owner là lý do để đóng khi an toàn dữ liệu chưa đạt. Sau closure, tracker, on-call và người chịu trách nhiệm tiếp tục giữ rủi ro trong tầm kiểm soát, xác minh các bản sửa, gỡ workaround an toàn và chuyển các bài học từ postmortem không đổ lỗi thành cải tiến runbook, quan sát và diễn tập có thể kiểm chứng.
