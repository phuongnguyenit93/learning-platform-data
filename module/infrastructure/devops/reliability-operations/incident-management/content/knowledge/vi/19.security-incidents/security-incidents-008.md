# Giới hạn chia sẻ thông tin nhạy cảm trong kênh xử lý chung

> **Chương:** Sự cố bảo mật  
> **Module:** `DEVOPS_INCIDENT_MANAGEMENT`  
> **Trọng tâm:** Trong một sự cố, nhiều nhóm cần phối hợp nhanh qua chat, bridge, ticket, paging và tài liệu chung. Tuy nhiên, các kênh này thường có thành viên, bot, bản sao lưu, thông báo và thời hạn lưu khác nhau. Chia sẻ quá mức có thể tạo thêm sự cố dữ liệu, làm lộ credential, PII, dấu vết điều tra hoặc thông tin giúp đối tượng né kiểm soát. Bài học hướng dẫn **chọn đúng kênh, đúng người, đúng mức chi tiết và đúng thời gian**, đồng thời vẫn cung cấp đủ thông tin để Incident Command, Security IR và SRE hành động hiệu quả.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện thông tin nhạy cảm trong incident: password, token, private key, PII, payment data, customer payload, audit details, IOC, lỗ hổng, legal advice và thông tin điều tra.
2. Phân biệt **kênh phối hợp chung**, **kênh hạn chế theo case**, **kho bằng chứng**, **hệ quản lý bí mật** và **kênh công bố bên ngoài**.
3. Áp dụng **data classification, need-to-know, least privilege và data minimization** khi chia sẻ thông tin.
4. Chọn nội dung tối thiểu cần gửi để người nhận hiểu tác động, quyết định và hành động mà không cần nhận raw secret hoặc toàn bộ dữ liệu gốc.
5. Dùng reference có phân quyền, bản trích, redaction và tóm tắt đã xác minh thay cho file/log/payload nhạy cảm.
6. Đánh giá rủi ro từ thành viên khách, bot, webhook, notification preview, transcript, search index, export và lịch sử retention.
7. Xử lý tình huống kênh chat/email/ticket có thể bị chiếm hoặc không còn đáng tin; xác minh danh tính và dùng kênh dự phòng.
8. Biết cách xử lý khi secret/PII đã bị gửi nhầm: hạn chế truy cập, bảo toàn audit, đánh giá phạm vi, revoke/rotate khi cần và thông báo đúng thẩm quyền.
9. Phân biệt quyền xem, tải xuống, chuyển tiếp, mời thành viên và thay đổi retention; thiết lập access review và break-glass có kiểm soát.
10. Tổ chức tabletop, runbook và postmortem không đổ lỗi để giảm nguy cơ rò rỉ trong quá trình ứng phó.

## 2. Vì sao kênh xử lý chung dễ tạo thêm sự cố?

Khi production gặp sự cố, người trực thường cần phản hồi trong vài phút. Một kỹ sư có thể paste nhanh request headers, ảnh dashboard hoặc một đoạn log để hỏi đồng nghiệp. Đoạn đó vô tình chứa bearer token, email khách hàng, session cookie hoặc dữ liệu của nhiều tenant. Sau khi tin nhắn được gửi, nội dung có thể đã đi tới:

- Tất cả thành viên trong channel, kể cả người không tham gia incident.
- Thành viên khách hoặc vendor có quyền truy cập channel.
- Bot tích hợp, notification service, mobile preview hoặc email digest.
- Search index, transcript, export, backup và hệ thống retention.
- Người đã rời nhóm nhưng vẫn có bản tải hoặc ảnh chụp.
- Công cụ phân tích/automation được cấp quyền đọc channel.

Xóa tin nhắn khỏi giao diện không bảo đảm mọi bản sao đã biến mất. Việc xóa còn có thể phá dấu vết cần thiết để điều tra **ai đã nhận, lúc nào và nội dung nào được chia sẻ**.

**Nguyên tắc làm việc:** kênh chung dùng để điều phối, không mặc định là nơi lưu hoặc phát tán raw evidence. Chỉ chia sẻ phần cần thiết cho nhiệm vụ; dữ liệu gốc được lưu trong hệ thống có quyền và audit phù hợp.

## 3. Kênh chung, kênh hạn chế và kho dữ liệu có mục đích khác nhau

| Không gian | Mục đích | Nội dung phù hợp | Nội dung không nên mặc định đưa vào |
| --- | --- | --- | --- |
| **Incident channel/bridge chung** | Điều phối, phân công, status và quyết định vận hành | Incident ID, service impact, owner, SLI tổng hợp, action, evidence reference | Raw token, private key, full customer payload, dump, legal advice |
| **Restricted security channel** | Thảo luận phát hiện, phạm vi và biện pháp bảo mật với người được cấp quyền | Principal/resource references, IOC đã phân loại, findings và uncertainty cần cho IR | Bí mật xác thực thô nếu không cần thiết; dữ liệu cá nhân không liên quan |
| **Evidence vault/case workspace** | Lưu bản gốc, bản thu, manifest, chain of custody và working copy | Raw audit, file forensic, dữ liệu nhạy cảm theo scope được duyệt | Chia sẻ mặc định cho mọi người trong incident |
| **Secrets manager/KMS/PKI** | Cấp phát và quản lý credential/khóa | Secret value, private key, version, access policy | Paste secret vào chat để người khác copy |
| **Ticket/change system** | Owner, deadline, approval, action và reference | Mô tả đã làm sạch, change ID, evidence ref, risk và acceptance test | Raw dump hoặc log chứa secret/PII |
| **Status page/customer portal** | Thông báo đã duyệt cho người dùng | Chức năng bị ảnh hưởng, hướng dẫn, mốc update | Chi tiết nội bộ, raw IOC, thông tin điều tra chưa duyệt |
| **Email/partner portal** | Phối hợp với đối tác theo mục đích | Request IDs, time window, key identifier không nhạy cảm, câu hỏi cụ thể | Secret thật, dữ liệu tenant khác hoặc file rộng hơn cần thiết |

Một channel mang tên “security” không tự động an toàn. Cần kiểm tra **membership, guest access, app integrations, retention, export, admin permissions và identity assurance**. Tên channel chỉ là nhãn, không phải kiểm soát.

### 3.1. Kênh điều phối không phải nguồn sự thật duy nhất

Chat có thể tiện cho quyết định nhanh nhưng không nên là nơi duy nhất giữ:

- Timeline chính thức và quyết định được phê duyệt.
- Raw evidence và chain of custody.
- Bản thông báo đã duyệt và recipient list.
- Danh sách credential, key reference và access grant.
- Kết quả đối soát dữ liệu hoặc recovery gates.

Dùng hệ thống phù hợp làm nguồn chính thức, rồi chia sẻ **link/reference có quyền truy cập** trong channel. Khi chat không khả dụng, team vẫn phải có cách tìm incident record, owner và quyết định hiện hành.

## 4. Phân loại thông tin trước khi chia sẻ

Một mô hình phân loại thực tế cần đủ đơn giản để người trực sử dụng nhanh, nhưng đủ rõ để quyết định kênh.

| Cấp tham khảo | Ví dụ | Quy tắc chia sẻ |
| --- | --- | --- |
| **Public** | Status page đã phát hành, hướng dẫn công khai | Chỉ dùng bản đã được duyệt để công bố |
| **Internal** | Incident ID, tên service nội bộ, SLI tổng hợp, owner và deadline | Nhân viên có nhu cầu công việc, theo policy |
| **Restricted** | Principal references, chi tiết IAM, IOC, phạm vi tenant, audit excerpts, topology nhạy cảm | Thành viên được giao nhiệm vụ và được cấp quyền theo case |
| **Highly restricted** | Raw PII, payment payload, token, private key, forensic image, legal material đặc biệt | Kho chuyên dụng, nhóm được ủy quyền, audit và kiểm soát xuất |

Đây là **mô hình minh họa**, không thay thế taxonomy phân loại dữ liệu của tổ chức. Nếu chính sách hiện có quy định nhãn, mức bảo vệ, quốc gia lưu trữ hoặc người phê duyệt khác, phải áp dụng chính sách đó.

