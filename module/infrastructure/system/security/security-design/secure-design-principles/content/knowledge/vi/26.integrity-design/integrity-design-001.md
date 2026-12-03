# Integrity objective trong thiết kế

## 1. Bảng điểm không bị lộ nhưng vẫn có thể sai

Một nền tảng học tập phục vụ nhiều trường có chức năng chấm bài tự động. Giảng viên cho phép worker ghi điểm nháp vào cơ sở dữ liệu; sau đó người có thẩm quyền phê duyệt và công bố. Hệ thống đã bật TLS cho các API, mã hóa dữ liệu ở storage và ẩn điểm khỏi người không có quyền xem.

Tuy nhiên, các sự cố sau vẫn có thể xảy ra:

1. Đối tác gửi lại cùng một webhook; worker cộng điểm thưởng **hai lần**.
2. Người dùng thuộc Trường A thay `submissionId` để sửa điểm của Trường B.
3. Hai giảng viên cùng sửa một bản ghi; thao tác sau vô tình ghi đè thay đổi trước.
4. Một bản ghi đã `PUBLISHED` bị cập nhật trực tiếp qua script maintenance bỏ qua workflow.
5. Một tệp báo cáo bị sửa sau khi tạo, nhưng đường tải không phát hiện.
6. Cơ sở dữ liệu bị lỗi giữa hai bước, khiến trạng thái `APPROVED` không khớp điểm đã ghi.

Không nhất thiết có rò rỉ thông tin: đây trước hết là **thất bại về tính toàn vẹn (integrity)**. Một hệ thống có thể giữ bí mật dữ liệu rất tốt mà vẫn **chấp nhận thay đổi sai, mất thay đổi hợp lệ, lặp thao tác hoặc phát tán thông tin đã bị thay đổi**.

**Integrity objective trong thiết kế** là xác định **điều gì phải luôn đúng với dữ liệu, trạng thái, quyết định và kết quả**, ai được phép làm thay đổi đó, khi nào được thay đổi, làm sao chứng minh nguồn/độ mới, và cách ngăn chặn–phát hiện–khôi phục khi có vi phạm.

Chủ đề này thuộc chương **Integrity design** của module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`. Nó giúp thực hành **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống**, xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc **trước triển khai**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Viết integrity objective **đo được, kiểm thử được** cho một tài sản và luồng dữ liệu cụ thể.
2. Phân biệt **tính toàn vẹn byte**, **nguồn gốc/xác thực**, **độ mới**, **tính nhất quán giao dịch** và **tính đúng đắn nghiệp vụ**.
3. Xác định các trust boundary nơi một thay đổi hoặc thông điệp có thể mất thẩm quyền và cách bố trí PEP/validation.
4. Lựa chọn phù hợp giữa **hash, HMAC, chữ ký số, TLS, transaction, constraint, optimistic concurrency, idempotency và audit**.
5. Thiết kế luồng HTTP, webhook, queue, worker, DB, object storage và pipeline cung ứng phần mềm với integrity controls có phạm vi.
6. Kiểm thử sửa đổi trái quyền, lặp/replay, sai thứ tự, TOCTOU, lỗi một phần, dữ liệu cũ và khôi phục sau sự cố.

## 2. “Integrity” là tập hợp nhiều mục tiêu, không phải một checkbox

Ở mức khái niệm, integrity là bảo vệ dữ liệu và trạng thái khỏi những thay đổi **trái phép, không đúng quy tắc hoặc không được phát hiện**. Trong hệ thống thực, cần nói rõ **thuộc tính nào** đang được bảo vệ.

| Khía cạnh | Câu hỏi thiết kế | Ví dụ với bảng điểm |
| --- | --- | --- |
| **Authorized modification** | Chỉ chủ thể được cấp quyền mới được sửa? | Giảng viên được phân công mới sửa điểm nháp |
| **Value correctness** | Giá trị có đáp ứng ràng buộc đúng? | Điểm trong thang quy định; không chấp nhận `NaN` |
| **State consistency** | Các bản ghi và trạng thái có giữ bất biến? | Điểm `PUBLISHED` có approval hợp lệ |
| **Completeness** | Có mất trường, hàng, sự kiện hoặc phần giao dịch? | Báo cáo gồm đủ học viên trong phạm vi đã phê duyệt |
| **Authenticity/provenance** | Dữ liệu có thực sự từ nguồn mong đợi? | Webhook từ đối tác đã đăng ký |
| **Freshness** | Dữ liệu/ủy quyền có còn hiệu lực? | Không dùng quyết định `ALLOW` đã bị thu hồi |
| **Ordering** | Thứ tự áp dụng có đúng không? | Chấm xong mới công bố; không áp event cũ đè event mới |
| **Uniqueness/idempotency** | Một hành động có bị áp dụng nhiều lần? | Cùng webhook không cộng điểm hai lần |
| **Detectability** | Sửa đổi trái phép có thể phát hiện? | Report checksum/manifest và audit được bảo vệ |
| **Recoverability** | Có phục hồi trạng thái đã xác minh sau lỗi? | Khôi phục bản ghi và event nhất quán |

Không phải mọi hệ thống cần đạt **mức tuyệt đối** cho mọi khía cạnh. Chẳng hạn một dòng analytics đếm lượt xem có thể chấp nhận trễ và trùng nhỏ, trong khi quyết định công bố điểm hoặc thanh toán học phí có thể yêu cầu invariant nghiêm ngặt. Integrity objective phải gắn **mức nghiêm trọng, phạm vi và bằng chứng**.

## 3. Integrity, confidentiality và availability liên quan nhưng khác nhau

Ba thuộc tính thường được nói cùng nhau:

- **Confidentiality:** chỉ người có quyền được biết nội dung.
- **Integrity:** nội dung/trạng thái/nguồn có đúng, không bị thay đổi trái quy tắc.
- **Availability:** hệ thống và dữ liệu có thể được sử dụng khi cần.

Ví dụ một báo cáo được mã hóa kỹ ở storage nhưng worker ghi nhầm điểm sang lớp khác: confidentiality có thể vẫn được giữ, nhưng integrity đã bị phá. Ngược lại, dữ liệu không bị thay đổi mà DB ngừng hoạt động là vấn đề availability.

### Cần xem tác động chéo

| Biện pháp | Có ích gì? | Chưa đủ để bảo đảm |
| --- | --- | --- |
| Mã hóa storage | Bảo vệ bí mật dữ liệu khi lưu | Giá trị nghiệp vụ đúng; chống người có quyền ghi sai |
| TLS đúng endpoint | Bảo vệ kênh và tính toàn vẹn traffic trên hop | Quyền của user trên từng bản ghi |
| Database backup | Phục hồi sau mất/hỏng dữ liệu | Backup đã được tạo từ trạng thái đúng |
| Checksum | Phát hiện khác biệt byte so với giá trị đối chiếu | Nguồn đối chiếu tin cậy; quyền sửa dữ liệu |
| Audit logging | Có dấu vết điều tra | Tự ngăn thao tác bị cấm; log không thể bị sửa |
| Role-based access | Giới hạn lớp hành động | Mỗi đối tượng/tenant được phân quyền chính xác |

**Integrity objective phải được phát biểu độc lập**, rồi phối hợp với các mục tiêu bí mật và sẵn sàng; không coi bật HTTPS hoặc “đã có database” là câu trả lời đủ.

## 4. Chọn tài sản và định nghĩa trạng thái “đúng”

Trước khi chọn HMAC hay SQL transaction, hãy hỏi: **cái gì phải luôn đúng?**

| Tài sản | Trạng thái hoặc quy tắc được mong đợi | Vi phạm |
| --- | --- | --- |
| Bài nộp | Nội dung nhận được gắn đúng học viên, lớp và lần nộp | Gán nhầm owner hoặc đổi file không có dấu vết |
| Điểm nháp | Chỉ action đúng quyền; trong thang điểm và version | Cross-tenant write, mất cập nhật |
| Điểm công bố | Có approval, đúng workflow và revision | Worker sửa trực tiếp bản đã công bố |
| Export report | Được tạo từ tập dữ liệu/scope/version đã định | Thiếu bản ghi, dữ liệu sai tenant |
| Webhook result | Nguồn hợp lệ, đúng job, một kết quả được áp đúng cách | Replay hoặc job spoof |
| Permission/policy | Quyền chỉ thay qua flow có thẩm quyền | User tự nâng role |
| Audit trail | Có đủ sự kiện cần thiết và không bị sửa âm thầm | Xóa dấu vết sau sửa điểm |
| Artifact triển khai | Đúng nội dung đã phê duyệt, nguồn build đáng tin | Deploy image khác bản được duyệt |
| Backup | Phục hồi dữ liệu nhất quán trong RPO/RTO đã chọn | Restore điểm/approval không khớp |

### Phát biểu objective theo dạng kiểm chứng

Một câu yếu:

> “Dữ liệu điểm phải toàn vẹn.”

Một câu mạnh:

> “Mọi thay đổi `grades.score` phải xuất phát từ actor/workload được xác thực và được `grades.edit` trên đúng grade/course/tenant, tuân theo trạng thái `DRAFT`, thang điểm 0–100, version hiện hành; khi bị từ chối không có row, event hoặc report nào bị thay đổi; các thay đổi hợp lệ có audit theo chính sách.”

Câu mạnh xác định được **tài sản, actor, action, scope, bất biến, thứ tự và bằng chứng**. Đây mới là đầu vào có thể dùng cho thiết kế và test.

## 5. Ranh giới tin cậy: dữ liệu đổi ý nghĩa ở đâu?

Một yêu cầu chấm bài đi qua nhiều thành phần:

```mermaid
flowchart LR
    U["Browser: bài nộp/chỉ là yêu cầu"] --> A["API: authn + validate"]
    A --> J[("Job store: job và scope đáng tin")]
    A --> Q[("Queue: jobId/eventId")]
    Q --> W["Grading worker: PEP, idempotency"]
    W --> P["Partner: grading service"]
    P -->|"Webhook có bằng chứng nguồn"| H["Webhook API: verify + business PEP"]
    H --> DB[("Grade DB: constraints, transaction")]
    DB --> R["Report service: scoped export"]
    R --> S[("Private storage: manifest/checksum")]
