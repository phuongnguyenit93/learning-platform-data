# Bảo vệ bằng chứng, nhật ký và quyền truy cập hồ sơ

> **Chương:** Sự cố bảo mật  
> **Module:** `DEVOPS_INCIDENT_MANAGEMENT`  
> **Trọng tâm:** Khi quản lý sự cố dịch vụ có yếu tố bảo mật, tổ chức không chỉ cần phát hiện và giảm thiểu nhanh mà còn phải **giữ được chứng cứ đáng tin**, **bảo vệ nhật ký khỏi sửa đổi/mất mát** và **kiểm soát ai được đọc, xuất, chỉnh sửa hồ sơ điều tra**. Bài học nối thực hành Security Incident Response, SRE, Incident Command, bảo toàn dữ liệu, truyền thông, xác minh khôi phục và postmortem không đổ lỗi.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **log gốc**, **bằng chứng (evidence)**, **bản sao làm việc**, **nhật ký sự cố (incident timeline)**, **hồ sơ điều tra (case file)** và **báo cáo postmortem**; xác định mục đích và mức phân quyền của từng loại.
2. Nhận biết rủi ro mất chứng cứ khi **restart, redeploy, revoke credential, xóa tài nguyên, rotate log, flush queue, khôi phục backup, rollback** hoặc khi hệ logging bị ảnh hưởng cùng sự cố.
3. Ghi **nguồn gốc, mốc thời gian, phương pháp thu, tính toàn vẹn, nơi lưu, phạm vi, hạn chế và lịch sử truy cập/chuyển giao** theo nguyên tắc *chain of custody*.
4. Thiết kế pipeline audit có **presence, freshness, completeness, phân vùng quyền, retention, integrity protection** và phương án hoạt động khi nguồn chính hỏng hoặc bị nghi bị can thiệp.
5. Áp dụng **least privilege, need-to-know, phân tách nhiệm vụ, MFA, dual control/break-glass** khi truy cập hồ sơ có dữ liệu nhạy cảm.
6. Phân biệt **bản gốc được bảo vệ** với **bản redacted, bản trích, ảnh chụp dashboard hoặc tóm tắt cho lãnh đạo**; hiểu giới hạn của hash, snapshot và screenshot.
7. Kết hợp Security Incident Lead, Forensics/Evidence Lead, SRE/Ops, Incident Commander, Data Owner, Privacy/Legal, Communications và đối tác khi cần bảo toàn hoặc chia sẻ bằng chứng.
8. Chọn thứ tự containment và thu thập chứng cứ **dựa trên rủi ro hiện tại**, không trì hoãn việc ngăn thiệt hại nghiêm trọng chỉ để hoàn tất thu thập, cũng không tự xóa hiện trường không có căn cứ.
9. Kiểm chứng phục hồi cả **dịch vụ, dữ liệu, nguồn audit, điều kiện truy cập hồ sơ và các hậu quả tồn**.
10. Thực hành tình huống logging bị gián đoạn trong lúc nghi credential bị lạm dụng, viết phiếu bảo toàn, ma trận truy cập và runbook diễn tập.

## 2. Vì sao bằng chứng cũng là một tài sản phải bảo vệ?

Một dịch vụ thanh toán vẫn trả `HTTP 200` và p95 latency bình thường. Cloud audit lại ghi nhận một principal vừa được cấp quyền đọc dữ liệu ngoài quy trình. Vài phút sau, số log từ account đó giảm đột ngột; đội SRE định restart collector để “cho dashboard xanh”, còn Security IR cần biết log ngừng do outage hay do hành vi can thiệp.

Nếu không có bảo vệ chứng cứ, tổ chức có thể rơi vào ba thất bại:

- **Không thể dựng lại sự kiện:** bản ghi bị ghi đè, hết retention hoặc chỉ còn ảnh màn hình thiếu timezone, filter và nguồn.
- **Không thể tin dữ liệu còn lại:** principal bị nghi có quyền sửa/xóa log và không có bản audit độc lập hoặc kiểm tra integrity.
- **Lộ thêm dữ liệu trong lúc ứng phó:** kỹ sư paste token, customer ID, dump database hay thông tin điều tra vào phòng chat incident có người không cần biết.

Trong DevOps, log thường được tối ưu cho **troubleshooting và quan sát hiệu năng**. Trong security incident, một số log trở thành **chứng cứ của hành động, danh tính, quyền truy cập hoặc tác động dữ liệu**. Vì vậy, cần kiểm soát thêm **provenance, integrity, retention, quyền xem và lịch sử thao tác**.

**Lưu ý:** không phải mọi log đều có giá trị pháp lý, và một hash không biến mọi file thành chứng cứ được chấp nhận tại tòa. Quy tắc pháp lý, xử lý dữ liệu và thẩm quyền thu thập phụ thuộc tổ chức, hợp đồng, quốc gia và loại vụ việc; Security/Forensics/Privacy/Legal phải xác định yêu cầu áp dụng.

## 3. Sáu loại đối tượng cần phân biệt

| Đối tượng | Nó là gì? | Có thể làm gì? | Không được suy ra |
| --- | --- | --- | --- |
| **Raw source event** | Bản ghi gốc từ IdP, cloud, app, database, endpoint, partner | Kiểm tra dấu thời gian, hành động và kết quả từ nguồn | Bản ghi riêng lẻ đã mô tả toàn bộ incident |
| **Preserved evidence** | Dữ liệu đã được thu/giữ theo phương pháp, quyền và metadata xác định | Đối chiếu, kiểm tra integrity, tái dựng | Bản gốc chắc chắn đúng hoặc phạm vi đã đầy đủ |
| **Working copy** | Bản sao dùng để phân tích, có thể chuẩn hóa hoặc tìm kiếm | Query, lọc, tạm chú thích | Được phép ghi đè bản gốc |
| **Incident timeline** | Chuỗi quan sát, quyết định, hành động và mốc ảnh hưởng | Điều phối và truyền ca, kết nối evidence references | Mọi mục đều là kết luận cuối cùng |
| **Security case file** | Hồ sơ kiểm soát gồm evidence, kết luận, giả thuyết, phạm vi và phê duyệt | Phục vụ Security IR, điều tra, audit và trách nhiệm liên quan | Mọi thành viên incident bridge phải đọc toàn bộ |
| **Postmortem/status report** | Tóm tắt mục tiêu, tác động, bài học hoặc nội dung công bố | Học tập, cải tiến runbook, truyền thông theo phân quyền | Thay thế tài liệu điều tra gốc, đặc biệt phần dữ liệu nhạy cảm |

Một screenshot từ dashboard có thể chứng minh **người trực đã nhìn thấy giao diện ở thời điểm nào** nếu có metadata phù hợp, nhưng không đương nhiên chứng minh **toàn bộ dữ liệu nguồn chính xác hoặc vẫn còn**. Truy ngược đến query, time range, version và log/event gốc thường cần thiết.

### 3.1. Một sự kiện, nhiều lớp mô tả

Ví dụ có audit event “role policy updated”:

- **Observation:** log nguồn ghi action sửa role lúc 09:04 UTC, actor và resource cụ thể.
- **Evidence:** bản ghi audit được giữ trong kho hạn chế quyền, kèm reference và cách thu.
- **Hypothesis:** role có thể đã bị sử dụng trái phép.
- **Decision:** Security yêu cầu kiểm tra access graph và containment theo rủi ro.
- **Reconstructed finding:** sau điều tra, xác minh role được sửa ngoài change approval; phạm vi quyền và usage có bằng chứng riêng.
- **Postmortem:** hệ change approval thiếu ràng buộc và audit route có điểm mù; giao action items.

Giữ riêng từng lớp giúp tránh biến giả thuyết đầu tiên thành “sự thật lịch sử”.

## 4. Mô hình đe dọa đối với nhật ký và hồ sơ

Hệ thống lưu chứng cứ có thể bị tác động từ **hành vi ngoài phép** hoặc **lỗi vận hành thông thường**.

| Rủi ro | Ví dụ | Biện pháp kiểm soát |
| --- | --- | --- |
| Xóa/sửa log tại nguồn | Một principal có quyền dừng audit hoặc sửa file log | Quyền tách biệt, gửi log sớm tới kho hạn chế sửa, audit control plane |
| Ghi đè theo retention | Log quay vòng trước khi điều tra | Retention đủ theo phân loại, preservation hold đúng policy |
| Mất telemetry đường truyền | Collector ngừng, queue đầy, ingest bị drop | Buffer/health monitoring, expected-source inventory, alert ngoài failure domain |
| Thay đổi timestamp | Nguồn lệch đồng hồ, ingest trễ hoặc clock bị can thiệp | Giữ event time và receiver time riêng, provenance và sai số |
| Poisoning dữ liệu | Một hệ ghi thông điệp giả làm audit event | Xác thực nguồn, schema validation, signed/tamper-evident pipeline khi phù hợp |
| Đọc hồ sơ trái phép | Người không thuộc investigation đọc dữ liệu khách hàng | Need-to-know, RBAC/ABAC, MFA và review quyền |
| Sao chép ngoài kiểm soát | Dump/file được gửi qua chat, email, thiết bị cá nhân | DLP và chính sách xuất, link có phân quyền, audit download |
| Người xử lý vô tình thay đổi bản gốc | Mở file trong editor, chạy xử lý trực tiếp lên evidence | Bản gốc được giữ read-only/immutable, phân tích trên working copy |
| Lộ secrets qua logs | Header Authorization, password hoặc private key bị log | Data minimization, redaction tại nguồn, kiểm tra logging code |
| Cấp quyền khẩn không thu hồi | Break-glass còn tồn sau incident | Thời hạn, auto-review, audit và hậu kiểm bắt buộc |
| Sao lưu/hệ lưu trữ cùng failure domain | Credential nghi lộ có thể xóa cả raw log và bản backup | Tách quyền/account, immutable/retention controls, recovery drills |
| Chia sẻ cho đối tác không đúng phạm vi | Gửi file chứa nhiều tenant cùng điều tra | Data owner/privacy review, bản trích/redacted, nhật ký chuyển giao |

**Không nên gắn mọi sự cố mất log thành bằng chứng tấn công.** Collector có thể hỏng vì capacity hoặc cấu hình. Nhưng một khoảng mù ở nguồn nhạy cảm vẫn là **rủi ro cần được điều tra và có chủ sở hữu**.

## 5. Lập danh mục nguồn bằng chứng trước sự cố

Bảo vệ chứng cứ tốt bắt đầu **trước khi** incident xảy ra. On-call không nên tìm xem “log IAM nằm ở đâu?” trong phút thứ mười của sự cố.

### 5.1. Danh mục nguồn tối thiểu

