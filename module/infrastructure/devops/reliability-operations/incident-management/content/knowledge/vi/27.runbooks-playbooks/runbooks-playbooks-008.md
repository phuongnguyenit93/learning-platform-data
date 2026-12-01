# Giữ tài liệu dùng được khi hệ thống chính hoặc mạng nội bộ gặp lỗi

Một incident nghiêm trọng có thể đồng thời làm hỏng chính những công cụ mà đội ứng phó thường dùng. Wiki runbook nằm sau SSO không truy cập được; chat nội bộ không gửi tin; VPN hoặc DNS nội bộ gặp sự cố; hệ thống quản lý mật khẩu và ticket cũng chậm hoặc không hoạt động. Người trực vẫn cần biết số điện thoại escalation, cách mở cầu incident, điều kiện failover, lệnh kiểm tra an toàn, quy trình bảo vệ dữ liệu và cách xác nhận khôi phục.

Đây là một failure mode có tính vòng lặp: công cụ vận hành bị ảnh hưởng, trong khi tài liệu và kênh cần để khôi phục công cụ cũng phụ thuộc vào chúng. Một runbook chỉ tồn tại trong wiki nội bộ có thể trở nên vô dụng đúng lúc cần nhất. Một bản PDF tải về nhưng đã cũ, chứa secret hoặc nằm trên laptop không thể mở khi SSO ngừng hoạt động cũng chưa phải giải pháp đáng tin cậy.

**Khả năng truy cập tài liệu khi khẩn cấp** là năng lực tìm, xác thực và sử dụng đúng hướng dẫn vận hành trong điều kiện một phần hệ thống, identity provider, mạng hoặc công cụ cộng tác không sẵn sàng. Năng lực này cần được thiết kế như một phần của incident readiness: nội dung tối thiểu, bản sao độc lập, quyền truy cập dự phòng, kênh liên lạc thay thế, version/freshness, bảo mật và diễn tập.

Bài **“Giữ tài liệu dùng được khi hệ thống chính hoặc mạng nội bộ gặp lỗi”** thuộc chương **Runbook và playbook**, module **DEVOPS_INCIDENT_MANAGEMENT**. Bài hướng dẫn nhận diện dependency ẩn của tài liệu, thiết kế bộ runbook ngoại tuyến và out-of-band, phân phối bản sao có kiểm soát, bảo đảm tính toàn vẹn và độ mới, truy cập khẩn cấp khi SSO/mạng lỗi, truyền thông thay thế, quản trị thay đổi, phục hồi và kiểm thử định kỳ.

> **Nguyên tắc:** Runbook khẩn cấp phải được truy cập qua ít nhất một đường độc lập với failure domain mà nó hướng dẫn xử lý; bản sao phải có thể xác minh nguồn gốc, phiên bản và độ mới; quyền truy cập phải đủ để hành động nhưng vẫn được kiểm soát và audit.

Các kiến trúc, thời hạn, công cụ và vai trò trong bài là ví dụ. Hãy dùng chính sách security, identity, records retention, business continuity và quy trình break-glass đã được tổ chức phê duyệt. Không đưa secret, private key, token hay thông tin xác thực trực tiếp vào bản runbook ngoại tuyến.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao runbook có thể mất khả năng truy cập cùng hệ thống cần được khôi phục.
2. Lập dependency map cho wiki, identity, DNS, network, storage, chat và tooling.
3. Xác định bộ tài liệu tối thiểu cần có trong tình huống mất mạng hoặc control plane.
4. Chọn mô hình bản sao offline, out-of-band và immutable phù hợp failure domain.
5. Thiết kế quyền truy cập dự phòng và break-glass có audit, expiry và owner.
6. Bảo vệ bản sao khỏi sửa đổi trái phép, rò rỉ và sử dụng nhầm phiên bản.
7. Quản lý freshness, version, sync, expiry và thu hồi tài liệu cũ.
8. Thiết kế kênh liên lạc thay thế khi chat, email hoặc SSO không sẵn sàng.
9. Chuẩn bị bản hướng dẫn đủ dùng khi DNS, VPN, identity provider hoặc wiki lỗi.
10. Tổ chức diễn tập truy cập ngoại tuyến và đo thời gian tìm tài liệu.
11. Khôi phục đồng bộ và kiểm tra thay đổi sau khi hệ thống chính hoạt động lại.
12. Duy trì ownership, review cadence và evidence cho khả năng sẵn sàng.

## 2. Tại sao tài liệu có thể mất cùng failure domain?

### 2.1. Wiki phụ thuộc vào identity và network

Một trang wiki có thể phụ thuộc đồng thời vào:
- DNS nội bộ để tìm hostname.
- VPN hoặc zero-trust gateway để vào mạng.
- Identity Provider/SSO và MFA.
- API gateway hoặc reverse proxy.
- Database, object storage và search index.
- CDN/cache hoặc JavaScript bundle.
- Certificate, secrets và policy service.

Nếu một dependency trong chuỗi này lỗi, trang tài liệu có thể không mở được dù nội dung vẫn còn nguyên trong storage.

### 2.2. Công cụ vận hành có thể cùng chịu một sự cố

Ví dụ:
- Identity provider outage làm mất SSO vào wiki, chat và cloud console.
- DNS nội bộ lỗi khiến hostname wiki và monitoring không resolve.
- VPN concentrator quá tải làm responder ở xa không vào được mạng.
- Ransomware hoặc destructive admin action ảnh hưởng cả production và file share nội bộ.
- Cloud region outage làm hỏng đồng thời status page nội bộ và document storage.
- Mất điện tại văn phòng làm máy in, NAS và mạng LAN cùng mất.

### 2.3. Tài liệu không chỉ cần tồn tại; cần tìm và dùng được

Khả năng phục hồi tài liệu có nhiều lớp:
- **Availability:** có bản sao còn truy cập được.
- **Discoverability:** người trực biết tìm ở đâu.
- **Authenticity:** xác minh được nguồn và tính toàn vẹn.
- **Freshness:** biết phiên bản có còn phù hợp không.
- **Usability:** hướng dẫn đủ rõ và dùng được trong điều kiện hạn chế.
- **Authorization:** người dùng hợp lệ có quyền cần thiết.
- **Confidentiality:** nội dung nhạy cảm không bị mở rộng truy cập ngoài ý muốn.

Chỉ có file offline mà không có quy trình tìm, xác minh và quyền mở file thì chưa đạt.

## 3. Xác định failure domain và dependency

### 3.1. Lập dependency map

Với mỗi loại tài liệu, ghi:
- Nơi lưu bản chính.
- Cách người dùng xác thực.
- Network path cần thiết.
- DNS/hostname cần thiết.
- KMS/key hoặc certificate dependency.
- Công cụ đọc file và định dạng.
- Owner cập nhật.
- Cơ chế backup/replication.
- Cách truy cập khi dependency chính lỗi.

### 3.2. Ví dụ dependency matrix

| Thành phần | Runbook phụ thuộc | Failure mode | Đường thay thế cần xem xét |
|---|---|---|---|
| Wiki nội bộ | Tài liệu incident, service recovery | App/DB/search outage | Encrypted offline pack hoặc independent static mirror |
| SSO/IdP | Đăng nhập wiki, cloud và chat | IdP outage hoặc federation issue | Emergency identity path đã phê duyệt |
| DNS nội bộ | Tìm hostname, service endpoint | Resolver/zone outage | Danh sách endpoint đã xác minh và resolver dự phòng |
| VPN/zero trust | Truy cập mạng quản trị | Gateway outage | Out-of-band access path có kiểm soát |
| Chat/email | Bridge và escalation | Messaging outage | Voice bridge, phone tree hoặc alternate comms |
| Password/secrets vault | Lấy credential | Vault/IdP/KMS outage | Break-glass process, không nhúng secret vào tài liệu |
| Ticket/incident tool | Incident record và action log | SaaS/region outage | Form ghi nhận tối thiểu offline, sync sau |
| Object storage | File bản sao | Region/account outage | Independent account/region/media theo threat model |

### 3.3. Tìm single point of failure

Đặt câu hỏi:
- Bản sao có nằm cùng tenant, region, account hoặc admin domain với bản chính không?
- Người có quyền truy cập bản sao có bị khóa bởi cùng IdP không?
- Kênh liên lạc dự phòng có phụ thuộc cùng network carrier không?
- Mã hóa bản sao có cần KMS đang nằm trong failure domain không?
- File có cần ứng dụng chỉ cài trên máy công ty để đọc?
- Người trực có biết vị trí bản sao nếu wiki và chat cùng down?

### 3.4. Phân loại tình huống cần hỗ trợ

Không nên tạo một bộ tài liệu duy nhất cho mọi failure. Tách các tình huống:
- Mất wiki nhưng network và SSO còn hoạt động.
- Mất SSO nhưng network còn hoạt động.
- Mất DNS/VPN hoặc mạng nội bộ.
- Mất cloud region hoặc SaaS chính.
- Mất điện/văn phòng hoặc thiết bị công ty.
- Security incident khiến thiết bị hoặc account có thể bị compromise.
- Mất đồng thời hệ thống chính và một phần hệ thống backup.

Threat model quyết định mức độc lập cần có. Không phải mọi bản sao cần chống lại cùng một kịch bản.

## 4. Xác định bộ tài liệu tối thiểu cần truy cập

### 4.1. Thiết kế theo nhiệm vụ ứng phó

Trong điều kiện khẩn cấp, người trực thường cần:
- Nhận diện symptom và điều kiện declare.
- Gọi đúng người và mở kênh phối hợp.
- Kiểm tra trạng thái an toàn.
- Thực hiện containment hoặc failover đã được phê duyệt.
- Bảo vệ dữ liệu và ngăn thao tác gây side effect.
- Xác minh phục hồi.
- Cập nhật stakeholder.
- Handoff và ghi lại sự kiện.

Bộ offline nên ưu tiên hướng dẫn cần thiết để thực hiện các nhiệm vụ này.

### 4.2. Nội dung tối thiểu của emergency pack