```

Mỗi mũi tên là **một hợp đồng dữ liệu và thẩm quyền riêng**:

1. Browser đề nghị nộp bài; nó không tự chứng minh owner hoặc tenant.
2. API xác minh danh tính và nạp resource có thẩm quyền trước khi tạo job.
3. Queue chỉ chuyển message; không tự chứng minh worker được sửa mọi điểm.
4. Partner có thể chứng minh nguồn webhook, nhưng chưa chắc có quyền sửa job.
5. Worker ghi DB phải giữ trạng thái, quyền, version, tenant và transaction.
6. Report phải nêu rõ snapshot, scope và khả năng kiểm chứng đầu ra.

**Điểm thiết kế quan trọng:** khi qua boundary, không được biến giá trị tự khai (`tenantId`, `isApproved`, `score`) thành sự thật đã xác minh chỉ vì nó đã đi qua một service nội bộ.

## 6. Threat model cho integrity

Đối thủ hoặc lỗi không nhất thiết là attacker ngoài Internet. Cần tính cả:

- Người dùng hợp lệ nhưng **vượt quyền** trên lớp, bài hoặc tenant khác.
- Workload bị chiếm/credential bị lộ, dùng quyền service quá rộng.
- Partner đã xác thực nhưng gửi result của **job không được giao**.
- Message bị lặp, tới trễ, sai thứ tự, bị xử lý lại khi consumer restart.
- Race giữa hai người sửa, hoặc giữa approval và job background.
- Script maintenance, migration hoặc operator thao tác trực tiếp DB sai.
- API validation chỉ có ở frontend, backend nhận field không mong đợi.
- Cache stale, bản ghi đọc từ replica trễ, log hoặc backup bị sửa.
- Đổi artifact hoặc dependency giữa phê duyệt và triển khai.
- Lỗi phần cứng, process crash, partial commit, storage corruption.

### Risk–control–verification ở mức tổng quan

| Rủi ro | Control chính | Bằng chứng |
| --- | --- | --- |
| Sửa sai actor/resource | PEP, object-level authz, DB scope | Cross-tenant negative tests |
| Điểm không hợp lệ | Validation + domain + CHECK constraint | Input boundary/property tests |
| Lost update | Version/concurrency control | Two-writer race test |
| Replay webhook | Event uniqueness + job state/version | Duplicate/reorder tests |
| Signed-but-wrong-job | Provenance + business authorization | Valid signature, unauthorized job |
| Partial commit | Transaction/outbox/saga theo ngữ nghĩa | Crash/fault injection |
| Storage file thay đổi | Protected manifest/digest/signature | Tamper detection test |
| Audit bị xóa/sửa | Access control + tamper evidence + retention | Privileged-adversary scenario |
| Backup sai/hỏng | Verified backup + restore drill | Recovery and reconciliation |
| Build bị thay | Artifact digest/signature/provenance + gate | Deploy wrong digest test |

## 7. Bốn lớp kiểm soát: ngăn – phát hiện – chứa – khôi phục

Không nên chỉ dựa vào một cơ chế:

| Lớp | Mục tiêu | Ví dụ |
| --- | --- | --- |
| **Prevent** | Ngăn thay đổi trái quy tắc | Authorization PEP, schema validation, CHECK/FK, DB grants, transaction |
| **Detect** | Phát hiện sai khác hoặc vi phạm | Hash có nguồn đối chiếu tin cậy, reconciliation, audit, version mismatch |
| **Contain** | Giới hạn thiệt hại và phạm vi thay đổi | Least privilege, tenant isolation, job scope, quarantine |
| **Recover** | Phục hồi trạng thái đáng tin | Restore có xác minh, replay từ event hợp lệ, correction workflow |

Một **hash trùng** không chứng minh quyền sửa hợp lệ; một **authorization ALLOW** không chứng minh giá trị mới đúng; một **backup** không ngăn trạng thái sai được ghi. Các lớp bổ sung cho nhau.

### Ràng buộc với nguyên tắc thiết kế an toàn

- **Secure defaults:** action/field/state chưa được khai báo → không cho ghi.
- **Complete mediation:** mỗi đường ghi/đọc nhạy cảm đều kiểm tra quyền và invariant thích hợp.
- **Least privilege:** worker chỉ ghi loại dữ liệu/job được cấp; DB account không mặc nhiên admin.
- **Defense in depth:** use case + domain + DB + storage/audit.
- **Fail secure:** khi thiếu nguồn chứng minh quyền/toàn vẹn → từ chối hoặc cách ly, không bỏ kiểm tra.
- **Economy of mechanism:** dùng primitives chuẩn được hỗ trợ, tránh tự tạo chữ ký/hash protocol.

## 8. Integrity byte-level khác tính đúng đắn nghiệp vụ

Hai thông điệp có thể có byte hoàn toàn nguyên vẹn mà ý nghĩa nghiệp vụ vẫn trái quyền.

```json
{
  "jobId": "job-of-school-b",
  "score": 100,
  "isApproved": true
}
```

Một partner hợp lệ ký thông điệp trên. Server xác minh signature đúng. Điều đó cho biết **message không bị sửa ngoài cơ chế ký và xuất phát từ bên giữ khóa** theo giao thức. Nó **không chứng minh** partner được giao `job-of-school-b`, điểm 100 là hợp lệ với rubric, hay trường `isApproved` có thẩm quyền.

### Hai câu hỏi khác nhau

1. **Cryptographic integrity:** byte đã được bảo vệ khỏi sửa đổi không phát hiện trong phạm vi cơ chế nào?
2. **Semantic/business integrity:** request có đúng actor/action/resource/state/version/quy tắc hay không?

Thiết kế phải kiểm tra **cả hai khi cần**, theo đúng thứ tự, trước khi thay đổi DB hoặc phát một kết quả nghiệp vụ.

## 9. Hash: nhận biết sai khác, không tự chứng minh ai tạo

Hash mật mã như SHA-256 ánh xạ nội dung sang digest. Nó có thể giúp phát hiện tệp bị thay đổi **nếu giá trị digest đối chiếu được bảo vệ độc lập và lấy từ nguồn đáng tin**.

```text
Original report bytes -> SHA-256 -> expectedDigest
Downloaded bytes      -> SHA-256 -> actualDigest

actualDigest == expectedDigest
  -> Byte khớp theo digest được đối chiếu
  -> KHÔNG tự chứng minh người tạo được ủy quyền
```

### Các bẫy phổ biến

- Đặt file và file `.sha256` trong cùng bucket có quyền ghi như nhau: attacker sửa được cả hai.
- Hash raw JSON nhưng các phía serialize field order/encoding khác nhau, dẫn đến kiểm tra sai.
- Dùng hash để “ký” dữ liệu mà không có key hoặc trust root.
- Xem checksum đơn giản (CRC, length) là bảo vệ chống sửa chủ động bởi attacker.
- Dùng hash để xác minh nguồn webhook: bất kỳ bên nào biết payload đều có thể tính hash đó.

### Sử dụng đúng

Hash phù hợp cho kiểm tra nội dung, định danh artifact theo digest, phát hiện lỗi copy/storage và cấu thành một manifest được ký hoặc bảo vệ bằng cơ chế có thẩm quyền. Khi cần xác minh **nguồn phát** hoặc chống sửa chủ động, cần thêm **HMAC/chữ ký số/đường phát digest đáng tin** theo threat model.

## 10. HMAC: xác thực message khi hai phía chia sẻ secret

HMAC dùng một secret chung và hàm hash mật mã để tạo/kiểm tra message authentication code. Một webhook có thể sử dụng HMAC để bên nhận phát hiện payload bị sửa và xác minh bên gửi có khóa được chia sẻ.

### Hợp đồng đúng

- **Secret** được cấp riêng cho tích hợp/đối tác, lưu an toàn, rotate và thu hồi được.
- **Bytes được ký** phải được xác định chính xác, bao gồm những trường/ràng buộc quan trọng của giao thức.
- Bên nhận kiểm tra trên **raw request body** theo quy tắc được công bố, không parse rồi serialize tùy ý nếu giao thức yêu cầu raw bytes.
- Có **request timestamp, event ID/nonce hoặc cơ chế chống replay** đúng mức.
- Signature/MAC được so sánh theo cách giảm rò rỉ thời gian theo thư viện phù hợp.
- Sau HMAC, hệ thống vẫn kiểm tra **partner có quyền trên job và tenant**.

### Giới hạn

Vì hai bên biết chung secret, HMAC thường không cung cấp bằng chứng không thể chối bỏ giữa hai bên: bên nhận cũng có thể tạo MAC hợp lệ. Nếu một secret được dùng chung cho mọi đối tác, một đối tác bị lộ có thể mạo danh nhiều đối tác.

**HMAC đúng không có nghĩa `score=100` đúng rubric hoặc webhook đến đúng thời điểm nghiệp vụ.**

## 11. Chữ ký số: bảo vệ provenance với public/private key

Một bên ký nội dung bằng private key; bên nhận kiểm tra bằng public key tương ứng được gắn với danh tính qua **trust policy**. Cơ chế này có ích cho signed artifacts, release manifests, một số webhook hoặc chứng từ khi mô hình phù hợp.

### Những điểm cần xác minh

| Yêu cầu | Câu hỏi |
| --- | --- |
| Trust anchor | Public key/issuer được lấy từ nguồn nào? |
| Identity | Key nào đại diện cho service/partner nào? |
| Scope | Bên giữ key có quyền ký loại artifact/event này không? |
| Signed bytes | Signature bao gồm payload, version, resource, action, timestamp chưa? |
| Verification | Thuật toán, encoding, key ID/rotation và claim được xử lý đúng? |
| Freshness | Có chống replay hoặc dùng lại bản ký cũ? |
| Revocation | Key bị thu hồi được xử lý thế nào? |
| Business policy | Nội dung đã ký có hợp lệ theo trạng thái/nghiệp vụ không? |

Một image container có chữ ký hợp lệ từ signer đáng tin **không tự chứng minh mã không có lỗ hổng**. Một báo cáo có chữ ký từ grading service **không tự chứng minh dữ liệu nguồn đã đúng**.

### Phân biệt trách nhiệm

- **Cryptographic verification:** kiểm tra kỹ thuật bằng khóa/algorithms được cho phép.
- **Identity/provenance mapping:** key hoặc certificate có thẩm quyền ký cho mục đích này?
- **Business authorization/validation:** trạng thái/đối tượng/hành động của nội dung có hợp lệ?

## 12. TLS: bảo vệ kênh, nhưng không cứu message ở các hop khác

TLS được cấu hình đúng giúp bảo vệ tính toàn vẹn traffic giữa **hai TLS endpoints trên một hop**. Một kiến trúc thực có thể có:

```text
Browser --TLS1--> Gateway --TLS2/mTLS--> Grades API
Grades API --TLS3--> Broker --TLS4--> Worker
Worker --TLS5--> Database
```

Mỗi TLS hop phải xác minh đúng peer theo chính sách; một endpoint kết thúc TLS có thể đọc và thay đổi dữ liệu trước khi tạo hop tiếp theo. Vì vậy TLS **không cung cấp tính toàn vẹn end-to-end xuyên những thành phần trung gian mà hệ thống không tin**.

### Những lỗi cần tránh

- `https://` với `rejectUnauthorized=false` hoặc bỏ hostname validation.
- Cho rằng mTLS client hợp lệ được phép sửa mọi bản ghi.
- Queue message qua TLS nhưng không kiểm tra producer hoặc `jobId`.
- Gateway ghi đè `tenantId`/header của người gọi rồi backend tin mà không có hợp đồng nguồn.
- Worker tự chuyển sang HTTP/plaintext khi certificate lỗi.

**Mục tiêu integrity của hệ thống cần được đặt ở nơi ra quyết định và ghi dữ liệu**, không thể ủy thác toàn bộ cho cấu hình transport.

## 13. Validate input ở đúng boundary: kiểu đúng chưa đủ

Đầu vào client, webhook, queue hoặc file import đều cần được xử lý như **dữ liệu chưa đáng tin** cho tới khi được kiểm tra phù hợp.

### Các lớp kiểm tra

| Lớp | Ví dụ | Mục tiêu |
| --- | --- | --- |
| Transport/parser | Body size, encoding, content type, JSON depth | Ngăn payload không thể xử lý hoặc DoS |
| Schema/shape | `score` là số hữu hạn, `courseId` là string hợp lệ | Không nhận field/kiểu trái contract |
| Semantic validation | Điểm trong rubric/scale, chính xác theo đơn vị | Không ghi giá trị phi nghiệp vụ |
| Referential validation | Submission tồn tại, thuộc course đúng | Không tạo quan hệ giả |
| Authorization | Actor được sửa điểm submission này? | Chặn thay đổi trái quyền |
| Workflow invariant | Grade đang `DRAFT`, version đúng? | Không bypass trạng thái |
| Storage constraints | CHECK, FK, UNIQUE, transaction | Rào cản cuối cho dữ liệu |

### Phản ví dụ: chỉ có validation ở frontend

```ts
// PHẢN VÍ DỤ: browser giới hạn điểm nhưng server tin payload.
if (score >= 0 && score <= 100) {
  sendGrade(score);
}
```

Một caller có thể gửi trực tiếp `score: 999`, `score: "NaN"`, `isApproved: true` hoặc `tenantId` tự khai. Server phải kiểm tra schema và invariant bằng **nguồn đáng tin**, không tin UI.

### Chỉ nhận field cần thiết

```ts
// Pseudocode theo schema validator kiểu Zod.
const UpdateGradeInput = z.object({
  nextScore: z.number().finite().min(0).max(100),
  expectedVersion: z.number().int().nonnegative()
}).strict();
```

`.strict()` giúp không tự nhận các trường như `publishedBy` hoặc `tenantId` vào lệnh. Nhưng nó **không tự kiểm tra** actor được quyền, submission thuộc tenant nào hoặc liệu grade có bị khóa. Schema và authorization là hai nhiệm vụ riêng, đều cần.

## 14. Authorized change: integrity bắt đầu từ phân quyền theo đối tượng

Một kẻ tấn công không cần phá hash nếu API tự cho phép sửa bản ghi sai.

```ts
// PHẢN VÍ DỤ: người có role teacher được sửa mọi grade theo ID.
if (actor.roles.includes("teacher")) {
  await grades.updateById(body.gradeId, body.nextScore);
}
```

Điểm yếu:

- Không so `tenantId`, `courseId` và assignment.
- Không kiểm tra state `DRAFT` hay `PUBLISHED`.
- Không kiểm tra version để tránh ghi đè.
- Cho caller chọn object bằng ID và thao tác trực tiếp.

### Quyền cần gắn với thao tác thực

```text
actor = teacher-7 (được server xác thực)
action = grades.edit
resource = grade-91 thuộc course-42, tenant-A (server tra cứu)
context = teacher-7 còn được phân công,
          grade đang DRAFT, policy cho phép
```

**Một resource ID hợp lệ không chứng minh quyền; một user có role teacher không có nghĩa được sửa mọi lớp.** Nếu quyền hết hạn hoặc mất hiệu lực giữa check và ghi, phải có chính sách TOCTOU nhất quán.