| Nguồn | Loại dấu vết | Chủ sở hữu | Câu hỏi về bảo toàn |
| --- | --- | --- | --- |
| **Identity provider / SSO** | Đăng nhập, MFA, session, token, group/role | IAM/Security | Retention, event delay, quyền export, session semantics |
| **Cloud control plane** | Tạo/sửa role, policy, credential, logging configuration | Cloud/Platform/Security | Có kho audit tách biệt và ghi lại thay đổi tắt logging? |
| **Kubernetes API/audit** | Tạo workload, RBAC, secret access, exec, admission | Platform/Security | Control plane log có được đưa khỏi cluster đúng thời hạn? |
| **Runtime/EDR/host** | Process, connection, agent status, malware alert | Security/Endpoint | Volatile state nào dễ mất trước khi reboot? |
| **Application authorization** | Actor, resource class, allow/deny, outcome | Service Owner/Security | Có ghi quyền và kết quả thực tế mà không chứa secret? |
| **Database / data access** | SQL audit, role changes, export, domain mutations | DBA/Data Owner | Có thể đối soát với nguồn có thẩm quyền không? |
| **CI/CD / artifact repository** | Runner, commit, build, digest, approval, release | DevOps/Release | Có provenance của artifact đang chạy và lịch sử workflow? |
| **Network/DNS/proxy** | Flow metadata, egress, DNS, TLS routing | Network/Security | Log có đủ source/destination và đồng hồ? |
| **Messaging/queue** | Event IDs, delivery, offsets, DLQ, replay | SRE/Domain Owner | Dữ liệu nào mất khi flush hoặc đổi retention? |
| **Business outcomes** | Checkout complete, charge, refund, ledger, đối soát | Domain/Data Owner | Có timestamp, idempotency và trạng thái cuối đáng tin? |
| **Helpdesk / partner** | Phản ánh người dùng, cảnh báo vendor, ticket email | Support/Partner Liaison | Cách bảo toàn bản gốc, header/timezone và quyền truy cập |
| **Incident tool** | Page, ACK, declare, decision, change, update | IC/Scribe | Audit edits, owner, timeline và retention |

Một nguồn không có owner hoặc chỉ có credential đọc chung không rõ ai chịu trách nhiệm là **khoảng thiếu vận hành** cần được đưa vào kế hoạch cải tiến.

### 5.2. Ưu tiên theo nguy cơ mất mát và giá trị điều tra

Khi phải thu thập trong thời gian ngắn, Security/Forensics xác định thứ tự phù hợp. Có thể ưu tiên **chứng cứ dễ mất** nếu không trì hoãn containment nguy hiểm; đồng thời giữ log từ hệ độc lập để chống mất nguồn.

Không có một thứ tự “memory → disk → network” đúng cho mọi hệ. Ví dụ workload serverless có mô hình volatile khác VM truyền thống; cloud audit có thể đã được lưu bền vững, trong khi một message queue có retention ngắn. **Phương pháp forensic phải gắn với kiến trúc và thẩm quyền thực tế.**

## 6. Bằng chứng dễ mất và bằng chứng bền hơn

| Loại | Có thể thay đổi hoặc biến mất khi nào? | Cách suy nghĩ trong triage |
| --- | --- | --- |
| Bộ nhớ/process/connection hiện tại | Restart, terminate, thay node | Chỉ chuyên trách thu theo playbook; đánh giá nguy cơ chờ |
| Container filesystem tạm | Pod recreate, image update, garbage collection | Phân biệt ephemeral với persistent volume |
| Network flow state | Kết nối kết thúc, NAT/flow buffer bị ghi đè | Kiểm tra log nguồn và độ dài buffer |
| Token/session context | Revoke, expire, session rotation | Giữ metadata/audit, không lưu token thô vào hồ sơ rộng |
| Log file local | Rotation, eviction, disk pressure | Forwarding, retention, quyền bảo vệ |
| Queue/DLQ và event streaming | Acknowledgment, compaction, TTL, flush | Event IDs/cutoff, đối soát trước replay/delete |
| Cloud IAM audit | Retention/permissions/config thay đổi | Kho audit tách biệt và kiểm soát integrity |
| Object storage/access log | Lifecycle và delete policy | Retention/hold đúng phân loại |
| Snapshot/backup | Có thể chứa dữ liệu từ mốc khác hoặc trạng thái không nhất quán | Provenance, cutoff và trust/integrity |
| Ticket/chat incident | Người dùng chỉnh/sửa/xóa, quyền thay đổi | Export/version history theo policy, không chia sẻ quá rộng |

### 6.1. Vì sao restart nhanh không phải luôn tốt?

Restart có thể là giải pháp đúng để phục hồi availability, nhưng cũng có thể xóa volatile evidence hoặc làm mất trạng thái giao dịch. SRE và Security Incident Lead cần cân nhắc:

1. Có nguy cơ đang diễn ra gây hại lớn không?
2. Nếu trì hoãn restart, người dùng hoặc dữ liệu chịu hậu quả gì?
3. Chứng cứ dễ mất nào đủ quan trọng để ưu tiên bảo toàn?
4. Có phương án containment khác ít biến đổi hiện trường hơn không?
5. Ai được phê duyệt thay đổi, ai thu chứng cứ và ai đối soát dữ liệu?
6. Nếu phải hành động ngay, phần chứng cứ không giữ được cần ghi là **hạn chế điều tra**, không tự suy luận lấp chỗ trống.

Đừng ép mọi kỹ sư tự thu memory dump; đó có thể là hoạt động nhạy cảm, phá hiệu năng hoặc làm lộ dữ liệu. Hãy dùng đội và công cụ được ủy quyền.

## 7. Chain of custody: chuỗi quản lý chứng cứ

*Chain of custody* là khả năng truy vết **chứng cứ được tạo/thu từ đâu, ai giữ, ai truy cập, ai sao chép hoặc chuyển giao, vào thời điểm nào, theo cách nào**. Nó phục vụ tính tin cậy và trách nhiệm; yêu cầu cụ thể tùy chính sách và bối cảnh.

### 7.1. Manifest tối thiểu

| Nhóm trường | Nội dung cần có |
| --- | --- |
| **Định danh** | Evidence ID duy nhất, incident ID, phân loại nội dung |
| **Nguồn** | System/account/region, resource reference, thời gian dữ liệu bao phủ |
| **Thu thập** | Vai trò/công cụ được ủy quyền, phương pháp, thời điểm và timezone |
| **Bản gốc** | Nơi giữ, chế độ read-only/immutability nếu có, retention |
| **Integrity** | Hash/checksum hoặc kiểm soát phát hiện sửa đổi, phương pháp và mốc tạo |
| **Bản làm việc** | Reference tới copy, cách trích/redact, bản gốc liên kết |
| **Truy cập** | Ai xem/export/chỉnh metadata, lý do, ticket và thời gian |
| **Chuyển giao** | Bên nhận, phương thức an toàn, loại dữ liệu, điều kiện chia sẻ |
| **Giới hạn** | Clock skew, missing segments, sampling, source compromise suspicion |
| **Status** | Preserved / in review / restricted / released / retention hold / disposition |

### 7.2. Mẫu manifest JSON

```json
{
  "evidence_id": "EVD-2026-042",
  "incident_id": "SEC-2026-018",
  "classification": "restricted",
  "type": "cloud_iam_audit_export",
  "source": {
    "account_ref": "prod-account-redacted",
    "region": "region-a",
    "event_window_start_utc": "2026-12-01T01:00:00Z",
    "event_window_end_utc": "2026-12-01T02:00:00Z"
  },
  "collection": {
    "collected_at_utc": "2026-12-01T02:13:04Z",
    "collected_by_role": "security-evidence-lead",
    "method_ref": "approved-collection-playbook",
    "source_record_ref": "restricted-audit://export-204"
  },
  "integrity": {
    "algorithm": "SHA-256",
    "digest": "<computed-digest-placeholder>",
    "checked_at_utc": "2026-12-01T02:13:10Z"
  },
  "storage": {
    "original_ref": "restricted-evidence://SEC-2026-018/EVD-042",
    "working_copy_ref": "restricted-analysis://SEC-2026-018/WC-042",
    "access_policy_ref": "SEC-CASE-RESTRICTED"
  },
  "limitations": [
    "Nguồn chỉ bao phủ một account và khoảng thời gian nêu trên",
    "Chưa đối chiếu identity-provider logs"
  ]
}
```

Đây là **schema minh họa**, không phải chuẩn pháp lý, sản phẩm cụ thể hay quyền cho phép tạo bản xuất trên production. Metadata không được chứa token, password, dữ liệu khách hàng hoặc mô tả làm lộ điều tra nếu người xem không đủ quyền.

### 7.3. Lịch sử truy cập/chuyển giao

```text
02:13:04Z  COLLECT     Forensics role  -> original evidence store
02:13:10Z  VERIFY      Evidence store   -> integrity record created
02:18:30Z  COPY        Authorized analyst -> restricted working copy
02:22:05Z  VIEW        Security Lead   -> case reference
03:04:19Z  DERIVE      Analyst         -> redacted summary for IC
03:15:00Z  APPROVE     Case owner      -> summary shared with Ops
04:10:11Z  EXPORT      Authorized legal role -> approved recipient
```

Sự kiện này phải được ghi bởi hệ access/audit đáng tin hoặc quy trình chính thức, không dựa vào một bảng tự khai không kiểm soát. Nếu phải dùng thủ công, ghi rõ người ghi, giờ, người xác minh và giới hạn.

## 8. Tính toàn vẹn bằng hash: hữu ích nhưng không toàn năng

Hash mật mã như SHA-256 tạo giá trị đại diện cho **byte của một file**. Nếu byte thay đổi, digest hầu như chắc chắn thay đổi. Do đó hash hữu ích khi kiểm tra bản đã thu có bị sửa trên đường lưu/chuyển.

### 8.1. Một phép kiểm tra mẫu

```text
Tại thời điểm thu:
  evidence_bytes -> SHA-256 -> digest_A
  manifest ghi digest_A, nguồn, người thu, thời điểm, vị trí lưu.

Tại thời điểm điều tra:
  đọc evidence_bytes từ kho được duyệt
  evidence_bytes -> SHA-256 -> digest_B

  Nếu digest_B != digest_A:
      phải điều tra nguyên nhân sai khác trước khi sử dụng.
  Nếu digest_B == digest_A:
      bản file khớp với bản đã băm; KHÔNG tự chứng minh nguồn
      ban đầu trung thực hoặc dữ liệu đủ bao phủ.
```

Đây là sơ đồ logic; việc tính hash/thu chứng cứ thực tế cần dùng công cụ được duyệt và bảo toàn audit. Không dùng hash của **mật khẩu hoặc PII ít entropy** làm cách “ẩn danh” để phát tán dữ liệu; vẫn có nguy cơ suy ngược/đối chiếu.

### 8.2. Bốn giới hạn của hash