1. Danh mục service trọng yếu, owner và mức criticality.
2. Tiêu chí severity, declaration và escalation.
3. Incident Command roles, roster và fallback authority.
4. Kênh liên lạc out-of-band đã được kiểm tra.
5. Service map và dependency trọng yếu.
6. Các runbook containment/recovery quan trọng nhất.
7. Điều kiện dừng, safety warning và thao tác bị cấm.
8. Quy trình data protection, reconciliation và backup restore.
9. Hướng dẫn truy cập khẩn cấp và quy trình break-glass.
10. Checklist xác nhận phục hồi và stand-down.
11. Hướng dẫn ghi nhận offline khi ticket/chat không dùng được.
12. Metadata về version, owner, last review, expiry và cách xác minh integrity.

### 4.3. Phân loại theo mức độ ưu tiên

| Nhóm | Nội dung | Cách phân phối tham khảo |
|---|---|---|
| **Tier 0 – Emergency** | Declare, contact, safety, containment, recovery | Offline pack sẵn có, truy cập nhanh, kiểm thử thường xuyên |
| **Tier 1 – Critical service** | Service-specific runbook, dependency, validation | Encrypted mirror/offline snapshot, cập nhật có kiểm soát |
| **Tier 2 – Supporting** | Chi tiết troubleshooting, architecture, known issues | Mirror/cache hoặc export định kỳ |
| **Tier 3 – Reference** | Design docs, historical notes, background | Bản chính và backup theo retention |

Tier chỉ là gợi ý. Tổ chức cần phân loại theo business impact, recovery time objective và rủi ro của từng service.

### 4.4. Đưa cảnh báo an toàn lên đầu

Mỗi emergency procedure cần nêu ngay:
- Phạm vi và điều kiện áp dụng.
- Điều kiện tiên quyết.
- Tác động không thể đảo ngược.
- Những thao tác tuyệt đối không làm khi chưa xác minh.
- Quyền phê duyệt cần thiết.
- Cách dừng và quay lại trạng thái an toàn.

Không buộc responder đọc hết phần giải thích dài trước khi thấy cảnh báo có thể ngăn data loss hoặc security exposure.

## 5. Thiết kế cấu trúc emergency pack

### 5.1. Bố cục dễ tìm khi áp lực cao

~~~text
EMERGENCY-OPS-PACK/
  START-HERE.md
  VERSION.txt
  VERIFY-INTEGRITY.md
  CONTACTS/
    incident-command.md
    service-owners.md
    security-and-data.md
    vendor-escalation.md
  POLICIES/
    severity-and-declaration.md
    break-glass-access.md
    communications.md
  SERVICES/
    service-catalog.md
    dependency-map.md
    critical-service-a/
      quick-response.md
      containment.md
      recovery.md
      validation.md
  PLATFORM/
    identity-outage.md
    dns-outage.md
    network-outage.md
    cloud-region-outage.md
  RECORDING/
    offline-incident-log.md
    decision-log-template.md
    handoff-template.md
~~~

Đây là cấu trúc minh họa. Dùng định dạng đơn giản, phổ biến và có thể mở bằng công cụ sẵn có trên thiết bị được phê duyệt. Tránh phụ thuộc vào plugin, font, script hoặc dịch vụ render từ xa.

### 5.2. START-HERE phải trả lời trong vài giây

- Đây là bộ tài liệu nào?
- Ai là audience?
- Phiên bản và ngày tạo?
- Cách xác minh chữ ký/hash?
- Tài liệu nào dành cho tình huống hiện tại?
- Liên hệ Incident Commander bằng kênh nào?
- Nếu pack cũ hoặc không xác minh được thì làm gì?
- Nơi báo cáo sau khi hệ thống chính phục hồi?

### 5.3. Tìm kiếm bằng nhiều cách

- Mục lục theo service và symptom.
- Tên file có service ID và task.
- Bản PDF/HTML/text đơn giản theo nhu cầu.
- Index có từ khóa phổ biến: IdP down, DNS, VPN, wiki unavailable.
- QR hoặc short reference có thể dùng khi offline nếu đã in/đặt tại nơi phù hợp.

Không dựa vào một URL nội bộ duy nhất để tìm đường dẫn dự phòng.

## 6. Chọn mô hình phân phối bản sao

Không có một cơ chế duy nhất giải quyết mọi failure domain. Có thể kết hợp nhiều lớp.

### 6.1. Encrypted offline snapshot trên thiết bị được quản lý

Phù hợp khi responder cần tài liệu trên laptop hoặc tablet đã được tổ chức phê duyệt.

Yêu cầu:
- Đồng bộ khi thiết bị còn kết nối và được xác thực.
- Lưu ở vùng mã hóa của thiết bị.
- Có policy khóa màn hình, disk encryption và remote management phù hợp.
- Không tự động đồng bộ sang personal cloud hoặc thư mục cá nhân.
- Có expiry/refresh indicator và cách kiểm tra version.
- Có quy trình thu hồi khi thiết bị mất hoặc nhân sự đổi vai trò.

Ưu điểm là nhanh và có thể dùng khi mất network. Hạn chế là bản sao có thể cũ, thiết bị có thể mất hoặc bị compromise và quyền truy cập cần được quản lý trước incident.

### 6.2. Independent static mirror

Mirror là bản sao chỉ đọc đặt ở failure domain khác với wiki chính.

Cần đánh giá:
- Account/tenant và administrative boundary độc lập.
- Region hoặc provider khác nếu threat model yêu cầu.
- DNS và network path riêng.
- Identity path riêng hoặc access method được phê duyệt.
- Storage immutable/versioned nếu phù hợp.
- Cơ chế sync một chiều từ nguồn được tin cậy.

Mirror cùng account, cùng IdP và cùng region có thể không giúp ích khi các dependency đó là nguyên nhân incident.

### 6.3. Removable media có kiểm soát

USB hoặc media ngoại tuyến có thể hữu ích cho tình huống mất network rộng, nhưng có rủi ro cao:
- Mất hoặc bị đánh cắp.
- Malware lây giữa thiết bị.
- File bị sửa hoặc thay thế.
- Phiên bản lỗi thời.
- Khó audit ai đã sao chép.

Chỉ dùng media được tổ chức phê duyệt, mã hóa, quản lý inventory, kiểm tra malware và có quy trình custody. Không dùng USB cá nhân hoặc tự sao chép dữ liệu nhạy cảm.

### 6.4. Bản in có kiểm soát

Bản giấy có thể hữu ích khi mất điện, thiết bị hoặc network, nhưng:
- In nội dung tối thiểu, không chứa secret hoặc PII.
- Ghi version, ngày in, owner và expiry.
- Lưu tại vị trí có kiểm soát truy cập.
- Có inventory và quy trình thay thế/tiêu hủy bản cũ.
- Dùng bản in cho quick contact/safety procedure, không thay thế nội dung thay đổi thường xuyên.

### 6.5. Mô hình nhiều lớp

Một emergency pack có thể gồm:
- Bản chính trong wiki.
- Static mirror ở failure domain độc lập.
- Snapshot mã hóa trên thiết bị responder được quản lý.
- Bản giấy tối thiểu tại continuity location.

Mỗi lớp cần mục đích, owner, freshness target và test riêng. Nhiều bản sao giống nhau nhưng cùng dependency không tạo ra redundancy thực chất.

## 7. Bảo đảm tính toàn vẹn và xác thực nguồn

### 7.1. Vì sao integrity quan trọng?

Runbook ngoại tuyến có thể bị sửa, thay thế hoặc vô tình trộn với file cũ. Trong incident, một hướng dẫn giả mạo hoặc không rõ nguồn có thể khiến responder chạy lệnh nguy hiểm, gửi dữ liệu sai nơi hoặc cấp quyền không hợp lệ.

### 7.2. Metadata của mỗi release

Mỗi pack nên có:
- Pack ID và release/version.
- Ngày build và thời điểm publish.
- Owner và approver.
- Danh sách tài liệu và checksum.
- Chữ ký số hoặc cơ chế xác minh integrity được tổ chức phê duyệt.
- Classification và audience.
- Expiry/review date.
- Nguồn canonical và cách báo lỗi.

### 7.3. Checksum và chữ ký

- Checksum giúp phát hiện file thay đổi so với manifest đã biết.
- Chữ ký số giúp xác minh manifest/release được phát hành bởi nguồn có thẩm quyền.
- Hash chỉ có ý nghĩa khi manifest/hash được lấy từ nguồn tin cậy.
- Không tin một checksum đặt cạnh file nếu cả hai có thể bị thay cùng lúc.
- Dùng công cụ xác minh đã được cài sẵn hoặc nằm trong quy trình được phê duyệt.

Không tự phát minh cơ chế crypto. Dùng thuật toán, key custody và signing pipeline theo tiêu chuẩn tổ chức.

### 7.4. Quy trình verify khi lấy pack

1. Xác định Pack ID và version.
2. Kiểm tra nguồn phân phối và release metadata.
3. Xác minh chữ ký/checksum theo hướng dẫn.
4. Kiểm tra expiry và trạng thái thu hồi nếu có thể truy cập.
5. Nếu không xác minh được, đánh dấu pack untrusted và dùng fallback đã được phê duyệt.
6. Ghi nhận bất thường sau khi có kênh liên lạc.

### 7.5. Không thực thi script chỉ vì nó nằm trong pack

Runbook có thể chứa command, script hoặc configuration snippet. Trước khi chạy:
- Kiểm tra nguồn và version.
- Xác nhận scope/environment.
- Kiểm tra permission và side effect.
- Xác nhận approval cần thiết.
- Ưu tiên command quan sát trước command thay đổi state.
- Không chạy file thực thi lạ từ media hoặc mirror chưa xác minh.

## 8. Quản lý version, freshness và thu hồi

### 8.1. Bản sao ngoại tuyến luôn có nguy cơ lỗi thời

Runbook có thể cũ sau khi:
- Endpoint, hostname hoặc IP thay đổi.
- Service owner/on-call roster thay đổi.
- Command hoặc API bị deprecated.
- Kiến trúc hoặc dependency thay đổi.
- Quyền truy cập và approval policy đổi.
- Một incident trước đó phát hiện bước nguy hiểm.

