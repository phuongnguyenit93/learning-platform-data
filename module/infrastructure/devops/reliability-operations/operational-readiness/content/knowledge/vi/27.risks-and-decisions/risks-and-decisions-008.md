# Ghi nhận quyết định, bằng chứng và trách nhiệm theo dõi

Một cuộc Operational Readiness Review có thể kết thúc bằng một cuộc họp đồng thuận, nhưng nếu không ghi rõ quyết định, căn cứ và người chịu trách nhiệm thì các nhóm rất dễ hiểu khác nhau về điều đã được chấp thuận. Nhóm phát triển có thể nghĩ rằng dịch vụ đã được phép go-live; operations chỉ hiểu là còn một số việc cần hoàn tất; business owner lại cho rằng rủi ro đã được chấp nhận. Vài tuần sau, không ai nhớ vì sao một ngoại lệ được cho phép, ai phê duyệt hoặc điều kiện nào khiến quyết định phải được xem xét lại.

Trong phạm vi **DevOps Reliability Operations – Operational Readiness**, mọi quyết định quan trọng về readiness, rủi ro và vận hành cần có record có thể truy vết. Record phải nêu rõ vấn đề cần quyết định, các lựa chọn, căn cứ và giả định, người có thẩm quyền, kết quả, điều kiện đi kèm, bằng chứng được dùng và trách nhiệm theo dõi. Việc ghi nhận phải đủ rõ để một người không tham dự cuộc họp vẫn hiểu quyết định có hiệu lực trong phạm vi nào và cần làm gì tiếp theo.

## Phân biệt quyết định, rủi ro, bằng chứng và action item

Các đối tượng này liên quan nhưng có vai trò khác nhau:

- **Decision record:** ghi lại lựa chọn đã được đưa ra, người có thẩm quyền, lý do, phạm vi, thời điểm hiệu lực và điều kiện xem xét lại.
- **Risk record:** ghi nhận điều không chắc chắn có thể ảnh hưởng đến mục tiêu, nguyên nhân, khả năng xảy ra, tác động, mức rủi ro, cách xử lý và người sở hữu rủi ro.
- **Evidence record:** ghi lại dữ liệu, kết quả kiểm thử, approval, log, cấu hình hoặc quan sát được dùng để hỗ trợ một nhận định hay quyết định.
- **Action item:** công việc cụ thể cần thực hiện sau quyết định hoặc phát hiện, có owner, hạn hoàn thành, tiêu chí đóng và bằng chứng xác minh.
- **Assumption:** điều đang được tạm coi là đúng để ra quyết định nhưng chưa được xác minh đầy đủ.
- **Exception:** sự cho phép có giới hạn đối với một yêu cầu hoặc control chưa đáp ứng, thường kèm risk acceptance, biện pháp bù trừ và ngày hết hạn.

Ví dụ, kết quả restore test là evidence; việc restore mất 90 phút trong khi RTO mục tiêu là 60 phút tạo ra một risk; quyết định hoãn go-live cho đến khi tối ưu và kiểm thử lại là decision; công việc tối ưu recovery workflow là action item. Ghi một dòng “restore chưa đạt” không thay thế được bốn record này.

### Vì sao phải tách riêng?

Một decision có thể dựa trên nhiều evidence và xử lý nhiều risk. Một risk có thể cần nhiều action item. Một action item có thể tạo ra evidence mới, dẫn đến quyết định tiếp theo. Nếu gộp tất cả vào một đoạn ghi chú cuộc họp, rất khó xác định việc nào đã được hoàn tất và rủi ro nào vẫn còn tồn tại.

Mỗi record nên có ID ổn định và liên kết hai chiều khi phù hợp:

| Record | Liên kết nên có |
|---|---|
| Decision | Risk, evidence, approval, action item và service |
| Risk | Decision chấp nhận/xử lý, evidence, treatment action và owner |
| Evidence | Nguồn, thời điểm, phạm vi, test/change/incident và claim được hỗ trợ |
| Action item | Finding/risk/decision gốc, owner, due date, verification evidence |
| Exception | Control chưa đạt, risk, approver, compensating control và expiry |

Không dùng một ticket chung làm bằng chứng cho mọi thứ. Ticket có thể điều phối công việc, còn decision, risk và evidence cần lưu đúng loại thông tin để có thể tra cứu độc lập.

## Xác định những quyết định cần được ghi nhận

Không phải mọi trao đổi hằng ngày đều cần decision record chính thức. Hãy ghi record khi quyết định ảnh hưởng đến readiness, rủi ro, trách nhiệm hoặc khả năng vận hành trong tương lai.

Các quyết định thường gặp:

- Go-live, no-go, hoãn triển khai hoặc chấp nhận go-live có điều kiện.
- Chấp nhận rủi ro còn lại hoặc exception với control chưa đáp ứng.
- Thay đổi RTO/RPO, SLI/SLO, error budget policy hoặc mức criticality.
- Chọn phương án kiến trúc, dependency, region hoặc recovery strategy.
- Thay đổi support model, on-call coverage, escalation và ownership.
- Cho phép maintenance, migration, failover hoặc thay thế tài nguyên có impact lớn.
- Quyết định rollback, roll-forward, failback hoặc tiếp tục degraded operation.
- Hoãn remediation vì compatibility, vendor constraint hoặc business timing.
- Chấp nhận giới hạn capacity, redundancy hoặc observability trong thời gian xác định.
- Chuyển service sang nhóm sở hữu mới hoặc kết thúc transition support.
- Đóng một risk sau khi xác minh control đã hoạt động.