### 4.1. Phân loại theo nội dung, không theo tên file

Một file tên `debug.log` có thể chứa:

- Header `Authorization`.
- Email hoặc địa chỉ IP của khách hàng.
- Request body có dữ liệu cá nhân.
- Session ID hoặc reset link.
- Tên bucket, account, endpoint nội bộ.
- Query có thông tin nghiệp vụ nhạy cảm.

Một screenshot “chỉ có dashboard” cũng có thể lộ tên tenant, account, URL quản trị, filter và dữ liệu truy vấn. **Mọi artifact phải được kiểm tra nội dung và metadata trước khi chia sẻ.**

### 4.2. Mức nhạy cảm có thể thay đổi theo ngữ cảnh

Một hostname nội bộ bình thường có thể trở nên nhạy cảm nếu giúp xác định control plane đang bị nghi. Một IP public có thể được công bố trong báo cáo threat intelligence đã duyệt, nhưng IOC chưa xử lý có thể làm lộ cách phát hiện hoặc nguồn điều tra. Phân loại phải xét **người nhận, mục đích, thời điểm và rủi ro hiện tại**, không chỉ loại dữ liệu.

## 5. Nguyên tắc need-to-know và data minimization

Trước khi gửi một nội dung, tự hỏi:

1. Người nhận có nhiệm vụ cụ thể nào cần thông tin này?
2. Họ cần raw value hay chỉ cần reference, kết quả, trạng thái hoặc một phần đã làm sạch?
3. Có thể thay định danh trực tiếp bằng alias/reference không?
4. Có thể giới hạn time range, tenant, region, record count hoặc field không?
5. Kênh hiện tại có đúng quyền, retention và audit không?
6. Thông tin có tạo rủi ro nếu notification preview hoặc export bị lộ?
7. Ai chịu trách nhiệm nếu người nhận cần truy cập bản gốc?

### 5.1. Chia sẻ theo mức cần thiết

| Nhu cầu | Cách chia sẻ phù hợp hơn |
| --- | --- |
| SRE cần biết lỗi xác thực tăng ở provider nào | Gửi metric đã tổng hợp, provider alias và time window |
| Security cần kiểm tra một access event | Gửi evidence ID và principal reference có phân quyền |
| Data Owner cần đối soát giao dịch | Dùng business IDs trong hệ dữ liệu được duyệt, giới hạn cohort |
| IC cần biết tác động và quyết định | Tóm tắt verified facts, risk, owner và next update |
| Communications cần viết thông báo | Cung cấp approved claims và unknowns, không gửi raw forensic export |
| Partner cần đối chiếu request | Gửi request IDs, timestamps, integration reference và câu hỏi cụ thể |
| Người trực cần rotate credential | Gửi secret reference/version và quy trình vault, không gửi secret value |

### 5.2. Thông tin tối thiểu không có nghĩa là thông tin mơ hồ

Không viết “có vấn đề ở một chỗ” rồi mong người nhận tự đoán. Một thông điệp đã làm sạch vẫn phải đủ để hành động:

- Service/region/cohort bị ảnh hưởng.
- Triệu chứng và mốc thời gian.
- Severity và mức chắc chắn.
- Hành động cần thực hiện.
- Owner và deadline.
- Evidence reference có quyền truy cập.
- Điều kiện thành công và next update.

## 6. Những loại thông tin đặc biệt cần bảo vệ

| Loại | Ví dụ | Rủi ro khi chia sẻ rộng |
| --- | --- | --- |
| **Authentication secrets** | Password, API key, bearer/refresh token, cookie, private key | Chiếm quyền hoặc duy trì truy cập trái phép |
| **Recovery factors** | MFA recovery codes, reset links, backup codes | Vượt qua kiểm soát danh tính |
| **Personal data** | Email, phone, address, identity number, IP liên kết cá nhân | Vi phạm riêng tư, lộ danh tính |
| **Payment/financial data** | Card data, transaction payload, bank references | Gian lận, lộ dữ liệu tài chính |
| **Customer content** | Request/response body, attachments, support transcripts | Lộ thông tin khách hàng và tenant khác |
| **Security telemetry** | IOC, detection logic, EDR details, exploit indicators | Giúp đối tượng né detection hoặc khai thác |
| **Infrastructure details** | Internal endpoints, admin URLs, topology, role names | Tăng khả năng định vị bề mặt tấn công |
| **Forensic material** | Memory dump, disk image, malware sample, raw audit export | Chứa nhiều dữ liệu nhạy cảm, khó kiểm soát |
| **Legal/privacy material** | Legal advice, notification assessment, privileged communication | Lộ thông tin bị giới hạn hoặc ảnh hưởng xử lý pháp lý |
| **Employee data** | Personnel records, disciplinary details, identity investigations | Lộ dữ liệu nhân sự và gây tổn hại cá nhân |

Không phải mọi IP, user ID hoặc IOC đều có cùng mức nhạy cảm. Phân loại dựa trên dữ liệu thực tế và policy; tránh cả hai thái cực **chia sẻ hết** và **che mọi thứ đến mức không thể ứng phó**.

## 7. Dùng reference an toàn thay cho secret và raw evidence

Một reference có thể chỉ ra **vị trí và phạm vi dữ liệu** mà người có quyền có thể truy cập.

### 7.1. Ví dụ không an toàn và cách thay thế

| Không nên gửi trong kênh chung | Cách thay thế |
| --- | --- |
| `Authorization: Bearer [raw-token]` | `credential_ref=payments/provider-b/v2`, `auth_failure_count=...` |
| Toàn bộ customer request body | `request_ref=REQ-...`, `field_class=payment_metadata`, bản trích đã duyệt |
| Raw database export | `evidence_ref=EVD-...`, `cohort=region-a`, `time_window=...` |
| Private key/certificate bundle chứa private key | `key_version_ref=KMS/...`, `rotation_status=...` |
| File memory dump | `forensic_artifact_ref=CASE/...`, `collection_status=...` |
| Ảnh chụp có email/tenant IDs | Screenshot đã redacted hoặc metric tổng hợp |
| Link mở công khai | Link có xác thực, scope, expiry và access audit theo policy |

### 7.2. Mẫu thông điệp điều phối đã làm sạch

```text
INCIDENT: SEC-2026-018
SERVICE: checkout-callback
REGION: region-a
OBSERVED: authentication failures tăng từ 09:12Z
IMPACT: callback completion giảm ở cohort đã xác định
ACTION: SRE kiểm tra consumer version và kết nối provider
SECURITY: kiểm tra access event theo evidence ref EVD-2026-042
OWNER: payments-sre-oncall / security-incident-lead
NEXT UPDATE: 09:30Z

Sensitive payloads and credentials remain in the restricted case store.
```

Mẫu này vẫn nêu rõ service, vùng, triệu chứng, hành động và owner. Người cần raw evidence sẽ xin quyền theo case process.

### 7.3. Reference không phải bí mật thứ hai

Một URI/reference có thể trở thành nhạy cảm nếu nó:

- Chứa signed query string hoặc bearer token.
- Cho phép truy cập file mà không xác thực.
- Lộ tenant/customer IDs hoặc đường dẫn quản trị.
- Có quyền truy cập lâu dài và dễ chuyển tiếp.
- Có thể đoán hoặc enumerate để truy cập tài liệu khác.

Dùng **reference không mang quyền truy cập** khi có thể; xác thực và phân quyền ở hệ đích. Nếu signed link là bắt buộc, áp scope, expiry, recipient restrictions và audit theo policy.

## 8. Kênh chat và bridge: kiểm tra thành viên trước khi chia sẻ

Một channel được tạo cho incident có thể tự động kế thừa membership từ nhóm lớn. Trước khi đưa thông tin restricted vào, kiểm tra:

- Ai đang là thành viên và vai trò của họ?
- Có guest, contractor, vendor hoặc tài khoản liên kết ngoài không?
- Bot nào có quyền đọc, lưu hoặc chuyển tiếp nội dung?
- Channel có được đồng bộ tới mobile, email, transcript hoặc data lake không?
- Thành viên có thể export, tạo public link hoặc mời người khác không?
- Lịch sử có còn hiển thị cho người vừa được thêm không?
- Khi đóng incident, ai review và thu hồi membership?

### 8.1. Không dùng số lượng người làm thước đo hiệu quả

Mời toàn bộ engineering vào một channel có thể tăng tốc ở một số việc, nhưng đồng thời làm tăng số bản sao, notification và người phải kiểm soát. Tốt hơn là:

- Một channel điều phối với status/action đã làm sạch.
- Một nhóm restricted cho các trao đổi Security cần thiết.
- Evidence store cho bản gốc và file nhạy cảm.
- Các owner được mời theo nhiệm vụ, có thời hạn review.

Nếu tổ chức có mô hình khác, điều quan trọng là **quyền và nội dung phải khớp nhau**, không phải số channel.

## 9. Bot, webhook, transcript và notification cũng là người nhận

Khi người dùng gửi tin nhắn, nội dung có thể được xử lý bởi nhiều hệ phụ trợ.

| Thành phần | Câu hỏi cần kiểm tra |
| --- | --- |
| **Chat bot** | Bot có đọc toàn channel, lưu message hoặc chuyển tới API bên ngoài? |
| **Webhook** | Destination có được duyệt, xác thực và kiểm soát quyền? |
| **Search/index** | Nội dung có được lập chỉ mục lâu hơn retention của channel? |
| **Email digest** | Notification có gửi raw text tới mailbox/thiết bị khác? |
| **Mobile preview** | Secret/PII có hiện trên màn hình khóa? |
| **Recording/transcript** | Bridge có ghi âm/chuyển giọng nói thành văn bản và lưu ở đâu? |
| **Analytics/export** | Admin hoặc connector có thể export toàn bộ lịch sử? |
| **Backup/retention** | Xóa message có xóa bản sao và backup không? |
| **AI/automation integration** | Connector nào có quyền đọc, tóm tắt hoặc lưu nội dung? |
| **Guest federation** | Nội dung có được chia sẻ qua workspace/tổ chức khác? |

Không mặc định bot nội bộ an toàn chỉ vì được cài bởi admin. Mọi integration có quyền đọc incident channel cần owner, purpose, data handling, retention, access review và phương án revoke.

### 9.1. Notification preview

Ngay cả khi người nhận mở ứng dụng bằng MFA, preview trên màn hình khóa hoặc email digest có thể hiển thị nội dung nhạy cảm. Với channel restricted, cấu hình preview/notification theo policy và **không đưa raw secret/PII vào tiêu đề hoặc dòng đầu tin nhắn**.

## 10. Ticket, issue tracker và tài liệu dùng chung

Ticket thường có vòng đời dài hơn chat và được chuyển nhóm. Một issue có thể được chia sẻ với vendor, link vào release notes hoặc index trên hệ thống tìm kiếm.

Trước khi ghi nội dung:

- Chọn project/space có quyền đúng.
- Kiểm tra watchers, subscribers, guest và integration.
- Dùng summary đã làm sạch và evidence reference.
- Không đính kèm raw logs hoặc dump nếu kho case chuyên dụng đã có.
- Ghi approval/change ID và owner, không ghi credential.
- Kiểm tra lịch sử edit, attachment version, comment visibility và export.
- Khi ticket chuyển nhóm, review lại quyền và nội dung nhạy cảm.

### 10.1. Mẫu ticket hành động

```text
Title: Verify callback authentication failures after credential change
Incident: SEC-2026-018
Service/region: checkout-callback / region-a
Observed window: 09:12–09:25 UTC
Summary: Authentication failures increased after approved change.
Evidence reference: EVD-2026-042 (restricted access)
Action: Confirm consumer credential version and provider response class.
Do not attach: raw authorization headers, customer payloads, private keys.
Owner: payments-sre
Due: 09:35 UTC
Acceptance:
- New credential accepted by authorized test flow.
- Old credential denied per Security validation.
- Callback completion and pending reconciliation checked.
```

Ticket đủ để điều phối. Nếu người thực hiện cần xem evidence gốc, họ sử dụng access request có audit thay vì mở rộng quyền của cả ticket.

## 11. Email và trao đổi với đối tác

Email dễ bị forward, auto-archive, gửi nhầm người hoặc nằm trong mailbox có quyền khác với incident channel. Với nội dung nhạy cảm:

1. Xác thực người nhận qua contact đã lưu hoặc portal chính thức.
2. Dùng recipient tối thiểu; kiểm tra CC/BCC và mailing lists.
3. Không đính kèm secret, raw forensic export hoặc customer dump nếu không có quy trình chia sẻ được duyệt.
4. Dùng reference và time window cụ thể.
5. Chọn secure portal/transfer channel nếu cần artifact.
6. Xác định retention, người nhận, quyền tải và nghĩa vụ xóa/chuyển giao.
7. Ghi lại ai gửi, ai nhận, approval và thời điểm.
8. Nếu gửi nhầm, kích hoạt quy trình incident riêng cho disclosure và đánh giá bản sao/recipient.

**Không coi “đã mã hóa email” là đủ.** Cần xem người nhận, endpoint, key management, quyền forward, file storage và audit.

### 11.1. Mẫu trao đổi với đối tác

```text
Subject: Coordination request — integration reference INT-042

Chúng tôi đang điều tra một vấn đề xác thực liên quan đến
integration INT-042 trong khoảng 09:00–09:30 UTC.

Đề nghị đầu mối được ủy quyền:
- Đối chiếu request references: REQ-... / REQ-...
- Xác nhận trạng thái key identifier: KEY-REF-...
- Bảo toàn audit records trong time window nêu trên.
- Cung cấp thời điểm revoke có hiệu lực và session semantics.
- Chỉ định technical/security owner cho việc phối hợp.

Chúng tôi chưa kết luận phạm vi truy cập dữ liệu.
Vui lòng phản hồi qua portal/kênh đã xác thực theo thỏa thuận.
Incident reference: SEC-2026-018
```

Không đưa API key, password hoặc dữ liệu khách hàng vào email để “giúp đối tác tra nhanh”.

## 12. Kênh bị nghi xâm nhập: ngừng tin cậy và xác minh ngoài băng

Nếu incident liên quan SSO, chat, email, ticket, paging hoặc collaboration platform, những chỉ thị trong kênh có thể bị giả mạo hoặc đọc bởi đối tượng không được phép.

### 12.1. Dấu hiệu cần đánh giá

- Thành viên hoặc guest được thêm bất thường.
- Bot/webhook mới có quyền đọc hoặc forward nội dung.
- Có thay đổi retention/export hoặc access policy không được phê duyệt.
- Tin nhắn yêu cầu gửi secret, bật quyền admin hoặc tắt logging.
- Một người tự nhận là approver nhưng danh tính không xác minh được.
- Notification/audit của nền tảng mất hoặc thay đổi bất thường.
- Có dấu hiệu session/token của người điều phối bị chiếm.

### 12.2. Phản ứng phù hợp

1. Báo SIL/IC qua đường liên lạc dự phòng đã xác thực.
2. Tạm dừng chia sẻ dữ liệu nhạy cảm qua kênh nghi vấn.
3. Xác minh danh tính và authority của người yêu cầu thao tác nhạy cảm qua contact độc lập.
4. Kiểm tra membership, sessions, bot, webhook, export và audit của nền tảng.
5. Chuyển coordination sang kênh dự phòng đã chuẩn bị.
6. Bảo toàn audit và evidence theo playbook.
7. Đánh giá secret/PII đã được gửi trong thời gian nghi vấn; rotate/revoke khi cần.
8. Chỉ đưa kênh cũ trở lại sử dụng sau khi owner xác minh và phê duyệt.

Không gửi thông tin nhạy cảm sang một channel mới chỉ vì channel cũ có vấn đề; **kênh dự phòng phải được xác thực trước**.

## 13. Redaction: tạo bản chia sẻ an toàn từ dữ liệu gốc