Offline availability mà không có freshness management có thể làm incident tệ hơn.

### 8.2. Metadata freshness

Mỗi tài liệu nên có:
- Document ID.
- Version hoặc revision.
- Owner chịu trách nhiệm.
- Reviewer/approver nếu cần.
- Last reviewed.
- Next review/expiry.
- Applicable service/environment.
- Related change hoặc incident.
- Canonical source.

### 8.3. Quy tắc phát hành pack

1. Owner cập nhật nội dung canonical.
2. Review technical accuracy, security và usability theo policy.
3. Build pack từ nguồn đã duyệt.
4. Sinh manifest/checksum và ký release nếu áp dụng.
5. Publish lên các distribution channel.
6. Xác nhận mirror/snapshot nhận đúng version.
7. Chạy smoke test mở file và tìm quick card.
8. Ghi release note và thu hồi version cũ theo policy.

### 8.4. Đồng bộ không được phá tính nhất quán

- Dùng version/revision rõ ràng.
- Publish pack hoàn chỉnh rồi chuyển pointer/version; tránh copy dở dang.
- Kiểm tra checksum sau sync.
- Không ghi đè bản đang dùng khi file mới chưa hoàn tất.
- Giữ ít nhất một bản release trước nếu policy yêu cầu rollback.
- Ghi thời điểm sync thành công và channel lỗi.

### 8.5. Expiry và stale warning

Nếu thiết bị offline quá lâu:
- Hiển thị ngày last sync.
- Cảnh báo tài liệu đã quá review date.
- Đánh dấu runbook có bước phụ thuộc endpoint/credential có thể đã thay đổi.
- Hướng dẫn người dùng chọn fallback hoặc gọi owner qua kênh thay thế.
- Không tự động xóa bản duy nhất nếu chưa có đường thay thế.

### 8.6. Thu hồi và xử lý tài liệu cũ

Khi một runbook sai hoặc nguy hiểm được phát hiện:
- Đánh dấu revoked/deprecated trong canonical index.
- Phát cảnh báo tới các distribution channel.
- Cập nhật manifest/denylist nếu cơ chế hỗ trợ.
- Hướng dẫn responder nhận diện bản cũ.
- Thu hồi bản in/media theo inventory.
- Ghi incident/change reference và owner xử lý.

Offline device có thể chưa nhận thông báo thu hồi. Vì vậy tài liệu cần expiry, cảnh báo stale và quy trình gọi xác minh cho thao tác rủi ro cao.

## 9. Truy cập khi SSO hoặc identity provider lỗi

### 9.1. Tránh vòng lặp phụ thuộc identity

Nếu cả wiki và emergency access đều yêu cầu đăng nhập qua cùng IdP, bản sao có thể vẫn không truy cập được. Thiết kế phải xác định:
- Ai được phép đọc emergency pack?
- Cơ chế xác thực nào còn hoạt động khi IdP chính lỗi?
- Ai phê duyệt và cấp quyền khẩn cấp?
- Quyền có giới hạn thời gian và scope không?
- Access có được ghi audit khi hệ thống chính chưa hoạt động?
- Làm sao đồng bộ audit sau recovery?

### 9.2. Break-glass access

Break-glass là quy trình truy cập khẩn cấp có kiểm soát, không phải tài khoản dùng chung hoặc mật khẩu viết trong runbook.

Một quy trình tốt có:
- Trigger rõ ràng và điều kiện sử dụng.
- Danh tính người yêu cầu và lý do.
- Scope/quyền tối thiểu cần thiết.
- Approval hoặc dual control theo policy.
- Expiry tự động hoặc thời hạn ngắn.
- Logging/audit độc lập nếu có thể.
- Alert khi quyền được kích hoạt.
- Review sau incident và thu hồi quyền.

### 9.3. Phân biệt quyền đọc tài liệu và quyền thay đổi hệ thống

Không phải ai cần đọc runbook cũng cần admin access. Tách:
- Read-only emergency documentation.
- Incident coordination/contact information.
- Diagnostic access.
- Change/administrative access.
- Security-sensitive procedures.

Quyền đọc rộng hơn có thể được cân nhắc cho nội dung không nhạy cảm; quyền thay đổi phải giới hạn theo role, scope và approval.

### 9.4. Không nhúng credential vào tài liệu

Không ghi password, API token, private key, recovery code, session cookie hoặc shared secret vào:
- Markdown/PDF ngoại tuyến.
- Bản in.
- QR code.
- Chat/email.
- Screenshot hoặc incident attachment.

Runbook chỉ dẫn tới quy trình lấy quyền/credential từ vault hoặc break-glass mechanism được phê duyệt. Nếu vault phụ thuộc IdP đang lỗi, cần một recovery design riêng đã được kiểm thử, không phải một bản password tĩnh.

### 9.5. Thiết bị và danh tính dự phòng

Đánh giá trước:
- Thiết bị nào được phép truy cập emergency pack?
- Có thiết bị continuity được quản lý và lưu an toàn?
- Có cách xác minh responder khi SSO unavailable?
- MFA fallback có được phê duyệt và chống phishing?
- Thiết bị dự phòng có patch, disk encryption và endpoint protection?
- Ai quản lý inventory và kiểm tra sẵn sàng?

Không tạo bypass MFA tùy tiện để xử lý sự cố identity.

## 10. Truy cập khi mạng nội bộ, DNS hoặc VPN lỗi

### 10.1. Tách nội dung khỏi đường truy cập

Runbook network outage không nên chỉ nằm ở hostname cần network đó mới resolve. Bản offline nên có:
- Tên service và dependency.
- Endpoint/reference cần thiết ở mức được phép.
- Owner và escalation contact.
- Cách xác minh endpoint hiện hành.
- Quy trình failover đã phê duyệt.
- Những thao tác không được thực hiện khi không xác nhận được routing.

IP tĩnh có thể hết hiệu lực hoặc trỏ sai môi trường. Không coi danh sách IP cũ là giải pháp thay thế DNS nếu chưa có owner và expiry.

### 10.2. Out-of-band network

Out-of-band (OOB) là đường liên lạc/truy cập tách khỏi mạng đang gặp lỗi, ví dụ voice carrier, management network riêng hoặc continuity access đã phê duyệt.

Yêu cầu:
- Failure domain độc lập đủ theo threat model.
- Chỉ dùng endpoint và thiết bị đã được phê duyệt.
- Authentication và authorization rõ.
- Audit và logging phù hợp.
- Kiểm tra định kỳ trong drill.
- Có phương án thứ hai nếu OOB đầu tiên cũng hỏng.

### 10.3. Không tạo đường quản trị bí mật

Không để địa chỉ quản trị, tài khoản hoặc port không được kiểm soát trong tài liệu công khai. OOB phải là một phần của kiến trúc security được quản lý, có owner, logging và review.

### 10.4. Khi chỉ còn thiết bị cục bộ

Quick card cần chỉ rõ:
- Các bước quan sát có thể thực hiện an toàn.
- Điều gì không thể xác minh khi mất network.
- Hành động nào phải chờ kết nối hoặc authority.
- Cách ghi nhận command/time/result offline.
- Cách liên lạc để xin quyết định.

Không thực hiện destructive action dựa trên trạng thái cache hoặc thông tin stale khi không thể xác minh target.

## 11. Kênh liên lạc thay thế khi chat/email lỗi

### 11.1. Lập communication fallback matrix

| Kênh chính | Failure mode | Kênh thay thế tham khảo | Kiểm soát cần có |
|---|---|---|---|
| Chat nội bộ | SaaS/SSO/network outage | Voice bridge hoặc phone tree | Roster cập nhật, bridge ID xác thực |
| Email công ty | Mail provider/IdP lỗi | Voice/SMS theo policy | Không gửi secret/PII qua SMS |
| Video conference | App/network lỗi | Dial-in audio bridge | Moderator, access code và fallback host |
| Incident tool | SaaS outage | Offline incident log + voice coordination | Sync và audit sau recovery |
| Status page nội bộ | Internal DNS/network lỗi | External status channel đã phê duyệt | Public-safe content và authorized publisher |

### 11.2. Phone tree

Phone tree cần:
- Danh sách role và người thay thế.
- Thứ tự escalation.
- Kênh liên hệ và timezone.
- Thời gian chờ trước khi gọi fallback.
- Hướng dẫn nếu không liên hệ được.
- Cách cập nhật số liên lạc.
- Owner và ngày kiểm tra gần nhất.

Không đặt danh sách số cá nhân nhạy cảm trong bản phát hành rộng. Phân quyền theo audience và policy privacy.

### 11.3. Xác thực bridge và thông điệp

Trong outage, attacker có thể lợi dụng sự hỗn loạn để giả mạo bridge hoặc yêu cầu credential. Người tham gia cần biết:
- Cách xác minh bridge ID/kênh.
- Ai có quyền phát lệnh thay đổi.
- Cách xác minh yêu cầu break-glass.
- Cách báo cáo kênh đáng ngờ.
- Không gửi secret hoặc token qua kênh dự phòng.

### 11.4. Ghi nhận khi incident tool không dùng được

Dùng offline incident log có các trường:
- Incident ID tạm thời.
- Timestamp và timezone.
- Người ghi và role.
- Observation/fact.
- Decision và approver.
- Action, scope và người thực hiện.
- Kết quả/verification.
- Communication sent.
- Follow-up/owner.

Khi tool phục hồi, chuyển log vào hệ thống chính, giữ nguồn gốc và tránh tạo timestamp giả hoặc xóa bản ghi gốc.
## 12. Bảo mật và phân loại nội dung ngoại tuyến

### 12.1. Không phải mọi runbook đều có cùng mức nhạy cảm

Runbook có thể chứa topology, endpoint quản trị, customer impact, internal contacts, recovery design hoặc security procedures. Phân loại nội dung trước khi chọn distribution channel.