### Mức độ chính thức theo tác động

Có thể áp dụng ba mức:

| Mức | Loại quyết định | Cách ghi |
|---|---|---|
| Operational | Quyết định thường ngày trong quyền hạn đã định | Ghi trong ticket/run log hoặc change record theo policy |
| Significant | Ảnh hưởng đến service readiness, support, reliability hoặc nhiều nhóm | Decision record có rationale, approver, evidence và action |
| Critical / risk acceptance | Có thể ảnh hưởng lớn đến khách hàng, dữ liệu, security, compliance hoặc business continuity | Record chính thức, phê duyệt đúng cấp, risk owner, expiry/review và liên kết ORR/change |

Ngưỡng phân loại phải theo governance của tổ chức. Không tự hạ mức quyết định chỉ để tránh quy trình approval.

## Nội dung tối thiểu của một decision record

Một decision record tốt trả lời được: điều gì cần quyết định, ai có quyền quyết định, lựa chọn nào được cân nhắc, vì sao chọn phương án này, căn cứ nào hỗ trợ và điều gì sẽ khiến quyết định phải thay đổi.

### Thông tin nhận dạng

- Decision ID duy nhất.
- Tiêu đề ngắn mô tả kết quả.
- Service, component, environment và release liên quan.
- ORR, change, incident hoặc risk review liên quan.
- Người đề xuất và ngày tạo.
- Trạng thái: proposed, in_review, approved, rejected, deferred, superseded hoặc withdrawn.

### Câu hỏi và phạm vi

- Vấn đề hoặc câu hỏi cần quyết định.
- Phạm vi được quyết định và các phần nằm ngoài phạm vi.
- Deadline ra quyết định và lý do thời hạn.
- Hậu quả nếu không quyết định đúng hạn.
- Các ràng buộc kỹ thuật, nghiệp vụ, pháp lý hoặc hợp đồng.

### Lựa chọn và rationale

- Các phương án đã xem xét.
- Lợi ích, chi phí, rủi ro và trade-off của từng phương án.
- Phương án được chọn.
- Lý do chọn và lý do loại bỏ lựa chọn khác.
- Assumption, uncertainty và giới hạn của bằng chứng.
- Khả năng đảo ngược và chi phí thay đổi quyết định sau này.

### Approval và hiệu lực

- Decision owner hoặc người có thẩm quyền cuối cùng.
- Người tư vấn, reviewer và stakeholder được thông báo.
- Kết quả phê duyệt và thời điểm.
- Ngày giờ hiệu lực, timezone và thời hạn nếu có.
- Điều kiện tiên quyết, compensating control và exception.
- Trigger hoặc ngày review lại.

### Theo dõi

- Risk liên quan và mức residual risk.
- Action item, owner, due date và trạng thái.
- Evidence được tham chiếu.
- Cách xác minh điều kiện đã hoàn tất.
- Người chịu trách nhiệm cập nhật record khi trạng thái thay đổi.

Một decision record không cần dài nếu quyết định đơn giản. Tuy nhiên, các trường có ý nghĩa phải được ghi rõ; nếu không áp dụng, đánh dấu N/A kèm lý do thay vì để trống khiến người đọc không biết đã cân nhắc hay chưa.

## Phân biệt các vai trò trong quyết định

Một quyết định thường có nhiều người tham gia nhưng không nên để trách nhiệm cuối cùng mơ hồ.

- **Decision owner:** người chịu trách nhiệm đưa vấn đề đến quyết định và bảo đảm record đầy đủ.
- **Approver/decision authority:** người hoặc vai trò có quyền chấp thuận kết quả theo policy.
- **Risk owner:** người chịu trách nhiệm quản lý risk trong suốt vòng đời, bao gồm theo dõi và báo cáo residual risk.
- **Action owner:** người trực tiếp hoàn thành một công việc cụ thể.
- **Evidence owner:** người cung cấp hoặc xác nhận nguồn bằng chứng và tính toàn vẹn của nó.
- **Reviewer/advisor:** người kiểm tra chuyên môn, cung cấp ý kiến hoặc thách thức giả định.
- **Informed stakeholder:** bên cần biết quyết định và tác động của nó.

Risk owner không nhất thiết là action owner. Ví dụ, service owner có thể sở hữu risk về RTO chưa đạt; database team thực hiện action tối ưu restore; SRE cung cấp evidence đo thời gian; business owner hoặc risk authority phê duyệt mức rủi ro còn lại nếu policy cho phép.

### Ma trận trách nhiệm tham khảo

