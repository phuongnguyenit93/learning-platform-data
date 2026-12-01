# Third-party retention

## 1. Tình huống mở đầu: dữ liệu đã xóa nội bộ nhưng vẫn tồn tại ở nhà cung cấp

Một nền tảng học tập dùng nhiều dịch vụ ngoài để vận hành:

- **Email delivery provider** nhận địa chỉ email, mã mẫu thông báo và trạng thái gửi.
- **Assessment vendor** xử lý kết quả đánh giá, nhận `learner_ref`, bài làm và điểm để tính chứng chỉ.
- **Analytics SaaS** nhận sự kiện học tập để đo mức hoàn thành.
- **Object storage/backup provider** giữ tài liệu, exports và snapshots.
- **AI provider** nhận một phần nội dung hỗ trợ để hỗ trợ phân loại yêu cầu, tùy cấu hình dịch vụ/hợp đồng.

Khi học viên yêu cầu xóa dữ liệu liên hệ không còn cần thiết, đội backend thực hiện:

```sql
UPDATE learning.learner_profile
SET optional_phone = NULL
WHERE tenant_ref = :verified_tenant_ref
  AND learner_ref = :authorized_learner_ref;
```

Đây là thay đổi trạng thái **ở một bảng nguồn**, không phải bằng chứng mọi bản sao đã bị xóa. Email delivery provider có thể giữ recipient trong contact list và delivery logs; analytics SaaS có bảng events chứa stable user token; assessment vendor có PDF/CSV exports; một subprocessor lưu backups; một webhook retry queue giữ payload cũ; và hợp đồng với một vendor khác cho phép giữ audit records thêm một khoảng thời gian có căn cứ.

Sự cố không nằm ở SQL sai. Vấn đề là **vòng đời dữ liệu vượt qua ranh giới tổ chức nhưng quy trình retention chỉ theo dõi database nội bộ**.

**Third-party retention** là quản trị việc **thu thập, lưu giữ, giới hạn mục đích, thời hạn, xóa/ẩn danh, bảo quản có căn cứ và xác minh trạng thái dữ liệu** khi dữ liệu của tổ chức được chuyển đến hoặc do đối tác/nhà cung cấp/bên xử lý phụ nắm giữ. Trọng tâm không chỉ là điều khoản “vendor shall delete data” mà là liên kết chính sách với hệ thống thực tế, data lineage, hợp đồng, API, backups, subprocessors, quyền truy cập và bằng chứng.

Bài thuộc chương **Third-party** của module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`: thiết kế chính sách phân loại, tối thiểu hóa dữ liệu từ kiểm kê/gắn nhãn đến mục đích/phạm vi chia sẻ, masking, hạn chế thu thập, retention, xóa và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn vòng đời. Ở đây, third-party retention là **điểm nối giữa data minimization, sharing controls, data-processing agreements và deletion verification**.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt data controller, processor/service provider, independent controller, joint-controller scenario và subprocessor theo vai trò **thực tế** trong từng hoạt động xử lý, không suy từ tên vendor.
2. Thiết kế inventory dữ liệu đi ra ngoài với categories, purpose, data subjects, recipients, region, access paths, copies, backups và subprocessors.
3. Phân biệt **retention duration, trigger, legal/policy basis, active use, archive, backup purge, deletion SLA, attestation và verification**.
4. Xây policy tối thiểu hóa trước khi chuyển giao và kiểm soát onward transfers.
5. Định nghĩa hợp đồng/DPA và đánh giá vendor capabilities thay vì phụ thuộc lời cam kết chung chung.
6. Thiết kế retention clock có phiên bản, holds/exceptions, purpose expiry, contract termination và data subject request orchestration.
7. Kiểm soát vendor SaaS APIs, event/webhook payloads, logs, subprocessor caches, backups, exports, AI training/retention options.
8. Triển khai ví dụ SQL, YAML, Java/Spring Boot, scheduled disposition, retry/idempotency và evidence không chứa PII.
9. Đánh giá case studies, positive/negative tests, vendor incident workflow, monitoring, metrics và checklist.

## 2. Third party và phạm vi trách nhiệm xử lý

### 2.1. Không phải mọi “bên thứ ba” có cùng tư cách

| Vai trò theo ngữ cảnh | Đặc điểm nghiệp vụ | Hệ quả với retention |
| --- | --- | --- |
| **Tổ chức quyết định mục đích/cách xử lý** | Xác định vì sao/như thế nào dữ liệu được dùng | Cần có chính sách, governance và giám sát recipient phù hợp |
| **Processor/service provider** | Xử lý thay mặt bên giao dữ liệu theo instructions và điều khoản áp dụng | Có thể ràng buộc retention/deletion, subprocessors, hỗ trợ yêu cầu và evidence |
| **Subprocessor** | Nhà cung cấp do processor sử dụng để thực hiện một phần xử lý | Cần quản trị chain, thông báo/phê duyệt khi áp dụng và điều khoản downstream |
| **Independent controller** | Tự quyết một số mục đích/cách xử lý theo vai trò thực tế | Không thể giả định một API delete từ bên gửi bao phủ mọi nghĩa vụ giữ/xóa độc lập |
| **Joint controllers / cùng quyết định** | Các bên cùng tham gia xác định mục đích/cách xử lý trong hoạt động cụ thể | Cần phân định trách nhiệm và dữ liệu giữa các bên |
| **Data recipient/vendor kỹ thuật** | Nhận dữ liệu qua API, file, messaging hoặc support portal | Cần inventory thực tế; tên dịch vụ không xác định vai trò pháp lý |

Các thuật ngữ và nghĩa vụ chính xác phụ thuộc quy định pháp luật, hợp đồng và hoạt động xử lý. **Một vendor có thể đóng nhiều vai trò cho các tập dữ liệu hoặc mục đích khác nhau.** Không tự gán “mọi SaaS là processor”, cũng không coi contract label là quyết định pháp lý cuối cùng.

### 2.2. Ví dụ trong learning platform

Email vendor có thể được thuê để gửi thông báo tài khoản theo instructions; một payment provider có thể có nghĩa vụ giữ giao dịch theo luật/quy định áp dụng; một vendor analytics có thể xử lý thay mặt tổ chức hoặc sử dụng một số thông tin theo mục đích được định nghĩa riêng. Cần xem **purpose và data flow cụ thể**.

### 2.3. Shared responsibility không phải chia đều trách nhiệm

Tổ chức chủ hệ thống có thể cần yêu cầu vendor xóa một trường; vendor phải vận hành controls tương ứng nếu nghĩa vụ áp dụng; subprocessor phải nhận các yêu cầu phù hợp. Trách nhiệm vẫn phải được chứng minh bằng **contract, workflow và evidence**, không phải câu “vendor lo rồi”.

### 2.4. Onward transfer

Nếu vendor A chuyển data đến vendor B để xử lý email metrics hoặc lưu backups, một bản gốc ở A được xóa không chứng minh bản tại B đã được xử lý. Contract cần điều kiện onward transfer/subprocessing, danh sách recipients, địa điểm, retention, notification/change management và deletion support khi phù hợp.

### 2.5. Các đường chuyển dữ liệu

```mermaid
flowchart LR
    APP["Learning platform"]
    EMAIL["Notification provider"]
    GRADE["Assessment vendor"]
    ANALYTICS["Analytics SaaS"]
    STORAGE["Cloud storage/backup"]
    SUB["Subprocessors / managed logs"]
    USERS["Learners/instructors"]
    APP --> EMAIL
    APP --> GRADE
    APP --> ANALYTICS
    APP --> STORAGE
    EMAIL --> SUB
    ANALYTICS --> SUB
    GRADE --> STORAGE
    USERS --> APP
```

Mũi tên chỉ khả năng luồng trong ví dụ, không khẳng định mọi vendor thực tế đều dùng chain này. Cần đối chiếu với tài liệu/thực tế triển khai theo permission.

### 2.6. “Do chúng ta thu thập” khác “do chúng ta kiểm soát được”

Một partner có thể nhận data hợp lệ nhưng không cung cấp API xóa record đơn lẻ. Điều đó ảnh hưởng lựa chọn vendor, minimization trước transfer, contract, retention capability, deadline, incident handling và kiến trúc lưu trữ. Không thiết kế quy trình chỉ với assumption “mọi vendor DELETE theo subject ID được”.

### 2.7. Thay vendor và đổi vai trò

Contract renewal, chuyển nhà cung cấp hoặc thay purpose dùng data là retention event. Trước khi migration cần phân biệt copy cho migration, old-provider disposition, new-provider purpose, overlap/dual-run window và termination verification. Không để legacy SaaS account giữ dữ liệu vô thời hạn sau cutover.

### 2.8. Không giới hạn ở nhà cung cấp SaaS

Third parties có thể là nhà tích hợp API, outsourcing support, trường học đối tác, nhà cung cấp vận chuyển tài liệu, contractors, freelancer, subprocessor, external AI tool, nhà nghiên cứu nhận extract. **Mọi recipient giữ dữ liệu** đều cần nằm trong phạm vi nếu có retention obligation liên quan.

## 3. Các mốc thời gian không nên đánh đồng

### 3.1. Thuật ngữ cốt lõi

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Collection/transfer time** | Lần dữ liệu tới vendor | API event delivered |
| **Purpose expiry** | Mục đích cụ thể không còn cần | Campaign completed |
| **Retention start trigger** | Mốc bắt đầu tính duration | Case closure, contract end |
| **Retention expiry** | Hết thời hạn giữ theo policy tại thời điểm áp dụng | `expires_at` |
| **Processing cessation** | Dừng sử dụng tích cực | Recipient unsubscribed |
| **Deletion initiation** | Gửi/nhận yêu cầu disposition | Vendor delete request created |
| **Vendor execution acknowledged** | Vendor xác nhận hành động | API/ticket returned accepted/completed |
| **Verification time** | Kiểm tra postcondition trong scope | Vendor object no longer retrievable |
| **Backup expiration** | Bản sao có vòng đời tách | Snapshot cycle ended |
| **Legal/preservation hold** | Dừng một số thao tác xóa theo authority | Dispute evidence scoped hold |
| **Contract termination** | Chấm dứt quan hệ hợp đồng | Offboard provider |
| **Access revoke** | Ngăn quyền đọc/chia sẻ tiếp | Credential/link disabled |

**API trả HTTP 202** có thể chỉ là “accepted for processing”, không chứng minh đã xóa, càng không chứng minh backup purge. **Ngừng sử dụng** cũng khác xóa vật lý. Mỗi stage cần timestamp/status riêng.

### 3.2. Trigger quan trọng hơn một con số

Policy “giữ 90 ngày” chưa đầy đủ nếu không biết tính từ **khi nào**: lúc event được tạo, gửi, vendor nhận, learner rút consent (nếu applicable), case đóng, hợp đồng chấm dứt hay preservation hold được giải tỏa. Những mốc này khác nhau trong retry/restore/migration.

### 3.3. Không tự đặt thời hạn pháp lý

Bài dùng các durations minh họa để giải thích thiết kế; **không khẳng định một quốc gia/ngành phải giữ hoặc xóa dữ liệu trong một số ngày cố định**. Thời hạn thực tế do luật/quy định, nghĩa vụ hợp đồng, data owner và mục đích cụ thể quyết định; có thể khác theo data category, region và vai trò xử lý.

### 3.4. Retention không được “cứ kéo dài khi vendor nhận lại”

Một message được retry hoặc warehouse resync cùng bản ghi cũ không mặc nhiên tạo retention clock mới. Nên định nghĩa stable original-event/purpose trigger và idempotency; nếu trigger hợp lệ thật sự thay đổi, ghi rule/version/authority rõ.

### 3.5. Time zone và calendar arithmetic

Dùng timestamp có time zone rõ (thường UTC để phối hợp API), xác định precision, calendar durations vs exact elapsed periods, leap day/time-zone changes và SLA clock. Một policy “xóa sau ngày kết thúc hợp đồng” cần xác định giờ, địa phương, ngày làm việc nếu có và grace period có căn cứ, không dựa vào server local timezone mơ hồ.

### 3.6. Processing vs backup copies

Vendor có thể xóa live dataset ngay nhưng backup immutable chỉ hết hạn theo vòng đời. Contract nên xác định cách ngăn active use, lịch backup expiry, restore reconciliation và exceptions; không cho vendor nói “đã xóa” một cách mơ hồ nếu còn giữ recoverable backups.

### 3.7. Retention vs access to historical logs

Delivery logs, request IDs, billing records, security audit events có thể thuộc mục đích/thời hạn khác với email recipient list hoặc nội dung body. Phải hạn lưu raw payload nếu metadata đủ; không cố xóa audit bắt buộc nếu có nghĩa vụ hợp lệ, cũng không giữ raw PII vô hạn vì “audit”.

### 3.8. Data accuracy/correction

Retained data sai (ví dụ điểm đã sửa) có thể cần correction propagation hoặc ngăn sử dụng version cũ. Retention compliance không đủ khi vendor lưu sai trạng thái trong analytics/report; data quality và lifecycle phải liên kết.

## 4. Data minimization trước khi chuyển cho third party

### 4.1. Câu hỏi đầu tiên là có cần chuyển không?

Nếu notification vendor chỉ cần email để gửi một thông báo, không chuyển điểm, ngày sinh, ghi chú hỗ trợ và identity document ref. Nếu analytics chỉ cần cohort completion count, không gửi từng learner record rồi mong vendor aggregate sau.

### 4.2. Purpose–data matrix

| Vendor use case | Dữ liệu tối thiểu có thể cần | Nên loại khỏi payload |
| --- | --- | --- |
| Gửi thông báo tài khoản | Scoped recipient/contact, template ID, locale nếu cần | Grades, health/support notes, documents |
| Xác minh chứng chỉ có authority | CertificateRef/approved claims | Full transcript, account credential |
| Thống kê hoàn thành | Approved aggregates, course group/time bucket | Raw learner names/emails |
| Tính kết quả assessment | Authorized answer/attempt refs, rubric cần thiết | Billing/support history |
| Hỗ trợ lỗi kỹ thuật | Safe reasonCode, requestRef, bounded traces | Full HTTP request body/DB dump |
| AI phân loại support case | Approved minimized text/redacted features | Auth tokens, attachments không cần, extra PII |
| Cloud backup | Explicit asset/data scope và retention | Unneeded replicas/caches |

Đây là ví dụ; **required field** phải được business owner và privacy/security owner đánh giá theo vendor capabilities và purpose thực.

### 4.3. Field projection ở source

```java
// Anti-pattern: serialize entity đầy đủ sang vendor.
vendorClient.sendNotification(learnerProfileEntity);
```

Thay bằng DTO riêng, explicit mapper, trusted purpose/actor/resource context và kiểm output:

```java
package com.example.learning.partner;

public record NotificationDispatchV2(
        String dispatchRef,
        String approvedRecipientRef,
        String templateRef,
        String locale
) {}
```

Nếu vendor cần raw address tại boundary gửi, dùng purpose-bound contact lookup/secured channel trong scope phù hợp; không gửi full profile cho cả analytics và notification để tiện code.

### 4.4. Pseudonyms vẫn có thể linkable

`SHA-256(email)` hoặc stable opaque `learnerRef` không tự anonymous: có thể dictionary attack, cross-event linkage hoặc mapping trong một hệ thống khác. Keyed HMAC/tokenization có thể giảm rủi ro trong một threat model, nhưng output vẫn có thể cần classification/retention/rights.

### 4.5. Aggregation và small cells

`COUNT(DISTINCT learner_ref)` per course có thể làm giảm raw records chuyển đi, nhưng một nhóm một người hoặc nhiều báo cáo chồng lấn có thể tiết lộ thuộc tính. Cần disclosure assessment, suppression/aggregation/DP đúng kỹ thuật nếu phù hợp; không chỉ đặt tên report “anonymous”.

### 4.6. Free text và attachments

Support chat, survey free text, PDF, video, OCR và JSON blobs có thể chứa thông tin ngoài ý định. Dùng allowlist, restricted preprocessing, redaction có kiểm và human review khi cần; nếu vendor chỉ cần mã lỗi, không chuyển full support narrative.

### 4.7. Vendor logs và retry queues là recipients

Ngay cả payload tối thiểu vẫn có thể vào vendor HTTP logs, message retries, monitoring, DLQ, support tickets và backups. Đánh giá chúng trong data transfer và retention inventory, không chỉ primary vendor database.

### 4.8. Hạn retention bằng cách không gửi dữ liệu

Cách giảm khó khăn deletion downstream hiệu quả nhất thường là **không gửi fields không cần ngay từ đầu**. Projection/restricted purpose APIs tốt hơn xây workflow xóa hàng trăm bản sao do full payload share.

## 5. Third-party data inventory và lineage

### 5.1. Inventory không dừng ở danh sách hợp đồng

Một vendor record cần liên kết tới:

- Legal entity/service/product/API endpoint.
- Purpose, processing role, contract/DPA/terms version.
- Data owner, security/privacy reviewer.
- Categories/classification, data subject population, tenants/regions.
- Transfer methods/field sets, source/output schema versions.
- Storage regions, subprocessors và allowed onward transfers.
- Active tables, logs, backups, caches, exports, support systems.
- Retention policy refs, triggers và holds/exceptions.
- Data subject request/delete/return capability và verification mechanism.
- Credential/role/recipient access, offboarding procedure.

### 5.2. Dataflow minh họa

```mermaid
flowchart TD
    SRC[("learner_profile / learning_events")]
    FILTER["Purpose-bound projection"]
    E["Notification provider"]
    A["Analytics SaaS"]
    B["Assessment provider"]
    ELOG[("Delivery logs / contact list")]
    AL[("Events / derived reports")]
    BOUT[("Grading exports / files")]
    SP["Vendor subprocessors / backup"]
    SRC --> FILTER
    FILTER --> E --> ELOG
    FILTER --> A --> AL
    FILTER --> B --> BOUT
    E --> SP
    A --> SP
    B --> SP
