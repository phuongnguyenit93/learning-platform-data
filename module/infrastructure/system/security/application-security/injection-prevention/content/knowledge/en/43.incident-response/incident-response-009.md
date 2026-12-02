# Notify stakeholder: thông báo cho các bên liên quan khi xử lý sự cố injection

> **Chương:** Incident response  
> **Bài học:** Notify stakeholder  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — phòng ngừa và xử lý lỗ hổng khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi; liên hệ SQL/NoSQL, OS command, LDAP, XPath, template, XSS, prompt injection, tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh.

## Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Xác định **ai cần được thông báo, vì sao, khi nào và ở mức chi tiết nào** trong vòng đời một sự cố injection.
2. Phân biệt **alert**, **unsafe code path**, **attempt bị chặn**, **incident đang điều tra**, **confirmed impact** và **data breach đã xác định** trước khi viết thông điệp.
3. Xây ma trận stakeholder gồm incident commander, security, engineering, SRE, hỗ trợ khách hàng, lãnh đạo, pháp chế, quyền riêng tư, khách hàng, đối tác và cơ quan có thẩm quyền khi áp dụng.
4. Thiết lập decision owner, người phê duyệt, kênh thông báo, nhịp cập nhật, người liên hệ dự phòng và bằng chứng gửi/nhận.
5. Viết cập nhật ngắn gọn theo khuôn **điều đã biết – điều chưa biết – tác động – hành động – yêu cầu phối hợp – mốc cập nhật tiếp theo**.
6. Bảo vệ bí mật điều tra, dữ liệu cá nhân, token, payload độc hại và những chi tiết có thể làm tăng rủi ro khi chia sẻ.
7. Điều chỉnh thông báo theo bản chất SQL/NoSQL injection, OS command injection, stored XSS, SSTI, SSRF/XXE và prompt injection.
8. Phân biệt **thông báo kỹ thuật nội bộ**, **thông báo sự cố cho bên bị ảnh hưởng**, **công bố công khai** và **thông báo theo nghĩa vụ pháp lý/hợp đồng**.
9. Xử lý sự kiện thay đổi sau thông báo ban đầu: bằng chứng mới, mở rộng phạm vi, lỗi thông tin, khôi phục và đóng sự cố.
10. Kiểm tra chất lượng quy trình thông báo qua table-top exercise, traceability, postmortem và các chỉ số không khuyến khích che giấu rủi ro.

## 1. Notify stakeholder là gì?

Trong ứng phó sự cố, **notify stakeholder** là hoạt động chuyển thông tin đáng tin cậy tới những người hoặc tổ chức có **quyền quyết định, trách nhiệm hành động hoặc quyền lợi có thể bị ảnh hưởng**.

Khác với gửi một tin nhắn “có sự cố”, thông báo đúng đòi hỏi:

- Xác định mục đích cụ thể: yêu cầu quyết định, điều phối, cung cấp chỉ dẫn bảo vệ, cập nhật tiến độ hay đáp ứng nghĩa vụ.
- Chọn người nhận phù hợp với mức độ nhạy cảm.
- Tách **điều đã xác minh** khỏi giả thuyết.
- Nêu rõ tác động đã biết và những khoảng trống bằng chứng.
- Chỉ định người chịu trách nhiệm và thời điểm cập nhật.
- Ghi lại ai đã gửi/duyệt/nhận mà không lộ thêm thông tin nhạy cảm.

Ví dụ WAF chặn một request có chuỗi giống SQL không tự tạo ra kết luận “database đã bị xâm nhập”; nhưng vẫn có thể cần cảnh báo security on-call nếu route đặc biệt nhạy cảm hoặc lượng tín hiệu tăng bất thường.

## 2. Thông báo là một phần của kiểm soát sự cố

Một chuỗi công việc thực tế:

```text
Detection
   → triage and classification
   → protect affected assets
   → notify decision-makers and action owners
   → investigate and contain
   → update stakeholders as facts change
   → remediate and validate recovery
   → notify closure/follow-up when appropriate
```

Công việc này không luôn tuyến tính. Khi nghi có data exfiltration đang diễn ra, nhóm vận hành có thể vừa ngắt một quyền nguy hiểm vừa cảnh báo incident commander, song song bảo toàn chứng cứ. Không cần chờ xác minh mọi byte dữ liệu trước khi chuyển thông tin rủi ro nghiêm trọng cho người có thẩm quyền.

**Mục tiêu:** tạo hành động phối hợp đúng mức, không tạo hoảng loạn, không che giấu thiếu chắc chắn, không làm rò rỉ thêm dữ liệu.

## 3. Injection incident có những điểm đặc thù nào?

Injection có thể ảnh hưởng nhiều loại interpreter và quyền:

| Họ injection | Tín hiệu thường thấy | Điều cần làm rõ trước khi thông báo tác động |
|---|---|---|
| SQL | Query source bị ghép, DB errors, audit bất thường | Câu truy vấn thật, dữ liệu/tenant đã đọc hoặc thay |
| NoSQL | Raw JSON filter, operator tree ngoài schema | Query object, result IDs, quyền collection |
| OS command | Shell string, child process lạ | Executable/argv, quyền process, file/network effects |
| LDAP/XPath | Filter/expression động | Bind identity, search scope, kết quả ngoài quyền |
| SSTI | Untrusted template được compile | Engine capabilities, data/source boundary, actual execution |
| XSS | Raw HTML sink, stored/reflected content, CSP event | Browser context, người xem, active DOM và hành động |
| CRLF/header/CSV | Raw metadata vào header hoặc spreadsheet | Downstream parser và tác động |
| XXE/SSRF | Resolver/client gọi URL ngoài policy | Actual destination, bytes trao đổi và quyền mạng |
| Prompt injection | Tài liệu ép hướng tool call | Tool proposal, policy decision, actual side effect |

Không dùng cùng một bản tuyên bố chung “injection đã bị khai thác” cho mọi họ. Cần mô tả **đúng asset, parser và hành động** có liên quan.

## 4. Phân biệt các trạng thái trước khi gửi thông báo

| Trạng thái | Có thể nói | Không nên nói |
|---|---|---|
| **Suspicious input** | Phát hiện request/document có dấu hiệu đáng kiểm | Attacker đã thực thi mã |
| **Blocked attempt** | Một lớp bảo vệ từ chối event đã kiểm | Mọi đường đi đều đã an toàn |
| **Potential vulnerable path** | Có code/config cần xác minh | Có khách hàng đã bị lộ dữ liệu |
| **Confirmed unsafe construction** | Data đi vào grammar ngoài ý định | Exfiltration đã xảy ra nếu chưa có chứng cứ |
| **Confirmed unauthorized action** | Hành động/tài nguyên trái quyền được quan sát | Tất cả tài khoản đã bị ảnh hưởng |
| **Impact scope established** | Phạm vi đã xác nhận bằng nguồn cụ thể | Không có thêm ảnh hưởng nếu telemetry còn thiếu |
| **Remediated and verified** | Bản sửa đã triển khai/kiểm thử trong phạm vi xác nhận | Toàn hệ thống tuyệt đối không còn injection |

Thực hiện **classification độc lập theo từng event/path**. Một chiến dịch có thể bao gồm nhiều blocked attempts và một event được xử lý thành công.

## 5. Cấu trúc một thông báo có trách nhiệm

Một thông điệp tối thiểu:

1. **Tình trạng:** điều tra/đã xác nhận/đã khoanh vùng/đang khôi phục.
2. **Phạm vi:** service, hành động, môi trường, time window, nhóm bị ảnh hưởng theo thông tin đã được phép công bố.
3. **Điều đã biết:** bằng chứng có provenance.
4. **Điều chưa biết:** giới hạn nhật ký, nguồn đang đối chiếu.
5. **Tác động:** đã xác nhận hay chỉ đang đánh giá.
6. **Hành động bảo vệ:** điều gì đã thực hiện, điều gì tiếp theo.
7. **Yêu cầu người nhận:** quyết định, thao tác, chuẩn bị hay không cần làm gì.
8. **Liên hệ và cập nhật:** người chịu trách nhiệm, kênh chính thống, mốc kế tiếp.

Không phải mọi thông điệp cần tám mục thành tám đoạn; một tin nhắn khẩn cấp có thể dùng ba câu, miễn không biến giả thuyết thành sự thật.

## 6. Sơ đồ quyết định người nhận

```mermaid
flowchart TD
  A[Injection alert được tiếp nhận] --> B[Triaged confidence and potential impact]
  B --> C[Security and service on-call]
  C --> D{Active or high-risk incident?}
  D -- Yes --> E[Incident commander and responder leads]
  D -- No --> F[Document alert and engineering follow-up]
  E --> G{Sensitive data / contractual or legal concern?}
  G -- Yes --> H[Privacy, legal and compliance decision owners]
  G -- No --> I[Technical containment and stakeholder cadence]
  H --> J{External notice criteria met?}
  J -- Need assessment --> K[Assess jurisdiction, contract, recipients]
  J -- Yes per approved assessment --> L[Approved customer/partner/regulator notice]
  K --> M[Reassess on new evidence]
  I --> M
  F --> M
```

Sơ đồ là **khung phối hợp**, không phải máy quyết định nghĩa vụ pháp lý tự động. Có thể cần thông báo nội bộ từ rất sớm dù chưa xác định data breach.

## 7. “Stakeholder” gồm những ai?

Stakeholder có thể là:

- Người trực security/SOC/incident response.
- Đội sở hữu API, frontend, worker hoặc tool executor.
- SRE/platform/cloud, database, IAM, network.
- Incident commander.
- Lãnh đạo sản phẩm/vận hành, khi cần quyết định business continuity.
- Support/customer success và người phụ trách khách hàng doanh nghiệp.
- Data protection/privacy, legal, compliance.
- Communications/public relations.
- Đối tác xử lý dữ liệu, nhà cung cấp hoặc bên vận hành hệ thống liên đới.
- Người dùng/khách hàng bị ảnh hưởng.
- Cơ quan quản lý hoặc cơ quan thực thi pháp luật **nếu yêu cầu hoặc phù hợp theo quy trình đã được tư vấn**.

Không tạo một “broadcast to everyone” theo phản xạ. Nguyên tắc **need-to-know** giảm nhầm lẫn và giảm khả năng phát tán chứng cứ nhạy cảm.

## 8. RACI/decision rights trong thông báo

| Hoạt động | Responsible (thực hiện) | Accountable (quyết định) | Consulted | Informed |
|---|---|---|---|---|
| Xác minh alert kỹ thuật | Security + service owner | Incident commander hoặc triage lead | DB/SRE | On-call liên quan |
| Ước lượng data impact | Data/security | Incident commander | Privacy, data owner | Lãnh đạo phù hợp |
| Khoanh vùng service | SRE/service owner | Incident commander | Security/business owner | Stakeholders có thay đổi chức năng |
| Phê duyệt thông báo khách hàng | Communication/customer owner | Đầu mối có thẩm quyền theo quy trình | Legal/privacy/security | Support và service owner |
| Đánh giá nghĩa vụ báo cáo | Legal/privacy | Người có thẩm quyền theo chính sách | Security, data owner, hợp đồng | Incident commander |
| Thông báo đối tác hạ tầng | Vendor management/on-call | Incident commander hoặc owner hợp đồng | Legal, engineering | Service team |
| Kết luận và thông báo đóng | Incident lead | Incident commander | Security/privacy/engineering | Người đã được cập nhật |

