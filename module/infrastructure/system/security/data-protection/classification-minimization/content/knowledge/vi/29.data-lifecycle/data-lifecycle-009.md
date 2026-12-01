# Review lifecycle: Rà soát vòng đời dữ liệu từ thu thập đến xóa có kiểm chứng

> **Chương:** Data lifecycle  
> **Chủ đề:** Review lifecycle  
> **Phạm vi:** Mô-đun SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION hướng dẫn thiết kế chính sách phân loại và tối thiểu hóa dữ liệu xuyên suốt kiểm kê, gắn nhãn nhạy cảm, xác định mục đích sử dụng, giới hạn chia sẻ, masking, retention, xóa và bảo vệ log, bản sao, dữ liệu kiểm thử. Bài này tập trung vào **cách tổ chức một cuộc rà soát vòng đời có bằng chứng, có người chịu trách nhiệm và có quyết định thực thi**, thay vì chỉ lập sơ đồ trạng thái dữ liệu.

## Mục tiêu học tập

Sau khi hoàn thành bài học, người học có thể:

1. Giải thích **lifecycle review** là hoạt động kiểm tra định kỳ hoặc theo sự kiện để xác nhận dữ liệu **vẫn cần thiết, được sử dụng đúng mục đích, bảo vệ và lưu giữ đúng phạm vi**, rồi điều chỉnh hoặc kết thúc xử lý khi điều kiện thay đổi.
2. Phân biệt **review vòng đời** với **đánh giá phân loại, kiểm soát truy cập, đánh giá retention, dữ liệu sai, xóa dữ liệu, kiểm toán và review phần mềm**; biết phối hợp chúng trong một hồ sơ review.
3. Thiết lập phạm vi review theo **dataset, field, record group, tenant, purpose, recipient, workflow, version, hệ thống nguồn và bản sao dẫn xuất**.
4. Kiểm kê các giai đoạn **collect → validate/classify → use/process → share → store/retain → archive/restrict → delete/dispose → restore/reconcile**, không bỏ qua export, log, backup, OCR, AI, analytics, test và bên nhận.
5. Xây dựng **review cadence và trigger**, phân quyền owner/reviewer/approver, quản lý conflict, exception và action item với điều kiện đóng có thể kiểm chứng.
6. Phân biệt **giữ dữ liệu vì căn cứ đã được xác minh** với **quyền tiếp tục sử dụng hoặc chia sẻ**; xử lý retention exception, preservation hold, xóa sớm và hạn chế xử lý mà không trộn lẫn trạng thái.
7. Định nghĩa **decision matrix, evidence ledger, policy-as-code, hợp đồng JSON, SQL và Java/Spring Boot ở mức kiến trúc** cho một workflow review lặp lại an toàn.
8. Viết bộ kiểm thử, KPI và tình huống thực tế để đánh giá **có giảm raw data, bản sao, stale access, dữ liệu quá hạn và rủi ro sau restore hay không**.

## 1. Review lifecycle là gì?

**Review lifecycle** (rà soát vòng đời dữ liệu) là quá trình đánh giá có cấu trúc để trả lời:

- Dữ liệu này **đang tồn tại ở đâu, dưới dạng nào, do ai chịu trách nhiệm**?
- Mục đích ban đầu **còn hiệu lực không**, có mục đích thứ cấp mới nào đã được xem xét chưa?
- Từng **field, bản ghi và bản dẫn xuất** còn cần thiết ở mức chi tiết hiện tại không?
- Nhãn phân loại và mức nhạy cảm **đã phản ánh đúng nội dung thực tế chưa**?
- Ai đang có **quyền xem raw, chỉnh sửa, tải, export, chia sẻ**, còn cần những quyền ấy không?
- Dữ liệu đã chia sẻ cho **recipient và hệ thống nào**, có quyền tiếp tục dùng không?
- **Retention, hold, archive và deletion** đã được xác định cho từng bản sao chưa?
- Những kiểm soát đã được thực thi ở **API, database, object storage, event, log, backup và test** hay chỉ được ghi trên giấy?
- Sau thay đổi, có bằng chứng cho thấy **hành động đã hoàn tất trong phạm vi nào**, còn điều gì chưa biết?

Kết quả review không chỉ là một nhãn **APPROVED**. Nó là một **quyết định có người chịu trách nhiệm, điều kiện, phạm vi, hành động và bằng chứng**. Quyết định có thể là tiếp tục xử lý ở scope hẹp, giảm độ chi tiết, sửa lỗi, hạn quyền, điều chỉnh retention, chấm dứt chia sẻ, xóa hoặc chuyển sang review chuyên biệt.

### 1.1. Ví dụ ngắn

Một dịch vụ giao vận lưu **recipientPhone, deliveryAddress, driverNote** trong cơ sở dữ liệu giao dịch. Khi một chuyến giao đã hoàn tất:

1. Địa chỉ có thể không còn cần cho shipper trong nhiệm vụ cũ.
2. Chứng từ giao nhận có thể còn phải lưu theo retention được duyệt.
3. Analytics có thể chỉ cần **số chuyến theo vùng**, không cần địa chỉ gốc.
4. Event, cache, log, ảnh chứng từ và OCR có thể chứa những bản copy.
5. Khả năng **shipper đăng nhập bằng token cũ** vẫn xem raw phải được kiểm tra.
6. Một review hợp lệ có thể đề xuất **revoke quyền shipper**, bỏ field khỏi event, làm aggregate, giữ chứng từ trong kho hạn quyền, và dọn cache theo policy.

**Không thể kết luận “vòng đời đã hoàn tất” chỉ vì cột shipment_state = COMPLETED.**

## 2. Review lifecycle khác quản lý trạng thái dữ liệu

Một record có trạng thái **ACTIVE, ARCHIVED, EXPIRED, DELETED** là thông tin mô tả một phần vòng đời. Review là hoạt động **kiểm chứng liệu trạng thái, quyền và bản sao thực tế có phù hợp với chính sách và purpose hiện hành hay không**.

| Khía cạnh | Lifecycle state | Lifecycle review |
| --- | --- | --- |
| Câu hỏi | Record đang ở giai đoạn nào? | Có nên ở giai đoạn ấy và các đường dùng có đúng không? |
| Đầu vào | Trạng thái workflow, timestamp | Inventory, purpose, label, quyền, retention, copies, evidence |
| Chủ thể | Service/job cập nhật trạng thái | Owner, reviewer, approver và các hệ thống liên quan |
| Tần suất | Khi transaction xảy ra | Theo lịch, trigger, incident hoặc thay đổi lớn |
| Kết quả | Cập nhật một trạng thái | Quyết định, hành động, owner, hạn xử lý, bằng chứng |
| Rủi ro khi thiếu | Trạng thái sai | Dữ liệu thừa, stale grants, copy không kiểm soát |
| Bằng chứng | Row/event trạng thái | Truy vết từng bản sao/PEP và điều kiện đóng |

Một chương trình lifecycle review có thể **đề xuất và theo dõi chuyển trạng thái**, nhưng việc thực thi vẫn thuộc các service và quy trình có thẩm quyền.

## 3. Phạm vi không phải chỉ là database chính

Dữ liệu có thể đổi hình thức và nơi lưu nhiều lần:

~~~mermaid
flowchart LR
    A[Collect / Import] --> B[Validate + Classify]
    B --> C[Use / Process]
    C --> D[Share / Export]
    C --> E[Store / Retain]
    D --> E
    E --> F[Archive / Restrict]
    F --> G[Dispose / Delete]
    E --> H[Backup / Snapshot]
    H --> I[Restore]
    I --> B
    C --> J[Logs / Metrics / Events]
    J --> E
    C --> K[OCR / Search / Analytics / AI]
    K --> E
    L[Lifecycle Review + Evidence] --> A
    L --> C
    L --> D
    L --> E
    L --> F
    L --> G
    L --> I
~~~

Các nhánh không phải trình tự bắt buộc của mọi asset. Một file có thể được lưu ngay rồi mới phân loại; một event có thể sinh bản sao trước khi dữ liệu nguồn được archive. Review phải phản ánh **lineage thực**, không dựng quy trình lý tưởng rồi bỏ qua đường đang tồn tại.

### 3.1. Các lớp của một phạm vi review

- **Business scope:** mục đích, workflow, người nhận, nhiệm vụ.
- **Data scope:** dataset, record/field, category, label, version, dẫn xuất.
- **Technical scope:** application, DB, object store, message broker, warehouse, backups, devices.
- **Access scope:** user, role, service identity, partner, delegated grant, raw/aggregate export.
- **Time scope:** nguồn thu thập, thời điểm kết thúc nhiệm vụ, retention, hold, review due.
- **Evidence scope:** thao tác nào đã được xác nhận và bằng chứng kiểm tra ở đâu.

## 4. Đặt phạm vi review đủ hẹp để ra quyết định

Một kế hoạch kiểu **“review tất cả dữ liệu khách hàng”** thường quá rộng. Thay vào đó, đặt đơn vị review theo **data product, field family, purpose và recipient**.

| Đơn vị | Khi nên chọn | Rủi ro nếu chỉ chọn một cấp |
| --- | --- | --- |
| Dataset/table | Rà soát ownership/schema/bản sao toàn nguồn | Bỏ sót field có purpose khác |
| Field/category | Phone, address, identity, health note | Bỏ sót row/case quyền khác nhau |
| Record cohort | Đơn đã giao xong hoặc hồ sơ không hoạt động | Có thể trộn retention theo căn cứ khác |
| Tenant/purpose | Đối tác hoặc khu vực nghiệp vụ riêng | Một tenant có nhiều mục đích |
| Consumer/recipient | Notification, Analytics, external partner | Không nhìn thấy sao chép nội bộ trước consumer |
| Data flow/channel | Email, export, CDC, BI, AI prompt | Không nhìn toàn thời hạn lưu nguồn |
| Storage copy | Backup, OCR index, log archive | Không tự cho biết purpose/business meaning |

