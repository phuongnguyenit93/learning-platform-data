# Bằng chứng tuân thủ

> **Chương:** Quản trị chính sách  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập, thông báo minh bạch và quyền của chủ thể dữ liệu đến Privacy by Design, chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động.  
> **Trọng tâm:** Thiết kế và vận hành **bằng chứng tuân thủ quyền riêng tư** (*privacy compliance evidence*) ở cấp tổ chức, chính sách, hoạt động xử lý và hệ thống kỹ thuật. Bằng chứng phải giúp kiểm tra **một yêu cầu có được đáp ứng tại thời điểm và phạm vi cụ thể hay không**, không chỉ chứng minh đã viết tài liệu hoặc tạo ticket.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **chính sách**, **yêu cầu pháp lý**, **kiểm soát**, **bằng chứng**, **kết quả đánh giá** và **kết luận tuân thủ**.
2. Lập **ma trận truy vết yêu cầu–kiểm soát–bằng chứng (requirement–control–evidence traceability matrix)** cho hoạt động xử lý dữ liệu cá nhân.
3. Xác định bằng chứng phù hợp với **mục đích, căn cứ/điều kiện xử lý, data map, thông báo, đồng ý, quyền chủ thể dữ liệu, nhà xử lý, retention/xóa và PIA/DPIA**.
4. Đánh giá bằng chứng theo **tính liên quan, độ đầy đủ, tính chính xác, nguồn gốc, tính toàn vẹn, thời điểm, phạm vi và khả năng tái kiểm chứng**.
5. Thiết kế **evidence register**, evidence manifest và chính sách lưu giữ/phân quyền sao cho không tạo thêm một kho dữ liệu cá nhân nguy hiểm.
6. Phân biệt **bằng chứng thiết kế**, **bằng chứng triển khai**, **bằng chứng hoạt động thực tế** và **bằng chứng khắc phục sai lệch**.
7. Gắn kiểm tra tuân thủ với **SDLC, release gate, CI/CD, thay đổi vendor/schema, vận hành định kỳ và kiểm toán**.
8. Xử lý bằng chứng thiếu, lỗi thời, mâu thuẫn hoặc không chứng minh được một tuyên bố; đưa ra kết luận có giới hạn thay vì “PASS” giả.
9. Áp dụng mô hình bằng chứng cho nền tảng học trực tuyến qua tình huống kiểm tra một SDK phân tích tùy chọn và quy trình xóa dữ liệu xuyên service.

## 1. Tình huống mở đầu: có tài liệu nhưng chưa chắc tuân thủ

Một nền tảng học trực tuyến chuẩn bị đánh giá khả năng tuân thủ privacy. Nhóm dự án đưa ra các tệp:

- Chính sách quyền riêng tư đã được lãnh đạo ký.
- Ảnh chụp một màn hình có công tắc “Không cho phép phân tích hành vi”.
- Một bản vẽ hệ thống cho thấy dữ liệu đi từ Web sang Analytics Service.
- File Excel ghi “Consent: Implemented”.
- Ticket “Đã xử lý yêu cầu xóa dữ liệu”.
- Hợp đồng của nhà cung cấp analytics.

Đây có thể là **những đầu mối bằng chứng**, nhưng chưa đủ để trả lời:

- Nội dung thông báo có đúng với **phiên bản tính năng đang chạy** không?
- Công tắc từ chối có ngăn SDK gửi sự kiện **trước và sau khi lựa chọn đổi** không?
- File Excel được cập nhật khi nào và có phản ánh đường xử lý mới không?
- Ticket xóa có bao gồm cache, warehouse, vendor và dữ liệu dẫn xuất thuộc phạm vi không?
- Bản hợp đồng có được thực hiện thực tế hay vendor vẫn giữ dữ liệu ngoài điều kiện đã thống nhất?
- Những kiểm soát nào đã được thử nghiệm, với mẫu nào, trên môi trường nào?
- Có sự cố, ngoại lệ hoặc thay đổi sau lần đánh giá trước không?

**Một chính sách nêu yêu cầu; bằng chứng có chất lượng cho thấy yêu cầu đó đã được triển khai và có hiệu lực trong phạm vi được đánh giá.** Cả hai đều cần, nhưng không thể dùng thay thế cho nhau.

> **Nguyên tắc trung tâm:** Không hỏi “Chúng ta đã có tài liệu về điều này chưa?” mà hỏi **“Tuyên bố cần chứng minh là gì, bằng chứng nào hỗ trợ trực tiếp cho tuyên bố đó, trong phạm vi và thời gian nào, và còn giới hạn gì?”**

## 2. Các khái niệm nền tảng cần phân biệt

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Requirement — Yêu cầu** | Điều bắt buộc hoặc tiêu chí phải đáp ứng theo luật, hợp đồng, chính sách/chuẩn áp dụng | Người dùng được thông tin phù hợp về mục đích xử lý trước khi đưa ra lựa chọn khi điều kiện yêu cầu. |
| **Policy — Chính sách** | Quy tắc quản trị do tổ chức ban hành để đáp ứng yêu cầu và mục tiêu | Chính sách không gửi sự kiện phân tích tùy chọn trước khi đủ điều kiện. |
| **Standard / Procedure** | Cách triển khai cụ thể, tiêu chuẩn cấu hình hoặc quy trình | SDK phải được chặn trước khi quyết định, consent được đọc từ nguồn đáng tin. |
| **Control — Biện pháp kiểm soát** | Cơ chế tổ chức hoặc kỹ thuật phòng ngừa, phát hiện hay khắc phục | Policy gate tại API, consumer, SDK; kiểm tra tự động. |
| **Control objective — Mục tiêu kiểm soát** | Kết quả cần bảo đảm | Không có event thuộc mục đích tùy chọn rời thiết bị khi chưa đủ điều kiện. |
| **Evidence — Bằng chứng** | Thông tin có thể kiểm tra hỗ trợ một nhận định | Network test, policy revision, audit metadata, cấu hình production và đối soát. |
| **Assessment — Đánh giá** | Kiểm tra bằng chứng so với tiêu chí, nêu kết quả và giới hạn | Test trên Web và Mobile, kiểm chứng các đường SDK đã biết. |
| **Finding — Phát hiện** | Khoảng trống, sai lệch hoặc điều chưa đủ chứng cứ | Consumer batch không kiểm tra consent sau khi rút. |
| **Remediation — Khắc phục** | Công việc có owner, deadline, tiêu chí xác minh lại | Bổ sung kiểm tra ở worker, test replay và đối soát. |
| **Compliance conclusion — Kết luận** | Nhận định được giới hạn theo phạm vi, thời điểm và luật/chuẩn áp dụng | “Trong phạm vi luồng SDK v3 đã kiểm thử, các trường hợp DENY/WITHDRAW không phát sự kiện analytics tùy chọn.” |

Một **audit log** có thể tạo ra dữ liệu bằng chứng, nhưng không phải mọi dòng log đều là bằng chứng có thể dùng để kết luận. Một **chứng chỉ kiểm toán** cũng không tự chứng minh mọi hoạt động xử lý mới phát sinh sau thời điểm chứng nhận đã được kiểm soát.

### 2.1. Ba tầng câu hỏi

1. **Quy định:** Tổ chức cần đáp ứng yêu cầu gì?
2. **Thiết kế và vận hành:** Kiểm soát nào sẽ đáp ứng và có đang hoạt động không?
3. **Chứng minh:** Bằng chứng nào cho phép người đánh giá độc lập kiểm tra kết quả trong phạm vi cụ thể?

Nếu thiếu bất kỳ tầng nào, hồ sơ tuân thủ có thể trở thành tập hợp giấy tờ rời rạc.

## 3. Tư duy “tuyên bố → bằng chứng” thay vì “tệp → checklist”

Một lỗi thường gặp là tập trung xây kho chứa tài liệu rồi đánh dấu mỗi mục `PASS` khi có tệp đính kèm. Cách làm tốt hơn bắt đầu từ **tuyên bố cần chứng minh**.

### 3.1. Viết tuyên bố có thể kiểm tra

**Mơ hồ:** “Hệ thống đáp ứng quyền xóa dữ liệu”.

**Cụ thể hơn:** “Đối với yêu cầu xóa đã được chấp thuận trong phạm vi dữ liệu học tập, các task bắt buộc ở Learning DB, Search Index, Warehouse và nhà xử lý liên quan phải có kết quả hoặc ngoại lệ được xem xét; phản hồi không được tuyên bố hoàn tất vượt quá bằng chứng thực tế”.

**Mơ hồ:** “Chúng tôi bảo vệ dữ liệu theo thiết kế”.

**Cụ thể hơn:** “Mọi thay đổi event schema bổ sung trường cá nhân cho consumer ngoài service cần có data contract review, purpose mapping và kiểm thử trước khi phát hành”.

### 3.2. Mẫu chuỗi kiểm chứng

~~~mermaid
flowchart LR
    R["Requirement<br/>theo luật/chính sách"] --> P["Policy / Standard<br/>phiên bản có hiệu lực"]
    P --> O["Control Objective<br/>kết quả cần đạt"]
    O --> C["Control Implementation<br/>quy trình, code, cấu hình"]
    C --> E["Evidence<br/>test, log, quyết định, đối soát"]
    E --> A["Assessment<br/>phạm vi, thời gian, phương pháp"]
    A --> F{"Kết luận theo<br/>tiêu chí?"}
    F -->|"Đạt trong phạm vi"| G["Finding / Attestation<br/>có giới hạn"]
    F -->|"Chưa đủ hoặc sai lệch"| H["Gap / Risk / Remediation"]
    H --> C
    G --> M["Giám sát và review<br/>khi điều kiện thay đổi"]
    M --> E
~~~

Không phải mọi yêu cầu đều có bằng chứng tự động. Có việc cần **hồ sơ quyết định của người có thẩm quyền**, phỏng vấn, kiểm tra mẫu hoặc tài liệu xác nhận. Mục tiêu là chọn chứng cứ **phù hợp với nhận định**, không bắt mọi hoạt động dùng cùng một loại log.