| Hoạt động | Service owner | Risk owner | Action owner | ORR chair/authority | Evidence owner |
|---|---|---|---|---|---|
| Đề xuất quyết định readiness | R | C | I | A | C |
| Đánh giá residual risk | C | A/R | C | C hoặc A theo policy | C |
| Hoàn thành remediation | C | C | A/R | I | C |
| Xác nhận test result | C | C | R | I | A/R |
| Chấp thuận go/no-go | R/C | C | I | A | C |
| Theo dõi điều kiện sau go-live | A | R với risk được giao | R theo action | I | C |

RACI chỉ là ví dụ. Một tổ chức có thể dùng DACI hoặc mô hình khác, nhưng phải xác định rõ người quyết định cuối cùng và không gán nhiều người accountable cho cùng một quyết định nếu governance yêu cầu một authority duy nhất.

## Ghi nhận bằng chứng có thể truy vết

Evidence phải hỗ trợ một claim cụ thể. Ví dụ claim “restore đáp ứng RTO” cần có record của bài test, thời điểm bắt đầu/kết thúc theo định nghĩa đã thống nhất, môi trường, dữ liệu thử, kết quả integrity check và nguồn log. Một ảnh chụp dashboard không có timestamp hoặc không xác định service không đủ để chứng minh claim đó.

### Thuộc tính của evidence

Mỗi evidence record nên có:

- Evidence ID và tiêu đề.
- Claim, control hoặc decision mà nó hỗ trợ.
- Service/component/environment và phạm vi tài nguyên.
- Nguồn gốc: hệ thống, test tool, repository hoặc người xác nhận.
- Timestamp, timezone và khoảng thời gian quan sát.
- Phiên bản, revision, build ID, image digest hoặc test run ID.
- Người tạo, người review và trạng thái xác minh.
- Link đến artifact gốc hoặc vị trí lưu có kiểm soát quyền.
- Checksum/immutable reference nếu cần bảo đảm tính toàn vẹn.
- Hạn chế, giả định hoặc điều kiện khiến evidence không còn đại diện.

### Phân biệt bằng chứng trực tiếp và nhận định

| Nội dung | Loại |
|---|---|
| Log deployment ghi image digest đã rollout | Evidence trực tiếp về artifact được triển khai |
| Người vận hành nói “tôi nghĩ tất cả node đã cập nhật” | Nhận định cần xác minh |
| Restore test có start/end timestamp và integrity report | Evidence về lần phục hồi cụ thể |
| Runbook mô tả cách restore | Tài liệu quy trình, chưa chứng minh đã thực hiện thành công |
| Alert test page có delivery và ACK timestamp | Evidence về routing trong lần test |
| Roster hiển thị tên người trực | Evidence về cấu hình roster, chưa chứng minh họ nhận được page |

Một tài liệu hướng dẫn có thể là evidence rằng quy trình đã được định nghĩa, nhưng không chứng minh năng lực thực hiện. Cần bổ sung exercise, test hoặc operational record tương ứng.

### Đánh giá chất lượng evidence

Trước khi dùng evidence để ra quyết định, kiểm tra:

1. **Relevance:** có liên quan trực tiếp đến claim và service đang đánh giá không?
2. **Freshness:** còn phản ánh trạng thái hiện tại hay đã cũ sau một change?
3. **Completeness:** có đủ phạm vi, timestamp, target và kết quả không?
4. **Authenticity:** nguồn có thể xác định và tin cậy không?
5. **Integrity:** có thể phát hiện việc sửa đổi hoặc thiếu dữ liệu không?
6. **Independence:** có được xác minh bởi nguồn hoặc người phù hợp không?
7. **Reproducibility:** có thể lặp lại test hoặc truy xuất record để kiểm tra không?

Không cần mọi evidence đều phải có chữ ký số hoặc checksum. Mức kiểm soát phải tương xứng với tác động, yêu cầu audit và độ nhạy của quyết định. Nhưng với evidence quyết định go-live hoặc risk acceptance quan trọng, phải bảo đảm có nguồn, thời điểm và người chịu trách nhiệm.

## Quản lý risk và residual risk

Một risk statement nên diễn đạt rõ nguyên nhân, sự kiện không mong muốn và hậu quả:

> Do [nguyên nhân/điều kiện], có thể xảy ra [sự kiện], dẫn đến [tác động đến người dùng, dữ liệu, service hoặc tổ chức].

Ví dụ:

> Do restore procedure chưa được kiểm thử trên dung lượng dữ liệu production dự kiến, có thể mất nhiều thời gian hơn RTO khi database region gặp sự cố, dẫn đến gián đoạn xử lý đơn hàng kéo dài.

Tránh mô tả risk chỉ bằng nhãn như “database risk” hoặc “monitoring issue”; những cụm đó không chỉ rõ điều gì có thể xảy ra và hậu quả nào cần kiểm soát.

### Đánh giá likelihood và impact

Tổ chức có thể dùng thang định tính, định lượng hoặc kết hợp. Ví dụ thang định tính:

| Mức | Likelihood | Impact |
|---|---|---|
| 1 - Rare/Low | Khó xảy ra trong điều kiện hiện tại | Ảnh hưởng nhỏ, có workaround nhanh |
| 2 - Unlikely/Moderate | Có thể xảy ra nhưng chưa thường gặp | Một chức năng hoặc nhóm người dùng bị ảnh hưởng |
| 3 - Possible/Major | Có cơ sở thực tế hoặc từng xảy ra | Dịch vụ quan trọng suy giảm hoặc gián đoạn đáng kể |
| 4 - Likely/Severe | Có khả năng xảy ra trong thời gian gần hoặc đang có dấu hiệu | Nhiều người dùng, dữ liệu hoặc quy trình nghiệp vụ bị ảnh hưởng lớn |
| 5 - Almost certain/Critical | Đang xảy ra hoặc gần như chắc chắn trong điều kiện hiện tại | Mất dữ liệu, gián đoạn diện rộng hoặc hậu quả nghiêm trọng |

Không nhân các mức tùy tiện rồi coi kết quả là xác suất chính xác. Nếu dùng risk matrix, định nghĩa rõ cách kết hợp likelihood và impact, ngưỡng escalation và ai phê duyệt. Các risk về safety, security, privacy, compliance hoặc data integrity có thể cần tiêu chí riêng thay vì gộp vào một điểm số chung.

### Inherent risk và residual risk

- **Inherent risk:** mức rủi ro trước khi tính đến control hoặc biện pháp giảm thiểu.
- **Residual risk:** mức rủi ro còn lại sau khi control đã được triển khai và có bằng chứng về hiệu quả.

Không giảm residual risk chỉ vì action đã được giao hoặc kế hoạch đã được phê duyệt. Chỉ đánh giá lại khi có evidence cho thấy control hoạt động. Nếu action chưa hoàn tất, risk thường vẫn giữ mức hiện tại hoặc chỉ được điều chỉnh khi có compensating control thực sự hiệu lực.

### Các phương án xử lý risk

- **Avoid:** thay đổi hoặc dừng hoạt động để loại bỏ điều kiện tạo risk.
- **Mitigate/reduce:** triển khai control để giảm likelihood hoặc impact.
- **Transfer/share:** chuyển một phần trách nhiệm/tác động qua hợp đồng, bảo hiểm hoặc nhà cung cấp; tổ chức vẫn có thể còn trách nhiệm.
- **Accept:** chấp nhận residual risk bởi người có thẩm quyền, trong phạm vi và thời hạn xác định.

Chọn phương án phải dựa trên risk appetite, nghĩa vụ và khả năng kiểm soát. Thuê managed service không tự động loại bỏ risk của service owner.

## Risk acceptance phải có giới hạn và thời hạn

Risk acceptance là một quyết định có chủ đích, không phải trạng thái mặc định khi action bị quá hạn. Record chấp nhận risk cần:

- Risk ID, mô tả và phạm vi tài nguyên/service.
- Inherent và residual risk, cùng căn cứ đánh giá.
- Lý do chấp nhận và lựa chọn đã cân nhắc.
- Người có thẩm quyền chấp nhận theo risk policy.
- Business impact và nhóm stakeholder chịu ảnh hưởng.
- Compensating control đang có hiệu lực.
- Hạn chấp nhận, ngày review và expiry.
- Trigger khiến acceptance mất hiệu lực hoặc phải đánh giá lại.
- Owner theo dõi và action dài hạn nếu có.

Các trigger có thể gồm exploit mới, tăng exposure, thay đổi dữ liệu, SLO burn, incident, thay vendor, hết hiệu lực compensating control hoặc quá ngày review.

Không chấp nhận risk bằng một câu “business đồng ý” nếu chưa xác định người đại diện có thẩm quyền và phạm vi đồng ý. Người chấp nhận phải hiểu residual risk và hệ quả nếu sự kiện xảy ra.

## Quy trình ra quyết định trong Operational Readiness Review

Một ORR nên đưa ra kết luận có thể hành động. Không kết thúc bằng nhận xét chung như “cơ bản sẵn sàng” nếu không xác định điều kiện và người chịu trách nhiệm.

### Các kết quả quyết định phổ biến

- **Go:** các yêu cầu bắt buộc đạt, evidence đủ và residual risk nằm trong ngưỡng được chấp nhận.
- **Go with conditions:** cho phép tiến hành trong phạm vi giới hạn với điều kiện, owner, deadline, guardrail và authority rõ ràng.
- **No-go:** còn thiếu hụt critical hoặc risk vượt ngưỡng; chưa cho phép triển khai.
- **Defer:** chưa đủ thông tin hoặc cần chờ dependency/approval; xác định thời điểm và evidence cần bổ sung.
- **Re-review required:** thay đổi sau review làm mất hiệu lực kết luận trước; cần đánh giá lại.

Go with conditions không phải cách bỏ qua mọi thiếu hụt. Một điều kiện chỉ phù hợp khi rủi ro còn lại đã được đánh giá, có biện pháp kiểm soát khả thi và người có thẩm quyền chấp thuận. Thiếu owner on-call, không có cách khôi phục dữ liệu critical hoặc không kiểm soát được quyền production có thể là blocker không phù hợp để chấp nhận có điều kiện.

### Trình tự ra quyết định