**Đơn vị review và đơn vị thực thi có thể khác nhau**: review theo nhóm order hoàn tất nhưng xóa trên từng object/version, revoke theo từng assignment, còn backup purge theo lifecycle của bản snapshot.

### 4.1. Định danh và lineage không nên dựa tên cột

Một field **phone** có thể xuất hiện dưới tên recipientContact, mobile, payload.phone, OCR text hoặc JSON note. Inventory cần **canonical assetRef/fieldRef, parent/sourceRef, copyRef và owner**. Không khẳng định đầy đủ nếu chỉ tìm đúng chuỗi tên cột.

## 5. Inventory tối thiểu trước khi bắt đầu review

Một review cần biết dữ liệu đang ở đâu và vì sao:

| Thuộc tính | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| assetRef, dataOwnerRef | ORDER_CONTACT_DEMO, OWNER-DEMO | Quy trách nhiệm và liên kết nhiều bước |
| tenantRef, dataSubjectGroupRef | TENANT-DEMO, ACTIVE_DELIVERY | Tách phạm vi tổ chức/chủ thể |
| sourceSystemRef, storageRefs | order-db, export-store | Tìm dữ liệu nguồn và bản sao |
| fieldRefs/categories | recipientPhone, personal.contact | Tính cần thiết và classification |
| sensitivityLabel + provenance | Confidential, approved_by_owner | Bảo vệ theo nhãn có căn cứ |
| purposeRefs + lawful/business context | active_delivery, support_case | Xác định dùng/chia sẻ gì còn hợp lệ |
| collectors/inputs | checkout form, partner API | Rà soát thu thập thừa |
| consumers/recipients | courier, notification, analytics | Rà soát dữ liệu rời boundary |
| allowedActions | read_masked, read_raw, export, share | Không nhầm quyền đọc với quyền tải |
| retentionPolicyRef | approved_contact_lifecycle | Tính hạn xử lý theo rule |
| hold/exception refs | HOLD-DEMO-021 | Chặn xử lý xóa không đúng |
| derivedCopies | logs, OCR, thumbnails, embeddings | Không sót dẫn xuất |
| lastReviewAt, reviewDue | Review ledger | Biết cadence và kết quả gần nhất |
| classificationUncertainty | review_required | Không mặc định dữ liệu thiếu nhãn là Public |

### 5.1. Không cần sao chép toàn bộ dữ liệu để kiểm kê

Inventory nên lưu **metadata/tham chiếu/lineage**. Chạy một job lấy full raw customer records rồi đổ vào bảng inventory sẽ tạo thêm bản sao nhạy cảm, trái mục đích minimization của review.

### 5.2. Dữ liệu nguồn thay đổi trong lúc review

Nếu có data ingestion liên tục, review phải ghi **snapshot/version/watermark** của trạng thái được đánh giá. Tránh ra quyết định trên bảng “đến hiện tại” mơ hồ rồi sau đó cho rằng mọi bản ghi mới cũng đã được phê duyệt.

## 6. Rà soát mục đích sử dụng (purpose review)

Một dữ liệu có thể được thu cho mục đích A, sau đó bị dùng cho B và C. Review phải xác minh từng purpose:

1. **Mục đích có được mô tả cụ thể** và có owner không?
2. Nó còn cần thiết ở giai đoạn hiện tại không?
3. Những field nào là **necessary / optional / conditional / derived / do_not_collect**?
4. Người nhận và mức độ chi tiết có phù hợp với purpose không?
5. Có mục đích thứ cấp hoặc data product nào chưa được duyệt không?
6. Khi kết thúc mục đích, hệ thống **ngừng quyền hoặc xử lý nào**?
7. Nếu phải giữ chứng từ cho mục đích khác, quyền dùng có được tách riêng không?

Ví dụ purpose **active_delivery** có thể kết thúc theo trạng thái chuyến đã được xác minh, nhưng purpose **approved_reconciliation** có thể còn cần các trường chứng từ khác. Không dùng một cờ **data_active=true** để mở mọi purpose.

### 6.1. Purpose không tự xác thực từ input client

API request có thể khai **purpose=security_review** nhưng policy phải kiểm tra actor đang có **case/task/approval thực**; không cấp raw access chỉ vì một string đúng tên.

### 6.2. Khi mục đích không còn rõ

Nếu data owner không xác minh được purpose, quyết định phù hợp có thể là **RESTRICT_USE + REVIEW**, giảm recipient và chặn thu mới, đồng thời kiểm tra nghĩa vụ lưu trước khi xóa. Không mặc định tiếp tục dùng vô hạn hoặc xóa mù quáng.

## 7. Rà soát từng field và mức độ chi tiết

| Field | Mục đích minh họa | Quyết định review có thể phù hợp | Bằng chứng cần |
| --- | --- | --- | --- |
| recipientPhone | Giao hàng đang hoạt động | Giữ có thời hạn, dùng relay/masking nếu đủ | Assignment và API output |
| deliveryAddress | Tìm điểm giao | Hạn raw khi nhiệm vụ xong | State + PEP deny |
| dateOfBirth | Kiểm tra ngưỡng tuổi | Trả ageEligible thay raw DOB khi đủ | Contract/field matrix |
| identityImage | Xác minh tài liệu | Raw trong kho hẹp, chỉ status cho consumer | OCR/file/copy inventory |
| freeTextNote | Hỗ trợ xử lý ngoại lệ | Giới hạn thu, review nhạy cảm, rút trích cần thiết | Form và log test |
| eventPayload | Thông báo trạng thái | Loại phone/address khỏi event | Schema và consumer evidence |
| telemetryBody | Quan sát lỗi | Bỏ raw request/response | Logger/APM configuration |
| BI dataset | Báo cáo theo vùng | Aggregate, không giữ raw address | SQL/query/output |
| testFixture | Kiểm thử phần mềm | Synthetic data, không copy production | Environment/key inventory |

Một trường được mã hóa vẫn cần review **có thực sự cần thu/lưu/chia sẻ không**. Encryption không hợp thức hóa over-collection.

### 7.1. Review “optional” khác review “dùng được”

Một trường optional trên UI vẫn có thể được gửi ngầm qua SDK/telemetry. Một trường required trong DB schema có thể là **di sản cũ không còn cần nghiệp vụ**. Review nên xét **runtime collection, validations, downstream contracts**, không chỉ nhãn trên form.

## 8. Rà soát classification và độ tin cậy của nhãn

Classification có thể thay đổi khi:

- scanner phát hiện nội dung PII trong free text;
- người dùng gửi ảnh/scan mới;
- dataset được kết hợp làm tăng nguy cơ tái nhận diện;
- label ban đầu được gán nhầm;
- dữ liệu dẫn xuất như OCR hoặc embedding được tạo;
- asset chuyển tenant/recipient;
- policy/taxonomy thay phiên bản.

### 8.1. Xử lý missing/conflicting labels

Không mặc định **unclassified = public**. Một record có thể đồng thời mang **category, sensitivity, purpose, retention, jurisdiction/owner** khác nhau, không nên gộp thành một chữ “nhạy cảm nhất” cho mọi quyết định.

Review cần ghi:

- nhãn do ai/động cơ nào xác định;
- nguồn detector và mức confidence;
- xung đột với owner/schema/lineage;
- biện pháp tạm thời khi chưa phân loại chắc chắn;
- người duyệt và version mới;
- những PEP, cache và data products phải cập nhật.

### 8.2. Thay nhãn không sửa mọi bản copy

Cập nhật label trong catalog không tự làm PDF, CSV, object storage metadata, event backlog hoặc data warehouse thay nhãn. Cần liệt kê **copy propagation targets** và kiểm tra lại quyền trước khi đánh dấu review đã được áp dụng.

## 9. Rà soát quyền truy cập ở mọi giai đoạn

**Access review** là một phần của lifecycle review, nhưng cần theo actor/action/resource/purpose:

| Quyền | Câu hỏi review |
| --- | --- |
| read_summary | Actor còn cần biết record tồn tại và status không? |
| read_masked | Các ký tự còn lại có thật sự cần không? |
| read_raw | Có task hiện hành, label và scope hẹp không? |
| export_detail | Có cần tải nhiều bản ghi hoặc toàn file không? |
| download_document | File version, case và thời hạn còn hợp lệ không? |
| share_external | Recipient và purpose mới có được phê duyệt không? |
| admin/query | Có đường DB/BI trực tiếp bypass application policy không? |
| decrypt/unwrap_key | Workload KMS có phạm vi quá rộng không? |
| backup_restore | Ai có thể phục hồi bản dữ liệu và grant cũ? |
| update/delete | Ai có quyền sửa dữ liệu hoặc điều kiện giữ? |

### 9.1. Đánh giá quyền hiệu lực, không chỉ role hiển thị

Một actor có thể có quyền từ **role, group, direct grant, delegation, ReBAC assignment, API key hoặc session/token cũ**. Thu hồi một nguồn không có nghĩa đường quyền khác đã hết.

### 9.2. Rà soát theo thời gian

Khi workflow kết thúc, quyền raw có thể cần revoke ngay cả khi bản gốc còn trong retention. Review phải nêu **effectiveAt, invalidation, session/token/caches, async jobs, signed URLs và đường direct query** có thuộc scope hay không.

### 9.3. Người giữ chứng cứ không phải người sử dụng nghiệp vụ

Preservation hold hoặc nhu cầu bảo toàn hồ sơ không tự trao quyền tiếp tục đọc/chia sẻ cho các vai trò cũ. **Keep for retention** và **allow new access** là hai quyết định riêng.

## 10. Rà soát chia sẻ và onward recipients

Dữ liệu có thể rời nguồn qua API, email, webhook, file export, object link, SaaS, analytics, AI provider hoặc đối tác.

Trả lời với mỗi flow:

- Recipient thực, danh tính và owner là ai?
- Vì sao recipient cần **những field, rows, precision, file version** này?
- Chia sẻ có vượt purpose và permission không?
- Recipient có tiếp tục chia sẻ (onward sharing) cho subrecipient không?
- File đã tải khác link vẫn có thể được truy cập trong tương lai?
- Có thể thay raw bằng **status, mask, relay, token hoặc aggregate** không?
- Có chứng cứ ngừng chia sẻ khi purpose hết hiệu lực không?
- Làm sao kiểm tra **ACK vs APPLIED vs VERIFIED** tại hệ thống đối tác?

### 10.1. Không đồng nhất “đã thông báo” với “đã xóa”

Một webhook thành công hoặc email thông báo recipient không chứng minh mọi bản file, backup và thiết bị bên nhận đã được xóa. Review phải ghi **mức xác minh và phần không thể quan sát**, không khép toàn bộ data lineage dựa một ACK.

## 11. Rà soát storage, cache và mức độ bảo vệ dữ liệu

Storage review kiểm tra:

- Có **plaintext không cần thiết** cùng tồn tại với ciphertext ở DB hoặc search index không?
- Có bản **denormalized/materialized view** giữ raw ngoài mục đích không?
- Redis/cache/session có TTL, key scope và access policy không?
- Object ACL, public links, versions, replication có phù hợp nhãn không?
- Secret, DEK/KEK, token hoặc keyRef có bị log hay chia sẻ rộng không?
- Các khóa KMS/IAM có nguyên tắc least privilege không?
- Dữ liệu đã archive có bị coi “không còn dùng” nhưng vẫn mở query công khai không?
- WAL/snapshot/replication giữ dữ liệu với vòng đời được quản trị thế nào?
- Dữ liệu trên máy trạm, thiết bị offline và export folder có được kiểm kê không?

### 11.1. Không chỉ dựa vào storage encryption

TDE hoặc encryption ở object store có thể bảo vệ disk/snapshot nhưng không tự hạn chế DB query hoặc service account hợp lệ. Review cần kết hợp **field/row authorization, KMS separation và masking/recipient projection**.

## 12. Rà soát retention policy và mốc bắt đầu tính thời gian

Retention review xác minh **policy nào áp cho asset/copy**, mốc tính thời hạn nào và điều kiện disposition có thể xảy ra.

| Yếu tố | Câu hỏi |
| --- | --- |
| retentionPolicyRef | Rule có version/owner không? |
| trigger event | Tính từ collectedAt, closedAt, contractEnd hay event đã xác minh nào? |
| data category | Bản gốc, log, export, OCR, attachment có rule khác không? |
| scope | Cả record hay field/file/version/cohort? |
| hold/exception | Có lý do giữ có thẩm quyền, đúng scope và review due không? |
| disposition | Delete, restrict, aggregate, archive hoặc retain? |
| actual status | File đã xóa hay job chỉ được lên lịch? |
| copies | Backup, replicas, provider đã được xem xét? |
| verification | Kiểm tra không phục vụ dữ liệu quá hạn bằng cách nào? |

**Không ấn định một con số ngày lưu giữ chung** cho mọi loại dữ liệu. Thời hạn phải theo chính sách, nghĩa vụ và mục đích đã được kiểm tra trong bối cảnh tổ chức.

### 12.1. Expiry không luôn kéo theo xóa ngay

Một bản ghi đến mốc baseline có thể chịu **preservation hold hợp lệ**, hoặc đang trong window chờ disposition theo hệ thống. Phải phân biệt **eligibility for deletion**, **scheduled**, **executed** và **verified**, không báo xóa thành công chỉ vì timestamp đã quá hạn.

## 13. Retention exception và preservation hold

Một cuộc review có thể phát hiện dữ liệu đã hết nhu cầu thường ngày nhưng có yêu cầu giữ riêng. Có các dạng quyết định khác nhau:

- **Preservation hold:** tạm giữ chứng cứ trong phạm vi có căn cứ, không tự mở quyền dùng.
- **Early disposal:** xóa sớm nếu mục đích, nghĩa vụ và điều kiện cho phép, có phê duyệt.
- **Technical deviation:** chưa thể xóa đúng hạn vì phụ thuộc kỹ thuật, cần theo dõi và kiểm soát bù trừ.
- **Restrict processing:** ngừng dùng/chia sẻ cho purpose cũ trong khi giữ dữ liệu cần thiết.
- **Conflict review:** nhiều policy/hold áp cùng tài sản, cần người có thẩm quyền giải quyết.

### 13.1. Những gì exception phải có

~~~yaml
exceptionRef: RET-EXC-DEMO-021
assetScopeRef: ORDER-EVIDENCE-DEMO-041
exceptionType: PRESERVATION_HOLD
purposeRef: approved_dispute_review
requestedByRef: OWNER-DEMO
approvedByRef: REVIEWER-DEMO
effectiveFromRef: approved_event_time
reviewDueRef: next_authorized_review
releaseConditionRef: verified_dispute_closure
accessScopeRef: restricted_evidence_viewer
state: ACTIVE
~~~

**Đây là dữ liệu minh họa, không phải một policy có hiệu lực thật.** Bắt buộc kiểm tra thẩm quyền, căn cứ, asset/version scope và tình trạng nhiều holds. Không dùng một cờ held=true chung làm lý do giữ toàn bộ tenant vô thời hạn.

### 13.2. Khi release hold

Kết thúc hold **không tự cho phép xóa ngay** mà phải tính lại baseline retention, những hold khác, trạng thái data subject/case và tác động tại copies. Cần quyết định disposition mới nếu đủ điều kiện.

## 14. Xóa dữ liệu, hạn chế sử dụng và crypto-erasure

**Deletion** có thể liên quan nhiều kho và dạng dữ liệu. Review phải hỏi **đã xóa gì, ở đâu, bằng chứng nào**.

| Hành động | Tác động | Giới hạn |
| --- | --- | --- |
| Hard delete row | Loại row khỏi active store | Replica, logs, backup, exports có thể còn |
| Soft delete flag | Ngăn một số đọc/sử dụng | Dữ liệu vẫn tồn tại, SQL reader có thể bypass |
| Revoke permission | Ngừng quyền actor/action | Không xóa bản gốc hoặc file đã tải |
| Remove from index | Ngăn truy vấn từ search | Bản nguồn và cache khác có thể còn |
| Aggregate/anonymize có đánh giá | Giảm độ chi tiết/liên kết theo phương pháp | Không mặc định đạt anonymization từ một biến đổi |
| Crypto-erasure | Mất khả năng giải mã khi khóa bị xử lý đúng | Còn key/plaintext copies, backup hoặc recipient |
| Retire artifact | Ngừng xuất hoặc phục vụ bản file | Object cũ có thể còn tồn tại theo lifecycle |

### 14.1. Một hành động “xóa” có nhiều mốc

~~~text
ELIGIBLE
 -> REVIEWED_FOR_DISPOSITION
 -> APPROVED
 -> SCHEDULED
 -> EXECUTING
 -> EXECUTED_AT_TARGET
 -> VERIFIED_AT_TARGET
 -> RECONCILED_WITH_COPIES
~~~

Nếu một target thất bại, trạng thái tổng hợp nên là **PARTIAL/PENDING**, không tự là VERIFIED. Không sửa hồ sơ review để che mất lỗi.

### 14.2. Crypto-shredding có điều kiện

Hủy một khóa chỉ giảm khả năng đọc trong phạm vi nếu **mọi bản sao khóa cần thiết và plaintext liên quan được kiểm soát**. Nếu một DEK dùng chung nhiều record, hủy nó có thể làm mất chứng từ còn nghĩa vụ giữ. Review phải phân biệt **revoke decrypt permission** với **destroy key material**.

## 15. Bản sao dẫn xuất: Event, log, analytics, OCR và AI

Một lỗi phổ biến là review chỉ cơ sở dữ liệu chính, trong khi dữ liệu đã lan ra:

~~~text
Source record
  -> API response / browser cache
  -> Event / CDC / DLQ
  -> Search index / vector index
  -> Analytics warehouse / notebook
  -> CSV / XLSX / PDF export
  -> OCR text / thumbnail / embedding
  -> Observability logs / traces / crash dumps
  -> Email / webhook / external provider
  -> Backup / snapshot / staging fixture
~~~

### 15.1. Event/CDC

Một field bị xóa khỏi API response không có nghĩa đã bị bỏ khỏi event schema. Consumer có thể giữ raw payload trong broker, retry topic, DLQ hoặc warehouse. Review cần **schema version, topic retention, consumer list, replay behavior và xóa bản dẫn xuất**.

### 15.2. Log/APM

Một service có thể mask phone ở UI nhưng log full request body trước serializer. Review kiểm tra logging interceptors, debug traces, SQL parameters, audit, crash dumps và provider telemetry. Nếu dữ liệu không cần cho chẩn đoán, **ngừng ghi ở nguồn** thay vì chỉ xóa vài dòng sau sự cố.

### 15.3. OCR/document

Ảnh/PDF có thể tạo **OCR text, layer chữ, annotation, metadata, thumbnail và search snippets**. Xóa ảnh gốc nhưng giữ OCR nội dung có thể không đạt kết quả mong muốn. Review cần **lineage theo từng derivative asset**.

### 15.4. AI/RAG/embedding

Prompt, retrieval chunks, tool outputs, embeddings, provider logs và model-generated files đều có thể chứa hoặc làm suy ra dữ liệu cá nhân. Một lifecycle review phải xem **purpose/recipient của AI, hạn dữ liệu ở provider, bảo vệ vector store và cơ chế xóa/sửa bản dẫn xuất**. Không đưa full raw customer records vào prompt chỉ để chạy kiểm tra lifecycle.

## 16. Backup và restore là phần của lifecycle review

Backup có thể chứa dữ liệu đã xóa khỏi active DB hoặc quyền cũ đã bị revoke. Vì vậy cần kiểm tra:

- Snapshot/object version có retention/expiry nào?
- Khóa giải mã bản backup và key version còn được phép giữ không?
- Khi restore, app có phục hồi **grant, label, policy version hoặc dữ liệu sai** cũ?
- Có deletion/revocation/correction ledger để re-apply trước mở traffic không?
- Có bằng chứng restore rehearsal không?
- Các bản backup bất biến được xử lý như thế nào khi không xóa từng record ngay?
- Có thời hạn review cho technical exception và kiểm soát bù trừ không?

### 16.1. Restore reconciliation

~~~text
Restore database snapshot
 -> Load trusted current policy and decision ledgers
 -> Reapply revocations, corrections, deletion manifests
 -> Recompute labels and retention eligibility
 -> Rebuild caches/search indexes with allowed fields
 -> Reconcile key access and outstanding holds
 -> Verify sensitive APIs and export paths
 -> Open serving only after policy checks pass
~~~

Không cho rằng **backup encrypted** nghĩa không phải quản trị retention. Cũng không tự hủy key cần khôi phục chứng cứ đã xác minh.

## 17. Dữ liệu thử nghiệm và môi trường phi sản xuất

Production snapshot, CI artifact và log lỗi có thể trở thành bản sao tồn tại lâu ngoài inventory. Review phải bao gồm:

- Nguồn dữ liệu fixture và evidence nguồn synthetic.
- Test tenant/subject refs khác production.
- Không dùng production key/KMS grant ở staging.
- Quyền developer và nhà cung cấp môi trường test.
- Artifact lưu ở CI logs, screenshots, crash dumps và issue trackers.
- TTL và cleanup của môi trường ephemeral.
- Ảnh/PDF/OCR và dữ liệu free text dùng trong test.
- Quy trình khi cần dữ liệu thật theo ngoại lệ đã duyệt.

### 17.1. Không gắn nhãn “test” là đủ

Một CSV có tên test-data.csv vẫn có thể chứa dữ liệu khách hàng thật. Review cần **provenance, quyền sử dụng, masking/anonymization đánh giá đúng và điều kiện dọn bản sao**, không chỉ dựa filename.

## 18. Review theo lịch và review theo sự kiện

Một lịch review có ích, nhưng nhiều thay đổi rủi ro không thể chờ đến kỳ.

| Trigger | Ví dụ | Scope review |
| --- | --- | --- |
| Scheduled cadence | Rà soát data product theo mức rủi ro | Purpose, owner, labels, copies, grants |
| New field/schema | Thêm recipientNote hoặc free text | Collection necessity, label, event/log |
| New consumer/provider | Analytics hoặc AI provider mới | Recipient/purpose/data minimization |
| New export/report | Tạo CSV hoặc API bulk | Row/field access, retention và egress |
| Classification upgrade | OCR phát hiện giấy tờ nhạy cảm | Labels, quyền, copied artifacts |
| Incident/DLP alert | File gửi nhầm recipient | Exposure scope, copies, access |
| Role/org change | Team khác quản lý case | Owner, grants, JIT, delegation |
| Case/workflow closure | Giao hàng, hợp đồng, dự án kết thúc | Raw access, retention trigger |
| Retention expiry | Record đủ điều kiện disposition | Holds, copies, purge status |
| Hold created/released | Điều tra/tranh chấp có căn cứ | Recompute eligibility, access restriction |
| Data quality correction | Thông tin gắn sai chủ thể | Downstream correction/retraction |
| Restore/migration | Chuyển DB, reindex, rebuild | Stale rights/data and lineage |
| KMS/key event | Rotation/compromise | Encrypted copies, key scope |
| Vendor exit | Chấm dứt hợp đồng xử lý dữ liệu | Return/deletion verification |
| System decommission | Ngừng service cũ | Archive, dependencies, backups, credentials |

### 18.1. Cadence theo rủi ro thay vì một chu kỳ cố định

Hệ thống chứa Restricted documents với nhiều recipient có thể cần review thường xuyên hơn một bảng kỹ thuật ít dữ liệu. Nhưng **một số sự kiện phải kích hoạt ngay** khi có thay đổi quan trọng. Không ấn định các mốc ngày/tuần cố định như nghĩa vụ pháp lý chung.

### 18.2. Không tạo hàng loạt review trùng lặp

Nhiều trigger có thể cùng tác động một asset. Thiết kế **dedup/correlation theo asset, policy version, changeRef và review scope** để tránh analyst xử lý 20 ticket giống nhau, đồng thời không gộp nhầm quyết định cho những recipient/versions khác nhau.

## 19. Thiết lập RACI và quyền phê duyệt

| Vai trò | Trách nhiệm |
| --- | --- |
| Data owner | Xác nhận purpose, necessity, nhãn, mức chia sẻ được phép |
| Business process owner | Xác nhận workflow và điều kiện kết thúc nhiệm vụ |
| Security/privacy reviewer | Đánh giá rủi ro, mức nhạy cảm, data minimization |
| Retention/legal specialist | Xác minh retention/hold/notification nếu có căn cứ áp dụng |
| System/API owner | Thực hiện thay đổi schema, auth, endpoint, masking |
| Storage/backup owner | Xử lý bản sao, version, restore và evidence |
| IAM/KMS owner | Grants, service identities, decrypt rights |
| Data engineering/BI owner | Warehouse, analytics, CDC và export |
| Partner/vendor owner | Recipient scope, onward sharing, xác nhận xử lý |
| QA/reviewer độc lập | Kiểm tra kết quả và negative tests |
| Review coordinator | Điều phối deadline, dependencies, trạng thái và risk register |

### 19.1. Không tự phê duyệt thay đổi nhạy cảm

Một actor được giao thực hiện purge hoặc tăng quyền không nên **tự tạo phê duyệt cho chính mình** khi chính sách yêu cầu separation of duties. Với hành động khó đảo ngược như destroy key hoặc xóa chứng cứ có thể bị hold, cần kiểm soát thẩm quyền và preconditions riêng.

### 19.2. Ownership biến mất là một phát hiện

Nếu không ai nhận trách nhiệm data product hoặc kho bản sao, đặt trạng thái **OWNER_MISSING/ESCALATE** và biện pháp hạn chế sử dụng phù hợp. Không tự đổi owner thành người chạy script rồi xem governance đã đủ.

## 20. Quy trình review có bước rõ ràng

Một lifecycle review thường đi qua:

1. **Initiate:** trigger, scope, owner, priority và risk.
2. **Freeze context:** snapshot refs, policy version, inventory/lineage watermark.
3. **Discover:** datasets, fields, sources, copies, recipient flows.
4. **Assess:** purpose/necessity, classification, accuracy, access, retention/holds.
5. **Decide:** KEEP / MINIMIZE / RESTRICT / RECTIFY / ARCHIVE / DISPOSE / ESCALATE với điều kiện cụ thể.
6. **Approve:** người có thẩm quyền chấp thuận action, ưu tiên và giới hạn.
7. **Plan execution:** tách tasks theo DB/API/warehouse/log/backup/provider.
8. **Execute:** change/cleanup/revoke/migrate/notify theo hệ thống.
9. **Verify:** test đường đọc, bản sao và policy thực tế, không chỉ ticket state.
10. **Close/review next:** bằng chứng, unresolved/exception, trigger review kế tiếp.

~~~mermaid
flowchart TD
    A[Trigger / scheduled review] --> B[Scope + snapshot + owner]
    B --> C[Inventory + purpose + lineage]
    C --> D[Classification, access, sharing, retention]
    D --> E{Có xung đột hoặc thiếu chứng cứ?}
    E -->|Có| F[Restrict / owner escalation / evidence review]
    F --> D
    E -->|Không| G[Quyết định scoped + phê duyệt]
    G --> H[Action plan theo từng target]
    H --> I[Thực thi API, DB, storage, consumers]
    I --> J[Đối soát bản sao + test quyền]
    J --> K{Tất cả target được xác minh?}
    K -->|Không| L[PARTIAL / RETRY / EXCEPTION]
    L --> I
    K -->|Có| M[CLOSE VERIFIED + next review trigger]
~~~

## 21. Trạng thái review không phải trạng thái xóa

Gợi ý state machine:

~~~text
CREATED
 -> CONTEXT_VALIDATED
 -> INVENTORY_IN_PROGRESS
 -> READY_FOR_DECISION
 -> DECISION_PENDING_APPROVAL
 -> APPROVED_ACTION_PLAN
 -> EXECUTING
 -> VERIFYING
 -> VERIFIED_CLOSED

Nhánh:
  NEEDS_OWNER
  NEEDS_POLICY_REVIEW
  NEEDS_EVIDENCE
  CONFLICTED
  PARTIAL_EXECUTION
  BLOCKED_BY_HOLD
  DEFERRED_WITH_APPROVED_EXCEPTION
  REOPENED_ON_NEW_CHANGE
~~~

**VERIFIED_CLOSED** chỉ phù hợp cho phần scope đã được kiểm tra. Một review có nhiều target có thể **đóng một target** nhưng chưa đóng review chung vì external recipient hoặc backup còn PENDING.

### 21.1. Bốn thời điểm riêng

| Timestamp | Ý nghĩa |
| --- | --- |
| triggeredAt | Có sự kiện hoặc đến kỳ review |
| decidedAt | Quyết định được ghi với version |
| executedAt per target | Hành động đã chạy ở một target |
| verifiedAt per target | Bằng chứng chứng minh outcome ở target |

Không lấy triggeredAt làm thời điểm data đã được xóa; không lấy provider ACK làm verifiedAt cho mọi bản đã tải.

## 22. Decision matrix: Review nên đưa ra hành động gì?