| Classification tham khảo | Nội dung | Cách phân phối |
|---|---|---|
| **Public-safe** | Hướng dẫn status page, thông tin khách hàng đã duyệt | Kênh công khai đã phê duyệt |
| **Internal** | Quy trình response tổng quát, service owner role | Kênh nội bộ có kiểm soát |
| **Confidential** | Network topology, operational contact, internal endpoint | Encrypted distribution, audience giới hạn |
| **Restricted** | Security response, sensitive access workflow, forensic procedure | Chỉ người được ủy quyền, kho và audit riêng |

Classification cụ thể phải theo policy của tổ chức.

### 12.2. Tối thiểu hóa dữ liệu

- Chỉ đưa vào pack nội dung cần cho nhiệm vụ ứng phó.
- Mask customer identifiers và ví dụ chứa dữ liệu thật.
- Không chứa secret, password, token, private key hoặc recovery code.
- Không đưa raw production logs hoặc customer payload vào emergency pack.
- Tách contact details và restricted security procedures.
- Dùng link/reference có phân quyền khi tài liệu cần dữ liệu chuyên biệt.

### 12.3. Mã hóa và bảo vệ thiết bị

- Mã hóa thiết bị và removable media theo policy.
- Quản lý key riêng với failure domain được đánh giá.
- Không hardcode decryption key cạnh file được mã hóa.
- Giới hạn copy/export/print theo classification.
- Khóa thiết bị khi không sử dụng.
- Báo mất thiết bị ngay theo security procedure.
- Xóa/thu hồi bản sao theo quy trình khi thiết bị chuyển chủ hoặc nhân sự rời vai trò.

### 12.4. Threat model cho emergency pack

Đánh giá tối thiểu:
- Kẻ tấn công có thể sửa nội dung không?
- Có thể thay manifest hoặc checksum không?
- Có thể giả mạo kênh phân phối không?
- Thiết bị offline có thể bị compromise?
- Bản in có thể bị chụp ảnh hoặc thất lạc?
- Bản sao cũ có thể được dùng để cấp quyền sai?
- Có thể lấy được topology/contact details từ pack không?

Đặt control tương ứng: signature verification, controlled distribution, access review, encryption, expiry, inventory và incident reporting.

## 13. Tạo và phân phối emergency pack có kiểm soát

### 13.1. Một nguồn canonical

Giữ một nguồn canonical có owner và review process. Các bản offline/mirror là artifact được sinh từ release đã duyệt, không phải nơi mọi người tự chỉnh sửa độc lập.

### 13.2. Pipeline phát hành tham khảo

~~~mermaid
flowchart TD
    A[Canonical runbooks] --> B[Owner review]
    B --> C[Security and usability checks]
    C --> D[Build emergency pack]
    D --> E[Generate manifest and checksums]
    E --> F[Sign approved release]
    F --> G[Publish static mirror]
    F --> H[Sync managed offline devices]
    F --> I[Prepare controlled print/media]
    G --> J[Verify version and integrity]
    H --> J
    I --> J
    J --> K[Record distribution and freshness]
~~~

### 13.3. Kiểm tra sau publish

- Pack mở được bằng ứng dụng đã được phê duyệt.
- Index và quick cards dẫn tới đúng nội dung.
- File không bị thiếu hoặc truncate.
- Manifest/checksum/signature verify thành công.
- Version hiển thị nhất quán trên các channel.
- Audience và classification đúng.
- Distribution job báo thiết bị/mirror lỗi có thể theo dõi.
- Có owner nhận lỗi publish và xử lý.

### 13.4. Sync có kiểm soát

- Chỉ đồng bộ từ canonical release đã duyệt.
- Dùng atomic publish hoặc versioned directory để tránh bản nửa cũ nửa mới.
- Giữ bản trước theo policy.
- Không cho endpoint offline đẩy ngược chỉnh sửa vào canonical.
- Ghi last successful sync và version trên thiết bị.
- Retry sync khi network phục hồi nhưng kiểm tra integrity trước khi activate version mới.

### 13.5. Không biến sync thành dependency runtime

Responder phải mở được bản đã sync khi network mất. App đọc offline pack không nên gọi API bắt buộc tới wiki, telemetry hoặc remote key service chỉ để render nội dung. Kiểm thử chế độ airplane/offline thực tế.

## 14. Chuẩn hóa nội dung runbook để dùng trong outage

### 14.1. Metadata đầu trang

Mỗi runbook trong pack nên ghi:
- Document ID và title.
- Service/system và environment.
- Owner và escalation role.
- Version/revision.
- Last reviewed và next review/expiry.
- Classification.
- Preconditions và scope.
- Canonical source reference.
- Cách xác minh phiên bản và integrity.

### 14.2. Cấu trúc procedure

1. **Purpose:** sự cố nào procedure giải quyết?
2. **Trigger:** symptom/threshold/condition nào cho phép dùng?
3. **Scope:** service, region, tenant và môi trường?
4. **Safety:** tác động, điều kiện dừng, hành động bị cấm?
5. **Prerequisites:** quyền, người phê duyệt, evidence cần có?
6. **Steps:** hành động tuần tự, mỗi bước một mục tiêu.
7. **Expected result:** trạng thái quan sát được sau bước.
8. **Failure branch:** nếu kết quả khác dự kiến thì làm gì?
9. **Verification:** xác nhận service/data/security state ra sao?
10. **Escalation/handoff:** gọi ai và chuyển giao thông tin nào?
11. **Recovery/cleanup:** hoàn nguyên temporary control và ghi nhận?

### 14.3. Viết cho điều kiện thiếu công cụ

- Ghi tên metric và ý nghĩa, không chỉ link dashboard.
- Nêu query/reference có thể tái tạo nếu được phép.
- Có fallback nếu dashboard không truy cập.
- Ghi cách nhận biết dữ liệu stale hoặc incomplete.
- Không giả định người đọc có thể mở chat thread.
- Đưa contact/role fallback vào tài liệu phù hợp classification.
- Tránh lệnh phụ thuộc shell alias, local script hoặc package không có sẵn.

### 14.4. Tách observe và change

Đánh dấu rõ:
- **Observe:** đọc trạng thái, kiểm tra health, xem version.
- **Decision:** xác định có đủ điều kiện hành động hay cần approval.
- **Change:** thay đổi routing, config, permission, data hoặc runtime.
- **Verify:** kiểm tra hiệu quả và side effect.

Người trực không nên nhầm một lệnh quan sát với lệnh thay đổi state, nhất là khi chỉ có bản in hoặc terminal hạn chế.

### 14.5. Dùng ngôn ngữ không mơ hồ

Tránh “kiểm tra hệ thống” hoặc “khôi phục nếu cần”. Viết rõ service, scope, command/tool đã được phê duyệt, expected output và điều kiện dừng. Nếu một bước không thể thực hiện khi network down, ghi rõ dependency và alternate path.

## 15. Ownership, review và lifecycle

### 15.1. Vai trò

| Role | Trách nhiệm |
|---|---|
| **Document owner** | Nội dung đúng, review và phát hành |
| **Service owner** | Xác nhận procedure phù hợp service và recovery design |
| **Security owner** | Classification, access, secret/data review |
| **Pack maintainer** | Build, manifest, signing, distribution và expiry |
| **Continuity owner** | Bản sao, OOB path và drill readiness |
| **Incident Command** | Dùng tài liệu trong incident, báo lỗi/stale content |

### 15.2. Review cadence theo rủi ro

Review khi:
- Có incident hoặc near miss liên quan procedure.
- Architecture, endpoint, identity hoặc network path thay đổi.
- Owner/roster hoặc escalation path thay đổi.
- Command hoặc API bị deprecated.
- Security review phát hiện exposure.
- Đến review date/expiry.
- Drill cho thấy responder không tìm hoặc không dùng được hướng dẫn.

Critical runbook cần review thường xuyên hơn reference docs. Tần suất phải theo policy và tốc độ thay đổi hệ thống.

### 15.3. Ownership không chỉ là tên team

Mỗi tài liệu cần owner role và cá nhân/team chịu trách nhiệm hiện tại. Khi owner đổi vai trò, phải có handoff và người thay thế. Không để tài liệu critical ở trạng thái orphaned.

### 15.4. Change history

Ghi:
- Version cũ và mới.
- Nội dung thay đổi.
- Lý do/incident/change reference.
- Người sửa và reviewer.
- Ngày publish.
- Channel đã cập nhật.
- Kết quả smoke test.

### 15.5. Exception

Nếu một runbook chưa thể offline hóa:
- Ghi dependency và failure mode.
- Đánh giá risk và compensating control.
- Chỉ định owner.
- Có expiry/review date.
- Có phương án thay thế tạm thời.
- Escalate theo risk acceptance policy.

Exception không được mặc định gia hạn vô thời hạn.

## 16. Diễn tập khả năng truy cập tài liệu

### 16.1. Mục tiêu drill

Kiểm tra responder có thể:
- Tìm emergency pack khi wiki không mở.
- Xác minh version và integrity.
- Đọc quick response card offline.
- Liên hệ IC qua kênh thay thế.
- Tìm đúng owner và service procedure.
- Nhận biết tài liệu stale/revoked.
- Ghi nhận action offline.
- Chuyển dữ liệu về hệ thống chính sau recovery.

### 16.2. Các loại drill

- **Offline retrieval drill:** tắt network trên thiết bị thử nghiệm và tìm runbook.
- **Identity outage tabletop:** giả lập SSO/IdP lỗi và kiểm tra break-glass workflow.
- **DNS/VPN outage drill:** kiểm tra OOB path và thông tin endpoint.
- **Communications drill:** kiểm tra phone tree/voice bridge và xác thực bridge.
- **Stale content drill:** cố ý cung cấp bản cũ trong môi trường drill để xem responder nhận diện.
- **Recovery sync drill:** ghi offline log rồi nhập lại incident tool.
- **Lost device tabletop:** diễn tập thu hồi quyền và xử lý bản sao trên thiết bị mất.

### 16.3. Đo thời gian và chất lượng