### 3.3. Một tệp có thể hỗ trợ nhiều yêu cầu, nhưng không được chứng minh quá mức

Ví dụ một báo cáo penetration test có thể hỗ trợ kiểm soát truy cập trái phép. Nó **không** tự chứng minh dữ liệu được thu tối thiểu, mục đích hợp lệ hoặc mọi quyền của cá nhân đã được giải quyết.

## 4. Phạm vi và thời điểm là một phần của bằng chứng

Một tuyên bố tuân thủ không có phạm vi rất dễ sai.

Bằng chứng cần nêu:

| Chiều phạm vi | Câu hỏi kiểm tra |
| --- | --- |
| **Pháp nhân/vai trò** | Tổ chức nào, vai trò pháp lý nào trong hoạt động xử lý cụ thể? |
| **Quy định** | Luật, hợp đồng, policy hoặc control objective nào được đánh giá? |
| **Mục đích** | Xử lý cho `course_progress`, `marketing_email` hay `optional_analytics`? |
| **Nhóm dữ liệu** | Trường, loại dữ liệu trực tiếp/gián tiếp/dẫn xuất nào? |
| **Chủ thể** | Học viên tự đăng ký, nhân viên khách hàng SaaS, trẻ em hoặc nhóm khác? |
| **Hệ thống** | Web, Mobile, API, broker, batch, warehouse, vendor nào? |
| **Môi trường** | Production, staging, test; cấu hình có tương đồng không? |
| **Thời kỳ** | Trước thay đổi, sau release hay một khoảng liên tục? |
| **Phiên bản** | Policy, notice, schema, SDK, control, vendor contract version nào? |
| **Giới hạn** | Hệ thống/nhóm người dùng nào chưa được kiểm tra hoặc không thể xác nhận? |

### 4.1. Hai ảnh chụp giống nhau chưa chắc cùng giá trị

Một ảnh privacy setting chụp trong staging hai tháng trước có thể chứng minh **giao diện đã từng hiển thị một công tắc**. Nó không chứng minh app production hiện tại đang chặn SDK phân tích.

Một báo cáo test mới nhưng chỉ chạy trên Web không tự bao phủ Android/iOS. Nếu tuyên bố gồm mọi nền tảng, phải có **bằng chứng tương ứng** hoặc nói rõ phần chưa đánh giá.

### 4.2. Snapshot khác bằng chứng trong suốt một giai đoạn

- **Point-in-time:** kiểm soát có mặt tại một thời điểm.
- **Period-of-time:** kiểm soát đã vận hành hiệu quả trong một giai đoạn, thường cần nhiều mẫu, log, giám sát và xử lý ngoại lệ.
- **Change evidence:** khi đổi policy/code/vendor, hệ thống đã review và thử nghiệm lại.

Không lấy một screenshot ngày đầu tháng để suy kết luận “luôn hoạt động suốt cả năm”.

## 5. Khung pháp lý và chính sách: xác định yêu cầu trước khi gom bằng chứng

Trong phạm vi **GDPR**, nguyên tắc accountability tại **Điều 5(2)** yêu cầu bên kiểm soát chịu trách nhiệm và có khả năng chứng minh tuân thủ các nguyên tắc. Các điều khác liên quan có thể gồm Điều 24–25 về trách nhiệm và bảo vệ dữ liệu theo thiết kế, Điều 30 về hồ sơ hoạt động xử lý, Điều 32 về an ninh xử lý, Điều 35 về DPIA và các quyền liên quan. Tuy nhiên, **không có một tệp hoặc một biểu mẫu duy nhất** mặc nhiên chứng minh tuân thủ toàn bộ.

Tại Việt Nam hoặc các thị trường khác, phạm vi, thuật ngữ, quyền và nghĩa vụ phải được xác định theo quy định hiện hành và bối cảnh thực tế; không sao chép điều khoản GDPR rồi gán thành quy định phổ quát.

### 5.1. Các nguồn yêu cầu có thể đồng thời tồn tại

- **Luật và quy định:** nghĩa vụ minh bạch, bảo vệ dữ liệu, thực hiện quyền, điều kiện chia sẻ/chuyển dữ liệu và các nghĩa vụ khác.
- **Hợp đồng:** thỏa thuận xử lý dữ liệu, cam kết với khách hàng, tiêu chuẩn dịch vụ, quyền kiểm toán.
- **Chính sách nội bộ:** danh mục mục đích, chính sách dữ liệu, retention, quyền, incident management.
- **Tiêu chuẩn được tổ chức áp dụng:** ví dụ các thực hành quản lý an toàn thông tin và quản trị privacy.
- **Quyết định kiểm soát rủi ro:** safeguards từ PIA/DPIA, kiến trúc được phê duyệt, yêu cầu riêng cho nhóm dữ liệu nhạy cảm.

### 5.2. Mối quan hệ giữa tài liệu chính sách và hành vi

| Tuyên bố | Bằng chứng chưa đủ | Bằng chứng trực tiếp hơn |
| --- | --- | --- |
| “Chỉ thu dữ liệu cần thiết” | Chính sách ghi `data_minimization=true` | Field inventory, schema allowlist, network/API test, kiểm tra dataset thực tế |
| “Người dùng được rút consent” | Screenshot nút OFF | Event withdrawal, trạng thái authoritative, test consumer/SDK/job sau withdrawal |
| “Dữ liệu có hạn lưu” | Retention policy đã ký | TTL job/config, kết quả dọn, đối soát log/backup và ngoại lệ |
| “Chỉ chia sẻ với vendor được duyệt” | Danh sách vendor cũ | Recipient registry, hợp đồng, outbound network/config và kiểm tra consumer mới |
| “Quyền xóa được xử lý” | Ticket `CLOSED` | Decision scope, task outcome từng đích, vendor confirmation và response record |
| “DPIA đã hoàn tất” | Một file đặt tên `DPIA-final.pdf` | Hồ sơ đánh giá, quyết định, biện pháp, bằng chứng triển khai và review còn hiệu lực |

Một báo cáo tốt nói **đã chứng minh điều gì** và **chưa chứng minh điều gì**.

## 6. Ma trận requirement–control–evidence (RCE)

Đây là xương sống của quản trị bằng chứng.

| ID | Requirement / Control objective | Control | Evidence phù hợp | Chủ sở hữu |
| --- | --- | --- | --- | --- |
| `REQ-01` | Mục đích có định nghĩa và hồ sơ xử lý được duyệt | Purpose registry + review gate | Processing record theo version, quyết định review | Processing Owner / Privacy |
| `REQ-02` | Không thu trường ngoài phạm vi | Schema allowlist + data minimization test | Data contract, test payload, kết quả kiểm tra DB | Engineering / Data Owner |
| `REQ-03` | Thông báo đúng với hoạt động thực tế | Notice versioning + change review | Notice snapshot đã phát hành, review với data map | Product / Privacy |
| `REQ-04` | Consent khi áp dụng được ghi và thực thi | Choice ledger + policy enforcement | Grant/withdraw event metadata, test tại SDK/worker | Consent Owner / Engineering |
| `REQ-05` | Truy cập dữ liệu theo vai trò phù hợp | RBAC/ABAC và audit | Access review, policy tests, xử lý ngoại lệ | Security / Service Owner |
| `REQ-06` | Chia sẻ theo điều kiện được duyệt | Vendor/recipient gate | Data map, contract assessment, outbound test | Processing Owner / Vendor Ops |
| `REQ-07` | Dữ liệu được xóa/giới hạn theo retention | TTL, deletion workflows, backup controls | Job outcome, đối soát, restore test | Data Owner / Operations |
| `REQ-08` | Yêu cầu quyền được xử lý theo phạm vi | Rights workflow + evidence per target | Decision, task outcomes, response record | Privacy Operations |
| `REQ-09` | Rủi ro được đánh giá khi cần | PIA/DPIA screening & treatment | Hồ sơ assessment, control implementation, decision | Processing Owner / Privacy |
| `REQ-10` | Sự cố có điều phối và đánh giá nghĩa vụ | Incident playbook | Incident timeline, decision, notification record nếu áp dụng | Incident Owner / Privacy/Legal |

### 6.1. Chỉ mapping thôi chưa chứng minh control đang hoạt động

Một bảng RCE là **danh mục kỳ vọng**. Mỗi liên kết đến evidence cần có trạng thái:

- `NOT_COLLECTED`: chưa có bằng chứng.
- `COLLECTED`: có đối tượng evidence, chưa xác minh.
- `VALIDATED`: đã kiểm tra nguồn, nội dung và phạm vi.
- `STALE`: có nhưng không còn phù hợp với phiên bản hoặc thời kỳ.
- `INCONCLUSIVE`: đã xem nhưng chưa đủ để kết luận.
- `FAILED`: bằng chứng cho thấy kiểm soát không đáp ứng tiêu chí.
- `EXCEPTION_DOCUMENTED`: có ngoại lệ đã được quản trị; **không có nghĩa tự động tuân thủ**.

### 6.2. Traceability hai chiều

Đi từ **requirement → evidence** để biết có chứng cứ nào. Đi ngược từ **evidence → requirement/control** để biết vì sao phải lưu chứng cứ đó. Nếu một tập log không hỗ trợ yêu cầu nào rõ ràng, nên xem lại mục đích thu thập và retention của nó.

## 7. Bằng chứng thiết kế, triển khai và vận hành: ba mức khác nhau

| Lớp | Câu hỏi | Ví dụ | Điều chưa chứng minh |
| --- | --- | --- | --- |
| **Design evidence** | Đã chọn cách kiểm soát đúng chưa? | Architecture decision record, policy, data map, data contract | Code thực tế làm đúng. |
| **Implementation evidence** | Kiểm soát đã được cài đặt? | Merge request, cấu hình, migration, policy rules, test | Nó vận hành liên tục và hiệu quả trong production. |
| **Operational evidence** | Kiểm soát hoạt động ở hoàn cảnh thực tế? | Runtime test, log metadata, job outcome, monitor, reconcile | Mọi trường hợp chưa thử đều an toàn. |
| **Assessment evidence** | Người đánh giá đã xem gì và kết luận thế nào? | Test plan, mẫu, findings, sign-off có giới hạn | Không có sai lệch ngoài phạm vi. |
| **Remediation evidence** | Sai lệch đã được sửa và kiểm tra lại? | Issue, bản vá, retest, bằng chứng sau sửa | Các hệ thống không liên quan cũng đã sửa. |