~~~mermaid
flowchart TD
    A[Thu thập readiness evidence] --> B[Kiểm tra claim và nguồn]
    B --> C[Đánh giá gap và risk]
    C --> D[Đề xuất lựa chọn và điều kiện]
    D --> E[Review bởi owner và chuyên gia]
    E --> F[Decision authority phê duyệt]
    F --> G{Kết quả}
    G -->|Go| H[Phát hành quyết định và theo dõi]
    G -->|Go with conditions| I[Giao owner, deadline và guardrail]
    G -->|No-go/Defer| J[Ghi blocker và kế hoạch xử lý]
    I --> K[Thu evidence hoàn tất điều kiện]
    J --> K
    K --> L[Re-review hoặc xác nhận đóng điều kiện]
    H --> M[Theo dõi trigger và review date]
    L --> M
~~~

### Chuẩn bị trước cuộc họp

Người điều phối nên gửi trước:

- Scope service, release và environment.
- Readiness criteria và các tiêu chí không được miễn trừ.
- Evidence index, trạng thái freshness và các giới hạn.
- Risk register, residual risk và exception đang mở.
- Decision cần đưa ra và các lựa chọn.
- Người có quyền quyết định và reviewer bắt buộc.
- Action item chưa hoàn tất và tác động.

Cuộc họp tập trung vào claim chưa được chứng minh, risk vượt ngưỡng, trade-off và quyết định cần thẩm quyền. Không dành toàn bộ thời gian đọc lại tài liệu đã được review trước.

### Ghi kết quả tại thời điểm quyết định

Ngay sau khi quyết định, ghi:

- Kết quả và phạm vi được phép.
- Ngày giờ hiệu lực và thời hạn.
- Người quyết định và approval reference.
- Conditions, guardrails và stop conditions.
- Risk được chấp nhận, risk chưa được chấp nhận và blocker.
- Action owner, due date và verification method.
- Evidence được dùng và snapshot/reference.
- Trigger hoặc ngày review lại.

Nếu chưa đạt đồng thuận, ghi rõ điểm bất đồng, người có thẩm quyền giải quyết và thông tin còn thiếu. Không ghi “đã thống nhất” khi thực tế chỉ có một số người đồng ý.

## Ghi nhận giả định, bất định và giới hạn bằng chứng

Quyết định readiness thường được đưa ra khi không thể biết mọi thứ. Điều quan trọng là nêu rõ phần nào đã xác minh, phần nào đang giả định và phần nào chưa có dữ liệu.

Một assumption record cần:

- Nội dung giả định.
- Lý do phải dùng giả định.
- Decision/risk phụ thuộc vào giả định.
- Cách kiểm chứng và evidence mong đợi.
- Owner xác minh và deadline.
- Hậu quả nếu giả định sai.
- Trigger buộc phải xem xét lại decision.

Ví dụ, nhóm giả định vendor có thể hỗ trợ trong 30 phút dựa trên hợp đồng hiện tại. Nếu chưa có bằng chứng test contact hoặc SLA response thực tế, ghi đây là assumption; tạo action xác minh support channel trước khi dựa vào nó cho service critical.

Khi evidence không đầy đủ, đánh dấu confidence hoặc evidence quality rõ ràng. Không chuyển “chưa biết” thành “đạt”. Decision authority có thể yêu cầu test bổ sung, giới hạn phạm vi go-live hoặc hoãn quyết định.

## Theo dõi action item và điều kiện sau quyết định

Quyết định chỉ có giá trị thực tế khi các điều kiện được theo dõi đến khi hoàn tất hoặc hết hiệu lực.

Mỗi action item cần:

- Action ID và liên kết decision/risk/finding.
- Mô tả kết quả cần đạt, không chỉ một hoạt động chung.
- Owner có khả năng thực hiện và quyền cần thiết.
- Due date và priority.
- Dependency và blocker.
- Tiêu chí chấp nhận/verification.
- Evidence cần cung cấp khi hoàn tất.
- Người xác nhận đóng.
- Trạng thái: open, in_progress, blocked, ready_for_verification, verified, cancelled hoặc superseded.

Ví dụ action “cập nhật runbook” quá chung. Nên viết “cập nhật bước failover orders-api theo topology region mới, review bởi platform owner và xác minh bằng tabletop trước ngày X”. Tiêu chí đóng phải chứng minh kết quả chứ không chỉ việc tài liệu đã được sửa.

### Theo dõi điều kiện go-live

Với Go with conditions, record phải nói rõ:

- Điều kiện nào phải hoàn tất trước khi triển khai.
- Điều kiện nào được phép hoàn tất sau go-live.
- Guardrail trong thời gian điều kiện còn mở.
- Ai theo dõi guardrail và tần suất.
- Ai có quyền dừng rollout hoặc tắt feature.
- Hạn cuối và consequence nếu không hoàn tất.
- Evidence cần để xác nhận điều kiện.

Không để một action hậu go-live trở thành nghĩa vụ không thời hạn. Khi quá deadline, escalation theo policy và đánh giá lại quyết định nếu điều kiện đó ảnh hưởng readiness.

### Review và đóng action

Owner cập nhật trạng thái và bằng chứng; reviewer xác minh; decision owner hoặc risk owner xác nhận tác động đến quyết định gốc. Nếu action không còn cần thiết, phải ghi lý do và người phê duyệt hủy. Không xóa action để làm sạch dashboard.

## Khi nào quyết định cần được xem xét lại?