Ghi:
- Time to locate pack.
- Time to verify authenticity/version.
- Time to contact IC/owner.
- Time to open correct service procedure.
- Tỷ lệ người tham gia tìm đúng tài liệu.
- Số bước không thể thực hiện do dependency.
- Số tài liệu stale hoặc thiếu.
- Lỗi integrity/access và thời gian xử lý.

### 16.4. Drill không được gây rủi ro production

- Dùng môi trường và account drill đã phê duyệt.
- Không ngắt IdP/network production chỉ để thử.
- Không dùng credential thật trong tài liệu test.
- Không thực hiện destructive recovery action.
- Thông báo rõ drill để tránh kích hoạt incident giả.
- Có controller dừng drill khi ảnh hưởng thật xuất hiện.

## 17. Quy trình khi hệ thống chính phục hồi

### 17.1. Không đồng bộ mù ngay khi network trở lại

Trước khi đưa ghi chú offline hoặc bản sửa vào hệ thống chính:
- Xác minh hệ thống chính thực sự ổn định.
- Xác minh account và device không bị compromise.
- Kiểm tra pack/source version.
- Phân biệt nội dung canonical với ghi chú phát sinh trong incident.
- Quét/kiểm tra file theo policy.
- Xác định dữ liệu nào được phép nhập.

### 17.2. Hợp nhất offline incident log

1. Giữ nguyên bản ghi gốc và metadata.
2. Ghi người chuyển, thời điểm và nguồn.
3. Nhập vào incident tool theo timestamp gốc và timezone.
4. Giữ collection/sync time riêng.
5. Liên kết quyết định và action với owner.
6. Xử lý duplicate record bằng reference, không âm thầm xóa.
7. Xác nhận Scribe/IC đã review.

### 17.3. Cập nhật tài liệu sau incident

- Ghi feedback và bước không hoạt động.
- Tạo change request cho canonical runbook.
- Không sửa trực tiếp offline pack như nguồn chính.
- Review security/access issue phát hiện trong incident.
- Build release mới và phân phối lại.
- Thu hồi bản cũ theo quy trình.
- Lên lịch drill lại nếu control thay đổi đáng kể.

### 17.4. Lessons learned về chính khả năng truy cập

Post-incident review nên hỏi:
- Responder có tìm được tài liệu đúng không?
- Tài liệu có thể mở khi SSO/network lỗi?
- Version có rõ và đáng tin?
- Kênh liên lạc dự phòng có hoạt động?
- Break-glass có đủ nhanh và có audit?
- Có lộ thông tin nhạy cảm không?
- Bước nào cần thiết nhưng bị phụ thuộc vào hệ thống đã lỗi?

## 18. Các chỉ số readiness

| Metric | Cách hiểu |
|---|---|
| Critical runbook offline coverage | Tỷ lệ runbook critical có bản sao độc lập đã kiểm thử |
| Pack freshness | Tỷ lệ thiết bị/mirror đang ở version còn hiệu lực |
| Integrity verification success | Tỷ lệ pack verify thành công trong drill |
| Retrieval time | Thời gian tìm và mở đúng runbook |
| OOB contact success | Tỷ lệ liên hệ được IC/owner qua kênh thay thế |
| Break-glass audit completeness | Tỷ lệ emergency access có request, approver, expiry và review |
| Stale document rate | Tỷ lệ tài liệu quá review date hoặc bị thu hồi nhưng còn phân phối |
| Drill pass rate | Tỷ lệ drill đạt tiêu chí truy cập và thực thi an toàn |
| Offline handoff completeness | Tỷ lệ log offline được nhập và đối soát đầy đủ |

Không dùng coverage đơn lẻ để tuyên bố sẵn sàng. Một pack có mặt nhưng không verify, không tìm thấy hoặc quá cũ vẫn là một gap.

### 18.1. Đặt target có ý nghĩa

Ví dụ target nội bộ có thể gồm:
- Tất cả Tier 0 runbooks có ít nhất một đường truy cập độc lập đã được drill.
- Người trực tìm quick card trong thời gian mục tiêu đã thống nhất.
- 100% release pack có manifest và metadata freshness.
- Mọi break-glass access được audit và review sau sử dụng.
- Không có secret trong pack theo kiểm tra tự động và review.

Target phải phù hợp criticality và được service/security owners chấp thuận.

## 19. Tình huống end-to-end: SSO và wiki cùng không truy cập được

### 19.1. 09:02 — Identity provider suy giảm

Responder không đăng nhập được wiki, chat và cloud console. Monitoring cho thấy IdP latency tăng, nhiều user bị MFA timeout.

Những việc cần làm:
- Dùng emergency pack đã sync trên thiết bị được quản lý.
- Xác minh Pack ID, version và integrity.
- Dùng phone tree/voice bridge đã được kiểm tra để gọi IC.
- Ghi nhận thời điểm và scope của lỗi identity.
- Không chia sẻ password/recovery code qua chat hoặc SMS.

### 19.2. 09:08 — Network nội bộ cũng chập chờn

DNS nội bộ không resolve wiki mirror nằm cùng network. Responder chuyển sang bản offline đã mã hóa, xác minh manifest từ nguồn tin cậy đã được chuẩn bị trước và mở identity-outage quick card.

IC phân công:
- Identity workstream kiểm tra IdP/federation.
- Network workstream đánh giá DNS/VPN.
- Security workstream kiểm soát break-glass access.
- Scribe ghi quyết định vào offline incident log.
- Communications lead dùng voice bridge và kênh status đã phê duyệt.

### 19.3. 09:15 — Cần khôi phục dịch vụ trọng yếu

Runbook offline chỉ rõ các bước quan sát, authority và điều kiện failover. Đội xác minh service owner và approval qua kênh OOB. Các thay đổi có scope, owner, stop condition và verification. Không dùng endpoint cũ trong bản in khi chưa xác nhận.

### 19.4. 09:40 — Hệ thống chính phục hồi

Trước khi sync:
- Xác nhận IdP và network ổn định.
- Xác minh thiết bị và account không bị compromise.
- Giữ nguyên offline log và timestamps.
- Nhập decision/action records vào incident tool.
- Đối chiếu duplicate entries.
- Ghi feedback về mirror, pack freshness và OOB channel.

### 19.5. Sau incident

Review xác định wiki phụ thuộc IdP và DNS cùng failure domain. Action có thể gồm static mirror ở domain độc lập, thiết bị offline được quản lý, phone tree đã verify và drill định kỳ. Mỗi action cần owner, acceptance test và effectiveness test.

## 20. Mẫu metadata và manifest của emergency pack

### 20.1. Metadata pack

~~~yaml
emergency_pack:
  pack_id: DEVOPS-IR-CORE
  version: 2026.12.01.1
  built_at: 2026-12-01T02:00:00Z
  published_at: 2026-12-01T03:00:00Z
  owner: incident-readiness-owner
  approver: operations-security-review
  classification: confidential
  audience: incident-responders
  last_reviewed: 2026-11-28
  next_review: 2027-02-28
  canonical_source: approved-document-repository
  integrity_manifest: manifest.sha256
  signature_reference: approved-signing-system
  contents:
    - START-HERE.md
    - POLICIES/severity-and-declaration.md
    - CONTACTS/incident-command.md
    - PLATFORM/identity-outage.md
    - PLATFORM/dns-outage.md
  channels:
    - independent-static-mirror
    - managed-offline-device
~~~

Đây là ví dụ dữ liệu giả. Không dùng tên người, endpoint, contact hoặc reference nội bộ thật trong tài liệu mẫu được phân phối rộng.

### 20.2. Metadata tài liệu

~~~yaml
document:
  id: RB-IDENTITY-OUTAGE
  title: Identity provider unavailable
  service: workforce-identity
  owner_role: identity-service-owner
  version: 4.2
  last_reviewed: 2026-11-28
  expires_at: 2027-02-28
  classification: confidential
  scope:
    environments:
      - production
    regions:
      - approved-region-set
  trigger:
    - sso-authentication-failure-above-policy-threshold
  prerequisites:
    - incident-commander-assigned
    - emergency-access-policy-confirmed
  canonical_reference: approved-wiki-document-id
~~~

### 20.3. Offline incident log

~~~text
OFFLINE INCIDENT LOG

Incident ID:
Pack ID / version:
Date and timezone:
Recorder / role:

TIME | OBSERVATION / DECISION / ACTION | OWNER | SOURCE | RESULT
     |                                 |       |        |

Decision authority:
Communication channel:
Evidence references:
Unresolved questions:
Sync owner:
Imported to incident system at:
Reviewed by:
~~~

Không ghi secret, token hoặc raw customer data vào log offline. Dùng reference và secure storage theo policy.

## 21. Runbook: chuẩn bị và vận hành emergency documentation pack

~~~text
RUNBOOK — Keep critical runbooks accessible during primary system outage

PURPOSE
  Preserve access to trusted operational guidance when wiki, SSO or network fails.

1. INVENTORY
   - List Tier 0/Tier 1 services and emergency procedures.
   - Map wiki, IdP, DNS, VPN, storage, KMS and comms dependencies.
   - Identify common failure domains and gaps.

2. CLASSIFY
   - Set audience and data classification.
   - Remove secrets, tokens, PII and unnecessary topology.
   - Separate restricted procedures and contacts.

3. BUILD
   - Export approved canonical content.
   - Generate pack metadata and manifest.
   - Sign release using approved signing process.

4. DISTRIBUTE
   - Publish to independent static mirror.
   - Sync encrypted copies to managed devices.
   - Maintain controlled print/media only where approved.

5. VERIFY
   - Check signature/checksum and version.
   - Open files with offline-capable tools.
   - Confirm index, contacts and quick cards.
   - Record failed devices/mirrors and assign owner.

6. ACCESS DURING OUTAGE
   - Identify current failure domain.
   - Use the independent path appropriate to the failure.
   - Verify pack authenticity and freshness.
   - Contact IC through tested OOB channel.
   - Follow authority, safety and approval requirements.

7. RECORD
   - Use offline incident log if primary tooling is unavailable.
   - Record timestamp, timezone, decision, owner and result.
   - Do not put credentials or sensitive payloads in the pack.