### 7.1. Ví dụ: chặn event analytics khi người dùng từ chối

**Design:** tài liệu `analytics-purpose-policy-v2` quy định mục đích và dữ liệu.

**Implementation:** SDK chỉ khởi tạo khi trạng thái hợp lệ; event collector có `policy gate`; worker async kiểm tra lại khi chạy.

**Operation:** network capture cho trạng thái DENY/WITHDRAW, integration test queue cũ, kiểm tra outbound và sample production theo quyền cho phép.

**Assessment:** người đánh giá ghi thiết bị, version, trạng thái lựa chọn, các endpoint được quan sát, phạm vi kiểm tra, kết quả.

Nếu chỉ có **design** và một screenshot UI, không nên kết luận control đã vận hành đầy đủ.

## 8. Đánh giá chất lượng bằng chứng theo bảy câu hỏi

Một đơn vị evidence có thể được chấm theo khung sau, không cần quy thành điểm số máy móc.

### 8.1. Liên quan (relevance)

Bằng chứng có thật sự hỗ trợ tuyên bố không? Kết quả kiểm thử TLS không trực tiếp chứng minh consent đã hợp lệ hoặc dữ liệu được thu tối thiểu.

### 8.2. Đủ phạm vi (completeness/coverage)

Có bao phủ đúng nền tảng, service, vendor, nguồn dữ liệu, tài khoản, thời kỳ và các trường hợp quan trọng không? Chỉ một case GRANT chưa nói gì về DENY/WITHDRAW.

### 8.3. Chính xác (accuracy)

Nguồn ghi và semantics có phản ánh hành động thực tế không? `HTTP 202` chứng minh tiếp nhận theo API, không tự chứng minh xóa hoàn tất.

### 8.4. Nguồn gốc (provenance)

Ai tạo, hệ thống nào ghi, từ môi trường nào, khi nào, bằng công cụ gì? Bằng chứng client tự khai có độ tin cậy khác một transaction commit đã được kiểm chứng.

### 8.5. Toàn vẹn (integrity)

Có thể phát hiện sửa đổi/giả mạo trong phạm vi cần thiết không? Có phân quyền, lịch sử chỉnh sửa, chữ ký hoặc checksum phù hợp không?

### 8.6. Thời điểm và tính còn hiệu lực (timeliness)

Bằng chứng có tương ứng với version, time window và control đang chạy không? Một test trước thay đổi vendor có thể đã lỗi thời.

### 8.7. Tái kiểm chứng được (reproducibility)

Người có thẩm quyền có thể hiểu phương pháp, tìm nguồn gốc và kiểm tra lại không? Một câu “đã test” không có test case, version hoặc kết quả là bằng chứng yếu.

### 8.8. Mẫu đánh giá chất lượng

| Khía cạnh | Tốt hơn | Chưa đủ |
| --- | --- | --- |
| Phạm vi | `Web v4 + Android v6, production config, 3 trạng thái lựa chọn` | “Đã test privacy” |
| Nguồn | ID run, test script/version, hệ thống sinh kết quả | Ảnh không rõ nguồn |
| Kết quả | Assertion, expected/actual, thời điểm, ngoại lệ | “PASS” không có tiêu chí |
| Liên hệ yêu cầu | `REQ-04 → CTRL-07 → EV-115` | File tên `misc-final2.pdf` |
| Kiểm tra lại | Reviewer, ngày, nhận xét giới hạn | Chỉ có người upload |
| Quyền truy cập | Tệp được kiểm soát và loại nội dung thừa | Toàn bộ payload cá nhân nằm trong sheet công khai |

## 9. Evidence register: sổ đăng ký bằng chứng có cấu trúc

Một thư mục tên `audit-2026` chưa đủ để quản lý bằng chứng. Nên có **evidence register** chỉ lưu metadata cần thiết, trỏ đến nguồn có quyền truy cập phù hợp.

### 9.1. Các trường nên cân nhắc

| Trường | Vai trò |
| --- | --- |
| `evidence_id` | Định danh ổn định cho một đơn vị bằng chứng |
| `requirement_ids` / `control_ids` | Liên kết tới những tuyên bố và kiểm soát cần chứng minh |
| `processing_activity_id` / `purpose_id` | Phạm vi xử lý dữ liệu |
| `evidence_type` | Policy, decision, test, config, runtime, reconciliation, vendor confirmation… |
| `source_system` / `source_ref` | Nguồn gốc và đường truy xuất được kiểm soát |
| `produced_at` / `period_start` / `period_end` | Thời điểm tạo và giai đoạn được bao phủ |
| `effective_version` | Phiên bản policy, schema, release hoặc vendor đã kiểm tra |
| `owner` / `reviewer` | Người chịu trách nhiệm cung cấp và người kiểm tra |
| `collection_method` | Tự động, kiểm thử, kiểm toán mẫu, xác nhận của bên thứ ba |
| `scope` | Hệ thống, chủ thể, loại dữ liệu, mục đích, môi trường, ngoại lệ |
| `validation_status` | COLLECTED, VALIDATED, STALE, FAILED… |
| `retention_policy_ref` | Thời hạn lưu, điều kiện xóa/hạn chế |
| `access_classification` | Nhóm có quyền xem và mức nhạy cảm |
| `integrity_ref` | Checksum/chữ ký hoặc cơ chế khác khi phù hợp |

### 9.2. Ví dụ YAML

~~~yaml
evidence_id: EV-PRIVACY-EXAMPLE-115
title: "Kiểm thử SDK sau khi người dùng rút lựa chọn analytics"
requirement_ids:
  - REQ-04
control_ids:
  - CTRL-ANALYTICS-GATE
processing_activity_id: optional_product_analytics
purpose_id: optional_analytics

evidence_type: automated_integration_test
source_system: approved_ci_pipeline
source_ref: restricted-artifacts/test-run-2026-11-30-115

scope:
  environment: production_equivalent_staging
  clients:
    - web_v4
    - android_v6
  states:
    - DENIED
    - WITHDRAWN
  includes_ios: false

collected_at: "2026-11-30T03:00:00Z"
period_start: "2026-11-30T02:30:00Z"
period_end: "2026-11-30T03:00:00Z"

result:
  test_outcome: PASS
  validation_status: VALIDATED
  reviewer_role: privacy_engineering_reviewer
  limitation: "Chưa kiểm tra ứng dụng iOS và cấu hình SDK production thật"

integrity:
  method: approved_artifact_integrity_control
  checksum_ref: restricted-hash-record/115

retention:
  policy_ref: APPROVED_EVIDENCE_RETENTION_REQUIRED
  access_classification: RESTRICTED_INTERNAL
  owner_role: privacy_engineering
~~~

**Dữ liệu minh họa**, không có kết quả test thật. Khi viết kết luận cho evidence này, phải giữ giới hạn **chưa kiểm tra iOS và production runtime**, dù trạng thái kiểm thử staging là PASS.

### 9.3. Tránh tạo bằng chứng thừa

Nếu chính hệ thống CI đã lưu kết quả và có quyền kiểm soát thích hợp, evidence register có thể lưu `source_ref` thay vì sao chép toàn bộ log có dữ liệu cá nhân sang nhiều kho.

## 10. Evidence manifest: gói bằng chứng cho một đợt đánh giá

**Evidence register** quản lý từng bản ghi. **Evidence manifest** tập hợp các bằng chứng liên quan đến **một bộ yêu cầu, một hoạt động xử lý, một thời kỳ và một đợt review**.

~~~json
{
  "manifest_id": "MANIFEST-EXAMPLE-2026Q4",
  "assessment_scope": {
    "processing_activity_id": "optional_product_analytics",
    "services": ["web_sdk", "event_collector", "analytics_worker"],
    "period": "2026-10-01/2026-11-30",
    "jurisdiction_review": "scope_determined_by_legal_team"
  },
  "requirements": [
    {
      "id": "REQ-01",
      "control": "purpose_registry_review",
      "evidence_ids": ["EV-001", "EV-002"],
      "assessment": "VALIDATED"
    },
    {
      "id": "REQ-04",
      "control": "choice_enforcement",
      "evidence_ids": ["EV-115"],
      "assessment": "PARTIALLY_VALIDATED",
      "open_gap": "iOS và kiểm tra production chưa được hoàn tất"
    },
    {
      "id": "REQ-06",
      "control": "vendor_sharing_boundary",
      "evidence_ids": ["EV-201"],
      "assessment": "INCONCLUSIVE",
      "open_gap": "Đang chờ xác minh cấu hình nhà cung cấp"
    }
  ],
  "overall_conclusion": "NOT_READY_FOR_UNQUALIFIED_ATTESTATION",
  "approved_by": null
}
~~~

Một manifest không nên hiển thị `PASS` tổng thể nếu một kiểm soát bắt buộc vẫn `INCONCLUSIVE`. Trạng thái gói bằng chứng chỉ mô tả **mức có thể kết luận**, không thay người có thẩm quyền quyết định theo luật và policy.

## 11. Bằng chứng cho mục đích, căn cứ và tối thiểu hóa dữ liệu

### 11.1. Bằng chứng mục đích

Có thể cần:

- Purpose register mô tả mục đích cụ thể, đối tượng, hoạt động, nhóm dữ liệu và bên nhận.
- Bản ghi quyết định về căn cứ/điều kiện xử lý theo luật áp dụng.
- Phiên bản phê duyệt, người có thẩm quyền, ngày hiệu lực và lý do.
- Mối liên hệ giữa mục đích và data contract/SDK/consumer đang triển khai.
- Change review khi mở rộng mục đích hoặc tái sử dụng dữ liệu.