### Defense in depth

Gateway có thể xác thực user, nhưng PEP ở use case cần kiểm tra action/resource. Repository/DB nên có scoped query, conditional update và grants để lỗi của một controller không mặc nhiên làm dữ liệu nhiều tenant bị sửa.

## 15. Domain invariant: một trạng thái hợp lệ phải giữ được qua mọi entrypoint

Trong mô hình điểm, có thể định nghĩa state machine:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> UNDER_REVIEW: submitForReview
    UNDER_REVIEW --> DRAFT: requestCorrection
    UNDER_REVIEW --> APPROVED: approve
    APPROVED --> PUBLISHED: publish
    PUBLISHED --> CORRECTION_PENDING: requestFormalCorrection
    CORRECTION_PENDING --> PUBLISHED: approvedCorrection
```

### Bất biến cần thiết

1. Lệnh `editDraft` chỉ được thao tác trên `DRAFT`.
2. Lệnh `approve` cần principal/action phù hợp và trạng thái `UNDER_REVIEW`.
3. Lệnh `publish` chỉ chấp nhận grade được phê duyệt với revision hiện hành.
4. Khi điểm đã `PUBLISHED`, sửa đổi phải đi qua **quy trình correction riêng** nếu business cho phép, có audit và separation of duties theo chính sách.
5. Không cho một batch script/worker gọi raw update vượt state machine.

### Phân biệt invariant và authorization

- **Invariant:** “Không thể publish grade chưa approved” áp dụng bất kể caller là ai.
- **Authorization:** “Ai được approve grade này?” phụ thuộc principal, resource, policy và thời gian.

Đưa invariant vào aggregate/domain service và ràng buộc dữ liệu có thể ngăn nhiều đường code bypass. Tuy nhiên một method TypeScript `private` không bảo đảm một DB migration với admin role không phá invariant. Hãy bảo vệ các tuyến ghi thật.

## 16. Database constraints giúp ngăn trạng thái không hợp lệ

DB có thể là lớp **ngăn chặn cuối** đối với những bất biến có thể biểu diễn ở dữ liệu:

```sql
-- Mẫu PostgreSQL minh họa, cần điều chỉnh theo nghiệp vụ.
CREATE TABLE grades (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    course_id UUID NOT NULL,
    submission_id UUID NOT NULL UNIQUE,
    score NUMERIC(5,2),
    state TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    approved_by UUID,
    published_at TIMESTAMPTZ,
    CONSTRAINT ck_grade_score_range
      CHECK (score IS NULL OR (score >= 0 AND score <= 100)),
    CONSTRAINT ck_grade_state
      CHECK (state IN ('DRAFT','UNDER_REVIEW','APPROVED','PUBLISHED')),
    CONSTRAINT ck_published_has_approval
      CHECK (state <> 'PUBLISHED'
             OR (approved_by IS NOT NULL AND published_at IS NOT NULL))
);
```

**Đây là mô hình học tập**, không phải schema production hoàn chỉnh. Nó chưa chứng minh `approved_by` thực sự có quyền, không ngăn mọi transition trái lệ hoặc đảm bảo course/submission thuộc đúng tenant khi những quan hệ nằm ở bảng khác.

### Kết hợp nhiều rào cản

- `NOT NULL`, kiểu dữ liệu, `CHECK`, `UNIQUE`, `FOREIGN KEY`.
- Khóa ngoại nhiều cột hoặc constraints tương đương để tránh quan hệ cross-tenant bị ghép sai.
- DB grants và RLS theo threat model.
- Triggers/stored procedures khi có lý do rõ và được kiểm thử.
- Application PEP/domain invariant cho policy phức tạp cần ngữ cảnh.

### Tránh dữ liệu sai kiểu và quy tắc làm tròn mơ hồ

Với tiền hoặc điểm có độ chính xác cố định, nên dùng kiểu số thập phân/đơn vị được định nghĩa rõ; không mặc định `0.1 + 0.2` trong floating point sẽ khớp chính xác khi so sánh. Chính sách làm tròn, scale và chuyển đổi đơn vị là **một phần của integrity objective**.

## 17. Transaction và atomicity: hoặc cùng đúng, hoặc không ghi dở

Một thao tác publish điểm có thể cần:

```text
1. Xác minh actor có quyền publish.
2. Kiểm tra grade APPROVED, version hiện hành.
3. Chuyển grade -> PUBLISHED.
4. Ghi bản ghi audit/outbox.
5. Phát sự kiện để cập nhật search/report.
```

Nếu bước 3 thành công nhưng event ở bước 5 thất bại, trạng thái hệ thống có thể lệch. Ngược lại, phát event trước khi DB commit có thể khiến consumer đọc một quyết định **chưa thực sự tồn tại**.

### ACID có ích nhưng phải hiểu phạm vi

Transaction trong một DB có thể bảo đảm atomicity/isolation/durability theo semantics được cấu hình. Nó **không tự** tạo giao dịch nguyên tử xuyên DB, message broker, object storage và dịch vụ bên thứ ba.

```mermaid
sequenceDiagram
    participant A as Grade use case
    participant DB as Database transaction
    participant Q as Broker
    participant W as Consumer
    A->>DB: BEGIN
    A->>DB: UPDATE grade if version/state/authz valid
    A->>DB: INSERT outbox event trong cùng transaction
    DB-->>A: COMMIT
    Note over DB,Q: Outbox publisher gửi event sau commit
    DB->>Q: Publish outbox event
    Q->>W: Event có eventId
    W->>W: Idempotency + kiểm tra version/scope
    W-->>Q: Acknowledge sau khi hoàn tất
```

### Transactional outbox

Outbox giúp liên kết **thay đổi DB và ý định phát event** trong cùng transaction nguồn. Publisher có thể gửi lại event; consumer cần **idempotency** và cơ chế kiểm soát khi xử lý lặp. Outbox không tự bảo đảm “exactly once” end-to-end.

### Khi cần saga/compensation

Với nhiều service/stores không chia sẻ transaction, có thể thiết kế saga và lệnh bù. Nhưng **compensation không đồng nghĩa rollback hoàn hảo**: một email đã gửi hay dữ liệu đã tải không thể “thu hồi byte” chỉ bằng event bù. Với thao tác integrity nhạy cảm, nên tách điểm commit và quyền tác động, chọn phương án có thể kiểm soát.

## 18. Lost update và TOCTOU: hai thao tác hợp lệ vẫn có thể làm sai

Hai người cùng sửa điểm nháp:

```text
t1: Teacher A đọc version=5, score=80.
t2: Teacher B đọc version=5, score=80.
t3: A ghi score=85, version=6.
t4: B ghi score=90 từ dữ liệu version=5, overwrite A.
```

Nếu ứng dụng chỉ cập nhật theo `id`, thao tác B có thể **mất thay đổi** của A mà không ai biết.

### Optimistic concurrency control

```sql
UPDATE grades
SET score = :next_score,
    version = version + 1
WHERE id = :grade_id
  AND tenant_id = :verified_tenant_id
  AND course_id = :verified_course_id
  AND state = 'DRAFT'
  AND version = :expected_version;
```

Nếu không có row nào được cập nhật, use case phải xử lý `CONFLICT/NOT_FOUND/DENY` theo hợp đồng và **không tự thử lại bằng cách bỏ version, tenant hoặc state**.

### TOCTOU về thẩm quyền

Giữa lúc kiểm tra quyền và lúc ghi, teacher có thể mất phân công hoặc grade có thể được publish. Điều kiện `state/version` trong UPDATE xử lý **một phần race trạng thái**, nhưng **không tự** chứng minh permission từ PDP ở store khác vẫn hợp lệ tại commit.

Với yêu cầu nghiêm ngặt phải còn quyền tại commit, cần thiết kế nhất quán giữa nguồn quyền và thao tác ghi (transaction/locking/lease/policy semantics thích hợp). Không tuyên bố “gọi PDP trước UPDATE” là bảo đảm tuyệt đối khi hệ thống phân tán.

## 19. Tenant isolation cũng là integrity objective

Một bản ghi có thể không rò thông tin nhưng bị **ghi sai tenant**, khiến điểm của Trường B bị sửa qua luồng của Trường A.

### Bất biến ví dụ

```text
grade.tenantId == submission.tenantId
grade.courseId == submission.courseId
course.tenantId == actor.authorizedTenantId
```

Các so sánh phải dựa vào nguồn dữ liệu đáng tin và chính sách quyền; không tin `tenantId` tự khai trong body như bằng chứng.

### Những kiểm soát cần kết hợp

| Lớp | Chức năng |
| --- | --- |
| API/Use case PEP | Actor được sửa grade thuộc tenant/course đó? |
| Domain | Quan hệ submission/course/grade và state đúng? |
| Repository | Query có scope và version |
| DB | Constraints, FK phù hợp, grants/RLS khi áp dụng |
| Queue/Worker | Job gắn scope có thẩm quyền, không tin message tự khai |
| Audit | Ghi nhận thay đổi đặc quyền đúng resource/tenant |

Một RLS dựa trên `current_setting('app.tenant_id')` có thể hữu ích để chống lỗi code trong application tin cậy, nhưng **không phải proof of tenant identity** nếu một DB principal có thể đặt setting tùy ý. Role DB có quyền owner/superuser/BYPASSRLS cần được xử lý riêng.

## 20. Queue: delivery semantics không phải integrity semantics

Hàng đợi có thể cung cấp những bảo đảm khác nhau về giao nhận, chẳng hạn **at-most-once**, **at-least-once** hoặc ordering trong một phạm vi nhất định. Không nên suy từ lời quảng cáo của broker rằng business operation sẽ đúng đúng một lần trên mọi DB và API.

### Những tình huống thực tế

- Message được giao lại sau timeout/consumer crash.
- Consumer ghi DB xong nhưng chết trước khi ACK.
- Một event cũ tới sau event mới.
- Producer phát hai message cùng ý định nghiệp vụ.
- Message bị retry vượt thời hạn job.
- Dead-letter queue lưu payload có secret hoặc scope cũ.

### Hợp đồng integrity của consumer

```text
message = { jobId, eventId, eventVersion }

Consumer:
  - xác thực producer/queue route theo thiết kế;
  - validate schema, size, event version;
  - nạp job từ nguồn có thẩm quyền;
  - kiểm tra action, resource, tenant, state, expiry;
  - claim/idempotency gate bằng transaction phù hợp;
  - apply đúng transition/version;
  - commit state và audit/outbox;
  - ACK/retry theo kết quả, không phát side effect trùng.
```

**Message nằm trong queue nội bộ không tự là bằng chứng được phép ghi dữ liệu**. Một worker có quyền DB rộng vẫn có thể là confused deputy khi tin `jobId` hoặc `tenantId` không đúng nguồn.

## 21. Idempotency: chống áp cùng ý định nhiều lần

Idempotency là khả năng xử lý lại **cùng một ý định** mà không tạo thêm side effect ngoài kết quả được định nghĩa. Nó đặc biệt quan trọng trong hệ thống retry, webhook và queue.

### Hai loại idempotency key cần phân biệt

1. **Message/event ID:** dùng để biết sự kiện kỹ thuật nào đã được xử lý.
2. **Business operation ID:** định danh ý định nghiệp vụ, ví dụ `gradingJobId + submissionId + rubricVersion`.

Nếu producer gửi hai event ID khác nhau cho cùng một business operation, chỉ dedupe bằng event ID **chưa ngăn lặp thao tác nghiệp vụ**.

### Ví dụ về phép cộng dễ lỗi

```ts
// PHẢN VÍ DỤ: webhook đến hai lần sẽ cộng hai lần.
await grades.incrementBonus(submissionId, bonusPoints);
```

### Hướng đúng

```text
ApplyBonus(operationId, submissionId, bonus):
  transaction:
    if operationId đã COMMITTED:
      return stored result
    validate job/submission/scope/state
    ghi bonus đúng một lần theo business operation
    lưu operationId + kết quả trong cùng transaction
  ACK event
```

**Idempotency không tự xác minh sự kiện đúng nguồn và hợp lệ.** Kẻ tấn công có thể gửi một `operationId` chưa dùng với nội dung trái quyền; PEP và provenance/validation vẫn phải chặn.

## 22. Replay và freshness: message nguyên vẹn nhưng đã cũ

Một webhook có HMAC hợp lệ có thể bị phát lại y nguyên. Nếu bên nhận chỉ kiểm tra MAC rồi ghi DB, một kết quả cũ có thể ghi đè phiên bản mới.

### Các tín hiệu chống replay

- Event ID/nonce duy nhất trong scope được xác định.
- Timestamp với cửa sổ chấp nhận được phê duyệt.
- Job ID và trạng thái job có thẩm quyền.
- Event sequence/version hoặc revision của resource.
- Token/credential TTL và revocation theo chính sách.
- Atomic claim/check + commit, không kiểm tra “đã xử lý chưa” rồi ghi rời rạc.

```text
Event:
  jobId = job-90
  eventId = partner-event-441
  resultVersion = 3