8. RECOVER
   - Validate primary systems and device/account integrity.
   - Preserve original offline records.
   - Import and reconcile records into the incident system.
   - Update canonical runbooks through normal review.

9. MAINTAIN
   - Review ownership, expiry, freshness and distribution.
   - Revoke obsolete packs.
   - Run retrieval, OOB and break-glass drills.
   - Track readiness gaps to closure.
~~~

Runbook này là khung hướng dẫn. Thực hiện theo policy security, identity, continuity và quyền hạn của tổ chức; không tự tạo bypass hoặc đường quản trị ngoài quy trình được phê duyệt.

## 22. Diễn tập tabletop: tài liệu và kênh ứng phó có còn dùng được?

### 22.1. Tám lượt inject

**Lượt 1 — Wiki unavailable:** wiki lỗi nhưng SSO và network còn. Người học tìm static mirror và xác minh version.

**Lượt 2 — SSO unavailable:** IdP lỗi làm responder không đăng nhập được. Người học mở offline pack và gọi IC qua OOB.

**Lượt 3 — DNS/VPN unavailable:** mirror nội bộ cũng không resolve. Người học chọn bản offline độc lập và ghi những gì không thể xác minh.

**Lượt 4 — Pack stale:** thiết bị có version quá review date. Người học xác định nội dung nào có thể dùng, nội dung nào cần xác minh qua owner và fallback.

**Lượt 5 — Manifest mismatch:** checksum không khớp. Người học đánh dấu pack untrusted và chuyển sang release đã xác minh.

**Lượt 6 — Break-glass request:** người gọi yêu cầu credential qua SMS. Người học xác minh danh tính, authority và dùng quy trình emergency access.

**Lượt 7 — Primary system restored:** offline notes cần nhập vào incident tool. Người học giữ timestamp gốc, collection time và audit.

**Lượt 8 — Lost device:** thiết bị chứa offline pack bị thất lạc. Người học thực hiện báo mất, thu hồi quyền, đánh giá exposure và cập nhật inventory.

### 22.2. Tiêu chí đạt

| Năng lực | Bằng chứng |
|---|---|
| Discoverability | Tìm đúng pack và quick card trong thời gian mục tiêu |
| Authenticity | Verify version, manifest và signature theo quy trình |
| Independence | Đường truy cập không phụ thuộc failure domain đang lỗi |
| Authorization | Đọc tài liệu và quyền thay đổi được phân tách |
| Communication | Gọi được IC/owner qua OOB đã kiểm tra |
| Safety | Không chạy action nguy hiểm từ tài liệu stale/untrusted |
| Privacy | Không lộ secret/PII qua bản sao hoặc kênh thay thế |
| Recording | Offline log có timestamp, owner và decision |
| Recovery | Sync và đối soát log sau khi hệ thống chính phục hồi |
| Governance | Có owner, expiry, review và action cho gap phát hiện |

### 22.3. Debrief

- Người tham gia có biết pack nằm ở đâu trước khi drill không?
- Có dependency nào khiến bản sao cũng không mở được?
- Người dùng phân biệt bản stale với bản revoked như thế nào?
- OOB channel có xác thực và chống giả mạo không?
- Break-glass có nhanh nhưng vẫn audit được?
- Tài liệu chứa nội dung nào không nên phân phối offline?
- Ai sẽ sửa gap và khi nào kiểm tra lại?

## 23. Bài tập áp dụng có lời giải

### Bài A — Wiki và SSO cùng down

Wiki không truy cập được; login cũng lỗi do IdP outage.

**Câu hỏi:** Người trực tìm runbook ở đâu?

**Gợi ý:** Dùng emergency pack đã sync trên thiết bị được quản lý hoặc static mirror có identity path độc lập. Xác minh version/integrity và gọi IC qua OOB.

### Bài B — Mirror cùng failure domain

Static mirror nằm cùng cloud account, DNS và IdP với wiki chính.

**Câu hỏi:** Mirror có tạo redundancy?

**Gợi ý:** Chưa đủ. Vẽ dependency map, xác định shared failure domains và thiết kế mirror/account/network/identity độc lập phù hợp threat model.

### Bài C — File offline không mở được

Responder có PDF nhưng thiết bị yêu cầu plugin hoặc font tải từ Internet.

**Câu hỏi:** Cần thay đổi gì?

**Gợi ý:** Dùng định dạng và reader offline đã được phê duyệt; smoke test khi airplane mode; đưa metadata và quick card vào file tự chứa.

### Bài D — Pack cũ hơn kiến trúc hiện tại

Runbook offline ghi hostname và command đã deprecated.

**Câu hỏi:** Có tiếp tục làm theo?

**Gợi ý:** Kiểm tra version, expiry và canonical reference; không dùng bước thay đổi state khi không xác minh được. Dùng fallback đã phê duyệt và gọi owner qua OOB.

### Bài E — Checksum mismatch

Manifest không khớp file được tải.

**Câu hỏi:** Có thể dùng file nếu nội dung trông đúng?

**Gợi ý:** Không tin file chưa verify. Đánh dấu untrusted, chuyển sang release đã xác minh và báo pack maintainer.

### Bài F — Break-glass qua SMS

Một người tự xưng là manager yêu cầu responder gửi recovery code qua SMS.

**Câu hỏi:** Làm gì?

**Gợi ý:** Không gửi credential. Xác minh danh tính qua kênh/authority độc lập và làm theo break-glass workflow đã phê duyệt.

### Bài G — Bản in có số điện thoại cá nhân

Emergency pack in rộng có contact details của nhiều nhân viên.

**Câu hỏi:** Rủi ro và cách sửa?

**Gợi ý:** Giảm dữ liệu cá nhân, phân tầng contact directory, giới hạn nơi lưu, có owner/review/expiry và quy trình tiêu hủy bản cũ.

### Bài H — Thiết bị cá nhân chứa pack

Responder tự tải bản confidential vào personal cloud để tiện dùng.

**Câu hỏi:** Có phù hợp?

**Gợi ý:** Không nếu chưa được policy cho phép. Dùng managed device/distribution channel, xử lý bản sao theo security process và đánh giá exposure.

### Bài I — KMS cùng region bị lỗi

File đã mã hóa nhưng key retrieval phụ thuộc KMS trong region đang outage.

**Câu hỏi:** Bản sao có thể dùng?

**Gợi ý:** Có thể không. Thiết kế key recovery/custody độc lập theo policy, thử nghiệm trước; không đặt key cạnh ciphertext hoặc tạo bypass tự phát.

### Bài J — Không liên hệ được IC

Chat và email đều lỗi; phone tree có số cũ.

**Câu hỏi:** Cần action nào?

**Gợi ý:** Cập nhật roster có owner, fallback contact và verification cadence; drill voice bridge; theo dõi contact success và expiry.

### Bài K — Incident tool không hoạt động

Scribe ghi quyết định trên giấy nhưng không có timezone.

**Câu hỏi:** Làm sao hợp nhất sau incident?

**Gợi ý:** Giữ bản gốc, bổ sung timezone/uncertainty từ nguồn có thể xác minh, ghi collection time riêng, nhập và review với IC.

### Bài L — Sync dở dang

Một số file mới, một số file cũ trên thiết bị.

**Câu hỏi:** Dùng pack này?

**Gợi ý:** Không coi tập file hỗn hợp là release hợp lệ. Dùng versioned/atomic publish, verify manifest và giữ bản release hoàn chỉnh trước đó.

### Bài M — Runbook bị thu hồi nhưng thiết bị offline

Một command nguy hiểm vừa bị revoke; thiết bị responder chưa sync.

**Câu hỏi:** Làm sao giảm rủi ro?

**Gợi ý:** Có expiry/stale warning, revoke notification qua kênh khác, owner/contact verification trước high-risk action và periodic sync. Không chạy command chỉ dựa trên bản cũ.

### Bài N — OOB dùng chung carrier

Mạng công ty lỗi và OOB voice bridge cũng phụ thuộc carrier bị outage.

**Câu hỏi:** Có độc lập không?

**Gợi ý:** Chưa đủ. Threat model cần thêm phương án thứ hai với failure domain khác, được phê duyệt và drill.

### Bài O — Người đọc có quyền admin

Tất cả người cần đọc emergency pack đều được cấp admin để truy cập nhanh.

**Câu hỏi:** Cải thiện?

**Gợi ý:** Tách quyền đọc tài liệu, diagnostic và quyền thay đổi. Dùng least privilege, break-glass scoped access, expiry và audit.

### Bài P — Bản offline chứa token

Một token production bị đưa vào quick card để responder thao tác nhanh.

**Câu hỏi:** Xử lý?

**Gợi ý:** Loại bỏ token khỏi pack, xử lý theo security incident process, đánh giá revoke/rotation và thay bằng quy trình lấy credential có kiểm soát.

### Bài Q — Drill chỉ mở file

Nhóm drill thành công vì mở được PDF nhưng chưa thử gọi IC hoặc xác minh version.

**Câu hỏi:** Drill đã đủ?

**Gợi ý:** Chưa. Mở rộng tiêu chí sang discoverability, authenticity, OOB communication, authorization, safety và offline recording.

### Bài R — Hệ thống chính phục hồi

Wiki và incident tool hoạt động lại sau outage; scribe định xóa bản ghi offline.

**Câu hỏi:** Có nên xóa ngay?

**Gợi ý:** Không. Giữ bản gốc theo retention, nhập/đối soát vào hệ thống chính, ghi source/timezone/collection time và chỉ xử lý bản sao theo retention policy.

## 24. Sai lầm thường gặp khi thiết kế emergency documentation