**Không đủ:** cột `purpose="service improvement"` xuất hiện trong log. Một nhãn kỹ thuật có thể không mô tả đủ hoạt động hoặc chứng minh được điều kiện xử lý.

### 11.2. Bằng chứng tối thiểu hóa

Hãy so sánh ba nguồn:

1. **Need:** dữ liệu nào thật sự cần cho chức năng/mục đích?
2. **Declared:** schema và notice nói gì?
3. **Observed:** request, event, DB, log và vendor thực sự nhận gì?

| Bằng chứng | Điều hỗ trợ |
| --- | --- |
| Field-level data inventory | Biết những trường đang có, mức độ chi tiết và mục đích |
| Data contract với allowlist | Chặn trường không được duyệt trong API/event |
| Contract/schema regression test | Phát hiện thêm trường nhạy cảm bất ngờ |
| Network trace có che dữ liệu cá nhân | Xác nhận payload outbound tại thời điểm kiểm tra |
| Storage sample có phân quyền | Kiểm tra dữ liệu thực tế tại nguồn/đích |
| Change request review | Xác nhận thêm trường đã được đánh giá trước khi phát hành |

Nếu hệ thống thu GPS để xác định múi giờ, evidence phải giúp xem **vì sao GPS là cần thiết**, có phương án ít xâm phạm hơn hay không. Một bài test chứng minh GPS được mã hóa không trả lời câu hỏi tính cần thiết.

### 11.3. Dữ liệu dẫn xuất

Một `learner_ref` đã hash hoặc profile gợi ý vẫn có thể liên kết lại với cá nhân. Đánh giá evidence phải xem nguồn, phép biến đổi, quyền truy cập và khả năng nhận diện lại, **không tin tên nhãn “anonymous” tự động**.

## 12. Bằng chứng cho thông báo minh bạch và lựa chọn/consent

Các mục tiêu liên quan:

- Người dùng được cung cấp thông tin cần thiết theo điều kiện áp dụng.
- Mục đích và nhóm dữ liệu hiển thị tương ứng với hành vi thực tế.
- Sự đồng ý, nếu dùng làm căn cứ, được thu theo điều kiện hợp lệ và phạm vi cụ thể.
- Rút lại hoặc thay đổi lựa chọn có hiệu lực tại những điểm xử lý liên quan.

### 12.1. Chỉ có bản notice hiện tại là chưa đủ

Để đánh giá một quyết định trong quá khứ, có thể cần:

| Bằng chứng | Mục đích |
| --- | --- |
| Notice registry theo version, locale và thời gian hiệu lực | Biết người dùng đã có thể thấy nội dung gì ở thời điểm đó |
| Purpose register tương ứng | Đối chiếu nội dung hiển thị với mục đích đã duyệt |
| Choice event ledger | Biết lựa chọn, mục đích, phiên bản và thời gian server |
| UI/UX test theo trạng thái GRANT/DENY/WITHDRAW | Kiểm tra tính dễ hiểu và đường thay đổi |
| Enforcement test tại SDK/API/consumer | Kiểm tra lựa chọn thực sự chặn xử lý khi cần |
| Vendor/queue reconciliation | Xác minh luồng bất đồng bộ và bên nhận được xử lý |
| Review thay đổi notice/purpose | Tránh tự mở rộng grant cũ sang phạm vi mới |

**Không đủ:** chỉ lưu `consent=true` không có mục đích, phiên bản, nguồn và thời gian.

### 12.2. Bằng chứng về rút lại cần có hai lớp

**Quyết định:** đã ghi nhận `WITHDRAW` có hiệu lực cho đúng `purpose_id`.

**Thực thi:** các đường xử lý phụ thuộc consent đã ngừng hoặc được xử lý theo điều kiện tương ứng, kể cả SDK đang mở, queue cũ, batch job và nhà cung cấp.

Một bản ghi lựa chọn `WITHDRAWN` không tự chứng minh vendor đã dừng truyền/nhận dữ liệu. Một ticket gửi tới vendor chưa chứng minh họ đã áp dụng.

## 13. Bằng chứng cho quyền của chủ thể dữ liệu

Bằng chứng xử lý quyền là một **phần** của hồ sơ tuân thủ tổng thể, có tính chất riêng vì thường liên kết trực tiếp với một cá nhân.

### 13.1. Chuỗi chứng minh

~~~mermaid
flowchart TD
    A["Privacy request<br/>đã tiếp nhận"] --> B["Xác minh tư cách<br/>mức cần thiết"]
    B --> C["Quyết định: quyền, phạm vi,<br/>ngoại lệ và người duyệt"]
    C --> D["Data map / scope<br/>liệt kê đích xử lý"]
    D --> E["Task ở DB, cache,<br/>warehouse, vendor"]
    E --> F["Outcome từng đích:<br/>APPLIED, ERROR, EXCEPTION..."]
    F --> G{"Đã đối soát<br/>đủ phạm vi?"}
    G -->|"Chưa"| H["Retry, điều tra,<br/>theo dõi nhiệm vụ mở"]
    H --> F
    G -->|"Đủ / có kết luận phù hợp"| I["Response review<br/>phù hợp bằng chứng"]
    I --> J["Phản hồi đúng người<br/>và retention hồ sơ"]
~~~

### 13.2. Những trạng thái không được nhập nhằng

| Trạng thái | Có thể nói gì? | Không thể mặc nhiên nói gì? |
| --- | --- | --- |
| `RECEIVED` | Đã nhận yêu cầu | Đã xác minh và giải quyết |
| `DECISION_APPROVED` | Phạm vi/cách xử lý đã được phê duyệt | Các service đã thực hiện |
| `DISPATCHED` | Đã gửi task | Bên nhận đã làm |
| `ACCEPTED` | Bên nhận đã nhận theo semantics API | Dữ liệu đã sửa/xóa |
| `APPLIED` | Đã thực hiện tại một đích theo hợp đồng | Toàn bộ hệ thống đã xong |
| `VERIFIED` | Kết quả ở phạm vi đích được xác minh | Không còn bất cứ bản sao ở mọi nơi |
| `EXCEPTION_APPROVED` | Có ngoại lệ được đánh giá | Mọi xử lý tiếp theo đều hợp lệ |
| `RESPONSE_SENT` | Đã gửi nội dung phản hồi | Người nhận đã đọc, hoặc nội dung đó chính xác nếu chưa đối soát |

### 13.3. Giảm dữ liệu trong hồ sơ quyền

Không cần lưu bản sao toàn bộ dữ liệu người học trong mọi ticket. Một `evidence_ref` có thể trỏ tới nguồn có quyền giới hạn. Khi xác minh tư cách, ưu tiên lưu phương thức/trạng thái phù hợp thay vì giữ ảnh giấy tờ nếu không cần.

Kết quả đánh giá cuối cùng phải **giới hạn theo quyền, luật, khoảng thời gian và đích được kiểm tra**, tránh câu “đã xóa toàn bộ mọi nơi” khi còn task đang chờ.

## 14. Bằng chứng cho retention, xóa và khả năng phục hồi

Một chính sách ghi “giữ dữ liệu 12 tháng” chưa đủ nếu có một kho warehouse không dọn hoặc backup vẫn được dùng để khôi phục bản ghi đã xóa theo yêu cầu hợp lệ.

### 14.1. Bằng chứng ở các tầng

| Tầng | Bằng chứng có thể kiểm tra | Giới hạn |
| --- | --- | --- |
| **Chính sách** | Retention schedule theo mục đích, loại dữ liệu, nghĩa vụ và ngoại lệ | Chưa chứng minh job hoạt động |
| **Cấu hình** | TTL/index lifecycle, partitioning, archive rules | Chưa chứng minh đã áp dụng tới mọi dataset |
| **Thực thi** | Job run, số lượng/loại bản ghi, commit, lỗi và retry | “Delete succeeded” chỉ ở đích cụ thể |
| **Đối soát** | Kiểm tra bản ghi quá hạn, dataset dẫn xuất, search/cache | Cần phạm vi/tiêu chí truy vấn rõ |
| **Nhà cung cấp** | Hợp đồng, yêu cầu và xác nhận kết quả | Vendor accepted khác applied |
| **Backup/restore** | Backup retention, kịch bản restore và replay trạng thái quyền | Không tự khẳng định mọi byte đã bị xóa ngay |

### 14.2. Đừng biến bằng chứng xóa thành bản sao dữ liệu cần xóa

Một cách kém an toàn là lưu toàn bộ bản ghi trước khi xóa vào audit log vĩnh viễn “để chứng minh”. Bằng chứng phù hợp hơn thường là:

- `task_id` và `scope_ref`.
- Các nhóm dữ liệu, nguồn/đích và tiêu chí được phê duyệt.
- Bằng chứng transaction/operation ID.
- Kết quả và ngoại lệ/zero-match explanation.
- Thời điểm commit và người/hệ thống thực hiện.
- Tham chiếu đến kiểm tra đối soát có phân quyền.

Dữ liệu cá nhân có thể vẫn xuất hiện trong evidence khi thật sự cần, nhưng phải có mục đích, giới hạn lưu và bảo vệ thích hợp.

### 14.3. Thận trọng với bằng chứng khôi phục

Backup có thể chứa trạng thái `GRANTED` cũ hoặc dữ liệu đã được xóa tại DB hoạt động. Evidence cần xác nhận **quy trình phục hồi sẽ không tái mở xử lý trái phạm vi còn hiệu lực**, ví dụ replay những thay đổi quyền sau snapshot hoặc cơ chế tương đương.

## 15. Bằng chứng cho bên nhận dữ liệu và nhà cung cấp

Có hợp đồng với nhà cung cấp là cần thiết trong nhiều tình huống, nhưng không chứng minh toàn bộ luồng chia sẻ đã tuân thủ.

### 15.1. Danh mục cần truy vết