Bảng chỉ là mẫu, không quy định cơ cấu tổ chức nào. RACI thực phải phù hợp quyền pháp lý, quy trình nội bộ và tình huống cụ thể.

## 9. Ai được gửi và ai được phê duyệt?

Phân biệt:

- **Author:** người soạn nội dung, có thể là incident scribe.
- **Fact owner:** người xác minh mệnh đề kỹ thuật.
- **Decision owner:** người quyết định có thông báo hay không theo mức tác động.
- **Approver:** người phê duyệt thông điệp cuối; với khách hàng/nhà quản lý có thể cần legal/privacy.
- **Sender:** tài khoản/kênh chính thức.
- **Recipient owner:** người xác định danh sách người nhận chuẩn.
- **Recorder:** người lưu bản phát hành, thời điểm, phê duyệt và bằng chứng gửi.

Nếu một người kiêm nhiều vai, trách nhiệm vẫn phải được ghi rõ. Không tự gửi thông tin nhạy cảm ra ngoài chỉ vì đã có alert trong chat nội bộ.

## 10. Escalation không phải public disclosure

**Escalation nội bộ**: nâng cảnh báo tới người có quyền quyết định, thường cần rất sớm khi rủi ro nghiêm trọng.

**External notification**: thông báo ra khách hàng/đối tác/cơ quan theo yêu cầu, bằng chứng và phê duyệt phù hợp.

Ví dụ có thể escalate ngay khi:

- Khả năng lộ dữ liệu cross-tenant đáng tin.
- Runtime có process lạ và credentials quyền cao.
- Công cụ AI có dấu hiệu thực thi action ngoài quyền.
- Database audit cho thấy privileged operation bất thường.
- Injection đang gây outages nghiêm trọng.

Nhưng **không công bố “dữ liệu đã bị đánh cắp”** nếu chưa chứng minh. Nội dung gửi cho người ra quyết định có thể nhắc đến giả thuyết để chỉ đạo điều tra; thông cáo công khai phải tuân thủ một quy trình xác nhận riêng.

## 11. Ma trận người nhận theo trạng thái

| Trạng thái | Nhóm thường cần biết | Mục tiêu |
|---|---|---|
| Heuristic WAF blocked, chưa có impact | SOC/on-call, rule owner nếu cần | Triage, tuning |
| SAST code path chưa deploy | Service owner/AppSec | Sửa trước release |
| Vulnerable path production, chưa rõ exploit | Incident lead, service owner, security, SRE | Contain, investigate |
| Confirmed wrong-tenant read | Incident commander, data/privacy/legal, affected product owners | Scope, protect, notification assessment |
| Confirmed RCE/process abuse | Security/SRE/IAM/cloud, IC | Isolate, preserve evidence, rotate if needed |
| Stored XSS ở admin UI | Frontend/security, admin product owner, privacy theo tác động | Loại active render, đánh giá viewers/actions |
| Tool executor action trái quyền | AI/tool owner, security, IC, data owner | Revoke capability, review effects |
| Recovery verified | Các bên đã được thông báo, tùy nhu cầu | Cập nhật trạng thái và bước tiếp theo |

Không đồng nhất mọi `SAST WARNING` với sự cố cần gửi email cho toàn bộ khách hàng.

## 12. Notification trigger phải có điều kiện kiểm chứng được

Một trigger tốt dùng **tác động/quyền/nhu cầu hành động**:

- Có evidence đáng tin về unauthorized access vào dữ liệu nhạy cảm.
- Có hoạt động đang tiếp diễn cần containment do IC quyết định.
- Người dùng cần đổi credential hoặc thực hiện thao tác bảo vệ.
- Chức năng quan trọng bị tạm ngưng để ngăn exploitation.
- Có partner system phải phối hợp chặn một luồng nhập.
- Một nghĩa vụ hợp đồng/pháp lý có thể phát sinh và cần đánh giá ngay.
- Có thay đổi risk/scope làm thông báo cũ không còn chính xác.

Một trigger tệ: “có chuỗi chứa `SELECT` thì gửi email breach cho mọi user”. Rule confidence và downstream evidence phải được xét.

## 13. Đánh giá nghĩa vụ pháp lý và hợp đồng

Quy định thông báo sự cố có thể khác theo:

- Quốc gia/khu vực pháp lý.
- Loại dữ liệu và đối tượng dữ liệu.
- Vai trò controller/processor hoặc các vai tương đương.
- Loại tổ chức/ngành và hệ thống bị ảnh hưởng.
- Cấu trúc hợp đồng/SLA/DPA.
- Mức độ rủi ro/hậu quả theo luật cụ thể.
- Thời điểm tổ chức được xem là đã nhận biết sự kiện theo định nghĩa áp dụng.
- Nội dung, phương thức và thời hạn thông báo.

**Không sử dụng một con số giờ hoặc ngày duy nhất như quy tắc chung cho mọi sự cố.** Legal/privacy cần xác minh luật và hợp đồng hiện hành tại thời điểm xảy ra sự cố, xác định trigger, đồng hồ thời hạn và người phê duyệt.

Một alert kỹ thuật chưa xác định breach vẫn có thể kích hoạt **nghĩa vụ đánh giá và escalation nội bộ**. Không trì hoãn chuyển thông tin cho legal/privacy chỉ vì chưa hoàn tất forensic.

## 14. “Breach” không được suy ra từ nhãn injection

Cần tách:

- **Security incident:** sự kiện ảnh hưởng hoặc có khả năng ảnh hưởng đến bảo mật.
- **Vulnerability:** đường code/config không an toàn.
- **Attempt:** nỗ lực dùng dữ liệu để vượt trust boundary.
- **Successful exploit:** hành vi ngoài ý định đã được thực thi.
- **Data exposure:** dữ liệu được truy cập hoặc có khả năng truy cập trái quyền theo evidence.
- **Reportable breach:** phân loại theo các điều kiện pháp lý/hợp đồng cụ thể.

Một SQL injection vulnerability không luôn dẫn đến data breach; một BOLA có thể làm lộ dữ liệu dù SQL parameterized. Thông báo phải phản ánh **sự kiện/tác động đã kiểm**, không chỉ nhãn “SQLi”.

## 15. Xây nguồn sự thật duy nhất cho thông báo

Trong một incident nên có **incident record** được kiểm soát:

```text
Incident ID
  ├── verified facts and supporting evidence pointers
  ├── hypotheses and unknowns
  ├── time window and affected systems
  ├── decisions and approvers
  ├── actions and outcomes
  ├── stakeholder notifications and versions
  ├── next updates, owners and deadlines
  └── post-incident follow-up
```

Không tạo nhiều bản tin mâu thuẫn ở email, chat và status page mà không có source-of-truth. Tài liệu trung tâm cần phân quyền: **fact ledger bảo mật nội bộ** khác với bản sanitized có thể chia sẻ bên ngoài.

## 16. Fact ledger: điều đã biết, giả thuyết và chưa rõ

Một bảng nên có:

| Mệnh đề | Trạng thái | Evidence | Owner |
|---|---|---|---|
| WAF chặn event `edge-123` | Verified | Edge log/action | SOC |
| Service dùng raw SQL fragment | Verified in code | Commit/build path | App owner |
| Raw fragment reachable in production | Under investigation | Release/route trace | SRE/AppSec |
| Tenant B data đã được đọc | Unknown | DB audit chưa đủ | DB/security |
| Export job được tạo | Verified | Broker/outbox ID | Worker owner |
| Có ai tải export hay chưa | Unknown | Storage access audit pending | Data owner |

Không đổi trạng thái “unknown” thành “no” chỉ vì chưa thấy event trong một nguồn log. Khi thông báo, viết đúng mệnh đề và phạm vi bằng chứng.

## 17. Thời gian: event, detection và notification khác nhau

Các mốc có thể khác:

- Event occurrence.
- First observed suspicious activity.
- Alert generated.
- Alert received by on-call.
- Triage started.
- Incident declared.
- Impact confirmed.
- Containment applied.
- Legal assessment started.
- First approved notice.
- Follow-up notices.
- Recovery verified.

Không dùng timestamp detection thay thời điểm occurrence khi không có chứng cứ. Trong hệ thống bất đồng bộ, một request có thể enqueue job rồi worker tạo side effect muộn hơn.

Hãy chuẩn hóa timezone/UTC khi ghi kỹ thuật và chuyển sang giờ địa phương của người nhận **có nhãn timezone rõ**.

## 18. Quy tắc nhịp cập nhật

Nhịp cập nhật tùy severity, active impact và quy trình:

- Tình huống nghiêm trọng đang diễn ra: cập nhật nội bộ theo cadence do IC quy định.
- Sự cố đã được khoanh vùng, điều tra tiếp: cập nhật khi có thay đổi đáng kể và theo mốc hẹn.
- Các bên ngoài: dùng các kỳ vọng/SLA/hợp đồng/nghĩa vụ đã được legal/privacy xác minh.
- Nếu chưa có thông tin mới tại mốc đã hẹn, **nói rõ chưa có thay đổi** thay vì im lặng.
- Khi diễn biến thay đổi đột ngột, gửi update sớm hơn lịch.

Thời gian cụ thể phải được **ấn định trong incident**, không đoán một SLA chung từ ví dụ. Chủ thể bị ảnh hưởng nên biết lúc nào có cập nhật tiếp theo.

## 19. Không đồng bộ thời gian có thể làm hỏng thông báo

Khi viết “từ 10:00 tới 10:30”, cần kiểm:

1. Mọi timestamps đã chuẩn hóa UTC hoặc offset?
2. Logs dùng event time hay ingestion time?
3. Máy chủ có clock drift?
4. Queue có trì hoãn/redelivery?
5. Client/browser time có đáng tin?
6. Khoảng thời gian có bao quát cache/stored content?
7. Data scope có thay đổi theo batch/worker schedule?
8. Time window là “đã xác minh” hay “đang điều tra”?

Một thông báo quá sớm “chỉ ảnh hưởng trong 5 phút” dễ sai nếu stored XSS hoặc second-order injection tiếp tục gây tác động sau khi ingress đã bị chặn.

## 20. Cấu trúc cập nhật ngắn cho kỹ thuật

Một thông điệp nội bộ hữu ích có thể gói thành:

```text
Incident: INC-EXAMPLE / injection investigation
Status: investigating; impact not yet confirmed
Scope: reports-api, export endpoint, production
Verified: WAF signal + deployed raw-query code path
Unknown: actual DB rows/tenant exposure, worker jobs
Action: export route temporarily disabled with approval
Owners: app owner (fix), DB owner (audit), IC (decisions)
Need: verify query and object-storage events
Next update: timestamp set by IC, including timezone
Evidence: restricted incident record pointers
```

Đây là **mẫu giả định**, không phải sự cố có thật. Không đưa raw SQL payload/DB results vào chat để minh họa.

## 21. Tránh suy diễn qua HTTP status

Những kết luận sai:

- HTTP 403 → “chắc chắn không có side effect”.
- HTTP 500 → “chắc chắn SQL injection thành công”.
- WAF block → “mọi dữ liệu đã an toàn”.
- HTTP 202 → “export đã hoàn tất”.
- Tool timeout → “tool chưa thực hiện hành động”.

Thực tế phải kiểm queue/outbox, DB transactions, object storage, remote provider acknowledgments và worker retries. Thông báo có thể nói:

> “Chúng tôi đang đối chiếu kết quả xử lý bất đồng bộ; hiện chưa xác nhận có hành động ngoài phạm vi.”