Redaction là loại bỏ hoặc thay thế phần dữ liệu không cần cho mục đích chia sẻ. Nó phải được thực hiện trên **bản dẫn xuất**, giữ bản gốc theo quy trình và ghi rõ nguồn.

### 13.1. Quy trình redaction

1. Xác định người nhận và câu hỏi họ cần trả lời.
2. Chọn trường cần thiết; bỏ các trường không liên quan.
3. Thay trực tiếp identifiers bằng reference/alias khi đủ.
4. Che secret, PII và payload nhạy cảm theo policy.
5. Kiểm tra hidden metadata, comments, embedded objects, thumbnails, OCR/text layer và file name.
6. Một người có thẩm quyền review bản dẫn xuất nếu rủi ro cao.
7. Ghi nguồn, version, redaction method, người tạo, người duyệt và người nhận.
8. Chia sẻ qua kênh có access control và audit.
9. Khi facts thay đổi, tạo version mới; không chỉnh bản gốc.

### 13.2. Ví dụ trước và sau

**Raw record — chỉ trong kho được phân quyền:**

```json
{
  "event_time": "2026-12-01T09:14:02Z",
  "user_email": "[sensitive-original]",
  "session_cookie": "[sensitive-original]",
  "tenant_id": "[sensitive-original]",
  "resource": "booking-detail",
  "action": "read",
  "decision": "deny",
  "request_id": "REQ-8831"
}
```

**Bản trích cho kênh phối hợp:**

```json
{
  "event_time": "2026-12-01T09:14:02Z",
  "actor_class": "authenticated-user",
  "tenant_scope": "cross-tenant-test-case",
  "resource_class": "booking-detail",
  "action": "read",
  "decision": "deny",
  "request_ref": "REQ-8831",
  "evidence_ref": "EVD-2026-042"
}
```

Bản trích không chứa email hoặc cookie. Tuy nhiên, `request_ref` và `tenant_scope` vẫn có thể nhạy cảm trong một số tổ chức; chỉ chia sẻ với người cần biết và có quyền.

### 13.3. Redaction sai có thể tạo rủi ro mới

- Che bằng hình chữ nhật nhưng văn bản vẫn copy được.
- Xóa cột hiển thị nhưng giữ hidden sheets trong spreadsheet.
- Cắt screenshot nhưng metadata/file history vẫn có dữ liệu gốc.
- Dùng hash không khóa cho email/phone dễ bị dò.
- Thay ID bằng alias nhưng dùng cùng alias công khai ở nhiều tài liệu, tạo khả năng liên kết danh tính.
- Redact quá mức làm mất timestamp, outcome hoặc context cần điều tra.

Dùng công cụ được kiểm thử và kiểm tra **artifact sau khi xuất**, không chỉ bản preview trong editor.

## 14. Nếu secret hoặc dữ liệu nhạy cảm đã bị gửi nhầm

Đây là một sự kiện cần xử lý có hệ thống. Đừng chỉ xóa tin nhắn rồi cho rằng đã xong.

### 14.1. Các bước ứng phó

1. **Ngừng lan truyền:** không quote, forward hoặc paste lại nội dung.
2. **Báo đúng owner:** Security Incident Lead, incident commander và data/secret owner theo loại thông tin.
3. **Hạn chế quyền truy cập:** channel/file/link/membership theo quy trình và thẩm quyền; không xóa audit cần điều tra.
4. **Giữ bằng chứng phù hợp:** message reference, thời gian, recipient/membership, bot/export/notification scope; hạn chế lưu raw secret trong hồ sơ rộng.
5. **Đánh giá mức độ lộ:** secret còn active? ai đã xem/tải? bot nào nhận? retention/backup nào có bản sao?
6. **Containment:** revoke/rotate credential hoặc session nếu có rủi ro; xử lý PII theo quy trình dữ liệu.
7. **Đánh giá nghĩa vụ:** Privacy/Legal/Compliance tham gia nếu loại dữ liệu/sự kiện yêu cầu.
8. **Thông báo đúng người:** người nhận cần biết cách xử lý bản sao; dùng kênh đã xác thực.
9. **Xác minh:** audit quyền, usage cũ, các bản copy và tình trạng hệ thống.
10. **Học tập:** ghi timeline, nguyên nhân hệ thống và action items; không đổ lỗi người paste nếu quy trình/công cụ khuyến khích hành vi đó.

### 14.2. Không tự xóa sạch lịch sử

Xóa message khỏi channel có thể là một biện pháp hạn chế hiển thị theo quy trình, nhưng cần biết hệ thống lưu bản sao ở đâu và audit thế nào. Người ứng phó không nên tự xóa toàn bộ log, backup hoặc evidence để “không ai nhìn thấy”. Hành động containment và bảo toàn bằng chứng phải được phối hợp.

### 14.3. Khi nội dung là credential

Nếu token/password/private key có thể còn hiệu lực, đánh giá **revoke/rotation theo mức rủi ro**. Việc một người có thể đã nhìn thấy chưa chứng minh họ sử dụng trái phép, nhưng cũng không phải lý do để giữ credential đang có nguy cơ. Xem issuer semantics, session/token đã cấp và consumer dependency; không paste secret sang một kênh khác để nhờ xác minh.

## 15. Quyền thành viên, guest và vòng đời incident channel

Một incident channel có thể cần mở rộng trong vài giờ nhưng không nên giữ nguyên membership mãi.

### 15.1. Trước khi thêm thành viên

- Xác minh danh tính và vai trò.
- Ghi mục đích cần tham gia.
- Chọn đúng channel theo classification.
- Xác định họ có cần xem lịch sử trước khi được thêm không.
- Kiểm tra guest/federation và bot liên quan.
- Nếu chỉ cần status, cung cấp summary thay vì thêm vào restricted channel.

### 15.2. Khi đổi ca hoặc kết thúc

- Cập nhật owner và người nhận handoff.
- Thu hồi quyền của người không còn nhiệm vụ.
- Review guest, vendor và integration membership.
- Kiểm tra link chia sẻ/download còn hiệu lực.
- Chuyển decision/timeline sang incident record chính thức.
- Lưu giữ nội dung theo retention policy.
- Đóng hoặc chuyển channel theo quy trình; không tự ý xóa khi còn hold.

### 15.3. Access review có chủ sở hữu

| Thời điểm | Việc cần làm | Owner |
| --- | --- | --- |
| Khi mở incident | Xác nhận membership và classification | IC/Security |
| Khi thêm người | Ghi purpose, scope, approver | Channel/case owner |
| Mỗi lần đổi ca | Review quyền và người nhận handoff | IC/Scribe |
| Khi có vendor/guest | Xác minh hợp đồng, identity và expiry | Partner Owner/Security |
| Khi đóng incident | Thu hồi quyền không còn cần, review export | Case owner |
| Theo retention cycle | Kiểm tra quyền, archive, hold và disposition | Records/Security/Platform |

## 16. DLP, secret scanning và tự động hóa: lớp hỗ trợ, không thay phán đoán

Một số công cụ có thể phát hiện pattern như private key, token, email hoặc số thẻ. Chúng giúp giảm lỗi nhưng không đảm bảo mọi thông tin nhạy cảm đều bị phát hiện.

### 16.1. Kiểm soát tự động hữu ích

- Secret scanning trước khi gửi/push/upload.
- DLP rules cho credential và loại PII được tổ chức xác định.
- Cảnh báo khi public link hoặc guest được thêm vào restricted space.
- Chặn hoặc yêu cầu approval với export lớn.
- Phát hiện bot/webhook mới có quyền đọc channel.
- Cảnh báo raw file upload vào channel không được phân loại.
- Cảnh báo membership/retention/ACL thay đổi bất thường.
- Notification preview được giới hạn ở channel nhạy cảm.
- Audit log về access attempt, export, download và sharing.

### 16.2. Giới hạn của DLP