- Tên/định danh nhà cung cấp và **vai trò xử lý thực tế**.
- Mục đích, nhóm dữ liệu, nguồn gửi, bên nhận, vùng xử lý và nhà thầu phụ trong phạm vi áp dụng.
- Điều khoản hợp đồng/điều kiện chia sẻ, biện pháp bảo vệ và chủ sở hữu quan hệ.
- Data contract, outbound network/config, event schema thực tế.
- Cơ chế thực hiện yêu cầu quyền và dừng xử lý theo chỉ dẫn.
- Retention, xóa, export và báo cáo sự cố.
- Thay đổi dịch vụ/vendor được xem xét trước khi phát hành.
- Kiểm soát thông tin trong các kết quả vendor assessment, không trao quyền xem tùy ý.

### 15.2. So sánh bằng chứng

| Tuyên bố | Bằng chứng yếu nếu dùng riêng | Bằng chứng bổ sung phù hợp |
| --- | --- | --- |
| “Chỉ có vendor A nhận analytics” | Vendor list của năm trước | Recipient registry, SDK config, egress test và consumer mapping |
| “Vendor không dùng dữ liệu ngoài mục đích” | Brochure của vendor | Thỏa thuận, cấu hình và cơ chế kiểm tra/đối soát có thể thực hiện |
| “Có thể dừng gửi dữ liệu” | Nút tắt trên ứng dụng | Test outbound sau withdrawal, test queued messages |
| “Vendor đã xóa dữ liệu” | Email “request received” | Xác nhận `APPLIED`/bằng chứng phù hợp trong phạm vi và điều kiện hợp đồng |
| “Hợp đồng luôn có hiệu lực” | Bản PDF không ghi phiên bản | Registry hiệu lực, thay đổi hợp đồng, thời điểm, các bên liên quan |

Không mặc định vendor có quyền quyết định mọi mục đích chỉ vì dữ liệu nằm trên hạ tầng của họ. Vai trò pháp lý phải được phân tích theo hoạt động, luật và thực tế các bên quyết định xử lý.

## 16. Bằng chứng cho Privacy by Design và đánh giá tác động

Bằng chứng Privacy by Design không nhất thiết là một tài liệu tên “Privacy by Design Approved”. Cần cho thấy quyết định bảo vệ dữ liệu đã ảnh hưởng **cách thiết kế và vận hành**.

### 16.1. Dấu vết một quyết định thiết kế

Ví dụ nhóm muốn lấy GPS để xác định múi giờ người học.

1. **Đề xuất:** mục đích, dữ liệu cần, lợi ích sản phẩm.
2. **Đánh giá tính cần thiết:** có phương án chọn múi giờ thủ công hoặc đọc múi giờ thiết bị không?
3. **Đánh giá rủi ro:** GPS có thể tiết lộ lịch sinh hoạt và địa điểm nhạy cảm.
4. **Quyết định:** chọn phương án ít xâm phạm hơn.
5. **Triển khai:** không xin quyền GPS; không gửi tọa độ qua API/SDK.
6. **Kiểm chứng:** test permission, network và schema thực tế.
7. **Vận hành:** khi thêm tính năng vị trí mới, kích hoạt review.

Một chuỗi quyết định như vậy **mạnh hơn** việc chỉ đính kèm chính sách “chúng tôi tối thiểu hóa dữ liệu”.

### 16.2. PIA/DPIA và bằng chứng thực thi biện pháp

| Phần đánh giá | Bằng chứng |
| --- | --- |
| Phạm vi xử lý | Data flow, nhóm người dùng, dữ liệu và mục đích |
| Đánh giá cần thiết/tương xứng | Phương án thay thế, lý do chọn thiết kế |
| Kịch bản rủi ro | Tác động với quyền/lợi ích của chủ thể, likelihood/severity có lý do |
| Biện pháp | Control ID, owner, thiết kế và trạng thái |
| Hiệu quả biện pháp | Test, cấu hình, vận hành, đối soát |
| Rủi ro còn lại | Cách chấm, bất định và người có thẩm quyền |
| Quyết định | Trạng thái, điều kiện, thủ tục bắt buộc khi luật yêu cầu |
| Review lại | Trigger khi dữ liệu, vendor, mục đích hoặc quy mô thay đổi |

Một biểu mẫu DPIA hoàn tất **không tự chứng minh** các biện pháp đã được triển khai. Risk register phải phân biệt `PLANNED`, `IMPLEMENTED`, `TESTED` và `EFFECTIVE`.

## 17. Evidence-as-code: tự động hóa bằng chứng trong SDLC và CI/CD

Một phần kiểm soát privacy có thể được kiểm tra tự động, giúp giảm phụ thuộc vào screenshot làm thủ công.

### 17.1. Những kiểm tra có thể tự động hóa

- Không có trường nằm ngoài allowlist trong payload event/API.
- SDK tùy chọn không phát event khi trạng thái `DENIED` hoặc `WITHDRAWN`.
- Policy gate hoạt động trước khi worker xử lý job.
- API data export chỉ trả dữ liệu thuộc đúng chủ thể theo quyền.
- Data access policy không cấp quyền quá rộng.
- Repository có mapping `purpose_id` và chủ owner cho data processing mới.
- Retention job có cấu hình và kết quả chạy được theo dõi.
- Thay đổi schema có ticket review khi thêm dữ liệu cá nhân.
- Task quyền dữ liệu không được đánh dấu hoàn tất nếu các đích bắt buộc còn mở.
- Đường restore test không làm sống lại trạng thái consent đã rút.

### 17.2. Luồng bằng chứng tự động

~~~mermaid
sequenceDiagram
    participant DEV as Developer
    participant PR as Pull Request / CI
    participant REG as Purpose + Control Registry
    participant TEST as Privacy Tests
    participant ART as Evidence Registry
    participant RV as Reviewer
    participant REL as Release Gate

    DEV->>PR: Đề xuất thay đổi schema/SDK/service
    PR->>REG: Lấy yêu cầu và version áp dụng
    REG-->>PR: Control IDs + test conditions
    PR->>TEST: Chạy schema, choice và rights tests
    TEST-->>PR: Kết quả + môi trường + phiên bản
    PR->>ART: Đăng ký artifact và evidence metadata
    ART-->>RV: Link bằng chứng, phạm vi, giới hạn
    RV->>RV: Đánh giá kết quả và phần cần review thủ công
    RV-->>REL: Approved / Blocked / Additional review
    REL-->>DEV: Phản hồi theo policy và nghĩa vụ áp dụng
~~~

### 17.3. Gắn test với control objective

~~~yaml
control_id: CTRL-OPTIONAL-ANALYTICS
objective: "Không gửi dữ liệu tùy chọn khi thiếu điều kiện xử lý"

implementation:
  services:
    - web_sdk
    - event_collector
    - analytics_worker
  policy_ref: APPROVED_PURPOSE_POLICY_REQUIRED

tests:
  - id: PRIV-TEST-01
    scenario: no_valid_consent_before_sdk_init
    expected: no_optional_outbound_event
  - id: PRIV-TEST-02
    scenario: withdrawn_consent_before_async_processing
    expected: skip_optional_processing
  - id: PRIV-TEST-03
    scenario: old_grant_event_replayed_after_withdrawal
    expected: newer_revision_not_overwritten

evidence:
  capture:
    - build_version
    - test_version
    - environment
    - evaluated_policy_version
    - expected_and_actual_outcome
    - artifact_reference
  prohibited_in_shared_log:
    - raw_access_token
    - real_personal_profile_payload
    - raw_identity_document

release:
  automated_gate: required
  manual_privacy_review: required_on_material_change
~~~

Đây là một cấu trúc minh họa, không có nghĩa test tự động có thể thay thế đánh giá pháp lý hoặc PIA/DPIA trong những trường hợp cần.

### 17.4. Không chạy kiểm thử bằng dữ liệu cá nhân thật khi không cần

Ưu tiên dữ liệu tổng hợp/giả lập và môi trường an toàn. Nếu cần đánh giá production, dùng phương pháp tối thiểu hóa kết quả, phân quyền, che trường hoặc kiểm tra tổng hợp có thể chứng minh đủ yêu cầu. Không xuất toàn bộ lịch sử cá nhân vào artifact CI.

## 18. Evidence ở production: quan sát nhưng không tạo kho giám sát người dùng

**Operational evidence** mạnh khi phản ánh hệ thống đang chạy, nhưng việc thu telemetry có thể trở thành một hoạt động xử lý dữ liệu mới.

### 18.1. Tách lớp dữ liệu

| Lớp | Ví dụ | Quản trị |
| --- | --- | --- |
| Telemetry vận hành | Trace ID, service, lỗi, latency, outcome | Hạn trường, hạn lưu, quyền kỹ thuật |
| Privacy audit metadata | Purpose ID, control ID, decision outcome, policy revision | Hạn quyền privacy/security, lưu theo nhu cầu |
| Dữ liệu nghiệp vụ | Hồ sơ học, email, điểm, tiến độ | Quyền nghiệp vụ và vòng đời dữ liệu riêng |
| Bằng chứng quyền dữ liệu | Task, trạng thái, response, ngoại lệ | Nhóm xử lý quyền, lưu tối thiểu |
| Hồ sơ đánh giá/rủi ro | Findings, policy version, bằng chứng chọn lọc | Quyền quản trị/kiểm toán, hạn lưu phù hợp |

Không tạo một dashboard chung mà người không có nhiệm vụ có thể truy ra “mọi bài học, mọi lựa chọn và mọi yêu cầu quyền của người A”.

### 18.2. Ví dụ audit metadata phù hợp

~~~json
{
  "audit_event_id": "AUD-EXAMPLE-901",
  "processing_activity_id": "optional_product_analytics",
  "purpose_id": "optional_analytics",
  "control_id": "CTRL-OPTIONAL-ANALYTICS",
  "service": "analytics-worker",
  "decision": "SKIP",
  "reason_code": "NO_VALID_CHOICE",
  "policy_version": "2026.11",
  "source_event_ref": "EVT-EXAMPLE-22",
  "recorded_at": "2026-11-30T03:10:00Z",
  "subject_linkage": "RESTRICTED_EXTERNAL_LOOKUP"
}
~~~