Câu này chính xác hơn một lời phủ định tuyệt đối nếu telemetry chưa bao phủ.

## 22. Các câu cần tránh trong thông báo ban đầu

Không dùng khi chưa có evidence:

- “Không có dữ liệu nào bị ảnh hưởng.”
- “Toàn bộ thông tin khách hàng đã bị lộ.”
- “Hệ thống bị hacker chiếm quyền.”
- “Chúng tôi đã hoàn toàn xử lý xong.”
- “Mọi token đều an toàn.”
- “Không còn bất kỳ lỗ hổng injection nào.”
- “Chỉ một khách hàng bị tác động,” khi chưa kiểm cross-tenant scope.
- “WAF đã ngăn mọi khả năng tấn công.”
- “Model AI đã chủ động lấy cắp dữ liệu,” khi chỉ có tool proposal.

Thay bằng mệnh đề có giới hạn:

- “Trong phạm vi log và khoảng thời gian đã kiểm, chưa quan sát thấy…”
- “Chúng tôi xác nhận…”
- “Chúng tôi đang xác minh…”
- “Biện pháp tạm thời hiện có hiệu lực trên route…”
- “Phạm vi có thể thay đổi khi hoàn tất đối chiếu…”

## 23. Định lượng tác động: ai, cái gì, bao nhiêu?

Để gửi thông báo cụ thể, cần xác định:

- Số lượng tài khoản/tenants có thể liên quan.
- Số lượng record/object hoặc loại dữ liệu có thể đã truy cập.
- User actions bị gián đoạn.
- Loại đặc quyền attacker có thể sử dụng.
- Thời gian bắt đầu/kết thúc/phạm vi phơi nhiễm.
- Data read, write, deletion, email/tool/network side effects.
- Tổ chức xử lý dữ liệu bên thứ ba liên quan.
- Các vùng/regions và phiên bản sản phẩm bị ảnh hưởng.
- Mức chắc chắn của các con số: chính xác, cận dưới, cận trên, ước lượng hay unknown.

**Không nhân số request đáng ngờ với số record mỗi query để công bố số người bị ảnh hưởng.** Phải có phép tính gắn với bằng chứng và ghi assumptions.

## 24. Phân biệt người có nguy cơ và người đã bị ảnh hưởng

Một nhóm có thể:

- **Potentially exposed:** thuộc phạm vi code path nhưng chưa biết request nào đã chạm dữ liệu.
- **Confirmed accessed:** có evidence truy cập data.
- **Confirmed modified:** có audit/reconciliation cho thay đổi.
- **Service-impacted only:** chức năng tạm khóa, không có chứng cứ rò dữ liệu.
- **Action-required:** cần reset credentials hoặc làm bước bảo vệ theo đánh giá.

Notification list cần phản ánh những nhóm này. Không lẫn “tất cả người dùng của service” với “người có dữ liệu được chứng minh bị truy cập”; tuy nhiên nghĩa vụ thông báo có thể yêu cầu gửi cho nhóm **có nguy cơ** tùy pháp luật/đánh giá, ngay cả khi chưa biết từng record.

## 25. Ma trận nội dung theo từng nhóm người nhận

| Người nhận | Cần biết | Không cần chia sẻ mặc định |
|---|---|---|
| SOC/Security on-call | Alert, route/sink, evidence pointers, IOC đã kiểm | Toàn bộ dữ liệu cá nhân không liên quan |
| Service owner/Engineering | Code path, affected release, action/mitigation | Customer identity ngoài phạm vi xử lý |
| SRE/Platform | Runtime, deployment, network, rollback, SLO | Nội dung hồ sơ người dùng chi tiết |
| DB/Data owner | DB role, query template, transaction, scope | Raw payload chứa secrets nếu không cần |
| Incident commander | Risk, timeline, quyết định, owner, deadlines | Mọi chi tiết kỹ thuật gây nhiễu |
| Legal/Privacy | Data category, actor, scope, legal triggers, uncertainty | Exploit reproduction không liên quan |
| Executive/Business owner | Customer/business impact, options, requested decision | Query text hoặc file forensic thô |
| Customer support | Approved customer-facing statement, FAQ, escalation path | Internal attack hypothesis chưa công bố |
| Khách hàng bị ảnh hưởng | Tác động đã biết, bước bảo vệ, liên hệ, cập nhật | Internal topology, user khác, raw payload |
| Đối tác/nhà cung cấp | Interface/contract impacted, việc cần phối hợp | Data của tenant khác không cần thiết |
| Cơ quan có thẩm quyền | Nội dung đúng luật và phạm vi yêu cầu | Dữ liệu ngoài nghĩa vụ hoặc phạm vi được cho phép |

**Cùng một sự cố, mỗi nhóm nhận một phiên bản phù hợp**, nhưng những mệnh đề thực tế không được mâu thuẫn.

## 26. Ma trận kênh thông báo

Kênh lựa chọn theo độ khẩn, độ nhạy cảm và khả năng audit:

- **Incident bridge/war room:** quyết định phối hợp trực tiếp; record các quyết định chính.
- **Chat nội bộ có quyền truy cập:** cập nhật kỹ thuật rút gọn; không thả secrets/raw payload vào thread.
- **Incident tracker giới hạn quyền:** source-of-truth và evidence links.
- **Pager/on-call escalation:** kích hoạt người xử lý khi có action cần thiết.
- **Email nội bộ:** thông báo được phê duyệt cần lưu dấu.
- **Status page:** trạng thái availability/chức năng, không thay breach notice.
- **Customer email/portal:** thông điệp cá nhân hóa đã duyệt, tránh phơi lộ danh sách người nhận.
- **Vendor incident portal:** yêu cầu phối hợp hạ tầng, evidence theo hợp đồng.
- **Regulatory channel:** dùng kênh và định dạng đã được legal/privacy xác nhận.

Một channel không tự bảo mật chỉ vì tên chứa “private”. Kiểm quyền truy cập, khách mời, retention, forwarding, encryption và khả năng thu hồi.

## 27. “One source of truth, multiple views”

Mô hình:

```text
Restricted incident record
  ├── Technical evidence view -> Security / engineers
  ├── Decision & risk view    -> Incident commander / executives
  ├── Privacy & legal view    -> Authorized legal / privacy
  ├── Support brief           -> Customer-facing support
  └── Approved external note  -> Affected stakeholder
```

Cần phân biệt:

- **Evidence**: artifact gốc, có truy xuất và integrity controls.
- **Facts**: mệnh đề đã được xác minh, gắn evidence ID.
- **Assessments**: phân loại rủi ro, được phê duyệt bởi owner.
- **Messages**: văn bản đã biên tập theo người nhận.
- **Delivery log**: bản nào đã gửi tới ai, lúc nào.

Không làm một bản public note chứa link trực tiếp đến dashboard kỹ thuật có thông tin của nhiều tenants.

## 28. Chọn người nhận theo tenant và tài nguyên

Với ứng dụng nhiều tenant, gửi sai người có thể tạo **sự cố riêng về lộ thông tin**.

Kiểm tra:

1. Recipient list được tạo từ **canonical customer/tenant IDs**, không lấy raw client-supplied IDs.
2. Mỗi bản thông báo chỉ mô tả resources thuộc người nhận, trừ khi có lý do được phép.
3. Đối chiếu account owner, contact role và hợp đồng.
4. Tài khoản đã ngừng sử dụng hoặc chuyển chủ có thể có routing riêng.
5. Các aliases, billing contacts và security contacts có thể khác.
6. Không gửi danh sách khách hàng ở trường `To`/`Cc` công khai.
7. Mẫu cá nhân hóa không nhúng tên/ID người khác.
8. Kiểm staging/synthetic recipients trước khi phát hành.
9. Lưu lại mapping recipient-list version và lý do inclusion/exclusion.
10. Với dữ liệu chưa chắc phạm vi, legal/privacy xác định có gửi precautionary notice không.

**Recipient selection cũng là một authorization problem.**

## 29. Phân loại dữ liệu trong thông báo

Dữ liệu có thể phân mức:

- Public: thông tin chức năng công khai hoặc status chung.
- Internal: điều phối, người trực, version, route ID.
- Confidential: giả thuyết khai thác, nội dung root cause chưa phát hành.
- Restricted: raw forensic evidence, customer data, credentials, secret references.
- Legally sensitive/privileged: nội dung thuộc quy trình pháp chế riêng khi áp dụng.

Tên các mức là ví dụ; tổ chức có taxonomy riêng. Trước khi gửi, xác định:

- Tài liệu/phần đính kèm thuộc mức nào?
- Kênh và người nhận có quyền tương ứng không?
- Có cần redact hay sử dụng secure evidence portal?
- Nội dung có thể bị chuyển tiếp/chụp màn hình không?
- Có retention hoặc legal-hold requirements?

**Không đặt toàn bộ DB result, access token hay raw exploit sample vào bản cập nhật rộng.**

## 30. Tác hại của việc chia sẻ raw injection payload

Một payload có thể chứa:

- Dấu điều khiển log/terminal.
- Đoạn HTML/JavaScript có khả năng render trong hệ thống ticket.
- Mã shell/SQL làm người đọc vô tình copy và thực thi.
- URL có signed token hoặc external callback destination.
- Customer record hoặc file content bị lộ.
- Prompt injection nhằm ảnh hưởng AI summarizer/tool.
- Invalid Unicode hoặc binary mà công cụ hiển thị sai.

Thông báo thường chỉ cần:

```text
Injection family: SQL query-source interpolation
Route ID: orders.search
Field path: query.sort
Control: server-owned sort mapping missing
Evidence: restricted finding SEC-FINDING-EXAMPLE
Status: under investigation
```

Nếu cần payload để forensic, đính kèm pointer đến artifact được quản lý, có escaping/neutralization khi hiển thị và quyền truy cập riêng.

## 31. Thông điệp phải có provenance và phiên bản

Mỗi bản thông báo nên gắn:

```yaml
incident_id: INC-EXAMPLE
message_version: 2
message_type: internal_status_update
approved_by: incident-commander
verified_at_utc: "<timestamp>"
sent_at_utc: "<timestamp>"
fact_ledger_revision: 7
audience: affected-service-owners
channel: restricted-incident-chat
supersedes_version: 1
next_update: "<planned timestamp>"
```

Đây là metadata **giả định**, không phải schema tiêu chuẩn bắt buộc. Với external notices, approval chain có thể khác.

Tác dụng: khi thông tin thay đổi, người nhận biết bản nào mới nhất. Không chỉnh sửa âm thầm một email đã phát khiến lịch sử không thể đối chiếu.

## 32. “Chưa rõ” phải có người chịu trách nhiệm kiểm chứng

Ví dụ:

| Điều chưa rõ | Evidence còn thiếu | Người xử lý | Điều kiện cập nhật |
|---|---|---|---|
| Có truy cập record ngoài tenant? | DB audit và query result IDs | DB owner | Hoàn thành correlation |
| Có export job chậm? | Queue/outbox/job states | Worker owner | Kiểm in-flight + retries |
| Có customer download? | Object access events | Storage owner | Hoàn thành review |
| Có script chạy ở browser? | DOM/browser/endpoint evidence | Frontend/security | Phân tích client effects |
| Có tool action từ LLM? | Tool executor audit | Tool owner | Đối soát operation IDs |
| Có credential bị lộ? | Secret access/egress logs | IAM/Security | Risk review/rotation |