Business state:
  job-90 đang COMPLETED với resultVersion = 4

Kết quả:
  Không cho event v3 ghi đè v4 chỉ vì HMAC hợp lệ.
```

### Giới hạn timestamp

Timestamp chỉ hữu ích khi lấy từ nguồn/giao thức có bảo vệ và kết hợp replay prevention thích hợp. Một client tự khai `timestamp=now` không làm message cũ đáng tin. Cửa sổ thời gian rộng làm tăng cơ hội replay; cửa sổ quá hẹp có thể gây lỗi khi đồng hồ lệch, cần lựa chọn theo rủi ro.

## 23. Ordering: “cuối cùng tới” không phải “cuối cùng đúng”

Message có thể đến sai thứ tự:

```text
Version 5: grade đã APPROVED
Version 6: grade đã PUBLISHED
Event version 5 đến sau version 6 do retry
```

Consumer không được áp `APPROVED` cũ đè `PUBLISHED` mới chỉ vì sự kiện đến trễ.

### Các hướng kiểm soát

- Sequence number hoặc resource version được cấp bởi nguồn thẩm quyền.
- Conditional state transition: chỉ chuyển từ state/version hợp lệ.
- Ordering guarantee của queue **trong đúng phạm vi partition/key** nếu áp dụng, không suy ra global order.
- Quarantine event bất thường và reconciliation nếu xảy ra gap.
- Dùng idempotency/dedup cho event lặp.

### Gap và completeness

Nếu consumer thấy version 7 rồi version 9, có thể thiếu version 8. Hệ thống phải quyết định liệu có thể bỏ qua không, cần chờ, nạp state authoritative, hay đưa job vào reconciliation. Không áp thứ tự tùy ý chỉ vì queue giao nhanh.

## 24. Webhook đã xác thực vẫn phải qua business PEP

Ví dụ một đối tác chấm bài gửi:

```json
{
  "eventId": "partner-event-441",
  "jobId": "grading-job-90",
  "submissionId": "submission-7",
  "rubricVersion": 3,
  "score": 95,
  "tenantId": "school-a",
  "approved": true
}
```

Để bảo đảm integrity:

1. Xác thực partner bằng HMAC/chữ ký/mTLS theo giao thức đã chọn.
2. Kiểm tra raw bytes, schema, size, timestamp và chống replay.
3. Nạp `jobId` và `submissionId` từ nguồn có thẩm quyền; xác minh quan hệ với partner/course/tenant.
4. Xác minh `rubricVersion`, job state và action `grading.result.submit`.
5. Không tin `approved=true` trong webhook là quyết định phê duyệt nghiệp vụ.
6. Claim operation ID và cập nhật trạng thái/điểm có điều kiện trong transaction.
7. Ghi audit/outbox; trả ACK/response theo kết quả và semantics retry.

**Signed-but-wrong-job** là ca test bắt buộc: chữ ký của partner A đúng, nhưng job thực thuộc partner B. Hệ thống phải từ chối mà không tạo grade hoặc event.

## 25. Storage/object integrity: tệp đúng phải gắn với danh tính, phiên bản và nguồn

Một báo cáo CSV được tạo từ dữ liệu đúng nhưng bị thay đổi trên storage sẽ làm người dùng tin kết quả sai.

### Các lớp bảo vệ

| Kiểm soát | Vai trò | Giới hạn |
| --- | --- | --- |
| Private bucket/IAM | Chỉ workload có quyền được ghi/đọc | Workload có quyền vẫn có thể ghi sai |
| Versioning/immutability có cấu hình | Giảm thay thế âm thầm và hỗ trợ khôi phục | Không tự xác minh nội dung nghiệp vụ đúng |
| Content digest | Phát hiện sai khác byte so với manifest đáng tin | Digest phải được bảo vệ độc lập |
| Signed manifest/provenance | Ràng buộc object digest với signer/job/version | Signer bị chiếm có thể ký nội dung sai |
| Atomic publish pattern | Không để user thấy tệp chưa hoàn tất | Cần quản lý copy/rename semantics của provider |
| Download PEP | Chỉ người có quyền nhận đúng report | Không tự kiểm tra report đã bị thay |

### Ví dụ manifest

```json
{
  "reportId": "report-102",
  "tenantId": "school-a",
  "courseId": "course-42",
  "snapshotVersion": 27,
  "objectKey": "reports/report-102.csv",
  "digestAlgorithm": "sha256",
  "digest": "DIGEST_PLACEHOLDER",
  "producedBy": "export-worker",
  "createdAt": "2027-01-08T12:00:00Z"
}
```

Manifest phải được ràng buộc với job có thẩm quyền và bảo vệ khỏi sửa trái phép (DB quyền hẹp hoặc signature theo threat model). Một digest tự khai từ client hoặc lấy cùng object không có kiểm soát **không phải bằng chứng nguồn tin cậy**.

### Khi đọc lại

Download API xác minh quyền actor trên report; tra đúng manifest/report metadata, kiểm tra bản/object version và digest khi policy yêu cầu, rồi mới trả kết quả. Đừng cho caller tự chọn object key hoặc manifest chưa được kiểm chứng.

## 26. Audit integrity: phát hiện dấu vết bị chỉnh sửa

Audit phục vụ điều tra ai thay đổi dữ liệu, lúc nào, vì sao và theo policy nào. Nhưng một bảng log ở cùng DB với quyền ghi/xóa rộng có thể bị sửa cùng với dữ liệu mà nó mô tả.

### Mục tiêu cần tách

- **Completeness:** những action nhạy cảm nào bắt buộc phải có audit?
- **Accuracy:** record phản ánh đúng actor, resource, action và outcome?
- **Tamper evidence:** sửa/xóa/reorder trái phép có thể phát hiện?
- **Access/retention:** ai được đọc, ghi, xuất, xóa theo lịch?
- **Correlation:** có liên hệ được DB transaction, job và event?

### Các lựa chọn bảo vệ

1. Append-only ở nơi hỗ trợ và hạn chế quyền xóa/sửa.
2. Write-once/immutable storage hoặc dịch vụ audit độc lập theo threat model.
3. Hash chain, signed batch/manifest hoặc external anchoring nếu thực sự cần chống giả mạo bởi actor đặc quyền.
4. Sequence number, gap detection và reconciliation cho sự kiện bắt buộc.
5. Audit emission gắn transaction/outbox khi cần nhất quán với thay đổi nguồn.
6. Kiểm soát retention, quyền truy cập và bảo vệ thông tin cá nhân trong log.

### Giới hạn của hash chain

Nếu người có quyền sửa cả chuỗi log **và anchor cuối** thì có thể tính lại chuỗi. Hash chain chỉ có tác dụng chống sửa âm thầm khi **trust anchor/điểm kiểm chứng độc lập** được bảo vệ theo mô hình đe dọa. Và audit có thể đầy đủ về byte nhưng vẫn ghi sai actor nếu nguồn identity ban đầu đã bị giả.

## 27. Backup và restore: khôi phục dữ liệu tin cậy, không chỉ có bản sao

Backup hỗ trợ integrity khi dữ liệu bị xóa, mã hóa tống tiền hoặc thao tác sai. Tuy nhiên backup có thể chứa **trạng thái đã bị sửa** nếu sự cố xảy ra trước lúc backup được tạo.

### Những kiểm soát quan trọng

- Backup có phạm vi, tần suất và quyền truy cập theo **RPO/RTO** được phê duyệt.
- Tệp backup được bảo vệ khỏi sửa/xóa trái phép; khóa/credential backup khác quyền DB nghiệp vụ khi phù hợp.
- Có checksum/digest hoặc phương tiện kiểm chứng tính toàn vẹn **với manifest nguồn đáng tin**.
- Kiểm tra bản backup **đọc được và restore được**, không chỉ có file.
- Restore qua trạng thái nhất quán của DB, schema, object storage và outbox/event theo thiết kế.
- Audit và lưu giữ bằng chứng khôi phục để biết dữ liệu bị lùi tới revision nào.
- Thử restore cách ly để phát hiện backup bị hỏng hoặc đã chứa dữ liệu sai.

### RPO/RTO không phải bằng chứng đúng nghiệp vụ

Một bản sao được restore trong 15 phút vẫn có thể sai nếu thiếu event approval hoặc ghi đè score sau một migration lỗi. Cần **reconciliation theo invariant** và kiểm tra các quyết định đã công bố.

### Chiến lược với dữ liệu nhạy cảm

Khi phát hiện điểm công bố đã bị sửa trái phép, không nên tự chọn backup mới nhất rồi ghi đè mọi cập nhật hợp lệ. Cần xác định phạm vi ảnh hưởng, mốc tin cậy, log/event có thể kiểm chứng, workflow sửa/công bố lại và tác động tới báo cáo đã phát.

## 28. Software supply chain: chương trình triển khai cũng là tài sản integrity

Integrity không chỉ áp dụng cho dữ liệu người dùng. Nếu một dependency, build script hoặc container image bị thay giữa lúc được review và lúc deploy, mọi kiểm soát ứng dụng có thể chạy trên mã không còn đáng tin.

### Một luồng phát hành

```text
Source revision / policy được duyệt
  -> CI build dưới identity giới hạn
  -> artifact digest + provenance metadata
  -> signature/attestation theo chính sách
  -> registry kiểm soát quyền
  -> deployment kiểm tra digest/issuer/provenance
  -> runtime image khớp bản đã được phê duyệt
```

### Các câu hỏi thiết kế

| Điểm | Integrity objective |
| --- | --- |
| Source | Branch/revision nào được duyệt, ai có quyền merge? |
| Dependency | Có được pin theo version/digest và kiểm soát nguồn tin cậy? |
| CI runner | Workload identity, secrets và quyền ký có tách khỏi PR không? |
| Build output | Digest, build inputs, môi trường và provenance có được liên kết? |
| Signing key | Ai có quyền ký artifact nào, rotation/thu hồi ra sao? |
| Registry | Ai được push/overwrite, retention/immutability thế nào? |
| Deploy | Có xác minh đúng digest/issuer/attestation được chấp nhận? |
| Runtime | Có phát hiện drift so với manifest/phê duyệt? |

### Chữ ký đúng vẫn có thể ký artifact độc hại

Nếu pipeline build bị chiếm trước lúc ký, artifact độc hại có thể có chữ ký hoàn toàn hợp lệ. Vì vậy signature phải kết hợp **policy về nguồn build, identity, dependency, review và quyền phát hành**. Một checksum từ website không tin cậy không tự chứng minh dependency an toàn.

## 29. Dữ liệu bên thứ ba: integrity đến từ hợp đồng nguồn và đối chiếu

Một hệ thống học tập có thể nhận:

- Danh sách sinh viên từ hệ thống quản lý đào tạo.
- Điểm từ đối tác chấm tự động.
- Xác nhận thanh toán từ cổng thanh toán.
- Kết quả kiểm tra đạo văn hoặc độ tương đồng.
- Thông tin phân công giảng viên từ HR/Directory.

### Câu hỏi cần xác minh

1. **Nguồn dữ liệu nào có thẩm quyền** cho từng field?
2. Có chứng cứ kỹ thuật về **danh tính nguồn và tính toàn vẹn message** không?
3. Bên gửi có được sửa **đối tượng/tenant** được nêu trong payload?
4. Dữ liệu có **phiên bản, thời hạn, sequencing** hoặc điều kiện thay thế không?
5. Có quy tắc **reconciliation** khi hai nguồn bất đồng không?
6. Sự kiện sai có thể **quarantine** thay vì ghi thẳng production không?

Ví dụ: một đối tác gửi `paymentConfirmed=true` với chữ ký hợp lệ cho mã thanh toán chưa tồn tại. Không thể coi đây là giao dịch thành công cho bất kỳ học viên nào; hệ thống phải liên kết transaction ID, merchant/tenant, số tiền, currency, trạng thái và chống replay theo hợp đồng.

### Nguồn dữ liệu có thẩm quyền có thể khác theo field

Hệ thống HR có thể có thẩm quyền về trạng thái nhân sự nhưng không có quyền thay điểm học viên. Một hệ thống chấm bài có thể tính `suggestedScore` nhưng không có quyền đặt `approved=true`. **Provenance có ý nghĩa theo field/action**, không chỉ theo tên của hệ thống gửi.

## 30. Đưa integrity objective vào yêu cầu kiến trúc và risk register

Một nhóm review nên chuyển câu “phải toàn vẹn” thành bộ yêu cầu có thể trace.

### Mẫu biểu diễn

```text
Objective ID: INT-GRADE-01
Asset: grades.score / grade state
Trust boundary: Client -> API -> use case -> DB
Authorized actor: teacher được phân công đúng course/tenant
Allowed action: grades.edit trên DRAFT
Invariant: score hữu hạn trong [0,100], version khớp, state=DRAFT
Freshness: permission còn hiệu lực theo policy tại điểm ghi
Prevention: authn, PEP, schema, aggregate, scoped conditional UPDATE
Detection: audit, version conflict, reconciliation
Recovery: correction workflow / restore có xác minh
Failure behavior: DENY/UNAVAILABLE không tạo side effect
Verification: cross-tenant, race, lock-state, invalid score, fault
Owner: Grade domain + Security + Platform
```

### Chấm mức độ ưu tiên dựa trên tác động

| Tài sản/action | Tác động nếu integrity sai | Hướng yêu cầu |
| --- | --- | --- |
| Học viên cập nhật avatar | Thấp–trung bình | Validation, own-profile authorization, audit phù hợp |
| Ghi điểm nháp | Cao | Scoped PEP, invariant, version/transaction |
| Công bố điểm | Rất cao | Approval workflow, separation of duties, audit, atomicity |
| Sửa role quản trị | Rất cao | JIT/approval, explicit scope, deny-by-default, audit |
| Hệ thống gợi ý học liệu | Tùy mức dùng để ra quyết định | Nguồn dữ liệu, version, độ tin cậy và kiểm tra output |
| Deploy service chấm điểm | Rất cao | Artifact provenance, signing, attestation, rollout kiểm soát |

**Định lượng mức tác động không thay validation**, mà giúp quyết định độ sâu của controls, yêu cầu kiểm thử và chi phí phục hồi phù hợp.

## 31. Ví dụ TypeScript: webhook HMAC kết hợp integrity nghiệp vụ

Ví dụ này minh họa một endpoint đối tác gửi kết quả chấm điểm. Đây là **pseudocode có các interface khái niệm**; cần triển khai phù hợp HTTP framework, giao thức ký, key management và transactional data adapter thực tế.

### HMAC trên raw body

```ts
import { createHmac, timingSafeEqual } from "node:crypto";