Ví dụ **không chứa email, token hoặc payload học tập**. Khi một audit cần nối tới cá nhân, phép nối phải có quyền và mục đích cụ thể; mã giả danh vẫn có thể là dữ liệu cá nhân khi liên kết lại được.

### 18.3. Bằng chứng “không có sự kiện” đòi phương pháp

“Chúng tôi không tìm thấy event outbound” là tuyên bố yếu nếu hệ thống log có thể bị thiếu hoặc chỉ giám sát một endpoint. Muốn khẳng định mạnh hơn, cần biết:

- Tất cả đường gửi dữ liệu trong phạm vi là những đường nào?
- Công cụ đo có quan sát được và được bật ở những điểm đó không?
- Có thử nghiệm đối chứng cho thấy khi phát sự kiện hợp lệ thì giám sát thực sự ghi nhận không?
- Có vùng mù từ SDK offline, retry, vendor hoặc kênh khác không?
- Khoảng thời gian và cấu hình monitoring nào đã dùng?
- Có lỗi ingest hoặc sampling khiến sự kiện không xuất hiện không?

Kết luận phải giới hạn theo **độ phủ quan sát đã chứng minh**, không lấy “zero logs” làm bằng chứng tuyệt đối “zero processing”.

## 19. Kiểm toán mẫu: kiểm soát hoạt động liên tục hay chỉ một lần?

Không phải lúc nào cũng cần soi toàn bộ từng transaction. Kiểm toán có thể dùng **sampling** với phương pháp được ghi lại, kết hợp các phép kiểm tra tự động.

### 19.1. Thiết kế mẫu phù hợp

Cần xác định:

- Tập tổng thể nào được đánh giá, ví dụ các yêu cầu xóa đã đóng trong quý.
- Tiêu chí chọn mẫu, mức độ rủi ro, các trường hợp ngoại lệ.
- Kích thước mẫu và lý do; không tự gán xác suất thống kê nếu không có phương pháp.
- Các nhóm đặc biệt cần kiểm tra: vendor, nhiều khu vực, dữ liệu nhạy cảm, quyền bị từ chối, xử lý bất đồng bộ.
- Kiểm tra toàn bộ các trường hợp rủi ro cao hoặc ngoại lệ nghiêm trọng khi cần.
- Ngày và phiên bản bằng chứng.
- Những khoảng trống không thể suy rộng từ mẫu.

### 19.2. Ví dụ kiểm tra 20 yêu cầu xóa

Giả sử kiểm tra **20 hồ sơ được chọn** từ một giai đoạn; 18 hồ sơ có task outcome đầy đủ, 2 hồ sơ thiếu xác nhận vendor.

**Kết luận phù hợp:** “Trong 20 hồ sơ được kiểm tra, hai hồ sơ thiếu bằng chứng xác nhận vendor; cần điều tra nguyên nhân và đánh giá phạm vi ảnh hưởng”.

**Không phù hợp:** “90% công ty tuân thủ pháp luật” hoặc “toàn bộ yêu cầu xóa đã thành công”. Tỷ lệ `18/20` chỉ là **tỷ lệ trong mẫu theo tiêu chí kiểm tra**. Nó không tự biểu thị trạng thái pháp lý toàn tổ chức hoặc tỷ lệ tổng thể nếu thiết kế mẫu không hỗ trợ suy rộng.

### 19.3. Mẫu nên phát hiện lỗi phân bố không đều

Nếu mọi vendor request thuộc một nhánh hệ thống và mẫu ngẫu nhiên không chọn nhánh này, kiểm toán có thể bỏ sót thiếu sót đáng kể. Hãy phân tầng theo **loại quyền, service, chủ thể dữ liệu hoặc bề mặt rủi ro** khi thích hợp.

## 20. Tính toàn vẹn, chống sửa đổi và chuỗi lưu giữ chứng cứ

Khi bằng chứng được dùng trong kiểm toán, tranh chấp hoặc điều tra, cần bảo đảm người đánh giá biết **nguồn gốc và lịch sử xử lý**.

### 20.1. Các biện pháp có thể áp dụng

1. Phân quyền người tạo, người duyệt, người sửa và người xem.
2. Audit hành động cập nhật/deletion đối với evidence register.
3. Dùng version, checksum, chữ ký hoặc lưu chống chỉnh sửa không hợp lệ khi cần.
4. Gắn timestamp đáng tin cậy, phân biệt mốc phát sinh và mốc ingest.
5. Lưu nguyên nghĩa trạng thái; không sửa `ACCEPTED` thành `APPLIED` chỉ vì đã quá hạn.
6. Quản lý lịch sử người review và thay đổi kết luận.
7. Bảo vệ tệp gốc và đường dẫn truy xuất, tránh URL có token dài hạn.
8. Kiểm tra khả năng đọc lại artifact trước kỳ đánh giá và trước lúc retention kết thúc.

### 20.2. Những giới hạn cần hiểu

- **Hash** giúp phát hiện dữ liệu đã bị sửa so với một mốc được tin cậy; nó không chứng minh nội dung ban đầu đúng.
- **Chữ ký** giúp xác minh nguồn ký và toàn vẹn theo cơ chế, không chứng minh hành động kỹ thuật đã diễn ra nếu nội dung chỉ là “request accepted”.
- **Kho immutable** có thể giảm rủi ro sửa trái phép trong thời hạn đã định, nhưng không mặc nhiên cần **giữ dữ liệu cá nhân vĩnh viễn**.
- **Backup evidence** không thay thế việc giữ chính sách lưu có thời hạn và xử lý quyền/ngoại lệ.
- **Chain of custody** cần khi người kiểm tra phải biết ai đã thu, chuyển, biến đổi hoặc xem một bản chứng cứ; mức độ tùy mục đích và rủi ro.

### 20.3. Sửa một bằng chứng sai

Nếu phát hiện file có metadata sai, nên tạo **phiên bản đính chính** kèm người sửa, lý do và liên kết với bản cũ theo quy trình phù hợp. Không âm thầm ghi đè rồi khẳng định lịch sử chưa từng tồn tại.

## 21. Retention và quyền riêng tư của chính hệ thống bằng chứng

Hồ sơ compliance có thể chứa dữ liệu cá nhân: thông tin người khiếu nại, lịch sử consent, chứng cứ thao tác, log IP, báo cáo sự cố hoặc định danh nhân viên. Đây không phải khu vực “ngoài phạm vi privacy”.

### 21.1. Chính sách lưu theo loại bằng chứng

| Nhóm evidence | Yêu cầu quản trị | Tránh |
| --- | --- | --- |
| Policy/standard đã phê duyệt | Version và thời gian hiệu lực để tái lập quyết định | Xóa hết bản lịch sử rồi không biết tiêu chí cũ |
| Consent/choice metadata | Mục đích, version, hành động, thời điểm và retention phù hợp | Lưu vô hạn clickstream/IP/GPS chỉ để chứng minh |
| DSAR/rights request | Bằng chứng xử lý đủ để giải trình và giới hạn dữ liệu | Lưu toàn bộ bản export cá nhân trong ticket mãi mãi |
| CI/CD test artifact | Version, outcome, scope, phương pháp, hạn cần giữ | Lưu token và dữ liệu thật trong public artifact |
| Vendor assessment | Điều kiện, xác nhận, phạm vi và vòng đời hợp đồng | Giữ mọi bản chụp chứa dữ liệu nhân viên vendor không cần |
| Incident evidence | Kênh điều tra, nguồn, quyền, bảo vệ toàn vẹn và nghĩa vụ đặc biệt | Phân phối tài liệu sự cố rộng khắp công ty |
| Audit report/finding | Review, quyết định, sửa sai, thời hạn | Dùng log kiểm toán làm kho phân tích hành vi mới |

Không đặt một thời hạn cố định cho mọi loại bằng chứng nếu chưa đánh giá luật, loại quyền, mục đích và yêu cầu hợp đồng. Phải xác định chính sách **có thể thực hiện trong thực tế** ở DB, object storage, cloud, log và backup.

### 21.2. Retention không đồng nghĩa xóa trước khi đủ khả năng giải trình

Có những hồ sơ cần giữ một thời gian để chứng minh cách tổ chức xử lý và đáp ứng nghĩa vụ. Nhưng việc giữ phải **tương xứng, có căn cứ và có điểm kết thúc**; có thể giữ kết luận tối thiểu lâu hơn một tài liệu xác minh nhạy cảm nếu cần và hợp lệ.

### 21.3. Least privilege cho người kiểm toán

Một auditor có thể cần xem rằng `DSAR-241` đã được xử lý đúng phạm vi; không mặc nhiên cần truy cập toàn bộ hồ sơ học và ảnh giấy tờ của người gửi yêu cầu. Thiết kế **evidence reference và redacted view** giúp tách kết luận khỏi dữ liệu gốc.

## 22. Vai trò và RACI trong quản trị bằng chứng

Một công việc có thể có nhiều người thực hiện, nhưng cần người **chịu trách nhiệm cuối cùng cho đầu ra**.

| Công việc | A gợi ý | R gợi ý | C/I |
| --- | --- | --- | --- |
| Xác định yêu cầu và tiêu chí tuân thủ | Processing/Compliance Owner | Privacy + Legal | Product, DPO nếu áp dụng |
| Liên kết yêu cầu với control | Control Owner | Privacy + Engineering | Security, Data Owner |
| Thu evidence kỹ thuật | Service/Engineering Owner | Engineering/Operations | Privacy, Security |
| Thu evidence về consent/notice | Privacy Operations Owner | Product + Consent Team | Legal, Engineering |
| Thu evidence vendor | Vendor Relationship Owner | Procurement/Vendor Operations | Privacy, Legal, Security |
| Đối soát evidence quyền dữ liệu | Rights Operations Owner | Privacy + Service Owners | Legal, DPO khi áp dụng |
| Kiểm tra chất lượng/độc lập | Audit/Reviewer Owner | Reviewer được ủy quyền | Các Control Owner |
| Phê duyệt kết luận trong phạm vi | Người có thẩm quyền theo governance | Compliance/Assessment Team | Legal, Privacy, Business Owner |
| Theo dõi finding và khắc phục | Finding/Control Owner | Engineering/Operations/Product phù hợp | Privacy, Audit |
| Xóa/giữ evidence theo chính sách | Evidence Repository Owner | Storage/Operations | Privacy, Legal, Security |