| Kết luận | Khi nào | Hành động / kiểm chứng |
| --- | --- | --- |
| **KEEP_WITH_SCOPE** | Purpose còn và quyền đúng | Ghi điều kiện review lại; không giữ raw rộng hơn |
| **MINIMIZE_COLLECTION** | Field không cần hoặc thu quá chi tiết | Thay form/API/SDK; test không thu |
| **MINIMIZE_OUTPUT** | Consumer chỉ cần derived status | DTO/event projection, test raw absent |
| **RECLASSIFY** | Label sai hoặc thiếu | Owner approve, update catalog + PEP |
| **RESTRICT_ACCESS** | Actor/recipient hết nhiệm vụ | Revoke grants, token/caches, test DENY |
| **RECTIFY** | Dữ liệu sai, gắn nhầm chủ thể | Sửa nguồn, propagate correction |
| **STOP_SHARING** | Recipient/purpose không còn hợp lệ | Ngăn egress mới, xử lý bản đã chia sẻ riêng |
| **ARCHIVE_AND_RESTRICT** | Còn nghĩa vụ giữ nhưng không cần dùng thường ngày | Vault/ACL hẹp, có restore plan |
| **DISPOSE** | Hết nhu cầu và đủ điều kiện | Delete/purge theo bản sao, verify |
| **PRESERVE_WITH_HOLD** | Có hold được xác minh | Hạn truy cập, track review due/release |
| **ESCALATE/DEFER** | Thiếu owner, conflict hoặc không thể thực thi | Biện pháp tạm và deadline có chủ |
| **NEW_APPROVAL_REQUIRED** | Purpose/recipient mới | Không tự tái sử dụng phê duyệt cũ |

### 22.1. Một dataset có thể cần nhiều quyết định

Ví dụ **cùng một order**: giữ chứng từ trong archive theo retention, revoke shipper, xóa cache phone, giữ status cho Support và chuyển data warehouse sang aggregate. Vì vậy **một trường reviewStatus chung** không thể mô tả mọi quyết định.

## 23. Action plan có target, owner và điều kiện đóng

Một quyết định review phải chuyển thành **action items độc lập**, ví dụ:

| ActionRef | Target | Hành động | Owner | Verified by |
| --- | --- | --- | --- | --- |
| ACT-01 | delivery-api | Chặn read_raw khi assignment kết thúc | API owner | Negative API tests |
| ACT-02 | event topic | Loại contact khỏi event mới | Producer owner | Schema + consumer test |
| ACT-03 | cache | Clear expired contact cache | Platform owner | Cache inspect/test |
| ACT-04 | BI | Chuyển sang regional aggregate | BI owner | Query contract |
| ACT-05 | export store | Xóa file hết retention không hold | Storage owner | Object/version inventory |
| ACT-06 | evidence vault | Giữ chứng từ thuộc hold trong scope | Records owner | Hold + ACL audit |
| ACT-07 | partner | Ngừng lượt share mới, xin xác nhận bản đã có | Partner owner | ACK/APPLIED evidence |
| ACT-08 | restore | Ngăn stale grant/purged record hồi sinh | Backup owner | Restore rehearsal |

### 23.1. Thực thi thành công khác xác minh thành công

Một job trả exit code 0 có thể chỉ chứng minh script đã chạy; không bảo đảm **file version đã biến mất khỏi mọi region**, hay endpoint từ chối user cũ. Cần có **target-specific verification**.

### 23.2. Quyết định không thể thực thi ngay

Nếu một storage bất biến chưa cho phép xóa từng bản, ghi **technical deviation**, owner, hạn review, biện pháp giảm quyền/khóa, expiry của bản sao và bằng chứng. Không đánh dấu DISPOSED chỉ vì thao tác bị lên lịch.

## 24. Evidence ledger: Bằng chứng tối thiểu và có kiểm soát

Cần lưu đủ dữ liệu kiểm chứng mà không tạo kho raw PII mới.

Một record minh họa:

~~~json
{
  "reviewRef": "LIFECYCLE-REVIEW-DEMO-042",
  "reviewVersion": 3,
  "trigger": "SHIPMENT_VERIFIED_COMPLETE",
  "scopeRef": "SHIPMENT-COHORT-DEMO-014",
  "snapshotRef": "SNAPSHOT-DEMO-2026-11",
  "ownerRef": "DATA-OWNER-DEMO",
  "classificationRefs": ["CONFIDENTIAL_CONTACT"],
  "purposeRefs": ["active_delivery", "approved_reconciliation"],
  "decisionRefs": ["DEC-DEMO-1", "DEC-DEMO-2"],
  "policyRefs": ["retention-contact-v4", "access-delivery-v6"],
  "actionTargets": [
    {
      "targetRef": "delivery-api",
      "action": "RESTRICT_ACCESS",
      "state": "VERIFIED",
      "evidenceRef": "EVIDENCE-DEMO-101"
    },
    {
      "targetRef": "partner-copy",
      "action": "STOP_SHARING_AND_RECONCILE",
      "state": "PENDING_EXTERNAL_CONFIRMATION",
      "evidenceRef": "EVIDENCE-DEMO-102"
    }
  ],
  "state": "PARTIAL_EXECUTION",
  "nextReviewTriggerRef": "PARTNER_CONFIRMATION_OR_DEADLINE"
}
~~~

**Đây là minh họa contract**, không phải thư viện/sản phẩm chạy sẵn. Không chứa raw phone, địa chỉ, file, API key, DEK hoặc toàn bộ subject list. **AssetRef và subject/tenant refs vẫn có thể liên kết cá nhân**, cần retention, quyền và mục đích riêng.

### 24.1. Các cấp evidence

- **Metadata:** policy version, action type, target, count band, timestamp, result code.
- **Masked sample:** chỉ khi cần xác minh classification/masking và được phép.
- **Scoped evidence link:** viewer có authorization theo case/field/time.
- **Raw proof trong vault:** phục vụ review có căn cứ, có audit và retention riêng.

Không đưa raw snapshot vào ticket, email, chat hoặc SIEM chung “cho tiện kiểm chứng”.

### 24.2. Không ghi kết luận rộng hơn phép kiểm tra

Một lần API trả DENY cho user A không chứng minh mọi actor đã bị revoke. Một query không thấy row trên DB chính không chứng minh backup/provider đã xóa. Evidence nên ghi **method, target, scope, version và giới hạn**.

## 25. Policy-as-code để lập review và yêu cầu bằng chứng

Pseudo YAML sau chỉ mô tả chính sách, không phải cấu hình sẵn của một engine:

~~~yaml
policy_id: data_lifecycle_review
version: 4
taxonomy_ref: approved_data_classification_v2

review_defaults:
  missing_owner: escalate_and_restrict_new_sensitive_sharing
  missing_purpose: require_necessity_review
  unknown_label: classify_before_raw_export
  expired_review: trigger_review
  action_without_authority: deny
  destructive_action_without_approved_scope: deny
  unverified_copy: record_pending_not_deleted
  raw_pii_in_review_log: forbidden

triggers:
  - scheduled_risk_based_review
  - field_or_schema_change
  - new_processor_or_external_recipient
  - classification_conflict
  - purpose_or_assignment_end
  - retention_eligibility_event
  - hold_created_or_released
  - incident_or_dlp_finding
  - restore_or_decommission

review_requirements:
  scope:
    - asset_and_field_refs
    - tenant_or_business_domain
    - purpose_and_recipient_refs
    - source_and_derived_copies
    - policy_versions
    - snapshot_or_watermark
  assessments:
    - collection_necessity
    - data_accuracy_and_classification
    - current_effective_access
    - onward_sharing
    - retention_and_exception
    - deletion_and_backup
  decisions:
    - KEEP_WITH_SCOPE
    - MINIMIZE_COLLECTION
    - MINIMIZE_OUTPUT
    - RESTRICT_ACCESS
    - RECTIFY
    - RECLASSIFY
    - ARCHIVE_AND_RESTRICT
    - DISPOSE
    - PRESERVE_WITH_HOLD
    - ESCALATE

verification:
  target_specific_evidence: true
  distinguish_executed_from_verified: true
  require_negative_access_tests_where_applicable: true
  require_restore_reconciliation: true
  require_external_status_tracking: true

governance:
  separation_of_duties_for_destructive_changes: true
  record_owner_approver_and_reason: true
  never_reactivate_stale_access_automatically: true
  audit_metadata_only: true
~~~

### 25.1. Policy-as-code phải có điểm thực thi

Viết YAML không tự xóa field hay revoke token. Cần mapping từng rule sang **PAP/PDP/PEP, DB jobs, access service, object storage, event producers, backups và provider workflows**. Review phải xác minh bản nào **được triển khai**, không đánh dấu hoàn tất chỉ dựa vào code merge.

## 26. Hợp đồng dữ liệu cho review workflow

Một service có thể tách:

~~~text
lifecycle_review(
  review_ref, trigger_ref, scope_ref,
  snapshot_ref, policy_version,
  owner_ref, state, review_version,
  created_at, review_due_at, closed_at
)

lifecycle_review_assessments(
  assessment_ref, review_ref,
  dimension, finding_code, severity_band,
  evidence_ref, reviewer_ref
)

lifecycle_review_decisions(
  decision_ref, review_ref, asset_scope_ref,
  action_type, approval_ref, reason_code,
  decision_version, effective_at
)

lifecycle_review_targets(
  target_ref, decision_ref,
  system_ref, copy_ref, action_state,
  executed_at, verified_at, evidence_ref
)

lifecycle_review_audit(
  audit_ref, review_ref, actor_ref,
  transition, reason_code, recorded_at
)
~~~

Không đưa raw customer columns hoặc full document bytes vào các bảng quản trị này.

### 26.1. Optimistic locking cho quyết định

~~~sql
-- SQL minh họa. Source event, actor, tenant và quyền
-- phê duyệt phải được xác minh ở application/service policy.
UPDATE lifecycle_review
SET state = :approved_next_state,
    review_version = review_version + 1
WHERE review_ref = :trusted_review_ref
  AND review_version = :expected_version
  AND state = :expected_state;
~~~

Nếu 0 rows updated, có thể bản review đã đổi, trạng thái không phù hợp hoặc reviewRef không tồn tại. Không tự báo “approve thành công” khi transaction không đổi gì.

### 26.2. Đóng một target có điều kiện