1. **Nguồn đã bị sửa trước khi thu:** file độc hại được băm vẫn cho digest hợp lệ.
2. **Cùng kẻ kiểm soát file và manifest:** họ có thể sửa cả hai nếu không có phân tách quyền hoặc ký/neo hash.
3. **Thiếu dữ liệu:** một export chứa 9/12 nguồn có hash chính xác nhưng vẫn thiếu 3 nguồn.
4. **Không biết thời điểm sự kiện thật:** hash không sửa được clock skew, sampling hay log đến muộn.

Trong hệ cần mức bảo đảm cao, có thể cân nhắc **chữ ký số, immutable storage, tamper-evident logs, external timestamp/anchor hoặc hệ audit độc lập**, nhưng phải hiểu trust boundary, quản lý khóa và giới hạn từng kỹ thuật. Chỉ đưa cơ chế vào runbook nếu đã triển khai và kiểm thử.

## 9. Immutability, WORM, retention và backup không đồng nghĩa nhau

| Cơ chế | Nó giúp gì? | Không tự giải quyết |
| --- | --- | --- |
| **Read-only permissions** | Ngăn người dùng thông thường sửa bản gốc | Admin/đường khác có thể vẫn có quyền |
| **Object versioning** | Giữ một số phiên bản thay vì ghi đè trực tiếp | Policy xóa version, retention, quyền admin |
| **Immutable/WORM retention** | Hạn chế ghi/xóa trong khoảng được cấu hình | Nguồn đầu vào đã bị sửa, dữ liệu thiếu, quyền cấu hình quá rộng |
| **Backup** | Cho phép khôi phục file/trạng thái | Backup cũng có thể bị xóa, sai mốc hoặc bị nhiễm |
| **Encryption at rest** | Giảm rủi ro đọc dữ liệu lưu trữ khi khóa được bảo vệ | Người có quyền giải mã có thể đọc/chỉnh thông qua ứng dụng |
| **Hash/checksum** | Phát hiện biến đổi byte so với digest đã ghi | Provenance trước khi băm và tính đầy đủ |
| **Audit access log** | Biết ai đã đọc/sửa/xuất file | Bảo vệ nội dung nếu audit cũng bị xóa |
| **Separate account/trust domain** | Giảm quyền dùng chung và khả năng xóa đồng thời | Failure mode khác như cùng identity issuer/DNS/KMS |
| **Legal/preservation hold** | Giữ dữ liệu theo quyết định có thẩm quyền | Không thay thế phân loại dữ liệu và phê duyệt truy cập |

Một cấu hình được gọi là “immutable” cần được thử xem **ai có thể đổi retention, hủy khóa, delete version hoặc sửa nguồn**. Không dùng một nhãn marketing làm bằng chứng hệ được bảo vệ.

### 9.1. Chống sửa và chống mất là hai việc

- **Integrity/tamper evidence:** bản ghi có bị thay đổi không?
- **Availability/durability:** bản ghi còn có thể lấy lại không?
- **Completeness:** có đủ những sự kiện đáng lẽ phải thu?
- **Confidentiality:** chỉ đúng người được xem?

Một kho có mã hóa và bản sao dự phòng vẫn có thể thiếu một vùng audit. Một kho chỉ-ghi có thể giữ dữ liệu không đầy đủ. Cần kiểm tra cả bốn thuộc tính.

## 10. Kiến trúc nhật ký phòng thủ: bảo vệ từ nguồn đến người đọc

```mermaid
flowchart TD
    A[IdP / IAM / Cloud / App / DB / K8s / EDR] --> B[Collectors có source identity và clock]
    B --> C[Queue/transport: retry, lag, drop metrics]
    C --> D[Ingest: schema, access controls, dedup]
    D --> E[Operational search / SIEM theo role]
    D --> F[Protected evidence archive / retention]
    F --> G[Restricted case workspace]
    G --> H[Redacted derivative / status summary]
    E --> I[Detection rules]
    I --> J[Pager / Security on-call]
    K[Expected source inventory + watchdog] --> C
    K --> D
    K --> I
    L[Independent audit of access/exports] --> F
    L --> G
```

Sơ đồ khái niệm, không mặc định mọi hệ SIEM hỗ trợ WORM, ký log hoặc truy vết export giống nhau. Cần xác nhận khả năng của hệ thống được dùng và cơ chế bảo vệ **các control plane cũng như credential cấp quyền**.

### 10.1. Tách ba nhóm quyền

1. **Nguồn ghi:** có thể phát sự kiện nhưng không xóa archive.
2. **Người tìm kiếm/điều tra:** có thể query theo scope, không được xóa raw store.
3. **Quản trị retention/quyền và khóa:** quyền đặc biệt được kiểm soát, audit độc lập và phê duyệt phù hợp.

Nếu một principal có thể vừa **sửa audit source, vừa xóa kho archive, vừa tắt cảnh báo và xóa audit truy cập**, mô hình cần cải tiến. Phân tách trách nhiệm có thể dùng tài khoản, role, tổ chức hoặc failure domain khác nhau tùy hạ tầng.

### 10.2. Tránh đẩy mọi thứ vào cùng một nơi

Kho metrics cần aggregation và cardinality ổn định; case evidence thường đòi hỏi truy vết nguồn và bảo vệ byte gốc. Không nên đưa payload khách hàng, credential hoặc request ID động vào metric label. Không dùng logs debug công khai làm archive điều tra. Dùng **tham chiếu có phân quyền** giữa các hệ.

## 11. Độ tin cậy của timestamp: event time, ingest time, detection time

Một mốc thời gian chỉ có ý nghĩa khi biết **ai đo và đồng hồ nào được dùng**.

| Trường | Định nghĩa | Ví dụ |
| --- | --- | --- |
| `occurred_at` | Sự kiện diễn ra theo đồng hồ nguồn | IAM action lúc `2026-12-01T02:04:00Z` |
| `observed_at` | Probe/agent ghi nhận triệu chứng | EDR thấy event 02:04:03Z |
| `emitted_at` | Nguồn phát thông điệp | Agent gửi log 02:04:10Z |
| `received_at` | Receiver/ingest nhận | Queue nhận 02:06:20Z |
| `detected_at` | Tuyến ứng phó có tín hiệu có thể hành động theo policy | Security triage 02:07:00Z |
| `collected_at` | Bằng chứng được thu/giữ | Evidence export 02:13:04Z |
| `integrity_verified_at` | Lần kiểm tra digest/cơ chế integrity | 02:13:10Z |
| `accessed_at` | Hồ sơ được mở/xuất bởi người có quyền | 02:18:30Z |
| `reconstructed_at` | Kết luận/mốc được bổ sung sau điều tra | 04:10:00Z |

### 11.1. UTC và độ không chắc chắn

Lưu timestamp có ngày, offset/UTC và nguồn; ví dụ `2026-12-01T09:07:00+07:00` tương đương `2026-12-01T02:07:00Z`. Không lưu chỉ “09:07” hoặc tự suy timezone của email/partner.

- Client clock sai → giữ thời gian client và thời gian server nhận.
- Queue backlog → không backdate thời điểm phát hiện về timestamp event.
- Cloud/host clock lệch → lưu sai số và kiểm chứng nguồn đồng bộ.
- Report của người dùng → ghi “khoảng”, không giả chính xác tới giây.
- Log bị nghi can thiệp → dùng nguồn đồng hồ và audit độc lập khi có thể.

### 11.2. Timeline bổ sung, không xóa lịch sử

```text
02:07Z DETECTED:
  SIEM có alert IAM role modified; chưa xác minh trái phép.

02:13Z EVIDENCE_COLLECTED:
  Giữ cloud audit export cho region-a, time range 01:30–02:10.
  Region-b data đang thiếu, đánh dấu UNKNOWN.

02:20Z DECISION:
  Security lead yêu cầu containment với phạm vi principal X.
  Ops xác nhận tác động tới một batch.

03:00Z SECURITY_CHECK:
  Quyền bị nghi đã được kiểm soát; audit ở region-a mới đủ.
  Region-b vẫn đang đối chiếu qua nguồn độc lập.

04:10Z RECONSTRUCTED:
  Đối soát audit đối tác cho thấy activity có thể từ 02:02Z.
  Bổ sung mốc ước lượng; không sửa detected_at=02:07Z.
```

Nếu một entry đã ghi sai, tạo **correction** có reference đến entry gốc, lý do, người sửa và mốc, hoặc dùng hệ có version history đầy đủ; tránh sửa trực tiếp không audit.

## 12. Schema sự kiện audit không làm lộ dữ liệu nhạy cảm

### 12.1. Ví dụ một sự kiện phân quyền

```json
{
  "event_id": "AUD-001824",
  "occurred_at": "2026-12-01T02:04:00Z",
  "received_at": "2026-12-01T02:04:12Z",
  "event_type": "authorization_decision",
  "environment": "production",
  "service": "orders-api",
  "principal_ref": "restricted-principal-742",
  "resource_class": "order",
  "tenant_match": false,
  "action": "read_order_detail",
  "decision": "deny",
  "enforced_outcome": "blocked",
  "policy_version": "p17",
  "source_ref": "app-audit-source-3",
  "trace_ref": "restricted-trace-identifier"
}
```

Những định danh là giả định. Log có ý nghĩa tốt khi:

- Có thể phân biệt **attempt** với **action thành công**, **policy decision** với **enforcement outcome**.
- Có reference dẫn tới kết quả nghiệp vụ khi cần.
- Phân nhóm environment/service/region/tenant class mà không phát tán PII.
- Có source ID và timestamp đủ kiểm tra.
- Không ghi raw password, cookie, bearer token, private key hoặc payload dữ liệu khách hàng.

### 12.2. Data minimization và redaction tại nguồn

Một trường log kiểu `request_headers` có thể chứa `Authorization`, `Cookie`, mã session hoặc dữ liệu cá nhân. Không đưa toàn bộ headers vào logs chỉ để “giữ thêm bằng chứng”. Nên xây allowlist trường an toàn, che bí mật theo quy tắc và cung cấp công cụ tra cứu có phân quyền khi điều tra chính đáng.

**Không phải hash mọi trường nhạy cảm là ẩn danh.** Trường ít entropy (số điện thoại, email) có thể đoán/đối chiếu; hãy xét tokenization, reference IDs, HMAC có quản lý khóa hoặc masking tùy chính sách dữ liệu. Cũng cần xét log message do đối tượng ngoài kiểm soát gửi vào có thể cố tình chèn nội dung để gây nhầm lẫn; UI và export phải coi nội dung event là **dữ liệu không tin cậy**, không phải lệnh phải thực hiện.

## 13. Bảo toàn đầy đủ: presence, freshness, completeness

Không có sự kiện xấu không đồng nghĩa không có hành vi xấu nếu **nguồn cần giám sát đã im lặng**.