Một quyết định đã phê duyệt không có nghĩa là đúng mãi mãi. Cần định nghĩa trigger invalidation hoặc review:

- Kiến trúc, topology, dependency hoặc data flow thay đổi.
- Release/artifact khác với phiên bản được ORR đánh giá.
- SLO, RTO/RPO hoặc criticality thay đổi.
- Incident hoặc near miss làm lộ failure mode mới.
- Evidence hết hạn hoặc phát hiện sai lệch.
- Risk vượt threshold hoặc compensating control không còn hiệu lực.
- Owner, support model, roster hoặc vendor thay đổi.
- Security advisory hoặc exploit mới làm risk tăng.
- Action/condition quá hạn hoặc không đạt verification.
- Environment, region, traffic profile hoặc data volume thay đổi đáng kể.

Khi trigger xảy ra, xác định phần decision còn hiệu lực và phần cần re-review. Có thể chỉ cần targeted review nếu thay đổi nhỏ; thay đổi ảnh hưởng đến assumption cốt lõi hoặc control critical có thể làm kết luận go-live mất hiệu lực.

## Ví dụ: quyết định go-live cho orders-api khi còn một risk

Một dịch vụ orders-api chuẩn bị go-live. ORR xác nhận service owner, on-call, dashboard, alert routing, release và rollback đều có evidence. Tuy nhiên, restore test trên dữ liệu có kích thước dự kiến mất 75 phút trong khi RTO được business phê duyệt là 60 phút.

### Risk record

- **Risk:** restore database có thể vượt RTO khi primary region mất.
- **Cause:** recovery environment provisioning và restore throughput chưa đạt mức cần thiết.
- **Impact:** xử lý đơn hàng bị gián đoạn lâu hơn mục tiêu nghiệp vụ.
- **Inherent risk:** High.
- **Current control:** backup định kỳ, replication và manual recovery runbook.
- **Residual risk:** High cho đến khi restore test đạt hoặc có phương án thay thế được kiểm chứng.
- **Risk owner:** orders service owner phối hợp database owner.

### Các lựa chọn

1. Go-live ngay và chấp nhận RTO vượt mục tiêu: không phù hợp nếu business owner chưa chấp nhận impact và không có compensating control.
2. Hoãn go-live, tối ưu recovery và chạy lại test: giảm risk nhưng ảnh hưởng lịch phát hành.
3. Go-live giới hạn traffic với degraded scope và phương án business workaround đã kiểm chứng: chỉ cân nhắc nếu phạm vi, impact và authority cho phép.

### Decision record

Decision authority chọn hoãn go-live. Lý do là evidence trực tiếp cho thấy recovery chưa đáp ứng mục tiêu đã phê duyệt. Database owner được giao tối ưu provisioning/restore; SRE hỗ trợ automation; service owner điều phối re-review. Quyết định có hiệu lực ngay và được xem xét lại sau khi có restore test đạt RTO, integrity check và evidence được reviewer xác nhận.

### Điều kiện đóng

- Restore test mới hoàn thành trong tối đa 60 phút theo cách đo đã thống nhất.
- Data integrity và application-level validation đạt.
- Runbook cập nhật theo topology thực tế.
- Evidence có timestamp, environment, dataset profile, người thực hiện và kết quả.
- ORR authority xem xét lại và phát hành decision mới.

Không sửa RTO thành 75 phút chỉ để kết quả hiện tại được xem là đạt. Nếu business muốn thay đổi mục tiêu, đó là một quyết định nghiệp vụ riêng, cần impact assessment và phê duyệt đúng thẩm quyền.

## Ví dụ: chấp nhận có thời hạn một exception về dashboard

Một service đã có metrics và alert cho availability, latency, error rate. Dashboard capacity theo tenant chưa hoàn thiện, nhưng service owner chứng minh có alert platform-level, quota limit và quy trình kiểm tra thủ công trong giai đoạn đầu.

Decision authority có thể cho phép go-live có điều kiện nếu:

- Risk và phạm vi thiếu hụt được ghi rõ.
- Business/service owner chấp nhận residual risk trong giới hạn.
- Có compensating control đang hoạt động và được test.
- Traffic hoặc tenant scope được giới hạn nếu cần.
- Có người theo dõi capacity, lịch kiểm tra và ngưỡng stop.
- Action hoàn thiện dashboard có owner, deadline và verification evidence.
- Exception có expiry và trigger review nếu traffic tăng nhanh hoặc capacity alert xảy ra.

Nếu compensating control không phát hiện được nguy cơ cạn capacity trước khi ảnh hưởng người dùng, exception không đủ cơ sở. “Dashboard sẽ làm sau” mà không có kiểm soát thay thế không phải risk acceptance có chất lượng.

## Mẫu decision record

Một decision record có thể được quản lý bằng YAML hoặc công cụ governance:

~~~yaml
decision:
  id: DEC-ORDERS-ORR-2026-021
  title: Defer orders-api production launch
  service: orders-api
  release: orders-api-2.8.0
  environment: production
  review: ORR-ORDERS-2026-006
  status: approved
  question: "Does the service meet the approved recovery objective?"
  scope:
    included:
      - orders-api
      - orders-postgres
    excluded:
      - shared-kubernetes-platform
  options:
    - id: A
      description: Launch and accept current recovery gap
    - id: B
      description: Defer launch and improve restore performance
    - id: C
      description: Limited launch with approved business workaround
  selected_option: B
  rationale: >
    The witnessed restore test took 75 minutes against an approved
    60-minute RTO. No equivalent compensating recovery control is proven.
  assumptions:
    - id: ASM-021
      statement: "The production dataset profile is represented by the test dataset"
      owner: database-owner
      verification_due: "2026-12-10"
  risks:
    - RSK-ORDERS-014
  evidence:
    - EVD-RESTORE-2026-031
    - EVD-DATA-INTEGRITY-2026-019
  authority:
    decision_owner: orders-service-owner
    approver: production-readiness-authority
    approved_at: "2026-12-01T14:30:00+07:00"
  effective_at: "2026-12-01T14:30:00+07:00"
  review_trigger:
    - verified_restore_test
    - change_to_recovery_architecture
  actions:
    - ACT-ORDERS-2026-088
  next_review_due: "2026-12-12"
~~~

Đây là cấu trúc minh họa, không phải schema bắt buộc. Tên field và trạng thái cần khớp hệ thống quản lý của tổ chức. Không đưa secret hoặc dữ liệu cá nhân vào decision record; dùng ID và link có kiểm soát quyền.

## Mẫu risk và action register

~~~yaml
risks:
  - id: RSK-ORDERS-014
    service: orders-api
    statement: >
      Because recovery provisioning and database restore are not yet
      within the approved objective, a region outage may interrupt
      order processing longer than the business tolerance.
    category: availability
    inherent_level: high
    current_controls:
      - scheduled_backup
      - database_replication
      - recovery_runbook
    residual_level: high
    owner: orders-service-owner
    treatment: mitigate
    linked_decision: DEC-ORDERS-ORR-2026-021
    status: open
    review_due: "2026-12-12"

actions:
  - id: ACT-ORDERS-2026-088
    related_risk: RSK-ORDERS-014
    description: "Optimize recovery provisioning and repeat restore validation"
    owner: database-owner
    due_date: "2026-12-10"
    acceptance_criteria:
      - restore_duration_minutes_max_60
      - data_integrity_check_passed
      - runbook_reviewed
    evidence_required:
      - restore_test_record
      - integrity_report
      - approved_runbook_revision
    status: in_progress
    verifier: orders-service-owner
~~~

Risk register và action register có thể nằm trong cùng công cụ hoặc hai công cụ khác nhau. Dù lưu ở đâu, ID và liên kết phải ổn định; việc đóng action không tự động đóng risk nếu residual risk chưa được đánh giá lại.

## Lưu trữ và bảo vệ decision/evidence records

Record quyết định có thể chứa thông tin nhạy cảm về lỗ hổng, kiến trúc, dữ liệu, khách hàng hoặc điểm yếu vận hành. Cần áp dụng:

- Access control theo vai trò và nguyên tắc least privilege.
- Tách quyền tạo, sửa, approve và quản trị.
- Audit log cho thay đổi trạng thái, rationale và approval.
- Version history hoặc immutable event cho quyết định quan trọng.
- Retention theo policy, hợp đồng và yêu cầu audit.
- Backup và khả năng truy cập khi hệ thống tài liệu chính gặp outage.
- Classification phù hợp với nội dung và phạm vi chia sẻ.
- Redaction thông tin bí mật trước khi chia sẻ rộng.

Không chỉnh sửa âm thầm một decision đã approved. Nếu cần sửa lỗi chính tả hoặc metadata, lưu audit trail; nếu thay đổi rationale, scope hoặc kết quả, tạo revision hoặc decision mới liên kết với bản cũ.

### Giữ evidence lịch sử

Evidence phản ánh trạng thái tại thời điểm thu thập. Sau khi service thay đổi, evidence cũ vẫn cần được giữ để giải thích quyết định trước đây, nhưng không được trình bày như trạng thái hiện tại. Ghi rõ timestamp, version, scope và trạng thái superseded nếu có.

Link đến evidence phải cho reviewer quyền đọc phù hợp. Trước ORR, kiểm tra link không bị hết hạn, không phụ thuộc tài khoản cá nhân và không trỏ đến file tạm đã bị xóa.

## Theo dõi chất lượng quyết định và risk governance

Tổ chức có thể đo chất lượng của quy trình bằng:

- Tỷ lệ decision có rationale, approver và evidence đầy đủ.
- Tỷ lệ risk có owner và review date.
- Số risk acceptance quá hạn hoặc thiếu compensating control.
- Tỷ lệ action hoàn thành đúng hạn và được xác minh.
- Số finding/risk lặp lại qua các ORR.
- Thời gian từ phát hiện gap đến quyết định và xử lý.
- Số decision phải đảo ngược do assumption sai hoặc evidence không chính xác.
- Tỷ lệ evidence link còn truy cập được và đúng version.
- Tỷ lệ go-live condition được đóng đúng hạn.
- Số quyết định có scope hoặc authority không rõ.