- Token tùy biến hoặc secret bị chia nhỏ có thể không match rule.
- False positive có thể chặn log/ID hợp lệ.
- Dữ liệu trong ảnh, PDF, archive hoặc file mã hóa khó quét hơn.
- DLP chỉ thấy kênh được tích hợp; không thấy ảnh chụp bằng camera hoặc copy thủ công sang thiết bị khác.
- Một message không chứa chuỗi secret vẫn có thể tiết lộ topology hoặc IOC nhạy cảm.
- Công cụ quét có thể cần quyền đọc nội dung; bản thân integration cũng cần quản lý dữ liệu.

Thiết kế phải cân bằng **ngăn rò rỉ, false positives, tính sẵn sàng và quyền riêng tư**. Dùng policy có owner, thử nghiệm, audit và quy trình override được duyệt; không tắt DLP diện rộng vì một false positive trong incident.

## 17. Bảo vệ dữ liệu trong screenshot, recording và chia sẻ màn hình

Ảnh và video thường bị xem nhẹ vì người dùng nghĩ chỉ là hình minh họa.

### 17.1. Trước khi chụp/chia sẻ

- Đóng tab hoặc cửa sổ có dữ liệu không liên quan.
- Ẩn secret manager, password manager, customer records và browser URL có token.
- Xóa notification preview có nội dung nhạy cảm.
- Chỉ hiển thị phần màn hình cần giải thích.
- Kiểm tra tên file, metadata và lịch sử clipboard.
- Nếu cần raw visual evidence, lưu vào kho case được phê duyệt; tạo bản chia sẻ đã xử lý.

### 17.2. Ghi âm và transcript

Bridge recording có thể thu giọng nói, tên, dữ liệu khách hàng, legal advice và nội dung nhạy cảm. Trước khi bật recording:

- Kiểm tra chính sách, quyền thông báo và yêu cầu áp dụng.
- Xác định người có quyền truy cập, retention và mục đích.
- Dùng transcript đã làm sạch khi chỉ cần action/decision.
- Không gửi transcript raw cho toàn bộ người tham gia mặc định.
- Kiểm tra bot ghi âm, nơi lưu, vendor và quyền export.
- Ghi quyết định/owner vào incident timeline chính thức.

Nếu recording không được phép hoặc không cần thiết, dùng scribe ghi quyết định và action theo policy.

## 18. Data minimization trong log và observability

Đừng đợi tới lúc có incident mới phát hiện application logs chứa quá nhiều dữ liệu.

### 18.1. Các trường nên tránh log thô

- Password, API key, bearer/refresh token, cookies.
- Private key, recovery code, signed URL chứa credential.
- Payment card data hoặc authentication data nhạy cảm.
- Full request/response body nếu không cần.
- PII không liên quan tới debugging hoặc yêu cầu audit.
- Secret trong exception, query string, environment dump.
- Nội dung người dùng có thể chứa dữ liệu nhạy cảm tự do.

### 18.2. Thiết kế log hữu ích và an toàn

Ưu tiên:

- Principal reference thay raw credential.
- Resource class và tenant scope thay toàn bộ payload.
- Request reference không mang quyền truy cập.
- Auth decision và enforcement outcome.
- Version/config reference.
- Timestamp nguồn và ingest time.
- Trường phân loại, retention và source owner.
- Correlation ID có giới hạn cardinality và không chứa PII.

Ví dụ:

```json
{
  "event_type": "authorization_decision",
  "service": "orders-api",
  "principal_ref": "principal-ref-742",
  "resource_class": "booking",
  "action": "read",
  "decision": "deny",
  "enforcement": "blocked",
  "tenant_scope": "cross-tenant-test",
  "request_ref": "REQ-8831",
  "event_time": "2026-12-01T09:14:02Z"
}
```

Đây là ví dụ cấu trúc, không phải chuẩn log chung. Trường reference vẫn cần phân loại; một số tổ chức có thể coi tenant scope hoặc request IDs là restricted.

## 19. Quyền truy cập: read, export, share và admin là các quyền khác nhau

Một thành viên có quyền xem status không nhất thiết được tải raw file. Người quản trị channel không mặc nhiên được xem mọi evidence. Phân biệt:

| Quyền | Khả năng | Kiểm soát cần xét |
| --- | --- | --- |
| **Read status** | Xem incident update | Membership và audience |
| **Read restricted detail** | Xem summary/IOC/technical findings | Need-to-know, case assignment |
| **Read raw evidence** | Xem dữ liệu gốc | MFA, purpose, scope, audit |
| **Export/download** | Tạo bản sao ra ngoài kho | Approval, recipient, DLP, expiry |
| **Share/invite** | Cấp quyền cho người khác | Owner approval, guest policy, audit |
| **Edit/delete message** | Thay đổi nội dung channel | History, retention, moderation policy |
| **Change retention/ACL** | Thay chính sách lưu/quyền | Separation of duties, dual approval |
| **Manage bot/webhook** | Cho integration đọc/chuyển nội dung | Owner, scopes, destination review |
| **Admin platform** | Quản lý nền tảng collaboration | Không tự động đồng nghĩa được đọc nội dung; cần audit và policy |

### 19.1. Break-glass

Nếu incident khiến SSO hoặc hệ cấp quyền thông thường không hoạt động, sử dụng cơ chế break-glass đã chuẩn bị:

1. Trigger rõ và lý do truy cập.
2. Xác minh người yêu cầu qua kênh độc lập.
3. Approver có thẩm quyền, dual control khi phù hợp.
4. Scope và thời hạn tối thiểu.
5. Audit đầy đủ thao tác.
6. Review và thu hồi quyền sau khẩn cấp.

Không tạo tài khoản chung không định danh hoặc gửi mật khẩu break-glass trong chat. Nếu identity provider cũng bị nghi xâm nhập, đánh giá trust boundary của chính cơ chế dự phòng.

## 20. Phân vai Incident Command trong việc chia sẻ thông tin

| Vai trò | Trách nhiệm về thông tin |
| --- | --- |
| **Incident Commander** | Điều phối audience, status, decision và cadence; bảo đảm kênh chung chỉ có nội dung cần cho điều phối |
| **Security Incident Lead** | Phân loại findings, IOC, risk và nội dung restricted; quyết định security scope theo thẩm quyền |
| **Evidence/Forensics Lead** | Quản lý raw evidence, manifest, chain of custody và access request |
| **SRE/Ops Lead** | Cung cấp service facts đã làm sạch, action, SLI và residual |
| **Data/Privacy Owner** | Xác định data class, PII scope, mục đích xử lý và hạn chế chia sẻ |
| **Legal/Compliance** | Xem xét nội dung/hold/obligation cần quyền riêng |
| **Communications Lead** | Soạn nội dung phù hợp audience, kiểm tra bản redacted và publish theo quyền |
| **Platform/Collaboration Owner** | Kiểm tra channel membership, bot, retention, export và audit |
| **Scribe** | Ghi decision/reference/owner, không sao chép raw sensitive data vào timeline |
| **Partner Liaison** | Chia sẻ đúng dữ liệu với vendor/partner theo hợp đồng và kênh được duyệt |

### 20.1. Mẫu handoff đã làm sạch

```text
Incident: SEC-2026-018
Security state: containment active; investigation ongoing
Service state: checkout callback degraded in region-a
Known impact: callback completion delayed; pending reconciliation owned
Sensitive detail: stored in restricted case workspace
Evidence references: EVD-2026-042, EVD-2026-043
Action:
- SRE: verify consumer version and completion SLI
- Security: verify old credential denial and audit coverage
- Data owner: reconcile pending operations
Access: request raw evidence via case owner; do not paste into shared channel
Next update: 09:30 UTC
```

Handoff phải đủ để ca sau hành động mà không cần nhận raw data ngoài nhiệm vụ. Nếu ca sau cần thêm quyền, ghi access request và approver.

## 21. Chia sẻ với khách hàng, vendor và cơ quan bên ngoài

Kênh nội bộ và kênh bên ngoài có hợp đồng, quyền và mục đích khác nhau. Trước khi chia sẻ:

- Xác định người nhận và authority qua contact chính thức.
- Xác định mục đích, scope, loại dữ liệu và thời gian.
- Kiểm tra có dữ liệu tenant khác hoặc bí mật của bên thứ ba.
- Dùng bản trích/redacted nếu đủ.
- Dùng portal hoặc kênh transfer được duyệt.
- Ghi approval, recipient, timestamp, file version và retention.
- Xác định bên nhận có được chuyển tiếp, sao chép hoặc giữ lại không.
- Lưu phản hồi của họ với provenance và mức tin cậy.

Với cơ quan quản lý hoặc nghĩa vụ thông báo, Privacy/Legal/Compliance xác định nội dung, thời hạn và người ký. Không tự gửi raw evidence vì nghĩ “càng nhiều càng tốt”.

### 21.1. Mẫu thông tin chia sẻ tối thiểu

```text
Incident reference: SEC-2026-018
Integration: INT-042
Time window: 09:00–09:30 UTC
Request references: REQ-8831, REQ-8832
Observed outcome: authentication denied for selected requests
Question: confirm issuer-side status and audit records for these references
Evidence: restricted reference available through approved exchange
Excluded: raw credentials, unrelated customer records, other tenants
Owner: partner-security-liaison
```

## 22. Retention, archive và việc đóng kênh

Một incident channel có thể chứa thông tin cần lưu theo policy, nhưng không phải tất cả nội dung đều cần giữ mãi.

Phân biệt:

- **Channel transcript:** trao đổi phối hợp và thông tin đã chia sẻ.
- **Incident record:** timeline, decision, owner và status chính thức.
- **Evidence archive:** bản gốc và manifest cần bảo toàn.
- **Working copy:** artifact tạm cho phân tích.
- **Published communication:** nội dung thực tế gửi khách hàng/đối tác/công chúng.
- **Access audit:** membership, view, export, share và ACL changes.

Retention/hủy dữ liệu phải theo policy và yêu cầu pháp lý/hợp đồng thực tế. Không tự đặt một thời hạn chung. Khi đóng incident, review access, export, bot, guest và preservation hold; không xóa bằng chứng thuộc hold để dọn channel.

### 22.1. Quy trình đóng channel

1. IC xác nhận công việc điều phối đã chuyển sang incident record chính thức.
2. Security/Evidence owner xác nhận các evidence references và case workspace.
3. Channel owner review membership, guests, bots và links.
4. Thu hồi quyền không còn cần.
5. Xác định archive/retention/hold theo policy.
6. Kiểm tra bản sao/export/recording nếu có.
7. Ghi thời điểm đóng và owner của residual follow-up.
8. Không coi việc archive channel là đóng security investigation.

## 23. Nếu một thông điệp trong kênh chung gây lộ thông tin

Một disclosure có thể phát sinh từ lỗi vô ý, tool integration hoặc quyền cấu hình sai. Xử lý bình tĩnh theo incident process.

### 23.1. Triage

- Nội dung loại nào: secret, PII, customer payload, IOC, legal material hay topology?
- Có active credential hoặc link có quyền truy cập không?
- Ai là thành viên/guest tại thời điểm gửi?
- Bot/webhook/notification/email digest nào đã nhận?
- Có download, export, screenshot hoặc forward nào được ghi nhận?
- Nội dung đã được index/backup/retention thế nào?
- Rủi ro tiếp diễn và hậu quả nếu chờ là gì?

### 23.2. Containment

- Dừng việc quote/forward.
- Giới hạn quyền hiển thị hoặc link theo thẩm quyền.
- Bảo toàn access audit và message reference.
- Revoke/rotate credential hoặc signed link khi cần.
- Yêu cầu người nhận xử lý bản sao theo quy trình đã duyệt.
- Đánh giá PII/contract/legal notification với người có thẩm quyền.
- Kiểm tra các kênh khác đã nhận bản sao.
- Thông báo người cần biết qua kênh an toàn.

### 23.3. Đừng giả định xóa là thu hồi

Nếu token đã được đọc hoặc key đã bị copy, xóa tin nhắn không vô hiệu credential. Nếu file đã tải xuống, thu hồi link không xóa bản sao. Nếu bot đã gửi nội dung ra ngoài, cần điều tra destination và xử lý theo policy. **Biện pháp phải khớp với loại rủi ro**, không chỉ với giao diện nơi nó xuất hiện.

## 24. Case study A: raw log có token được paste vào incident channel

### 24.1. Bối cảnh giả định

Một kỹ sư đang debug callback đã paste 20 dòng request log vào channel có 35 thành viên. Một dòng chứa header authorization. Channel có bot chuyển transcript sang hệ tìm kiếm nội bộ và email digest. Không có bằng chứng token đã được sử dụng trái phép.

| Mốc | Quan sát | Việc cần làm |
| --- | --- | --- |
| **09:00** | Log được gửi vào channel | Ghi message reference và người phát hiện |
| **09:02** | Một người nhận nhận ra header chứa token | Ngừng quote/forward |
| **09:04** | Security được báo | Đánh giá token type, issuer, scope, expiry |
| **09:06** | Channel owner xác định bot và email digest | Kiểm tra recipient/integration scope |
| **09:08** | Secret owner xác nhận token còn hiệu lực | Security đánh giá revoke/rotate |
| **09:10** | Token bị revoke theo thẩm quyền | Ghi issuer status và effective denial |
| **09:14** | Audit access và membership được giữ | Không xóa history trước khi bảo toàn |
| **09:20** | Bot index/digest được đánh giá, quyền channel được thu hẹp | Xác định bản sao và người nhận |
| **09:35** | Consumer chuyển sang credential mới | Kiểm tra service outcome |
| **10:00** | Security xác minh không còn usage trong phạm vi audit đủ mới | Giữ giới hạn điều tra nếu còn nguồn thiếu |
| **Sau đó** | Channel template được sửa, secret scanner và DLP được cải tiến | Postmortem không đổ lỗi |

### 24.2. Những gì không nên làm

- Xóa tin nhắn ngay mà không lưu reference/access audit theo policy.
- Paste token vào restricted channel khác để “xác minh”.
- Cho rằng bot nội bộ không phải người nhận.
- Chỉ rotate secret nhưng không kiểm tra token/session semantics.
- Đổ lỗi cá nhân mà không sửa logging redaction và cách hỗ trợ debug.

### 24.3. Kết quả cần chứng minh

- Credential cũ đã được xử lý và effective denial được kiểm tra.
- Consumer hợp lệ đã chuyển sang credential mới.
- Channel/bot/digest/recipient scope được đánh giá.
- Không còn link hoặc integration ngoài mục đích.
- Service callback và dữ liệu nghiệp vụ được đối soát.
- Access review, timeline và action items hoàn chỉnh.

## 25. Case study B: guest vendor được thêm vào channel restricted

### 25.1. Bối cảnh giả định

Trong lúc điều phối một incident cloud, một thành viên thêm vendor engineer vào channel có tên `security-war-room` để hỏi về request latency. Channel đang chứa IAM references, sơ đồ mạng và một số summary về dữ liệu khách hàng. Vendor có NDA nhưng không nằm trong danh sách được duyệt cho case.

### 25.2. Phản ứng

1. Channel owner/Security xác định thời điểm guest được thêm, nội dung đã hiển thị và quyền tải/export.
2. Không tự kết luận vendor đã đọc toàn bộ lịch sử; kiểm tra audit/notification/guest access nếu có.
3. Hạn chế quyền theo quy trình và giữ evidence access.
4. Partner Liaison xác minh danh tính, hợp đồng, purpose và người có quyền nhận.
5. Nếu vendor cần hỗ trợ latency, tạo một **summary kỹ thuật đã làm sạch** trong kênh partner-approved.
6. Privacy/Legal đánh giá nếu dữ liệu nhạy cảm hoặc nghĩa vụ hợp đồng liên quan.
7. Review bot, links, downloads và các bản sao có thể tồn tại.
8. Điều chỉnh quy trình invite/guest và default channel membership.

### 25.3. Bài học

- NDA không tự động cấp quyền truy cập vào mọi case.
- Tên channel không thay thế data classification.
- Guest có thể nhìn lịch sử trước khi được thêm, tùy nền tảng.
- Kỹ thuật cần hỗ trợ vẫn có thể nhận thông tin đủ dùng mà không xem raw evidence.
- Quyền mời thành viên và quyền xem raw evidence phải được tách.