| Thuộc tính | Câu hỏi | Cách kiểm tra |
| --- | --- | --- |
| **Presence** | Nguồn kỳ vọng có còn xuất hiện? | Inventory và heartbeat/source count |
| **Freshness** | Event mới tới sau bao lâu? | Last event time, ingest lag, queue age |
| **Completeness** | Có đủ vùng/account/tenant/event class và không bị drop? | Expected partitions, drop counters, reconciliation |
| **Integrity** | Event đã thu có bị sửa không? | Digest/signature/tamper controls theo kiến trúc |
| **Routing** | Alert có thực sự tới Security/on-call? | End-to-end notification canary, receiver audit |
| **Access audit** | Ai đọc hoặc xuất evidence? | Independent case audit trail |

### 13.1. PromQL: nguồn heartbeat đã ngừng

Giả sử mỗi nguồn audit gửi timestamp heartbeat theo metric `security_audit_heartbeat_timestamp_seconds`:

```promql
time() -
security_audit_heartbeat_timestamp_seconds{
  environment="production",
  source="cloud-audit"
} > 300
```

Nếu series biến mất hoàn toàn, phép so sánh có thể không tạo kết quả. Bổ sung kiểm tra absence:

```promql
absent_over_time(
  security_audit_heartbeat_timestamp_seconds{
    environment="production",
    source="cloud-audit"
  }[10m]
)
```

**Giới hạn quan trọng:** nếu selector có nhiều region, `absent_over_time` chỉ báo khi **toàn nhóm không có mẫu**; mất một region trong số nhiều region có thể không được phát hiện. Phải có expected-source inventory và kiểm tra từng partition, freshness theo label phù hợp. Ngưỡng 300 giây/10 phút chỉ minh họa, không phải tiêu chuẩn bắt buộc.

### 13.2. So sánh nguồn độc lập

Nếu cloud audit đi qua cùng account/role bị nghi, có thể bổ sung IdP logs, partner access logs, domain outcomes, artifact provenance, audit lưu ở account tách biệt hoặc synthetic có scope phù hợp. **Hai dashboard đọc cùng backend không phải hai nguồn độc lập**.

Nơi không thể lấy nguồn độc lập ngay, ghi trạng thái **UNKNOWN / VISIBILITY DEGRADED**, mức tác động có thể ảnh hưởng tới kết luận và người chịu trách nhiệm khôi phục logging.

## 14. Thiết lập quyền truy cập hồ sơ: need-to-know, least privilege, separation of duties

Một phòng họp incident có thể có hàng chục người cần biết service đang bị ảnh hưởng. Điều đó không có nghĩa mọi người cần xem **dữ liệu khách hàng, thông tin danh tính nghi vấn, access logs chi tiết hoặc chứng cứ forensic**.

### 14.1. Các cấp hồ sơ gợi ý

| Cấp | Nội dung | Phạm vi truy cập |
| --- | --- | --- |
| **Operational status** | Incident ID, triệu chứng, service impact, severity, owner, next update | Người tham gia ứng phó theo chức năng |
| **Restricted investigation summary** | Các phát hiện security đã kiểm chứng, phạm vi kỹ thuật, evidence refs | IC, SIL, SRE leads và các owner cần biết |
| **Raw evidence** | Audit exports, session metadata, dump, thông tin nhạy cảm | Nhóm thu thập/điều tra được phê duyệt |
| **Privacy/legal material** | Phân loại dữ liệu, đánh giá nghĩa vụ, dữ liệu cần quyền riêng | Legal/Privacy và vai trò được ủy quyền |
| **External communications artifact** | Nội dung được phê duyệt cho khách hàng/đối tác/bên ngoài | Communications và người có thẩm quyền công bố |

Phân cấp phải dựa vào **data classification và nhiệm vụ thực tế**, không chỉ chức danh. Một SRE có thể cần xem time series và service audit đã làm sạch để phục hồi, nhưng không cần đọc toàn bộ bảng khách hàng nghi bị truy cập.

### 14.2. Ma trận quyền gợi ý

| Vai trò | Xem status | Xem summary restricted | Xem raw evidence | Export/chuyển giao | Đổi policy/retention |
| --- | --- | --- | --- | --- | --- |
| Incident Commander | Có | Theo nhiệm vụ | Theo ủy quyền, thường hạn chế | Qua người phê duyệt | Không mặc định |
| Security Incident Lead | Có | Có | Có trong phạm vi case | Theo policy | Phê duyệt hoặc tham gia, không nhất thiết thực thi |
| Forensics/Evidence Lead | Có | Có | Có theo vụ việc | Có thẩm quyền và audit | Không mặc định tự duyệt cả quyền |
| SRE/Ops Lead | Có | Theo nhu cầu phục hồi | Chỉ phần được cấp | Thường dùng bản trích/redacted | Không mặc định |
| Data/Privacy Owner | Có | Theo loại dữ liệu | Phần dữ liệu thuộc trách nhiệm | Theo quy trình dữ liệu | Không mặc định |
| Communications/Support | Có | Chỉ thông tin đã duyệt | Không mặc định | Chỉ thông điệp được phê duyệt | Không |
| Người ngoài incident | Theo chính sách | Không | Không | Không | Không |
| Storage/Platform Admin | Quyền kỹ thuật cần thiết | Tránh truy cập nội dung nếu không cần | Không vì “admin” mà mặc nhiên được xem | Qua quy trình | Chỉ trong thẩm quyền, có audit |

Đây là bảng **định hướng**, không phải ACL triển khai cố định. Hệ thống phải hỗ trợ giải quyết truy cập theo **case, environment, dữ liệu, thời gian và mục đích** khi cần. Phân tách quản trị hạ tầng với quyền xem nội dung được mã hóa nếu kiến trúc cho phép.

## 15. Quyền xem cần được kiểm chứng bằng hệ thống, không chỉ policy trên giấy

### 15.1. Các kiểm soát thiết thực

1. **MFA và danh tính cá nhân** khi truy cập kho hồ sơ, hạn chế tài khoản chung.
2. **Case-specific membership:** chỉ người được giao việc cho incident hoặc điều tra.
3. **Role và attribute-based access:** phân loại tài liệu, vùng dữ liệu, purpose, thời hạn.
4. **Session timeout, re-authentication** khi xuất dữ liệu đặc biệt nhạy cảm.
5. **Audit đọc/tra cứu/export, thay đổi ACL, download và chia sẻ link**.
6. **Tách quyền sửa metadata, xóa/hủy evidence, thay retention và phê duyệt export**.
7. **Review/expiry access** khi đổi ca, chuyển nhóm hoặc đóng incident.
8. **Tránh link công khai:** signed links nếu dùng phải ngắn hạn, scope hẹp và có quản lý phát tán.
9. **Mã hóa và quản lý khóa** với quyền tách biệt thích hợp.
10. **Kiểm thử truy cập bị từ chối** bằng tài khoản thử nghiệm được cấp phép, không mở raw evidence ra ngoài để chứng minh.

### 15.2. Quyền xem, quyền export và quyền chia sẻ là ba việc khác nhau

Một người có thể được **xem** sự kiện audit trên giao diện nhưng không có quyền **tải toàn bộ dataset**, chuyển tới hệ ngoài hoặc mời người khác vào hồ sơ. Nếu sản phẩm không phân tách các quyền này, cần kiểm soát bù và đánh giá rủi ro trước khi đưa dữ liệu nhạy cảm vào.

## 16. Break-glass access khi cần khẩn nhưng không được mở quyền vô hạn

Tình huống nghi IdP/SSO bị ảnh hưởng có thể khiến người trực không vào được kho chứng cứ. Có thể cần đường **break-glass được chuẩn bị trước**, không phải tạo tài khoản admin chung không kiểm soát vào phút cuối.

### 16.1. Quy trình mẫu

- Trigger cụ thể: SSO hỏng, security incident cần truy cập khẩn, không có phương án bình thường.
- Xác minh danh tính người yêu cầu qua kênh độc lập hoặc cơ chế policy đã duyệt.
- Người phê duyệt/ủy quyền và mục đích, scope tài liệu/tác vụ.
- Quyền tối thiểu đủ thực hiện, thời hạn ngắn, audit đầy đủ.
- Với hành động rủi ro cao, **dual control** khi phù hợp: một người đề xuất, người khác phê duyệt.
- Sau truy cập, review/export log, thu hồi quyền tạm và cập nhật case.
- Nếu cơ chế break-glass dùng cùng identity issuer/credential nghi bị lộ, phải đánh giá lại tính an toàn và chọn đường dự phòng được phê duyệt.

### 16.2. Không đặt expiry một cách mù quáng

Quyền khẩn để **đọc evidence** có thể được thiết kế hết hạn ngắn và cần gia hạn. Nhưng **preservation hold** đối với bằng chứng không nên tự hết hạn theo thời gian truy cập của người xử lý. Phân biệt **expiry của người được quyền xem** với **retention/hold của dữ liệu**; hai policy do những chủ thể khác nhau quyết định.

## 17. Quyền truy cập phải có log audit độc lập và có thể kiểm tra

### 17.1. Sự kiện audit hồ sơ

```json
{
  "event_id": "CASE-AUD-00119",
  "event_time": "2026-12-01T03:15:04Z",
  "received_at": "2026-12-01T03:15:05Z",
  "case_ref": "SEC-2026-018",
  "evidence_ref": "EVD-2026-042",
  "actor_ref": "authorized-role-user-24",
  "action": "export_redacted_summary",
  "result": "allowed",
  "approval_ref": "APP-SEC-008",
  "purpose": "incident_communications_review",
  "destination_class": "approved_internal_workspace",
  "policy_version": "case-access-v4",
  "source": "case-access-gateway"
}
```

Nên có dữ liệu kiểm chứng **attempt bị từ chối**, không chỉ log thao tác thành công. Với audit này, không cần ghi nội dung file vào mỗi event; chỉ cần reference và metadata theo policy. Trường actor phải truy được danh tính qua hệ có quyền, không bắt buộc lộ tên/email đầy đủ tới mọi người.

### 17.2. Những hành vi phải được cảnh báo hoặc xem xét

- Người ngoài case liên tục thử mở bằng chứng.
- Quyền export được cấp rộng trước khi tải một lượng lớn.
- Link chia sẻ được tạo cho nhóm hoặc miền không được duyệt.
- Hồ sơ bị tải hàng loạt ngoài mục đích điều tra đã đăng ký.
- Retention/hold/ACL thay đổi trong khi incident còn mở.
- Audit truy cập hồ sơ im lặng bất thường.
- Account break-glass dùng nhưng không có incident/approval tương ứng.
- Người đã rời nhóm vẫn giữ quyền truy cập case cũ.