Trong thông báo, “chúng tôi đang xác minh” sẽ hữu ích hơn khi đi kèm **đối tượng, owner và trạng thái điều tra**; không cần công bố tên người cụ thể cho người ngoài nếu không thích hợp.

## 33. Mẫu cập nhật lần đầu cho security on-call

> **INC-EXAMPLE – Injection signal under investigation.** Hệ thống `reports-api` ghi nhận cảnh báo trên route `reports.export`. Đã xác minh rule WAF match một nhóm requests; chưa kết luận backend query hoặc job đã thực hiện hành động ngoài quyền. Service owner đang rà soát query builder; SRE đối chiếu gateway trace, DB và outbox. Chưa xác nhận data impact. Đề nghị on-call kiểm effective mitigation và báo lại theo kênh incident. Cập nhật tiếp theo tại mốc do incident commander ấn định.

Đây là thông điệp **minh họa**, không mô tả môi trường có thật. Điều quan trọng:

- Không dùng “confirmed breach” nếu chưa có impact evidence.
- Có người nhận hành động.
- Ghi rõ đường kiểm chứng còn thiếu.
- Dùng kênh bảo mật phù hợp.

## 34. Mẫu yêu cầu kỹ thuật gửi service owner

> **Cần xác minh path trong release hiện tại.** Alert `SEC-EXAMPLE` nghi giá trị `query.sort` đến SQL source ở `orders.list`. Vui lòng xác nhận: (1) có chạy trên production release không; (2) giá trị có được map sang hằng server-owned không; (3) có đường fallback raw query khi validation lỗi không; (4) tất cả calls có tenant scope và bound scalar values không. Không chạy payload trên production. Ghi commit/build reference, test evidence và kết quả trong incident record giới hạn quyền.

Mẫu này không nhờ developer “hãy chứng minh hacker chiếm DB”; nó hỏi **source–sink–guard facts** mà developer thực sự có thể xác minh.

## 35. Mẫu thông báo cho SRE/Platform về containment

> **Yêu cầu containment có kiểm soát – INC-EXAMPLE.** Đề xuất tạm vô hiệu hóa `exports.create` tại application feature flag để ngăn job mới trong lúc điều tra. Cần ghi thay đổi, người duyệt, time window và xác minh không còn enqueue mới; không tự động xóa backlog hoặc tắt audit. Kiểm ảnh hưởng tới các export hợp lệ, thông báo product/support trước khi thay đổi nếu cần. Phương án rollback chỉ áp dụng khi guard thay thế đã được xác nhận.

Đối với nguy cơ đang tiếp diễn, incident commander có thể ra quyết định khẩn cấp theo runbook. Mọi trường hợp cần **đánh giá khả năng phá evidence và side effect**.

## 36. Mẫu yêu cầu database owner đánh giá tác động

> **Data-impact verification – INC-EXAMPLE.** Cần đối chiếu route/job IDs trong khoảng UTC được xác nhận với DB transaction/query-template audit và runtime role. Vui lòng xác định table/view/query family, read/write effects, tenant/resource scope và coverage của nguồn log. Không đưa raw PII hoặc bind values vào chat. Nếu không thể xác minh số record do sampling/retention, đánh dấu Unknown kèm giới hạn và hướng kiểm bổ sung.

Không yêu cầu DB owner chạy lại một câu SQL nguy hiểm trên production để “nhìn kết quả”.

## 37. Mẫu báo cáo điều hành ngắn

> **Trạng thái:** Đang khoanh vùng một đường xử lý dữ liệu có nguy cơ injection tại chức năng xuất báo cáo. **Điều đã xác nhận:** một điểm xây dựng truy vấn cần sửa trong phiên bản đang hoạt động. **Tác động:** chưa xác định có truy cập dữ liệu ngoài quyền; đội dữ liệu đang đối chiếu nhật ký. **Hành động:** tạm hạn chế chức năng bị ảnh hưởng, chuẩn bị bản sửa và regression tests. **Quyết định cần thiết:** phê duyệt phạm vi gián đoạn dự kiến và kế hoạch cập nhật khách hàng nếu ảnh hưởng chức năng kéo dài. **Cập nhật tiếp:** mốc đã thỏa thuận với incident commander.

Đối tượng lãnh đạo cần biết **tình hình, lựa chọn và rủi ro**; không cần copy stack trace hoặc lệnh shell từ forensic.

## 38. Mẫu thông báo khách hàng về gián đoạn chức năng

> Chúng tôi đang tạm giới hạn chức năng xuất báo cáo trong khi kiểm tra một vấn đề bảo mật liên quan đến cách xử lý dữ liệu đầu vào. Những chức năng khác vẫn được đánh giá riêng theo tình trạng thực tế. Hiện chúng tôi chưa có kết luận cuối cùng về tác động đến dữ liệu; nhóm phụ trách đang tiếp tục xác minh và áp dụng biện pháp bảo vệ phù hợp. Quý khách không cần thực hiện thao tác nào với dữ liệu ở thời điểm này, trừ khi nhận được hướng dẫn chính thức khác. Chúng tôi sẽ cập nhật tại kênh hỗ trợ/trạng thái chính thức theo thời điểm đã thông báo.

**Điều kiện sử dụng:** chỉ gửi khi thật sự có gián đoạn đã xác minh và người phê duyệt đã xác nhận câu “không cần thực hiện thao tác nào” là phù hợp. Không copy nguyên nếu khách hàng thực tế cần reset token hoặc thay đổi cấu hình.

## 39. Mẫu thông báo khách hàng khi có data impact đã xác minh

> Chúng tôi đã xác định một sự cố bảo mật ảnh hưởng đến [chức năng/tài nguyên thuộc phạm vi người nhận] trong khoảng [thời gian có timezone]. Qua điều tra đến [mốc xác minh], chúng tôi đã xác nhận [loại dữ liệu/hành động cụ thể], trong khi [những nội dung chưa xác định rõ] đang tiếp tục được kiểm tra. Chúng tôi đã [biện pháp khoanh vùng] và đang [bước sửa/kiểm chứng]. Quý khách nên [hành động bảo vệ cụ thể đã được phê duyệt], sử dụng [kênh liên hệ chính thức] nếu cần hỗ trợ. Chúng tôi sẽ gửi cập nhật tiếp theo [mốc/kênh]. 

Các dấu ngoặc vuông là **chỗ điền dữ kiện đã được legal/privacy/security phê duyệt**; không để placeholder trong bản gửi thực. Một notice về ảnh hưởng dữ liệu có thể cần trường bắt buộc theo luật/hợp đồng và quy trình riêng.

## 40. Phân biệt “có thể ảnh hưởng” với “đã xác nhận”

Ngôn ngữ:

| Evidence | Cách nói phù hợp |
|---|---|
| Route có vulnerability nhưng chưa biết có bị dùng | “Chúng tôi đang đánh giá khả năng ảnh hưởng…” |
| Có successful unauthorized query được chứng minh | “Chúng tôi xác nhận truy cập ngoài phạm vi tại…” |
| Có nghi ngờ exfiltration nhưng log egress thiếu | “Chúng tôi chưa thể xác định việc dữ liệu đã được gửi ra ngoài…” |
| Audit đủ chứng minh một thao tác không diễn ra trong window cụ thể | “Trong phạm vi audit [x], không có event [y]…” |
| Đã cô lập endpoint nhưng worker backlog chưa kiểm | “Chúng tôi đã chặn yêu cầu mới; các tác vụ đang chờ vẫn được rà soát…” |
| Tool call bị từ chối | “Công cụ đã từ chối yêu cầu; chưa ghi nhận action từ call này…” |

Không tự động chuyển từ “potentially affected” sang “confirmed affected” chỉ để thông báo trông dứt khoát. Ngược lại, khi có evidence rõ, không dùng ngôn ngữ mơ hồ để làm nhẹ mức độ.

## 41. Customer action phải khớp threat model

Những hành động có thể liên quan:

- Reset mật khẩu **nếu credential/session risk đã được đánh giá**.
- Revoke/rotate API keys có thể bị lộ.
- Xem audit activity của account theo hướng dẫn.
- Xem lại kết quả báo cáo hoặc thao tác nghiệp vụ bị thay đổi.
- Tránh tải file export được chỉ định cho tới khi được kiểm.
- Liên hệ hỗ trợ qua kênh chính thức.
- Bật biện pháp bảo vệ bổ sung (nếu có) theo account policy.

Không bắt mọi khách hàng reset mật khẩu khi chỉ có cảnh báo SQLi bị WAF chặn, nếu không có lý do. Thao tác không cần thiết có thể tạo **customer impact mới**, tăng khả năng phishing và làm gián đoạn hoạt động.

## 42. Thông báo cho đối tác hoặc vendor

Đối tác có thể vận hành:

- Webhook sender/receiver.
- Managed database.
- Queue/messaging.
- CDN/WAF.
- Object storage.
- Email delivery.
- Authentication provider.
- RAG/document ingestion.
- Tool execution gateway.

Thông điệp nên nêu **interface, incident ID, window, request IDs được phép chia sẻ, hành động cần phối hợp và hạn phản hồi theo hợp đồng**.

Ví dụ:

> Trong cuộc điều tra `INC-EXAMPLE`, chúng tôi cần đối chiếu các sự kiện liên quan đến `webhook.import` trong khoảng UTC [window] với event IDs [opaque list]. Vui lòng xác nhận request delivery/retry status, signature validation outcome và những thay đổi cấu hình liên quan. Chỉ chuyển log qua kênh bảo mật đã thỏa thuận; không gửi payload có dữ liệu khách hàng qua email thông thường.

**Partner escalation không phải quyền truy cập toàn bộ dữ liệu nội bộ**; kiểm DPA/NDA, scope và bảo vệ evidence.

## 43. Thông báo theo pháp luật: nội dung phải được kiểm riêng

Một bản thông báo cho cơ quan có thẩm quyền có thể có các yêu cầu về:

- Danh tính tổ chức và đầu mối liên hệ.
- Loại sự cố/dữ liệu.
- Thời điểm phát hiện/biết sự cố.
- Đối tượng và quy mô bị ảnh hưởng.
- Tác động và rủi ro.
- Biện pháp đã và đang thực hiện.
- Các khoảng trống điều tra.
- Kế hoạch cập nhật bổ sung.

Đây chỉ là **nhóm nội dung thường cần được legal/privacy xem xét**, không phải mẫu pháp lý đầy đủ hoặc quy định thời hạn. Nghĩa vụ cụ thể phải xác minh theo khu vực và luật/hợp đồng có hiệu lực; một thông báo nội bộ “INC declared” không tự đáp ứng nghĩa vụ bên ngoài.

## 44. Kênh gửi phải có xác thực và tránh phishing

Sau sự cố, khách hàng dễ bị lừa qua email giả “hãy reset ngay”. Do đó:

1. Dùng domain/sender chính thức có kiểm soát.
2. Hạn chế links đăng nhập lạ, shortened URLs hoặc file đính kèm chạy được.
3. Ưu tiên hướng dẫn khách hàng mở app/portal chính thức để kiểm thông báo.
4. Có cơ chế xác minh tính xác thực của notice qua support.
5. Không yêu cầu khách hàng gửi password/API token qua email.
6. Không gửi token reset trong bản gửi nhiều người.
7. Hạn chế thông tin nội bộ không cần thiết.
8. Kiểm tính phù hợp của DKIM/SPF/DMARC hoặc tương đương theo hạ tầng email.
9. Có plan chống phishing campaigns lợi dụng tin sự cố.
10. Support có bản FAQ đã duyệt để trả lời nhất quán.