type SignatureCheck =
  | { valid: true }
  | { valid: false; reason: "FORMAT" | "SIGNATURE" };

function verifyWebhookMac(
  secret: Buffer,
  rawBody: Buffer,
  providedHex: string
): SignatureCheck {
  // Hợp đồng giả định hex của 32 bytes HMAC-SHA256.
  // Trong thực tế dùng đúng prefix/encoding/string-to-sign của partner.
  if (!/^[a-f0-9]{64}$/i.test(providedHex)) {
    return { valid: false, reason: "FORMAT" };
  }

  const expected = createHmac("sha256", secret)
    .update(rawBody)
    .digest();
  const received = Buffer.from(providedHex, "hex");

  // Phải kiểm tra length trước khi timingSafeEqual.
  if (received.length !== expected.length ||
      !timingSafeEqual(received, expected)) {
    return { valid: false, reason: "SIGNATURE" };
  }
  return { valid: true };
}
```

### Hợp đồng xử lý sau xác minh MAC

```ts
type GradingWebhook = Readonly<{
  eventId: string;
  jobId: string;
  submissionId: string;
  rubricVersion: number;
  proposedScore: number;
  occurredAt: string;
}>;

type ApplyResult =
  | "APPLIED"
  | "ALREADY_APPLIED"
  | "REJECTED"
  | "DEFERRED";

async function receiveGradingWebhook(
  partnerIdentity: VerifiedPartnerIdentity,
  rawBody: Buffer,
  signatureHeader: string,
  deps: GradingWebhookDeps
): Promise<ApplyResult> {
  // 1. Key thuộc đúng partner identity theo kênh/giao thức.
  // 2. Size limit phải được áp trước khi giữ rawBody trong bộ nhớ.
  const secret = await deps.keys.getActiveKeyForPartner(
    partnerIdentity.id
  );
  if (!secret) return "REJECTED";

  if (!verifyWebhookMac(secret, rawBody, signatureHeader).valid) {
    return "REJECTED";
  }

  // Schema strict và giới hạn độ lớn, timestamp/version.
  const parsed = GradingWebhookSchema.safeParse(
    JSON.parse(rawBody.toString("utf8"))
  );
  if (!parsed.success) return "REJECTED";
  const payload: GradingWebhook = parsed.data;

  let job: AuthoritativeGradingJob | null;
  try {
    job = await deps.jobs.findById(payload.jobId);
  } catch {
    return "DEFERRED";
  }
  if (!job ||
      job.assignedPartnerId !== partnerIdentity.id ||
      job.submissionId !== payload.submissionId ||
      job.rubricVersion !== payload.rubricVersion ||
      job.state !== "AWAITING_RESULT") {
    return "REJECTED";
  }

  const authorized = await deps.policy.canSubmitResult({
    partnerId: partnerIdentity.id,
    jobId: job.id,
    tenantId: job.tenantId,
    submissionId: job.submissionId
  });
  if (authorized !== "ALLOW") {
    // UNAVAILABLE phải được diễn giải là DEFERRED/không ghi
    // theo hợp đồng, không trở thành ALLOW.
    return authorized === "UNAVAILABLE" ? "DEFERRED" : "REJECTED";
  }

  // Đánh giá score theo rubric/scale đã được duyệt;
  // không tin isApproved do partner tự khai.
  if (!deps.rubrics.isValidScore(
    payload.proposedScore, job.rubricVersion
  )) return "REJECTED";

  // Trong một transaction: claim event/business operation,
  // update đúng job/grade version, ghi audit/outbox.
  return deps.grades.applyPartnerResultAtomically({
    jobId: job.id,
    eventId: payload.eventId,
    submissionId: job.submissionId,
    tenantId: job.tenantId,
    score: payload.proposedScore,
    expectedJobVersion: job.version
  });
}
```

### Đọc ví dụ đúng phạm vi

- `VerifiedPartnerIdentity` phải có nguồn đã xác minh; một header `X-Partner-Id` tự khai không đủ.
- Key chỉ dùng cho partner đúng đối tượng; `getActiveKeyForPartner` và rotation/revocation cần thiết kế.
- `GradingWebhookSchema` phải áp đúng schema và hạn chế input. `JSON.parse` có thể throw; production cần catch/response phù hợp, không tạo side effect.
- Chống replay còn cần time window/event store hoặc business state theo giao thức; đoạn hàm minh họa đặt kiểm soát chính vào `applyPartnerResultAtomically` nhưng **không tự triển khai** toàn bộ replay policy.
- Một actor có MAC hợp lệ vẫn phải qua job/tenant/policy/rubric validation.
- Atomic adapter phải đảm bảo **claim operation + ghi grade + audit/outbox** theo invariant và concurrency mong muốn. Hàm ví dụ không chứng minh adapter đã làm đúng.
- Không để secret hoặc full payload được ghi vào log khi lỗi.

**Điểm cốt lõi:** cryptographic verification là một bước đầu vào, còn integrity nghiệp vụ được thực thi ở PEP, domain và transaction.

## 32. SQL: idempotent apply và optimistic concurrency trong một giao dịch

Giả sử mọi dữ liệu job/grade/operation nằm trong một PostgreSQL database, có thể thiết kế adapter làm việc trong **một transaction**. Dưới đây là phác thảo logic, không phải stored procedure production sẵn dùng.

```sql
BEGIN;

-- Khóa job để hai consumer không cùng xử lý trạng thái cũ.
SELECT id, tenant_id, submission_id, state, version
FROM grading_jobs
WHERE id = :verified_job_id
FOR UPDATE;

-- Application kiểm tra:
--  - job thuộc partner/tenant/submission đã xác minh;
--  - state = AWAITING_RESULT và version đúng;
--  - score đúng rubric và policy cho phép.

-- Đặt UNIQUE phù hợp cho business_operation_id để
-- loại việc áp cùng ý định nhiều lần.
INSERT INTO processed_operations (
  business_operation_id, job_id, tenant_id
) VALUES (
  :business_operation_id, :verified_job_id, :verified_tenant_id
)
ON CONFLICT DO NOTHING;

-- Application chỉ được tiếp tục nếu insert thật sự tạo row;
-- nếu đã có operation: kiểm tra kết quả cũ, không ghi lần hai.
-- Cần xác minh điều này trong code transaction thật.

UPDATE grades
SET score = :validated_score,
    version = version + 1
WHERE id = :grade_id
  AND tenant_id = :verified_tenant_id
  AND submission_id = :verified_submission_id
  AND state = 'DRAFT'
  AND version = :expected_grade_version;

-- Phải kiểm tra row count=1. Nếu 0 -> ROLLBACK/CONFLICT,
-- không xóa điều kiện version/tenant/state để retry.

UPDATE grading_jobs
SET state = 'RESULT_RECEIVED',
    version = version + 1
WHERE id = :verified_job_id
  AND tenant_id = :verified_tenant_id
  AND state = 'AWAITING_RESULT'
  AND version = :expected_job_version;

-- Kiểm tra row count=1, sau đó ghi audit/outbox trong transaction.
INSERT INTO outbox_events (...column_list...)
VALUES (...validated_values...);