Cần baseline và ngữ cảnh: Forensics có thể xuất file lớn hợp lệ; không coi mọi bulk export là ác ý. Tuy vậy, truy cập tới dữ liệu nhạy cảm ngoài approval vẫn cần Security/Privacy triage.

## 18. Redaction, bản trích và quản lý dữ liệu cá nhân

Một bản điều tra nội bộ có thể có IP, ID người dùng, tên khách hàng hoặc payload giao dịch. Khi chia sẻ rộng, nên tạo **bản dẫn xuất với tối thiểu dữ liệu cần thiết**, giữ bản gốc trong kho hạn chế quyền.

### 18.1. Ba bước của redaction có thể kiểm chứng

1. **Chọn mục đích và người nhận:** người xem cần thông tin nào để quyết định, xử lý hay truyền thông?
2. **Tạo bản dẫn xuất có bảo vệ:** che dữ liệu nhạy cảm theo loại, không sửa bản gốc; đánh dấu source evidence ID và version/redaction policy.
3. **Kiểm tra và phê duyệt:** người được ủy quyền xác nhận không còn dữ liệu lộ qua metadata, hidden layers, attachments, filename, thumbnail hoặc nội dung trích; ghi export/recipient audit.

**Dán hình chữ nhật đen lên ảnh/PDF không nhất thiết xóa được văn bản bên dưới.** Chỉ dùng công cụ redaction được kiểm chứng trước khi phát tài liệu. Hệ thống phải coi file làm việc và bản đã redact là **hai artifact khác nhau** với reference riêng.

### 18.2. Ví dụ nội dung trước/sau xử lý

```text
RAW (chỉ lưu trong kho hạn chế quyền):
  user_email = [sensitive-original]
  customer_order_id = [sensitive-original]
  actor_ref = principal-742
  action = read_order
  outcome = denied

REDACTED (cho IC/Ops khi phù hợp):
  customer_ref = restricted-customer-reference
  order_ref = restricted-order-reference
  actor_class = privileged_service_principal
  action = read_order
  outcome = denied
  evidence_ref = EVD-2026-042
```

Bản raw mẫu cố ý không dùng dữ liệu cá nhân thật. Trong production, việc thay thế bằng reference phải đảm bảo nhóm có quyền có thể đối chiếu có kiểm soát, nhóm không có quyền không thể suy ra bản gốc dễ dàng.

### 18.3. Data minimization khác phá chứng cứ

Đừng xóa/chỉnh raw evidence chỉ để giảm rủi ro chia sẻ; hãy **hạn chế quyền, mã hóa, retention và tạo bản dẫn xuất**. Nếu phát hiện một log vô tình chứa secret thật, Security phải đánh giá **có cần rotate/revoke** cùng với bảo vệ artifact, không tự dán secret vào nơi khác để nhờ kiểm tra.

## 19. Retention, legal hold, xóa dữ liệu và nghĩa vụ liên quan

Nhu cầu giữ bằng chứng và yêu cầu xóa dữ liệu cá nhân có thể gặp nhau. Không có câu trả lời pháp lý chung cho mọi tổ chức.

### 19.1. Cần có policy theo loại và mục đích

| Loại dữ liệu | Cần quyết định |
| --- | --- |
| Operational logs | Retention phục vụ giám sát, troubleshooting, phát hiện security |
| Security audit | Thời gian bảo vệ đủ đánh giá hành vi và phục vụ yêu cầu liên quan |
| Preserved evidence | Giữ theo incident/case và cơ chế hold được phê duyệt |
| Working copies | Thời hạn ngắn, owner và cách hủy an toàn sau khi không còn cần |
| Derived/redacted reports | Phân loại, người nhận và lịch sử phát hành |
| Legal hold material | Người có thẩm quyền ban hành/gỡ hold, audit quyết định |
| Third-party reports | Hợp đồng, quyền sở hữu, phân vùng dữ liệu và xóa/chuyển giao |
| Backups | Retention, restoration isolation, dữ liệu được giữ trong bản backup |

**Không tự đặt “giữ log 90 ngày” hoặc “xóa ngay sau incident” như luật chung.** Thời hạn phụ thuộc dữ liệu, hợp đồng, ngành, luật và chính sách áp dụng; Privacy/Legal/Records Management chịu trách nhiệm xác định khi cần.

### 19.2. Quy trình đặt/gỡ preservation hold

1. Có lý do vụ việc/cơ sở thẩm quyền và đối tượng dữ liệu rõ.
2. Chỉ định người phê duyệt, người quản lý và hệ thống lưu.
3. Ghi phạm vi, nguồn, thời gian, retention/hủy dự kiến.
4. Áp hold đúng mục tiêu, xác nhận hiệu lực và quyền thay đổi.
5. Review định kỳ, tránh giữ vô hạn không có căn cứ.
6. Khi đủ điều kiện, gỡ theo quyết định được ghi, xử lý bản gốc và bản sao theo policy.
7. Audit cả quá trình, kể cả thay đổi do quản trị hệ thống.

Không để một yêu cầu dọn disk trong lúc outage âm thầm xóa chứng cứ đang thuộc hold.

## 20. Tách quyền Security IR, SRE và Communications trong Incident Command

Một incident lớn có thể cần ba luồng:

- **Security/Forensics:** xem và phân tích raw evidence, xác minh dấu hiệu xâm nhập, phạm vi dữ liệu, chain of custody.
- **Operations/Domain:** xem telemetry, dữ liệu tổng hợp/đối soát phù hợp, phục hồi SLO và correctness.
- **Communications/Support:** nhận bản tóm tắt đã duyệt để thông báo, không mặc định xem logs nhạy cảm.

### 20.1. Sơ đồ đường chia sẻ

```mermaid
flowchart TD
    A[Raw logs / cloud audit / restricted evidence] --> B[Evidence vault + chain of custody]
    B --> C[Security / Forensics analysis]
    C --> D[Verified findings + uncertainty]
    D --> E[Incident Commander coordination]
    E --> F[Operations action plan: sanitized details]
    E --> G[Communications draft: approved claims]
    B -. Need-to-know, audited .-> H[Data/Privacy/Legal access]
    F --> I[Service validation and data reconciliation]
    G --> J[Customer/partner updates after approval]
```

Luồng truyền thông **không** nên đi trực tiếp từ raw dump tới status page. Cần giữ chính xác những điều đã xác minh, mức chắc chắn và phạm vi, không làm chậm thông tin về availability đã biết chỉ vì forensic chưa kết thúc.

### 20.2. Mẫu yêu cầu quyền hồ sơ

```text
Request ID: CASE-ACCESS-024
Incident: SEC-2026-018
Requestor role: payments-sre-lead
Purpose: xác minh callback failures sau containment
Requested scope: sanitized provider auth events, 02:00–03:00Z
Excluded: customer PII, session token, raw payment payload
Duration: đến cuối ca ứng phó, review nếu gia hạn
Approval: Security case owner theo policy
Access mode: read-only restricted view
Audit: view and export events required
Alternative: link tới redacted summary nếu đủ thông tin
```

Người phê duyệt có thể từ chối raw access nhưng cung cấp bản trích **đủ để giải quyết nhiệm vụ**. Tính hiệu quả không đồng nghĩa cấp quyền rộng nhất.

## 21. Quyết định containment trước khi bảo toàn xong: cách giảm sai lầm

### 21.1. Hai sai lầm đối nghịch

- **Chờ thu mọi chứng cứ rồi mới chặn rủi ro nghiêm trọng:** có thể làm tăng lộ dữ liệu hoặc phá hoại.
- **Xóa/rebuild mọi tài nguyên vừa thấy alert:** có thể làm mất chứng cứ, tăng outage và không chặn quyền ở control plane.

Cách quyết định có điều kiện:

```mermaid
flowchart TD
    A[Nghi vấn security + có nguy cơ mất chứng cứ] --> B[Đánh giá rủi ro hiện tại và độ tin cậy]
    B --> C{Hành vi nguy hiểm đang tiếp diễn với hậu quả lớn?}
    C -- Có --> D[Containment khẩn theo authority, giữ evidence khả thi không gây chậm nguy hiểm]
    C -- Chưa rõ/không --> E[Kiểm tra nguồn độc lập, thu evidence quan trọng theo playbook]
    D --> F[Ghi decision + hạn chế chứng cứ có thể mất]
    E --> G[Quyết định containment có scope và recovery plan]
    F --> H[Giám sát hiệu lực + service impact]
    G --> H
    H --> I[Security validation + service validation + evidence status]
    I --> J[IC cập nhật/đóng hoặc giao việc tồn theo policy]
```

### 21.2. Mẫu decision log

```text
Decision ID: DEC-SEC-014
Time (UTC): [timestamp]
Observed evidence: [refs + mức tin cậy]
Threat: [what can continue, impact if waiting]
Options:
  A. Containment immediately
  B. Preserve limited volatile evidence first, then contain
  C. Narrower containment + concurrent evidence collection
Decision: [option + rationale]
Authority: [Security Lead / IC / change owner theo policy]
Executor: [role]
Evidence preserved: [IDs, time ranges]
Evidence potentially lost: [specific types and limitations]
Customer/data impact: [SLI, queue, integrity and deadlines]
Verification: [security effectiveness, logging coverage, user outcomes]
Review/next action: [owner + time]
```

Khi hậu quả đang diễn ra, không tạo quy trình giấy tờ làm trễ phản ứng. Quy định có thể cho phép ghi **tối thiểu tại thời điểm hành động**, bổ sung đầy đủ sau với audit, nhưng không “phê duyệt ngược” giả như đã có approval trước.

## 22. Bảo vệ chứng cứ khi xử lý sự cố cloud, Kubernetes và CI/CD

### 22.1. Cloud IAM và control plane

Trong sự cố lạm dụng identity:

- Ghi actor, action, resource, outcome, time, source, session/credential reference **không có secret value**.
- Bảo vệ audit về thay đổi policy, assume-role, credential issuance, logging settings.
- Giữ bản có phạm vi account/region/time rõ, kiểm tra ingestion lag.
- Rà quyền principal nghi vấn đối với **kho log và cơ chế retention**.
- Nếu phải revoke ngay, ghi hiện trạng quyền/audit khi an toàn và kiểm chứng phiên/đường tương đương sau đó.
- Dùng cloud/provider audit hoặc nguồn tách biệt để đối chiếu.

Một access key bị disable **không chứng minh** những sessions đã cấp hoặc keys phụ đều hết hiệu lực. Quy trình Security IR phải đánh giá theo semantics của nhà cung cấp.

### 22.2. Kubernetes và containers

Một lệnh `kubectl delete pod` có thể xóa ephemeral filesystem và connection/process state; controller tạo pod mới từ image/secret hiện tại. Đừng tưởng nó tự loại được IAM role hoặc nguyên nhân security.

Trước thao tác có tính phá hủy nếu còn an toàn:

- Security/Forensics xác định mục cần thu theo playbook.
- Platform owner nêu pod/node/namespace, image digest, service account, volume và audit references.
- SRE nêu queue, in-flight requests, idempotency và user impact.
- IC/SIL quyết định thời điểm và phạm vi isolate/restart.
- Sau đó kiểm tra pool mới dùng **artifact, identity và cấu hình đủ tin cậy**; xác nhận audit vẫn đến.

Không tự chạy công cụ forensic trên cluster production nếu không được ủy quyền; các kỹ thuật lấy memory hoặc disk image có thể gây thay đổi và thu dữ liệu nhạy cảm ngoài phạm vi.

### 22.3. CI/CD và artifact provenance

Giữ metadata chuỗi **commit → approval → build → artifact/digest → deploy**, cùng runner identity và workflow changes. Không rebuild trên runner bị nghi rồi coi bản mới “sạch”. Khi cần tạm dừng CI/CD vì rủi ro, phải xác định ảnh hưởng tới **đường phát hành bản vá khẩn** và có phương án được kiểm soát.

### 22.4. Database và đối soát nghiệp vụ

Sự kiện `UPDATE` không đúng quyền có thể là bằng chứng integrity incident. Trước khi restore/replay:

- Data owner chọn source of truth và cutoff/watermark.
- Ghi nguyên trạng và đường dẫn evidence theo policy.
- Kiểm tra giao dịch hợp lệ phát sinh sau điểm backup.
- Xác định transaction IDs, idempotency và quan hệ dữ liệu.
- Không flush queue hoặc xóa DLQ chỉ để làm sạch dashboard.
- Khôi phục vào đích được đánh giá tin cậy nếu khả thi và theo quyết định được duyệt.

Hash của backup giúp kiểm tra byte chưa đổi, **không chứng minh trạng thái dữ liệu trong backup vốn đúng**.

## 23. Truy cập hồ sơ từ xa và chia sẻ với bên thứ ba

Một vendor hoặc đối tác có thể giữ log quan trọng. Việc chia sẻ thường xuyên qua email hoặc upload file tùy tiện có thể làm lộ dữ liệu và phá chuỗi quản lý.

### 23.1. Điều cần kiểm tra trước khi chia sẻ

1. **Mục đích cụ thể:** họ cần log nào để xác minh điều gì?
2. **Quyền:** hợp đồng, điều khoản xử lý dữ liệu, người phê duyệt Security/Legal/Privacy khi cần.
3. **Phạm vi:** account/tenant/time range và dữ liệu đã làm sạch.
4. **Kênh:** nơi trao đổi được duyệt, xác thực người nhận, mã hóa và quản lý access.
5. **Phiên bản:** original hay redacted derivative; metadata và reference đến nguồn.
6. **Integrity:** digest/cơ chế kiểm chứng khi cần, audit export.
7. **Retention/disposition:** bên nhận được giữ bao lâu, cách hủy, có được chia sẻ tiếp không?
8. **Về lại hồ sơ:** câu trả lời từ đối tác cũng cần source, time, độ tin cậy và nơi lưu phù hợp.

Không gửi secret đang hoạt động để đối tác “thử lại” trừ khi quy trình chính thức thực sự yêu cầu và đã có kênh bảo mật phù hợp; trong phần lớn tình huống, dùng **key identifier, request ID và audit metadata** là an toàn hơn.

### 23.2. Nguồn đối tác và clock skew

Partner có thể báo event xảy ra lúc 10:00 theo timezone khác, gửi báo cáo lúc 10:30 và đội bạn nhận lúc 10:35. Cần giữ cả event time do partner khai báo và receipt time đáng tin, không tự coi một mốc chính xác đến giây là đã được kiểm chứng. Ghi SLA nguồn và giới hạn phía đối tác.

## 24. Kết hợp bằng chứng và status sự cố mà không lộ điều tra

Security Incident Lead có thể vẫn đang xác minh liệu dữ liệu có bị truy cập trái quyền. Trong khi đó Ops đã biết callback thanh toán đang trễ và cần cập nhật cho người dùng. Hai việc có thể diễn ra song song.

### 24.1. Mẫu nội bộ

```text
Incident ID: SEC-... / INC-...
Detected at: [UTC + nguồn có thể hành động]
Security state: [suspected / contained / investigation ongoing]
Service state: [degraded / mitigating / recovered]
Evidence state: [preservation in progress / secured / missing sources]

OBSERVED
- [Actions, outcomes, time ranges và evidence references]
- [SLI/domain impact đã xác minh]

SUSPECTED / UNKNOWN
- [Actor/credential/data scope chưa xác minh]
- [Missing logs, clock skew, audit lag]

DECISIONS
- [Containment/recovery actions, authority, timestamp]
- [Evidence access/restrictions và owner]

NEXT
- Security: [verification + deadline]
- Ops/Data: [SLI, reconciliation + deadline]
- Evidence: [collection/access audit + deadline]
- Comms: [approved update time and channel]
```

### 24.2. Thông báo bên ngoài

Thông điệp công khai cần tập trung vào **tác động và chỉ dẫn đã xác minh**, có người có thẩm quyền phê duyệt. Không công bố bản raw audit, IOC nhạy cảm, tên nghi phạm, PII hoặc khẳng định “không có dữ liệu bị ảnh hưởng” khi chưa đủ chứng cứ. Nếu nghĩa vụ thông báo liên quan loại dữ liệu hoặc pháp luật áp dụng, cần tham gia của Privacy/Legal và ghi mốc thời gian quyết định.

## 25. Đo hiệu quả bảo vệ bằng chứng và truy cập hồ sơ

Chỉ số không nên khiến đội “thu càng nhiều dữ liệu càng tốt”. Cần đánh giá tính liên quan, quyền, chi phí và rủi ro.

| Chỉ số | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| **Expected-source coverage** | Bao nhiêu nguồn audit theo inventory đang được thu | Không chứng minh nội dung mọi event đúng |
| **Ingestion freshness** | Event chậm nhất và độ trễ nhận | Một average che mất một vùng hỏng |
| **Evidence preservation coverage** | Các nguồn cần cho câu hỏi điều tra đã được giữ | Không khẳng định phạm vi điều tra đầy đủ |
| **Integrity verification rate** | Bản có digest/cơ chế integrity được kiểm tra | Hash không xác minh nguồn trước khi thu |
| **Access-review completeness** | Hồ sơ còn quyền đúng người, có review và expiry | Review trên giấy không thay enforcement |
| **Unauthorized access attempts** | Số lần bị chặn/điều tra khi truy cập case | Một lần có thể là nhầm vai trò, không tự chứng minh ác ý |
| **Export traceability** | Các lần xuất/chia sẻ có reference, approval và người nhận | Không bảo đảm bên nhận bảo quản nếu thiếu hợp đồng/cơ chế |
| **Time to relevant evidence** | Từ triage đến lúc analyst có chứng cứ cần thiết | Nhanh không đồng nghĩa thu đúng scope |
| **Restoration validation** | Bài kiểm thử phục hồi audit/archive/ACL đạt | DR drill cần so với failure domain thật |
| **Retention exceptions** | Số hold/exception chưa có owner hoặc chưa review | Không đòi mọi hold phải tự hết hạn |

### 25.1. Ví dụ coverage với nhiều nguồn

Một dịch vụ có 12 nguồn audit bắt buộc theo inventory. Trong 15 phút kiểm tra:

- 9 nguồn gửi mới và đủ điều kiện freshness.
- 2 nguồn có heartbeat nhưng ingestion trễ quá mức.
- 1 nguồn không có log và heartbeat.

Nếu chỉ định nghĩa “đạt freshness” là usable, tỷ lệ coverage là:

\[
\mathrm{Fresh\ coverage} = \frac{9}{12} \times 100\% = 75\%.
\]

**75% không nghĩa 75% sự kiện bảo mật được thu.** Một trong 3 nguồn không đạt có thể chứa toàn bộ audit của account nhạy cảm. Cần báo **nguồn nào thiếu, rủi ro của từng nguồn, owner, thời điểm mất và khả năng kiểm chứng độc lập**, không chỉ tổng tỷ lệ.

### 25.2. Đừng dùng KPI để khuyến khích xóa hồ sơ sớm

Một chỉ số “số lượng case đóng” có thể gây áp lực bỏ qua khoảng mù hoặc thu hẹp retention quá mức. Tương tự, yêu cầu ghi log chi tiết mọi payload có thể gây lộ thông tin. Mục tiêu là **chứng cứ đủ để ra quyết định, được bảo vệ phù hợp và quản trị có trách nhiệm**.

## 26. Case study A: nhật ký cloud biến mất đúng lúc nghi có truy cập trái quyền

### 26.1. Bối cảnh giả định

Một nền tảng dùng cloud IAM để quản lý tài nguyên và data export. Cloud audit được gửi về SIEM tập trung; security dashboard chỉ hiển thị những event đã ingest. Một principal đặc quyền bị ghi nhận đọc metadata secret, sau đó audit của một account im lặng. API người dùng vẫn xanh.

**Tất cả dữ liệu và mốc trong case study là giả định đào tạo.**

| Mốc UTC | Tín hiệu | Hướng ứng phó |
| --- | --- | --- |
| **09:00** | Cloud audit nhận event đều từ 4 account/2 region | Baseline expected source inventory |
| **09:04** | Principal sửa trust policy ngoài approval đã biết | Security triage, chưa khẳng định compromise |
| **09:06** | Secret metadata được đọc từ runtime ngoài inventory | Củng cố nghi vấn; đối chiếu issuer |
| **09:08** | SIEM nhận event cuối cùng từ account C | Chưa biết logging ngừng tại nguồn hay pipeline |
| **09:11** | Watchdog báo account C thiếu audit mới | Đánh dấu visibility degraded, không tô xanh |
| **09:13** | Security on-call ACK, gọi SRE/Cloud owner và IC | Hai luồng bảo mật và observability |
| **09:16** | Cloud audit control plane cho thấy cấu hình logging thay đổi | Phân biệt hành động được phép hay trái phép |
| **09:18** | Forensics xác định exports cần giữ ở nguồn/kho độc lập | Không xóa/sửa cấu hình trước khi đánh giá khi an toàn |
| **09:21** | SIL duyệt containment phạm vi quyền rủi ro | Bảo vệ khỏi hoạt động tiếp diễn |
| **09:25** | Cloud/SRE khôi phục đường logging theo change đã được duyệt | Kiểm tra source-to-receiver và notification |
| **09:36** | Từ một nguồn audit khác xác nhận thêm IAM event | Bổ sung timeline, không kết luận mọi event đã thu đủ |
| **10:00** | Đã giữ evidence xuất phát từ các nguồn còn sẵn; gap 09:08–09:25 ghi rõ | Điều tra hạn chế trong khoảng thiếu |
| **10:30** | Kiểm tra account C audit mới hoạt động và access policy kho evidence | Security/Observability verification |
| **Sau đó** | Rà soát phạm vi dữ liệu/credential và hậu quả | Không đóng chỉ vì SIEM lại có log |