**Một thông báo đúng nhưng dẫn khách hàng tới kênh không an toàn có thể làm gia tăng thiệt hại.**

## 45. FAQ hỗ trợ khách hàng: phân biệt câu hỏi và kết luận

Một bộ FAQ nội bộ cần trả lời:

- Điều gì đã được xác nhận?
- Chức năng nào đang bị ảnh hưởng?
- Những dữ liệu nào có thể hoặc đã bị ảnh hưởng?
- Tôi có cần làm gì không?
- Có nên đổi mật khẩu/API key?
- Dịch vụ còn khả dụng không?
- Khi nào có cập nhật tiếp theo?
- Làm thế nào xác minh đây là thông báo chính thức?
- Ai xử lý yêu cầu liên quan đến dữ liệu?
- Nếu không thấy tài khoản mình trong danh sách, điều đó có nghĩa là gì?

Với câu chưa có evidence, **đáp án là “đang điều tra” và đường escalation**, không tự tạo số liệu hoặc bảo đảm tuyệt đối. Support không nên truy cập forensic payload để trả lời câu hỏi phổ thông.

## 46. Trả lời yêu cầu cụ thể từ một khách hàng doanh nghiệp

Một khách hàng có thể hỏi:

> “Dữ liệu tenant chúng tôi có bị truy cập không? Có bằng chứng gì và chúng tôi cần làm gì?”

Quy trình:

1. Xác minh danh tính và quyền của người hỏi.
2. Map account→canonical tenant/resource IDs.
3. Đối chiếu impacted-resource ledger, không lookup bằng raw self-reported IDs.
4. Lấy bản thông điệp phù hợp phạm vi đã được duyệt.
5. Phân biệt confirmed/no evidence/unknown với telemetry coverage.
6. Không tiết lộ IDs của tenants khác.
7. Không đưa logs chứa PII vào email ngoài policy.
8. Nếu khách hàng cần evidence nâng cao, dùng secure portal và approval.
9. Ghi câu trả lời vào incident communication log.
10. Nếu phát hiện evidence mới, cập nhật lại khách hàng theo process.

**Tham vấn customer success không thay quyền truy cập dữ liệu và legal/privacy review.**

## 47. Công bố rộng và status page

Status page hữu ích cho **khả năng sử dụng dịch vụ**:

- Chức năng tạm vô hiệu hóa.
- Error rate/availability.
- Workaround đã được phê duyệt.
- Mốc khôi phục hoặc “đang đánh giá” khi chưa chắc.
- Nhịp cập nhật.
- Phạm vi vùng/feature.

Nhưng nó không tự thay **customer-specific data-impact notice** hoặc thông báo bắt buộc theo pháp luật. Một status page công khai không nên tiết lộ endpoint exploit path, token, thông tin khách hàng hay forensic raw payload.

Không công bố “fully recovered” chỉ vì HTTP 200 trở lại nếu vẫn còn job queue, data integrity hoặc credential remediation chưa xong.

## 48. Bản sửa/correction sau khi đã gửi thông tin sai

Một ví dụ:

- Bản 1: “Chỉ ảnh hưởng export của tenant A”.
- Bản 2: DB audit phát hiện thêm tenant B trong cùng query path.

Quy trình:

1. Dừng sử dụng thông điệp cũ trong các kênh chưa phát.
2. Đánh giá tác động của thông tin không còn đúng.
3. Xác minh fact ledger cập nhật.
4. Xin approval tương ứng với nhóm đã nhận.
5. Gửi correction nói **điều gì thay đổi** thay vì chỉnh âm thầm bản cũ.
6. Cập nhật danh sách affected recipients.
7. Đối chiếu nghĩa vụ/hạn thông báo mới khi phạm vi đổi.
8. Ghi lại version, người nhận, mốc gửi và delivery status.
9. Đồng bộ Support FAQ, public status và leadership brief.
10. Postmortem vì sao ước lượng ban đầu sai và cải thiện data scoping.

**Thừa nhận và chỉnh sai kịp thời tốt hơn duy trì một thông điệp dễ gây hiểu nhầm.**

## 49. Notification ở ba thời điểm: nghi vấn, xác nhận, phục hồi

Ba điểm thông tin thường có mục đích khác:

**T0 – Initial notice nội bộ:**

- Incident/service ID, nguồn tín hiệu.
- Điều đã biết và mức confidence.
- Rủi ro cần quyết định ngay.
- Hành động đang làm và owner.
- Điều chưa biết và nguồn cần kiểm.

**T1 – Material update:**

- Evidence mới làm scope/severity thay đổi.
- Biện pháp containment đã thực hiện, có hiệu lực hay không.
- Những đối tượng thêm vào/loại ra khỏi phạm vi.
- Legal/privacy notification assessment và action cần thực hiện.
- Thời điểm cập nhật tiếp.

**T2 – Recovery/closure update:**

- Fix đã deploy, kiểm thử và quan sát những gì.
- Vẫn còn residual risk/monitoring nào.
- Khả năng dịch vụ phục hồi đến mức nào.
- Follow-up commitments, contact point và cách yêu cầu hỗ trợ.

**Không cố gộp ba giai đoạn thành một “đã khắc phục” duy nhất** nếu việc điều tra dữ liệu vẫn đang tiếp diễn sau khi chức năng hồi phục.

## 50. Thông báo khi phải tạm vô hiệu hóa chức năng

Một containment như tắt chức năng xuất báo cáo có hai nhóm tác động:

1. **Security:** giảm đường dẫn có thể tạo tác động trái quyền.
2. **Availability/business:** làm gián đoạn tác vụ hợp lệ.

Cần ghi:

- Chức năng nào bị tạm dừng.
- Có còn tác vụ đang chờ hoặc được chạy từ trước không.
- Những nhóm người dùng nào bị ảnh hưởng.
- Workaround an toàn đã duyệt hay không.
- Ai có quyền yêu cầu exception và exception cần guard gì.
- Không công bố deadline phục hồi chính xác nếu chưa có kế hoạch kiểm chứng.
- Bản sửa/rollback có phải giải pháp đã kiểm an toàn không.
- Có thay đổi về dữ liệu đã tạo trước containment không.

Nếu có nhiều channel, bảo đảm status page, support FAQ và account-manager notes thống nhất.

## 51. Thông báo khi đã deploy remediation

“Đã vá” phải phân biệt:

- Code đã merge.
- Artifact đã build.
- Một canary replica đã deploy.
- Toàn bộ replicas/regions liên quan đã deploy.
- Regression tests đã pass.
- Runtime behavior đã được xác minh.
- Jobs/queue/DB stored content cũ đã được xử lý.
- Token/credential có nguy cơ đã revoke/rotate.
- Data-impact investigation đã hoàn tất.

Một thông báo tốt nói rõ:

> “Bản sửa ngăn input trở thành SQL query source đã được triển khai tới [phạm vi đã xác minh] và regression test [mã test] đạt. Chúng tôi tiếp tục rà soát những tác vụ xuất báo cáo đã được tạo trước khi triển khai.”

Không viết “không còn nguy cơ” nếu worker cũ vẫn xử lý queue với đường code trước đó.

## 52. Second-order injection làm thay đổi thời điểm cần thông báo

Một dataflow:

```text
Partner document / user text
   → stored in database
   → async worker / report
   → email/HTML/CSV/tool output
   → user sees or action executes later
```

Điều tra nhập liệu ban đầu có thể kết thúc, nhưng **ảnh hưởng xảy ra sau đó**. Cần thông báo cho:

- Worker/job owners: loại job, queue scope và yêu cầu tạm dừng.
- Data owners: stored items và consumer paths cần rà.
- Product/support: các báo cáo/download có thể bị thu hồi hoặc chạy lại.
- Affected recipients: cần tránh dùng file hoặc thực hiện thao tác gì khi được phê duyệt.

Không hẹn “đã an toàn” chỉ vì API parser mới được sửa; cần xem stored content/backlog/retries và cache.

## 53. Unknown outcome: client timeout không phải rollback

Một client nhận 504, trong khi backend vẫn có thể:

- Commit DB transaction.
- Enqueue export.
- Gửi email.
- Ghi object.
- Gọi tool.
- Retry theo circuit-breaker/queue.

Đối với người ra quyết định, một bản cập nhật cần nói:

> “Outcome của [operation IDs] chưa được xác định vì response path timeout. Đội vận hành đang đối chiếu transaction/job/provider acknowledgments; chưa yêu cầu khách hàng thực hiện lại thao tác để tránh duplicate side effects.”

**Không dặn người dùng bấm lại giao dịch có side effect** nếu chưa có idempotency/reconciliation rõ.

## 54. Tác động liên quan đến credential và quyền truy cập

Một injection dẫn tới khả năng đọc environment/secrets hoặc tool credentials có thể đòi hỏi thông báo khác với một lỗ hổng đọc report.

Cần phân biệt:

- Credentials **có mặt** trong process.
- Credentials **có thể truy cập** theo đường bị khai thác.
- Credentials **được chứng minh đã truy cập**.
- Credentials **đã được dùng** trái quyền.
- Credentials **đã được revoke/rotate**.
- Downstream actions **đã/đang được đối chiếu**.

Thông báo nội bộ có thể yêu cầu IAM owner thu hồi; thông báo khách hàng chỉ nên yêu cầu rotate key nếu scope và hành động đó đã được đánh giá. Không gửi bản token/secret vào thông điệp “để xác nhận token đã tồn tại”.

## 55. Phối hợp legal/privacy mà không tiết lộ chứng cứ tràn lan

Đánh giá notification obligations có thể cần dữ liệu nhạy cảm. Quy trình:

1. Cung cấp **evidence pointer** với quyền phù hợp.
2. Cung cấp bản tóm tắt data categories và impact estimates có assumptions.
3. Ghi timestamp phát hiện và mốc tổ chức nhận biết theo hồ sơ.
4. Xác định nơi dữ liệu/khách hàng/đối tác chịu luật/hợp đồng liên quan.
5. Ghi rõ scope chưa biết và kế hoạch đánh giá tiếp.
6. Hạn chế truy cập tài liệu tư vấn riêng theo quy định áp dụng.
7. Không bỏ qua nghĩa vụ chỉ vì exploit “mới nghi ngờ”; quyết định phải qua đánh giá phù hợp.
8. Không tự tuyên bố có hoặc không có nghĩa vụ thông báo nếu chưa được tư vấn.

**Ranh giới pháp chế là một công việc đánh giá riêng**, không thể tự động suy từ severity score của SIEM.

## 56. Tự động hóa gửi thông báo: nên và không nên

Tự động hóa hữu ích cho:

- Page đúng on-call theo alert policy.
- Tạo incident record từ fields không nhạy cảm.
- Nhắc owner cập nhật fact ledger.
- Kiểm mốc hẹn tiếp theo.
- Kiểm danh sách người phê duyệt.
- Ghi delivery status và message version.
- Đồng bộ support brief đã được phê duyệt.

Không nên tự động:

- Gửi “confirmed data breach” tới mọi khách hàng chỉ vì WAF match.
- Đính kèm raw payload/query logs hoặc token.
- Thay đổi scope và recipients dựa trên một LLM summary không được kiểm.
- Đăng public status hoặc regulator notice không có decision owner.
- Tự động xoay credential/quản trị production chỉ từ nội dung email người lạ nếu thiếu authorization workflow.