~~~sql
-- Pseudo SQL, không thay xác minh thực tế ở target.
UPDATE lifecycle_review_targets
SET action_state = 'VERIFIED',
    verified_at = CURRENT_TIMESTAMP,
    evidence_ref = :trusted_evidence_ref
WHERE target_ref = :trusted_target_ref
  AND decision_ref = :trusted_decision_ref
  AND action_state = 'EXECUTED'
  AND :verification_checks_passed = TRUE;
~~~

Biến **verification_checks_passed** phải được tính từ một quy trình kiểm tra có thẩm quyền; không nhận cờ true từ client để tự ghi VERIFIED.

## 27. Java/Spring Boot: Ranh giới orchestration

Đoạn Java minh họa **mô hình domain**, không phải ứng dụng Spring Boot hoàn chỉnh hoặc code có thể chạy độc lập:

~~~java
import java.time.Instant;
import java.util.List;

public enum LifecycleDecisionType {
    KEEP_WITH_SCOPE,
    MINIMIZE_COLLECTION,
    MINIMIZE_OUTPUT,
    RECLASSIFY,
    RESTRICT_ACCESS,
    RECTIFY,
    ARCHIVE_AND_RESTRICT,
    DISPOSE,
    PRESERVE_WITH_HOLD,
    ESCALATE
}

public record LifecycleScope(
    String assetRef,
    String tenantRef,
    String purposeRef,
    String copyGraphVersion
) {}

public record LifecycleFinding(
    String dimension,
    String reasonCode,
    String evidenceRef
) {}

public record LifecycleDecision(
    String decisionRef,
    LifecycleDecisionType type,
    String policyRef,
    String approvedByRef
) {}

public record LifecycleReviewResult(
    String reviewRef,
    String snapshotRef,
    List<LifecycleFinding> findings,
    List<LifecycleDecision> proposedDecisions,
    Instant reviewedAt
) {}
~~~

### 27.1. Review service phải tách đề xuất và thực thi

~~~java
// Các interface phía dưới là ví dụ thiết kế,
// không bao gồm implementation.
public final class LifecycleReviewService {
    private final InventoryGateway inventory;
    private final LifecyclePolicyEvaluator policy;
    private final ReviewLedger ledger;

    public LifecycleReviewService(
            InventoryGateway inventory,
            LifecyclePolicyEvaluator policy,
            ReviewLedger ledger) {
        this.inventory = inventory;
        this.policy = policy;
        this.ledger = ledger;
    }

    public LifecycleReviewResult proposeReview(
            AuthenticatedReviewer reviewer,
            LifecycleScope scope) {

        // Không tin tenantRef/owner/approver do client tự nhận.
        policy.requireReviewerAuthorized(reviewer, scope);

        var snapshot = inventory.loadTrustedSnapshot(scope);
        var findings = policy.evaluateCurrentContext(
                reviewer, snapshot);

        // Chỉ đề xuất quyết định, không tự xóa dữ liệu.
        var proposals = policy.proposeScopedActions(
                snapshot, findings);

        return ledger.recordProposals(
                reviewer, snapshot, findings, proposals);
    }
}
~~~

**InventoryGateway, LifecyclePolicyEvaluator, ReviewLedger, AuthenticatedReviewer** là interface/domain giả định. Bản thực tế cần service phê duyệt riêng, phân quyền, transactional outbox, versioning, plan thực thi, KMS/storage connectors, và test các trường hợp lỗi.

### 27.2. Đừng để một API review có quyền xóa toàn tenant

Một review service có thể đề xuất DISPOSE, nhưng việc xóa hoặc destroy key nên ở **execution service có principal và authority riêng**, scope hẹp và preconditions. Tránh một service account vừa có quyền đọc mọi raw data vừa xóa tất cả hệ thống.

## 28. Orchestration: Từ trigger đến VERIFIED

~~~text
function reviewLifecycle(trigger, reviewerSession):
    reviewer = authenticateReviewer(reviewerSession)
    scope = resolveTrustedScope(trigger)
    requireReviewAuthorization(reviewer, scope)

    snapshot = inventory.captureVersionedMetadata(scope)
    graph = lineage.loadSourcesCopiesAndRecipients(snapshot)
    context = resolveApprovedPurposeLabelRetentionAndAccess(scope)

    if context.missingOwner or context.hasUnresolvedConflict:
        createReviewBlockerWithSafeRestrictions()
        return NEEDS_REVIEW

    findings = assessNecessityAndProtection(graph, context)
    plan = proposeActionsPerAssetAndCopy(findings)

    requireApprovalForEachSensitiveOrDestructiveAction(plan)
    writeVersionedDecisionAndOutbox(plan)

    for target in plan.targets:
        checkTargetPreconditionsAndCurrentPolicy(target)
        executeIdempotently(target)
        verification = verifyTargetUsingTrustedMethod(target)
        recordTargetStateAndEvidence(verification)

    if any(target is PENDING or FAILED or UNKNOWN):
        markReviewPartialAndScheduleEscalation()
        return PARTIAL_EXECUTION

    verifyCrossSystemDependenciesAndRestorePlan()
    closeOnlyReviewedScopeWithEvidence()
    return VERIFIED_CLOSED
~~~

### 28.1. Snapshot không phải khóa vô hạn

Nếu policy, role hoặc data changes trong khi review chạy, worker phải kiểm tra **decision version/expected state** trước action, nhất là xóa dữ liệu, revoke rộng hoặc phát file. Không dùng approval cũ cho asset/version mới không có trong scope.

### 28.2. Event idempotency

Nhiều trigger giống nhau có thể phát song song. Một cơ chế có thể dedup theo **triggerRef + scopeRef + snapshot/policy version**, nhưng không gom hai hành động khác recipient/copy chỉ vì cùng dataset. Retry phải **không tạo thêm xóa hoặc grant mới ngoài ý định**.

## 29. Khi policy và các hệ thống bất đồng

Các tình huống khó:

| Xung đột | Hệ quả | Hành vi phù hợp |
| --- | --- | --- |
| Catalog ghi Public, scanner thấy contact | Có thể lộ raw | Tạm hạn use/export, review label |
| Retention expired nhưng hold active | Xóa có thể phá chứng cứ | Không xóa scope hold; review căn cứ |
| API revoke nhưng BI có direct SELECT | Quyền hiệu lực còn | Xem full access graph |
| DB đã delete nhưng event replay mang raw | Dữ liệu hồi sinh ở consumer | Reconcile stream/consumer và deletion ledger |
| Key retired nhưng backup cần restore | Không đọc được bản cần giữ | Kiểm tra key lifecycle, rollback/restore |
| Partner báo APPLIED nhưng chưa có evidence | Chưa chứng minh xử lý | Pending verification đúng target |
| Owner muốn giữ raw vô thời hạn, mục đích không rõ | Dữ liệu thừa và rủi ro | Escalate, giới hạn quyền, yêu cầu căn cứ |
| Product cần thêm field chưa phân loại | Schema drift | Không phát cho recipient mới trước review |
| Analytics cần granularity cao, privacy yêu cầu coarse | Tranh chấp nhu cầu | Chứng minh business necessity và thiết kế tối thiểu |
| Backup snapshot có grant cũ | Stale access sau restore | Reapply revocation và test trước serving |

### 29.1. Bất đồng cần được ghi, không che

Một review **CONFLICTED** có thể là kết quả đúng tại thời điểm đó. Không sửa label/retention metadata chỉ để qua validation hoặc báo COMPLETED. Ghi owner, giải thích, biện pháp hạn chế tạm, deadline và điều kiện giải quyết.

## 30. Monitoring và chỉ số của chương trình lifecycle review

| Metric | Câu hỏi | Giới hạn cần ghi |
| --- | --- | --- |
| Review coverage | Có bao nhiêu asset/flow quan trọng đã có review hợp lệ? | Mẫu số phải từ inventory được quản trị |
| Reviews overdue by risk | Scope nào trễ so với policy? | Không dùng một hạn cố định cho mọi asset |
| Unknown owners | Bao nhiêu nguồn/bản copy chưa có owner? | Chỉ phản ánh coverage inventory |
| Purpose gaps | Bao nhiêu field có purpose thiếu/không còn xác minh được? | Không tự kết luận tất cả bất hợp pháp |
| Raw disclosures reduced | Đã giảm bao nhiêu đường/field phát raw? | Phải đo trên output thực, không chỉ config |
| Stale entitlements | Grant còn sau assignment end? | Phải xét quyền hiệu lực |
| Disposition eligible vs verified | Bao nhiêu target đủ điều kiện, bao nhiêu đã thực thi/kiểm chứng? | Không gộp scheduled với deleted |
| Holds overdue for review | Hold không có review mới? | Hold hợp lệ có thể vẫn cần |
| Copy reconciliation | Bao nhiêu hệ thống/recipient đã được xác nhận? | ACK không đồng nghĩa VERIFIED |
| Derived copy leakage | Log, OCR, export có raw còn sót? | Detector có false negatives |
| False classification rates | Label nào sai qua review? | Phụ thuộc tập đối soát |
| Data quality propagation | Sửa nguồn có tới downstream không? | Cần test lineage |
| Restore regressions | Có stale grants/data sau restore? | Diễn tập và scope rõ |
| Actions without evidence | Có tác vụ chỉ ghi done nhưng thiếu verify? | Cần threshold/escalation |
| Exception aging | Deviation còn hiệu lực quá lâu? | Không tự buộc xóa khi hold hợp lệ |
| Cost/operational impact | Giảm lưu/compute mà không hỏng mục đích? | Không ưu tiên chi phí trước nghĩa vụ |

### 30.1. Đếm số review không đủ

100 cuộc review đóng nhanh nhưng không sửa field dư hoặc stale grants có thể kém hơn 10 review có evidence thực. KPI nên kết hợp **coverage, quality, remediation verified, residual risks và ảnh hưởng đến workflow hợp lệ**.

### 30.2. Mẫu số phải minh bạch