### 26.2. Sai lầm thường gặp

- Dashboard “không có alert” bị diễn giải là an toàn.
- Chỉ kiểm tra một account/region, bỏ qua nguồn im lặng.
- Restart collector và **ghi đè timeline**, không giữ cấu hình/audit trước thay đổi.
- Xuất raw logs vào chat nhóm để “mọi người cùng xem”.
- Đổ lỗi cho kỹ sư phụ trách logging trước khi xác định cơ chế/ quyền và lý do thay đổi.

### 26.3. Cách làm tốt

1. Ghi **mốc phát hiện**, last-known-good, first-missing và phạm vi nguồn.
2. Phân loại log gap là **unknown** về hoạt động trong khoảng đó.
3. Security containment theo rủi ro và authority; SRE đồng thời tìm nguyên nhân mất pipeline.
4. Thu evidence đã có qua phương pháp được duyệt, lưu manifest và access policy.
5. Kiểm chứng qua nguồn độc lập như IdP/provider/partner/domain logs nếu có.
6. Khôi phục collector nhưng không sửa im lặng sự kiện đã ghi.
7. Duy trì incident/state riêng cho security risk, telemetry recovery và data scope.
8. Hậu kiểm cải tiến source inventory, privileged audit change detection, quyền giữ log ngoài account liên quan và drill.

## 27. Case study B: restart gấp có thể làm mất volatile evidence

### 27.1. Bối cảnh giả định

Một worker xử lý payment callback đột nhiên có runtime alert và lưu lượng mạng lạ. Queue lag tăng. SRE định kill pod để replica mới nhận việc; Security muốn bảo toàn volatile state. Có 120 thao tác đang xử lý nhưng chưa xác nhận trạng thái cuối.

| Mốc UTC | Sự kiện | Quyết định cần ghi |
| --- | --- | --- |
| **14:00** | Baseline callback completion đạt mục tiêu | Bằng chứng trạng thái bình thường |
| **14:05** | Runtime alert trên worker W-2 | Nghi vấn, chưa đủ kết luận tấn công |
| **14:07** | Queue age tăng, 120 thao tác W-2 liên quan | User/data impact tiềm ẩn |
| **14:09** | SRE và Security nhận tín hiệu | Giao Ops/SIL/Evidence Lead |
| **14:12** | Forensics nêu chứng cứ cần giữ; Ops nêu ảnh hưởng kill pod | Điểm đồng bộ quyết định |
| **14:14** | Security đánh giá rủi ro hành vi còn diễn ra | Có thể ưu tiên containment khẩn |
| **14:16** | IC/SIL/Ops chọn biện pháp theo thẩm quyền, ghi scope và evidence có thể mất | Không đợi forensic nếu nguy cơ lớn |
| **14:21** | Pool phục hồi từ artifact/identity đủ tin cậy được kiểm tra | Không tái dùng cấu hình nghi vấn |
| **14:29** | Synthetic callback pass, queue còn backlog | Service impact mới giảm, chưa cleared |
| **14:48** | Đối soát 120 operations theo business ID | Kiểm tra duplicate/missing/pending |
| **15:10** | Security xác minh không còn activity nghi vấn trong scope và audit đủ | Tiếp tục điều tra phạm vi cũ |

### 27.2. Không có một thứ tự tuyệt đối

**Phương án A — dừng ngay:** có thể cần khi có bằng chứng nguy cơ tiếp diễn lớn; chấp nhận mất volatile state nhưng giữ log/evidence khả thi, audit quyết định và đối soát tác động.

**Phương án B — đợi thu volatile evidence:** có thể hợp lý khi rủi ro đã được hạn chế, thời gian thu ngắn và không kéo dài thiệt hại. Không giữ workload nguy hiểm vô thời hạn chỉ để lấy thêm dữ liệu.

**Phương án C — containment có scope và recovery song song:** Security giới hạn năng lực gây hại; Forensics thu theo phương pháp phê duyệt nếu còn an toàn; SRE chuyển traffic sang pool đáng tin và đối soát. Cần chứng minh control **đủ hiệu lực**, không chỉ tên lệnh.

### 27.3. Điều cần học từ case

- Bằng chứng chứa state volatile và dữ liệu nghiệp vụ không tự động thay thế cho nhau.
- Một action có thể cùng lúc giảm rủi ro và gây side effects, phải ghi.
- Queue rỗng không chứng minh không mất/trùng giao dịch.
- Trạng thái pod `Ready` không chứng minh quyền/ artifact an toàn.
- Postmortem đánh giá quyết định theo **thông tin tại thời điểm đó**, không kết luận ngược bằng tri thức sau điều tra.
- Có thể đóng customer outage trước khi kết thúc security investigation, nhưng phải giữ owner và access policy hồ sơ.

## 28. Case study C: một bản trích hồ sơ làm lộ dữ liệu nhiều tenant

### 28.1. Bối cảnh giả định

Communications cần số liệu sơ bộ để phản hồi khách hàng. Một analyst đã export raw audit log từ query có phạm vi cả production thay vì tenant bị ảnh hưởng, rồi gửi file vào chat incident có nhóm hỗ trợ, đối tác và nhiều người không thuộc IR.

Dữ liệu export có customer identifiers và metadata truy cập. Việc điều tra security ban đầu có thể hoàn toàn đúng, nhưng **hoạt động ứng phó tạo thêm sự kiện chia sẻ dữ liệu trái phạm vi**.

### 28.2. Phản ứng phù hợp

1. **Không chuyển tiếp** hoặc tải lại file sang kênh rộng để hỏi ai đã xem.
2. Báo Security/Privacy/IC theo quy trình về việc chia sẻ ngoài dự định; xác định ai có quyền truy cập và tải xuống.
3. Giữ audit sự kiện export, file reference, phạm vi dữ liệu và thời gian; xử lý đường truy cập file theo policy, không phá toàn bộ chứng cứ liên quan.
4. Nếu cần thu hồi quyền/link hoặc yêu cầu người nhận xử lý bản sao, dùng quy trình của chủ sở hữu dữ liệu và lưu quyết định.
5. Cung cấp **summary/redacted derivative** phù hợp mục đích để vận hành/truyền thông không bị chặn thông tin cần thiết.
6. Rà soát thông báo/ nghĩa vụ với Privacy/Legal khi có liên quan.
7. Đưa vào postmortem: default export scope, redaction workflow, DLP, access review, approval gates và diễn tập.

**Bài học:** bảo vệ hồ sơ không chỉ chống adversary; cần chống **lan truyền thông tin vô ý trong chính quá trình ứng phó**.

## 29. Bài thực hành: bảo toàn chứng cứ trong 20 phút đầu

### 29.1. Dữ liệu đầu vào giả định

Một dịch vụ đặt vé có ba nguồn audit cloud, hai nguồn IdP, một hệ thống log ứng dụng, một queue và một case workspace. Các quan sát dùng UTC:

| ID | Nguồn | Thời gian event | Thời gian nhận | Nội dung |
| --- | --- | --- | --- | --- |
| A | Cloud audit account-A | 10:02 | 10:02:12 | Principal lạ sửa role đọc object storage |
| B | IdP | 10:03 | 10:03:02 | Một session mới được cấp cho principal liên quan |
| C | Cloud audit account-B | 10:04 | 10:11 | Event đến trễ do ingest queue |
| D | Cloud audit account-C | 10:05 | **Không nhận** | Expected heartbeat im lặng từ 10:05 |
| E | App logs | 10:07 | 10:07:04 | Số lượt export dữ liệu nhạy cảm tăng |
| F | Ticket | Người dùng nói lỗi từ khoảng 17:00 giờ Việt Nam | 10:09 | Khách hàng báo thấy dữ liệu không thuộc quyền |
| G | Security alert | 10:10 | 10:10 | Pager tới security on-call |
| H | SRE action proposal | 10:12 | 10:12 | Restart log collector và rollback ứng dụng |
| I | Communications request | 10:13 | 10:13 | Muốn xem raw logs để thông báo khách hàng |
| J | Security IR | 10:15 | 10:15 | Xác nhận có nguy cơ truy cập tiếp diễn; cân nhắc containment |

Giả sử policy định nghĩa `detected_at` là lúc tuyến ứng phó nhận **tín hiệu có thể hành động**, ở đây là alert Security lúc 10:10; các nguồn khác có event time sớm hơn nhưng chưa vào tuyến trực.

**Yêu cầu:**

1. Xác định `detected_at`, nguồn và vì sao không lấy 10:02 làm thời điểm tổ chức phát hiện.
2. Lập bảng **presence/freshness/completeness** cho các nguồn audit, chỉ ra khoảng mù account-C.
3. Nêu những mục evidence cần giữ trước restart/rollback **nếu an toàn**, và phần không thể trì hoãn containment khi có nguy cơ lớn.
4. Viết manifest tối thiểu cho cloud export có time window, source, collector, integrity, lưu trữ và hạn chế.
5. Thiết kế ma trận **read / export / change retention** cho Security, Forensics, SRE, Communications và Data Owner.
6. Xử lý yêu cầu của Communications mà không phát raw log rộng.
7. Xác định hai biện pháp bảo vệ pipeline nếu principal nghi vấn có quyền xóa log ở nguồn.
8. Nêu vì sao hash của bản export không chứng minh đã thu đủ account-C.
9. Soạn một update cho IC tách observed/suspected/unknown, containment và service impact.
10. Đề xuất bốn action items và một tabletop drill có kiểm tra hiệu lực.

### 29.2. Gợi ý lời giải

**Câu 1:** `detected_at = 10:10Z`, nguồn security alert theo policy. Audit event 10:02 là thời điểm nguồn ghi hành vi; lúc đó chưa có bằng chứng tuyến ứng phó đã nhận tín hiệu có thể hành động. Nếu thực tế support hoặc một kênh khác đã kích hoạt on-call trước, cần dùng mốc có audit; không backdate tùy ý.

**Câu 2:** Account-A có dữ liệu đến đúng nhịp; account-B có event đến trễ bảy phút; account-C mất heartbeat từ 10:05. Cần inventory kỳ vọng, last-known-good, ingest lag và khả năng kiểm chứng ngoài. Với account-C, không được coi “không có log” là “không có truy cập”.

**Câu 3:** Giữ cloud/IdP audit, IAM role diff, secret/store access records, collector health/config, app authorization logs, queue/domain events, CI/deploy references và quyết định thao tác; thu theo quyền/forensic playbook. Nếu Security đánh giá truy cập nhạy cảm đang tiếp diễn, containment có thẩm quyền được ưu tiên; ghi chứng cứ có thể mất nếu phải đổi ngay.