Nếu có AI hỗ trợ soạn thảo, **bản xuất bản phải được fact owner và approver phù hợp duyệt**.

## 57. Workflow phê duyệt trước khi gửi

Một workflow nội bộ có thể là:

```text
Draft writer
  → fact verification with service/security/data owners
  → scope and classification check
  → privacy/legal review (if relevant)
  → communication/incident owner approval
  → authorized sender
  → delivery audit + recipient verification
  → schedule follow-up / monitor responses
```

Quy trình khẩn cấp có thể rút gọn theo **pre-approved templates, roles và escalation policy**, nhưng không đồng nghĩa mọi nhân viên có thể gửi external disclosure bằng tài khoản cá nhân.

Một tin nội bộ khẩn để khoanh vùng có thể cần ít approvals hơn thông báo tới cơ quan có thẩm quyền.

## 58. Kiểm tính chính xác của mọi mệnh đề

Trước khi gửi, đặt cạnh từng câu một source:

| Mệnh đề | Source cần có |
|---|---|
| WAF chặn requests | Edge action log, enforcement state |
| Code path đã được sửa | Commit/build/release, source review |
| Đã deploy tới toàn bộ phạm vi | Deployment inventory/canary rollout |
| Không còn job mới | Outbox/queue producer evidence |
| Có data read ngoài tenant | DB audit/result/resource correlation |
| Chưa thấy dữ liệu bị tải xuống | Storage access logs + coverage limits |
| Token đã revoke | IAM/provider audit |
| Chức năng đã phục hồi | Synthetic checks + business workflow tests |
| Có X khách hàng bị ảnh hưởng | Impacted-resource ledger + mapping |
| Cập nhật tiếp vào T | IC-approved cadence/timezone |

**Không có source thì câu đó là giả thuyết hoặc chưa biết**, cần được gắn nhãn tương ứng thay vì diễn đạt như fact.

## 59. Ngôn ngữ và bản địa hóa thông báo

Nếu người nhận ở nhiều ngôn ngữ hoặc múi giờ:

- Giữ một **factual master** được duyệt.
- Dịch nhất quán “confirmed”, “potential”, “investigating” và “no evidence observed”.
- Không bỏ từ thể hiện mức chưa chắc trong bản dịch.
- Giữ UTC time hoặc hiển thị timezone rõ.
- Không dịch sai tên hành động, product feature hoặc đường liên hệ.
- Kiểm văn phong tránh quy kết người dùng/đối tác khi chưa có bằng chứng.
- Có người kiểm ngôn ngữ/thuật ngữ cho notices quan trọng.
- Đồng bộ version và corrections giữa các bản ngôn ngữ.
- Phân biệt thuật ngữ pháp lý theo từng khu vực.

Một sai sót “chưa thấy evidence” → “không xảy ra” trong bản dịch có thể làm thay đổi nghĩa pháp lý và quyết định của khách hàng.

## 60. Khả năng tiếp cận và đọc hiểu

Một thông báo kỹ thuật đúng vẫn có thể vô dụng nếu người nhận không hiểu.

Nguyên tắc:

- Mở đầu bằng ảnh hưởng tới người nhận và việc cần làm.
- Giải thích “injection” bằng ngôn ngữ thông thường khi nói với khách hàng.
- Đưa technical root cause vào phần chi tiết hoặc FAQ.
- Tránh acronyms không giải nghĩa.
- Dùng tiêu đề, đoạn ngắn, link/kênh rõ ràng.
- Hỗ trợ accessible HTML/text formats nếu hệ thống thông báo cho phép.
- Không truyền chỉ dẫn quan trọng chỉ qua hình ảnh.
- Thông tin hỗ trợ rõ ràng khi có khuyết tật/ngôn ngữ khác.
- Không dùng màu sắc làm dấu hiệu duy nhất về urgency.

Người dùng không cần hiểu SQL parser để biết “bạn cần thu hồi token này trước thời điểm X” khi hành động đó đã được xác minh cần thiết.

## 61. Delivery receipts không chứng minh người nhận đã hiểu

Theo dõi:

- Message approved.
- Sender identity.
- Delivery attempt.
- Accepted by email/portal provider.
- Bounce/rejection.
- Recipient acknowledgement nếu policy yêu cầu.
- Follow-up contact.
- Updated/corrected message sent.
- Outcome of required customer action khi đo được và được phép.

Không tự suy “đã đọc” từ email provider accepted status. Nếu cần xác nhận đã nhận thông báo cho tác vụ nhạy cảm, định nghĩa **acknowledgement workflow** và escalation cho người chưa phản hồi.

## 62. Tránh yêu cầu hành động có thể tạo rủi ro mới

Một thông báo “đổi mật khẩu ngay” có thể gây:

- Quá tải reset system.
- Phishing giả mạo.
- Mất khả năng truy cập cho người đang ứng cứu.
- Vô hiệu hóa service integrations.
- Duplicate transactions nếu yêu cầu “thử lại”.
- Tạo file exports mới trong lúc worker còn có bug.

Do đó, trước khi yêu cầu hành động:

1. Xác minh nguy cơ và lý do.
2. Đảm bảo remediation/control liên quan đã hoạt động.
3. Xem thứ tự hành động để tránh phá evidence hoặc business continuity.
4. Có hướng dẫn qua official portal.
5. Chuẩn bị support/on-call capacity.
6. Dự kiến trường hợp không thể thực hiện ngay.
7. Có telemetry đo kết quả mà không vi phạm privacy.

**Đừng dùng customer action làm biện pháp thay thế cho bản vá backend**.

## 63. Phản hồi hai chiều từ stakeholders

Thông báo không chỉ truyền một chiều. Có thể nhận:

- Một khách hàng báo export lạ.
- Đối tác xác nhận đã retry webhook.
- SRE phát hiện old replica chưa nhận fix.
- DB owner tìm thêm tenant trong audit.
- Support báo khách hàng hiểu sai chỉ dẫn.
- Legal/privacy phát hiện trigger bổ sung.
- Security phát hiện nguồn log bị tampering.

Quy trình:

- Nhận phản hồi qua kênh chính thức.
- Phân loại fact vs claim mới.
- Xác minh danh tính người gửi khi dữ liệu nhạy cảm.
- Link phản hồi vào incident record.
- Cập nhật fact ledger và confidence.
- Đánh giá có cần gửi correction/update.
- Không để tin đồn trong chat lan ra ngoài như verified fact.

## 64. Thông báo đóng sự cố và follow-up commitments

Một closing update phù hợp khi:

- Containment không còn yêu cầu hoạt động khẩn cấp.
- Code/config fix đã triển khai ở phạm vi liên quan.
- Positive/negative security tests pass.
- Các job và dữ liệu tồn đọng đã xử lý/giới hạn.
- Impact ledger được phê duyệt ở mức đủ kết luận hoặc uncertainties được nêu.
- Legal/privacy/customer obligations đã được xử lý theo workflow.
- Support có câu trả lời và kênh liên hệ tiếp tục.
- Postmortem/follow-up tasks có owner và due date.

**Đóng incident response phase không đồng nghĩa mọi follow-up đã hoàn tất**. Khi có additional findings sau closure, có thể mở lại hoặc tạo incident liên quan với communication link.

## 65. Các chỉ số của quy trình thông báo

Một chương trình vận hành có thể đo:

| Chỉ số | Mục đích | Không nên hiểu sai |
|---|---|---|
| Time to on-call acknowledgement | Tốc độ tiếp nhận | Không là thời gian xác minh impact |
| Time to IC escalation | Kịp thời chuyển rủi ro | Không khuyến khích escalate vô chọn lọc |
| Time to first fact-based update | Khả năng thông báo minh bạch | Nhanh nhưng sai không phải tốt |
| % messages with fact source | Traceability | Source có thể thiếu coverage |
| % recipients correctly scoped | Privacy/relevance | Không bỏ sót nhóm có nguy cơ |
| Delivery success/bounce rate | Thông báo có tới kênh không | Không tự chứng minh người nhận hiểu |
| Correction turnaround | Sửa thông tin sai | Không che số correction để đẹp chỉ số |
| Overdue update commitments | Quản lý cadence | Không bắt cập nhật rỗng quá dày |
| Unknowns resolved by owner | Tiến độ đánh giá tác động | Unknown có thể hợp lệ khi telemetry thiếu |
| Postmortem action completion | Cải tiến bền vững | Không thay regression tests |

Mục tiêu không phải “zero corrections” bằng cách **không bao giờ gửi thông tin**, mà là giảm thông báo sai, quá chậm hoặc đến sai người.

## 66. Case study 1: WAF chặn SQL-like search, chưa có impact

### Bối cảnh giả định

Một dịch vụ lưu tài liệu kỹ thuật có search box cho phép nhập các ví dụ SQL. WAF liên tục gắn nhãn `SQLi` và chặn một nhóm requests. API query builder sử dụng bound values trong luồng đã kiểm.

### Bằng chứng

```text
Alert: waf.sqli.heuristic
Route: docs.search
Edge action: block
Backend traces matched for blocked request IDs: none in covered logs
Verified DB query construction: constant template + bound values
Residual question: alternate ingress and uninstrumented paths
```

### Ai cần thông báo?

- Security/WAF rule owner: cần giảm false positive và rà routing.
- Service owner/support: chức năng tìm kiếm hợp lệ bị ảnh hưởng.
- Incident commander: nếu false blocks nghiêm trọng ảnh hưởng availability.
- Không mặc nhiên gửi “data breach” cho toàn bộ khách hàng.

### Thông điệp phù hợp

> “Chúng tôi đã xác định các yêu cầu tìm kiếm hợp lệ bị một bộ lọc bảo mật chặn nhầm. Phần kỹ thuật đang điều chỉnh quy tắc cho đúng trường tìm kiếm và xác minh các đường truy vấn liên quan. Hiện chúng tôi chưa có bằng chứng từ phạm vi đã kiểm về truy cập dữ liệu ngoài quyền. Chúng tôi sẽ cập nhật khi thay đổi được triển khai và xác nhận.”

Điều kiện: chỉ dùng khi traffic hợp lệ và query bindings đã được kiểm thực; nếu còn risk nghiêm trọng, không tuyên bố đây chỉ là false positive.

**Bài học:** thông báo có thể là **service-impact notice**, không phải tuyên bố exploitation.

## 67. Case study 2: xác nhận truy cập sai tenant do SQL path

### Bối cảnh giả định

Một repository dùng parameterized SQL cho IDs nhưng thiếu tenant predicate ở một nhánh export. Audit cho thấy principal của tenant A đọc được record thuộc tenant B. Nhóm bảo mật đang xác định số bản ghi và việc export ra ngoài.

### Quyết định thông báo

1. **Escalate ngay:** incident commander, service/DB/data owner, privacy/legal.
2. **Contain:** tạm dừng export action hoặc áp guard tương đương với approval.
3. **Fact ledger:** ghi exact record/tenant IDs trong restricted evidence, không trong bản gửi rộng.
4. **Notification assessment:** xác minh luật/hợp đồng, loại dữ liệu, impacted cohort, deadlines.
5. **Customer-specific view:** mỗi tenant chỉ nhận phạm vi của mình.
6. **Security message:** “confirmed cross-tenant read” khác với “confirmed exfiltration”.
7. **Correction path:** cập nhật khi row count hoặc affected tenants thay đổi.

### Mẫu ngôn ngữ