```

Đây là đồ hình nghiệp vụ minh họa. Muốn sử dụng thực tế phải xác định lineage từng field, copy, event version, retention owner và quyền truy cập.

### 5.3. Stable subject reference

Trong nội bộ có thể dùng `subjectRef` để điều phối deletion, nhưng không dùng raw email/national ID làm khóa correlation qua các vendors. Token mapping phải được bảo vệ, versioned và có lifecycle. Stable pseudonym vẫn là dữ liệu có thể linkable; không công bố token registry.

### 5.4. Data product lineage

Một `riskScore` do vendor AI tính từ support notes vẫn có thể nhạy cảm; phải ghi source/purpose/model version, output/store/retention và mapping với người học. Deletion của input không tự chứng minh derived output hoặc training artifacts đã được xử lý.

### 5.5. Subprocessor chain

Catalog cần ghi chain vendor A → subprocessor B → storage C ở mức có bằng chứng. Một vendor có thể chỉ công bố nhóm subprocessors chứ không chi tiết dữ liệu từng nơi; đó là **coverage limitation** cần contract/capability review, không tự điền giả dữ liệu.

### 5.6. Historical recipients

Khi đã ngừng dùng vendor cũ, records/exports có thể còn ở đó. Inventory không chỉ xem active integrations; phải có offboarded vendor inventory, legacy retention obligations và deletion evidence, nếu không historical transfer biến mất khỏi dashboard.

### 5.7. Data residency không phải retention

Vendor lưu dữ liệu tại region được duyệt vẫn có thể giữ quá hạn; vendor nói “xóa tự động” nhưng backup chuyển vùng cũng cần review. Region, access, contract và deletion là nhiều control dimensions độc lập.

### 5.8. Inventory completeness

Nếu thiếu observability đối với email vendor log store, không ghi “0 records retained”; ghi `UNKNOWN_VENDOR_STORE`, owner và review date. Metrics phải phân biệt known stores với unobservable copies.

## 6. Retention matrix theo mục đích, loại dữ liệu và recipient

### 6.1. Ma trận minh họa

| Data product | Recipient | Purpose | Trigger | Disposition/kiểm tra |
| --- | --- | --- | --- | --- |
| Notification contact | Email vendor | Gửi account message | Gửi xong / subscription ended theo policy | Xóa list/campaign copy, logs theo policy riêng |
| Delivery status | Email vendor | Retry/support, evidence | Delivery event hoặc case closure | Retain minimal metadata, expire detail |
| Assessment submission | Grading vendor | Chấm bài theo contract | Grading final/appeal window kết thúc | Delete raw attempts/attachments, evidence |
| Certificate reference | Certificate partner | Verify valid certificate | Certificate expiry/revocation/context | Revoke shared access, xử lý claims/storage |
| Product event | Analytics SaaS | Usage aggregate | Event timestamp/purpose expiry | Delete per-subject events hoặc approved aggregate transformation |
| Support excerpt | AI provider | Approved triage | Case closure/processing completion | Delete input/output/history theo capability/contract |
| Backup copy | Storage subprocessor | Disaster recovery | Snapshot creation/lifecycle | Backup expiration + restore controls |
| Legal/security evidence | Relevant party | Preservation có căn cứ | Hold release / obligation event | Restricted retention, review, not routine reuse |

Không gắn durations như quy định thật vào bảng mẫu. Đơn vị xử lý có thể là field, record, case, campaign, topic partition, file hoặc data product, nên mỗi dòng phải xác định **unit of retention** và semantics.

### 6.2. Retention tối thiểu là theo nhu cầu hợp lệ

Một vendor cung cấp chính sách “tối đa 24 tháng” không có nghĩa tổ chức cần giữ 24 tháng. Nếu mục đích hoàn tất sớm, chọn duration ngắn hơn khi contract/capability cho phép; nếu có nghĩa vụ giữ lâu hơn, ghi basis và giới hạn active uses.

### 6.3. Mức hạt “xóa một người” có thể không đủ

Một support ticket chứa ghi chú về **hai** người; một report group gồm nhiều learners; một attachment có nội dung liên quan bên thứ ba. Nếu nhận deletion request từ một subject, cần scope/rights assessment để tránh xóa dữ liệu người khác hoặc giữ PII không có căn cứ. Vendor capability phải phù hợp record/field/redaction cần thiết.

### 6.4. Event time khác vendor ingest time

Analytics events có `occurred_at` và `ingested_at`; retry có thể làm ingest muộn. Policy tính retention từ event timestamp thì ingest muộn không tự cho thêm duration, nhưng cần late-arrival handling và clock trust. Nếu duration tính theo collection time, ghi rõ và đánh giá có phù hợp purpose.

### 6.5. Versioning

```yaml
third_party_retention_policy:
  policy_ref: third-party-retention-v4
  purpose_ref: ACCOUNT_NOTIFICATION
  recipient_ref: notification-vendor-A
  data_categories: [PII_CONTACT, DELIVERY_METADATA]
  trigger: PURPOSE_COMPLETED
  active_processing_end_condition: NOTIFICATION_WORK_COMPLETED
  duration_rule_ref: CONTRACT_APPROVED_DURATION
  delete_action_ref: VENDOR_CONTACT_DISPOSITION
  verification_rule_ref: CONTACT_NOT_RETRIEVABLE_IN_APPROVED_SCOPE
  backup_rule_ref: VENDOR_BACKUP_LIFECYCLE-v2
  legal_hold_rule_ref: HOLD_SCOPE_EVALUATION
  owner_ref: learner-data-steward
  effective_from: "2026-01-01T00:00:00Z"
  review_state: APPROVED_FOR_DEFINED_SCOPE
```

YAML chỉ minh họa catalog/retention policy, không tự được vendor thực thi. `CONTRACT_APPROVED_DURATION` trỏ tới value/version được phê duyệt, không tự định nghĩa một số ngày.

### 6.6. Output transformations

Nếu vendor chỉ giữ approved aggregate đã được đánh giá disclosure, một số raw records có thể hết purpose trước. Không hạ classification/retention của stable token, embeddings hoặc rare-cohort report chỉ vì đã có transform.

### 6.7. Incompatible vendor retention

Vendor có minimum/mandatory retention vượt policy business của tổ chức. Các khả năng:

- Không chuyển data category đó.
- Dùng provider khác hoặc self-hosted option.
- Chuyển only aggregated/pseudonymized/minimized data sau assessment.
- Đàm phán term/capability.
- Có legal/contract review nếu độc lập phải giữ dữ liệu.
- Chặn integration đến khi risk/authority được giải quyết.

Không ghi “policy=30 days” nếu vendor thực tế chỉ có account-level deletion cuối hợp đồng hoặc không hỗ trợ verify.

### 6.8. Policy efficacy

Một dòng catalog hoàn hảo vẫn chưa đủ khi HTTP SDK gửi raw learner profile, vendor log plaintext hoặc data subject mapping sai. Cần kiểm actual payloads, vendor controls, retention jobs và evidence, không chỉ policy documentation.

## 7. Hợp đồng và Data Processing Agreement (DPA)

### 7.1. DPA là kiểm soát quản trị, không là lệnh xóa

DPA hoặc hợp đồng xử lý dữ liệu mô tả quyền/nghĩa vụ phù hợp với vai trò và pháp luật áp dụng. Để thực thi third-party retention, điều khoản cần đủ cụ thể về categories, purpose, instructions, security, subprocessors, retention/return/deletion, incident support, audit/evidence và termination. Không có DPA mẫu nào tự đáp ứng mọi loại vendor/luật.

### 7.2. Những điều khoản cần hỏi rõ

| Nhóm | Câu hỏi kiểm soát |
| --- | --- |
| Purpose | Vendor được dùng data cho mục đích nào? Có dùng product improvement/training không? |
| Data inventory | Các fields/attachments/derived data nào nhận? |
| Retention | Bắt đầu lúc nào, theo loại dữ liệu gì, tối đa bao lâu? |
| Active vs archival | Khi nào ngừng sử dụng? Backups/logs giữ đến khi nào? |
| Return/delete | Khi chấm dứt có lựa chọn trả lại/xóa/ẩn danh nào? |
| Timelines | Yêu cầu được acknowledge, execute, verify theo SLA nào? |
| Subprocessors | Ai nhận onward transfer, đổi subprocessor được thông báo/chấp thuận thế nào? |
| Evidence | Report, API status, audit, certification hoặc independent audit scope nào? |
| Deletion exceptions | Security/legal hold và regulatory preservation được xử lý thế nào? |
| Incidents | Notify/support investigation, log access và remediation ra sao? |
| Data subjects | Cơ chế hỗ trợ requests/correction/portability khi applicable? |
| Exit | Revoke credentials, purge copies, migrate safely và chứng minh termination thế nào? |

### 7.3. “Delete upon request” chưa đủ

Hỏi thêm: request đi qua API/ticket? Có version? Hỗ trợ subject ID hay dataset ID? Có xóa contact lists, raw event store, search indexes, attachments, logs và subprocessors? Khi không thể xóa trực tiếp do backup immutable thì ngăn sử dụng/timeline/restore guard là gì? Evidence nào chứng minh mỗi stage?

### 7.4. “Delete or return” cần semantics

Trả lại dữ liệu cho tổ chức không đồng nghĩa vendor đã xóa bản của họ. Một bản export phục vụ exit lại tạo new copy cần classification/retention. Contract cần điều khoản **return**, **remaining copies**, **backup handling**, **access termination** và **attestation** với ngoại lệ có căn cứ.

### 7.5. Subprocessor flow-down

Nếu processor thuê subprocessor, các nghĩa vụ bảo vệ, trợ giúp xóa/retention tương thích cần có trong chain khi pháp luật/hợp đồng yêu cầu. Không tự coi danh sách trên website là bằng chứng mọi subprocessor xóa đúng dữ liệu/đúng lúc; xem governance, evidence và practical feasibility.

### 7.6. Audit rights và evidence

Không phải tổ chức nào cũng được xem từng disk/backup của vendor. Contract có thể dùng third-party assurance report, deletion certificate, API audit, questionnaires, spot checks hoặc case-specific verification. Phải ghi rõ **độ mạnh và giới hạn** của evidence, không tuyên bố kiểm physical purge nếu chỉ nhận email cam kết.

### 7.7. Breach và retention

Nếu vendor từng nhận/sao chép dữ liệu vượt scope, không chỉ gửi delete request là xong. Có thể cần incident assessment, evidence preservation, affected downstream recipients, credentials, obligations và kế hoạch remediation. Hợp đồng nên hỗ trợ timely notice/access logs và cooperation.

### 7.8. Contract changes

Vendor có thể cập nhật Terms of Service, DPA, subprocessor list hoặc default retention options. Cần owner theo dõi, version compare, risk re-review, integration configuration check và xử lý compatibility; không dựa vào một bản DPA khi onboarding mãi mãi.

## 8. Vendor due diligence và capability testing

### 8.1. Giấy tờ không thay thực nghiệm

Đánh giá trước onboarding không chỉ hỏi “vendor có chứng nhận bảo mật không?”. Cần kiểm một workflow end-to-end trên **synthetic subject**:

1. Gửi một record giả bằng approved API/contract.
2. Tìm được record ở đúng vendor scope.
3. Gửi deletion/retention instruction.
4. Xác định acknowledged vs completed.
5. Verify state bằng một đường truy xuất độc lập được hỗ trợ.
6. Kiểm logs/exports/subprocessors/backups theo mức vendor cho phép.
7. Đánh giá documented limitations.

### 8.2. Capability matrix

| Năng lực vendor | Ví dụ status | Thiếu năng lực dẫn đến |
| --- | --- | --- |
| Field-level projection at ingest | YES/NO/UNKNOWN | Overcollection |
| Per-subject delete | YES/NO/PARTIAL | Không thực hiện scoped deletion |
| Per-tenant separation | YES/NO/PARTIAL | Cross-tenant exposure |
| Retention configuration | RECORD/TOPIC/ACCOUNT/NONE | Không đáp ứng policy granular |
| Logs/diagnostics retention | DOCUMENTED/UNKNOWN | Hidden copies |
| Backups expiry policy | DOCUMENTED/VERIFIED/UNKNOWN | Khó chứng minh disposal |
| Subprocessor inventory | VERSIONED/PARTIAL | Onward transfer gap |
| API async job status | PRESENT/ABSENT | Ack không đủ |
| Export before termination | PROVIDED/PARTIAL | Exit/migration issues |
| Deletion evidence | ATTESTATION/READBACK/AUDIT | Verification uncertainty |
| Data use for training | OFF/CONTRACT-RESTRICTED/UNKNOWN | Secondary use risk |
| Regional processing | APPROVED/PARTIAL/UNKNOWN | Residency/transfer issues |

### 8.3. Trạng thái UNKNOWN là hợp lệ

Nếu vendor không mô tả một loại backup retention, không kết luận không có backups. Đặt `UNKNOWN`, ghi action owner và decision: block, mitigate, accept risk theo authority hoặc chọn provider khác. Đừng điền giả “COMPLIANT”.

### 8.4. Test deletion bằng synthetic canary

Tạo record `SYNTH-LEARNER-RETENTION-017` ở test account, sau đó xác nhận API/portal không còn trả record sau workflow. Đây là test **retrievability trong phạm vi**, không chứng minh toàn disk/backup/subprocessor đã scrub.

### 8.5. Vendor shared tenancy

Một vendor lưu nhiều khách hàng trong shared infrastructure; không nhất thiết cho customer xóa physical blocks tức thời. Cần xem logical isolation, API-level deletion, cryptographic/key separation nếu applicable, backup lifecycle và trust model, tránh yêu cầu/khẳng định không khả thi.

### 8.6. Capability drift

Vendor version update có thể đổi retention defaults, data regions, SDK behavior, fields forwarded hoặc audit endpoints. Re-test sau thay đổi đáng kể, đặc biệt khi thêm AI capabilities, session replay hoặc extra subprocessors.

### 8.7. Audit sampling

Chọn mẫu đã được phép (ưu tiên synthetic hoặc governed identifiers), đối chiếu vendor data inventory với internal transfer ledger và requests. Không dùng random real learner data vào vendor test account để “kiểm retention”.

### 8.8. Quyết định dùng vendor

```text
APPROVED_WITH_SCOPE:
  only specified categories/purpose/audience
  limited transfers
  versioned policy and deletion capability

REVIEW_REQUIRED:
  unresolved subprocessor/log/backup retention

DENIED:
  prohibited secondary use or no viable retention control
```

Không coi một nhãn `APPROVED` vĩnh viễn cho mọi dataset và mục đích tương lai.

## 9. Triggers và retention clock có thể thực thi

### 9.1. Mô hình hóa policy như một hàm

```text
retentionDecision = evaluate(
    sourceAssetRef,
    vendorRef,
    dataCategory,
    approvedPurpose,
    sourceEventTime,
    purposeCompletionTime,
    contractVersion,
    holdsAndLegalObligations,
    vendorCapability,
    policyVersion
)

-> allowedProcessingState
-> dispositionType
-> reviewDueAt / executionDueAt
-> verificationRequired
```

Nếu thiếu các inputs quyết định, không tự cho xóa hoặc tự gia hạn dữ liệu vô hạn. Tạo `REVIEW_REQUIRED` với reason và owner; restricted access trong lúc chờ.

### 9.2. Không dùng created_at duy nhất

Một notification `created_at` có thể trước thời điểm gửi thật; case closure khác date event; contract termination khác campaign end. Thiết kế trigger định nghĩa theo data category và purpose, không hardcode “delete everything 30 days after updated_at”.

### 9.3. Time precision và late events

Nếu vendor nhận late-arrival event sau khi original purpose expired, nên reject/no-op hoặc xử lý theo approved late-event policy. Không refresh TTL chỉ vì retry; event ID/version nên hỗ trợ idempotency.

### 9.4. Holds precedence

Một preservation hold có thể ngăn một số hành động xóa nhưng **không mở quyền xử lý thường ngày**. Separate permissions: `mayRetainForHold`, `mayUseForBusinessPurpose`, `mayExport`. Hold cần scoped record/category/target/time, reason, reviewer/expiry/recheck.

### 9.5. Policy-version effective time

Khi hợp đồng vendor v2 đổi retention so với v1, phải quyết dữ liệu cũ áp v1/v2 theo thỏa thuận và nghĩa vụ. Không retroactively rewrite history không có căn cứ; record decisionRef, effective policy, migration plan và evidence.

### 9.6. Time of vendor deletion request

Nếu provider có SLA xử lý từ lúc nhận request, phải ghi `request_sent_at`/`vendor_ack_at` cùng `execution_due_at` từ semantics đúng. Một request nội bộ được queue nhưng chưa deliver không là “vendor nhận”.

### 9.7. Contract termination trigger

Offboarding có thể yêu cầu:

```text
terminationEffectiveAt
    -> stop new transfers
    -> inventory/return approved records
    -> revoke access and integrations
    -> issue deletion/retention exceptions
    -> verify processing and backup lifecycle
    -> close with evidence and unresolved gaps
```

Không chờ tới expiration một object ngẫu nhiên nếu contract yêu cầu hành động ở mốc khác.

### 9.8. Overdue handling

Khi `executionDueAt` đã qua nhưng vendor chưa hoàn tất, trạng thái `OVERDUE` cần escalation, containment (stop new sharing, revoke rights nếu cần), owner và breach/contract assessment. Không tự đổi `COMPLETED` khi timeout.

## 10. Legal hold, regulatory preservation và exceptions

### 10.1. Retention ngoại lệ có phạm vi

Một dữ liệu có thể cần giữ do nghĩa vụ luật, tranh chấp, security investigation hoặc contractual records; loại và thời hạn tùy jurisdiction/context. Một hold phải có authority/owner, category/subject/scope, start, review cadence, permitted use, release condition và vendor notification semantics.

### 10.2. Phân biệt giữ với sử dụng

Nếu vendor phải giữ security logs để đáp ứng nghĩa vụ có căn cứ, họ không tự được phép dùng chúng để marketing, train model hoặc tạo profile thương mại. Chính sách nên **limit active processing** kể cả khi deletion bị tạm hoãn.

### 10.3. Multiple policies conflict

Một record thuộc assessment evidence và notification contact; một trường có thể có trigger khác nhau theo purpose. Tránh hai rule xóa chồng chéo gây mất bằng chứng hoặc giữ thừa contact. Phân tách records/fields khi có thể, lập policy precedence và exception decision.

### 10.4. Không dùng hold blanket

Một hold cho dispute một chứng chỉ không phải lý do giữ mọi dữ liệu học viên/analytics của tất cả tenants vô hạn. Scope xuống đúng data categories/subjects/recipients khi feasible, ghi review/expiry.

### 10.5. Cross-vendor hold

Nếu chứng cứ nằm tại vendor A và backup subprocessor B, cần truyền instructions đến đúng parties, track acknowledgments và restricted uses. Không giả định email gửi vendor A tự làm B áp dụng hold.

### 10.6. Hold release

Khi release, re-evaluate retention policy tại thời điểm áp dụng. Không tự xóa ngay nếu còn obligation khác, cũng không để record ở `HOLD_RELEASED` nhưng không có follow-up disposition.

### 10.7. Exception có hạn

Một exception để hỗ trợ migration có thể yêu cầu dual-run 14 ngày (con số minh họa), nhưng cần owner, approval, purpose, recipient scope, expiry và rollback. Không để `temporaryException=true` không có end condition.

### 10.8. Audit exception

Ghi `holdRef/exceptionRef`, reviewer, policyVersion, affected vendor/dataRef và decision/outcome mà không raw content. Một audit trail có thể thuộc retention riêng; tránh biến registry thành nơi lưu toàn PII.

## 11. Kiến trúc orchestration cho third-party retention

### 11.1. Các khối chức năng

```mermaid
flowchart TD
    REQ["Purpose expiry / deletion request / offboarding"]
    GOV["Policy & hold evaluator"]
    INV[("Vendor + data lineage catalog")]
    CASE[("Versioned disposition case")]
    OUT[("Reliable outbox / dispatch queue")]
    AD["Vendor-specific adapters"]
    VEND["Third-party API / authorized ticket"]
    SUB["Vendor subprocessor chain"]
    VERIFY["Postcondition and evidence verifier"]
    AUD[("Protected evidence ledger")]
    CLOSE["Case status: verified / partial / unknown"]
    REQ --> GOV
    INV --> GOV
    GOV --> CASE --> OUT --> AD --> VEND
    VEND --> SUB
    VEND --> VERIFY
    SUB -. "Available assurance evidence" .-> VERIFY
    VERIFY --> AUD --> CLOSE
    CASE --> AUD