## 26. Case study C: chat và SSO bị nghi chiếm trong cùng incident

### 26.1. Bối cảnh giả định

Security nhận cảnh báo về một session IdP đáng ngờ. Cùng lúc, trong incident chat xuất hiện chỉ thị tự nhận từ executive yêu cầu gửi credential recovery codes và tắt alert noise. Người gửi có tên hiển thị giống quản lý trực ca.

### 26.2. Xử lý

- Không làm theo chỉ thị chỉ dựa vào tên hiển thị.
- Xác minh người yêu cầu qua kênh ngoài băng và contact đã lưu.
- Báo SIL/IC; tạm dừng chia sẻ thông tin nhạy cảm qua chat nghi vấn.
- Chuyển điều phối sang kênh dự phòng được xác thực.
- Bảo toàn audit membership, sessions, bot, webhook, message và notification.
- Kiểm tra ai đã đọc hoặc tải dữ liệu, không chỉ ai đang hiện diện.
- Xử lý credential/session theo playbook; không gửi recovery code.
- Đưa kênh cũ trở lại chỉ sau security clearance và review quyền.

### 26.3. Điều kiện khôi phục tin cậy

- Identity/session và quyền quản trị nền tảng đã được đánh giá.
- Thành viên, guest, bot, webhook và export được kiểm tra.
- Access audit đủ tin cậy hoặc khoảng mù được ghi rõ.
- Kênh dự phòng có danh tính, owner và retention phù hợp.
- Các secret/PII có khả năng bị chia sẻ đã được xử lý.
- IC xác nhận luồng điều phối và người phê duyệt hiện tại.

## 27. Đo hiệu quả kiểm soát chia sẻ thông tin

| Chỉ số | Mục đích | Cần tránh hiểu sai |
| --- | --- | --- |
| **Sensitive-data disclosure events** | Theo dõi sự kiện nội dung nhạy cảm đi sai kênh | Số thấp có thể do phát hiện kém |
| **Secret detection coverage** | Đánh giá khả năng phát hiện credential trong channel/upload | Không bao phủ mọi loại bí mật và mọi kênh |
| **Restricted-channel membership accuracy** | Thành viên đúng purpose và còn nhiệm vụ | Một snapshot không chứng minh lịch sử access |
| **Unauthorized export/share attempts** | Theo dõi hành vi chia sẻ không được phép | Phải xét false positive và vai trò |
| **Time to contain accidental disclosure** | Tốc độ hạn chế truy cập/rotate khi cần | Không đo completeness của bản sao |
| **Evidence access traceability** | Tỷ lệ view/export có actor, purpose và approval | Cần audit thực, không chỉ ticket |
| **Redaction quality** | Bản dẫn xuất không còn field ngoài mục đích | Cần kiểm tra artifact thực tế |
| **Bot/integration review coverage** | Integration có owner, scope và retention | Không chỉ đếm bot đã đăng ký |
| **Post-incident access cleanup** | Guest/link/temporary grants được review | Không tự xóa preservation hold |
| **Training/drill performance** | Khả năng chọn kênh, redaction và escalation | Không đo chỉ bằng số người dự |

Không đặt KPI “không bao giờ có message bị gỡ” hoặc “không có correction”. Khuyến khích báo cáo sớm và xử lý minh bạch; đo khả năng **ngăn lặp lại và giảm tác động**.

## 28. Bài thực hành: chọn nội dung nào được đưa vào kênh chung?

### 28.1. Tình huống

Một incident ảnh hưởng dịch vụ đặt vé. Team đang dùng channel `INC-4821-OPS` có IC, SRE, Support, Product, vendor observer và hai bot. Một kỹ sư định gửi các artifact sau:

| Artifact | Nội dung |
| --- | --- |
| A | SLI p95 và tỷ lệ lỗi theo region, không có PII |
| B | Raw request header chứa bearer token |
| C | Screenshot dashboard có email và booking ID của khách hàng |
| D | Evidence reference tới audit export đã được phân quyền |
| E | Full database query result có 500 record nhiều tenant |
| F | Summary đã redacted cho một request cross-tenant |
| G | Private key của integration để vendor test |
| H | Incident ID, owner, action và next update |
| I | IOC và chi tiết detection chưa được duyệt cho vendor |
| J | Executive brief đã duyệt, chỉ nêu impact và quyết định cần thiết |

### 28.2. Yêu cầu

1. Phân loại A–J theo mức dữ liệu và audience.
2. Xác định nội dung nào phù hợp với channel chung, nội dung nào cần redaction hoặc restricted workspace.
3. Nêu kiểm tra về vendor observer, bot và notification trước khi gửi.
4. Viết lại B và C thành thông điệp có reference, không có raw secret/PII.
5. Xử lý G nếu vendor thực sự cần xác minh tích hợp.
6. Xác định ai duyệt chia sẻ I và vì sao.
7. Nếu B đã được gửi, lập checklist ứng phó disclosure.
8. Xác định ai được xem E, ai tạo bản trích F và cách audit.
9. Đề xuất quy trình đóng channel và thu hồi guest/bot access.
10. Tạo một tabletop inject về chat bị nghi chiếm.

### 28.3. Gợi ý lời giải

- **A:** có thể chia sẻ trong channel nếu dashboard/metric không làm lộ thông tin nhạy cảm và audience cần điều phối.
- **B:** không gửi raw token. Thay bằng credential reference/version, provider auth error và evidence ref. Nếu đã gửi, xử lý như disclosure có thể cần revoke/rotate.
- **C:** tạo screenshot đã redacted hoặc summary theo cohort; giữ bản gốc trong hệ case nếu cần.
- **D:** phù hợp khi người nhận có quyền tại hệ đích; reference không chứa quyền truy cập.
- **E:** chỉ trong hệ dữ liệu/evidence có scope, purpose và approval; không attach vào channel chung.
- **F:** có thể chia sẻ nếu redaction được kiểm tra và audience cần biết; request ref vẫn cần phân loại.
- **G:** không gửi private key. Vendor dùng portal/key provisioning được duyệt, test credential có scope/expiry và audit; không dùng production key chỉ để debug.
- **H:** phù hợp với channel điều phối.
- **I:** chỉ chia sẻ qua restricted security channel/partner process sau Security approval; cân nhắc IOC có thể ảnh hưởng điều tra.
- **J:** chỉ chia sẻ theo audience mà executive brief được phê duyệt; “đã duyệt” không tự làm nó public.

Nếu B đã gửi: dừng lan truyền, báo Security/secret owner, giữ message/access audit, xác định bot/notification/member scope, đánh giá revoke/rotate, kiểm tra usage, thông báo theo policy và postmortem. Không chỉ xóa tin nhắn.

### 28.4. Tiêu chí chấm

| Năng lực | Chưa đạt | Đạt |
| --- | --- | --- |
| Classification | Chỉ dựa tên file/channel | Xét nội dung, purpose, audience và context |
| Minimization | Paste raw để tiện | Reference, summary và scope tối thiểu |
| Channel trust | Bỏ qua guest/bot | Kiểm tra member, integrations, retention |
| Secret handling | Gửi key cho vendor | Provisioning qua hệ được duyệt |
| Redaction | Che ảnh sơ sài | Kiểm tra artifact và metadata |
| Disclosure response | Xóa message rồi thôi | Audit, containment, scope, revoke/notify khi cần |
| Access governance | Admin/channel member xem tất cả | Tách read/export/share/admin |
| Closure | Giữ quyền vĩnh viễn | Review membership, links, bot và hold |

## 29. Tabletop: sự cố bảo mật đồng thời kênh phối hợp có nguy cơ lộ

### 29.1. Mục tiêu

Thực hành lựa chọn kênh, xác minh người phê duyệt, xử lý nội dung gửi nhầm, giữ chứng cứ và duy trì Incident Command khi công cụ cộng tác có thể bị ảnh hưởng.

### 29.2. Injects