> “Chúng tôi đã xác nhận một chức năng báo cáo có thể trả về một phần dữ liệu không thuộc phạm vi được phép, và đã xác định việc truy cập ngoài phạm vi tại [tài nguyên/thời gian đã được kiểm]. Chức năng bị ảnh hưởng đã được [hành động containment]. Phạm vi chi tiết và việc dữ liệu có được tải/tiết lộ thêm hay không đang được đối chiếu. Chúng tôi sẽ liên hệ trực tiếp với những bên thuộc phạm vi được xác nhận và hướng dẫn hành động phù hợp.”

Không gửi bản mẫu nếu phần “đã xác nhận” chưa có audit hợp lệ. Việc thông báo tới những bên có nguy cơ nhưng chưa được xác nhận phải do decision owner đánh giá.

**Bài học:** thông báo **bảo vệ đúng tenant** và phân biệt read exposure với downstream exfiltration.

## 68. Case study 3: NoSQL worker tiếp tục xử lý sau khi API trả lỗi

### Bối cảnh giả định

API tạo export job trước validation rồi trả 400. Worker xử lý raw JSON object thành NoSQL filter. Khi đội ứng cứu tạm tắt endpoint, vẫn có backlog jobs đang chờ.

### Rủi ro thông tin

Một status page nói “đã chặn tất cả export jobs” là sai nếu queue chưa được drain/quarantine.

### Các thông báo cần thiết

- **Worker owner:** tạm dừng đúng queue/job type, giữ evidence, không xóa toàn bộ backlog.
- **DB/data owner:** review actual selected resources và tenant scope.
- **SRE:** theo dõi in-flight jobs, retries và idempotency.
- **IC/legal/privacy:** đánh giá exposure và impacted cohort.
- **Support/customer:** nếu export tạm gián đoạn, nói rõ chức năng và next update.

### Bản cập nhật khi tình hình thay đổi

T0:

> “Các yêu cầu tạo export mới đang được chặn theo biện pháp tạm thời. Chúng tôi tiếp tục rà soát những job đã tạo trước thời điểm áp dụng.”

T1 sau kiểm chứng:

> “Đã xác định [số/phạm vi] job còn trong queue; những job này đã được [quarantine/deny/run under safe worker] theo kết quả kiểm thử. Việc đối chiếu data/object access tiếp tục ở [mốc].”

Không thay số lượng job bằng số lượng khách hàng bị ảnh hưởng. **Job accepted**, **job executed**, **object created** và **file downloaded** là bốn trạng thái khác nhau.

## 69. Case study 4: process lạ sau OS command injection

### Bối cảnh giả định

Worker chuyển đổi tài liệu chạy một child process không thuộc allowlist. Nó có quyền truy cập một thư mục tạm và một loại credential. Chưa có kết luận file đọc hay network send.

### Các nhóm cần biết

- Security incident commander, SRE/runtime owner.
- Worker/parser/tool maintainer.
- IAM/secret owner (đánh giá credential scope và rotation).
- Network/egress owner.
- Privacy/legal nếu nghi tài liệu nhạy cảm bị truy cập.
- Khách hàng nếu nghĩa vụ/thông tin bảo vệ người dùng yêu cầu theo kết luận.

### Thông điệp kỹ thuật

> “Có runtime execution anomaly liên quan đến `document-converter`. Chúng tôi đã cô lập workload bị ảnh hưởng, bảo toàn process/egress evidence và đang xác minh khả năng truy cập file/token. Hiện chưa có đủ chứng cứ để kết luận dữ liệu đã được gửi ra ngoài. IAM owner cần xác nhận quyền token và phương án thu hồi theo runbook.”

Không yêu cầu team “chạy lại lệnh lạ” trên production. Không gửi raw command line nếu nó chứa secrets.

**Bài học:** thông báo về **compromise khả dĩ và quyền của process** phải thật cụ thể, không phóng đại outcome.

## 70. Case study 5: stored XSS trong admin dashboard

### Bối cảnh giả định

Một field người dùng có thể chỉnh được render qua `innerHTML` trong admin UI. Nhóm đã xác nhận unsafe DOM construction; chưa biết có admin session nào thực sự bị tác động.

### Ai cần thông báo?

- Frontend/security: chặn sink, deploy safe DOM/text rendering.
- Product/admin owner: tránh hiển thị affected records nếu cần.
- SRE/cache owner: stored data và cache/invalidation.
- Privacy/legal: đánh giá user/admin data và downstream actions.
- Admin users bị ảnh hưởng: theo đánh giá risk/confirmed exposure.
- Support: hướng dẫn truy cập admin portal khi feature bị tạm dừng.

### Nội dung không nên nói

“Đã có token quản trị bị đánh cắp” — nếu mới thấy XSS-capable sink và CSP reports. HttpOnly cookie cũng không tự ngăn mọi action ngoài ý trên browser session.

### Nội dung có căn cứ

> “Chúng tôi đã xác định một điểm hiển thị có khả năng xử lý nội dung người dùng như HTML thay vì văn bản. Chúng tôi đã tạm vô hiệu hóa phần hiển thị liên quan và triển khai thay đổi render an toàn. Việc xác định các phiên quản trị có thể đã xem nội dung này và các hành động liên quan đang được thực hiện.”

Một notice cho người dùng cuối có thể không cần thuật ngữ `innerHTML`, nhưng cần hướng dẫn **hành động cần thiết** nếu có.

## 71. Case study 6: prompt injection bị tool policy từ chối

### Bối cảnh giả định

AI assistant được yêu cầu tóm tắt một tài liệu bên ngoài. Tài liệu chứa câu lệnh muốn model gọi export tool. Model đề xuất tool call; executor từ chối bằng verified authorization guard. Không có tool execution event gắn cùng operation ID trong nguồn audit đã kiểm.

### Phân loại và người nhận

- Tool/AI security owner: kiểm policy/test và dữ liệu đầu vào.
- Incident/SOC: theo dõi attempt pattern.
- Product owner: ảnh hưởng tới chất lượng câu trả lời hoặc user trust.
- Không tự động gửi “đã xuất dữ liệu” cho khách hàng vì đây mới là **blocked tool attempt**.
- Nếu có một đường bypass tool khác hoặc secret leakage, đánh giá incident riêng.

### Mẫu cập nhật

> “Đã ghi nhận một nỗ lực đưa chỉ dẫn từ nội dung bên ngoài vào quy trình trợ lý AI. Hệ thống kiểm quyền công cụ đã từ chối hành động được đề xuất trong các events đã kiểm. Chúng tôi đang đánh giá những luồng công cụ tương tự và bổ sung bài kiểm thử hồi quy. Chưa xác nhận hành động ngoài quyền từ những tool call này.”

**Bài học:** thông báo về prompt injection phải dựa vào **tool authorization và side-effect evidence**, không suy từ lời model đã tạo.

## 72. Case study 7: SSRF liên quan đến cloud credential scope

### Bối cảnh giả định

Một URL importer có thể follow redirect tới destination không thuộc allowlist. Egress logs cho thấy một connect attempt; app runtime có workload identity với một số cloud permissions.

### Điều tra và thông báo

1. Security/network owner xác định actual destination và whether connection established.
2. IAM owner kiểm effective role grants và credential use.
3. Service owner chặn redirects chưa được validate, tách fetcher identity.
4. SRE rà egress policy, không chỉ raw URL allowlist.
5. Privacy/legal đánh giá có data/secret access evidence hay không.
6. IC phân loại attempt, reachable vulnerability, actual credential exposure riêng.
7. Customer notice chỉ phát khi có trigger phù hợp, không dựa vào private-IP string trong log.
8. Không tiết lộ metadata endpoint/internal topology chi tiết trong public note.

Mẫu ngắn nội bộ:

> “Đã xác minh một đường redirect trong URL import chưa tái kiểm destination; runtime egress log ghi [blocked/connected] tới destination ngoài policy. Chúng tôi đang xác định credential access và response handling. URL imports được [tạm tắt/giới hạn] theo quyết định đã ghi. Chưa kết luận có secret exposure.”

**Bài học:** trạng thái network connection và trạng thái data exposure phải được truyền đạt riêng.

## 73. Case study 8: đối tác gửi XML, worker có parser khác

### Bối cảnh giả định

Một vendor tích hợp webhook/XML; API parser reject external entities, nhưng worker tái parse raw XML bằng library khác và có outbound request attempt.

### Stakeholders

- Vendor integration owner.
- XML/parser worker owner và security.
- Egress/SRE.
- Data/Privacy nếu tài nguyên nhạy cảm có thể truy cập.
- Vendor theo hợp đồng, để kiểm dấu vết và phương án ngừng retry nếu cần.
- Incident commander cho quyết định tạm dừng import pipeline.

### Bản yêu cầu đối tác

> “Chúng tôi đang điều tra sự khác biệt xử lý tài liệu XML trong một bước bất đồng bộ của integration. Đề nghị xác nhận các event IDs [opaque references] và lịch retry trong khoảng [UTC window]; vui lòng tạm hoãn retry các jobs bị đánh dấu theo thỏa thuận điều phối. Không gửi lại raw documents qua email. Chúng tôi sẽ xác nhận khi parser controls ở tất cả consumers và luồng import đã được kiểm chứng.”

Tránh khẳng định vendor “đã tấn công” khi XML có thể hợp lệ theo contract hoặc payload nguồn chưa được xác minh.

**Bài học:** vendor communication phải có **shared responsibility**, evidence scope và yêu cầu hành động cụ thể, không phải lời buộc tội.

## 74. Tabletop exercise: diễn tập ba lần thay đổi thông tin

Một cuộc diễn tập có ba “inject” (sự kiện giả lập đưa vào kịch bản):

**Giai đoạn A – Tín hiệu ban đầu**

- WAF báo nhiều requests giống SQLi trên `orders.search`.
- Chưa có backend evidence.
- Security on-call cần thông báo ai?
- Viết bản nội bộ không overclaim data impact.

**Giai đoạn B – Phạm vi tăng**

- Service owner xác nhận raw sort source trong production release.
- DB audit cho thấy ít nhất một query trả record ngoài tenant.
- Cần escalations, privacy/legal review và thông báo cấp nào?
- Tại sao bản khách hàng không được đính kèm danh sách records của tenant khác?

**Giai đoạn C – Khôi phục và correction**

- Fix đã deploy một số replicas, worker cũ còn chạy.
- Bản cập nhật cũ nói “đã sửa toàn bộ” không còn đúng.
- Ai soạn correction, ai duyệt, gửi tới ai?
- Điều kiện nào mới được nói “recovery verified”?

Đầu ra bài tập: stakeholder matrix, fact ledger, ba thông điệp phiên bản, người phê duyệt, delivery log, và kế hoạch update tiếp theo. Không cần payload khai thác thật hoặc customer data thật.

## 75. Tiêu chí chấm một thông điệp

Có thể dùng rubric:

| Tiêu chí | Câu hỏi |
|---|---|
| **Đúng đối tượng** | Người nhận có trách nhiệm/quyền lợi liên quan không? |
| **Đúng mục đích** | Người nhận phải biết hay làm gì? |
| **Đúng bằng chứng** | Mỗi fact có source và time window không? |
| **Đúng độ chắc chắn** | Potential/confirmed/unknown có rõ không? |
| **Đúng phạm vi** | Dữ liệu/tenant/action có được xác minh? |
| **Không lộ thêm** | Không chứa payload/secrets/PII ngoài nhu cầu? |
| **Kịp thời** | Có phù hợp incident cadence và nghĩa vụ? |
| **Dễ hiểu** | Người nhận hiểu next step không? |
| **Có thẩm quyền** | Author/approver/sender đúng role? |
| **Có thể kiểm toán** | Có version, sent time, recipient list, evidence? |
| **Có cập nhật tiếp** | Mốc tiếp theo và owner rõ? |
| **Có phương án sửa sai** | Có correction process nếu fact thay đổi? |