```

Sơ đồ mang tính kiến trúc. Adapter không có quyền tùy ý xóa mọi dữ liệu; phải kiểm approval/policy/scope, vendor API permission, idempotency và expected outcome. Đường từ subprocessor là **bằng chứng theo năng lực và hợp đồng**, không mặc định có direct API.

### 11.2. Separation of concerns

- **Policy engine:** Quyết khi nào được/không được xóa, có nghĩa vụ giữ nào.
- **Catalog:** Ai đã nhận fields, bản nào, mục đích gì, downstream copies nào.
- **Disposition case:** Kết nối một yêu cầu tới nhiều vendor targets và versions.
- **Vendor adapter:** Chuyển instruction sang API/ticket/form semantics cụ thể.
- **Verifier:** Kiểm evidence và postconditions theo mỗi vendor.
- **Ledger:** Ghi decision, target state, retry, hold, exceptions và audit.
- **Escalation workflow:** Xử lý quá hạn/không khả thi/partial results.

### 11.3. Không lưu full PII trong deletion command

Một command nội bộ có thể chỉ chứa `caseRef`, `subjectRef`, `vendorRef`, `scopeRef`, `action`, `policyVersionRef`. Vendor API nếu yêu cầu email nên resolve tại adapter có quyền với protected token mapping, không phát email khắp queue/broker/logs.

### 11.4. Per-target cases

Một user deletion request có thể chạm ba vendors và bốn categories. Track nhiều target:

```text
CASE-017
  vendor-email: contact list       -> VERIFIED
  vendor-email: delivery logs      -> RETAINED_WITH_BASIS
  vendor-analytics: raw events     -> ACCEPTED, VERIFY_PENDING
  vendor-grade: assessment record  -> HOLD_ACTIVE
  vendor-grade: backup            -> UNKNOWN_VENDOR_COVERAGE

overall -> PARTIAL, not COMPLETED
```

Ví dụ không có kết quả thực; dùng để học cách không gộp các status không đồng nhất.

### 11.5. Vendor API asynchronous semantics

Một API có thể trả `202 Accepted` và `job_id`; phải poll/callback có quyền để biết `RUNNING/FAILED/COMPLETED`. HTTP 204 đôi khi báo không có nội dung nhưng semantics còn phụ thuộc API contract; không tự xem status code là proof physical purge.

### 11.6. Event idempotency

Retries, broker redelivery và network timeouts có thể gửi cùng deletion request nhiều lần. Có stable `idempotencyKey`/case-target identifier nếu vendor hỗ trợ, reconcile operation IDs và safe retries. Không tạo extra deletion of unrelated resources do mapping thay đổi.

### 11.7. Race with legal hold

Hold có thể xuất hiện sau lúc case được scheduled nhưng trước dispatch. Re-check authoritative hold/policy **ngay trước thực thi**, sử dụng transactional guards/version compare nơi có thể. Không chỉ kiểm một lần ở lúc tạo case.

### 11.8. Outcome semantics

Đừng gộp `VENDOR_ACKNOWLEDGED`, `VENDOR_OPERATION_COMPLETED`, `LOGICAL_NON_RETRIEVABILITY_VERIFIED`, `BACKUP_EXPIRY_ASSURED` và `PHYSICAL_PURGE_ATTESTED`. Các mức evidence khác nhau và không luôn đạt được; hệ thống cần trình bày trung thực.

## 12. Trạng thái disposition và xử lý không đồng bộ

### 12.1. State machine

```mermaid
stateDiagram-v2
    [*] --> DISCOVERED
    DISCOVERED --> POLICY_REVIEW
    POLICY_REVIEW --> ON_HOLD
    POLICY_REVIEW --> READY
    POLICY_REVIEW --> BLOCKED
    ON_HOLD --> POLICY_REVIEW: release/re-review
    READY --> DISPATCHED
    DISPATCHED --> ACKNOWLEDGED
    DISPATCHED --> RETRY_PENDING
    ACKNOWLEDGED --> EXECUTING
    ACKNOWLEDGED --> VERIFY_PENDING
    EXECUTING --> VERIFY_PENDING
    EXECUTING --> RETRY_PENDING
    VERIFY_PENDING --> VERIFIED_IN_SCOPE
    VERIFY_PENDING --> PARTIAL
    VERIFY_PENDING --> RETRY_PENDING
    PARTIAL --> POLICY_REVIEW
    RETRY_PENDING --> DISPATCHED
    BLOCKED --> POLICY_REVIEW
    VERIFIED_IN_SCOPE --> [*]
```

Đây là mô hình minh họa, không phải mọi vendor phải có các trạng thái này. Một target `PARTIAL` có thể là thực sự đã xóa live data nhưng chưa xác minh backup, không tự quay lại `READY` nếu retry có hại.

### 12.2. Không được tự “success by timeout”

Nếu vendor chưa trả kết quả đến hạn, trạng thái `UNKNOWN/OVERDUE` chứ không phải `SUCCESS`. Escalation theo contract and risk; recheck status và stop new transfers nếu cần. Silent timeout có thể làm dashboard đẹp nhưng dữ liệu còn.

### 12.3. Phân biệt retryable và non-retryable

| Trường hợp | Hướng xử lý |
| --- | --- |
| 429/rate limited | Backoff theo contract/Retry-After, không spam |
| 500/transient | Retry với idempotency/limits |
| 401/403 | Kiểm credentials/authorization, không loop vô hạn |
| 404 not found | Chỉ coi là desired state nếu scope/ID/API semantics đã xác minh |
| 202 async accepted | Poll/fetch job result |
| Schema/version mismatch | Quarantine/review mapping |
| Hold appeared | Pause and re-evaluate |
| Vendor account terminated | Dùng contract-supported offboarding path, not assume API |
| Vendor says unsupported | Escalate / mitigation / legal review |

### 12.4. 404 không đủ chứng minh

Một vendor có thể trả 404 cho caller không quyền, sai tenant, sai region hoặc wrong ID. Read-after-delete cần xác minh **đúng subject mapping, identity, scope, path và timing**; một empty result do permission filtering không chứng minh delete.

### 12.5. At-least-once delivery

Queues/outbox thường hướng tới reliable at-least-once delivery. Consumer phải idempotent; vendor response có thể về sau khi process crash. Không claim exactly-once end-to-end chỉ vì dùng outbox.

### 12.6. Idempotent delete không đồng nghĩa ghi history sai

Lệnh DELETE cùng subject lặp lại có thể safe nếu vendor implements idempotence; nhưng mỗi attempt phải có requestRef/response/status, không tạo duplicate audit “verified”. Nếu vendor có cascade khác, review target mapping.

### 12.7. Cancellation

Nếu request bị phát hiện sai chủ thể/hold trước khi vendor thực hiện, có thể cần hủy khi API hỗ trợ. Một số vendor async jobs không hủy được; trạng thái `CANNOT_CANCEL` cần escalation. Không đảo ngược bằng re-upload raw data trừ khi có authority và nghiệp vụ rõ.

### 12.8. Per-target verification

Overall completion policy có thể yêu cầu:

```text
all in-scope required targets:
   VERIFIED_IN_SCOPE or
   RETAINED_WITH_APPROVED_EXCEPTION

no UNKNOWN or OVERDUE target silently marked complete
```

Một exception không phải “xóa xong”; báo retention/exceptions riêng trong final status.

## 13. SQL schema quản lý vendor retention

### 13.1. Các bảng minh họa

```sql
CREATE TABLE third_party_retention_case (
    case_ref               VARCHAR(160) PRIMARY KEY,
    subject_ref            VARCHAR(160) NOT NULL,
    tenant_ref             VARCHAR(160) NOT NULL,
    trigger_type           VARCHAR(60) NOT NULL,
    purpose_ref            VARCHAR(160) NOT NULL,
    policy_version_ref     VARCHAR(160) NOT NULL,
    case_state             VARCHAR(60) NOT NULL,
    requested_at           TIMESTAMPTZ NOT NULL,
    policy_reviewed_at     TIMESTAMPTZ,
    created_by_ref         VARCHAR(160) NOT NULL
);

CREATE TABLE third_party_retention_target (
    target_ref             VARCHAR(160) PRIMARY KEY,
    case_ref               VARCHAR(160) NOT NULL
                           REFERENCES third_party_retention_case(case_ref),
    vendor_ref             VARCHAR(160) NOT NULL,
    data_scope_ref         VARCHAR(160) NOT NULL,
    vendor_subject_ref     VARCHAR(160),
    action_type            VARCHAR(60) NOT NULL,
    target_state           VARCHAR(60) NOT NULL,
    execution_due_at       TIMESTAMPTZ,
    next_attempt_at        TIMESTAMPTZ,
    attempt_count          INTEGER NOT NULL DEFAULT 0,
    vendor_operation_ref   VARCHAR(160),
    evidence_ref           VARCHAR(160),
    hold_ref               VARCHAR(160),
    updated_at             TIMESTAMPTZ NOT NULL
);

CREATE INDEX idx_third_party_target_due
    ON third_party_retention_target(
        target_state, next_attempt_at, execution_due_at
    );
```

Đây là schema dạy học, **không phải sản phẩm sẵn sàng triển khai**. Production cần constraints, enum/taxonomy validation, access controls/RLS nếu multi-tenant, decision history append-only, encryption/tokenization for `vendor_subject_ref` và keys, idempotency, migration, audit, cleanup và concurrency rules.

### 13.2. Hạn PII trong ledger

`subject_ref` và `vendor_subject_ref` có thể linkable; ledger không nên lưu email/phone/identity numbers trực tiếp. Nếu vendor cần email làm lookup, giữ token map trong restricted service; có protected reference, access logging và retention. **Không coi opaque ID là anonymous**.

### 13.3. Tìm targets đến hạn

```sql
SELECT target_ref, case_ref, vendor_ref,
       data_scope_ref, action_type,
       execution_due_at, target_state
FROM third_party_retention_target
WHERE target_state IN ('READY', 'RETRY_PENDING')
  AND COALESCE(next_attempt_at, execution_due_at) <= NOW()
ORDER BY execution_due_at NULLS LAST
LIMIT 100;
```

Chỉ là candidate discovery. Điều kiện phải kiểm authoritative holds, state/version, recipient capability và permission **trước dispatch**; cần tránh scheduler race/duplicate claims.

### 13.4. Row locking và claim

```sql
-- PostgreSQL ví dụ: transaction scope và schema constraints
-- phải được thiết kế, không claim đây là workflow hoàn chỉnh.
BEGIN;

SELECT target_ref, case_ref, vendor_ref, data_scope_ref
FROM third_party_retention_target
WHERE target_state = 'READY'
  AND execution_due_at <= NOW()
ORDER BY execution_due_at
FOR UPDATE SKIP LOCKED
LIMIT 50;

-- Application rechecks hold/policy before state transition.
-- UPDATE claimed rows and INSERT outbox records trong cùng transaction.

COMMIT;
```

`SKIP LOCKED` hỗ trợ workers tranh chấp rows; nó không bảo đảm mọi external delete exactly once. Nếu policy/hold stored ở system khác, cần versioned re-check/compensating workflow.

### 13.5. Event/outbox

```sql
CREATE TABLE third_party_disposition_outbox (
    command_ref           VARCHAR(160) PRIMARY KEY,
    target_ref            VARCHAR(160) NOT NULL
                          REFERENCES third_party_retention_target(target_ref),
    policy_version_ref    VARCHAR(160) NOT NULL,
    command_type          VARCHAR(60) NOT NULL,
    payload_json          JSONB NOT NULL,
    command_state         VARCHAR(40) NOT NULL DEFAULT 'PENDING',
    created_at            TIMESTAMPTZ NOT NULL,
    dispatched_at         TIMESTAMPTZ
);
```

`payload_json` không chứa full data subject details. Include minimal safe refs và policy binding, protected storage/DB roles/retention; adapter resolves vendor IDs only in trusted boundary. Nếu outbox ở DB khác với case tables, atomicity assumptions đổi.

### 13.6. Evidence ledger

```sql
CREATE TABLE third_party_retention_evidence (
    evidence_ref          VARCHAR(160) PRIMARY KEY,
    target_ref            VARCHAR(160) NOT NULL
                          REFERENCES third_party_retention_target(target_ref),
    evidence_type         VARCHAR(60) NOT NULL,
    observation_state     VARCHAR(60) NOT NULL,
    observed_at           TIMESTAMPTZ NOT NULL,
    evidence_scope_ref    VARCHAR(160) NOT NULL,
    observed_by_ref       VARCHAR(160) NOT NULL,
    policy_version_ref    VARCHAR(160) NOT NULL
);
```

Một bảng evidence chỉ đủ làm index metadata. Audit append-only/tamper resistance, protected raw evidence attachments nếu có, review authority và lifecycle phải triển khai riêng. Không ghi raw email/certificate payload trong evidence table.

### 13.7. Referential cleanup

Không xóa ledger record chỉ vì target verified, vì cần chứng minh disposition theo policy/audit. Ngược lại, không giữ raw identifiers/payload vô hạn để thuận tiện reconciliation. Tách retention của metadata evidence với source content.

### 13.8. Trạng thái hợp lệ

Enum values có thể chuẩn hóa bằng check constraints/reference tables, foreign keys cho vendorRef/policyRef và allowed transitions bằng service logic/DB guards. Không để mọi actor update `target_state='VERIFIED'` bằng SQL trực tiếp.

## 14. Java/Spring Boot: contract của retention orchestrator

### 14.1. Thông điệp nội bộ tối thiểu

```java
package com.example.learning.retention;

public record VendorDispositionCommand(
        String commandRef,
        String caseRef,
        String targetRef,
        String vendorRef,
        String dataScopeRef,
        String actionType,
        String policyVersionRef
) {}
```

Các strings là references được kiểm trong server, không do client bất kỳ tự chỉ định; `commandRef` dùng cho idempotency/correlation, không chứa email. Không serialize learner profile/bài làm vào command.

### 14.2. Các kết quả không nên gộp

```java
package com.example.learning.retention;

public enum VendorOutcomeType {
    REQUEST_ACCEPTED,
    EXECUTION_IN_PROGRESS,
    EXECUTION_CONFIRMED_BY_VENDOR,
    VERIFIED_NOT_RETRIEVABLE_IN_SCOPE,
    RETAINED_WITH_APPROVED_EXCEPTION,
    PARTIAL,
    RETRYABLE_FAILURE,
    PERMANENT_FAILURE,
    UNKNOWN
}
```

Enum chỉ minh họa state semantics; business workflow thực tế cần exact mapping từ HTTP status/vendor payload và evidence policy. Không tự xem `EXECUTION_CONFIRMED_BY_VENDOR` là `VERIFIED_NOT_RETRIEVABLE_IN_SCOPE`.

### 14.3. Vendor adapter

```java
package com.example.learning.retention;

public interface VendorRetentionAdapter {
    VendorDispatchResult dispatch(
            ApprovedVendorInstruction approvedInstruction);

    VendorVerificationResult verify(
            ApprovedVendorVerification approvedVerification);
}
```

Các types `ApprovedVendorInstruction`, `VendorDispatchResult`, `ApprovedVendorVerification`, `VendorVerificationResult` là interfaces/domain records **ứng dụng cần tự triển khai**, không phải Spring Boot built-ins. Adapter không tự quyết purpose/hold; nó thực thi instruction đã ràng buộc quyền, scope và version.

### 14.4. Orchestrator skeleton

```java
package com.example.learning.retention;

import java.util.Objects;

public final class ThirdPartyRetentionOrchestrator {
    private final RetentionPolicyAuthority policy;
    private final VendorTargetRepository targets;
    private final VendorAdapterRegistry adapters;
    private final SafeDispositionAudit audit;

    public ThirdPartyRetentionOrchestrator(
            RetentionPolicyAuthority policy,
            VendorTargetRepository targets,
            VendorAdapterRegistry adapters,
            SafeDispositionAudit audit) {
        this.policy = Objects.requireNonNull(policy);
        this.targets = Objects.requireNonNull(targets);
        this.adapters = Objects.requireNonNull(adapters);
        this.audit = Objects.requireNonNull(audit);
    }

    public DispatchReceipt dispatch(String targetRef) {
        var target = targets.requireVersionedTarget(targetRef);
        var decision = policy.reEvaluateForDispatch(target);

        if (!decision.allowed()) {
            audit.record(target.caseRef(), target.targetRef(),
                    "DISPATCH_BLOCKED", decision.reasonCode());
            return DispatchReceipt.blocked(decision.reasonCode());
        }

        var instruction = policy.bindApprovedInstruction(
                target, decision);
        var result = adapters.require(target.vendorRef())
                .dispatch(instruction);

        audit.record(target.caseRef(), target.targetRef(),
                "VENDOR_DISPATCH", result.safeOutcomeCode());
        return DispatchReceipt.fromVendorResult(result);
    }
}
```

Code chỉ là skeleton để thảo luận boundary; không đầy đủ compile/run. Production cần secure credentials, timeout/retry/backoff/circuit breaker, transactional outbox, concurrency/hold race protection, durable state transitions, audit integrity, vendor response validation và verify stage. **Không** truyền full PII vào logs khi vendor API lỗi.

### 14.5. Trust của subject mapping

Vendor có thể dùng `email`, `contact_id` hoặc `external_user_id`. Adapter phải tra mapping của **đúng tenant/subject/vendor/version** trong restricted store, không lấy từ untrusted HTTP query. Tránh xóa sai người do re-used ID/tenant collision.

### 14.6. Deadline tính từ semantics

`DispatchReceipt` phải ghi stage, ví dụ `QUEUED`/`VENDOR_ACKNOWLEDGED`, chứ không set `DELETED=true`. Deadline của SLA nên dùng đúng trigger (vendor received vs request created) và policy/contract version.

### 14.7. Secret handling

API credentials của vendor nằm trong secret manager phù hợp; không nhúng vào deletion command, HTTP debug logs, message headers hoặc audit. Chỉ cấp adapter quyền xóa/query đúng datasets; không dùng một vendor-admin key cho mọi workflow nếu có granular scopes.

### 14.8. Failure isolation

Nếu vendor B bị outage, không đánh dấu vendor A thành failed và không trì hoãn xóa có thể thực hiện ở các targets khác. Case aggregate giữ PARTIAL cho tới khi các targets đạt expected states/exceptions.

## 15. Java/Spring Boot: scheduler, clock và kiểm soát race

### 15.1. Scheduler là trigger, không là authority

`@Scheduled` có thể tìm records đến hạn nhưng không được tự bỏ qua policy/holds. Trong distributed cluster, nhiều instances có thể chạy cùng lúc; dùng durable claim/lease/idempotency, transaction/locking, revalidation. Không rely vào một local Boolean.

### 15.2. Định nghĩa clock và cutoff

```java
package com.example.learning.retention;