**Câu 4:** Manifest có evidence ID, incident ID, account/region, event window, source record, received/collected time, method, collection authority, original ref, digest/cơ chế integrity, restricted ACL, limitations và custody events. Không đưa token/PII vào manifest dùng rộng.

**Câu 5:** Security/Forensics có quyền đọc raw theo scope; SRE đọc summary/log đã làm sạch theo nhu cầu; Comms chỉ bản duyệt; Data Owner xem phần liên quan theo phân loại. Export cần approval và audit riêng; thay retention/hold là quyền đặc biệt, không mặc định cho mọi người có quyền đọc.

**Câu 6:** Từ chối gửi raw logs vào phòng chat; tạo summary/redacted derivative với evidence reference, verified facts, mức chắc chắn, loại người dùng bị ảnh hưởng và người duyệt. Bản gốc ở kho hạn chế quyền.

**Câu 7:** Tách tài khoản/quyền của archive khỏi principal nghi, lưu audit gần như ngay sau phát sinh khi phù hợp, immutable retention, role separation, expected-source watchdog, kiểm tra log pipeline và access audit độc lập.

**Câu 8:** Hash xác minh byte của **bản đã thu**, không xác minh dữ liệu account-C chưa nhận. Cần thông tin coverage và đối chiếu nguồn độc lập; đánh dấu gap.

**Câu 9 — status mẫu:**

```text
Incident: SEC-...; Detected 10:10Z qua security alert.
Observed: role change account-A, IdP session event, app export tăng;
account-B audit đến trễ, account-C không có heartbeat từ 10:05.
Suspected: truy cập dữ liệu ngoài quyền; chưa xác minh đầy đủ actor
và dữ liệu đã tiếp cận.
Risk: confidentiality; audit coverage không đầy đủ.
Security: SIL đang quyết định containment theo mức nguy cơ.
Ops: kiểm tra ảnh hưởng dữ liệu, luồng người dùng và đề xuất restart.
Evidence: các nguồn đã có được giữ theo playbook; account-C là gap.
Access: Communications nhận summary đã duyệt, không raw logs.
Next: verify independent audit, effective access, data outcomes; UTC update.
```

**Câu 10:** Tách quyền audit archive, kiểm tra expected-source coverage theo account, tạo workflow redaction/approval, drill “security incident + collector down + comms asks for raw export” và kiểm thử actual deny/allow, custody, provider log freshness. Mỗi action item phải có owner/hạn/tiêu chí nghiệm thu.

### 29.3. Tiêu chí chấm

| Năng lực | Chưa đạt | Đạt |
| --- | --- | --- |
| Timestamp | Lấy timestamp nhỏ nhất thành detection | Phân biệt event, ingest, detection, collection |
| Evidence | Sao chép raw logs vào chat, thiếu nguồn | Manifest, reference, custody, integrity và access control |
| Completeness | No-data được diễn giải an toàn | Ghi gap/unknown và kiểm chứng độc lập |
| Security action | Luôn chờ forensic hoặc luôn restart | Quyết định có điều kiện, đúng authority, ghi trade-off |
| Least privilege | Mọi người incident xem được mọi file | Need-to-know, redacted derivatives, export audit |
| Communications | Tuyên bố data breach/không breach từ một alert | Tách observed/suspected/unknown và duyệt nội dung |
| Recovery | Collector lên lại là đã xong | Audit source coverage, SLI, data integrity, residual |
| Postmortem | Quy lỗi cá nhân | Cải tiến control, runbook và diễn tập có nghiệm thu |

## 30. Runbook: bảo toàn bằng chứng và kiểm soát quyền hồ sơ

```text
TRIGGER
- Sự cố bảo mật nghi xâm nhập, lạm dụng IAM, sai quyền dữ liệu.
- Có nguy cơ logs/audit bị sửa, mất hoặc collector dừng trong incident.
- Operations sắp restart/delete/rollback/restore tài nguyên nghi vấn.
- Một bên cần truy cập/export/chia sẻ hồ sơ chứa dữ liệu nhạy cảm.

INTAKE
1. Ghi incident/case ID, nguồn, event_time, received_at, detected_at.
2. Phân tách observed, suspected, confirmed, unknown.
3. Xác định tài nguyên, principal, scope, data classification.
4. Gọi Security IR/Evidence Lead và Ops/IC theo severity policy.

PRESERVATION ASSESSMENT
5. Kiểm tra nguy cơ hiện tại: hành vi còn tiếp diễn và hậu quả nếu chờ.
6. Liệt kê volatile evidence, logs, IAM, CI, DB/queue, partner sources.
7. Kiểm tra expected sources: presence, freshness, completeness.
8. Ghi hạn chế/clock skew, nguồn độc lập có thể đối chiếu.
9. Chọn phương pháp thu được phê duyệt, bảo đảm không chậm containment nguy hiểm.

COLLECT & PROTECT
10. Thu theo thẩm quyền; tạo evidence ID và source references.
11. Ghi time range, tool/method, role, collected_at và limitations.
12. Lưu bản gốc bảo vệ sửa đổi, phân quyền/retention phù hợp.
13. Tạo integrity record và working copy có liên kết nguồn.
14. Ghi access/export/transfer; không gửi secret/PII vào chat.

ACCESS GOVERNANCE
15. Phân loại case summary, raw evidence, legal/privacy material.
16. Cấp đúng nhóm/role/case với least privilege và MFA.
17. Export/share qua approval riêng, bản redacted nếu đủ mục đích.
18. Break-glass theo policy với audit, timebox và thu hồi sau.
19. Không cho phép thay retention/hold không có authority.

CONTAIN & RECOVER
20. SIL/IC/Ops quyết định containment theo rủi ro và hậu quả.
21. Ghi thay đổi production, evidence có thể mất và owner.
22. Khôi phục collector/routing, kiểm tra audit source coverage.
23. Kiểm tra service SLI, synthetic, correctness, backlog và residual.
24. Security xác minh rủi ro trong phạm vi; data owner xác minh dữ liệu.

CLOSE / FOLLOW-UP
25. Hoàn thành manifest, custody, limitations và case access review.
26. Ghi riêng mốc security contained, service restored, residual cleared.
27. Giữ/xóa theo retention/hold đúng thẩm quyền, review bản sao.
28. Truyền thông đã duyệt và postmortem không đổ lỗi.
29. Giao owner, deadline, acceptance tests cho gaps và DR drill.
```

## 31. Checklist sẵn sàng vận hành

- [ ] Có inventory và owner cho audit/IdP/cloud/Kubernetes/CI/DB/network/app/partner sources.
- [ ] Có định nghĩa rõ raw event, evidence, working copy, incident timeline, case file và postmortem.
- [ ] Có timestamp UTC/offset, source clock, received_at, collected_at và giới hạn sai số.
- [ ] Có expected-source monitoring theo account/region/tenant; không coi no-data là 0.
- [ ] Có cảnh báo ingestion lag, dropped events, queue backlog và source heartbeat.
- [ ] Có đường audit lưu ở trust boundary tách biệt khi phù hợp.
- [ ] Có cơ chế integrity/tamper detection, preservation manifest và chain of custody.
- [ ] Có kiểm tra backup/immutable retention thực, không chỉ nhãn cấu hình.
- [ ] Có danh mục nguồn volatile dễ mất khi restart/redeploy/terminate.
- [ ] SRE biết khi nào phải gọi Security/Forensics trước thao tác phá hủy, nếu còn an toàn.
- [ ] Có emergency containment authority không trì hoãn khi nguy cơ nghiêm trọng.
- [ ] Hồ sơ được phân loại theo nội dung nhạy cảm và mục đích sử dụng.
- [ ] Có case-specific least privilege, MFA và cơ chế cấp/review/thu hồi quyền.
- [ ] Tách quyền xem, export/chia sẻ và chỉnh retention/ACL.
- [ ] Truy cập case và thao tác bị từ chối đều có audit phù hợp.
- [ ] Break-glass có identity/approval/audit/timebox, không dùng tài khoản chung mơ hồ.
- [ ] Có workflow redaction kiểm chứng, giữ bản gốc, tạo bản dẫn xuất và source reference.
- [ ] Không đưa secret, token, customer payload hoặc dump vào chat/ticket rộng.
- [ ] Có retention/hold theo policy, chủ sở hữu gỡ hold và kiểm soát việc hủy bản sao.
- [ ] Có kênh truyền thông dự phòng khi IdP/email/chat bị nghi không tin cậy.
- [ ] Mẫu status cho IC tách observed, suspected, unknown, service/security/evidence states.
- [ ] Privacy/Legal và Communications biết quyền hạn, ngưỡng cần tham gia.
- [ ] Có quyền truy cập đối tác/vendor theo purpose/scope và audit chuyển giao.
- [ ] Security recovery kiểm chứng quyền, nguồn audit và phạm vi evidence gap.
- [ ] Service recovery kiểm chứng SLI, synthetic, data correctness, queue và giao dịch tồn.
- [ ] Hồ sơ postmortem không đổ lỗi lưu action items với owner/hạn/acceptance tests.
- [ ] Đã diễn tập collector mất trong incident, volatile evidence trước restart và chia sẻ nhầm raw file.

## 32. Ghi nhớ

**Bằng chứng, nhật ký và hồ sơ sự cố chỉ có ích khi còn đầy đủ trong phạm vi đã biết, có nguồn gốc và tính toàn vẹn có thể kiểm tra, đồng thời được đúng người truy cập đúng mục đích.** Một hash chỉ xác minh bản đã thu, không chứng minh mọi hành vi đã được ghi; một dashboard im lặng có thể là mất telemetry; một bản export raw gửi vào chat có thể tạo thêm sự cố dữ liệu ngay trong lúc ứng phó. Security Incident Lead và Evidence Lead xác định yêu cầu bảo toàn và quyền truy cập; SRE bảo vệ pipeline, vận hành và dữ liệu; Incident Commander điều phối quyết định containment, khôi phục và truyền thông. Khi nguy cơ gây hại đang tiếp diễn, **ngăn chặn khẩn theo thẩm quyền có thể phải ưu tiên hơn thu đầy đủ chứng cứ**, nhưng phải ghi rõ phần chứng cứ có thể mất và lý do. Hãy giữ bản gốc được bảo vệ, làm việc trên bản sao, dùng dẫn xuất/redaction khi chia sẻ, audit mọi quyền xem/export và xác minh nguồn log sau khôi phục. Kết thúc incident khi rủi ro đã được quản lý, dịch vụ và dữ liệu được kiểm chứng, khoảng mù cùng hậu quả tồn có owner, và postmortem không đổ lỗi dẫn đến cải tiến runbook cùng diễn tập thực chất.