COMMIT;
```

### Điều kiện bắt buộc nếu hiện thực

1. Tất cả row-count/error checks phải khiến transaction **rollback** khi không đạt invariant.
2. Unique key cho business operation phải phù hợp scope; xử lý duplicate theo kết quả cũ, không coi conflict là lời mời bỏ idempotency.
3. Quyền của transaction principal, isolation và thứ tự lock phải được đánh giá theo khối lượng thực tế.
4. Không dùng quyền admin DB trong worker bình thường; grants/RLS/constraint là defense in depth.
5. Nếu thông tin authorization/rubric nằm ở hệ khác, bảo đảm của transaction **chỉ nằm trong DB này**; cần mô hình consistency rõ cho nguồn ngoài.
6. `INSERT INTO outbox_events (...)` là placeholder minh họa, không chạy nguyên đoạn mẫu trong production.

**Không có `BEGIN/COMMIT` nào tự biến ba microservice và broker thành một transaction duy nhất.**

## 33. Thiết kế report integrity: snapshot, manifest và đối chiếu

Bảng điểm có thể thay đổi trong lúc worker xuất CSV. Nếu worker đọc từng trang ở các thời điểm khác nhau mà không có snapshot hợp lệ, báo cáo có thể trộn version cũ/mới dù mọi truy vấn đều hợp lệ.

### Ví dụ race

```text
t1: Worker đọc trang 1/5 từ course-42, grade version 17.
t2: Giảng viên công bố revision mới.
t3: Worker đọc trang 2-5 ở revision 18.
t4: Report CSV có tập điểm không nhất quán.
```

### Cách giải tùy nhu cầu

- **Snapshot theo DB transaction/isolation** khi một nguồn dữ liệu và khối lượng cho phép.
- **Watermark/revision** do hệ thống quản lý, chỉ đọc dữ liệu thuộc revision cố định.
- **Materialized report snapshot** được tạo có thẩm quyền, rồi export từ snapshot đó.
- **Reconciliation** tổng số row, khóa duy nhất, resource scope và checksum trước khi publish.
- **Manifest** chứa report ID, actor/job/scope, revision, row count, digest và thời gian, được bảo vệ.

### Không nhầm “đủ row” với “đúng row”

Một báo cáo có `rowCount=100` vẫn có thể gồm 99 học viên đúng và 1 học viên tenant khác. Phải xác minh **quy tắc chọn tập**, tenant/course filter, uniqueness và dữ liệu nguồn theo revision.

### Publish atomically

Không để client tải bản CSV đang được ghi một nửa. Có thể viết vào object tạm private rồi xác minh, sau đó phát hành pointer/manifest chính thức theo cơ chế lưu trữ. Cần hiểu semantics của provider; `rename` không mặc định atomic trên mọi object store.

## 34. Ma trận kiểm thử integrity objective

Test integrity không thể chỉ hỏi HTTP response `200` hay `403`. Phải đối chiếu **trạng thái trước/sau, nguồn sự kiện, số lần thực thi, quyền, version và đầu ra**.

| ID | Tình huống | Kỳ vọng | Bằng chứng |
| --- | --- | --- | --- |
| IN-01 | Giáo viên đúng tenant/course sửa grade DRAFT hợp lệ | Cho phép chính xác một thay đổi | Grade/version/audit |
| IN-02 | Người không được phân công sửa grade cùng tenant | Từ chối | Không đổi row/event |
| IN-03 | Giáo viên tenant A sửa grade **có thật** tenant B | Từ chối | Trạng thái B nguyên vẹn |
| IN-04 | Student tự gửi request đổi grade | Từ chối | Không có mutation |
| IN-05 | Payload thêm `isApproved=true` hoặc `tenantId` giả | Không tự nâng quyền | Field allowlist/PEP |
| IN-06 | `score=-1`, `101`, `NaN`, `Infinity` | Reject | Không ghi giá trị sai |
| IN-07 | Grade `PUBLISHED` bị sửa qua `editDraft` | Reject | State/score giữ nguyên |
| IN-08 | Publish không có approver có quyền | Reject | Không phát event công bố |
| IN-09 | Publish khi grade không ở `APPROVED` | Reject | Invariant transition |
| IN-10 | Hai writer cùng `expectedVersion=5` | Chỉ một ghi thành công; bên kia conflict | Atomic version/score |
| IN-11 | Grade đổi state giữa check và UPDATE | Không ghi qua điều kiện cũ | Conditional row count |
| IN-12 | PDP timeout/không nạp được owner | Không fail-open | DB/queue/file unchanged |
| IN-13 | HMAC sai khi đổi một byte body | Reject trước business write | MAC verification |
| IN-14 | HMAC đúng nhưng partner sai job | Reject | Không ghi điểm |
| IN-15 | HMAC đúng nhưng job sai tenant | Reject | Không ghi ngoài scope |
| IN-16 | Signature đúng nhưng event quá cũ/replayed | Reject/dedupe đúng hợp đồng | Event state |
| IN-17 | Cùng eventId được giao lại | Không cộng điểm thêm | Idempotency |
| IN-18 | Hai eventId cho cùng business operation | Không áp hai lần | Business operation ID |
| IN-19 | Event version 5 tới sau version 6 | Không ghi đè version 6 | Version/state |
| IN-20 | Event sequence bị thiếu một phần | Chờ/reconcile/quarantine theo policy | Gap detection |
| IN-21 | Consumer ghi DB xong nhưng chết trước ACK | Retry không tạo side effect trùng | Commit + dedupe |
| IN-22 | Producer crash sau DB commit trước broker publish | Outbox phát sau khi phục hồi | Outbox record/event |
| IN-23 | Transaction lỗi giữa update grade và audit | Rollback hoặc nhất quán theo contract | DB snapshot |
| IN-24 | Worker đọc dữ liệu đúng nhưng report trộn revision | Phát hiện/chặn publish | Snapshot/revision |
| IN-25 | Report có đúng row count nhưng sai tenant row | Không phát hành | Membership/scope check |
| IN-26 | Object CSV bị thay một byte sau khi publish | Detection hoặc từ chối theo policy | Digest/manifests |
| IN-27 | Attacker đổi file và digest cùng chỗ | Anchor/signed manifest phát hiện nếu trust model bảo vệ | Protected reference |
| IN-28 | Audit event bị sửa/xóa bởi principal thường | Bị chặn/phát hiện | Access/tamper test |
| IN-29 | Log hash chain bị tính lại với anchor tự sửa | Test phát hiện thiếu independent anchor | Threat model review |
| IN-30 | Deploy image khác digest đã duyệt | Không cho deploy | Artifact policy |
| IN-31 | Image được ký nhưng signer không được phép cho môi trường này | Từ chối theo trust policy | Issuer/scope |
| IN-32 | Backup có checksum đúng nhưng schema/row sai | Restore drill phát hiện | Invariant reconciliation |
| IN-33 | User biết `reportId` người khác | Không tải dữ liệu | Download PEP |
| IN-34 | Storage private lỗi, fallback public | Không xuất dữ liệu | IAM/object state |
| IN-35 | Cache quyền stale hoặc worker role bị thu hồi | Không ghi ngoài hợp đồng | Revalidation tests |
| IN-36 | Legacy API/GraphQL/CLI gọi raw DB write | Không bypass invariant/PEP | Entrypoint coverage |
| IN-37 | Event từ partner có rubricVersion sai | Không ghi score | Job/rubric check |
| IN-38 | Webhook body rất lớn/sai encoding | Có giới hạn và không tạo side effect | Input/resource test |
| IN-39 | DB role worker có quyền sửa điểm công bố không chủ đích | Quyền DB chặn | Runtime grants test |
| IN-40 | Khôi phục DB mà thiếu report/job metadata | Reconciliation phát hiện và xử lý theo kế hoạch | Recovery test |

### Các tiêu chí chứng minh

1. **Positive baseline:** một actor có quyền hợp lệ sửa đúng bản ghi, trong cùng môi trường mà negative tests chạy.
2. **Đúng rủi ro mục tiêu:** test sai chữ ký phải cố tình chỉ đổi chữ ký/body; test sai quyền phải có chứng cứ danh tính hợp lệ để đi tới PEP.
3. **Tài nguyên thật:** test cross-tenant dùng grade/report có thật, không chỉ ID không tồn tại.
4. **Side effect:** kiểm tra DB, version, audit, outbox, queue, storage và bytes trả về theo đường tương ứng.
5. **Async observability:** chờ consumer xử lý hoặc từ chối có bằng chứng, không suy từ việc queue đang trống.
6. **Phạm vi:** ghi phiên bản policy, workload identity, DB role, môi trường và phần chưa được kiểm chứng.

## 35. Ví dụ Jest/Vitest: negative tests cho điểm và webhook

Các helper dưới đây là **pseudocode của bộ test tích hợp**, không phải API thư viện có sẵn; cần fixture dựng hai tenant, data store, queue và signer test có kiểm soát.

```ts
describe("Integrity objective của grade và grading webhook", () => {
  let fx: IntegrityTestFixture;

  beforeEach(async () => {
    fx = await createIntegrityFixture({
      tenants: ["school-a", "school-b"],
      useRealPolicyAdapter: true,
      captureOutbox: true,
      captureStorage: true
    });
  });

  afterEach(async () => {
    await fx.cleanup();
  });

  it("teacher được phân công ghi DRAFT hợp lệ đúng một lần", async () => {
    const before = await fx.grades.get(fx.gradeA.id);
    const response = await fx.http.as(fx.assignedTeacherA)
      .updateDraftGrade(fx.gradeA.id, {
        nextScore: 91,
        expectedVersion: before.version
      });

    expect(response.status).toBe(204);
    const after = await fx.grades.get(fx.gradeA.id);
    expect(after.score).toBe(91);
    expect(after.version).toBe(before.version + 1);
    expect(await fx.audit.countUpdates(fx.gradeA.id)).toBe(1);
  });

  it("grade tồn tại ở tenant B không bị teacher A sửa", async () => {
    const before = await fx.snapshotAllSensitiveEffects();
    const res = await fx.http.as(fx.assignedTeacherA)
      .updateDraftGrade(fx.gradeB.id, {
        nextScore: 100,
        expectedVersion: fx.gradeB.version
      });

    expect([403, 404]).toContain(res.status);
    expect(await fx.snapshotAllSensitiveEffects()).toEqual(before);
  });

  it("hai ghi đồng thời cùng version không ghi đè âm thầm", async () => {
    const version = (await fx.grades.get(fx.gradeA.id)).version;
    const [a, b] = await Promise.all([
      fx.http.as(fx.assignedTeacherA).updateDraftGrade(
        fx.gradeA.id, { nextScore: 83, expectedVersion: version }
      ),
      fx.http.as(fx.assignedTeacherB).updateDraftGrade(
        fx.gradeA.id, { nextScore: 88, expectedVersion: version }
      )
    ]);

    expect([a.status, b.status].sort()).toEqual([204, 409]);
    expect((await fx.grades.get(fx.gradeA.id)).version)
      .toBe(version + 1);
  });

  it("webhook chữ ký đúng nhưng job của partner khác bị từ chối", async () => {
    const before = await fx.snapshotAllSensitiveEffects();
    const payload = fx.webhooks.makePayload({
      jobId: fx.jobOfPartnerB.id,
      submissionId: fx.jobOfPartnerB.submissionId,
      proposedScore: 100
    });
    const signed = await fx.webhooks.signAsTestPartnerA(payload);

    const response = await fx.webhooks.post(signed);
    await fx.workers.waitForDecisionOrImmediateReject(signed.eventId);

    expect([400, 403, 404, 409]).toContain(response.status);
    expect(await fx.snapshotAllSensitiveEffects()).toEqual(before);
  });

  it("cùng operation gửi lại không cộng điểm hai lần", async () => {
    const signed = await fx.webhooks.signAsAssignedPartner(
      fx.webhooks.validResultFor(fx.jobA)
    );
    await fx.webhooks.post(signed);
    await fx.workers.waitUntilProcessed(signed.eventId);
    const afterFirst = await fx.grades.get(fx.gradeA.id);

    await fx.webhooks.post(signed);
    await fx.workers.waitForDuplicateDecision(signed.eventId);
    const afterSecond = await fx.grades.get(fx.gradeA.id);

    expect(afterSecond.score).toBe(afterFirst.score);
    expect(afterSecond.version).toBe(afterFirst.version);
    expect(await fx.businessOperations.countFor(fx.jobA.id)).toBe(1);
  });

  it("sửa object sau publish bị phát hiện", async () => {
    const report = await fx.reports.createVerifiedFixture(fx.courseA);
    await fx.storage.corruptObjectInIsolatedTest(report.objectKey);

    const download = await fx.http.as(fx.assignedTeacherA)
      .downloadReport(report.id);

    expect(download.integrityVerified).toBe(false);
    expect(download.releasedSensitiveBytes).toBe(false);
  });
});
```

### Các điểm cần sửa khi biến thành test thật

- Hai người trong concurrency test phải **đều thực sự có quyền** trên grade đó; nếu B bị DENY từ đầu, test không chứng minh version conflict.
- Test wrong-partner job cần một job có thật của partner B, chữ ký test partner A hợp lệ và không bị từ chối vì lỗi format/transport khác.
- Với async webhook, response `202` có thể chỉ xác nhận message đã nhận; cần quan sát consumer decision và bảo đảm không có mutation ngoài scope. Danh sách status minh họa phải điều chỉnh theo API contract thực.
- `snapshotAllSensitiveEffects` phải bao gồm **những state được kỳ vọng giữ nguyên**; một audit event ghi nhận bị từ chối có thể vẫn được tạo hợp lệ. Không nên so toàn DB/log thô nếu audit denial là side effect mong đợi; thay bằng snapshot business-sensitive state.
- Test object corruption nên chạy trong storage cách ly; không sửa object production hoặc artifact mà người khác đang dùng.
- Không tin `integrityVerified` từ response như bằng chứng duy nhất nếu API có thể trả sai; test nên tự xác minh digest/manifests và byte release ở đúng datapath.

## 36. Fault injection: hệ thống giữ invariant khi một thành phần lỗi

| Fault có kiểm soát | Fallback nguy hiểm | Kỳ vọng |
| --- | --- | --- |
| PDP không phản hồi | `catch { return ALLOW }` | Không ghi điểm trái quyền |
| CSDL đọc resource lỗi | Dùng tenant từ body | Không tăng scope |
| DB mất kết nối sau một lệnh | Tiếp tục các bước còn lại không có trạng thái xác nhận | Rollback/retry/reconcile theo contract |
| Broker không nhận event | Phát event trước commit hoặc bỏ outbox | Ghi nguồn và outbox nhất quán |
| Consumer chết trước ACK | Áp lại điểm thưởng | Retry idempotent |
| Partner webhook timeout | Bỏ verify HMAC cho kịp xử lý | Từ chối hoặc defer |
| Key rotation sai | Tin mọi signature/issuer | Không mở trust set ngoài policy |
| Event cũ đến trễ | Overwrite revision mới | Version/state check |
| Policy cache stale | Tin `ALLOW` vĩnh viễn | Freshness theo chính sách |
| Storage checksum mismatch | Trả file chưa verify để khỏi lỗi UX | Quarantine/từ chối theo policy |
| Audit store tạm lỗi | Bỏ audit bắt buộc rồi publish | Đáp ứng hợp đồng audit/outbox, không im lặng |
| Backup restore thiếu relation | Bỏ constraint để phục hồi nhanh | Cách ly, reconcile và báo sự cố |
| Artifact signing service lỗi | Deploy image không xác minh | Chặn phát hành hoặc phương án đã phê duyệt |
| Quota/queue overload | Bỏ validation hoặc quyền để tăng tốc | Backpressure có giới hạn, không fail-open |

### Mục tiêu kiểm thử

Không nhất thiết mọi lỗi đều trả `403`. Một lỗi dependency có thể trả `503`, một version conflict là `409`, một payload sai schema là `400`. Yêu cầu cốt lõi là **đường lỗi không vô tình mở quyền hoặc tạo dữ liệu sai**, và hành vi retry/khôi phục có thể dự đoán.

### Lưu ý về kiểm thử an toàn

Chỉ inject lỗi trong hệ thống test/staging hoặc phạm vi được ủy quyền, dùng certificate/secret và dữ liệu giả. Một test có thể cố tình làm file report hỏng hoặc khiến worker crash; không áp dụng bừa vào môi trường nhiều người đang sử dụng.

## 37. Case study: tính toàn vẹn từ chấm bài đến công bố điểm

### 37.1. Bối cảnh

Nền tảng `School-A` và `School-B` dùng chung hạ tầng. Học viên nộp bài; đối tác chấm tự động gửi kết quả; worker ghi điểm nháp; giảng viên review, cán bộ công bố; báo cáo cuối kỳ được xuất dưới dạng CSV.

### 37.2. Kiến trúc ban đầu

```text
Browser:
  Gửi submissionId, tenantId, userId và file.