**RACI nội bộ không thay vai trò pháp lý của tổ chức**. Trong khuôn khổ GDPR, DPO có nhiệm vụ tư vấn/giám sát với yêu cầu độc lập tương ứng; không tự giao DPO quyền quyết định mục đích hoặc chấp nhận mọi rủi ro mà DPO phải giám sát.

### 22.1. Xác minh độc lập

Người triển khai kiểm soát có thể là người tạo evidence, nhưng kết luận về tính đầy đủ nên được review bởi người có vai trò phù hợp. Nếu cùng một người viết code, tự sinh log, tự ký `PASS` và không có kiểm tra khác cho hoạt động rủi ro cao, khả năng phát hiện sai lệch bị hạn chế.

### 22.2. Handoff giữa nhóm

Một ticket kiểm toán nên biết: ai cung cấp artifact, ai review, ai có quyền yêu cầu sửa, khi nào kết luận và ai theo dõi finding. Không gửi email mơ hồ “nhờ các bạn gửi bằng chứng privacy” mà không có owner và phạm vi.

## 23. Khoảng trống, ngoại lệ và phát hiện: không che bằng việc “đính kèm thêm”

Một hồ sơ có thể thiếu chứng cứ, có chứng cứ mâu thuẫn hoặc chứng cứ chứng minh control đang thất bại. Chúng không giống nhau.

### 23.1. Phân loại trạng thái

| Trạng thái | Ví dụ | Hành động |
| --- | --- | --- |
| **MISSING** | Không có kết quả test rút consent trên iOS | Xác định owner, bổ sung test hoặc giới hạn kết luận |
| **STALE** | Vendor assessment cũ trước khi đổi nhà thầu phụ | Review lại theo phạm vi thay đổi |
| **INVALID** | File không xác thực được nguồn hoặc checksum không khớp | Điều tra toàn vẹn, thay chứng cứ bằng bản hợp lệ |
| **INCONCLUSIVE** | Test không phát hiện event nhưng công cụ không quan sát đủ đường ra | Bổ sung instrumentation/kiểm tra |
| **CONTRADICTORY** | Policy nói không gửi vị trí, network test lại thấy GPS | Xác minh sai lệch và dừng đường xử lý khi cần |
| **CONTROL_FAILED** | Marketing worker vẫn gửi job sau withdrawal | Xử lý sự cố/khắc phục, đánh giá ảnh hưởng |
| **EXCEPTION_REVIEWED** | Có ngoại lệ retention đã được xem xét trong phạm vi phù hợp | Ghi căn cứ, người duyệt, hạn, kiểm soát và theo dõi |
| **REMEDIATION_PENDING** | Patch chưa deploy và chưa retest | Không đánh dấu control effective |
| **REMEDIATION_VERIFIED** | Đã triển khai và xác minh lại trong phạm vi | Cập nhật kết luận có giới hạn |

### 23.2. Không chấp nhận rủi ro để bỏ qua nghĩa vụ pháp lý

Nếu một yêu cầu pháp luật bắt buộc chưa được đáp ứng, một chữ ký `risk accepted` không biến hoạt động thành hợp lệ. Cần thực hiện biện pháp, thay thiết kế, dừng hoạt động hoặc thủ tục cần thiết theo luật và policy.

### 23.3. Tách giải pháp tạm và giải pháp cuối

Một biện pháp khẩn có thể ngừng gửi dữ liệu tới vendor để giảm rủi ro ngay. Sau đó cần:

- Xác định phạm vi dữ liệu đã đi.
- Kiểm tra nghĩa vụ sự cố/quyền.
- Sửa code/cấu hình.
- Retest trên đường hoạt động.
- Đối soát vendor và dữ liệu lịch sử.
- Cập nhật policy, data map, test, risk register và evidence.

Không đóng finding chỉ vì PR đã merge nếu bản production chưa hoạt động như kỳ vọng.

## 24. Phát hành, thay đổi và tự làm mới bằng chứng

Bằng chứng có thể đúng hôm qua nhưng sai hôm nay sau một thay đổi hệ thống.

### 24.1. Những thay đổi nên kích hoạt review

- Thêm mục đích hoặc tái sử dụng dữ liệu cũ.
- Thêm trường, tăng độ chi tiết, mở rộng thời hạn giữ.
- Thêm SDK, event consumer, vendor, vùng xử lý hoặc API export.
- Đổi nguồn consent, quy tắc rút lại hoặc privacy notice.
- Mở dashboard mới, thay phạm vi hồ sơ công khai.
- Thêm mô hình suy luận hoặc quyết định tự động có ảnh hưởng.
- Đổi retention, lưu trữ, backup/restore hoặc nhà xử lý.
- Sự cố, khiếu nại, kiểm soát thất bại, audit finding.
- Thay quy định có liên quan hoặc nghĩa vụ hợp đồng.

### 24.2. Cổng thay đổi có kiểm soát

| Mốc | Câu hỏi cần có bằng chứng |
| --- | --- |
| **Design review** | Mục đích, căn cứ, dữ liệu, bên nhận, privacy risks đã được đánh giá? |
| **Implementation review** | Code/config thể hiện control đã duyệt? |
| **Pre-release test** | Test tương ứng với trạng thái quyền, API, SDK, async và vendor đạt? |
| **Release approval** | Có điểm chặn pháp lý/rủi ro chưa đóng? Người A có đúng thẩm quyền? |
| **Post-release monitoring** | Control có hoạt động ở production, có lỗi/độ trễ không? |
| **Periodic review** | Bằng chứng nào lỗi thời, phát sinh thay đổi hoặc ngoại lệ? |

### 24.3. Chính sách tự động đánh dấu bằng chứng lỗi thời

Một evidence `EV-115` có thể được đánh dấu `STALE` khi phát hiện phiên bản SDK, recipient configuration hoặc policy khác phiên bản đã kiểm tra. Không cần chờ người kiểm toán nhiều tháng sau mới biết.

## 25. Tình huống xuyên suốt: kiểm tra SDK phân tích tùy chọn

### 25.1. Bối cảnh

Nền tảng giả định **LearningHub** có Web, Mobile, Learning API, Analytics Collector, Event Broker, Analytics Warehouse và nhà cung cấp phân tích. Người dùng được phép lựa chọn một mục đích phân tích hành vi tùy chọn theo điều kiện áp dụng.

Chính sách nội bộ nêu:

> “Dữ liệu phân tích tùy chọn chỉ được xử lý khi điều kiện và lựa chọn hợp lệ đã được đáp ứng; người dùng có thể thay đổi lựa chọn và hệ thống phải tôn trọng thay đổi đó”.

### 25.2. Tuyên bố cần chứng minh

| ID | Tuyên bố |
| --- | --- |
| `CLAIM-01` | Purpose và data categories đã được xác định, đánh giá và minh bạch |
| `CLAIM-02` | SDK không gửi event tùy chọn trước khi có điều kiện hợp lệ |
| `CLAIM-03` | Sau DENY/WITHDRAW, những đường xử lý phụ thuộc lựa chọn không tiếp tục thực hiện theo consent đã rút |
| `CLAIM-04` | Vendor chỉ nhận nhóm dữ liệu và mục đích đã được duyệt |
| `CLAIM-05` | Dữ liệu lịch sử/derived data có retention và quyền phù hợp |
| `CLAIM-06` | Các kết quả được kiểm tra trên đúng phiên bản/phạm vi cần đánh giá |

### 25.3. Gói bằng chứng ban đầu

Nhóm dự án cung cấp:

- `EV-01`: notice đang hiển thị trên Web.
- `EV-02`: screenshot của công tắc OFF.
- `EV-03`: một test tự động `GRANT=PASS`.
- `EV-04`: hợp đồng nhà cung cấp.
- `EV-05`: tài liệu ghi “warehouse retained for approved period”.

Kết luận sơ bộ: **chưa đủ**. Các điểm thiếu bao gồm:

1. Không có bằng chứng notice khớp với mọi phiên bản SDK và luồng dữ liệu.
2. Không có test DENY/WITHDRAW hoặc SDK khởi tạo trước lựa chọn.
3. Không kiểm tra event cũ trong queue và consumer sau withdrawal.
4. Không có payload outbound quan sát được khi gửi vendor.
5. Retention mới là tài liệu, chưa có job run/đối soát.
6. Chưa xác định phạm vi Android/iOS, version, môi trường và thay đổi gần nhất.

### 25.4. Thu thập bằng chứng bổ sung

| Yêu cầu | Bằng chứng bổ sung | Kết quả minh họa |
| --- | --- | --- |
| CLAIM-01 | Purpose register + notice snapshot theo version + data map | VALIDATED với Web v4 |
| CLAIM-02 | Network test trước consent và sau DENY trên Web/Android | PASS ở các build đã kiểm tra |
| CLAIM-03 | Test withdrawal, queue retry, SDK buffer và worker policy gate | FAILED: worker xử lý event cũ |
| CLAIM-04 | Data contract + outbound test + vendor config review | PARTIAL: cần kiểm tra một trường metadata mới |
| CLAIM-05 | TTL config + job outcome + warehouse scan + restore test | INCONCLUSIVE: chưa có restore test |
| CLAIM-06 | Evidence manifest nêu version/môi trường/phạm vi | PARTIAL: iOS chưa được kiểm thử |

### 25.5. Quyết định quản trị có trách nhiệm

Không thể phát biểu “LearningHub đã tuân thủ mọi yêu cầu phân tích” khi `CLAIM-03` có control thất bại, `CLAIM-04/05` chưa được xác minh và `CLAIM-06` thiếu nền tảng iOS.

Hướng xử lý:

1. Điều tra dữ liệu đã được xử lý sau khi người dùng rút lại và đánh giá nghĩa vụ liên quan.
2. Chặn/hoãn hoạt động tùy chọn bị ảnh hưởng khi điều kiện xử lý không được bảo đảm.
3. Sửa `analytics-worker` để kiểm tra choice state khi thực hiện và xử lý revision/replay.
4. Thu hẹp payload và xác minh cấu hình vendor.
5. Test warehouse retention, quyền dữ liệu và restore.
6. Hoàn thiện bằng chứng trên những nền tảng thuộc phạm vi.
7. Cập nhật findings, người chịu trách nhiệm, lịch khắc phục và kết luận sau retest.

**Bài học:** một hồ sơ đầy đủ không phải hồ sơ có nhiều file nhất, mà là hồ sơ cho phép phát hiện lỗi và ngăn tổ chức tuyên bố sai.

## 26. Bài tập thực hành: đánh giá một bộ hồ sơ bằng chứng

### Đề bài

Một công ty quản lý nền tảng đào tạo có các tuyên bố:

1. Người dùng có thể rút lại đồng ý email marketing.
2. Yêu cầu xóa dữ liệu được xử lý đúng phạm vi.
3. Dữ liệu không bị giữ quá thời hạn đã duyệt.
4. Không có nhà cung cấp mới nhận dữ liệu ngoài đánh giá privacy.
5. Tính năng gợi ý cá nhân hóa được xem xét Privacy by Design.

Nhóm kiểm toán nhận:

| Tệp | Nội dung |
| --- | --- |
| A | Screenshot trang “Unsubscribe” |
| B | File CSV liệt kê 50 ticket xóa với cột `status=DONE` |
| C | PDF retention policy ký cách đây một năm |
| D | Vendor list xuất từ Procurement sáu tháng trước |
| E | DPIA draft cho phiên bản recommendation cũ |
| F | Kết quả integration test hiện tại của email queue nhưng chỉ có case GRANT |
| G | Một bảng `PASS/FAIL` không ghi version, thời gian hay người review |

Hãy trả lời:

1. Mỗi tuyên bố cần thêm loại bằng chứng nào?
2. Tệp nào chứng minh **thiết kế** và tệp nào có thể kiểm chứng **thực thi thực tế**?
3. Tại sao screenshot unsubscribe chưa chứng minh email ngừng gửi?
4. Vì sao CSV ticket DONE không đủ để chứng minh dữ liệu đã xóa?
5. Cần gì để kiểm tra warehouse, vendor và backup?
6. Policy retention có cần test job và xem ngoại lệ không?
7. Vendor list sáu tháng trước có phù hợp với SDK hiện tại không?
8. Kết quả `GRANT=PASS` có cho biết gì về DENY/WITHDRAW?
9. Cần ghi gì về phiên bản, thời kỳ, nguồn và phương pháp của evidence?
10. Nếu một control FAIL, nên xử lý finding và kết luận thế nào?
11. Làm sao giảm nguy cơ lộ dữ liệu cá nhân khi gom bằng chứng?
12. Ai tạo evidence, ai review, ai phê duyệt kết luận và ai khắc phục?

### Gợi ý đáp án

- **Marketing withdrawal:** ledger lựa chọn, policy gate tại queue/send time, kết quả provider và test DENY/WITHDRAW.
- **Quyền xóa:** quyết định/phạm vi, task per destination, `APPLIED/VERIFIED`, vendor result, kiểm tra ngoại lệ và phản hồi.
- **Retention:** chính sách theo hoạt động, TTL config, job outcome, đối soát dữ liệu quá hạn, backup/restore.
- **Vendor:** danh sách bên nhận từ thực tế outbound/SDK, review/hợp đồng có hiệu lực, change gate.
- **Privacy by Design:** hồ sơ phương án thay thế, kiểm tra cần thiết/tương xứng, biện pháp và bằng chứng triển khai; DPIA draft không tự thành quyết định cuối.
- **Bằng chứng yếu:** thiếu version, phạm vi, nguồn và reviewer không đủ cho một kết luận rộng.
- **Finding:** ghi sai lệch, rủi ro, chủ sở hữu, biện pháp, hạn, retest; **không ký PASS chung**.
- **Bảo vệ:** giữ tham chiếu/bằng chứng metadata tối thiểu, phân quyền, che dữ liệu và retention.

## 27. Checklist triển khai hệ thống bằng chứng tuân thủ

### Yêu cầu và mapping

- [ ] Có danh mục yêu cầu theo luật/chính sách/hợp đồng đang áp dụng.
- [ ] Mỗi yêu cầu có control objective rõ, owner và tiêu chí đánh giá.
- [ ] Có ma trận RCE liên kết yêu cầu, control, evidence và kết luận.
- [ ] Đã xác định phạm vi theo hoạt động, mục đích, pháp nhân/vai trò, dữ liệu, nền tảng và thời gian.
- [ ] Không dùng một tệp hay chứng chỉ để suy kết luận ngoài phạm vi thực tế.

### Thu thập và xác minh

- [ ] Có evidence register ghi ID, nguồn, version, thời kỳ, trạng thái, owner, reviewer và giới hạn.
- [ ] Phân biệt design, implementation, operation, assessment và remediation evidence.
- [ ] Bằng chứng kiểm tra đúng các trạng thái quan trọng: chưa đồng ý, từ chối, rút lại, lỗi và retry.
- [ ] Test hoặc dữ liệu runtime có kết quả, phương pháp, phạm vi và nguồn có thể tái kiểm chứng.
- [ ] Có quy tắc xác định `VALIDATED`, `STALE`, `INCONCLUSIVE` và `FAILED`.
- [ ] Không coi `API accepted`, `ticket closed` hoặc `policy approved` là hoàn tất của mọi đích.

### Bảo vệ chính bằng chứng

- [ ] Tránh đưa payload cá nhân, token, giấy tờ, dữ liệu nhạy cảm vào artifact chung.
- [ ] Phân quyền evidence theo nhiệm vụ; có dấu vết truy cập/chỉnh sửa khi cần.
- [ ] Có retention cho từng nhóm evidence và cơ chế xóa/hạn chế phù hợp.
- [ ] Lưu phiên bản và lịch sử đính chính quan trọng; có biện pháp toàn vẹn tương xứng.
- [ ] Bảo đảm evidence reference vẫn truy xuất được trong thời hạn cần chứng minh.
- [ ] Việc tạo evidence không mở rộng mục đích xử lý hoặc giám sát cá nhân ngoài nhu cầu.

### Vận hành và cải tiến

- [ ] Thay đổi purpose, schema, vendor, SDK, consumer hoặc retention kích hoạt review evidence.
- [ ] Release gate phân biệt điều kiện pháp lý bắt buộc và chỉ số rủi ro nội bộ.
- [ ] Có kiểm tra dữ liệu dẫn xuất, vendor, backup và các đường async thuộc phạm vi.
- [ ] Có phương pháp sampling, giới hạn suy luận và mức độ tin cậy của kết luận.
- [ ] Finding có owner, deadline, escalation, biện pháp và kết quả retest.
- [ ] Risk/PIA/DPIA được nối tới bằng chứng thực thi control chứ không chỉ hồ sơ kế hoạch.
- [ ] Kết luận được duyệt đúng thẩm quyền và ghi rõ phần chưa được kiểm tra.
- [ ] Có kế hoạch kiểm tra định kỳ và cập nhật khi thay đổi điều kiện vận hành.

## Tài liệu tham khảo định hướng

- **GDPR — Regulation (EU) 2016/679:** [Văn bản chính thức tại EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/), tham khảo các điều về trách nhiệm giải trình, quyền chủ thể, hồ sơ hoạt động xử lý, bảo mật và đánh giá tác động trong phạm vi GDPR.
- **European Data Protection Board (EDPB):** [Hướng dẫn và tài liệu](https://www.edpb.europa.eu/). Dùng để nghiên cứu chi tiết nguyên tắc accountability, consent, quyền và DPIA khi GDPR áp dụng.
- **ISO/IEC 27701:** Hệ thống quản lý thông tin quyền riêng tư; tham khảo quản trị, vai trò, hồ sơ và hoạt động kiểm soát. Xác nhận phiên bản tiêu chuẩn đang áp dụng.
- **ISO/IEC 27001:** Tham khảo kiểm soát tài liệu, trách nhiệm, bằng chứng và đánh giá hệ thống quản lý an toàn thông tin; không thay thế nghĩa vụ privacy.
- **ISO/IEC 29134:** Hướng dẫn về đánh giá tác động quyền riêng tư; tham khảo cách mô tả kịch bản, kết quả, biện pháp và bằng chứng thực thi.
- **Việt Nam:** Đối chiếu luật bảo vệ dữ liệu cá nhân, văn bản quy định chi tiết và pháp luật chuyên ngành **có hiệu lực tại thời điểm xử lý**, phù hợp với loại dữ liệu, vai trò tổ chức và khu vực triển khai.

Các tài liệu này hỗ trợ nghiên cứu và xây dựng thực hành. Không có một **biểu mẫu bằng chứng hoặc ngưỡng “PASS” phổ quát** tự động kết luận tổ chức đã tuân thủ mọi yêu cầu pháp lý.

## Ghi nhớ

**Bằng chứng tuân thủ không phải bộ sưu tập tài liệu mà là chuỗi kiểm chứng có trách nhiệm.** Hãy nối **yêu cầu áp dụng → chính sách → mục tiêu kiểm soát → thiết kế/triển khai → kết quả vận hành → đánh giá → kết luận có phạm vi**, với ID, phiên bản, thời gian, nguồn, người chịu trách nhiệm và các giới hạn rõ ràng. Phải nhận diện bằng chứng **thiếu, lỗi thời, mâu thuẫn hoặc chứng minh control thất bại**, không dùng một screenshot, ticket DONE hay chữ ký để khẳng định hoạt động thực tế đã hoàn tất. Privacy by Design yêu cầu **chính kho bằng chứng cũng được tối thiểu hóa, phân quyền, giữ đúng thời hạn và không tái sử dụng ngoài mục đích**, giúp tổ chức vừa giải trình trung thực vừa bảo vệ dữ liệu cá nhân.