Không tối ưu các chỉ số bằng cách đóng action sớm, hạ risk rating hoặc tránh ghi nhận decision khó. Mục tiêu là giúp tổ chức hiểu risk, ra quyết định đúng thẩm quyền và xử lý nghĩa vụ còn mở.

### Review định kỳ

Review decision/risk record khi:

- Đến ngày review hoặc expiry.
- Trigger trong record xảy ra.
- Service owner, risk owner hoặc decision authority thay đổi.
- Có incident, near miss, audit finding hoặc evidence mới.
- Kiến trúc, dependency, SLO, RTO/RPO hoặc business impact thay đổi.
- Compensating control không còn hiệu lực.
- Action quá hạn hoặc không đạt verification.

Khi review, giữ lại lịch sử đánh giá trước và ghi rõ risk/decision hiện tại. Không ghi đè residual risk cũ vì điều đó làm mất khả năng hiểu tại sao quyết định ban đầu được đưa ra.

## Những sai lầm thường gặp

- **Chỉ ghi kết luận cuộc họp:** không có rationale, scope hoặc authority.
- **Không ghi các lựa chọn:** người đọc không hiểu trade-off đã được cân nhắc.
- **Gộp risk, decision và action:** không biết rủi ro còn tồn tại hay công việc đã hoàn tất.
- **Dùng tài liệu quy trình thay cho evidence thực thi:** có runbook nhưng chưa chứng minh runbook hoạt động.
- **Chấp nhận risk không có expiry:** ngoại lệ tồn tại vô thời hạn.
- **Risk owner và action owner không rõ:** công việc bị bỏ trống hoặc risk không được theo dõi.
- **Giảm residual risk khi action mới được giao:** nhầm kế hoạch với control hiệu lực.
- **Go with conditions không có guardrail:** triển khai mà không có cách nhận biết khi nào phải dừng.
- **Không xác định timezone và effective date:** các nhóm hiểu khác nhau về thời điểm quyết định có hiệu lực.
- **Không lưu evidence snapshot:** sau này không thể tái dựng trạng thái lúc ORR.
- **Sửa decision đã approved không có lịch sử:** mất tính toàn vẹn và khả năng audit.
- **Đóng action không có verification:** cùng một lỗi xuất hiện lại.
- **Không xem xét lại decision khi trigger xảy ra:** kết luận readiness cũ tiếp tục được dùng dù điều kiện đã đổi.

## Bằng chứng cần có trong Operational Readiness Review

Người rà soát nên xác minh:

- Các quyết định quan trọng có ID, câu hỏi, scope, lựa chọn, rationale và trạng thái.
- Người quyết định và approver đúng thẩm quyền, có thời điểm hiệu lực.
- Risk record diễn đạt rõ cause-event-impact, likelihood, impact và residual risk.
- Risk acceptance có owner, authority, compensating control, expiry và review trigger.
- Evidence có source, timestamp, scope, version và link truy cập được.
- Claim quan trọng được hỗ trợ bằng evidence trực tiếp hoặc giới hạn của evidence được nêu rõ.
- Assumption và uncertainty có owner, cách xác minh và consequence nếu sai.
- Action item có owner, due date, acceptance criteria và verification evidence.
- Go/no-go hoặc go-with-conditions nêu rõ phạm vi, guardrail, stop condition và nghĩa vụ còn mở.
- Risk, decision, evidence và action liên kết bằng ID ổn định.
- Có quy trình review khi incident, change hoặc trigger làm decision mất hiệu lực.
- Record được lưu ở nơi có access control, version history, audit và retention phù hợp.
- Các action/condition quá hạn được escalate và đánh giá lại.

Nếu không thể xác định ai đã chấp thuận một risk, evidence nào hỗ trợ quyết định go-live hoặc ai đang chịu trách nhiệm hoàn tất điều kiện, quyết định chưa đủ khả năng truy vết. ORR cần ghi rõ thiếu hụt và yêu cầu bổ sung trước khi dựa vào kết luận đó.

## Duy trì decision và risk records sau go-live

Service owner duy trì các quyết định liên quan đến readiness và vận hành của service; risk owner theo dõi residual risk và trigger; action owner thực hiện remediation; evidence owner bảo đảm kết quả có nguồn và timestamp; decision authority phê duyệt các ngoại lệ hoặc thay đổi thuộc thẩm quyền; ORR coordinator duy trì liên kết và lịch review.

Sau go-live, cập nhật record khi action hoàn tất, risk thay đổi, exception hết hạn hoặc có evidence mới. Khi thay đổi owner, chuyển cả nghĩa vụ theo dõi và lịch review; không chỉ chuyển file. Khi có incident hoặc change làm thay đổi giả định ban đầu, đánh giá xem decision còn hiệu lực không và tạo decision mới nếu cần.

Ghi nhận quyết định, bằng chứng và trách nhiệm theo dõi giúp tổ chức giải thích được vì sao đã chọn một phương án, ai chấp thuận residual risk và điều gì cần xảy ra tiếp theo. Khi decision, risk, evidence và action được liên kết, có owner và được review theo trigger, Operational Readiness Review trở thành một quá trình ra quyết định có thể kiểm chứng và duy trì trách nhiệm sau khi dịch vụ đi vào production.