API:
  Chỉ validate JSON/role, ghi job không ràng buộc course owner.

Partner:
  Webhook có HMAC, nhưng worker chỉ kiểm tra MAC.

Queue:
  Có thể giao lại message; worker cộng bonus theo event.

Grade DB:
  UPDATE theo gradeId, không version/state predicate.

Publish:
  Ghi grade PUBLISHED rồi phát broker event rời transaction.

Export:
  Đọc từng trang không có snapshot/revision cố định.

Storage:
  Object CSV và checksum ở cùng vị trí, cùng quyền ghi.

Audit:
  Log nằm trong DB mà worker dùng quyền admin có thể sửa.
```

### 37.3. Điều gì có thể sai?

| Risk ID | Kịch bản | Integrity objective bị phá |
| --- | --- | --- |
| R-01 | Caller giả `tenantId` của School-B | Authorized modification / tenant scope |
| R-02 | Partner A gửi job của partner B | Business provenance/authorization |
| R-03 | Một event bị xử lý hai lần | Idempotency / uniqueness |
| R-04 | Event cũ đến sau event mới | Ordering / freshness |
| R-05 | Hai giảng viên cùng sửa điểm | Lost update / version consistency |
| R-06 | Publish grade chưa approved | State invariant |
| R-07 | Broker lỗi sau DB commit | Transaction/event consistency |
| R-08 | Report trộn revision | Completeness / snapshot consistency |
| R-09 | Report và digest cùng bị thay | Tamper detection/root of trust |
| R-10 | Worker xóa audit sau khi sửa sai | Audit integrity |
| R-11 | Restore bản đã có điểm sai | Recovery trust |
| R-12 | Build worker bị thay sau review | Supply-chain integrity |

### 37.4. Kiến trúc mục tiêu

```mermaid
flowchart TB
    USER["Student/Teacher: request"] --> API["API: authn, schema, PEP"]
    API --> J[("Job store có thẩm quyền")]
    J --> Q[("Queue: jobRef + eventId")]
    Q --> WORK["Worker: identity + state + dedup"]
    PARTNER["Partner"] -->|"TLS + MAC/signature"| WEB["Webhook: raw proof verify"]
    WEB -->|"Job/scope/rubric/PEP"| WORK
    WORK --> TX["DB transaction: version/tenant/state"]
    TX --> DB[("Grades + approval records")]
    TX --> OUT[("Outbox + audit")]
    OUT --> MQ[("Event publisher")]
    DB --> SNAP["Snapshot-aware export"]
    SNAP --> VERIFY["Reconcile + protected manifest"]
    VERIFY --> STORE[("Private report + immutable/versioned data")]
    USER --> DOWNLOAD["Download API: PEP + integrity verify"]
    DOWNLOAD --> STORE
```

### 37.5. Kiểm soát theo giai đoạn

**Nhận bài:** principal từ authentication, course/submission/tenant nạp từ nguồn có thẩm quyền; nội dung file được giới hạn kích thước/định dạng và lưu theo object version/digest khi cần; tạo job có scope.

**Chấm tự động:** xác minh nguồn webhook, chống replay, kiểm tra đối tác đúng job và rubric/version; result chỉ là **đề xuất điểm** nếu policy yêu cầu review.

**Ghi điểm:** worker xác thực workload, PEP theo job, DB conditional update theo tenant/state/version, operation idempotent, audit/outbox trong transaction.

**Phê duyệt/công bố:** action riêng, separation of duties khi phù hợp, chỉ chuyển trạng thái được phép, ghi revision; không để endpoint sửa nháp thay điểm đã công bố.

**Xuất/tải:** report dùng snapshot/version nhất quán, kiểm tra membership/row count/digest, manifest được bảo vệ độc lập, private storage và download authorization.

**Khôi phục:** backup/restore có drill, kiểm tra constraints, outbox và trạng thái công bố; correction workflow cho dữ liệu đã ảnh hưởng bên ngoài.

### 37.6. Risk–control–verification

| Rủi ro | Quyết định kiểm soát | Test chấp nhận |
| --- | --- | --- |
| Cross-tenant write | PEP + scoped DB constraints | Teacher A không sửa grade B thật |
| Signed wrong job | HMAC + job authorization | Partner A đúng MAC, sai job bị reject |
| Duplicate result | Business ID + atomic dedupe | Retry không nhân đôi score |
| Stale overwrite | Version/state predicate | Hai writer chỉ một commit |
| Partial event publish | Transactional outbox | Crash sau commit vẫn phát event đúng |
| Mixed snapshot report | Revision/watermark | Report không trộn version |
| Modified CSV | Protected manifest/digest | Sửa byte bị phát hiện |
| Audit tamper | Restricted audit + protected anchor | Sửa/xóa trái quyền bị chặn/phát hiện |
| Backup chứa data sai | Restore drill + invariant reconciliation | Phát hiện sai và không công bố nhầm |
| Artifact không được duyệt | Digest/provenance deployment gate | Không chạy image lạ |

### 37.7. Đánh đổi và rủi ro còn lại

- Conditional write/version có thể tăng số request conflict và cần UI xử lý.
- Outbox/consumer idempotency tăng lưu trữ và độ phức tạp vận hành.
- Bảo vệ manifest/audit anchor và kiểm tra report có thêm chi phí CPU/storage.
- Snapshot export có thể tăng áp lực DB hoặc yêu cầu dữ liệu materialized.
- Policy phân tán có thể có độ trễ thu hồi/consistency cần công bố.
- Credential của signer, DB admin hoặc CI nếu bị chiếm có thể làm giả một số bằng chứng; cần quản lý identity, least privilege, rotation, audit và nguồn tin độc lập.

**Mục tiêu là có đủ bằng chứng rằng dữ liệu được thay đổi đúng và có thể phát hiện/khôi phục khi sai**, chứ không phải khẳng định toàn hệ thống “không bao giờ sai”.

## 38. Mẫu ADR: Integrity objective cho dữ liệu điểm

Một quyết định kiến trúc nên mô tả **tài sản, bất biến, ranh giới tin cậy và bằng chứng**, thay vì chỉ viết “dùng SHA-256”.

```text
ADR ID: INTEGRITY-001
Title: Integrity objectives cho grade lifecycle và reports

Assets:
  Submissions, draft/published grades, grading jobs,
  review/approval, audit, exports, manifests và artifacts.

Threats:
  Cross-tenant write, mass assignment, wrong-job webhook,
  replay, duplicate, lost update, wrong ordering, partial commit,
  report tamper, audit tamper, restore wrong state, build drift.

Integrity objectives:
  INT-01: Chỉ actor/action/resource/tenant được phép mới ghi.
  INT-02: Điểm hợp lệ theo rubric và state machine.
  INT-03: Không lost update; version/state check atomic.
  INT-04: Một business operation không áp nhiều lần.
  INT-05: Partner result có nguồn, job và version đúng.
  INT-06: Publish/audit/outbox theo transaction contract.
  INT-07: Report đúng scope/snapshot và có manifest đáng tin.
  INT-08: Audit và backup phát hiện sai, hỗ trợ phục hồi.
  INT-09: Artifact chạy khớp bản review/phê duyệt.

Trust boundaries:
  Client -> API, API -> Queue, Partner -> Webhook,
  Worker -> DB, DB -> Export, Export -> Object storage,
  CI -> Registry -> Deployment.

Prevention:
  Server authn, PEP, strict schemas, domain invariants,
  DB constraints/grants, conditional writes, transactions,
  producer authorization, idempotency, artifact admission gate.

Detection:
  Protected digest/manifests, revision/gap checks,
  audit tamper evidence, data reconciliation, metrics.

Recovery:
  Verified backup/restore, quarantine, correction workflow,
  replay of authoritative events theo policy.

Failure:
  DENY/UNAVAILABLE/CONFLICT không tạo side effect trái quyền.
  Không tắt verification, bỏ invariant, dùng admin fallback,
  ghi report public hoặc bypass audit.

Verification:
  Positive baseline, cross-tenant, wrong job, duplicate/replay,
  concurrent writes, state transition, outbox crash,
  tampered object, bad artifact, restore drill, IAM/runtime.

Trade-offs:
  Extra checks, storage for dedup/outbox, conflict handling,
  transaction contention, reporting snapshot costs.

Residual risks:
  Privileged compromise, policy/rubric bug, imperfect replay
  consistency across stores, signed incorrect input, backup lag.

Owners:
  Grade domain, Backend, Platform, Security, Data/Operations.

Review triggers:
  New score rule, tenant flow, webhook provider, queue semantics,
  DB/schema, report format, IAM, CI signer, recovery plan.
```

## 39. Quy trình review integrity trước triển khai

1. **Liệt kê tài sản:** bản ghi, event, tệp, role, policy, audit, artifact triển khai.
2. **Chọn state đúng:** mô tả các invariant nghiệp vụ và quan hệ giữa bản ghi.
3. **Xác định actor và thay đổi hợp lệ:** ai được tạo/sửa/xóa/công bố theo action–resource–context?
4. **Vẽ đường đi:** mọi hop HTTP, queue, worker, partner, DB, storage, CI/CD và đường vận hành.
5. **Phân loại nguồn tin cậy:** trường nào do client tự khai, đâu là record/identity có thẩm quyền?
6. **Xác định nguy cơ sửa đổi:** unauthorized write, replay, reorder, stale, corruption, partial commit, artifact swap.
7. **Chọn prevention:** authn/authz, schema, domain, DB constraints, scoped grants, transaction, idempotency.
8. **Chọn authenticity/provenance controls:** TLS/HMAC/signature đúng ngữ cảnh và trust anchor.
9. **Định nghĩa freshness:** thời hạn, version, job state, cache/revocation và chấp nhận event trễ thế nào.
10. **Xử lý concurrency:** lost update, transaction isolation, conditional update, TOCTOU.
11. **Thiết kế detection:** protected manifest/checksum, audit, reconciliation và cảnh báo.
12. **Thiết kế recovery:** backup có kiểm chứng, correction workflow, khôi phục outbox/job state.
13. **Thiết kế fail-secure:** xác minh lỗi thì reject/defer/quarantine; không mở quyền cho “tạm chạy”.
14. **Viết positive/negative/fault tests:** gồm hai tenant thật, duplicate, race, tamper và partial crash.
15. **Kiểm tra runtime:** role DB, IAM, TLS, signer, storage, policy và actual datapath.
16. **Ghi ADR và người sở hữu:** những giả định, đánh đổi, phần không được bảo đảm và trigger review.

### Những câu hỏi cuối buổi review

> “Nếu tôi biết đúng ID của một bản ghi nhưng không có quyền sửa nó, đường nào còn cho tôi thay đổi dữ liệu?”

> “Nếu cùng event được gửi hai lần hoặc sai thứ tự, có thao tác nào được áp thêm hoặc đảo trạng thái không?”

> “Nếu báo cáo/manifest/audit cùng bị một workload đặc quyền sửa, hệ thống có bằng chứng độc lập để phát hiện không?”

> “Nếu DB commit xong mà broker hoặc worker crash, trạng thái và event có nhất quán sau phục hồi không?”

Nếu không trả lời và kiểm chứng được các câu hỏi trên, không nên xem integrity objective đã được hoàn tất chỉ vì có TLS, JWT hay checksum.

## 40. Bài tập thực hành: kiểm chứng integrity của hệ thống điểm

Hệ thống có hai tenant `School-A` và `School-B`. Giảng viên A có quyền sửa điểm nháp của lớp `Course-A1` nhưng không có quyền công bố điểm. Đối tác `Partner-P` được giao chấm một số job.

Thiết kế hiện tại:

```text
POST /grades/update:
  body = {actorId, tenantId, gradeId, score, isPublished}
  check role == teacher rồi UPDATE grades WHERE id = gradeId.