import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class RetentionClock {
    private final Clock clock;

    public RetentionClock(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    public Instant now() {
        return clock.instant();
    }

    public boolean isDue(Instant dueAt) {
        return dueAt != null && !dueAt.isAfter(now());
    }
}
```

Inject `Clock` để test boundary/time zones. Một duration thực tế có thể theo calendar/business rules cần model riêng; không tự cộng `Duration.ofDays` cho mọi contract.

### 15.3. Ví dụ scheduler orchestration

```java
package com.example.learning.retention;

import org.springframework.scheduling.annotation.Scheduled;

public final class VendorRetentionScheduler {
    private final DueTargetClaimService claims;
    private final DispositionOutboxWriter outbox;

    public VendorRetentionScheduler(
            DueTargetClaimService claims,
            DispositionOutboxWriter outbox) {
        this.claims = claims;
        this.outbox = outbox;
    }

    // Delay 60 giây chỉ minh họa; production cần cấu hình,
    // concurrency-safe claiming và backoff per vendor.
    @Scheduled(fixedDelay = 60000)
    public void scheduleDueTargets() {
        for (var target : claims.claimDueTargets()) {
            outbox.enqueueVersionBoundCommand(target);
        }
    }
}
```

`DueTargetClaimService` và `DispositionOutboxWriter` phải implement cùng transaction/claim semantics, no duplicate commands, safety rechecks và durable audit. Không triển khai external API call trong một DB lock transaction kéo dài. Service cần được Spring quản lý, scheduling enabled và security-configured thì annotation mới thực thi như dự định.

### 15.4. Race khi hold xuất hiện

`claims.claimDueTargets()` kiểm hold, nhưng hold có thể được thêm trước khi outbox dispatch. Dispatcher **re-evaluate** authoritative hold/version trước external call; nếu vendor job đã accepted và không cancel được, escalate và ghi precise state. Không claim zero race chỉ bằng một DB lock nội bộ.

### 15.5. Event-driven vs periodic

Một purpose-expiry event có thể enqueue disposal nhanh; periodic reconciliation phát hiện misses, stale jobs và vendor drift. Kết hợp hai cơ chế thường đáng tin hơn một trigger duy nhất, nhưng cần dedup/idempotency và stable mapping.

### 15.6. Batch size và rate limiting

Vendor API có quotas. Queue theo priority/deadline/vendor, backoff có jitter, rate-limit/Retry-After theo hợp đồng, không làm ngập hệ thống hay bỏ qua SLA. Đo age/overdue để escalation kịp.

### 15.7. Optimistic versioning

Một target record có `version` và `policyVersionRef` giúp detect policy/data scope thay đổi. Bản sample SQL chưa có version column; khi production implement cần add version/check constraints và consistency with vendor operations. Không assume no race.

### 15.8. Verifier độc lập

Dispatcher của adapter gửi request, verifier có thể query vendor state/read-after-delete với credentials/scopes riêng phù hợp. Nó không nên chỉ đọc `last_http_200` từ dispatcher và tuyên bố PASS. Nếu API không hỗ trợ, evidence loại khác với limitation rõ.

## 16. Verification và các mức bằng chứng xóa

### 16.1. Điều có thể quan sát

| Bằng chứng | Khẳng định được | Không chứng minh được |
| --- | --- | --- |
| Request accepted ID | Vendor nhận instruction theo semantics | Đã thực thi |
| Job completed status | Job đạt trạng thái vendor báo | Tất cả logs/backups/subprocessors đã purge |
| Read-after-delete returns absent | Record không truy xuất qua query/scope đó | Physical erasure toàn hệ thống |
| Vendor signed attestation | Vendor cam kết hoàn tất theo phạm vi | Internal disk state mà customer không thấy |
| Independent assurance | Controls/period được kiểm theo scope report | Mọi individual subject deletion |
| Backup expiry confirmation | Một backup/lifecycle policy áp dụng | Mọi bản sao off-system đã xóa |
| Subprocessor completion notice | Downstream party báo xử lý | Không còn unknown subprocessors |

Verification phải **nêu đúng phạm vi và hạn chế**, không dùng từ `physically erased` nếu chỉ có HTTP 404.

### 16.2. Evidence metadata

```json
{
  "eventType": "VENDOR_DISPOSITION_VERIFIED",
  "caseRef": "CASE-SYNTH-017",
  "targetRef": "TARGET-SYNTH-EMAIL-01",
  "vendorRef": "NOTIFICATION-PROVIDER-A",
  "policyVersionRef": "third-party-retention-v4",
  "vendorOperationRef": "VOP-SYNTH-042",
  "verificationMethod": "READ_AFTER_DELETE",
  "verificationScope": "CONTACT_LIST_ACTIVE_DATASET",
  "observation": "NOT_RETRIEVABLE",
  "remainingCopies": "BACKUP_LIFECYCLE_UNVERIFIED",
  "verificationState": "PARTIAL",
  "rawPersonalValuesLogged": false
}
```

Toàn bộ IDs synthetic. `rawPersonalValuesLogged:false` là claim cần kiểm ở actual audit sink, không tự chứng minh privacy. `PARTIAL` đúng vì backup chưa kiểm.

### 16.3. Independent verifier

Nếu read-after-delete dùng cùng API token không có quyền đọc ngay từ đầu, 404 là false evidence. Verifier cần chứng minh quyền/scope/tenant tương ứng trước và sau, vendor ID mapping chính xác và vendor consistency window đã được xét.

### 16.4. Eventual consistency

Một provider có nhiều replicas/indexes có thể xóa không đồng bộ. Verify sau một khoảng có căn cứ theo API/documented consistency, có retry/recheck/expiry; không coi response tức thì lúc write là toàn bộ read models đã cập nhật.

### 16.5. Certification vs independent observation

Vendor có thể không cho query internal backups. Lúc đó chỉ có contract-backed attestation hoặc audit report theo scope. Hãy báo `ASSURED_BY_VENDOR_ATTESTATION` với mức assurance phù hợp, không nâng thành `CUSTOMER_VERIFIED_PHYSICAL_PURGE`.

### 16.6. Audit integrity

Evidence cần actor/service identity, target, time, policy/contract version, method, outcome, limitations, reviewer và reference tới protected attachment khi cần. Bảo vệ quyền sửa/ghi đè logs, append-only/tamper-evident controls khi phù hợp, retention riêng.

### 16.7. Data subject communication

Nếu phải thông báo trạng thái yêu cầu cho người học, không nói “đã xóa mọi nơi” khi chỉ có một số targets verified. Có thể diễn đạt đúng stage, exception được phép và thời hạn theo policy; xử lý nghĩa vụ thông báo theo pháp luật áp dụng.

### 16.8. Coverage và unknown

Khi không biết một vendor có subprocessor backup không, `UNKNOWN` là observation, không là bằng chứng noncompliance hay evidence of no copies. Owner cần follow-up/capability review, và aggregate status không được lặng lẽ chuyển PASS.

## 17. Backups, immutable storage, logs và restore

### 17.1. Live deletion ≠ total erasure

Một record bị xóa khỏi vendor CRM có thể còn trong incremental backup, transaction logs, search index, analytics warehouse, troubleshooting logs và object versioning. Bản sao có life cycles riêng, không tự xóa theo primary API.

### 17.2. Immutable backups

Đôi khi backup không thể chỉnh một record mà không ảnh hưởng integrity/recovery. Contract/policy cần xác định backup retention, encryption/access, không sử dụng cho active processing, khi nào hết hạn và restore guard. Không tự tuyên bố “zero recoverable bytes” trong khi immutable backups còn.

### 17.3. Restore anti-resurrection

```mermaid
flowchart TD
    BACKUP[("Vendor recovery snapshot")]
    ISO["Restore into isolated recovery environment"]
    LEDGER["Current deletion / hold ledger"]
    REC["Replay and reconcile dispositions"]
    CHECK["Verify expected absence/retention exceptions"]
    LIVE["Controlled re-enable"]
    BACKUP --> ISO
    LEDGER --> REC
    ISO --> REC --> CHECK --> LIVE
```

Nếu vendor chỉ cung cấp high-level restore attestation, lưu mức assurance thực và hạn chế. Không tự giả định khách hàng có quyền can thiệp trực tiếp restore nội bộ của vendor.

### 17.4. Logs và security audit

Một vendor có thể giữ delivery/error/security logs vì legitimate purpose khác. Tách raw payload khỏi metadata. Hạn quyền, redaction, TTL/hold và onward transfer. Không biến ngoại lệ logs thành giữ nguyên email/body vô hạn.

### 17.5. Search/cache/CDN

Deleted subject có thể còn trong search index, cache, CDN preview, event stream hoặc offline export. Data lineage và vendor verification scope cần nhắc rõ; nếu API không thể liệt kê, contract/capability review phải ghi UNKNOWN.

### 17.6. Object versions và signed links

Revoke signed URL chỉ ngăn future access ở scope đó; không xóa file đã tải hoặc old object versions. Một file `certificate.pdf` có thể được versioned và có preview caches. Làm rõ logical deletion, version purge và recipient copies.

### 17.7. Cryptographic erasure

Xóa key phù hợp có thể hỗ trợ cryptographic erasure khi keys thực sự tách biệt, không còn bản decryptable, backups/key escrow được xét và thuật toán/controls đáp ứng threat model. Không tuyên bố “xóa KMS alias = toàn bộ data đã được xóa an toàn” khi shared key hoặc key backups còn.

### 17.8. Third-party constraints

Khách hàng có thể không điều khiển vendor backup trực tiếp. Thiết kế phải dựa documented lifecycle, contract terms, audit/attestation và khả năng stop processing; không yêu cầu các công cụ bên ngoài giả lập root access vào vendor cloud.

## 18. Subprocessors, onward transfers và shadow copies

### 18.1. Chuỗi trách nhiệm

Một integration có thể đi:

```mermaid
flowchart LR
    SHOP["Learning platform"]
    V1["Email provider"]
    V2["Cloud storage subprocessor"]
    V3["Monitoring/support subprocessor"]
    EX["External consultant export"]
    SHOP --> V1
    V1 --> V2
    V1 --> V3
    V1 -. "Only with authorized transfer" .-> EX
```

Điểm khó: vendor A có thể đáp ứng deletion ở active database nhưng subprocessor B giữ backups hoặc logs. Cần contract flow-down, documented subprocessors, change notices và evidence.

### 18.2. Vendor subprocessor change

Một SaaS bổ sung analytics SDK/observability subprocessor có thể làm dữ liệu được chuyển tới nơi mới mà tổ chức chưa review. Subscribe change notification theo contract, đối chiếu data categories/regions/purposes và re-assess trước khi continuing transfers nếu cần.

### 18.3. Shadow IT

Nhân viên upload CSV học viên vào external spreadsheet/AI service, không nằm trong vendor catalog. Third-party retention phải kết hợp DLP/egress monitoring, procurement/access controls, incident response và training; policy chỉ theo approved vendors sẽ bỏ rò outside channels.

### 18.4. Email attachments và shared drives

Một vendor nhận file qua email, chia sẻ lại vào team drive hoặc support ticket. Đây là recipients/copies có deletion controls khó hơn API SaaS; cần alternative secure transfer, access expiry, file inventory và confirmation. Không dùng “email tự mất sau 30 ngày” khi không có evidence.

### 18.5. Contractual restrictions

Không giả định vendor được onward transfer vô hạn. Hạn mục đích, categories, locations, independent use/training và conditions trong contract; xem cả technical controls (API permissions, no raw data to logs) và audit.

### 18.6. Legacy subprocessors

Khi vendor đổi subprocessor, old provider có thể còn exports/backups. Retention obligations lịch sử không mất chỉ vì danh sách current subprocessors đã cập nhật; giữ termination/disposition evidence.

### 18.7. Data subject mapping across chain

Vendor A biết contactId; B chỉ biết object storage key; C biết eventRef. Deletion orchestration cần lineage/mapping giữa refs mà không log raw PII. Nếu không map được copies, phải ghi unknown và remediation; không tuyên bố “mọi nơi đã xóa”.

### 18.8. Đánh giá vendor proof

Một attestation “all subprocessors comply” có thể hữu ích ở mức governance nhưng không là direct per-record observation. Ghi scope, contract version và confidence; với high-risk purposes có thể yêu cầu thêm assurance và controls.

## 19. Third-party SaaS, API payloads và event retention

### 19.1. Chuyển dữ liệu qua nhiều surfaces

Một API call có thể chứa dữ liệu trong URL, query, headers, JSON body, multipart attachment, webhook reply, error response và HTTP client log. Vendor có thể lưu request metadata, debugging traces, analytics events, retries hoặc support captures ngoài primary record. Retention review cần xem **toàn transfer envelope**, không chỉ table phía vendor.

### 19.2. API response và webhook events

```json
{
  "eventId": "EVT-SYNTH-017",
  "eventType": "NotificationRequested",
  "schemaVersion": "2.0",
  "recipientRef": "RECIPIENT-SYNTH-042",
  "templateRef": "ACCOUNT_STATUS_NOTICE",
  "locale": "vi-VN"
}
```

Message mẫu chỉ mang minimal refs. Nếu provider yêu cầu raw email tại dispatch, boundary tương ứng phải có secure credential/scope và logging policy; không tự append learner profile vào webhook body để tiện debug.

### 19.3. Vendor SDK defaults

SDK có thể tự gửi device IDs, IP, user attributes, stack traces, session replay hoặc telemetry. Xem actual SDK configuration/network output; tắt unnecessary fields/modules theo purpose. “Chúng ta không gọi API field email” chưa đủ nếu auto-capture ở browser/server SDK.

### 19.4. Signed URLs và object references

Một URL ký dùng tải certificate có thể là bearer capability; gửi qua vendor logs/broker sẽ tăng recipients. Hạn scope/TTL, tránh raw URLs trong log, phân quyền asset truy xuất và có revoke; link expiry không xóa offline file.

### 19.5. Event keys và stable IDs

Một `learner_hash` dùng làm Kafka key vẫn linkable; retention của event stream có thể dài hơn purpose. Design keys theo minimal routing needs và classify key/header/payload; không dựa vào “chỉ event metadata” để hạ data sensitivity.

### 19.6. Vendor API data reconciliation

Source có thể xóa contact, vendor vẫn giữ địa chỉ từ đợt gửi trước. Định kỳ đối chiếu transfer ledger/deliveries với vendor accessible records theo quyền, không export full records ngược trở lại chỉ để so. Dùng safe counts/refs và scoped tests.

### 19.7. Không cho 2 chiều “sync” tái tạo dữ liệu đã xóa

Nếu vendor contact bị xóa nhưng source CRM còn copy stale, một nightly sync có thể re-upload. Cần authoritative disposition/tombstone state ở ingestion, version/last-write semantics và reconciliation; không chỉ gửi delete một lần.

### 19.8. Webhook delivery logs

Retry job thường giữ original payload để retry. Nếu purpose expired hoặc subject deleted, job phải re-evaluate send permission, tránh gửi lại contact/stale data. Logs cần TTL, minimal fields và hạn recipient access.

## 20. Analytics và cloud data warehouses của vendor

### 20.1. Đừng nhầm dashboard với raw datasets

Một SaaS dashboard chỉ hiển thị aggregate nhưng upstream events có `learner_ref`, `course_id`, precise timestamp và device metadata. Vendor vẫn giữ per-person records có thể linkable; deletion phải xét raw event store, derived tables, extracts và exports.

### 20.2. Data minimization tại nguồn

```sql
-- Query minh họa trong restricted source compute.
SELECT
    course_group,
    date_trunc('quarter', completed_at) AS quarter_start,
    COUNT(DISTINCT learner_ref) AS completed_people
FROM learning.learning_completion
WHERE tenant_ref = :verified_tenant_ref
  AND completion_state = 'FINAL'
GROUP BY course_group, date_trunc('quarter', completed_at);
```

Không xuất `learner_ref` cho third-party nếu chỉ cần counts; nhưng small cells/overlapping filters vẫn cần disclosure review. Query dùng data source/columns giả định, không phải SQL áp lên production không có kiểm tra.

### 20.3. Derived/inferred attributes

`dropout_risk_score`, `predicted_graduation` hoặc embeddings của support notes có thể sensitive; retention không tự giảm vì output không có name/email. Ghi lineage của features, model training snapshots, online stores, exports, inference logs.

### 20.4. Partition expiration

Vendor warehouse có partition/object TTL; phải xác định granularity và điều gì xảy ra nếu một record chưa đến hạn trong partition có người đã hết hạn, hoặc ngược lại. Không xóa toàn partition để giải quyết một request nếu gây mất dữ liệu phải giữ; cũng không giữ hết partition vô hạn vì vài records ngoại lệ.

### 20.5. Historical data versions

Time travel, snapshots, materialized views, BI cache và cold storage có thể chứa earlier versions. Contract/capability review cần tính các snapshots vào lifecycle, và restore/reconciliation ngăn deleted records xuất hiện lại.

### 20.6. Differential privacy và anonymization

Một vendor báo “anonymous analytics” cần bằng chứng về methods/outputs, contribution bounds/ε/δ nếu dùng DP đúng nghĩa, audience/context và linkability. Hash IDs hoặc “aggregate score” không tự chứng minh đã vô danh; không miễn retention governance dựa marketing label.

### 20.7. Dashboard exports

CSV/XLSX/PDF exports có thể chứa hidden sheets, metadata, exact cohorts hoặc per-person IDs. Một user của vendor có quyền export có thể tạo offline copy. Retention policy phải bao phủ export permissions, storage/recipients và deletion limitations.

### 20.8. Stop future events

Khi learner opt-out hoặc purpose expiry, chỉ xóa historical vendor events mà chưa disable collection pipeline có thể làm event mới xuất hiện. Xử lý đồng thời **ingestion gate**, device SDK tracking, tokens và data deletion.

## 21. Third-party AI/LLM và retention của prompts, outputs, training

### 21.1. Những nơi data có thể đi qua

Trong AI-assisted support, thông tin có thể xuất hiện ở:

- Prompt/request body và attachments.
- Tool call input/output và retrieved documents.
- Vendor inference logs, abuse/security monitoring hoặc support traces theo terms.
- Temporary cache và stored conversation/history nếu feature được bật.
- Training/evaluation datasets hoặc product-improvement workflow **chỉ khi conditions/terms/permissions thực sự cho phép**.
- Generated summaries, embeddings/vector indexes, model features.
- Subprocessors và backup/restore copies.

Không giả định mọi AI provider luôn dùng inputs để train hay luôn giữ prompt một số ngày; policies/capabilities khác theo sản phẩm, tài khoản, hợp đồng và thời điểm.

### 21.2. Pre-transfer reduction

Một support triage model có thể chỉ cần:

```json
{
  "caseRef": "CASE-SYNTH-017",
  "category": "LOGIN_FAILURE",
  "summary": "User cannot complete verified sign-in flow",
  "errorCode": "SESSION_REJECTED",
  "locale": "vi-VN"
}
```

Không kèm raw account token, email, full gradebook, uploaded ID document, prior support history nếu không cần. Tránh xây “debug mode” tự append whole transcript.

### 21.3. Contract về training/secondary use

Xác định vendor dùng data cho inference only hay có thêm training/evaluation/product improvement, opt-out/retention controls, deletion semantics và exceptions. Không tin vào một UI toggle nếu API endpoint khác hoặc service plan khác có terms khác; lấy approved contract/config version.

### 21.4. Model weights không như database rows

Xóa input record không tự chứng minh model không còn ảnh hưởng từ dữ liệu từng được dùng để train; kỹ thuật unlearning/retraining có giới hạn. Không tuyên bố “xóa prompt = model đã quên hoàn toàn”; ghi rõ vendor capability, assessment và contractual obligations.

### 21.5. Embeddings và RAG stores

Vector embeddings/chunks có thể chứa hoặc suy ra thông tin cá nhân; vector database và search indexes thường là bản sao của source docs. Deletion workflow nên có source document ID → chunk IDs → vector index → cache/log/backup lineage, pre-retrieval access control và reindex.

### 21.6. Model outputs vẫn được giữ

Generated support summary có thể chứa PII đã trích từ notes, dù raw prompt hết hạn. Output phải có classification/purpose/retention/recipient riêng; xóa input không tự xóa mọi downstream summaries.

### 21.7. Eval/test sets

Nếu vendor/client đưa prompt production vào benchmark để debug, nó tạo training/evaluation-like copy có lifecycle riêng. Ưu tiên synthetic test cases hoặc protected redacted samples; test artifacts không được miễn retention.

### 21.8. Capability gaps

Nếu provider chỉ hỗ trợ account-wide deletion thay vì per-subject/prompt deletion, đây là design constraint quan trọng trước khi chuyển data. Có thể dùng provider khác, stateless/minimal API, shorter scopes, extra isolation; hoặc không dùng vendor cho data category đó.

## 22. Data subject requests và hệ thống nhiều bên

### 22.1. Không phải yêu cầu nào cũng là “xóa hết”

Các requests có thể về access, correction, deletion, restriction, objection hoặc portability theo luật/contract/purpose. Nên có workflow triage xác minh identity/authority, loại dữ liệu, parties, exceptions, response deadlines và rights applicable.

### 22.2. Phân biệt control của tổ chức với vendor

Nếu user muốn xóa account, nội bộ có thể ngừng use/purge contact; vendor độc lập có thể có nghĩa vụ riêng. Cần map obligations/roles, không hứa thay cho independent controller nếu không có authority hoặc verification.

### 22.3. Identity verification và chống xóa sai người

Một email gửi tới support “hãy xóa learner@example.test” không tự chứng minh người gửi có quyền. Quy trình phải xác minh subject/authorized representative, đúng tenant/account và scope, tránh xóa người khác. Không tạo deletion command dựa vào email body chưa xác minh.

### 22.4. Dữ liệu nhiều người

Một support note chứa tên hai người hoặc group report chứa nhiều learners. Xóa từng subject có thể cần redaction/segregation thay vì xóa toàn report. Đánh giá rights, retention obligations và data integrity; không dùng “delete all matching text” máy móc.

### 22.5. Corrected data

Nếu grade bị sửa, vendor assessment report có thể vẫn giữ version cũ. Đánh giá correction propagation, audit record retention và re-issue certificate, không xem việc xóa record cũ là toàn bộ xử lý.

### 22.6. Cross-tenant requests

SubjectRef phải được scoped với tenant/processor/controller context. Không dùng stable learner ID trùng giữa tenants rồi delete ở vendor wrong tenant. Test collisions, verified actor và data-mapping version.

### 22.7. Chứng nhận trạng thái

Trả lời người dùng có thể nêu data categories đã xử lý, nơi còn hợp lệ vì exceptions và hành động đang chờ, theo nghĩa vụ/contract. Không tiết lộ details của những subject khác hoặc internal security systems trong response.

### 22.8. Quy trình khi vendor không đáp ứng

Escalate theo DPA/SLA, document limitations, hạn transfers, mitigate exposure, review obligations và lựa chọn vendor; không tự trả “completed” vì nội bộ đã hoàn tất.

## 23. Vendor offboarding, contract termination và migration

### 23.1. Mọi exit cần một data disposition plan

Offboarding vendor là việc dừng sử dụng sản phẩm **và** xử lý những dữ liệu đã gửi. Cần inventory active/historical datasets, exports, admins, credentials, subprocessors, backups, evidence và new recipient.

### 23.2. Kế hoạch theo giai đoạn

```mermaid
flowchart TD
    PLAN["Exit decision + authorized scope"]
    FREEZE["Stop new transfers / lock configuration"]
    INVENT["Inventory vendor data and copies"]
    RETURN["Approved return/migration to new target"]
    REVOKE["Revoke integrations and accounts"]
    DELETE["Request disposition and preserve exceptions"]
    VERIFY["Verify live records and vendor assurance"]
    CLOSE["Close or track unresolved historical copies"]
    PLAN --> FREEZE --> INVENT --> RETURN
    RETURN --> REVOKE --> DELETE --> VERIFY --> CLOSE
```

Không phải mọi migration đi theo đúng thứ tự; có thể overlap để continuity. Nhưng **không được quên stop new ingestion**, exit artifacts và post-termination obligations.

### 23.3. Dual-run

Chạy vendor A và B đồng thời tạo hai nơi lưu; có thể cần time-bound exception/approval với intended data fields, owner, expiry và deletion tasks. Không giữ vendor A mãi để “phòng trường hợp rollback”.

### 23.4. Return/export copy

Export để chuyển sang vendor B có thể chứa toàn bộ học viên; data minimization, encryption, integrity, limited staff access, destination clearance và short TTL áp cho staging transfer files. Không đưa vào shared drive/CI artifacts.

### 23.5. Revoke credentials không bằng xóa dữ liệu

Disable API keys và webhook subscriptions ngăn truy cập/chuyển data tiếp trong một số scope; không purge vendor storage, consumer copies, customer downloads hay backups. Đây là action riêng cần evidence riêng.

### 23.6. Subprocessor history

Old vendor có thể đã gửi data cho cloud processor/analytics subprocessor; offboarding plan phải ghi follow-on handling và available assurances. Không xóa vendor khỏi inventory ngay khi tài khoản đóng nếu obligations còn.

### 23.7. Contract post-termination rights

Một số nghĩa vụ hỗ trợ audit, security, billing hoặc luật có thể tiếp tục sau termination. Phân biệt restricted preservation với normal active processing và kiểm hết hạn/review. Không suy “contract kết thúc là mọi bytes xóa tức thì” nếu exceptions có căn cứ.

### 23.8. Exit closure

```yaml
vendor_offboarding_result:
  exit_case_ref: VENDOR-EXIT-SYNTH-017
  vendor_ref: LEGACY-ANALYTICS-A
  new_transfer_status: STOPPED_VERIFIED
  credential_access_status: REVOKED_VERIFIED
  approved_data_return: COMPLETED_IN_SCOPE
  active_dataset_disposition: VERIFIED_IN_SCOPE
  backup_expiry_status: ASSURED_BY_CONTRACT_NOT_OBSERVED
  subprocessor_evidence: PARTIAL
  final_state: CLOSED_WITH_OPEN_ASSURANCE_ITEMS
```

Ví dụ cho thấy có thể đóng vận hành phần đã xong nhưng **không báo toàn bộ data physically purged**. Phải giữ owner và due dates cho open assurance items.

## 24. Security, monitoring và audit của bên nhận dữ liệu

### 24.1. Security controls là điều kiện hỗ trợ retention

Nếu third party có quyền ghi thêm data dù retention job đã xóa, policy thất bại. Hạn quyền API upload/append, token, topic access và ongoing sync; kiểm source/publisher lẫn vendor ingestion. Encryption giúp bảo vệ bytes, nhưng không tự hạn thời hạn lưu.

### 24.2. Access-control matrix

| Principal | Hoạt động cần | Không được mặc định |
| --- | --- | --- |
| App notification publisher | Send approved minimal dispatch | Read all vendor contact lists |
| Vendor retention adapter | Lookup/delete scoped records | Admin all tenants/products |
| Human investigator | View case-safe evidence | Download whole user dataset |
| Vendor support agent | Technical metadata cho case | Full raw learner data |
| Security auditor | Audit events/contract refs | Raw credentials hoặc private notes |
| Exit/migration worker | Export approved assets | Ignore expired/historical data |

Áp principle least privilege, scoped tokens/keys, rotation và access reviews; quyền thay đổi khi contract kết thúc hoặc people leave roles.

### 24.3. Data in transit và at rest

Dùng TLS/mTLS hoặc secure channel theo architecture; encryption at rest, key custody/rotation, access policies. Nhưng vendor được phép decrypt có thể dùng data lâu hơn; retention/secondary use phải được enforce bằng policy, contract và vendor controls, không chỉ crypto.

### 24.4. Logs, DLP và query exposure

Một HTTP API gửi contact payload tối thiểu nhưng reverse proxy/WAF/APM có thể log query string/body. Kiểm actual emitted logs và data collection endpoints; tránh raw email/score/auth tokens trong tracing baggage, metrics labels và support tickets. DLP findings nên ghi safe refs, không copy matched PII vào alert.

### 24.5. Permissions của evidence

Evidence ledger và deletion certificates có thể tiết lộ vendor names, subject mapping, security operations hoặc personal data. Phân quyền, integrity/audit, retention riêng; không public by default. Một file PDF chứng nhận delete có danh sách emails không nên được upload vào shared ticket.

### 24.6. Vendor incident assistance

Nếu vendor báo breach hoặc mất log coverage, retention assurance thay đổi: cần scope affected data/regions/subprocessors, protect evidence, pause transfers nếu rủi ro, xử lý credentials và legal/contract notifications. Đừng xóa forensic evidence trước khi authority review.

### 24.7. Monitoring downstream access

Một service user có quyền export datasets từ vendor có thể tạo offline copies không được catalog biết. Access logs, export approvals, egress/DLP và recipient inventory giúp phát hiện, nhưng coverage không tuyệt đối. Báo rõ source of evidence và gaps.

### 24.8. Contract alone không chặn incidents

Điều khoản giữ trong 30 ngày (giả lập) có thể không được hệ thống cấu hình nếu admin thay settings hoặc product upgrade. Kiểm effective tenant configuration, API output, deletion job evidence, access permissions và alerts.

## 25. Metrics và chứng minh hiệu lực retention

### 25.1. Hai chiều báo cáo

1. **Governance coverage:** Vendor/data/policy/contract/owner/subprocessor đã được inventory/review đến đâu?
2. **Execution coverage:** Requests, actual vendor outcomes, backup assurance, overdue work, positive/negative verification đã đến đâu?

Một vendor có DPA hoàn chỉnh vẫn chưa chứng minh deletion jobs chạy đúng.

### 25.2. Bảng metrics

| Chỉ số | Giải thích | Hạn chế |
| --- | --- | --- |
| `approved_vendor_inventory_ratio` | Vendors được review / known vendors | Shadow IT có thể thiếu |
| `vendor_dataflow_mapping_coverage` | Flows có classification/purpose refs | Mapping có thể stale |
| `retention_policy_binding_coverage` | Targets có policy đúng version | Không bảo đảm vendor thi hành |
| `vendor_subprocessor_unknown_count` | Chains chưa rõ | Không tự chứng minh unauthorized transfer |
| `deletion_requests_pending` | Instructions chưa completed | Có thể có holds hợp lệ |
| `vendor_ack_latency` | Thời gian vendor acknowledge | ACK khác execution |
| `verification_latency` | Thời gian kiểm postcondition | Phụ thuộc consistency/method |
| `overdue_target_count` | Target quá due | Cần phân loại exception |
| `partial_cases_count` | Có targets chưa resolved | Không tự là breach |
| `unverified_backup_copy_count` | Backup assurance thiếu | Không chứng minh physical bytes còn |
| `old_provider_open_items` | Issues sau offboarding | Có thể có lawful retention |
| `recreated_deleted_subject_findings` | Sync/replay gây resurrection | Test/sampling coverage giới hạn |
| `unauthorized_new_data_fields` | SDK/schema tăng fields | Chưa đo actual exposure |
| `approved_vendor_training_uses` | AI secondary uses được phép | Cần actual config/contract check |

### 25.3. Denominator minh bạch

```text
Known approved third parties: 12
Observed internal-to-vendor data flows: 27
Flows with versioned field contracts: 23
Known subprocessors reviewed: 18
Unobservable/legacy subprocessors: 4
Active disposition targets: 145
Verified in scope: 111
Approved retention exception: 12
Pending/unknown/overdue: 22
Overall assurance: PARTIAL
```

Các số liệu synthetic. Không cộng “verified” với “exception” thành “everything deleted”. Unknown vendor flows không biến thành zero.

### 25.4. Risk-weighted prioritization

Ưu tiên vendors có:

- Raw PII, identity docs, sensitive academic results hoặc secrets.
- Large-volume exports và multi-tenant shared data.
- Long retention, unclear backups, missing subprocessors.
- Irreversible external sharing/offline files.
- Per-subject deletion unavailable.
- AI training/secondary processing ambiguity.
- Breach history/control deficiencies theo evidence.

Không coi mọi vendor bằng nhau chỉ vì đều có contract.

### 25.5. Continuous reconciliation

So sánh:

- Internal transfer/outbox logs với known vendor ingestion.
- Source deletions/purpose expiry với vendor target states.
- Approved fields với SDK/events actual payload.
- Vendor current config và DPA/terms version.
- Vendor subprocessors/list và approved recipient set.

Giữ truy vấn tối thiểu, bảo vệ reconciliation metadata; không dùng full exports thường kỳ khi counts/IDs đủ.

### 25.6. Alerts

Nên alert khi deletion quá hạn, vendor API 401/403 hoặc retry exhaustion, backup assurance unknown quá lâu, new vendor/subprocessor, policy drift, old provider vẫn nhận events, raw PII xuất hiện ở integration logs, post-delete record reappears.

### 25.7. SLA reporting

Báo riêng **request creation**, **vendor acceptance**, **execution**, **verification**, **backup expiry**. Một con số “average deletion time” nếu không nêu mốc bắt đầu/kết thúc sẽ gây hiểu sai về compliance. Dùng event-based metrics với scope và contract version.

### 25.8. Limitations/unknowns

Nếu không có quyền kiểm vendor backups hoặc vendor chỉ cấp attestation annual, đó là assurance limitation. Không tự khẳng định thất bại hay thành công tuyệt đối. Có thể tăng controls trước transfer, contract obligations và vendor review frequency theo risk.

## 26. Case study A: Notification vendor còn contact sau khi account bị đóng

### 26.1. Bối cảnh

Email provider A có contact list, suppression list và delivery logs. Nền tảng học tập xóa `learner_profile.email` khi account đóng và gửi một webhook `AccountClosed`, nhưng webhook không gọi deletion API. Provider vẫn có contact record từ campaign cũ.

### 26.2. Mục đích và dữ liệu

| Data scope | Initial purpose | Lifecycle question |
| --- | --- | --- |
| Contact address | Gửi thông báo tài khoản | Còn cần sau account close không? |
| Delivery status | Retry/support/audit | Có thể giữ metadata thay raw address? |
| Suppression entry | Chặn gửi sai/không mong muốn | Cần giữ minimal suppression proof hay xóa? |
| Email body/header | Gửi template | Vendor logging/retention thế nào? |
| Message retries | Deliver pending job | Đã dừng gửi sau purpose expiry? |

Suppression list có thể có vai trò bảo vệ để không gửi liên lạc không được phép; không tự xóa mù quáng và khiến vendor gửi lại. Cần hiểu luật/purpose/vendor semantics, tối thiểu hóa và hạn use.

### 26.3. Thiết kế sai

```text
Internal account deletion: SUCCESS
Vendor contact deletion: NOT REQUESTED
Old campaign records: UNKNOWN
Backup retention: UNKNOWN
Case reported to learner: "Everything deleted"
```

Đây là báo cáo sai. Thực thi tại source không bao phủ vendor.

### 26.4. Thiết kế lại

1. Data catalog link `learner_ref` ↔ vendor contactId theo tenant.
2. Purpose expiry phát case và targets riêng contact/delivery logs/retry queue.
3. Policy evaluator kiểm exceptions (ví dụ minimal opt-out suppression).
4. Adapter gọi vendor API đúng account/dataset/version.
5. Poll job hoặc query state để verify active list không retrievable.
6. Ghi backup/log assurance riêng theo contract.
7. Ngừng future sync, retries/scheduled campaign gửi tới subject.
8. Report partial/verified đúng scope, không hứa quá mức.

### 26.5. Event payload tối thiểu

```json
{
  "eventId": "EVT-SYNTH-017",
  "eventType": "VendorContactDispositionRequested",
  "caseRef": "CASE-SYNTH-017",
  "targetRef": "VENDOR-CONTACT-SYNTH-017",
  "scopeRef": "ACCOUNT_NOTIFICATION_CONTACT",
  "policyVersionRef": "third-party-retention-v4"
}
```

Không gửi raw email vào topic chung. Adapter authorized resolve vendorId/token, còn credential ở protected secret store.

### 26.6. Verification

- Active contact list không còn record trong scope expected.
- Scheduled/retry job không gửi tiếp.
- Vendor logs/backup policy được ghi riêng và có evidence tùy capability.
- Internal sync không re-upload contact.
- Suppression/exceptions có reason/expiry/owner.
- Không có raw address trong retention ledger/logs.

### 26.7. Negative tests

Test learner A/tenant A không làm xóa contact B; deleted A không bị nightly sync tái tạo; HTTP 202 không tự mark verified; 404 do wrong auth không qua; retry cùng commandRef không gây sai side effects; hold thực sự tạm dừng disposition đúng scope.

### 26.8. Bài học

**Xóa contact ở nguồn không xóa vendor contact list hay retry payload**. Đồng thời, xóa mọi record không phân biệt có thể phá suppression/security purpose hợp lệ. Retention phải được model theo **từng mục đích, field và vendor store**.

## 27. Case study B: Assessment vendor giữ dữ liệu điểm và chứng chỉ sau hết hợp đồng

### 27.1. Bối cảnh

Vendor chấm bài nhận `learner_ref`, answer scripts, rubric và grade outcomes. Một partner chứng chỉ nhận certificate claims, PDF/file refs và API verification. Khi hợp đồng assessment kết thúc, tổ chức chuyển sang vendor mới. Team migration chỉ export một bản gradebook và thu hồi API key cũ.

### 27.2. Rủi ro còn lại

- Old vendor còn raw submissions, attachments và generated reports.
- Certificate validation API vẫn accessible hoặc PDFs đã phát hành có offline copies.
- Subprocessor backup chứa old database.
- Vendor support tickets giữ trích đoạn bài làm.
- SSO access bị disable nhưng vendor admin workspace chưa closed.
- Analytics/export job cũ vẫn gửi data từ webhook queue.

### 27.3. Data categories và nghĩa vụ

`learner_ref` là stable linkable ID; `answer_script` và `score` là academic records; `certificate_doc` có thể chứa tên/định danh; `vendor_security_audit` có purpose riêng. Cần đánh giá retained records cho grade appeals/security/legal requirements theo policy, không tự xóa mọi trường ngay lập tức hoặc giữ mọi thứ “just in case”.

### 27.4. Offboarding plan

```yaml
assessment_vendor_exit:
  exit_case_ref: EXIT-SYNTH-ASSESSMENT-017
  old_vendor_ref: GRADING-VENDOR-A
  new_vendor_ref: GRADING-VENDOR-B
  transfer_scope_ref: APPROVED_GRADE_MIGRATION-v2
  source_contract_ref: assessment-contract-v3
  activities:
    - STOP_OLD_NEW_INGESTION
    - EXPORT_APPROVED_FIELDS
    - VERIFY_MIGRATION_INTEGRITY
    - REVOKE_INTEGRATIONS
    - ISSUE_SCOPED_DISPOSITION_REQUESTS
    - REVIEW_ARCHIVAL_EXCEPTIONS
    - VERIFY_VENDOR_AND_BACKUP_ASSURANCE
  pending_approvals:
    - ACADEMIC_RECORD_RETENTION
    - CERTIFICATE_VERIFICATION_CONTINUITY
```

Chỉ minh họa planning, không tự chạy.

### 27.5. Integrity không được hy sinh

Khi migrate scores, kiểm đúng người, tenant, khóa học, version/chấm lại, certificate status và appeals. Không dùng randomization làm mất tính chính xác trong dữ liệu nghiệp vụ thật; nếu muốn test, dùng synthetic fixtures.

### 27.6. Exit evidence

```text
Old vendor new ingestion: STOPPED_VERIFIED
Approved migration data: VERIFIED_FOR_SCHEMA_AND_COUNTS
Old raw submission live store: VENDOR_EXECUTION_CONFIRMED
Certificate records: RETAINED_WITH_APPROVED_PURPOSE
Backup copies: CONTRACT_ASSURANCE_ONLY
Support ticket attachments: VERIFY_PENDING
Overall: PARTIAL / OPEN_ITEMS
```

Không gọi all erased vì grade certificate purpose hợp lệ còn hoặc attachments chưa kiểm. Thông tin về offline certificates đã tải có limitations riêng.

### 27.7. Negative tests

Old vendor API credentials không còn được dùng, nhưng protected records/hold vẫn truy cập được bởi authority nếu cần. New vendor không nhận unrelated support/identity data. Re-run old webhook không tái tạo grade record. A/B tenant mapping không va chạm. Downloaded migration file có expiry và cleanup verified.

### 27.8. Bài học

**Offboarding cần vừa giữ đúng dữ liệu có nghĩa vụ, vừa chấm dứt active sharing và xử lý bản sao cũ.** Revoke API key là access control, không phải retention completion.

## 28. Case study C: Analytics/AI vendor và nguy cơ không xóa được dữ liệu dẫn xuất

### 28.1. Bối cảnh

Learning platform gửi raw events có `learner_hash`, `course_id`, `submitted_at` và `support_summary` vào analytics SaaS, đồng thời tạo embeddings từ support notes ở một AI/vector service. Người học rút khỏi optional analytics purpose. Tổ chức ngừng gửi events mới nhưng không biết data trong features, training experiments, vector indexes, report exports và vendor logs đã được xử lý chưa.

### 28.2. Vấn đề ban đầu

`learner_hash` vẫn linkable; `course_id` hiếm + timestamps có thể tái nhận diện; vector/summary có thể chứa nội dung PII; SaaS dashboards chỉ hiện aggregate không chứng minh raw events không tồn tại. Provider AI terms về prompt retention/training tùy product/config chưa được review ở phiên bản đang chạy.

### 28.3. Pre-transfer redesign

- Tắt optional tracking khi purpose không còn.
- Dùng aggregate approved metrics tại source nếu đủ.
- Không đưa raw support notes vào analytics dataset.
- Hạn RAG corpus, input fields, prompt logs và tool outputs.
- Lưu lineage: source → event/token → feature store → vector chunks → outputs.
- Review secondary use/training terms theo service/contract version.

### 28.4. Retention workflow

```mermaid
flowchart LR
    TRIGGER["Analytics purpose ended"]
    STOP["Stop future event capture"]
    RAW["Vendor raw event disposition"]
    FEAT["Derived features / reports"]
    VECT["Vector chunks and index"]
    LOGS["Prompts, outputs and logs review"]
    BACK["Backup / model limitation assessment"]
    EVI["Per-target evidence + open gaps"]
    TRIGGER --> STOP
    STOP --> RAW --> EVI
    STOP --> FEAT --> EVI
    STOP --> VECT --> EVI
    STOP --> LOGS --> EVI
    STOP --> BACK --> EVI
```

### 28.5. Models khác row-store

Nếu data đã được dùng train model, deletion/unlearning cần capability review. Không hứa model weights không còn influence chỉ vì vector record đã xóa; nêu rõ giới hạn và lựa chọn ngăn future use, retraining/unlearning nếu phù hợp với thực tế vendor.

### 28.6. Evidence matrix

| Target | Evidence khả dụng | Hạn chế |
| --- | --- | --- |
| Raw analytics events | API delete job + scoped readback | Có thể chưa xét cold copies |
| Feature store | Index lookup by versioned feature keys | Có thể thiếu offline snapshots |
| Vector index | Chunk ID count/readback | Không tự xử lý model weights |
| Prompts/logs | Vendor attestation/config | Không phải luôn per-prompt visibility |
| Training experiments | Contract/product-specific capability | Không hứa unlearning tuyệt đối |
| Backups | Vendor lifecycle assurance | Không direct physical verification |

### 28.7. Negative tests

Một user đã opt-out không phát events mới; nightly ingestion không re-create; unknown version không tự public; synthetic note có canary không lộ sang partner index; deletion job accepted không thành verified; backup/model limitations được report.

### 28.8. Bài học

**Third-party retention cho analytics/AI phải bao phủ raw inputs, outputs, features, vectors, logs và khả năng tái tạo**, không dừng ở bảng subject profile; model weights có đặc tính khác database rows nên cần nói đúng khả năng kiểm chứng.

## 29. Incident response khi vendor giữ dữ liệu quá hạn hoặc xử lý trái mục đích

### 29.1. Tín hiệu

- Vendor vẫn trả personal data sau khi deletion đã báo completed.
- New SDK tự gửi thêm email/device IDs không nằm trong approved field contract.
- Old provider vẫn nhận webhook sau termination.
- Subprocessor mới được thêm mà không qua review theo contract.
- AI vendor lưu prompt/logs hoặc dùng data theo điều khoản khác approved processing purpose.
- Backup restore làm deleted subject reappear.
- Vendor admin/export account tải nhiều records ngoài purpose.
- Deletion API credential expired khiến jobs overdue.
- DPA/retention config không khớp current vendor service version.

Không phải finding nào cũng chứng minh vi phạm pháp luật hay unauthorized disclosure; cần scope, evidence, role và obligations assessment.

### 29.2. Quy trình

```mermaid
flowchart TD
    DET["Detect possible retention violation"]
    SC["Scope vendor, contracts, data classes, tenants"]
    CON["Contain new transfers / revoke unsafe access"]
    EVI["Preserve protected minimum evidence"]
    MAP["Trace recipients/subprocessors/logs/backups"]
    RES["Evaluate confirmed vs possible effects"]
    FIX["Repair policy, API, retention configs, vendor workflow"]
    TEST["Retest actual postconditions"]
    OBL["Evaluate contractual/legal notification and holds"]
    CLOSE["Close or track open scope/assurance gaps"]
    DET --> SC --> CON --> EVI --> MAP --> RES --> FIX --> TEST --> OBL --> CLOSE
```

Containment có thể diễn ra song song với evidence preservation. Không chờ điều tra xong mới ngừng field overcollection đang diễn ra, nhưng tránh xóa chứng cứ có hold hợp lệ.

### 29.3. Credential compromise

Nếu vendor API token lộ trong logs, rotate/revoke theo incident policy, xác định quyền cụ thể và phạm vi sử dụng có evidence. Không copy token vào email/chat để trao đổi. Một token đã revoke không xóa dataset/vendor copy đã tạo trước.

### 29.4. Vendor unavailability

Vendor bị outage và không thực thi deletion: giữ target ở `RETRY_PENDING/OVERDUE/UNKNOWN`, stop/limit new transfers theo risk, escalate contract contacts và ghi time-based SLA stage. Không tự “completed” vì queue đã gửi.

### 29.5. Third-party breach

Nếu vendor báo breach, cần phân biệt data từng được gửi, có thể còn lưu, actual impacted scope, subprocessors, export/access logs, unknown coverage và obligations. Dùng protected case evidence; không yêu cầu vendor gửi full personal dataset qua public ticket để “xác minh”.

### 29.6. Historical data

Sửa retention setting từ hôm nay không tự xóa historic backups/exports. Phải xử lý versioned assets, old DPA/terms, recipients và copies trong incident scope; phân biệt chính sách hiện tại với thời kỳ xảy ra lỗi.

### 29.7. Có thể cần pháp lý/hợp đồng

Luật/quy định, nghĩa vụ báo cáo, legal hold, data subject rights và trách nhiệm controllers/processors khác theo jurisdiction/context. Không áp một deadline giả định cho mọi sự cố. Security/privacy/legal owners xác định scope và timing.

### 29.8. Đóng incident đúng mức

Một case có thể kết thúc phần kỹ thuật và giữ các assurance items còn theo dõi. Báo:

```text
confirmed finding: vendor contact active after deletion due
containment: new transfers disabled
live data remediation: VERIFIED_IN_SCOPE
backup assurance: VENDOR_ATTESTATION_ONLY
subprocessor evidence: PARTIAL
legal review: COMPLETED_FOR_THIS_CASE
remaining action: review on stated due date
```

Không biến `PARTIAL` thành `ALL_COPIES_PURGED` vì muốn dashboard xanh.

## 30. Ma trận kiểm thử chấp nhận Third-party retention

### 30.1. Inventory, purpose và contract

| Test | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| Vendor inventory | Approved vendors được list | Có owner/role/purpose |
| Shadow vendor | Unapproved file share được phát hiện | Incident/triage, không coi catalog complete |
| Purpose mismatch | Analytics vendor nhận support note | Reject/contain |
| Field projection | Notification payload có grade | Contract test fail |
| Unknown field | SDK thêm deviceId | REVIEW_REQUIRED |
| New subprocessor | Vendor notice cập nhật | Review impact/region/purpose |
| Vendor role changed | New independent use clause | Legal/privacy reassessment |
| DPA version drift | Terms updated | Re-review current config/contract |
| Data residency change | New region | Transfer/security review |
| Retention unsupported | Vendor không delete per subject | Block/mitigate under authority |
| Training defaults | AI feature bật secondary use | Check approved terms/config |
| Contract terminated | New calls còn gửi data | Stop and incident |
| Offboarded vendors | Old dataset còn | Track open disposition |

### 30.2. Policy/clock/triggers/holds

| Test | Input | Kết quả |
| --- | --- | --- |
| Purpose completed | Notification delivered | Correct policy evaluation |
| Original vs retry timestamp | Same event redelivered | Retention clock not refreshed wrongly |
| Delayed ingestion | Old event late | Late-event rule applied |
| Missing trigger | No caseClosedAt | REVIEW_REQUIRED, not arbitrary date |
| Timezone boundary | Daylight/calendar change | Correct cutoff |
| Leap-day rule | Calendar-based duration | Deterministic expected date |
| Legal hold | Hold active | Disposition paused only in scope |
| Hold release | Hold removed | Policy re-evaluated |
| Overlapping obligations | Same field 2 purposes | Correct precedence/segregation |
| Policy v1→v2 | Existing old records | Effective-version semantics documented |
| Exception expiry | Temporary migration hold | Escalate/trigger disposition |
| Unknown legal basis | Ambiguous preservation | Review rather than blind delete/retain |
| Wrong trigger | Contract end vs event time | Detection/decision correction |

### 30.3. Orchestration và vendor API

| Test | Tình huống | Kết quả |
| --- | --- | --- |
| No authority | Caller sends vendor delete | Denied, audit |
| Wrong tenant mapping | A maps to B vendor ID | Prevent deletion |
| Target stale | Contract/policy version changed | Reject/re-evaluate |
| Hold race | Hold created after claim | Dispatch re-check blocks |
| Concurrent scheduler | Two workers claim same target | At-most-one claim/duplicate-safe |
| Outbox rollback | Case creation transaction fails | No orphan publish |
| Duplicate command | Same commandRef twice | Idempotent target effect |
| 202 accepted | Vendor async job | NOT verified yet |
| 204 no content | Ambiguous endpoint semantics | Contract-specific interpretation |
| 404 wrong credentials | Readback absent | Must not count verified |
| Rate limit 429 | Many targets | Backoff and deadline monitoring |
| 401/403 | Credential invalid | Escalation, no infinite spam |
| Network timeout | Response unknown | Reconcile before dangerous retry |
| Vendor job failed | Explicit failure | RETRY/PARTIAL, not success |
| Vendor account closed | API unavailable | Contract offboarding path |
| Policy service outage | Unknown authorization | Safe failure |
| Retry after hold | Hold status changed | Revalidate |

### 30.4. Verification và evidence

| Test | Tình huống | Kết quả |
| --- | --- | --- |
| Read-after-delete | Correct tenant/id/scope | Non-retrievable in tested scope |
| Wrong scope verifier | Query wrong region | UNKNOWN, not PASS |
| Eventual consistency | Index delayed | Verify after documented window |
| Vendor attestation | No API to inspect backup | ASSURED_BY_ATTESTATION, not physical proof |
| Partial records | Contact gone, logs stay | PARTIAL/exception |
| Unknown backup | Vendor no info | UNKNOWN_BACKUP_COVERAGE |
| Subprocessor reply | A says B done | State evidence type/limits |
| Audit raw PII | Retention log has email | Test fail |
| Evidence replay | Same certificate reused for unrelated case | Reject scope mismatch |
| Manual “done” flag | Operator overrides without proof | Restricted/approved workflow |
| Approved exception | Hold data retained | Explicit exception state |
| Completion report | Target still pending | Overall not deleted |

### 30.5. Downstream/copies/lifecycle

| Test | Tình huống | Kết quả |
| --- | --- | --- |
| Scheduled sync | Deleted subject re-uploaded | Gate blocks |
| Kafka replay | Historical event resurfaces | Tombstone/reconciliation |
| Read replica | Vendor deletion asynchronous | Convergence checked |
| Search index | Raw data gone, index hit remains | Additional disposition |
| Immutable backup | Restore old snapshot | Reapply deletion ledger before service |
| Object versioning | Delete current file only | Historical versions tracked |
| Signed link | URL revoked | Not claim offline copies erased |
| Shared drive export | Old CSV exists | Inventory/recipient follow-up |
| Vendor logs | Raw email in proxy traces | Separate retention controls |
| Subprocessor | Old storage remains | Contract assurance tracked |
| Offboarding | Old webhook subscription | Disable and verify |
| Migration temp file | Full gradebook export | TTL/cleanup and restricted access |
| AI feature store | Input deleted | Feature/embedding lineage evaluated |
| Model weights | Vendor says unlearning done | Capability/evidence limitations recorded |

### 30.6. Positive cases

Controls không chỉ chặn:

- Vendor được phép nhận đúng minimal event và gửi thông báo.
- Grade vendor giữ evidence hợp lệ trong purpose/hold, nhưng không dùng unrelated marketing.
- Contact subject được xóa sau purpose expiry khi không còn reason giữ.
- Retry vendor API idempotent, audit state không mâu thuẫn.
- Scoped read-after-delete xác nhận record absent đúng ID/account.
- Aggregated partner report được duyệt vẫn cung cấp utility và privacy constraints.
- Offboarding chuyển dữ liệu hợp lệ, kiểm integrity và dừng nguồn cũ.

### 30.7. Synthetic test fixtures

```yaml
retention_integration_fixture:
  mode: SYNTHETIC_ONLY
  tenants: [SYNTH-TENANT-A, SYNTH-TENANT-B]
  subjects: [SYNTH-LEARNER-A1, SYNTH-LEARNER-B1]
  vendors:
    - fake-notification-provider
    - fake-assessment-provider
    - fake-analytics-provider
  scenarios:
    - purpose_expired
    - active_hold
    - vendor_202_async
    - wrong_tenant_404
    - retry_429
    - backup_unknown
    - subject_resurrected_by_sync
    - vendor_offboarding
    - policy_version_changed
  forbid_real_personal_data: true
```

Không dùng người thật/production credentials để kiểm thử deletion end-to-end. Với vendor sandbox, xác minh dữ liệu giả không bị route sang production và xác định sandbox retention/terms.

### 30.8. Trạng thái test

```text
PASS: expected postcondition observed in the tested scope
FAIL: incorrect retention/access behavior observed
UNKNOWN: vendor/store/scope cannot be verified
REVIEW_REQUIRED: contract/authority/exception unresolved
NOT_APPLICABLE: scoped out with documented reason
```

Không xếp UNKNOWN thành PASS hay FAILED theo cảm tính; cần owner và next action cho gap.

## 31. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai | Cách tiếp cận |
| --- | --- | --- |
| “Database đã xóa thì vendor cũng xóa.” | Copies/queues/logs độc lập | Third-party lineage và disposition |
| “Vendor là SaaS nên họ tự chịu hết.” | Vai trò/pháp luật/contract phụ thuộc purpose | RACI + DPA/capability |
| “Mọi vendor đều là processor.” | Có thể independent/joint controller | Phân tích vai trò theo activity |
| “Một DPA áp cho mọi mục đích.” | Terms/roles/categories thay đổi | Purpose/version-specific review |
| “Có DPA tức hệ thống đã enforce.” | Contract khác runtime | Verify API/config/actual outputs |
| “Vendor gửi email xóa xong là physical purge.” | Attestation có phạm vi/giới hạn | Ghi exact evidence type |
| “HTTP 202 nghĩa đã xóa.” | Chỉ accepted job | Poll/verify |
| “HTTP 404 nghĩa đã xóa.” | Có thể wrong ID/scope/permissions | Verify identity + retrievability |
| “Không tìm thấy trong API là không còn backup.” | Hidden archives/replicas | Backup assurance separately |
| “Xóa file primary tức hết mọi object versions.” | Versioning/replicas/exports | Per-target verification |
| “Revoke signed URL tức file bị xóa.” | Access revoke khác delete | Track remaining copies |
| “Hết hợp đồng thì mọi dữ liệu xóa ngay.” | May have justified post-term obligations | Exit plan + exceptions |
| “Trả data lại cho mình nghĩa vendor xóa.” | Return creates new copy, vendor may retain | Return/deletion separate |
| “Subprocessors luôn tự nhận deletion.” | Chain/contract and tooling vary | Flow-down + evidence |
| “Danh sách subprocessor hiện tại đủ lịch sử.” | Previous recipients/copies remain | Versioned historical inventory |
| “Vùng lưu trữ được duyệt = retention compliant.” | Region không hạn duration | Separate location/TTL/access |
| “Không có email thì anonymous.” | Stable IDs/QIs/embeddings linkable | Context/risk assessment |
| “SHA-256 email làm public dữ liệu.” | Dictionary and linkage risk | Purpose-scoped token/HMAC review |
| “Aggregate luôn an toàn.” | Small groups/cross-release | Disclosure review |
| “AI provider luôn dùng mọi prompt train.” | Terms/config khác theo product | Verify current contract/settings |
| “AI provider không bao giờ train.” | Không thể suy mọi account/service | Verify exact product/terms |
| “Xóa prompt nghĩa model quên 100%.” | Model weights/history/derivatives khác row-store | Capability/limitations |
| “Vector float[] không phải personal data.” | May encode semantic/linkability | Derived classification |
| “SDK chỉ thu fields mình gọi.” | Auto-collection có thể bật | Inspect actual network output |
| “Partner chỉ có dashboard aggregate.” | Raw events ở upstream | Inventory underlying stores |
| “Retention là một TTL cho mọi dataset.” | Multiple purposes/legal duties | Matrix per category and trigger |
| “Clock tính từ updated_at luôn đúng.” | Retry/update khác trigger hợp lệ | Explicit event/purpose trigger |
| “Một retry cho thêm retention window.” | Có thể kéo dài vô hạn | Preserve original semantics |
| “Hết purpose nghĩa xóa cả audit bắt buộc.” | Nghĩa vụ giữ có thể khác | Minimal justified exceptions |
| “Legal hold cho phép dùng data cho marketing.” | Hold chỉ preservation | Separate processing rights |
| “Legal hold có thể blanket vô hạn.” | Scope/owner/review cần rõ | Scoped, time-reviewed hold |
| “SubjectRef opaque là không nhạy.” | Linkable + mapping | Restricted ledger/catalog |
| “Dùng email làm deletion key tiện hơn.” | PII trong commands/logs | Protected lookup at adapter |
| “Chỉ cần role có delete API là đủ.” | Wrong account/tenant risk | Verified mapping/resource scope |
| “Một deletion job luôn exactly-once.” | Networks/retries/worker crash | Idempotency/reconciliation |
| “Queue message sent nghĩa vendor received.” | Transport failure/gaps | Distinct timestamps/stages |
| “Giao dịch DB đảm bảo cả vendor API atomic.” | External system không ở cùng transaction | Outbox + eventual consistency |
| “SQL SKIP LOCKED giải quyết mọi race.” | Hold/policy đổi ngoài transaction | Dispatch revalidation |
| “Không thấy record sau delete nghĩa hết mọi nơi.” | Query scope/replicas/backups limited | Partial evidence |
| “Không phản hồi sau SLA nghĩa vendor đã xử lý.” | Unknown/overdue | Escalate, never auto-PASS |
| “Cứ xóa tất cả theo subjectRef là đúng.” | Multi-subject records/other holds | Scoped decision and accuracy |
| “Xóa stale grade luôn tốt.” | Academic integrity/appeal evidence | Correct retention obligations |
| “Tắt webhook là xong offboarding.” | Historical data still stored | Exit disposition and proof |
| “Old provider không còn active = zero copies.” | Backups, logs, exports, subprocessors | Historical inventory |
| “CI unit test mock API là full deletion verification.” | Chưa test vendor semantics/copies | Integration + assurance scope |
| “Vendor audit report chứng minh từng record đã purge.” | Audit covers controls/time window | Match evidence type |
| “0 overdue items là full compliance.” | Unknown vendors/coverage gaps | Denominator and risk review |
| “Không có DLP alert nghĩa không có shadow transfer.” | Detection coverage/false negatives | Inventory and human process |
| “Mọi data subject request phải xóa mọi thứ.” | Rights, identity, exceptions vary | Case-specific lawful decision |
| “Nên log full email để chứng minh đã xóa.” | Ledger tạo PII copy mới | Safe refs/attestation |
| “Khi vendor incident thì xóa evidence ngay.” | Có hold/forensic obligations | Contain and preserve minimum |
| “Một contract v1 approval tự áp cho v2.” | Terms/dataflow/capability changed | Version-bound review |

## 32. Câu hỏi thường gặp

**Q1. Third-party retention khác internal retention?** Internal retention kiểm data ở systems do tổ chức vận hành; third-party retention thêm vendor responsibilities, contracts, processors/subprocessors, limited observability, external APIs/copies và verification.

**Q2. Vendor có phải luôn là processor?** Không. Vai trò phụ thuộc mục đích/cách xử lý và luật/hợp đồng; một tổ chức có thể có nhiều vai trò ở các workflows.

**Q3. DPA có phải bằng chứng mọi data đã được xóa?** Không. DPA là legal/governance mechanism, còn execution evidence cần API/workflow/attestation/verification.

**Q4. Retention trigger là gì?** Mốc bắt đầu tính thời hạn, ví dụ purpose completion, record creation hoặc contract termination theo policy cụ thể.

**Q5. “Giữ 30 ngày” đủ mô tả retention chưa?** Chưa; cần data scope, trigger, action, exceptions, verification và contract capabilities. Con số chỉ minh họa nếu chưa xác định basis.

**Q6. Xóa source DB có làm vendor xóa không?** Không tự động, trừ khi integration workflow thực sự thông báo/điều phối và vendor thực thi đúng scope.

**Q7. API deletion trả 202 nghĩa là gì?** Thường là request accepted cho xử lý, không tự chứng minh execution/verification; xem exact API contract.

**Q8. 204 có chắc mọi bản sao đã purge?** Không. HTTP status chỉ thể hiện semantics endpoint; backups/logs/subprocessors cần review riêng.

**Q9. Vendor API trả 404 thì record đã xóa?** Có thể do wrong account, tenant, permissions hoặc ID. Verify scope, credential, mapping và expected state.

**Q10. Có cần xóa data trong vendor backups ngay không?** Phụ thuộc khả năng, policy, luật/hợp đồng và backup lifecycle. Cần restricted access, expiry/reconciliation, không tuyên bố physical purge khi chưa có bằng chứng.

**Q11. Vendor không hỗ trợ per-user delete thì sao?** Re-evaluate vendor suitability, data minimization, alternative design/provider, contract/capability và legal basis; không đánh dấu completed bằng cách bỏ qua.

**Q12. Subprocessor là ai?** Một bên được vendor processor dùng xử lý dữ liệu theo chain; obligations và notification phụ thuộc vai trò/law/contract.

**Q13. Tổ chức có thể kiểm trực tiếp subprocessor disk không?** Thường không; có thể dựa assurance/audit/contract theo scope, nói rõ giới hạn và tăng controls nếu risk cao.

**Q14. Vendor gửi deletion certificate thì đủ chưa?** Là một evidence type, cần kiểm phạm vi, authority, data categories, date, assumptions và những copies ngoại lệ; không tự là forensic proof physical purge.

**Q15. Independent controller có phải làm theo mọi lệnh xóa của bên gửi?** Không tự động; cần xét vai trò và nghĩa vụ độc lập theo luật/hợp đồng. Không hứa thay điều vendor không thuộc authority của mình.

**Q16. Hold có nghĩa gì?** Preservation exception có căn cứ, giới hạn scope/review, không cho phép unrelated business use.

**Q17. Một record nhiều mục đích thì retention tính thế nào?** Cần map purpose/categories và obligations, có thể tách records/fields/archives hoặc áp policy precedence và restricted use.

**Q18. Consent withdrawal luôn xóa toàn bộ vendor data?** Không thể khái quát; xem mục đích, lawful basis, exceptions và rights applicable. Nhưng phải dừng xử lý theo purpose không còn được phép.

**Q19. Retention có tự refresh khi event retry?** Không mặc định; phải theo trigger policy, tránh kéo dài data vô hạn do re-delivery.

**Q20. Dùng UTC có giải quyết hết deadline không?** Giúp lưu timestamp nhất quán; vẫn phải định nghĩa calendar days, business days, timezone legal trigger và leap/daylight scenarios.

**Q21. Có nên đưa raw email vào deletion event?** Hạn tối đa; dùng safe subject/target refs trong queue, vendor adapter resolve trong trusted boundary nếu API cần.

**Q22. Opaque ID có anonymous không?** Không, nếu vẫn linkable/mappable đến subject; bảo vệ như sensitive reference.

**Q23. Vendor SDK analytics có thể thu gì?** Theo config/product có thể có IDs, IP, device data, events, custom attributes. Cần kiểm actual network traffic/fields, không chỉ docs.

**Q24. Aggregated reports có thể giữ lâu hơn raw data?** Có thể nếu disclosure assessment và purpose/contract cho phép; không tự public chỉ vì là aggregate.

**Q25. Hash email đủ để tránh rights/retention không?** Không. Linkability/dictionary risks vẫn có; xử lý theo context.

**Q26. Xóa prompt khỏi API provider có xóa model weights?** Không thể suy; training/unlearning khác row deletion, capability/terms cần review.

**Q27. Có phải AI vendor luôn dùng input để train?** Không; chính sách phụ thuộc sản phẩm/contract/settings/version. Cần xác minh current option.

**Q28. Vector embeddings cần retention không?** Có thể có vì derived data có linkability/inference risk; quản lý source-to-chunk-to-index lineage.

**Q29. Nếu chỉ dùng vendor dashboard, có raw data không?** Có thể vendor vẫn lưu events; kiểm dataflow, not UI alone.

**Q30. Offboarding kết thúc khi đã revoke API key?** Không. Cần stop transfers, export/migrate đúng scope, disposition historical data và assurance.

**Q31. Có thể giữ data ở old vendor để rollback?** Chỉ nếu time-bound purpose/authority rõ, controls và expiry; không blanket indefinite.

**Q32. Vendor backup restore có thể làm deleted records trở lại?** Có nếu không reconcile deletion ledger/tombstones; cần restore guard theo năng lực vendor.

**Q33. Evidence ledger có được chứa email không?** Nên lưu safe refs, scope, outcome, contract/policy versions; nếu direct ID thật cần, dùng protected mapping với quyền/TTL phù hợp.

**Q34. Khi vendor không trả lời thì đánh dấu gì?** UNKNOWN/OVERDUE/ESCALATION, không PASS; cần owner và next action.

**Q35. Exactly-once delivery có chắc không?** Không tự có với queues/outbox/external API; dùng idempotency, durable state và reconciliation.

**Q36. Làm sao tránh xóa sai tenant?** Verified actor/resource/tenant mapping, versioned vendor ID, authorization, negative tests và scope recheck trước dispatch.

**Q37. Tại sao cần kiểm hold lại ngay trước dispatch?** Hold/policy có thể thay đổi sau scheduling; một quyết định cũ không nên tự điều khiển hành động destructive.

**Q38. Tại sao cần audit theo target?** Một case có nhiều vendors/stores/copies với trạng thái khác nhau; aggregate “done” che gaps.

**Q39. Nếu read-after-delete trả không có dữ liệu thì đã chứng minh gì?** Không retrievable theo chính query/identity/scope/thời điểm đã kiểm; không phải physical purge mọi backups.

**Q40. Vendor attest khác customer verify?** Attestation là cam kết/assurance có phạm vi; customer verify dựa observation trong quyền của họ. Ghi loại evidence chính xác.

**Q41. Nếu một subprocessor unknown thì có nghĩa breach?** Không tự động; là coverage gap cần review/mitigation, không chứng minh có hay không unauthorized transfer.

**Q42. Shadow IT xử lý sao?** Discovery/DLP/procurement/governance, stop unapproved sharing, assess recipient copies/incident và đưa vào inventory.

**Q43. Có thể xóa mọi delivery logs không?** Cần phân biệt raw content, security/transaction evidence, obligations và minimal metadata; quyết định theo purpose/law/contract.

**Q44. Khi vendor báo breach cần làm gì?** Contain active transfers/access, scope affected records/regions/subprocessors, preserve minimum evidence, assess legal notifications và fix controls.

**Q45. Một hợp đồng mới tự áp cho dữ liệu cũ?** Không mặc định; phải có policy version/effective rules và legal/contract review.

**Q46. Retention KPIs đẹp có chứng minh compliance?** Không nếu không rõ denominator, unknown vendors, audit coverage và actual execution.

**Q47. Cần test vendor deletion như thế nào?** Synthetic records, controlled API call, asynchronous status, scoped readback và limitation notes; không dùng real subject data tùy tiện.

**Q48. Có nên đặt một duration chung cho mọi vendor?** Không nếu categories/purposes/regulations khác; cần retention matrix và trigger semantics.

**Q49. Data subject cần được thông báo gì?** Theo rights/contract/luật áp dụng; tránh hứa deletion beyond evidence và không lộ dữ liệu của người khác.

**Q50. Bước đầu tiên để triển khai là gì?** Inventory vendors/dataflows/roles/purposes, giảm fields transfer, lập contract/retention matrix và kiểm deletion capability trước khi kết nối production.

## 33. Bài tập thực hành theo chủ đề

Giả sử một nền tảng học tập có Spring Boot/PostgreSQL, Kafka events, email provider A, assessment vendor B, analytics SaaS C, AI provider D và cloud storage/subprocessors. Chỉ sử dụng **data synthetic và vendor sandbox được phê duyệt**; không gọi API xóa production users khi chưa có quyền.

### 33.1. Vai trò, purpose và inventory

1. Phân biệt processor, subprocessor, independent controller trong từng hoạt động xử lý.
2. Tạo vendor inventory gồm purpose, recipients, roles và legal/contract version.
3. Lập dataflow map từ learner profile đến email vendor và backups.
4. Tìm các trường không cần trong payload gửi notification provider.
5. Xác định categories của grade/answer script/certificate PDF.
6. Đánh giá có nên gửi support free-text toàn phần cho AI provider.
7. Tạo một subprocessor chain A→B→C có historical copies.
8. Nêu vì sao retention không chỉ là contract expiry.
9. Lập danh sách shadow sharing channels ngoài approved SaaS.
10. Đề xuất cách kiểm vendor SDK tự thu IP/device IDs.
11. Phân tích case vendor là independent controller cho một mục đích.
12. Tạo data lineage cho `learner_ref → event_token → feature_vector`.
13. Phân biệt active dataset, log, backup, export và offline copy.
14. Mô tả khi data residency compliant vẫn retention overdue.
15. Thiết kế data inventory record có trạng thái UNKNOWN cho unobserved stores.

### 33.2. Retention rules và hợp đồng

16. Thiết kế retention matrix cho contact, delivery logs, grades và certificate.
17. Phân biệt event timestamp, ingestion timestamp và purpose completion.
18. Tính/giải thích deadline quanh timezone/calendar-day boundary theo policy giả lập.
19. Mô phỏng retry event không được refresh TTL ngoài quy tắc.
20. Lập review request khi vendor minimum retention vượt business policy.
21. Thiết kế DPA checklist về delete/return/subprocessor/backups.
22. Đặt câu hỏi vendor về data in security logs và support tickets.
23. Phân biệt legal hold với secondary-use permission.
24. Tạo một scoped hold cho assessment appeal, không blanket all learners.
25. Thiết kế quy trình release hold và re-evaluate retention.
26. Giải thích vì sao một data subject request không xóa unrelated persons.
27. Thiết kế condition ngừng future ingestion khi purpose expires.
28. Giải thích vì sao DPA approval v1 không tự áp cho new AI feature v2.
29. Xây vendor capability matrix khi không có per-record delete.
30. Thiết kế graceful offboarding có migration và data disposition.

### 33.3. Technical orchestration

31. Thiết kế caseRef và per-vendor targetRef không chứa email.
32. Vẽ state machine có READY, HOLD, DISPATCHED, ACK, VERIFY, PARTIAL.
33. Viết SQL DDL cho retention case, target, evidence và outbox.
34. Viết query tìm due targets và nêu rủi ro race/historical holds.
35. Giải thích cách `FOR UPDATE SKIP LOCKED` hỗ trợ claim, không bảo đảm exactly-once.
36. Thiết kế Java `VendorRetentionAdapter` và contracts trả stage rõ ràng.
37. Inject `Clock` vào retention scheduler để test deterministic time.
38. Mô phỏng vendor API trả HTTP 202 và asynchronous job failure.
39. Mô phỏng HTTP 404 do wrong vendor credentials, không được PASS.
40. Mô phỏng API 429 với backoff và overdue escalation.
41. Thiết kế idempotencyKey/case-target identity cho retries.
42. Kiểm hold được thêm sau claim nhưng trước dispatch.
43. Viết test cho vendor ID mapping va chạm giữa tenants.
44. Thiết kế audit event không chứa raw subject details.
45. Đề xuất method verify khi vendor không có read API.

### 33.4. Copies, AI và incident response

46. Vẽ restore flow chống re-create deleted contacts từ snapshot.
47. Phân biệt direct read-after-delete với vendor backup attestation.
48. Kiểm subprocessor B còn data sau vendor A delete.
49. Thiết kế cleanup cho old provider offboarding exports.
50. Mô tả cryptographic erasure khi shared keys không tách per dataset.
51. Đánh giá nguy cơ từ stable hashed email trong analytics events.
52. Thiết kế policy cho report cohort size một người.
53. Liệt kê nơi AI prompt/output/chunk/embedding có thể được giữ.
54. Nêu giới hạn của unlearning/weights khi xóa một prompt.
55. Thiết kế training/secondary-use terms check cho AI vendor.
56. Mô phỏng vendor notification API leak token vào support log.
57. Viết incident report phân biệt possible vs confirmed disclosure.
58. Đánh giá một CSV export mà partner đã tải offline.
59. Tạo metrics có mẫu số rõ về unknown subprocessors/overdue targets.
60. Báo cáo trường hợp vendor live data verified nhưng backup unknown.

### 33.5. Bài tập phân tích tình huống

**Tình huống 1:** Email vendor trả 204 cho DELETE contact nhưng record vẫn xuất hiện trong suppression list. Hãy xác định: dữ liệu gì còn, purpose giữ, contract/API semantics, verification method, và liệu đây là bug hay documented exception.

**Tình huống 2:** Assessment vendor muốn giữ raw answer scripts vô thời hạn để improve grading. Hãy đánh giá purpose limitation, lawful basis/contract, data minimization, role, approval và lựa chọn thay thế synthetic/aggregate.

**Tình huống 3:** Analytics SaaS chỉ cho xóa cả tenant, không xóa một learner. Hãy thiết kế phương án trước transfer, khi nhận rights request, hạn về vendor capability, và cách diễn đạt trạng thái cho requester.

**Tình huống 4:** Old provider đã bị revoke API key, nhưng Kafka replay service lại gửi events qua webhook cũ sau khi re-enable account. Đề xuất kiểm source ingestion gate, event epoch, tombstone, contract termination và negative tests.

**Tình huống 5:** Vendor xác nhận backup theo lịch hết hạn nhưng không chia sẻ internal proof per-object. Xác định loại assurance, rủi ro còn, kiểm soát bổ sung, và các câu không được tuyên bố chắc chắn.

### 33.6. Tiêu chí đánh giá

Một bài làm đạt khi:

- Có các bên, processing roles, purposes và data categories rõ.
- Retention start trigger, expiry, exceptions và verification được định nghĩa.
- Phân biệt active use, backups/logs, return/export và vendor termination.
- Không gửi raw PII qua command/event/audit nếu không thật cần.
- Có identity/tenant/policy version/hold re-evaluation và idempotency.
- Đánh giá subprocessors/hidden copies theo evidence scope.
- Test cả unauthorized action và allowed business continuity.
- Kết luận VERIFIED/PARTIAL/UNKNOWN trung thực, không tự biến ACK thành purge.
- Không xóa nhầm dữ liệu có legal obligation hoặc làm dữ liệu đã xóa sống lại.

## 34. Mini-lab tổng hợp: điều phối xóa dữ liệu ở ba vendors

### 34.1. Mục đích

Xây một lab giả lập gồm learning platform, ba mock vendors, retention ledger và webhook/outbox. Không cần tài khoản vendor thật; dùng fake API responses và synthetic IDs để kiểm orchestration, policy và verification.

### 34.2. Synthetic records

```json
{
  "tenantRef": "SYNTH-TENANT-A",
  "subjectRef": "SYNTH-LEARNER-017",
  "purposeRefs": [
    "ACCOUNT_NOTIFICATION",
    "ASSESSMENT_GRADING",
    "OPTIONAL_PRODUCT_ANALYTICS"
  ],
  "externalMappingRefs": {
    "notification": "SYNTH-CONTACT-017",
    "assessment": "SYNTH-ASSESS-017",
    "analytics": "SYNTH-EVENT-017"
  }
}
```

Không dùng email/phone thật; không cho mock token registry tự tạo public mapping giữa learnerRef và identity. Synthetic record đủ tái hiện multi-vendor flows.

### 34.3. Tạo policy rules

```yaml
lab_retention_rules:
  - purpose: ACCOUNT_NOTIFICATION
    trigger: NOTIFICATION_PURPOSE_ENDED
    target: notification-mock
    action: DELETE_ACTIVE_CONTACT
  - purpose: ASSESSMENT_GRADING
    trigger: APPROVED_GRADING_RETENTION_EXPIRED
    target: assessment-mock
    action: DELETE_RAW_SUBMISSION
    hold_check: true
  - purpose: OPTIONAL_PRODUCT_ANALYTICS
    trigger: OPT_OUT_CONFIRMED
    target: analytics-mock
    action: STOP_TRACKING_AND_DISPOSE_EVENTS
    derived_copy_check: true
```

Contract giả lập chưa có duration thực; lab dùng fake clock/case events theo rules và không bịa legal deadlines.

### 34.4. Các trạng thái fake vendor

Mock:

```text
notification:
  DELETE -> 202 accepted, poll -> completed
  CONTACT GET -> 404 when correct credential/scope
  backup -> assurance only

assessment:
  DELETE -> 409 hold active
  after approved release -> accepted and verified

analytics:
  DELETE -> 429 once, then 202
  derived feature -> remains until separate disposition
```

### 34.5. Workflow thực hành

1. Tạo vendor catalog, processing purpose và approved field contracts.
2. Seed synthetic external IDs trong mock providers.
3. Tạo retention cases theo purpose expiry/opt-out/hold.
4. Generate minimal outbox commands cho từng vendor target.
5. Re-evaluate policy trước dispatch.
6. Mock notification DELETE 202, poll completed, verify readback.
7. Mock assessment hold, không gửi destructive action trước release.
8. Mock analytics 429, retry idempotently rồi verify raw+derived scopes.
9. Simulate worker crash sau API success trước state update, reconcile.
10. Simulate same learner ID ở tenant B, phải không xóa B.
11. Simulate late data event re-upload và test ingestion gate.
12. Simulate vendor backup unknown, aggregate case phải PARTIAL.
13. Generate safe audit entries không chứa email/grade/raw API secrets.
14. Export summary với per-target status và evidenceRefs.
15. Introduce contract version drift; verify case requires re-evaluation.
16. Add a new fake subprocessor and mark lineage REVIEW_REQUIRED.
17. Simulate offboarding: stop ingestion, revoke credentials, dispose copies.
18. Test restored vendor snapshot không rehydrate deleted subject.
19. Document remaining unknowns không false-PASS.
20. Review policy adequacy for each data category.

### 34.6. Expected output

```yaml
lab_case_result:
  case_ref: CASE-SYNTH-017
  tenant_ref: SYNTH-TENANT-A
  target_results:
    - target_ref: NOTIFICATION-CONTACT
      state: VERIFIED_IN_SCOPE
      evidence: ACTIVE_RECORD_NOT_RETRIEVABLE
    - target_ref: ASSESSMENT-RAW
      state: RETAINED_WITH_APPROVED_HOLD
      evidence: HOLD_REVIEW_REF
    - target_ref: ANALYTICS-RAW
      state: VERIFIED_IN_SCOPE
      evidence: VENDOR_JOB_PLUS_READBACK
    - target_ref: ANALYTICS-DERIVED
      state: VERIFY_PENDING
      evidence: NONE
    - target_ref: VENDOR_BACKUPS
      state: ASSURANCE_ONLY
      evidence: CONTRACT_LIFECYCLE_REF
  overall_state: PARTIAL_WITH_JUSTIFIED_RETENTION
```

`PARTIAL_WITH_JUSTIFIED_RETENTION` phản ánh cả hold hợp lệ và kiểm chứng chưa đủ, không có nghĩa toàn bộ source data đã bị xóa. Tổ chức có thể xây aggregate reporting taxonomy chi tiết theo nhu cầu.

### 34.7. Negative tests cốt lõi

- Client ngoài không thể tạo `ApprovedVendorInstruction`.
- Vendor A credential không xóa target B.
- Wrong ID/tenant trả 404 không được count verified.
- Hold xuất hiện giữa scheduled và dispatch khiến action bị chặn.
- Retry cùng commandRef không tạo duplicated effects.
- Unknown subprocessor/backup không tự PASS.
- Raw email không xuất hiện ở outbox/audit/error log.
- Provider offline không khiến case bị “completed by timeout”.

### 34.8. Kết luận lab

Đánh giá không chỉ số lần DELETE API thành công mà là **đúng dữ liệu, đúng quyền, đúng policy/hold, đúng vendor, đúng timeframe, và đúng bằng chứng cho từng bản sao**. Mục tiêu lab là hiểu các state boundaries trước khi triển khai trong production.

## 35. Checklist triển khai Third-party retention

### A. Inventory và classification

- [ ] Đã liệt kê vendors đang hoạt động, offboarded vendors còn obligations và known shadow transfers.
- [ ] Đã xác định processing role theo hoạt động cụ thể: controller, processor, subprocessor hoặc vai trò khác phù hợp.
- [ ] Đã ghi business purpose và categories/classification cho mỗi dataflow.
- [ ] Đã ghi source assets/fields, API/events/attachments, schema version và transfer channel.
- [ ] Đã ghi recipient audiences, regions, service product/config/contract versions.
- [ ] Đã xem vendor logs, backups, indexes, caches, exports, retry queues và support systems.
- [ ] Đã có historical subprocessor mapping hoặc UNKNOWN khi chưa xác minh.
- [ ] Đã đánh giá stable IDs, QIs, hash/token, embeddings và inferred outputs.
- [ ] Đã phân biệt production, sandbox, staging và test data có nguồn gốc production.
- [ ] Có owner, reviewer, next review và risk tier cho mỗi vendor data product.

### B. Purpose limitation và minimization

- [ ] Không chuyển dữ liệu ngoài purpose được phê duyệt.
- [ ] Field projection/DTO/event schema giới hạn đúng fields ở source.
- [ ] Không serializing whole entities cho vendor chỉ cần một status.
- [ ] Không đưa raw email/phone/grade/support notes vào topic chung nếu không cần.
- [ ] Có kiểm nested JSON/free text/attachments/headers/keys và signed URLs.
- [ ] Có kiểm actual SDK/browser/server event fields, không chỉ API docs.
- [ ] Dynamic fields và new SDK features phải qua privacy review.
- [ ] Aggregate outputs có small-group/linkage disclosure review.
- [ ] Vendor AI training/secondary use được ràng buộc theo product/contract version.
- [ ] Khi purpose expired, có cách stop future ingress, không chỉ delete old records.

### C. Retention policies và hợp đồng

- [ ] Ma trận retention xác định category, recipient, purpose và unit of retention.
- [ ] Có explicit trigger, duration rule, deadline, time zone/calendar semantics.
- [ ] Đã phân biệt active processing vs archive/logs/backups.
- [ ] Data owner/security/privacy/legal reviewers phù hợp đã phê duyệt theo scope.
- [ ] DPA/contract terms mô tả return/deletion, subprocessors và evidence khi applicable.
- [ ] SLA phân biệt request accepted, operation executed và postcondition verified.
- [ ] Đã đánh giá independent controller và justified retention exceptions.
- [ ] Legal/preservation hold có authority, scope, purpose, review và release condition.
- [ ] Đã xem khả năng vendor minimum retention vượt intended policy.
- [ ] Khi terms/DPA thay đổi, có diff review và policy effective-version mapping.
- [ ] Có documented escalation khi vendor unsupported/unavailable.

### D. Technical orchestration

- [ ] Retention cases có caseRef, tenantRef, subjectRef và policyVersionRef.
- [ ] Mỗi vendor/store/subject scope có target status tách biệt.
- [ ] Vendor ID mapping được bảo vệ, không dùng raw email trong queue/log.
- [ ] Requests đến từ verified actor/authority/workload identity.
- [ ] Scheduler claim và dispatch revalidate authoritative hold/policy.
- [ ] Concurrent workers không gây duplicate unsafe actions.
- [ ] Outbox/queues idempotent, retry/backoff theo vendor API semantics.
- [ ] 202/204/404 được diễn giải theo contract, không auto-VÉRIFIED.
- [ ] Có distinction request sent, accepted, executed, verified và backup assurance.
- [ ] Không auto “completed by timeout” hoặc khi vendor API down.
- [ ] API credentials scoped, rotation/expiry và secrets không lộ qua error logs.
- [ ] Error paths không in vendor response body chứa PII/credentials.

### E. Evidence, retention và deletion assurance

- [ ] Evidence ledger ghi actor, target, operation, timing, policy/contract version.
- [ ] Không lưu full personal values làm audit proof nếu safe refs đủ.
- [ ] Verifier kiểm đúng tenant/vendor ID/account/region và retrievability scope.
- [ ] Đã xem eventual consistency/read replica/index delays.
- [ ] Có per-target evidence type: ACK, job status, readback, attestation, audit.
- [ ] Không tuyên bố physical purge từ một API 404 hoặc signed certificate chung chung.
- [ ] Backups/immutability, restore anti-resurrection và object versions được review.
- [ ] Subprocessor assurance có scope, limitation và open follow-up khi cần.
- [ ] Approved exceptions được tách khỏi “deleted” trong dashboard.
- [ ] Vendor reports/exports/offline copies có recipient/retention assessment.
- [ ] DSR/correction và multiple-data-subject scenarios được xử lý đúng authority.
- [ ] Evidences có integrity, access controls, TTL/hold phù hợp.

### F. Offboarding và incident response

- [ ] Exit plan dừng new transfers, subscriptions, SDK events và scheduled sync.
- [ ] Approved return/migration export có integrity, minimization và cleanup.
- [ ] Revoke credentials/accounts không bị báo nhầm là deletion completion.
- [ ] Old vendor backups/logs/subprocessors vẫn được theo dõi khi chưa disposed.
- [ ] Có incident playbook khi over-retention, unauthorized use hoặc data leak.
- [ ] Khi sự cố xảy ra có containment và preservation of necessary evidence.
- [ ] Vendor incident assistance/notification roles được ghi rõ.
- [ ] Hạn offline exports và support-ticket raw attachments.
- [ ] Data region, cross-border transfer và vendor subprocessor changes có review.
- [ ] Không đưa raw dumps/subject lists sang public tickets hoặc external AI mặc định.

### G. Kiểm thử và monitoring

- [ ] Có synthetic vendor integration test cho deletion lifecycle.
- [ ] Negative tests wrong subject/tenant/credential, hold race và policy drift.
- [ ] Tests phân biệt 202 accepted vs actually verified; 404 permission filtering.
- [ ] Test time zone/calendar boundary và late-event retry không refresh TTL sai.
- [ ] Test outbox crash/retries/idempotency/overdue escalation.
- [ ] Test backups/restores/stream replay không hồi sinh subject đã xóa.
- [ ] Test vendor output fields không tự tăng khi SDK/schema change.
- [ ] Test AI features/vector indexes và logs nếu nằm trong dataflow.
- [ ] Positive tests legitimate vendor processing và justified retention exceptions.
- [ ] Có metrics với denominator vendor/dataflow/target rõ; UNKNOWN không = PASS.
- [ ] Có alert overdue targets, vendor 401/403, unreviewed subprocessors, shadow sharing.
- [ ] Báo cáo cuối ghi **điều thực sự xác minh được, evidence type, phạm vi, và phần chưa quan sát được**.

## 36. Lộ trình đưa chính sách vào vận hành

### 36.1. Giai đoạn 1 — Inventory và chặn dữ liệu dư thừa

Ưu tiên các vendors có nhiều PII/records nhạy: notification, assessment, analytics, cloud storage, AI. Lấy dataflow thực tế thay vì chỉ vendor procurement list, kiểm field projection/SDK output, bỏ các fields không cần và audit access. Chưa biết subprocessors phải được đánh dấu UNKNOWN, không tự bỏ qua.

**Kết quả kiểm được:** vendor inventory có owners/role/purpose; trường nhạy ngoài contract bị chặn hoặc đã có remediation; có danh sách legacy/shadow stores chưa rõ.

### 36.2. Giai đoạn 2 — Retention matrix và contract binding

Liên kết data category/purpose đến retention trigger, legal/contract basis, active use limits, backups/logs, deletion capability và exceptions. Review DPA/vendor settings theo product/version. Không cố áp một số ngày chung hoặc bịa compliance deadlines.

**Kết quả kiểm được:** từng data product có policy version/owner/effective timeframe; mọi mandatory unknown có review state và deadline.

### 36.3. Giai đoạn 3 — Orchestrator và adapters

Xây per-target case state machine, stable refs, outbox/scheduler, vendor-specific mappings, approved credentials và retry policy. Re-check holds ngay trước destructive action; không chuyển PII trong queue nếu adapter có thể resolve securely.

**Kết quả kiểm được:** synthetic test cho 202→poll, 429, 401, wrong 404, hold race, duplicate delivery, no-access và late events.

### 36.4. Giai đoạn 4 — Verification và evidence

Tạo evidence ledger theo stage/scope, vendor readback khi có, attestation khi chỉ có assurance, backup lifecycle/restore guard và thresholds cho OVERDUE/PARTIAL/UNKNOWN. Không ép mọi evidence về một Boolean deleted.

**Kết quả kiểm được:** dashboard phân biệt ACK, EXECUTED, VERIFIED_IN_SCOPE, RETAINED_EXCEPTION, BACKUP_ASSURANCE, UNKNOWN; incident contacts rõ.

### 36.5. Giai đoạn 5 — Subprocessor/offboarding

Kiểm change notifications và historical recipients, thiết kế exit plan theo từng vendor, stop new ingest, migrations và old provider disposition. Kết hợp procurement, IAM, vendor management, security/privacy/legal và data engineering.

**Kết quả kiểm được:** offboarded vendor không còn nhận data; migration copies được hạn; old provider open obligations được theo dõi với evidence, không biến mất khỏi inventory.

### 36.6. Giai đoạn 6 — Continuous operations

Định kỳ reconcile retention ledger với vendor state, transfer logs, SDK/capability configs và subprocessors. Test synthetic canary, alert drift/overdue, review access/retention scope, incident learnings và data product versions.

**Kết quả kiểm được:** có test coverage, evidence freshness và owners; rate of unknown items giảm theo risk nhưng không false-PASS.

### 36.7. Maturity levels

| Mức | Thực tế quan sát |
| --- | --- |
| Ad hoc | Hợp đồng chung, deletion qua email, không target inventory |
| Documented | Vendor/data categories, retention matrix, owners |
| Controlled | Field minimization, approvals, scoped API workflows |
| Verified | Per-target stage/evidence, SLA/exception/backup distinctions |
| Adaptive | Automated drift/capability tests, incident/offboarding and continuous reconciliation |

Thang mức chỉ là gợi ý lập kế hoạch, không phải chứng nhận tuân thủ hoặc chuẩn quốc tế cụ thể.

### 36.8. Quy tắc quyết định khi không chắc chắn

Khi một vendor retention capability chưa xác minh, nên có **authority và decision**: tạm dừng high-risk transfer, giảm data, chọn alternative, xin thêm assurance hoặc chấp thuận rủi ro theo policy thích hợp. Không mặc định fail open, không khẳng định “vendor hoàn toàn đã xóa” khi chưa có evidence; đồng thời không vội xóa dữ liệu giữ hợp lệ vì đoán hạn.

## 37. Ghi nhớ

**Third-party retention là việc quản lý một vòng đời dữ liệu vượt ra ngoài quyền kiểm soát trực tiếp của tổ chức.** Muốn bảo vệ dữ liệu người học, cần biết **gửi cái gì, cho ai, vì mục đích gì, trong bao lâu, tới những bản sao và subprocessors nào, điều kiện nào cho phép giữ/xóa, bằng chứng nào xác nhận từng hành động**. Một dòng `status: DELETED` trong database nội bộ hoặc một response `202 Accepted` từ vendor chỉ mô tả một trạng thái hẹp.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, chuỗi thực hành cốt lõi là **kiểm kê nguồn và recipients → phân loại/minimize trước chuyển giao → xác định role/purpose/contract và data lineage → định nghĩa retention trigger/version/holds/backup obligations → phát lệnh disposition đúng subject/tenant/vendor qua trusted adapter → retry/idempotency và dừng tái thu thập → xác minh đúng scope và ghi evidence type → theo dõi historical copies/subprocessors/vendor offboarding → audit/incident/metrics/review liên tục**.

Ba ranh giới phải luôn rõ:

1. **“Đã yêu cầu” không phải “vendor đã thực thi”; “đã thực thi ở live store” không phải “mọi bản sao đã purge”.** Ghi stage riêng cùng bằng chứng tương ứng.
2. **Retention exception không đồng nghĩa được tiếp tục sử dụng dữ liệu cho mọi mục đích.** Hold/obligation phải có authority, scope, purpose, review và limited access.
3. **Unknown không phải compliant cũng không tự là confirmed breach.** Vendor backups, subprocessors, offline exports hoặc model effects không quan sát được phải có uncertainty, owner và bước theo dõi; không báo một kết quả rộng hơn evidence.

**Tài liệu tham khảo định hướng:** NIST Privacy Framework và hướng dẫn quản trị nhà cung cấp, OWASP API Security/Authorization/Logging/Data Protection Cheat Sheets, các chuẩn/practices xử lý dữ liệu và privacy-by-design liên quan, PostgreSQL và Spring Boot/Java docs, vendor-specific DPA/subprocessor/retention/deletion API documentation, cloud backups/restore/AI product data use terms. Các ví dụ SQL, Java, YAML, JSON, Mermaid, IDs, SLA và tình huống trong bài **chỉ dùng cho học tập**, không phải code production sẵn dùng, bằng chứng tuân thủ hay lời tư vấn pháp lý. Cần xác minh quy định, hợp đồng, quyền truy cập và khả năng thực thi ở phiên bản dịch vụ cụ thể trước khi triển khai.