“98% assets reviewed” không đáng tin nếu inventory chỉ biết 50% bản sao. Review nên phân biệt **known coverage** với **unknown lineage/copy locations** và công khai blind spots cho owner.

## 31. Kiểm thử lifecycle review theo từng quyết định

| Test case | Kết quả kỳ vọng |
| --- | --- |
| Field mới thêm nhưng chưa có purpose | Review được kích hoạt, không mặc định cho export |
| Label thiếu hoặc conflict | Chuyển review/restrict theo policy |
| Dataset không có owner | NEEDS_OWNER, không tự duyệt |
| Actor chuyển team | Thu hồi quyền raw đúng assignment |
| Role bị revoke nhưng JWT cache cũ | Sensitive API không phục vụ raw ngoài quyền |
| Shipper hoàn thành task | Không đọc contact qua đường cũ |
| Case khác còn active | Không thu hồi quyền hợp lệ ngoài scope |
| Purpose hết nhưng retention còn | Ngừng use/share, giữ đúng chứng từ |
| Retention expiry với hold active | Không xóa dữ liệu thuộc hold |
| Release một hold nhưng hold khác còn | Không xóa trước khi review tổng thể |
| Disposition job thành công trên DB | Không báo mọi copy đã xóa |
| Backup chứa bản dữ liệu quá hạn | Có lifecycle/reconciliation riêng |
| Restore snapshot cũ | Reapply correction/delete/revoke trước serving |
| OCR text tồn tại sau xóa PDF | Không kết luận deletion hoàn tất |
| DLP phát hiện export raw | Review egress and recipient scope |
| Event producer bỏ field nhưng DLQ còn raw | Follow-up lifecycle cho backlog |
| Analytics dùng field không cần | Chuyển projection/aggregate, xác minh query |
| JSON/CSV export chứa sheet/metadata raw | Không coi UI masking là đầy đủ |
| AI provider có prompt raw không cần | Rà lại input minimization và provider |
| Staging snapshot dùng production PII | Kiểm soát exception hoặc synthetic migration |
| KMS DEK dùng chung nhiều asset | Không hủy key cho một record mù quáng |
| Reviewer tự cấp APPROVED cho mình | Từ chối nếu thiếu thẩm quyền |
| Job chạy trên policy version cũ | Revalidate trước destructive action |
| Trùng trigger/event | Không tạo duplicate irreversible action |
| Target thất bại nhưng các target khác pass | PARTIAL, không VERIFIED_CLOSED |
| Partner chỉ ACK request xóa | PENDING_EXTERNAL_CONFIRMATION |
| Missing audit evidence | Không tự mark verified |
| App log chứa raw trong error path | Scanner/test phát hiện và hành động |
| Review closed rồi schema đổi | Trigger review mới thay vì tái dùng approval cũ |
| User dữ liệu yêu cầu sửa sai | Có correction và downstream reconciliation khi áp dụng |

### 31.1. Given–When–Then

~~~text
Given:
  - shipment S đã kết thúc theo nguồn trạng thái tin cậy
  - policy chỉ cho courier xem raw contact khi active assignment
When:
  - review phát hiện quyền courier còn tồn tại
Then:
  - quyết định RESTRICT_ACCESS đúng scope
  - auth/cache/token paths được cập nhật theo kiến trúc
  - API raw contact từ chối courier ở shipment S
  - review không tự xóa các chuyến khác đang active

Given:
  - một chứng từ hết baseline retention
  - có preservation hold hợp lệ trong scope file version V
When:
  - disposition trigger chạy
Then:
  - file V không bị xóa bởi baseline job
  - quyền xem thường ngày vẫn có thể bị hạn chế
  - hold có owner, review due và release condition

Given:
  - source row được xóa và job báo thành công
  - OCR index/backup còn bản dẫn xuất
When:
  - review xác minh deletion
Then:
  - kết luận PARTIAL hoặc scope-limited VERIFIED
  - không tuyên bố mọi bản sao đã xóa
  - tiếp tục action với index/backup theo policy

Given:
  - review đã approved action cho schema version 2
  - producer thêm field mới ở version 3
When:
  - worker chuẩn bị áp quy tắc chia sẻ cũ
Then:
  - schema/policy version mismatch cần re-evaluation
  - field mới không tự được phát ra recipient
~~~

## 32. Case study: Review vòng đời contact và chứng từ giao hàng

Một nền tảng thương mại có:

~~~text
orders(
  order_ref, tenant_ref, customer_ref,
  status, recipient_phone, delivery_address,
  delivery_note, created_at
)

shipments(
  shipment_ref, order_ref, courier_ref,
  assignment_state, completed_at
)

delivery_evidence(
  document_ref, order_ref, object_ref,
  ocr_ref, classification, version
)

data_exports(
  export_ref, purpose_ref, recipient_ref,
  file_ref, state, created_at
)

lifecycle_review(
  review_ref, scope_ref, owner_ref,
  snapshot_ref, state, policy_version
)
~~~

### 32.1. Hiện trạng qua kiểm kê

1. Phone và address đã được mã hóa ở tầng ứng dụng, nhưng Support vẫn có API raw rộng.
2. Courier được giao một shipment có quyền xem contact trong chuyến; khi hoàn thành, token cũ đôi lúc vẫn được nhận.
3. Notification Service chỉ cần status nhưng đang nhận full OrderEntity trong event.
4. Analytics lưu raw address ở warehouse dù báo cáo chỉ dùng region.
5. PDF chứng từ giao nhận có ảnh gốc, OCR text và thumbnail.
6. Export job định kỳ tạo CSV cho đối tác, một số recipient đã kết thúc hợp đồng.
7. Log request có thể chứa raw deliveryNote ở error path.
8. Staging có bản snapshot production dùng để debug.
9. Backup có ciphertext và grants cũ; restore chưa đối soát deletion ledger.
10. Một số chứng từ có hold được xác minh; không phải mọi record đều có hold.
11. Data owner chưa xác nhận purpose cho một field free text cũ.
12. Lifecycle review trước chỉ nhìn DB schema, không kiểm tra bản sao.

### 32.2. Scope và mục tiêu review

Review theo **cohort shipment đã hoàn tất**, kết hợp:

- Tenant và khoảng thời điểm đã được chọn theo snapshot.
- Asset/field refs: contact, address, note, evidence file.
- Purpose: active_delivery, support_resolution, approved_reconciliation.
- Consumers: Courier, Support, Notification, Analytics, BI, đối tác.
- Copies: DB, cache, event/DLQ, OCR, object versions, CSV, logs, staging, backups.
- Permissions: read_status, read_masked, read_raw, export, download, share_external.
- Retention/hold theo **chính sách của từng loại bản và hồ sơ**.

### 32.3. Findings

| FindingRef | Phát hiện | Rủi ro |
| --- | --- | --- |
| F-01 | Courier cũ còn raw permission | Hết mục đích nhưng vẫn đọc |
| F-02 | Notification nhận phone trong event | Over-sharing |
| F-03 | Warehouse giữ raw address | Dữ liệu chi tiết hơn nhu cầu |
| F-04 | Error log chứa free text | Bản sao ngoài bảo vệ |
| F-05 | OCR index không có lifecycle | Dẫn xuất bị bỏ sót |
| F-06 | Partner export recipient hết nhiệm vụ | Sai recipient/time scope |
| F-07 | Staging chứa dữ liệu thật | Test copy không cần thiết |
| F-08 | Backup restore làm sống lại grant cũ | Sai quyền sau phục hồi |
| F-09 | Một số chứng từ có hold | Không được purge mù quáng |
| F-10 | Field note thiếu owner/purpose | Review cần quyết định thêm |

### 32.4. Quyết định theo từng asset/recipient

| Asset | Quyết định | Điều kiện hoàn tất |
| --- | --- | --- |
| Courier raw contact | RESTRICT_ACCESS | API/stream/token paths từ chối quyền hết nhiệm vụ |
| Notification event | MINIMIZE_OUTPUT | Chỉ status/ref trong schema và broker mới |
| Warehouse | MINIMIZE_OUTPUT | Aggregate theo vùng, raw access loại khỏi BI |
| Error log | MINIMIZE_COLLECTION | Không phát raw body/notes ở error path |
| OCR/index | REVIEW_RETENTION_AND_DISPOSE | Có lineage, scope, purge và evidence |
| Partner export | STOP_SHARING | Chặn lượt mới, đối soát bản đã nhận |
| Staging | REPLACE_WITH_SYNTHETIC | Không còn copy production ngoài ngoại lệ |
| Backup/restore | RECONCILE | Test restore không hồi sinh stale grants |
| Evidence có hold | PRESERVE_WITH_HOLD | Giữ đúng file version, ACL hẹp, review due |
| Free text note | ESCALATE/RESTRICT | Owner xác nhận purpose và field necessity |

**Không thể thay tất cả bằng action DELETE.** Một số giá trị cần giữ có hạn, một số phải sửa quyền, một số cần giảm độ chi tiết hoặc xử lý bản sao.

### 32.5. Kế hoạch thực thi

1. Chụp snapshot **metadata, policy/retention versions và lineage**, không xuất full raw dataset vào review tool.
2. Xác minh cohort shipment thực sự hoàn tất; loại những case còn workflow active.
3. Review actor/assignment graph, revoke chỉ grant liên quan và kiểm tra cache/token.
4. Sửa producer event để chỉ gửi approved fields; kiểm tra consumer có contract mới.
5. Đổi analytics thành dữ liệu aggregate theo purpose; revoke quyền raw warehouse không cần.
6. Sửa logger/APM để không nhận raw deliveryNote.
7. Kiểm kê OCR output, thumbnail, searchable text và object versions cho từng chứng từ.
8. Tính retention eligibility theo từng asset và hold thực tế, không purge theo một ngày chung.
9. Với file phải giữ, chuyển trạng thái **ARCHIVE_AND_RESTRICT** khi phù hợp.
10. Tắt job export tới recipient đã hết nhiệm vụ; đánh giá files đã tải và partner confirmations.
11. Dọn bản sao staging theo policy, dùng fixtures synthetic và test keys.
12. Thực hiện restore rehearsal với ledger revocation/deletion và nhãn mới nhất.
13. Chạy negative tests REST/GraphQL/BI/export/file/download bằng data giả.
14. Ghi action-target outcomes: VERIFIED, FAILED, PENDING hoặc EXCEPTION.
15. Đóng review khi target chính được xác minh, hoặc ghi rõ **PARTIAL** và kế hoạch xử lý dư.