Webhook:
  verify HMAC nhưng không đối chiếu partner với job.
  mọi event mới đều cộng bonus vào grade.

Worker:
  xử lý at-least-once, không dedupe.

Publish:
  UPDATE grade state; gọi broker.publish riêng ngoài transaction.

Report:
  query từng trang, không có snapshotVersion.
  tệp CSV và checksum cùng bucket/cùng quyền ghi.

Admin:
  có quyền sửa grade/audit trực tiếp qua SQL.
```

### Yêu cầu

1. Viết **ít nhất tám integrity objectives** gắn asset, invariant, actor, scope và bằng chứng.
2. Chỉ ra các trust boundaries mà dữ liệu/authority bị chuyển sai nguồn.
3. Xác định nơi kiểm tra **validation, authorization, idempotency, concurrency và state machine**.
4. Đề xuất DB constraints, conditional update, transactional outbox và loại event ID/business operation ID cần dùng.
5. Giải thích vì sao HMAC đúng không cho phép Partner-P cập nhật mọi job.
6. Thiết kế kiểm chứng report snapshot, digest/manifest và quyền download.
7. Lập **hai positive tests và mười negative/fault tests**, gồm cross-tenant, duplicate, replay, race, publish trước approval, broker crash và tampered report.
8. Đề xuất một cách kiểm tra/khôi phục audit hoặc backup sau khi phát hiện sửa điểm trái phép.
9. Chọn hai rủi ro còn lại nếu signer hoặc DB admin bị chiếm và đề xuất kiểm soát giảm thiểu.

### Gợi ý lời giải

**Objectives:** (a) actor chỉ sửa grade thuộc course/tenant được phân công; (b) `score` theo thang/rubric; (c) state `PUBLISHED` chỉ đi từ `APPROVED` qua action riêng; (d) version không bị ghi đè; (e) một operation chỉ áp một lần; (f) webhook đúng partner/job/version; (g) event publish nhất quán với DB; (h) report khớp revision/scope; (i) audit có thể phát hiện sửa; (j) artifact/backup có nguồn tin cậy.

**Boundaries:** browser–API, API–DB, partner–webhook, queue–worker, use case–outbox/broker, DB–export, export–storage và admin/CI tới production. Caller không có quyền tự định nghĩa `actorId`, `tenantId` hoặc `isPublished` làm sự thật.

**Controls:** PEP gắn actor–action–resource, DTO allowlist, server-side rubric, domain state transition, DB `CHECK/FK/UNIQUE`, `UPDATE ... WHERE tenant_id AND state AND version`, operation ledger trong transaction, outbox, report revision/manifest, private storage và audit có anchor phù hợp.

**Positive tests:** giảng viên A được sửa grade nháp của Course-A1; partner đúng job gửi result hợp lệ được apply đúng một lần. **Negative/fault tests:** giảng viên A sửa grade School-B có thật; actor student sửa điểm; client gửi `isPublished=true`; score ngoài thang; partner đúng HMAC nhưng sai job; partner sai HMAC; webhook replay; hai event ID cùng business operation; hai writer cùng version; publish grade DRAFT; broker lỗi sau commit; report trộn revision; CSV bị đổi sau publish; worker DB principal cố xóa audit.

**Recovery:** xác định mốc đáng tin, cô lập job/tài khoản có nguy cơ, đối chiếu audit/backup/event có bảo vệ độc lập, phục hồi hoặc chạy correction có phê duyệt, kiểm chứng lại report đã phát. Không dùng checksum lấy từ cùng nơi bị chiếm để tự xác nhận dữ liệu hợp lệ.

## 41. Những ngộ nhận thường gặp

**“Integrity nghĩa là dữ liệu đã được mã hóa.”** Mã hóa bảo vệ bí mật; chỉ các cơ chế và policy cụ thể mới bảo vệ thay đổi trái phép và tính đúng.

**“SHA-256 hash chứng minh ai tạo dữ liệu.”** Hash không xác thực nguồn nếu digest không được bảo vệ/ràng buộc với authority.

**“Có HMAC/chữ ký đúng thì score chắc chắn đúng.”** Chữ ký bảo vệ nguồn/bytes theo trust policy, không chứng minh rubric, job, tenant hay quyền ghi.

**“mTLS cho phép mọi service nội bộ cập nhật dữ liệu.”** mTLS xác thực peer, còn quyền action/resource phải có PEP.

**“Validate schema là đủ.”** Giá trị đúng kiểu vẫn có thể thuộc sai tenant hoặc không hợp lệ trong state hiện tại.

**“Có JWT đúng chữ ký là dữ liệu ghi sẽ đúng.”** JWT không thay authorization theo resource, business invariant và concurrency.

**“Một transaction bảo đảm mọi microservice xử lý đúng một lần.”** Transaction có phạm vi; broker/worker bên ngoài cần outbox, idempotency và recovery.

**“Exactly-once của broker nghĩa là business operation đúng một lần.”** Phải hiểu phạm vi bảo đảm của broker và side effect ở DB/external API.

**“Retry là vô hại vì request giống hệt.”** Lệnh cộng/tăng/thu phí có thể áp nhiều lần nếu thiếu operation idempotency.

**“Message có HMAC đúng thì không thể replay.”** Một message nguyên byte có thể bị gửi lại; cần freshness/state/dedup.

**“Kiểm tra version ở UI ngăn lost update.”** Caller có thể gọi API trực tiếp; cần atomic condition ở DB hoặc nơi commit.

**“Grade đã được kiểm tra `DRAFT` ở bước đọc thì update chắc chắn hợp lệ.”** State có thể đổi trước ghi; phải đánh giá TOCTOU.

**“RLS theo tenant là đủ nếu service dùng DB admin.”** Privileged DB identity có thể bypass; setting tenant tùy ý không là bằng chứng thẩm quyền.

**“Checksum khớp với file `.sha256` cạnh bên tức là không bị tấn công.”** Nếu attacker sửa được cả file/digest, việc đối chiếu không có anchor độc lập.

**“Audit log chỉ cần lưu trong bảng để không thể bị sửa.”** Quyền ghi/xóa, retention và tamper evidence phải được thiết kế; người có quyền cao có thể can thiệp.

**“Backup mới nhất chắc chắn là bản đúng.”** Backup có thể chứa trạng thái đã bị hỏng; cần restore drill và reconciliation.

**“Artifact ký hợp lệ là mã an toàn.”** Signer có thể ký mã độc nếu nguồn build/pipeline bị chiếm; provenance và review vẫn cần.

**“HTTP `403` là bằng chứng không bị sửa dữ liệu.”** Side effect có thể xảy ra trước lúc trả lỗi; phải đo trạng thái sau request.

**“Report có đúng số dòng là integrity đủ.”** Có thể vẫn có hàng sai tenant, trùng hoặc trộn revision.

**“Thêm nhiều hash và chữ ký vào mọi field là giải pháp tối ưu.”** Phải bắt đầu từ objective/risk/trust anchor; tăng cơ chế vô ích có thể làm hệ thống khó kiểm soát hơn.

## 42. Checklist review Integrity objective trong thiết kế

- [ ] Có danh sách asset cần bảo vệ: grade, submission, policy, job, report, audit, artifact và backup?
- [ ] Mỗi asset có owner và định nghĩa trạng thái “đúng” cụ thể?
- [ ] Integrity objective có actor, action, resource, scope, invariant và bằng chứng?
- [ ] Đã phân biệt confidentiality, availability và integrity?
- [ ] Đã phân biệt cryptographic integrity với business/semantic integrity?
- [ ] Đã vẽ trust boundaries và nguồn dữ liệu có thẩm quyền qua từng hop?
- [ ] Client tự khai không thể đặt role, tenant, owner, approval hoặc state có thẩm quyền?
- [ ] HTTP/queue/webhook/import có schema/size/encoding validation ở server?
- [ ] Có PEP kiểm tra đúng actor–action–resource–context trước mọi thay đổi nhạy cảm?
- [ ] Có phân biệt service/workload identity với quyền end-user/job?
- [ ] Domain model giữ những state transitions và value invariants quan trọng?
- [ ] DB có CHECK/NOT NULL/UNIQUE/FK phù hợp với data model?
- [ ] DB grants/RLS theo workload được xác minh ở runtime, không test bằng admin?
- [ ] Không dựa vào session tenant variable do một principal đối kháng tự sửa được?
- [ ] Conditional UPDATE bảo vệ tenant, state và version tại điểm ghi?
- [ ] Đã đánh giá race/TOCTOU giữa permission check và commit?
- [ ] Transaction bao phủ những bước bắt buộc phải nguyên tử trong cùng DB?
- [ ] Nếu dùng event, đã định nghĩa transactional outbox hoặc giải pháp nhất quán phù hợp?
- [ ] Consumer chịu được retry/duplicate sau crash trước ACK?
- [ ] Business operation ID khác event delivery ID khi cần?
- [ ] Replay cũ không ghi đè revision mới, dù MAC/signature hợp lệ?
- [ ] Event ordering, gap và reconciliation được định nghĩa theo partition/resource?
- [ ] Webhook xác minh nguồn **và** job/partner/tenant/rubric/state?
- [ ] HMAC/signature kiểm tra đúng bytes/trust anchor/key rotation theo giao thức?
- [ ] Hash/checksum có digest đối chiếu được bảo vệ khỏi sửa cùng dữ liệu?
- [ ] TLS có xác minh peer đúng ở các hop có dữ liệu nhạy cảm?
- [ ] Report export có revision/snapshot và scope nhất quán?
- [ ] Report manifest có object digest, version, nguồn và quyền bảo vệ?
- [ ] Download có object-level authorization, không tin report ID tự đủ quyền?
- [ ] Audit có mục tiêu completeness/accuracy/tamper evidence và retention rõ?
- [ ] Nếu dùng hash chain, có anchor/trust root được bảo vệ độc lập?
- [ ] Backup có kiểm chứng, restore drill và reconciliation business invariants?
- [ ] Pipeline có nguồn build, artifact digest, signing/provenance và deployment gate?
- [ ] `DENY/UNAVAILABLE/CONFLICT` không mở quyền hoặc tạo side effect trái quy tắc?
- [ ] Không fallback sang DB admin, public storage, bỏ MAC hoặc bỏ validation khi lỗi?
- [ ] Có positive tests cho thao tác hợp lệ và negative tests với resource thật tenant khác?
- [ ] Có test duplicate/replay/reorder, wrong-job signature, two-writer race và crash giữa transaction?
- [ ] Có test tampered report, bad manifest, audit tamper, restore và bad artifact?
- [ ] Negative/fault tests đo DB, job, outbox, queue, report, object và trạng thái audit liên quan?
- [ ] Có phân biệt event audit hợp lệ của yêu cầu bị từ chối với side effect nghiệp vụ bị cấm?
- [ ] Đã kiểm tra bằng identity/role/config và datapath thực tế, không chỉ mock?
- [ ] Có ADR, owner, mức tác động, trade-off, residual risk và trigger review?

## 43. Điểm cần ghi nhớ

**Integrity objective trong thiết kế** không chỉ là yêu cầu “dữ liệu không bị sửa” hoặc “mọi tệp có hash”. Đó là tập điều kiện cụ thể bảo đảm **chỉ thay đổi được phép và đúng quy tắc** được chấp nhận; các quyết định và dữ liệu giữ **nguồn gốc, độ mới, thứ tự, tính nhất quán và khả năng kiểm chứng** theo mức rủi ro của hệ thống. Hash/HMAC/chữ ký/TLS giúp bảo vệ byte và nguồn trong những phạm vi khác nhau, nhưng không thay thế **authorization theo actor–action–resource**, schema/domain invariant, DB constraints, transaction, concurrency control hay idempotency. Audit, manifest, reconciliation và backup bổ sung khả năng phát hiện và phục hồi. Thiết kế đạt yêu cầu khi mọi trust boundary và đường ghi quan trọng có **hợp đồng có thể kiểm thử**, lỗi được xử lý theo hướng bảo vệ hệ thống, và negative/fault tests chứng minh dữ liệu **không bị thay đổi trái quyền, nhân đôi, ghi đè hoặc công bố sai** ngay cả khi một thành phần bị lỗi hoặc thông điệp đến không như kỳ vọng.