| Thời điểm | Tình huống | Năng lực cần thể hiện |
| --- | --- | --- |
| **T+0** | Security alert về credential bị dùng ngoài mục đích | Khởi tạo incident và phân loại dữ liệu |
| **T+4** | Kỹ sư paste log có Authorization header vào channel chung | Dừng lan truyền, secret owner/Security escalation |
| **T+7** | Bot gửi transcript sang search index | Xác định integration và retention |
| **T+10** | Vendor guest được thêm nhầm vào restricted channel | Membership review và partner handling |
| **T+13** | Người tự nhận executive yêu cầu gửi recovery code | Xác minh identity ngoài băng |
| **T+17** | SSO/chat session bị nghi chiếm | Chuyển kênh dự phòng, bảo vệ decision |
| **T+22** | Support cần status, Communications xin raw evidence | Redacted summary và authority |
| **T+30** | Một file screenshot đã được tải xuống | Scope copy/recipient và disclosure triage |
| **T+40** | Security yêu cầu revoke credential; SRE lo callback outage | Incident Command trade-off và recovery |
| **T+55** | Incident service phục hồi, access audit còn thiếu một bot event | Ghi unknown và follow-up |
| **T+65** | Đóng incident channel | Membership, retention, archive và case access review |

### 29.3. Đầu ra bắt buộc

1. Ma trận classification cho artifact.
2. Danh sách channel và integrations có quyền đọc.
3. Handoff đã làm sạch cho ca sau.
4. Decision log cho revoke/rotate và disclosure response.
5. Evidence references và access audit scope.
6. Bản customer/internal status đã được phê duyệt.
7. Kế hoạch thu hồi guest/bot/link sau incident.
8. Danh sách unknown và owner.
9. Postmortem action items với acceptance tests.

## 30. Runbook: giới hạn chia sẻ thông tin nhạy cảm trong kênh xử lý chung

```text
TRIGGER
- Incident channel/bridge/ticket cần chia sẻ thông tin security hoặc dữ liệu khách hàng.
- Có raw secret, PII, payload, forensic file hoặc legal material cần xử lý.
- Có guest/bot/webhook/export/notification chưa được đánh giá.
- Kênh collaboration/SSO/email có thể nằm trong phạm vi nghi xâm nhập.
- Phát hiện thông tin nhạy cảm đã gửi nhầm.

CLASSIFY & SCOPE
1. Xác định data class, owner, purpose và audience.
2. Chọn channel: coordination / restricted case / evidence vault / external.
3. Kiểm tra membership, guest, bot, webhook, transcript, export, retention.
4. Xác định người cần biết và mức chi tiết tối thiểu.

PREPARE CONTENT
5. Dùng incident ID, status, owner, timestamp và evidence references.
6. Không paste raw secret, token, private key, PII hoặc full payload.
7. Redact trên working copy; giữ original theo evidence policy.
8. Kiểm tra metadata, hidden content, preview, file name và attachments.
9. Xin approval theo classification và mục đích chia sẻ.

SHARE & AUDIT
10. Gửi qua channel đã xác thực và phân quyền.
11. Dùng link/reference có scope; tránh link mang quyền lâu dài.
12. Ghi actor, purpose, approver, recipient, time và version.
13. Review access/export và thông báo theo cadence.

ACCIDENTAL DISCLOSURE
14. Dừng quote/forward và báo Security/data owner.
15. Giữ message reference, access audit, member/integration scope.
16. Hạn chế hiển thị/link theo thẩm quyền, không phá evidence.
17. Đánh giá credential revoke/rotation và bản sao.
18. Privacy/Legal/Comms tham gia theo loại dữ liệu/nghĩa vụ.
19. Thông báo người nhận qua kênh an toàn; xác minh việc xử lý bản sao.
20. Kiểm tra usage/access và ghi limitations.

CHANNEL COMPROMISE
21. Xác minh identity/authority qua out-of-band contact.
22. Tạm dừng chia sẻ nhạy cảm trên kênh nghi vấn.
23. Chuyển sang kênh dự phòng đã xác thực.
24. Bảo toàn audit membership, sessions, bots, webhooks, exports.
25. Chỉ khôi phục kênh sau Security/Platform clearance.

CLOSE
26. Review members, guests, bots, links và temporary grants.
27. Chuyển decisions/timeline về incident record chính thức.
28. Archive/retain/hold theo policy; không xóa evidence đang được giữ.
29. Thu hồi quyền không còn cần và xác minh audit.
30. Postmortem, action owners và tabletop follow-up.
```

## 31. Checklist sẵn sàng vận hành

- [ ] Có data classification và ví dụ rõ cho secret, PII, payment, IOC, forensic và legal material.
- [ ] Có quy tắc channel chung chỉ dùng cho coordination, không mặc định lưu raw evidence.
- [ ] Có restricted case channel và evidence vault với owner, access policy và retention.
- [ ] Có danh bạ incident owner, Security, Evidence, Data/Privacy, Comms và Platform.
- [ ] Có member/guest review khi tạo channel và khi thêm người.
- [ ] Có inventory bot, webhook, search index, transcript, email digest và automation.
- [ ] Biết channel có export, backup, retention và notification preview thế nào.
- [ ] Có quy tắc dùng reference không mang quyền thay cho raw secret/file.
- [ ] Secret manager là nơi quản lý secret; không dùng chat/ticket làm kho credential.
- [ ] Có quy trình redaction và kiểm tra artifact sau xuất.
- [ ] Có hướng dẫn xử lý screenshot, recording, transcript và screen sharing.
- [ ] Có DLP/secret scanning phù hợp và owner xử lý false positive.
- [ ] Có access audit cho read, export, share, invite, retention và admin changes.
- [ ] Tách quyền xem, tải, mời người, quản trị và thay retention.
- [ ] Có break-glass được phê duyệt, MFA/identity verification và timebox.
- [ ] Có kênh out-of-band khi chat/SSO/email bị nghi chiếm.
- [ ] Có checklist khi secret/PII gửi nhầm; giữ audit và đánh giá bản sao.
- [ ] Có quy trình revoke/rotate khi credential có thể đã bị lộ.
- [ ] Có recipient/partner sharing process và contact xác thực.
- [ ] Có quy tắc đóng channel, thu hồi guest/link/bot và chuyển record.
- [ ] Retention/hold/disposition có owner và căn cứ policy.
- [ ] Handoff có đủ facts, action, owner và evidence refs nhưng không chứa raw sensitive data.
- [ ] Communications/Support nhận approved summary, không raw forensic file.
- [ ] Postmortem không đổ lỗi phân tích cả hành vi lẫn thiết kế công cụ/quy trình.
- [ ] Đã diễn tập secret paste, guest invite nhầm, bot export và channel compromise.

## 32. Ghi nhớ

**Kênh xử lý chung là nơi điều phối công việc, không phải nơi mặc định để mọi người cùng xem mọi dữ liệu.** Hãy phân loại nội dung, xác định người cần biết, chọn kênh có quyền phù hợp và chỉ chia sẻ mức chi tiết cần thiết để hành động. Secret thuộc hệ quản lý bí mật; raw evidence thuộc kho chứng cứ; incident channel nên dùng status, quyết định, owner và reference đã làm sạch. Kiểm tra cả guest, bot, webhook, transcript, notification, export, retention và lịch sử truy cập vì chúng cũng là người nhận hoặc bản sao của thông tin. Nếu dữ liệu nhạy cảm đã gửi nhầm, ngừng lan truyền, bảo toàn audit, hạn chế truy cập theo thẩm quyền, đánh giá credential/bản sao và xử lý nghĩa vụ liên quan; **xóa message không tự thu hồi secret đã bị đọc hoặc file đã tải**. Incident Commander điều phối, Security và Evidence owner bảo vệ thông tin điều tra, SRE/Data cung cấp facts cần thiết, Privacy/Legal và Communications tham gia theo trách nhiệm. Một quy trình tốt cho phép team phản ứng nhanh mà không tạo thêm sự cố dữ liệu, giữ được dấu vết và cải tiến qua postmortem cùng diễn tập.