| Sai lầm | Vì sao nguy hiểm | Cách làm phù hợp |
|---|---|---|
| Chỉ có một bản wiki | Cùng failure domain với hệ thống bị lỗi | Nhiều đường truy cập độc lập theo threat model |
| Mirror vẫn dùng cùng SSO/DNS | Identity/network outage làm mirror vô dụng | Kiểm tra dependency và failure domain |
| Offline file không có version | Không biết tài liệu còn phù hợp | Pack ID, revision, last review và expiry |
| Hash đặt cạnh file không được bảo vệ | Cả file và hash có thể bị thay | Manifest lấy từ nguồn tin cậy, signature verify |
| Đưa secret vào PDF | Tạo bản credential khó thu hồi | Dùng approved vault/break-glass workflow |
| Dùng personal cloud/USB | Khó quản lý access, malware và retention | Managed device/media theo policy |
| Bản in không có expiry | Hướng dẫn cũ tiếp tục được sử dụng | Version, owner, review date và thu hồi |
| Sync trực tiếp từng file | Tạo pack nửa cũ nửa mới | Versioned/atomic release |
| Chỉ test khi có incident | Phát hiện gap quá muộn | Retrieval, OOB và recovery drills định kỳ |
| Không có contact fallback | Không điều phối được khi chat down | Phone tree/voice bridge có owner và test |
| Break-glass là tài khoản dùng chung | Không xác định được người dùng và hành động | Named identity, scoped permission, expiry, audit |
| Không kiểm tra stale/revoked pack | Command cũ có thể gây outage thứ cấp | Expiry, revocation notice và verify trước high-risk action |
| Chỉ đo số lượng bản sao | Không chứng minh bản sao mở được | Đo retrieval, integrity, freshness và drill pass |
| Xóa offline notes sau sync | Mất provenance và audit | Giữ source theo retention và đối soát |

## 25. Checklist: emergency pack đã thực sự sẵn sàng?

### 25.1. Nội dung và dependency

- [ ] Tier 0/Tier 1 services và emergency procedures đã được xác định.
- [ ] Wiki, IdP, DNS, VPN, storage, KMS và communications dependencies đã được map.
- [ ] Shared failure domains và single points of failure đã được xử lý.
- [ ] START-HERE, quick cards, contacts, safety và recovery procedures có đủ.
- [ ] Runbook ghi trigger, scope, prerequisites, stop condition và verification.
- [ ] Nội dung nhạy cảm được phân loại và tối thiểu hóa.
- [ ] Không có secret, token, private key hoặc unnecessary customer data.

### 25.2. Phân phối và integrity

- [ ] Có ít nhất một đường truy cập độc lập đã được kiểm thử.
- [ ] Mirror/offline device/media thuộc distribution channel được phê duyệt.
- [ ] Pack ID, version, owner, last review và expiry rõ.
- [ ] Manifest/checksum/signature có thể verify theo quy trình.
- [ ] Reader và file mở được khi offline.
- [ ] Sync là atomic/versioned; không tạo pack hỗn hợp.
- [ ] Bản cũ có cơ chế cảnh báo và thu hồi.

### 25.3. Access và communication

- [ ] Read access tách khỏi admin/change access.
- [ ] Break-glass có trigger, scope, approval, expiry và audit.
- [ ] Không có credential tĩnh trong pack.
- [ ] Thiết bị được quản lý và mã hóa.
- [ ] OOB contact/voice bridge/phone tree đã được kiểm tra.
- [ ] Kênh thay thế có cách xác minh tính xác thực.
- [ ] Có fallback thứ hai khi OOB chính không hoạt động.

### 25.4. Drill và governance

- [ ] Người trực biết tìm pack mà không cần mở wiki/chat.
- [ ] Drill kiểm tra authenticity, freshness và OOB communication.
- [ ] Offline incident log đã được thực hành.
- [ ] Recovery sync và audit reconciliation đã được kiểm thử.
- [ ] Mỗi tài liệu có owner và review cadence.
- [ ] Stale/revoked content có quy trình xử lý.
- [ ] Readiness metrics có target và owner.
- [ ] Gap phát hiện trong drill có action, priority và due date.

Năm câu hỏi nhanh:

> **Nếu wiki, SSO và DNS nội bộ cùng lỗi, responder mở tài liệu ở đâu?**
> **Làm sao biết bản offline là bản đúng, chưa bị sửa và chưa hết hạn?**
> **Ai có thể đọc tài liệu và ai có quyền thực hiện thay đổi khẩn cấp?**
> **Nếu chat/email lỗi, IC và service owner được liên hệ bằng cách nào?**
> **Khi hệ thống chính phục hồi, offline notes và các bản sao được đối soát ra sao?**

## 26. Kết luận thực hành

Khả năng phục hồi không chỉ là sao lưu dữ liệu và dịch vụ. Đội vận hành còn phải truy cập được hướng dẫn đáng tin cậy khi những công cụ thường dùng để tìm tài liệu, xác thực, liên lạc hoặc điều khiển hệ thống không sẵn sàng.

Hãy bắt đầu bằng dependency map và failure-domain analysis. Xác định bộ tài liệu tối thiểu cho ứng phó, phát hành thành emergency pack có version, owner, expiry và integrity verification. Phân phối qua mirror hoặc thiết bị ngoại tuyến được quản lý, thiết kế break-glass và OOB theo policy, đồng thời tách quyền đọc khỏi quyền thay đổi. Sau đó diễn tập việc tìm tài liệu, xác minh, liên hệ, ghi nhận offline và đồng bộ khi recovery.

Một bản sao ngoại tuyến chỉ tạo ra giá trị khi người trực tìm được, mở được, xác minh được và hiểu rõ giới hạn của nó. Bản sao phải đủ mới để dùng, đủ độc lập để sống sót qua failure domain và đủ an toàn để không trở thành nguồn rò rỉ hoặc hướng dẫn sai.

**Hãy kiểm thử khả năng truy cập runbook trước khi incident xảy ra; đừng để chính tài liệu khôi phục biến mất cùng hệ thống cần được khôi phục.**
# Giữ tài liệu dùng được khi hệ thống chính hoặc mạng nội bộ gặp lỗi

Một incident nghiêm trọng có thể đồng thời làm hỏng chính những công cụ mà đội ứng phó thường dùng. Wiki runbook nằm sau SSO không truy cập được; chat nội bộ không gửi tin; VPN hoặc DNS nội bộ gặp sự cố; hệ thống quản lý mật khẩu và ticket cũng chậm hoặc không hoạt động. Người trực vẫn cần biết số điện thoại escalation, cách mở cầu incident, điều kiện failover, lệnh kiểm tra an toàn, quy trình bảo vệ dữ liệu và cách xác nhận khôi phục.

Đây là một failure mode có tính vòng lặp: công cụ vận hành bị ảnh hưởng, trong khi tài liệu và kênh cần để khôi phục công cụ cũng phụ thuộc vào chúng. Một runbook chỉ tồn tại trong wiki nội bộ có thể trở nên vô dụng đúng lúc cần nhất. Một bản PDF tải về nhưng đã cũ, chứa secret hoặc nằm trên laptop không thể mở khi SSO ngừng hoạt động cũng chưa phải giải pháp đáng tin cậy.

**Khả năng truy cập tài liệu khi khẩn cấp** là năng lực tìm, xác thực và sử dụng đúng hướng dẫn vận hành trong điều kiện một phần hệ thống, identity provider, mạng hoặc công cụ cộng tác không sẵn sàng. Năng lực này cần được thiết kế như một phần của incident readiness: nội dung tối thiểu, bản sao độc lập, quyền truy cập dự phòng, kênh liên lạc thay thế, version/freshness, bảo mật và diễn tập.

Bài **“Giữ tài liệu dùng được khi hệ thống chính hoặc mạng nội bộ gặp lỗi”** thuộc chương **Runbook và playbook**, module **DEVOPS_INCIDENT_MANAGEMENT**. Bài hướng dẫn nhận diện dependency ẩn của tài liệu, thiết kế bộ runbook ngoại tuyến và out-of-band, phân phối bản sao có kiểm soát, bảo đảm tính toàn vẹn và độ mới, truy cập khẩn cấp khi SSO/mạng lỗi, truyền thông thay thế, quản trị thay đổi, phục hồi và kiểm thử định kỳ.

> **Nguyên tắc:** Runbook khẩn cấp phải được truy cập qua ít nhất một đường độc lập với failure domain mà nó hướng dẫn xử lý; bản sao phải có thể xác minh nguồn gốc, phiên bản và độ mới; quyền truy cập phải đủ để hành động nhưng vẫn được kiểm soát và audit.

Các kiến trúc, thời hạn, công cụ và vai trò trong bài là ví dụ. Hãy dùng chính sách security, identity, records retention, business continuity và quy trình break-glass đã được tổ chức phê duyệt. Không đưa secret, private key, token hay thông tin xác thực trực tiếp vào bản runbook ngoại tuyến.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao runbook có thể mất khả năng truy cập cùng hệ thống cần được khôi phục.
2. Lập dependency map cho wiki, identity, DNS, network, storage, chat và tooling.
3. Xác định bộ tài liệu tối thiểu cần có trong tình huống mất mạng hoặc control plane.
4. Chọn mô hình bản sao offline, out-of-band và immutable phù hợp failure domain.
5. Thiết kế quyền truy cập dự phòng và break-glass có audit, expiry và owner.
6. Bảo vệ bản sao khỏi sửa đổi trái phép, rò rỉ và sử dụng nhầm phiên bản.
7. Quản lý freshness, version, sync, expiry và thu hồi tài liệu cũ.
8. Thiết kế kênh liên lạc thay thế khi chat, email hoặc SSO không sẵn sàng.
9. Chuẩn bị bản hướng dẫn đủ dùng khi DNS, VPN, identity provider hoặc wiki lỗi.
10. Tổ chức diễn tập truy cập ngoại tuyến và đo thời gian tìm tài liệu.
11. Khôi phục đồng bộ và kiểm tra thay đổi sau khi hệ thống chính hoạt động lại.
12. Duy trì ownership, review cadence và evidence cho khả năng sẵn sàng.

## 2. Tại sao tài liệu có thể mất cùng failure domain?

### 2.1. Wiki phụ thuộc vào identity và network