### 32.6. Ví dụ nhật ký quyết định

~~~json
{
  "reviewRef": "LIFECYCLE-REVIEW-DEMO-042",
  "scopeRef": "COMPLETED-SHIPMENTS-DEMO",
  "policyVersion": "lifecycle-review-v4",
  "decisions": [
    {
      "type": "RESTRICT_ACCESS",
      "target": "courier-contact-api",
      "state": "VERIFIED"
    },
    {
      "type": "MINIMIZE_OUTPUT",
      "target": "notification-event",
      "state": "VERIFIED"
    },
    {
      "type": "STOP_SHARING",
      "target": "external-partner-copies",
      "state": "PENDING_EXTERNAL_CONFIRMATION"
    }
  ],
  "reviewState": "PARTIAL_EXECUTION",
  "nextActionRef": "FOLLOWUP-PARTNER-DEMO"
}
~~~

Dữ liệu JSON chỉ là hợp đồng học tập; không nhúng raw addresses/contacts.

### 32.7. Tiêu chí nghiệm thu

- Khi shipment kết thúc, quyền raw của Courier hết theo policy; quyền trên shipment khác vẫn hợp lệ.
- Event mới không còn phone/address nếu recipient không cần.
- Warehouse không còn phát raw address qua reports được duyệt.
- Error logs không tạo thêm raw customer notes.
- OCR, PDF, thumbnail và file export có lineage và disposition.
- Chứng từ có hold không bị xóa khi purge các file khác.
- Đối tác hết nhiệm vụ không được nhận thêm dữ liệu.
- Bản đã tải ở đối tác được xử lý riêng, không tự gắn VERIFIED toàn hệ thống.
- Staging không dùng production dataset mặc định.
- Restore không phục hồi grants hoặc dữ liệu đã bị disposition trái chính sách.
- Evidence được ghi theo từng target, reviewer không xem raw PII ngoài scope.
- Review kết thúc với trạng thái trung thực, không che PENDING.

### 32.8. Câu hỏi thực hành

1. Vì sao encryption chưa đủ để kết luận contact đã được tối thiểu hóa?
2. Khi purpose active_delivery kết thúc, quyền shipper và retention chứng từ khác nhau thế nào?
3. Khi nào nên chọn MINIMIZE_OUTPUT thay vì DISPOSE?
4. Một record archived có thể còn bị export sai như thế nào?
5. Làm sao đối soát OCR text khi PDF đã bị xóa khỏi active store?
6. Vì sao ACK của partner chưa đủ cho kết luận VERIFIED?
7. Khi release một hold, điều kiện xóa tiếp theo là gì?
8. Vì sao review theo dataset chưa đủ cho field có nhiều purpose?
9. Restore snapshot cũ có nguy cơ gì với stale grants và deleted data?
10. Tại sao một review COMPLETED thiếu action evidence có thể là kết luận sai?
11. Khi field chưa có owner hoặc label không chắc chắn, có nên mặc định cho dùng raw không?
12. Nếu hai trigger cùng xảy ra, cách chống thực thi duplicate action như thế nào?

## 33. Sai lầm thường gặp

**Sai lầm 1 — “Đến kỳ review là tick Approved.”**  
Không kiểm tra purpose, bản sao và kết quả PEP thì approval chỉ là hành chính.

**Sai lầm 2 — “Dữ liệu đã mã hóa nên có thể giữ vô hạn.”**  
Encryption không thay nhu cầu, retention hay quyền giải mã.

**Sai lầm 3 — “Đã hoàn thành task thì delete cả record.”**  
Có thể có chứng từ cần giữ theo policy hoặc hold; phải tách loại dữ liệu và mục đích.

**Sai lầm 4 — “Đã xóa khỏi DB thì xong.”**  
OCR, warehouse, log, export, event, backup và recipient copies có vòng đời riêng.

**Sai lầm 5 — “Archive nghĩa là không ai đọc được.”**  
Storage archive không tự revoke quyền BI/API hoặc key decrypt.

**Sai lầm 6 — “Tất cả dữ liệu trong một tenant dùng chung retention.”**  
Field, purpose, hợp đồng/nhu cầu và hold có thể khác nhau.

**Sai lầm 7 — “Một client khai purpose được rồi.”**  
Phải xác minh task/assignment/approval ở nguồn tin cậy.

**Sai lầm 8 — “Grant bị xóa là quyền đã biến mất ở mọi nơi.”**  
Token/cache/API key/DB roles và file URLs có thể còn.

**Sai lầm 9 — “Reviewer phải được xem raw để review.”**  
Metadata, counts và masked evidence thường đủ; raw vault chỉ khi cần.

**Sai lầm 10 — “Backup restore không liên quan review.”**  
Nó có thể làm dữ liệu đã xóa và quyền cũ xuất hiện trở lại.

**Sai lầm 11 — “Tắt logging một field thì log cũ tự mất.”**  
Cần xử lý các bản log tồn tại theo retention và thẩm quyền.

**Sai lầm 12 — “Một exception giữ chứng cứ mở quyền dùng cho mọi purpose.”**  
Giữ và truy cập là hai quyết định riêng.

**Sai lầm 13 — “Job chạy thành công là VERIFIED.”**  
Cần evidence theo từng target và giới hạn rõ.

**Sai lầm 14 — “Có nhiều review đã đóng nghĩa là program hiệu quả.”**  
Phải đo độ phủ, chất lượng quyết định, giảm bản sao thừa và quyền stale.

## 34. Checklist thực hành cho lifecycle review

- **Scope:** Asset/dataset/field/cohort, tenant/purpose/recipient và snapshot có định danh.
- **Owner:** Có data owner, business owner, technical owners và reviewer được ủy quyền.
- **Inventory:** Nguồn, collectors, consumers, copies/lineage và unknowns đã ghi.
- **Necessity:** Xác định field cần, optional, conditional, derived và không cần thu.
- **Classification:** Category, sensitivity, provenance, conflicts/missing labels được xử lý.
- **Accuracy:** Dữ liệu sai/ghép nhầm có correction và downstream propagation.
- **Purpose:** Mục đích còn hiệu lực và có task/approval khi cần.
- **Recipients:** Bên nhận nội/ngoại và onward sharing đúng scope.
- **Permissions:** Role/group/assignment/direct grant/service key/tokens và KMS grants.
- **Output:** Có masking/relay/status/aggregate thay raw khi đủ.
- **Storage:** DB, object store, snapshots, replicas, cache và archived copies.
- **Log/APM:** Không tiếp tục ghi raw payload thừa.
- **Events:** Schema/CDC/DLQ/replay không giữ dữ liệu ngoài nhu cầu.
- **Files/OCR:** Tài liệu gốc, derived text, thumbnails, metadata và export có lineage.
- **AI:** Prompt, retrieved chunks, embeddings, provider records có purpose/retention.
- **Nonprod:** CI/staging/test dùng synthetic hoặc ngoại lệ có duyệt.
- **Retention:** Có baseline, trigger, copy policy, eligibility và disposition.
- **Holds:** Phạm vi/authority/reviewDue/release condition được xác minh.
- **Deletion:** Phân biệt scheduled/executed/verified và partial failures.
- **Keys:** Revoke decrypt khác destroy key, không phá dữ liệu phải giữ.
- **Backup/restore:** Reconcile correction/revoke/deletion trước phục vụ.
- **Review cadence:** Có risk-based schedule và event triggers.
- **Decisions:** KEEP/MINIMIZE/RESTRICT/RECTIFY/ARCHIVE/DISPOSE/ESCALATE có lý do.
- **Approvals:** Separation of duties cho quyết định nguy cơ cao.
- **Action items:** Owner, target, precondition, deadline và evidence.
- **Tests:** Negative tests qua API, BI, export, download, stream, restore.
- **Audit:** Metadata tối thiểu; không biến review ledger thành raw data lake.
- **External:** ACK/APPLIED/VERIFIED phân biệt theo bằng chứng.
- **Closure:** Không đóng VERIFIED khi còn target PENDING chưa được xử lý rõ.
- **Next review:** Sự kiện hoặc lịch review tiếp được ghi theo scope/risk.

## 35. Tổng kết

**Review lifecycle** là cơ chế kiểm soát liên tục giúp đảm bảo dữ liệu **chỉ được thu, dùng, chia sẻ, lưu và truy cập khi còn mục đích, đúng độ chi tiết và đúng quyền**. Nó không đơn thuần rà soát ngày xóa hoặc cập nhật trạng thái bản ghi; phải nhìn cả **nguồn, field, bản dẫn xuất, quyền, recipient, log, analytics, backup và môi trường test**.

Chuỗi triển khai đáng tin cậy là **xác định scope/owner/snapshot → kiểm kê lineage và purpose → review classification/accuracy/access/sharing/retention → quyết định theo từng field/asset/recipient → phê duyệt có thẩm quyền → thực thi có version/idempotency → xác minh mỗi target → đối soát copies/restore → ghi kết quả trung thực và điều kiện review tiếp theo**.

Một review chỉ thực sự có giá trị khi **những quyền đã hết được thu hồi, dữ liệu không cần được giảm hoặc xử lý theo lifecycle, chứng từ phải giữ được bảo vệ đúng scope, bản sao thừa được theo dõi và kết luận “VERIFIED” có bằng chứng tương xứng**. Những phần chưa thể kiểm chứng phải được nêu rõ thay vì bị gộp vào một dấu hoàn thành.