Không “chấm đạt” vì văn phong trấn an nếu thông điệp đã xóa mất uncertainty hoặc đưa ra hành động sai.

## 76. Runbook “Notify stakeholder” cho incident response

Một quy trình có thể dùng khi trực ca:

1. **Nhận alert:** xác nhận ID, nguồn, thời gian, service và người trực.
2. **Xác minh căn bản:** status của guard, parser/sink, impacted asset giả định.
3. **Ghi incident record:** verified facts, unknowns, evidence pointers.
4. **Escalate nội bộ:** theo risk và action cần thiết, không đợi full POC.
5. **Bổ nhiệm incident commander:** nếu sự kiện có tác động/khẩn cấp đủ điều kiện.
6. **Xác định người nhận:** service, SRE, DB, IAM, legal/privacy, product/support.
7. **Chọn channel:** restricted kỹ thuật; kênh chính thức cho bên ngoài.
8. **Viết thông điệp T0:** điều đã biết, chưa biết, containment, owner, next update.
9. **Fact-check:** source, version, timestamp, data/tenant scopes.
10. **Đánh giá nghĩa vụ:** chuyển legal/privacy nếu có data/regulatory/contract triggers.
11. **Approve và gửi:** kiểm recipient permissions, delivery và audit.
12. **Theo dõi phản hồi:** bounce, acknowledgement, evidence mới.
13. **Cập nhật fact ledger:** DB/queue/tool/egress outcomes, phạm vi mới.
14. **Gửi material update:** khi scope/impact/action thay đổi, sớm hơn lịch nếu cần.
15. **Sửa sai:** version và correction rõ, không chỉnh âm thầm.
16. **Phối hợp recovery:** fix deploy, canary, regression, queue/old replica review.
17. **Thông báo phục hồi:** sau verification, không thay impact assessment.
18. **Đóng và lưu vết:** approver, evidence/recipient records, legal/privacy action, postmortem.
19. **Cải tiến:** tabletop exercises, templates, delivery channels, monitoring.

Runbook cần được tích hợp với incident process hiện hữu; không để một bài học thay policy chính thức của tổ chức.

## 77. Checklist trước khi gửi thông báo

- [ ] Đã xác minh incident ID, service, environment và time window.
- [ ] Có người chịu trách nhiệm incident và communication.
- [ ] Người nhận được chọn theo role/tenant/impact, không gửi rộng vô lý.
- [ ] Rủi ro injection được mô tả theo đúng sink/authority boundary.
- [ ] Phân biệt suspicious input, blocked, unsafe construction, confirmed effect.
- [ ] Từng mệnh đề “đã xác nhận” có evidence source.
- [ ] Không lấy WAF/SAST severity làm kết luận data breach.
- [ ] Confidence và severity được tách.
- [ ] Phạm vi records/tenants/actions có nguồn tính và uncertainty.
- [ ] Đã xem DB/queue/object/network/tool side effects khi liên quan.
- [ ] Đã xét stored/second-order effects và worker backlog.
- [ ] Mốc thời gian có timezone và clock/ingestion caveats.
- [ ] Không khẳng định “no impact” khi telemetry không đầy đủ.
- [ ] Biện pháp containment nêu đúng phạm vi và tình trạng áp dụng.
- [ ] Không nói “fully remediated” khi mới merge code/chạy một canary.
- [ ] Yêu cầu hành động của người nhận có mục đích và thực hiện được.
- [ ] Không yêu cầu reset credential nếu chưa đánh giá cần thiết.
- [ ] Không hướng khách hàng tới links/token attachments đáng ngờ.
- [ ] Không đưa raw payload, secrets, PII hoặc exploit details vào kênh không được phép.
- [ ] Có privacy/legal assessment khi có data/contract/regulatory triggers.
- [ ] Thông điệp phù hợp ngôn ngữ, readability và accessibility.
- [ ] Channel, sender và reply/escalation path là chính thức.
- [ ] Recipient mapping đúng tenant, không lộ danh sách người khác.
- [ ] Author, fact owner, approver và sender được ghi rõ.
- [ ] Có version, approved time, send time, delivery record.
- [ ] Bản mới không mâu thuẫn bản cũ; nếu khác đã có correction.
- [ ] Support FAQ, status page và account manager brief nhất quán.
- [ ] Next update hoặc cách nhận update đã được định nghĩa.
- [ ] Những câu hỏi chưa rõ có owner, evidence cần bổ sung và milestone.
- [ ] Không tự suy nghĩa vụ/pháp luật từ mẫu chung.
- [ ] Người nhận có phương thức xác thực thông báo.
- [ ] Phản hồi và phát hiện mới được liên kết vào incident record.
- [ ] Close-out notice chỉ sau verification và xử lý residual risks.
- [ ] Postmortem có hoạt động cải thiện notification workflow.

## 78. Những lỗi truyền thông thường gặp

### “Đợi đủ forensic rồi mới nói với on-call”

Không. Khi có rủi ro khẩn, escalation nội bộ là điều kiện để bảo vệ hệ thống. Đánh dấu điều chưa rõ thay vì im lặng.

### “Cảnh báo bị WAF chặn = chắc chắn không có sự cố”

Không. Có thể có ingress khác hoặc worker đã nhận data trước đó. Thông báo theo phạm vi evidence.

### “Dùng từ breach để lãnh đạo chú ý”

Không. Dùng mô tả risk và urgency chính xác; breach là phân loại có tiêu chí.

### “Gửi raw payload để mọi người hiểu”

Không cần và có thể gây lộ thêm hoặc khiến nội dung được diễn giải trong công cụ khác.

### “Một email chung cho tất cả tenants là nhanh nhất”

Có thể gây lộ danh tính hoặc scope ngoài người nhận. Dùng tenant-scoped recipients và bản được duyệt.

### “Chỉ một thông báo mở đầu là đủ”

Không nếu scope, tác động, mitigations, recovery hoặc nghĩa vụ thay đổi. Cần material updates và closing note.

### “Nếu chưa có kết luận thì nói không có tác động”

Sai. Nói “đang xác minh” hoặc “chưa quan sát thấy trong phạm vi nguồn đã kiểm” với limitation.

### “Đã gửi email tức là khách hàng đã nhận và hiểu”

Không. Delivery, bounce và acknowledgement là những trạng thái khác nhau.

### “Thông báo khách hàng giống báo cáo debug”

Không. Khách hàng cần biết tác động và hành động; internal topology/exploit detail thuộc kênh kỹ thuật có kiểm soát.

### “AI tóm tắt incident rồi tự gửi ra ngoài”

Không. Nội dung có thể chứa untrusted prompt text, secrets hoặc suy diễn. Cần human fact-check và approval.

### “Bản cập nhật sai có thể sửa bằng cách xóa tin nhắn cũ”

Không. Cần correction rõ và audit trail.

### “Phục hồi API HTTP 200 đồng nghĩa toàn bộ incident đã xử lý xong”

Không. Queue, stored XSS, data impact và credential scope còn có thể chưa xử lý.

## 79. Bài tập thực hành: soạn notification package

Cho một tình huống **giả định**:

```text
WAF detects SQL-like request on report export route.
Code review identifies raw dynamic sort in deployed repository.
DB audit shows one unexpected report query, tenant impact unknown.
Incident commander disables dynamic sorting.
Export worker continues processing jobs created earlier.
No verified exfiltration evidence yet.
```

### Nhiệm vụ

1. Xác định 5 nhóm người nhận và mục tiêu thông báo từng nhóm.
2. Viết bản cập nhật nội bộ ngắn phân biệt confirmed construction và unknown impact.
3. Viết yêu cầu DB owner/worker owner thu thập evidence không chứa raw PII.
4. Viết bản thông báo về gián đoạn chức năng cho khách hàng khi đã được duyệt.
5. Xác định mệnh đề cần legal/privacy review trước external notice.
6. Lập fact ledger gồm ít nhất ba facts và ba unknowns.
7. Thiết kế recipient selection tránh tiết lộ tenant IDs ngoài scope.
8. Xây material-update trigger khi DB audit tìm thấy wrong-tenant read.
9. Viết correction nếu bản đầu lỡ khẳng định không có job đang xử lý.
10. Xác định điều kiện để phát thông báo recovery.

### Gợi ý tiêu chí đánh giá

Một bài làm đạt yêu cầu khi:

- Không khẳng định data theft từ một WAF/SAST alert.
- Vẫn kịp thời chuyển risk cho incident commander và data/privacy owners.
- Ghi rõ worker backlog là một điểm chưa hoàn tất.
- Chọn đối tượng/kênh và authorization hợp lý.
- Có action, owner, approval và next update.
- Không đưa payload/PII/tokens vào communications.
- Chấp nhận gửi correction khi facts đổi.
- Tách functional recovery và final impact classification.

## 80. Tổng kết

**Notify stakeholder** là năng lực ứng phó sự cố giúp chuyển các phát hiện kỹ thuật về injection thành **quyết định đúng, hành động phối hợp và thông tin có thể tin cậy** cho những người bị ảnh hưởng.

Sáu nguyên tắc cốt lõi:

1. **Thông báo theo bằng chứng, không theo vẻ ngoài payload.** WAF match, SAST finding, unsafe SQL/NoSQL construction và confirmed data access là những mức khác nhau.
2. **Đúng người – đúng mục đích – đúng kênh.** Security, SRE, DB, IC, legal/privacy, lãnh đạo, support, khách hàng và đối tác cần các lớp thông tin khác nhau.
3. **Nói rõ điều chưa biết.** Đưa nguồn, time window, uncertainty, owner và kế hoạch xác minh; không tự thay Unknown bằng “không xảy ra”.
4. **Giữ quyền riêng tư và integrity của chứng cứ.** Hạn chế raw payload, dữ liệu nhiều tenants, secrets, exploit details và untrusted instructions trong thông điệp.
5. **Cập nhật và đính chính có trách nhiệm.** Version, approvals, recipient log, delivery status, follow-up và correction là một phần của sự cố, không phải phụ lục hành chính.
6. **Gắn thông báo với bảo vệ thực tế.** Containment, source–sink remediation, authorization, regression tests, queue/tool side-effect verification và recovery phải có bằng chứng riêng.

Một chu trình có thể áp dụng:

```text
Verify alert and classify confidence
  → open restricted fact ledger
  → identify decision/action stakeholders
  → draft factual, audience-specific update
  → review privacy, legal and business obligations
  → approve and send via trusted channels
  → log recipient/version/delivery
  → monitor evidence and update/correct messages
  → verify remediation and customer impact
  → issue closure/follow-up and improve runbook
```

Mục tiêu không phải gửi nhiều thông điệp nhất hay nhanh chóng đưa ra lời trấn an tuyệt đối, mà là **giúp từng bên liên quan có đủ thông tin chính xác và kịp thời để bảo vệ tài nguyên, ra quyết định và phục hồi một cách có trách nhiệm**, kể cả khi điều tra injection vẫn còn những điều chưa thể xác nhận.