Một trang wiki có thể phụ thuộc đồng thời vào:
- DNS nội bộ để tìm hostname.
- VPN hoặc zero-trust gateway để vào mạng.
- Identity Provider/SSO và MFA.
- API gateway hoặc reverse proxy.
- Database, object storage và search index.
- CDN/cache hoặc JavaScript bundle.
- Certificate, secrets và policy service.

Nếu một dependency trong chuỗi này lỗi, trang tài liệu có thể không mở được dù nội dung vẫn còn nguyên trong storage.

### 2.2. Công cụ vận hành có thể cùng chịu một sự cố

Ví dụ:
- Identity provider outage làm mất SSO vào wiki, chat và cloud console.
- DNS nội bộ lỗi khiến hostname wiki và monitoring không resolve.
- VPN concentrator quá tải làm responder ở xa không vào được mạng.
- Ransomware hoặc destructive admin action ảnh hưởng cả production và file share nội bộ.
- Cloud region outage làm hỏng đồng thời status page nội bộ và document storage.
- Mất điện tại văn phòng làm máy in, NAS và mạng LAN cùng mất.

### 2.3. Tài liệu không chỉ cần tồn tại; cần tìm và dùng được

Khả năng phục hồi tài liệu có nhiều lớp:
- **Availability:** có bản sao còn truy cập được.
- **Discoverability:** người trực biết tìm ở đâu.
- **Authenticity:** xác minh được nguồn và tính toàn vẹn.
- **Freshness:** biết phiên bản có còn phù hợp không.
- **Usability:** hướng dẫn đủ rõ và dùng được trong điều kiện hạn chế.
- **Authorization:** người dùng hợp lệ có quyền cần thiết.
- **Confidentiality:** nội dung nhạy cảm không bị mở rộng truy cập ngoài ý muốn.

Chỉ có file offline mà không có quy trình tìm, xác minh và quyền mở file thì chưa đạt.

## 3. Xác định failure domain và dependency

### 3.1. Lập dependency map

Với mỗi loại tài liệu, ghi:
- Nơi lưu bản chính.
- Cách người dùng xác thực.
- Network path cần thiết.
- DNS/hostname cần thiết.
- KMS/key hoặc certificate dependency.
- Công cụ đọc file và định dạng.
- Owner cập nhật.
- Cơ chế backup/replication.
- Cách truy cập khi dependency chính lỗi.

### 3.2. Ví dụ dependency matrix

| Thành phần | Runbook phụ thuộc | Failure mode | Đường thay thế cần xem xét |
|---|---|---|---|
| Wiki nội bộ | Tài liệu incident, service recovery | App/DB/search outage | Encrypted offline pack hoặc independent static mirror |
| SSO/IdP | Đăng nhập wiki, cloud và chat | IdP outage hoặc federation issue | Emergency identity path đã phê duyệt |
| DNS nội bộ | Tìm hostname, service endpoint | Resolver/zone outage | Danh sách endpoint đã xác minh và resolver dự phòng |
| VPN/zero trust | Truy cập mạng quản trị | Gateway outage | Out-of-band access path có kiểm soát |
| Chat/email | Bridge và escalation | Messaging outage | Voice bridge, phone tree hoặc alternate comms |
| Password/secrets vault | Lấy credential | Vault/IdP/KMS outage | Break-glass process, không nhúng secret vào tài liệu |
| Ticket/incident tool | Incident record và action log | SaaS/region outage | Form ghi nhận tối thiểu offline, sync sau |
| Object storage | File bản sao | Region/account outage | Independent account/region/media theo threat model |

### 3.3. Tìm single point of failure

Đặt câu hỏi:
- Bản sao có nằm cùng tenant, region, account hoặc admin domain với bản chính không?
- Người có quyền truy cập bản sao có bị khóa bởi cùng IdP không?
- Kênh liên lạc dự phòng có phụ thuộc cùng network carrier không?
- Mã hóa bản sao có cần KMS đang nằm trong failure domain không?
- File có cần ứng dụng chỉ cài trên máy công ty để đọc?
- Người trực có biết vị trí bản sao nếu wiki và chat cùng down?

### 3.4. Phân loại tình huống cần hỗ trợ

Không nên tạo một bộ tài liệu duy nhất cho mọi failure. Tách các tình huống:
- Mất wiki nhưng network và SSO còn hoạt động.
- Mất SSO nhưng network còn hoạt động.
- Mất DNS/VPN hoặc mạng nội bộ.
- Mất cloud region hoặc SaaS chính.
- Mất điện/văn phòng hoặc thiết bị công ty.
- Security incident khiến thiết bị hoặc account có thể bị compromise.
- Mất đồng thời hệ thống chính và một phần hệ thống backup.

Threat model quyết định mức độc lập cần có. Không phải mọi bản sao cần chống lại cùng một kịch bản.

## 4. Xác định bộ tài liệu tối thiểu cần truy cập

### 4.1. Thiết kế theo nhiệm vụ ứng phó

Trong điều kiện khẩn cấp, người trực thường cần:
- Nhận diện symptom và điều kiện declare.
- Gọi đúng người và mở kênh phối hợp.
- Kiểm tra trạng thái an toàn.
- Thực hiện containment hoặc failover đã được phê duyệt.
- Bảo vệ dữ liệu và ngăn thao tác gây side effect.
- Xác minh phục hồi.
- Cập nhật stakeholder.
- Handoff và ghi lại sự kiện.

Bộ offline nên ưu tiên hướng dẫn cần thiết để thực hiện các nhiệm vụ này.

### 4.2. Nội dung tối thiểu của emergency pack

1. Danh mục service trọng yếu, owner và mức criticality.
2. Tiêu chí severity, declaration và escalation.
3. Incident Command roles, roster và fallback authority.
4. Kênh liên lạc out-of-band đã được kiểm tra.
5. Service map và dependency trọng yếu.
6. Các runbook containment/recovery quan trọng nhất.
7. Điều kiện dừng, safety warning và thao tác bị cấm.
8. Quy trình data protection, reconciliation và backup restore.
9. Hướng dẫn truy cập khẩn cấp và quy trình break-glass.
10. Checklist xác nhận phục hồi và stand-down.
11. Hướng dẫn ghi nhận offline khi ticket/chat không dùng được.
12. Metadata về version, owner, last review, expiry và cách xác minh integrity.

### 4.3. Phân loại theo mức độ ưu tiên

| Nhóm | Nội dung | Cách phân phối tham khảo |
|---|---|---|
| **Tier 0 – Emergency** | Declare, contact, safety, containment, recovery | Offline pack sẵn có, truy cập nhanh, kiểm thử thường xuyên |
| **Tier 1 – Critical service** | Service-specific runbook, dependency, validation | Encrypted mirror/offline snapshot, cập nhật có kiểm soát |
| **Tier 2 – Supporting** | Chi tiết troubleshooting, architecture, known issues | Mirror/cache hoặc export định kỳ |
| **Tier 3 – Reference** | Design docs, historical notes, background | Bản chính và backup theo retention |

Tier chỉ là gợi ý. Tổ chức cần phân loại theo business impact, recovery time objective và rủi ro của từng service.

### 4.4. Đưa cảnh báo an toàn lên đầu

Mỗi emergency procedure cần nêu ngay:
- Phạm vi và điều kiện áp dụng.
- Điều kiện tiên quyết.
- Tác động không thể đảo ngược.
- Những thao tác tuyệt đối không làm khi chưa xác minh.
- Quyền phê duyệt cần thiết.
- Cách dừng và quay lại trạng thái an toàn.

Không buộc responder đọc hết phần giải thích dài trước khi thấy cảnh báo có thể ngăn data loss hoặc security exposure.

## 5. Thiết kế cấu trúc emergency pack

### 5.1. Bố cục dễ tìm khi áp lực cao

~~~text
EMERGENCY-OPS-PACK/
  START-HERE.md
  VERSION.txt
  VERIFY-INTEGRITY.md
  CONTACTS/
    incident-command.md
    service-owners.md
    security-and-data.md
    vendor-escalation.md
  POLICIES/
    severity-and-declaration.md
    break-glass-access.md
    communications.md
  SERVICES/
    service-catalog.md
    dependency-map.md
    critical-service-a/
      quick-response.md
      containment.md
      recovery.md
      validation.md
  PLATFORM/
    identity-outage.md
    dns-outage.md
    network-outage.md
    cloud-region-outage.md
  RECORDING/
    offline-incident-log.md
    decision-log-template.md
    handoff-template.md
~~~

Đây là cấu trúc minh họa. Dùng định dạng đơn giản, phổ biến và có thể mở bằng công cụ sẵn có trên thiết bị được phê duyệt. Tránh phụ thuộc vào plugin, font, script hoặc dịch vụ render từ xa.

### 5.2. START-HERE phải trả lời trong vài giây

- Đây là bộ tài liệu nào?
- Ai là audience?
- Phiên bản và ngày tạo?
- Cách xác minh chữ ký/hash?
- Tài liệu nào dành cho tình huống hiện tại?
- Liên hệ Incident Commander bằng kênh nào?
- Nếu pack cũ hoặc không xác minh được thì làm gì?
- Nơi báo cáo sau khi hệ thống chính phục hồi?

### 5.3. Tìm kiếm bằng nhiều cách

- Mục lục theo service và symptom.
- Tên file có service ID và task.
- Bản PDF/HTML/text đơn giản theo nhu cầu.
- Index có từ khóa phổ biến: IdP down, DNS, VPN, wiki unavailable.
- QR hoặc short reference có thể dùng khi offline nếu đã in/đặt tại nơi phù hợp.

Không dựa vào một URL nội bộ duy nhất để tìm đường dẫn dự phòng.

### 5.4. Tài liệu ngắn cho thao tác đầu tiên

Với service trọng yếu, tạo quick response card 1–2 trang:
- Trigger và scope.
- First safe checks.
- Ai cần gọi.
- Điều không được làm.
- Containment options đã được phê duyệt.
- Verification và stop condition.
- Link/reference tới runbook đầy đủ trong cùng emergency pack.

Quick card không thay thế runbook đầy đủ; nó giúp người trực bắt đầu đúng khi thời gian và kết nối hạn chế.

