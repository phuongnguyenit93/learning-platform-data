# Records manager role: Vai trò quản trị hồ sơ trong phân loại và tối thiểu hóa dữ liệu

Một hệ thống đặt lịch đa tenant lưu thông tin khách hàng, xác nhận giao dịch, yêu cầu hỗ trợ, logs, exports, message events và backups. Nhóm kỹ thuật muốn xóa hồ sơ giao dịch sau một khoảng thời gian để giảm rủi ro; nhóm chăm sóc khách hàng muốn giữ lịch sử để tra cứu; bảo mật muốn giữ một tập audit tối thiểu; pháp chế thông báo một số hồ sơ liên quan đến tranh chấp phải được bảo toàn; BI muốn tái sử dụng dữ liệu cũ cho báo cáo; và vendor có các bản sao riêng. Ai xác định **thời điểm bắt đầu tính thời hạn**, **căn cứ giữ hồ sơ**, **hồ sơ nào cần bảo toàn**, **khi nào được hủy**, **bằng chứng phải lưu**, và **ai chịu trách nhiệm phối hợp các bản sao**?

Đó là một phần trọng yếu của **Records Manager** — người hoặc chức năng quản trị hồ sơ, thiết kế và duy trì **chính sách, lịch lưu giữ, cấu trúc hồ sơ, tiêu chí bảo quản/hủy, trách nhiệm, bằng chứng và khả năng truy xuất** theo các yêu cầu kinh doanh, pháp lý, hợp đồng và rủi ro đã được xác định bởi các bên có thẩm quyền. Records Manager không đồng nghĩa với quản trị viên database, và không mặc định có quyền đọc tất cả dữ liệu cá nhân.

Bài học thuộc chương **Governance** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**: thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ inventory và nhãn nhạy cảm đến mục đích, chia sẻ, masking, giới hạn thu thập, retention, xóa và bảo vệ logs, bản sao, dữ liệu test. **Records manager role** là đề bài trực tiếp: mô tả quyền hạn, ranh giới, RACI, quy trình ra quyết định, phối hợp thực thi, cách chứng minh và bài tập thực hành khi tổ chức có nhiều loại hồ sơ và nơi lưu trữ.

> **Lưu ý phạm vi:** Chức danh Records Manager và thẩm quyền cuối cùng khác nhau giữa tổ chức/ngành/quốc gia. Các vai trò, thời hạn, số ngưỡng, danh mục và API trong tài liệu là **mô hình minh họa**, không phải ý kiến pháp lý hoặc retention schedule áp dụng sẵn. Các yêu cầu luật định, hold, bảo quản hoặc tiêu hủy phải do bộ phận có thẩm quyền xác nhận; không tự xóa dữ liệu production để thử quy trình.

### Kết quả học tập

Sau bài này, người học có thể:

- Giải thích **record** là bằng chứng của hoạt động với nội dung, ngữ cảnh và cấu trúc; phân biệt record với DB row, operational copy, working draft, dữ liệu cá nhân và audit log.
- Thiết kế **Records Management Policy, File Plan, Records Classification Scheme, Retention and Disposition Schedule, Record Series Inventory** có version và owner.
- Phân định trách nhiệm của **Records Manager, Data Owner, Privacy/DPO, Legal, Security, DBA/Platform, Service Owner, Archivist, Auditor và Vendor Owner**.
- Xác định **business event T0, căn cứ bảo toàn, retention rule, legal hold, restriction of use, approved disposal và evidence requirements**.
- Điều phối **paper/digital records, DB, queues, search/RAG, logs/APM, export files, object versions, backups, vendors và test data** với giới hạn kỹ thuật riêng.
- Thiết kế **RACI, segregation of duties, dual approval, hold override prevention, records declaration, disposition review, transfer of custody và incident escalation**.
- Viết và đọc **YAML governance contract, JSON decision/evidence, SQL metadata tables, Java/Spring Boot policy integration, pseudocode, Mermaid**.
- Xây bộ **KPI, 100 tình huống kiểm thử, runbooks, case study đa tenant, bài tập và checklist** không gây leak qua hệ thống quản trị hồ sơ.

## 1. “Record” là gì và vì sao cần người quản trị?

Trong quản trị hồ sơ, **record** thường là thông tin được tạo, nhận và duy trì làm bằng chứng và tài sản thông tin của một hoạt động hoặc nghĩa vụ. Nó cần **nội dung + ngữ cảnh + cấu trúc** để có thể hiểu, tin cậy và sử dụng đúng mục đích. Một record có thể là tài liệu giấy, tệp điện tử, tập bản ghi hệ thống, thông điệp giao dịch, hợp đồng có chữ ký, ticket quyết định hoặc audit event.

### 1.1. Record khác một DB row

Một dòng bảng booking có thể là một thành phần của record giao dịch; evidence đầy đủ có thể gồm xác nhận đặt lịch, thời điểm, trạng thái, phê duyệt, điều kiện hợp đồng và bản sửa đổi. Ngược lại, một cache key tạm có thể chỉ là bản sao operational, không phải record of authority độc lập, nhưng vẫn là **dữ liệu phải quản lý lifecycle** nếu chứa thông tin nhạy cảm.

### 1.2. Record khác “mọi dữ liệu đều phải giữ”

Không phải mọi event trace, debug screenshot hoặc intermediate ETL Parquet đều phải giữ lâu như business record. Nguyên tắc **records management** không cho phép “giữ mọi thứ phòng khi cần”. Cần xác định nhóm hồ sơ nào có giá trị làm bằng chứng, mục đích bảo quản và schedule đã phê duyệt; dữ liệu không còn cần hoặc không có căn cứ lưu phải được hạn chế/xử lý theo chính sách.

### 1.3. Record có thể chứa PII, secrets hoặc dữ liệu bí mật kinh doanh

Một hồ sơ có retention dài không vì vậy được công khai. Classification, access policy và minimization tiếp tục áp dụng trong thời gian bảo toàn. Một record giữ để giải quyết tranh chấp có thể **RETENTION_ONLY** và bị cấm dùng lại cho marketing hoặc AI training.

### 1.4. Tính chất hồ sơ cần bảo vệ

| Tính chất | Câu hỏi | Ví dụ kiểm soát |
|---|---|---|
| Authenticity | Có thể xác minh nguồn gốc/authority? | Trusted actor/source metadata |
| Reliability | Có đáng tin để phản ánh sự kiện? | Business event controls |
| Integrity | Có bị thay đổi trái phép? | Versioning, approval, checksums |
| Usability | Có thể tìm, hiểu và truy xuất khi được phép? | File plan, metadata, format preservation |
| Confidentiality | Ai được xem và dùng? | Label, RBAC/ABAC, encryption |
| Retention integrity | Có giữ đúng hạn và hủy đúng điều kiện? | Trigger, schedule, holds, disposition evidence |

Records Manager phối hợp thiết kế các yêu cầu này, nhưng công cụ kỹ thuật và cơ quan quyền hạn thực thi có thể do nhiều nhóm khác quản lý.

## 2. Charter của Records Manager

Một **role charter** cần mô tả mục tiêu, scope, thẩm quyền, giới hạn, kết quả giao nộp, escalation và kiểm tra độc lập.

### 2.1. Mục tiêu

Đảm bảo hồ sơ:
1. Được **nhận diện và khai báo** đúng loại.
2. Có **metadata/owner/classification** đủ theo policy.
3. Được **duy trì nguyên vẹn, truy xuất có kiểm soát** trong thời hạn phù hợp.
4. Không bị giữ hoặc sử dụng ngoài mục đích/hạn nếu thiếu căn cứ.
5. Được **chuyển kho, bảo toàn khi hold, review và disposition** đúng thẩm quyền.
6. Có **bằng chứng kiểm tra/tiêu hủy/ngoại lệ** đủ để giải trình.
7. Không tạo bản sao nhạy cảm mới không cần thiết khi quản trị.

### 2.2. Trách nhiệm thường thuộc Records Manager

- Duy trì **records taxonomy / record series / file plan**.
- Điều phối **records inventory**, hệ thống nguồn và custodian.
- Chủ trì quy trình xây và rà soát **retention schedule** với business, pháp lý, privacy và security.
- Định nghĩa **triggers, hold handling, disposition review, evidence requirements**, không tự đặt luật.
- Hướng dẫn **record declaration, metadata, versioning, preservation, retrieval và approved access**.
- Quản lý hoặc điều phối **disposition review queues, exceptions, legal hold integration, transfer/custody**.
- Đào tạo nhân viên/custodians, kiểm tra độ đầy đủ, phát hiện shadow archives.
- Phối hợp kiểm toán và lập báo cáo **compliance theo scope/evidence**, không tô xanh những bản sao chưa xác minh.

### 2.3. Những điều role này không tự có

- Không mặc định có quyền **superuser SELECT toàn DB hoặc truy raw PII**.
- Không tự phê duyệt thay bộ phận pháp lý các legal holds, legal basis hoặc disclosure obligations.
- Không đơn phương đưa retention duration giống nhau cho mọi loại tài sản.
- Không thay Data Owner quyết định purpose, scope hoặc business access.
- Không thay Security Team thiết kế IAM, encryption, incident technical containment.
- Không trực tiếp chạy destructive SQL/S3 purge ngoài change control được duyệt.
- Không được bỏ qua preservation hold chỉ vì dashboard báo quá hạn.

### 2.4. Vai trò phải có quyền chặn quy trình không đủ điều kiện

Nếu một job yêu cầu hủy record nhưng thiếu **approved schedule, current hold decision, source version, custodian/owner và verification plan**, Records Manager có trách nhiệm kích hoạt quy trình **REVIEW/BLOCK** theo authority. Quyền chặn destructive action có thể nằm tại policy gate hoặc change approver khác tùy thiết kế tổ chức, không nên dựa vào email khẩn cấp hay thiện chí.

## 3. Phân biệt Records Manager với các vai trò dễ nhầm

| Vai trò | Trọng tâm | Quyền và giới hạn |
|---|---|---|
| Records Manager | Records lifecycle, retention/disposition process, evidence | Governance, coordination, approval theo charter |
| Business/Data Owner | Giá trị/mục đích dữ liệu, business use, access scope | Owner of purpose và business classifications |
| Data Steward | Data metadata, quality, lineage/custodians | Hỗ trợ inventory và data classification |
| Privacy Officer/DPO | Privacy obligations, data subject rights, processing purpose | Kiểm soát privacy; không tự thay mọi records policies |
| Legal/Legal Hold Authority | Nghĩa vụ lưu giữ, tranh chấp, hold/release | Quyết định preservation/litigation holds theo thẩm quyền |
| Security | Confidentiality, threat response, IAM/DLP | Thiết kế controls, xử lý incidents |
| DBA | DB schema, retention jobs, backup/restore | Thực thi kỹ thuật theo approved workflow |
| Platform/Cloud Owner | Queues, object versions, archive, IAM, recovery | Vận hành copy lifecycle/restore |
| Application Owner | DTO, source events, record declaration hooks | Tích hợp business policy |
| Archivist | Long-term preservation/discovery/cultural/historical value | Có thể quản chuyển lưu trữ vĩnh viễn |
| Internal Auditor | Kiểm tra thiết kế/hiệu quả và evidence | Độc lập, không tự duyệt việc mình kiểm |
| Vendor Owner/Procurement | Bên xử lý/subprocessor/contractual controls | Gắn retention/return-delete clauses và attestations |
| Data Subject Support | Tiếp nhận yêu cầu cá nhân | Route đến privacy/legal/records workflow |

### 3.1. Các vai trò có thể cùng một người ở tổ chức nhỏ

Tuy nhiên phải có **segregation of duties**: người yêu cầu purge, người phê duyệt hold check, người thực thi và người xác minh không nên đều không có kiểm soát độc lập. Nếu thiếu nhân lực, bù bằng dual approval, time-bound privileges và immutable audit.

### 3.2. Data Owner khác Custodian

Data Owner quyết định mục đích, mức độ nhạy cảm và approved business use; Custodian quản vị trí/cơ chế kỹ thuật. Records Manager xác định governance lifecycle/retention và tập hợp bằng chứng, không ép custodian tự định luật.

### 3.3. Legal hold không phải trường boolean do Records Manager thích bật/tắt

Hold phải do authority được công nhận, có matterRef, scope, effective dates, approver và release workflow. Records Manager có thể vận hành register và dispatch thông báo, nhưng **legal authority** quyết định nghĩa vụ bảo toàn.

## 4. Mô hình Records Governance: policy, controls, evidence

~~~mermaid
flowchart TD
    A["Business purpose and legal/contract authority"] --> B["Records policy and schedule"]
    C["Data inventory, classification, lineage"] --> B
    D["Records Manager + Data/Legal/Privacy/Security"] --> B
    B --> E["Record declaration and capture"]
    E --> F["Controlled active use and protection"]
    F --> G["Purpose transition / retention-only"]
    G --> H["Hold and disposal eligibility evaluation"]
    H --> I{"Valid hold/other obligation?"}
    I -- "Yes" --> J["Preserve with use restrictions"]
    J --> H
    I -- "No" --> K["Approved disposition plan"]
    K --> L["Custodian executes per sink"]
    L --> M["Scoped verification and evidence"]
    M --> N{"All known sinks resolved?"}
    N -- "Yes for scope" --> O["Closed for verified scope"]
    N -- "No" --> P["Partial/unknown + owner and escalation"]
    Q["Independent audit / policy change control"] --> B
    Q --> M
~~~

### 4.1. Policy không bằng execution

Một YAML rule nói giữ hồ sơ 36 tháng không khiến Kafka DLQ tự expunge hoặc paper archive tự hủy. Các hệ cần trigger, owner, permission, job, verification method và escalation. Records Manager đảm bảo **truyền policy và thiết kế kiểm soát**, đội kỹ thuật thực thi.

### 4.2. Bằng chứng không cần full record payload

Audit có thể lưu safe recordRef, seriesRef, decision version, hold verdict, disposition, sink, timestamp, approver và verification method. Copy raw customer record vào audit log để chứng minh đã xóa chính là nhân thêm một bản sao khó quản lý.

### 4.3. Chính sách có nhiều tầng

- Enterprise Records Management Policy: nguyên tắc chung.
- Record Series Taxonomy/File Plan: loại hồ sơ và business context.
- Retention and Disposition Schedule: trigger/duration/authority/disposition.
- Classification and Handling Standard: mức bảo mật và treatment.
- Legal Hold/Preservation Procedure: điều kiện và lệnh bảo toàn.
- Operational Runbooks: DB, object storage, broker, physical media, vendor.
- Evidence and Audit Standard: chứng cứ, retention của evidence.
- Exception/Change Control: phê duyệt ngoài thông lệ, expiry và review.

## 5. Records Management Policy và governance artifacts

### 5.1. Một chính sách tốt trả lời các câu hỏi

- **What:** Nhóm record/field/record series là gì?
- **Why:** Căn cứ business, pháp lý, hợp đồng, accountability?
- **Who:** Data owner, records owner, custodian, approver, verifier?
- **Where:** System of record, copies, backups, regions, vendors?
- **When:** T0, retention span/cutoff, review cadence, hold transitions?
- **How:** Capture, label, protect, preserve, transfer, restrict, dispose?
- **Proof:** Evidence method, audit path, scope limitations?
- **Exceptions:** Legal hold, dispute, archive, retention-only, unknown?

### 5.2. File Plan / record series

Một **record series** là nhóm hồ sơ cùng chức năng/quy trình và cách quản lý. Ví dụ minh họa:
- BOOKING_CONFIRMATION_RECORD.
- SUPPORT_CASE_RECORD.
- BILLING_TRANSACTION_RECORD.
- SECURITY_ACCESS_AUDIT_RECORD.
- VENDOR_PROCESSING_AGREEMENT.
- QA_SYNTHETIC_TEST_EVIDENCE.

Một series không đồng nghĩa một bảng DB; thông tin có thể nằm ở PDF/object store/row/event và bản sao.

### 5.3. Retention schedule là artifact có thẩm quyền

Nên có **scheduleRef, version, record series, purpose/basis, T0, period/calendar semantics, event logic, disposition action, holds/precedence, locations, owners, approvals và review date**. Thời hạn không được đoán từ một blog hay default cloud TTL.

### 5.4. Không lưu “đến vô thời hạn” vì thiếu T0

Nếu không biết trigger hoặc legal basis, ghi **REVIEW_REQUIRED**, tạm hạn destructive action và unauthorized use theo policy, gán owner/deadline để làm rõ. Không biến UNKNOWN thành forever hoặc immediate deletion một cách tùy tiện.

### 5.5. Kế thừa tài liệu nhưng không kế thừa thẩm quyền mù quáng

Business process có thể thay đổi; copy từ một record series cũ sang sản phẩm/tenant mới chưa chắc có cùng retention, recipients hoặc legal obligations. Khi thay purpose, schema, jurisdiction hoặc vendor, Records Manager kích hoạt review.

## 6. Records inventory: biết tài sản nào là record

### 6.1. Nguồn inventory cần nhìn

- Business system of record và transactional DB.
- Document management/EDRMS, email/chat/tickets.
- Kafka/RabbitMQ/SQS events, outbox, retry, DLQ.
- Object storage, exports, PDFs, CSV/XLSX/ZIP, file shares.
- Read replicas, CDC, warehouse/BI, search/RAG/vector.
- Local/container logs, SIEM/APM, alert/tickets.
- Backup snapshots, archive/WORM media, physical paper.
- SaaS vendors/subprocessors, cross-region mirrors.
- Development, staging, QA/CI artifacts và test backups.

### 6.2. Phân loại inventory theo bản chính và copies

| Loại | Ý nghĩa | Cách nhìn của Records Manager |
|---|---|---|
| System of record | Nơi quản current authoritative state | Business owner, trusted triggers |
| Official record | Bằng chứng được khai báo/duy trì | Series, authenticity/integrity |
| Derived data | BI/view/aggregate/search/RAG | Linkage/purpose/retention review |
| Operational copy | Cache/retry/temporary export | Limited lifecycle, no uncontrolled reuse |
| Preservation copy | Backup/WORM archive | Recovery/hold/expiry and restore guards |
| External copy | Vendor/partner/device download | Data sharing contracts and limitations |
| Audit/evidence | Log/hold/disposition ledger | Minimal independent retention basis |

### 6.3. Không đếm clone như record mới theo nghĩa vụ

Một booking confirmation có 5 replicas có thể vẫn là một business record với 5 tồn tại vật lý/logic. **Record series count** và **copy inventory count** khác nhau. Không xóa copy khỏi data map chỉ vì nó không phải authoritative original.

### 6.4. Unknown copy là governance gap

Khi không biết vendor giữ logs lâu bao nhiêu, không tự gán “deleted” sau khi local source cleanup. Ghi **UNKNOWN/PARTIAL**, contract follow-up, owner và hạn đánh giá. Nếu không thể giám sát trực tiếp external recipient, governance evidence vẫn phải giới hạn claim.

## 7. Record declaration: lúc nào dữ liệu trở thành hồ sơ chính thức?

**Record declaration/capture** là hành động nhận diện/cố định một tập thông tin với metadata đáng tin theo policy, nhằm phục vụ bằng chứng và lifecycle. Không phải mọi app row có boolean isRecord=true là hồ sơ đã được quản trị đầy đủ.

### 7.1. Metadata capture

| Field | Mục đích |
|---|---|
| recordRef | Reference ổn định trong scope, không raw PII |
| seriesRef/version | Chính sách nào áp dụng |
| sourceSystemRef | Nguồn/custodian |
| trustedEventRef | Event khai báo/hoàn tất nghiệp vụ |
| sourceVersion | Revision/content version tại capture |
| declaredAt | Thời điểm được khai báo |
| businessEventAt | T0 candidate theo rule |
| classificationRef | Sensitivity/handling |
| owner/custodianRef | Trách nhiệm |
| purposeRef | Mục đích xử lý |
| approvedRecipients | Phạm vi phân phối |
| integrityEvidenceRef | Hash/signature/version metadata theo policy |
| retentionScheduleRef | Căn cứ và expiry computation |
| holdRefs | Scoped preservation decisions |
| lifecycleState | ACTIVE, RETENTION_ONLY, etc. |

### 7.2. Một record có thể có các phiên bản hợp lệ

Correction không có nghĩa viết đè history vô kiểm soát; tùy loại record, cần preserved original/append-only audit hoặc current snapshot. Records Manager định nghĩa **tính toàn vẹn và lịch sử cần giữ**, kỹ thuật implement version control và access separation.

### 7.3. T0 không nhất thiết là declaredAt

Hợp đồng có thể tính retention từ **contract termination**, case từ **case closed**, audit từ **event time** theo schedule. Nếu dùng createdAt vì tiện SQL, có thể xóa trước hạn hoặc giữ quá lâu. Records Manager xác nhận business trigger với Data Owner/Legal.

### 7.4. Discovery và capture có gap

Một email xác nhận khách hàng, PDF invoice hoặc paper signature có thể là record nhưng app chỉ lưu DB summary; phải map authoritative evidence và custody. Không tự coi UI screenshot là original record.

## 8. Classification và minimization khi quản trị hồ sơ

### 8.1. Classification bảo vệ, không tự quyết định retention

Một hồ sơ SECRET không mặc định giữ lâu hơn PUBLIC; thời hạn phụ thuộc purpose/basis/hold. Mức phân loại quyết định **access, handling, encryption, sharing, redaction** và rủi ro của các copies.

### 8.2. Records Manager phối hợp data classification

Records Manager cần biết record series chứa categories nào: direct identifiers, linkable IDs, financial details, confidential case notes, credentials, inferred attributes. Data Owner/Security/Privacy xác nhận label và rules. Có thể yêu cầu field-level classification cho masking và retention selective.

### 8.3. Tối thiểu ngay lúc tạo hồ sơ

Không ghi mọi HTTP headers, full CustomerDTO và debug traces vào official record nếu chỉ cần booking confirmation, timestamp và approved fields. Retention dài cho một official record không phải lý do nhân thêm raw PII vào archives.

### 8.4. Redaction khác visual masking

Nếu phát hành bản sao hợp đồng/bằng chứng cho nhóm ít quyền, phải dùng **approved redaction** loại bỏ nội dung bị cấm khỏi file thực (bao gồm PDF text layer, attachments, metadata), không chỉ phủ hình chữ nhật đen. Original còn được preserve theo quyền riêng khi policy yêu cầu.

### 8.5. Bản ghi audit phải tối thiểu

Evidence có thể cần actor type, action, eventRef, policyVersion và disposition, không cần email khách hàng/notes. Stable references vẫn có thể linkable nên phải có access control và retention riêng.

## 9. Retention schedule: xác định thời hạn có căn cứ

Một retention schedule tốt không chỉ có cột **days**.

### 9.1. Nội dung chuẩn của một rule

| Field | Câu hỏi |
|---|---|
| recordSeries | Nhóm hồ sơ nào? |
| purpose/basis | Vì sao được lưu? |
| retentionTrigger | T0 bắt đầu khi nào? |
| periodRule | Fixed duration hay calendar period? |
| timezone/calendar | Hết ngày/tháng theo timezone nào? |
| expiryCondition | So sánh inclusive/exclusive và grace được duyệt? |
| disposition | Destroy, transfer, archive, reclassify, restrict? |
| holdPrecedence | Hold/other obligations xử lý ra sao? |
| systemCopies | Nơi nào có active và derived copies? |
| evidenceMethod | Bằng chứng gì chứng minh xử lý đúng? |
| owner/approver | Ai chịu trách nhiệm quyết định và thực thi? |
| scheduleVersion | Bản policy nào có hiệu lực? |

### 9.2. Ví dụ thời hạn chỉ để diễn giải

Một synthetic support case được đóng vào T0, schedule trong bài tập yêu cầu giữ **12 tháng lịch** tính từ ngày đóng theo một timezone đã xác định. Đây không phải “12 × 30 ngày” hoặc “365 ngày” tự động; phải kiểm cutoff tháng, ngày nhuận và DST nếu timezone áp dụng. Policy thật cần thẩm quyền xác nhận.

### 9.3. Retention trigger phải tin cậy

Client submitted timestamps, auto-updatedAt hoặc Kafka ingestionAt không tự là T0 đúng; business source phải xác định trusted close/termination/approval event. Records Manager phối hợp hệ thống cung cấp eventRef/sourceVersion.

### 9.4. Nhiều nghĩa vụ có thể chồng lên một record

Một record có booking confirmation và billing details có thể thuộc nhiều obligations. Không tự lấy “shortest” để xóa trước nghĩa vụ, cũng không giữ mọi field quá lâu chỉ vì một trường cần audit. Thiết kế **field/purpose-specific retention** hoặc split record khi khả thi, cần Legal/Privacy review.

### 9.5. Retention được tính lại khi lifecycle đổi

Case reopened, contract renewed, record corrected, consent revoked, legal hold applied/released có thể làm thay đổi use/retention. Không reset T0 sau mọi update nếu không có rule; policy transitions cần version and audit.

## 10. Đồng hồ retention: Records Manager xác nhận rule, không viết hàm ngày tùy ý

Một rule “giữ 6 tháng từ ngày đóng hồ sơ” đòi trả lời **đóng theo sự kiện nào, tính tháng lịch hay số giờ cố định, timezone, cutoff và điều kiện hold**.

### 10.1. Hai loại time semantics

- **Fixed duration:** 90 × 24 giờ từ trusted instant, nếu được duyệt như vậy.
- **Calendar-based period:** 3 tháng kể từ ngày nghiệp vụ theo ZoneId có thể có số ngày khác nhau; 31/01 và ngày nhuận cần quy tắc rõ.

Các ngày/giờ minh họa không phải thời hạn bắt buộc. Records Manager cùng Legal/Data Owner xác nhận semantics; kỹ thuật cài Java Clock/Instant/Period phù hợp.

### 10.2. T0 phải có nguồn

~~~text
recordSeries      = SUPPORT_CASE_RECORD
trigger           = VERIFIED_CASE_CLOSED
sourceEventRef    = synthetic-case-close-037
trustedTriggerAt  = 2026-11-30T09:00:00Z
scheduleRef       = SUPPORT_CASE_POLICY_EXAMPLE_V1
timeRule          = CALENDAR_PERIOD_WITH_REVIEWED_ZONE
holdState         = NONE / ACTIVE / UNKNOWN
sourceVersion     = 19
~~~

Mỗi field có authority: một user-provided closeAt không được tự chấp nhận để hủy nếu không được server xác minh.

### 10.3. Các phép kiểm bắt buộc

- Trước thời hạn: không xóa sớm.
- Đúng cutoff: trạng thái theo inclusive/exclusive rule đã review.
- Sau cutoff: use restriction/eligible disposal theo chính sách.
- Hold active: bảo toàn nhưng không mở mọi mục đích sử dụng.
- Hold UNKNOWN: chặn destructive automation và review.
- Reopen/correction: xác minh rule có reset hay không.
- Restore/replay: không tái phục vụ dữ liệu đã bị restrict/deleted.

### 10.4. Expiry khác disposal completion

Một record đến hạn 00:00, janitor chạy 02:00. Nếu policy yêu cầu ngừng sử dụng từ 00:00 thì không được tiếp tục gửi marketing trong khoảng đó. Records Manager đo **business use restriction** và **approved disposal execution window** riêng, không coi queue pending = đã xóa.

### 10.5. Chênh lệch DB và ứng dụng

PostgreSQL TIMESTAMPTZ, Java Instant, browser local date và vendor retention schedule có precision/timezone khác nhau. Test cần fixed Clock/controlled scenarios; một cron schedule ở timezone hệ điều hành không đủ thành bằng chứng đúng.

## 11. Legal hold, preservation order và ngoại lệ

**Legal hold/preservation requirement** là nghĩa vụ bảo toàn trong một phạm vi/tình huống được công nhận. Records Manager phải làm việc với Legal/Privacy và các custodians, nhưng không tự ý chấm dứt hold.

### 11.1. Vòng đời hold

~~~mermaid
sequenceDiagram
    participant L as Legal authority
    participant R as Records Manager
    participant O as Data Owner
    participant P as Platform Custodian
    participant J as Retention Janitor
    participant A as Audit Evidence

    L->>R: Issue scoped preservation decision
    R->>O: Confirm record series and custodians
    R->>P: Route hold notice and protected-sink scope
    P->>J: Install current hold guard/version
    J->>J: Exclude scoped records from destructive disposal
    P->>A: Report safe hold enforcement evidence
    L->>R: Review/lift hold when authorized
    R->>P: Release decision + effective time/version
    P->>J: Re-evaluate all remaining obligations
    J->>A: Scoped disposition or continued preservation
~~~

### 11.2. Hold metadata tối thiểu

HoldRef, matterRef, authorityRef, effectiveAt, releaseAt (nếu có), scope predicate, custodians, record series, approved recipients, confidentiality, status, sourceVersion và evidenceRef. Free-form notes không được chứa raw customer payload không cần.

### 11.3. Không biến hold thành vô hạn

Một legal hold chỉ áp scope nhất định, có review ownership/cadence. Records ngoài scope tiếp tục lịch retention theo policy. Khi hold được lift, re-evaluate còn nghĩa vụ nào khác; không auto purge mọi vật liệu ngay khi release.

### 11.4. Ranh giới “preserve” và “process”

Nếu record được bảo toàn vì tranh chấp, có thể hạn access và cấm dùng marketing/training. Kỹ thuật nên có purpose/actor gate riêng; status HELD không có nghĩa mọi team được đọc.

### 11.5. Race condition nguy hiểm

Janitor SELECT record expired lúc T, Legal áp hold lúc T+ε, janitor DELETE ở T+2ε. Nếu chỉ check trước SELECT và không revalidate tại mutation, dữ liệu có thể bị hủy trái nghĩa vụ. Records Manager yêu cầu technical design có **current hold/version guard** và audit; DBA implement transaction và retry phù hợp.

### 11.6. Không ghi FALSE khi registry hold mất kết nối

Nếu legal hold authority không phản hồi, trạng thái là UNKNOWN, xử lý theo fail-safe policy đã được phê duyệt. Không thay bằng “không có hold” vì service unavailable; đồng thời phải có owner giải quyết chứ không để backlog vĩnh viễn.

## 12. Disposition: hủy, chuyển giao, bảo quản lâu dài hay hạn chế sử dụng

**Disposition** không chỉ là DELETE. Nó có thể là **destruction, archival transfer, long-term preservation, restriction, return to provider, controlled conversion** hoặc event khác theo schedule.

### 12.1. Ma trận quyết định disposition

| Điều kiện | Quyết định khả thi | Cần evidence gì? |
|---|---|---|
| Chưa đến hạn | KEEP/ACTIVE hoặc RESTRICTED theo purpose | T0, policy, sourceVersion |
| Đến hạn, không hold/obligation | ELIGIBLE_FOR_REVIEW/DISPOSAL | Current authority and scope |
| Đến hạn, active hold | PRESERVE, restrict use | HoldRef/version |
| Hold vừa lift | RE-EVALUATE | Release and other obligations |
| Archive có giá trị lâu dài | APPROVED_TRANSFER | Chain of custody/receipts |
| External recipient | DELETE_OR_RETURN_REQUEST | Contract/copy scope |
| Immutable backup | RETENTION_PENDING_WITH_RESTORE_GUARD | Backup schedule and limitations |
| Unknown current policy | BLOCK_DESTRUCTIVE_REVIEW | Owner/escalation |
| Destruction execution done at one sink | VERIFIED_FOR_SCOPE | Method/verifier/time |

### 12.2. Records Manager có thể điều phối nhiều bước

1. Đề xuất batch theo approved schedule.
2. Đối chiếu business source/current state và holds.
3. Gửi **review notice** cho Data Owner/Legal/Privacy khi cần.
4. Ghi decisionRef và approvers đúng quyền.
5. Yêu cầu custodian chạy approved technical workflow theo scope.
6. Thu event/receipt/evidence từng sink.
7. Đánh dấu VERIFIED_FOR_SCOPE/PARTIAL/UNKNOWN, không overwrite uncertainty.
8. Chạy post-disposition review và lập backlog cho historical copies.
9. Kiểm records audit của quá trình theo retention riêng.

### 12.3. Disposition authorization phải độc lập

Không để developer có quyền tự tạo rule, approve và hủy production bằng một service account không bị kiểm tra. Có thể dùng **four-eyes approval** hoặc policy-as-code release gate, kết hợp least privilege.

### 12.4. Bằng chứng tiêu hủy không cần nội dung đã tiêu hủy

Certificate of destruction cho giấy/thiết bị có thể ghi lotRef, method, provider, chain-of-custody, date, witness/approver và scope. Không đính raw PII hoặc bản scan tài liệu nhạy cảm vào ticket để “chứng minh trước khi hủy”.

### 12.5. Disposal fail vẫn phải báo

Nếu vendor không phản hồi, archive locked hoặc DB version conflict, trạng thái PENDING/FAILED/UNKNOWN; không auto close toàn case vì primary source DELETE thành công.

## 13. RACI: phân công thực tế qua vòng đời hồ sơ

R = Responsible (thực hiện), A = Accountable (chịu trách nhiệm cuối theo charter), C = Consulted, I = Informed. Bảng dưới chỉ là ví dụ; **mỗi quyết định nên có một A rõ**, tổ chức có thể thay quyền theo luật/structure.

| Hoạt động | RM | Data Owner | Legal/Privacy | Security | Platform/Custodian | Audit |
|---|---|---|---|---|---|---|
| Record series/file plan | A/R | C | C | C | C | I |
| Business purpose identification | C | A/R | C | C | I | I |
| Classification rule approval | C | A/R | C | R/C | I | I |
| Retention schedule drafting | R | C | A/C | C | C | I |
| Retention schedule final approval | R/C | C | A | C | I | I |
| Legal hold issue/release | R/C | C | A/R | I | I | I |
| Hold implementation in systems | C | C | A/C | C | R | I |
| Candidate disposal review | R | A/C | C | C | C | I |
| Technical purge/archive transfer | C | I | C | C | A/R | I |
| Per-sink verification | R/C | C | C | C | R | A/C |
| Independent audit | I | I | C | C | C | A/R |
| Vendor deletion attestation | R/C | C | C | C | A/R (vendor owner) | I |
| Policy exception/time-bound | R | C | A/C | C | C | I |

### 13.1. RACI không phải giấy ủy quyền tuyệt đối

Bảng mẫu không thay legal delegation, DPO independence hay local sign-off requirements. Trong thực tế, Legal có thể chỉ được Consulted ở policy retention non-legal; Records Governance Committee có thể là A. Luôn kiểm org charter.

### 13.2. RACI có thể có nhiều người R, nhưng cần decision owner

Nếu Data Owner, Records Manager và Platform đều “phụ trách” mà không biết ai ra quyết định cuối, khi release hold/destroy sẽ xảy ra deadlock hoặc tự ý làm. Thể hiện approverRef trong workflow và test no-owner failure.

### 13.3. Kiểm soát SoD ở mức hệ thống

- Requester không tự approve request của mình khi policy yêu cầu dual control.
- Technical executor không tự sửa hold ledger.
- Independent verifier không chỉ đọc log do chính executor có thể sửa.
- Sensitive evidence access được time-bound/case-scoped.
- Emergency break-glass có reason, approval path, audit và review.

## 14. Quy trình phê duyệt schedule và policy exceptions

### 14.1. Schedule versioning

Một rule được phê duyệt nên có **effectiveFrom, scope, supersedes, approver, time semantics, migration impact và sunset review**. Không chỉ sửa cột duration trực tiếp trong production database rồi để batch janitor áp ngay với historical records.

### 14.2. Quy trình change request

~~~mermaid
flowchart LR
    A["Change request"] --> B["Data series/purpose impact"]
    B --> C["Legal/privacy/records review"]
    C --> D["Security and technical feasibility"]
    D --> E["Approved schedule version"]
    E --> F["Implementation mapping + tests"]
    F --> G["Controlled rollout"]
    G --> H["Evidence + monitoring"]
    H --> I["Periodical recertification"]
~~~

### 14.3. Ngoại lệ phải có hết hạn

Ví dụ một support team cần giữ một subset lâu hơn do exception được duyệt; record exception phải có **exact series/scope, basis, owner, authority, effectiveAt, expiry/review deadline, handling restrictions và technical mapping**. Không có exception “mãi mãi” chỉ để né cleanup.

### 14.4. Policy migration ngược thời gian

Nếu schedule đổi từ 2 năm sang 1 năm, không tự xóa tức thì toàn historical copies mà không legal/hold/contract review. Records Manager tổ chức impact assessment, safe staging, re-evaluation, approvals và audit; không áp migration mù quáng.

### 14.5. Lưu bản lịch sử

Audit cần biết một record tại T thuộc schedule version nào, vì sao disposition được cho phép lúc đó. Đừng ghi đè old policy và làm mất khả năng giải thích decisions.

## 15. Phối hợp Data Subject Rights, privacy và hồ sơ cần bảo toàn

Một cá nhân có thể yêu cầu truy cập, sửa hoặc xóa dữ liệu. Records Manager tham gia đánh giá **vị trí hồ sơ, retention/hold/record categories và disposition**, nhưng Privacy/Legal quyết định căn cứ và nghĩa vụ cụ thể.

### 15.1. Không đồng nhất “quyền xóa” với xóa mọi dữ liệu tức thì

Một yêu cầu xóa có thể có exemptions/obligations tùy luật và loại hồ sơ. Phải xác định policy hợp lệ, còn xử lý purpose nào và dữ liệu nào cần hạn dùng, cần xóa hoặc cần bảo toàn theo thẩm quyền. Không dùng câu “records policy bắt giữ” để giữ mọi marketing copy một cách không phân biệt.

### 15.2. Phân loại theo mục đích và bản sao

| Data copy | Câu hỏi Records Manager cần phối hợp |
|---|---|
| Official transaction record | Có preservation obligation riêng? |
| Marketing profile | Purpose/consent còn hiệu lực? |
| Security audit | Evidence tối thiểu cần giữ bao lâu theo policy? |
| Support case notes | Case lifecycle, sensitive fields, restricted access? |
| BI/warehouse | Raw PII có cần tồn hay aggregate đủ? |
| Search/RAG | Deletion/correction propagation tới chunks? |
| DLQ/retry | Có stale side effects từ old data? |
| Backup/immutable archive | Recovery policy và restore restrictions? |
| Vendor copies | Data return/delete and subprocessor status? |

### 15.3. Record preservation không cho phép dùng marketing

Nếu business record còn được giữ theo một căn cứ riêng, các purpose không còn hợp lệ phải bị chặn. Test RBAC/ABAC, source version, export/recipient boundaries độc lập với physical erase.

### 15.4. Cần kết quả diễn giải có scope

Một trả lời privacy request không nên tuyên bố all copies erased khi vendor backup hoặc client downloads chưa được xác minh. Có thể báo actions completed, preserved categories/basis (khi appropriate), outstanding sinks và review path theo policy/luật áp dụng.

## 16. Quản trị hồ sơ điện tử: EDRMS/DMS và hệ thống nghiệp vụ

Một **Electronic Document and Records Management System (EDRMS)** hoặc DMS có thể cung cấp declaration, version control, file plan, metadata, search, holds, archive và disposal workflow. Nhưng app database, queue và SaaS vẫn có data lifecycle riêng.

### 16.1. Thiết kế record container

- SeriesRef, logicalRecordRef, sourceSystemRef.
- Version, declaredAt, trusted business event.
- Classification/purpose/owner/custodian.
- Document manifest: approved file refs and attachment types.
- Integrity metadata: checksum algorithm and signature/verifier.
- Retention scheduleRef/expiry rule.
- Legal hold register refs.
- Access policy and approved recipients.
- Disposal status/evidence and archive transfer receipts.

### 16.2. Checksum không phải chữ ký/phép xác minh nội dung mọi nơi

Hash giúp phát hiện bytes thay đổi khi có baseline đáng tin; không chứng minh tác giả, thời điểm phát sinh hợp lệ hoặc không có hidden PDF metadata. Digital signatures/secure timestamps chỉ cung cấp assurance theo trust model cụ thể.

### 16.3. Định dạng bảo quản lâu dài

Nếu cần đọc record sau nhiều năm, phải xét format migration, encoding, metadata, signatures, software compatibility, encryption keys, storage durability và quyền truy cập. Records Manager phối hợp Archivist/IT Preservation Specialist, không tự hứa mọi PDF hiện tại đọc được vĩnh viễn.

### 16.4. Chuyển giao/custody

Khi chuyển hồ sơ giấy sang kho lưu trữ hoặc records điện tử sang archive, cần batch manifest, checksum/chain-of-custody (khi appropriate), recipient authority và receipts. Không copy full personal content vào transfer spreadsheet.

### 16.5. “Archive” không có nghĩa “xóa”

Chuyển sang cold storage, archive tier hoặc paper vault là giữ dưới điều kiện khác; vẫn cần classification, access, retention và eventual disposition, trừ khi có căn cứ bảo quản lâu dài.

## 17. Hồ sơ giấy và vật mang tin: chain of custody

Records Manager không chỉ quản DB tables. Paper invoices/contracts, removable media, signed forms và printed reports có rủi ro mất, sao chép và sai thời điểm hủy.

### 17.1. Từ tiếp nhận đến archive

- Nhận, xác nhận nguồn và series.
- Gán ref/containerID/classification, không để lộ subject identity trên nhãn kệ.
- Lưu kho có restricted access và kiểm soát điều kiện bảo quản phù hợp.
- Ghi check-out/check-in với actor, purpose và thời gian.
- Scan/digitize theo approved process; bản scan là copy/record tùy quy định.
- Review holds và schedule trước khi chuyển/hủy.
- Dùng provider destruction được phê duyệt với custody evidence.
- Verify manifest/reconciliation, ghi exceptions and missing boxes.

### 17.2. Scanning tạo một bản sao mới

Scan tài liệu giấy sang PDF/OCR có thể chứa hidden text/metadata và được lưu trên scanner spool/network share/cloud email. Đưa những copies vào inventory; không cho rằng hồ sơ giấy đã hết khi bản điện tử được tạo.

### 17.3. Shredding certificate không chứng minh tất cả

Một certificate chỉ xác nhận container/lot được nhà cung cấp xử lý trong scope và phương pháp đã nêu. Nếu nhân viên đã chụp ảnh/email, chứng chỉ hủy giấy không xóa digital copies.

### 17.4. Tránh over-sharing qua print/transfer

Khi xuất report in giấy phục vụ audit, dùng minimized fields, secure print release, custodian và approved recipient. Không đưa toàn bộ customer list vào binder nếu chỉ cần số tổng hợp.

## 18. Records Manager và bảo mật truy cập: least privilege

### 18.1. Quyền quản trị metadata khác quyền đọc nội dung

Một Records Manager thường cần xem **record series, owner, schedule, status, holds và disposition evidence**, không nhất thiết thấy raw contact/notes. Tách **records metadata view** và **case-scoped content review**.

### 18.2. Một permission matrix

| Hành động | RM | Data Owner | Technical Custodian | Legal Hold Authority |
|---|---|---|---|---|
| Xem file plan/record series | Theo phạm vi | Theo phạm vi | Theo phạm vi | Theo matter |
| Xem safe retention metadata | Có quyền governance | Theo ownership | Theo system | Theo matter |
| Đề xuất schedule change | Có | Có | Đóng góp kỹ thuật | Có |
| Phê duyệt căn cứ legal hold | Không tự mặc định | Không tự mặc định | Không | Theo delegation |
| Thay đổi hold state | Chỉ qua approved workflow | Không tự | Chỉ apply trusted decision | Approved authority |
| Xem raw record contents | Theo case được duyệt | Theo purpose | Tối thiểu cần thiết | Theo case/authority |
| Execute production purge | Không mặc định | Không mặc định | Sau authorization | Không mặc định |
| Verify deletion | Review metadata/receipts | Xác nhận scope | Technical verifier | Hold confirmation |
| Approve own destruction request | Hạn chế theo SoD | Hạn chế | Không mặc định | Theo charter |

### 18.3. Attribute-based authorization

Có thể xét **role, purpose, data classification, tenant/record scope, matter/hold, system, time, recipient**. Một RM là admin catalog không tự được đọc hàng triệu raw records của mọi tenant.

### 18.4. Emergency access

Break-glass cần reason, time bound, reviewer, alert và post-event audit; không dùng như cách thường trực để lấy dữ liệu làm bằng chứng retention.

## 19. Governance trong ứng dụng Spring Boot: source events và policy gates

Một tổ chức có thể có records schedule được duyệt nhưng ứng dụng không phát sự kiện **case closed**, không gắn seriesRef vào export và không recheck hold khi janitor chạy. Records Manager phải thống nhất **domain event contract** với application team.

### 19.1. Các điểm tích hợp

- **Data capture:** khai báo record series, purpose, classification và trusted source.
- **Business event:** close/reopen/terminate/transfer/correction/consent revocation.
- **Authorized access:** record class/tenant/purpose/role checks.
- **Data minimization:** explicit DTO/field allowlist trước export/vendor.
- **Retention eligibility:** schedule resolver, calendar/trigger, other obligations.
- **Hold authority:** current scoped hold check và fail-safe handling.
- **Disposition dispatcher:** versioned, idempotent per-sink tasks.
- **Evidence collector:** metadata-only receipts, partial/unknown status.
- **Restore gate:** reapply current hold/deletion decisions trước khi mở consumers.

### 19.2. Sự kiện bản ghi phải có đủ ngữ cảnh

~~~json
{
  "eventType": "record_lifecycle_event",
  "eventRef": "synthetic-case-close-037",
  "eventVersion": 2,
  "recordRef": "test-record-037",
  "recordSeriesRef": "SUPPORT_CASE_RECORD",
  "sourceSystemRef": "support-service",
  "sourceVersion": 19,
  "lifecycleEvent": "VERIFIED_CASE_CLOSED",
  "occurredAt": "2026-11-30T09:00:00Z",
  "purposeRef": "SUPPORT_CASE_RESOLUTION",
  "classificationRef": "CONFIDENTIAL_CASE_DATA",
  "policyVersion": 3,
  "rawRecordPayloadIncluded": false
}
~~~

Một recordRef ổn định có thể linkable: đặt nó trong restricted event store, không dùng làm Prometheus label. Không broadcast full supportNotes chỉ để downstream biết T0.

### 19.3. Event đến muộn hoặc trùng lặp

Case v19 close, v20 reopen, sau đó message v19 đến trễ qua retry. Consumer phải dùng current business sourceVersion/state để tránh chọn expiry cũ và hủy record active. Records Manager đặt **acceptance tests**, platform đội kỹ thuật implement ordering/idempotency.

### 19.4. Mọi loại record có thể không có cùng adapter

Paper custody, structured SQL record và AI prompt log có evidence/retention capabilities khác nhau. Governance định outcome contract, không ép một Java service hủy được mọi vật mang tin.

## 20. Database/SQL: quản metadata và disposition không nhân PII

Records Manager cần dashboard theo **series, policies, holds, copies, owner và decisions**. Không cần SELECT * từ bảng khách hàng để đếm hồ sơ.

### 20.1. Lược đồ metadata minh họa

~~~sql
CREATE TABLE record_series_governance (
    series_ref TEXT PRIMARY KEY,
    description TEXT NOT NULL,
    data_owner_ref TEXT NOT NULL,
    records_manager_ref TEXT NOT NULL,
    approved_schedule_ref TEXT NOT NULL,
    classification_policy_ref TEXT NOT NULL,
    active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE retention_schedule_versions (
    schedule_ref TEXT NOT NULL,
    schedule_version BIGINT NOT NULL,
    series_ref TEXT NOT NULL REFERENCES record_series_governance(series_ref),
    trigger_kind TEXT NOT NULL,
    time_rule_ref TEXT NOT NULL,
    disposition_kind TEXT NOT NULL,
    approval_ref TEXT NOT NULL,
    effective_from TIMESTAMPTZ NOT NULL,
    effective_until TIMESTAMPTZ,
    PRIMARY KEY (schedule_ref, schedule_version)
);

CREATE TABLE record_lifecycle_governance (
    record_ref TEXT PRIMARY KEY,
    series_ref TEXT NOT NULL REFERENCES record_series_governance(series_ref),
    source_system_ref TEXT NOT NULL,
    source_version BIGINT NOT NULL,
    trusted_trigger_at TIMESTAMPTZ,
    schedule_ref TEXT NOT NULL,
    schedule_version BIGINT NOT NULL,
    record_state TEXT NOT NULL,
    classification_ref TEXT NOT NULL,
    owner_ref TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE record_copy_disposition (
    record_ref TEXT NOT NULL REFERENCES record_lifecycle_governance(record_ref),
    sink_ref TEXT NOT NULL,
    sink_type TEXT NOT NULL,
    disposition_state TEXT NOT NULL,
    evidence_ref TEXT,
    last_checked_at TIMESTAMPTZ,
    PRIMARY KEY (record_ref, sink_ref)
);
~~~

### 20.2. Những phần chưa được thể hiện

Đây là **SQL ví dụ, không đầy đủ cho production**. Cần legal holds với scope predicates/authority/history, owners changes, multi-purpose obligations, event versions, canonical copy references, RBAC/RLS, audit trails, immutable evidence, encryption, migrations và transaction strategy.

### 20.3. Safe backlog query

~~~sql
SELECT
    s.series_ref,
    c.sink_type,
    c.disposition_state,
    COUNT(*) AS copy_count
FROM record_copy_disposition AS c
JOIN record_lifecycle_governance AS r
  ON r.record_ref = c.record_ref
JOIN record_series_governance AS s
  ON s.series_ref = r.series_ref
WHERE c.disposition_state IN (
    'PENDING', 'PARTIAL', 'UNKNOWN', 'FAILED'
)
GROUP BY s.series_ref, c.sink_type, c.disposition_state
ORDER BY s.series_ref, c.sink_type, c.disposition_state;
~~~

Một aggregate query không chứng minh mọi external copies đã inventory. Report must include known-sink scope, discovery health và owner. Đối với nhóm rất nhỏ, ngay counts cũng có thể có disclosure risk; phân quyền và reporting threshold theo policy.

### 20.4. Ràng buộc quyền query

Gán quyền Records Manager trên **governance views** đã sanitize, không cấp SELECT customer notes chỉ vì cùng database. Technical custodian có thể dùng privileged controlled verifier trong case được duyệt.

### 20.5. Không dựa vào updated_at làm expiry mặc định

Updated_at trong records metadata thay vì case closure event có thể làm T0 bị reset mỗi khi reviewer sửa note. Retention rule phải dùng trusted trigger và business event semantics.

## 21. Kafka, outbox, retry/DLQ và records governance

Một record chính thức có thể được lan qua event bus. Không phải mọi event copy trở thành official record nhưng raw sensitive content vẫn cần quản retention và access.

### 21.1. Governing message envelope

Một data contract tốt có thể gồm seriesRef/purposeRef/classificationRef/sourceVersion, approved fields và recipient registry. Không đưa raw customer profile vào header để “lưu đủ bằng chứng”.

### 21.2. Broker-specific semantics

| Hệ | Hành vi cần phân biệt |
|---|---|
| Kafka | Offset commit không xóa log; retention/compaction/tombstone có delay và copy khác |
| RabbitMQ | ACK/NACK/TTL/DLX có thể chuyển sang DLQ, không là global erase |
| SQS | Visibility timeout/DeleteMessage/DLQ có semantics riêng |
| CDC/Connect | Snapshot/before-after images và sink connectors tạo copies mới |
| Outbox | Transaction source + dispatch, duplicate delivery/idempotency |
| Retry/DLQ | Original value/key/headers/error envelope có thể nhạy cảm |

### 21.3. Records Manager kiểm gì?

- Broker topics/queues có custodian và classification.
- Bản sao original PII trong retry/DLQ có mục đích/retention hợp lệ.
- New consumer/subscriber/connector có approved recipient/purpose.
- Replay old events không thực hiện unauthorized side effects.
- Retention config khác nhau được map vào records schedule/copy policy.
- Pending cleanup và evidence giới hạn từ broker API.
- Không coi ACK/offset là physical erasure across replicas/backups.

### 21.4. Redrive sau yêu cầu xóa

Consumer phải recheck sourceVersion/current lifecycle decision/consent trước gửi notification. Nếu old customer contact đã revoked, Records Manager yêu cầu test **SUPPRESSED_STALE** thay dựa trên payload historical event.

### 21.5. Streaming là data processor

Mirror topic cross-region hoặc BI sink mới có thể cần data transfer review; Kafka ACL chỉ cấp quyền đọc, không tự duyệt purpose. Record series classification/purpose contract phải đi cùng data-flow inventory.

## 22. Logs/APM/audit: nguy cơ “giữ chứng cứ” thành rò rỉ

### 22.1. Không lưu mọi thứ vào audit

Một exception handler ghi full HTTP body, headers, auth tokens, customer email và SQL parameters vào log “phục vụ pháp lý” đã tạo thêm repository nhạy cảm. Records Manager xác định **evidence cần**, Data Owner/Privacy/Security review data minimization và access.

### 22.2. Log types có retention riêng

- Application debug log.
- Security audit/access record.
- Gateway/WAF/load balancer log.
- APM traces/span attributes/baggage.
- CI/test logs và crash dumps.
- SIEM findings, incident tickets, notifications.
- Vendor support/log systems.

Không mặc định mọi log có retention bằng official business records. Với log chứa PII/credentials, ưu tiên **redaction tại source** thay vì “thu rồi xóa sau”.

### 22.3. Audit metadata tối thiểu

~~~json
{
  "eventType": "record_disposition_decision",
  "eventRef": "safe-disposition-demo-19",
  "seriesRef": "SUPPORT_CASE_RECORD",
  "scheduleRef": "SUPPORT_CASE_EXAMPLE_V3",
  "recordScopeRef": "synthetic-case-037",
  "requestedAction": "DESTROY",
  "decision": "BLOCKED_BY_HOLD",
  "holdState": "ACTIVE",
  "policyVersion": 3,
  "approvedAuthorityRef": "legal-matter-demo",
  "observedAt": "2026-11-30T09:30:00Z",
  "rawPersonalDataRecorded": false
}
~~~

### 22.4. Không dùng log để chứng minh global deletion

Một log entry “delete success” là **technical event tại một sink**. Bản khác có thể còn trong DB replica, broker segment, backup, vendor hoặc user download. Records Manager ghi evidence **per sink + limitations**, không biến status một job thành toàn hệ erased.

### 22.5. Chính evidence cũng cần retention

Disposition journal, legal hold notices và audit outcomes có mục đích accountability riêng. Cần retention/bảo mật phù hợp, không lưu vĩnh viễn toàn bộ subjectRefs không cần thiết.

## 23. Cloud object storage, immutable archives và backup/restore

### 23.1. Current object vs versions

S3-like versioned storage có delete markers, previous object versions, replication, archive tiers và lifecycle rules. Một DELETE current key không chứng minh old versions hoặc remote copies đã xóa. Records Manager cần version-aware copy inventory/evidence.

### 23.2. Archive tier không là disposition destruction

Chuyển object sang cold storage giảm chi phí nhưng vẫn giữ. Classification/access/hold/retention áp dụng theo lifecycle; không đánh dấu ERASED khi chỉ thấy ARCHIVED.

### 23.3. Immutable/WORM storage

Object Lock/WORM và legal hold có thể ngăn xóa trước thời điểm được phép. Không override bằng privileged credentials để một job KPI PASS. Records Manager làm rõ approved preservation duties và disposal-after-lock workflow.

### 23.4. Backups có legitimate recovery lifecycle

Một backup có thể giữ historical bytes sau source deletion theo approved DR schedule. Phải:
- Ghi system/region/owner và retention/rotation.
- Hạn quyền restore và browsing.
- Gắn backup vào classification.
- Có **pre-reopen restore gate** reapply current deletion/hold/purpose/consent state.
- Test synthetic stale records và old event replay.
- Báo physical erase limitations đúng.

### 23.5. Không coi “restore xong” là được mở API ngay

~~~mermaid
flowchart TD
    A["Approved backup restore request"] --> B["Restore in isolated environment"]
    B --> C["Fetch current lifecycle/hold ledger"]
    C --> D["Apply current restrictions, corrections and tombstones"]
    D --> E["Run scoped policy + synthetic reappearance tests"]
    E --> F{"Approved verification PASS?"}
    F -- "No/Unknown" --> G["Keep isolated; escalation"]
    F -- "Yes" --> H["Controlled release of APIs/consumers"]
    H --> I["Capture per-sink evidence and copy inventory"]
~~~

Nếu deleted record từ snapshot cũ được reinsert rồi marketing worker gửi notification trước reconciliation, restore đã gây phơi lộ dù nguồn mới đã sửa. Đây là một kiểm thử Records Manager nên bắt buộc trong DR runbook.

## 24. Vendor, SaaS, partner và external records custody

Records Manager quản **governance obligations and evidence**, Vendor Owner/Legal/Privacy ký hoặc review contractual terms, Platform quản local data transfer adapter.

### 24.1. Records management clauses nên xác định

- Record/data categories, official copy vs transient processing.
- Processing purpose, approved recipients/subprocessors.
- Retention trigger, duration and end-of-contract handling.
- Return/delete/disposal workflow, backups/archives exceptions.
- Access restrictions, region/cross-border responsibilities.
- Legal hold/preservation communication and authority.
- Incident cooperation và evidence/attestation.
- Audit rights, verification method and escalation.
- Format/portability, chain-of-custody at transfer.

### 24.2. Vendor ACK khác verified disposal

HTTP 200/202 hoặc một ticket closed có thể chỉ xác nhận request, chưa chứng minh subprocessor/backup đã purge. Trạng thái nên phân biệt **REQUESTED, ACKNOWLEDGED, VERIFIED_FOR_SCOPE, RETENTION_PENDING, PARTIAL, UNKNOWN**.

### 24.3. Outsourcing không chuyển hết accountability

Một vendor có thể chịu trách nhiệm thực thi hợp đồng; data controller/business owner và tổ chức vẫn cần governance evidence theo vai trò tương ứng. Records Manager không tự chấp nhận status VERIFIED nếu không đáp ứng approved evidence standard.

### 24.4. Không lấy canary là dữ liệu production

Để test adapter, dùng fake provider/isolated environment và synthetic refs; không gửi sensitive records tới endpoint ngoài hợp đồng chỉ để kiểm deletion API.

### 24.5. Exit/termination là lifecycle trigger quan trọng

Khi kết thúc SaaS contract, cần return/export records chính thức theo format/authorship/integrity, revoke access/credentials, delete temporary copies theo approved schedule và đánh historical backup limits; giữ chain-of-custody và receipts.

## 25. Analytics, data lakes, search và AI/RAG

### 25.1. Raw data product khác aggregate

Nếu BI chỉ cần tổng booking theo ngày, có thể tạo aggregate không chứa direct identifier. Nhưng raw staging Parquet, materialized views, scheduled exports và query result caches vẫn tồn nếu pipeline tạo chúng. Records Manager yêu cầu inventory retention/purpose cho các copies thay vì chỉ final report.

### 25.2. Search/RAG có thể tạo record-like copies

Support note được index thành search document/chunk/vector embeddings; source closed/deleted không tự cleanup index hoặc provider prompt logs. Cần lineage **source recordRef/version → document → chunk → index → authorized retrieval/prompt recipients**.

### 25.3. Embedding không tự làm anonymous

Vector representation có thể giữ thông tin suy luận hoặc linkage. Không tự hạ classification xuống PUBLIC; reviewed data transformation and risk assessment cần đủ điều kiện, và model/provider retention là copy lifecycle riêng.

### 25.4. AI prompt/response retention

Nếu hồ sơ confidential được đưa vào prompt của external model provider, phải có approved purpose, recipient, logging/retention settings và authorization. Records Manager phối hợp data sharing/Privacy/Security; không đơn phương sửa model prompt rồi cho rằng đã xóa mọi provider logs.

### 25.5. Records Manager không biến hồ sơ thành training dataset mặc định

Một record được lưu vì bằng chứng giao dịch không tự cho phép reuse cho ML training/test. **Purpose limitation** tiếp tục chi phối dù retention còn dài, kể cả khi dataset được pseudonymized.

### 25.6. Hold và RAG index

Nếu source đang legal hold, có thể phải giữ original nhưng chặn dùng nó trong general-purpose RAG. Test independent preservation và retrieval ACL; không được coi source held = always retrievable.

## 26. Test/dev/CI và dữ liệu đã được tuyên bố là hồ sơ

### 26.1. Dữ liệu kiểm thử cũng có lifecycle

CI build logs, screenshots, JUnit XML, coverage reports, test DB snapshots, browser traces và temporary export files có thể chứa identifiers hoặc credentials. Records Manager phối hợp QA và Platform để xác định **test-data provenance, retention, disposition và evidence**, nhưng không cho mọi synthetic artifact thời hạn bằng official contract record.

### 26.2. Production-derived test data là trường hợp cần review đặc biệt

Không copy production customer database sang staging vì “Records Manager muốn test cleanup”. Ưu tiên synthetic fixtures hoặc transformation/policy được duyệt. Nếu có căn cứ dùng production-derived data, phải có authority, minimization, restricted access, location và retention rõ.

### 26.3. CI failure path thường bị bỏ sót

Một test run thành công có cleanup, nhưng build bị hủy giữa chừng vẫn để volumes, caches và artifact archives. Cần test **success, failure, cancellation, runner crash và retention job outage**.

### 26.4. Secret scanning không đủ

Một code scanner tìm tokens không thay classification của free-text notes, PDF hoặc DB snapshots. Records Manager kiểm purpose/data class/inventory cho test copies, không coi “secret scan PASS” là mọi dữ liệu đã được quản trị.

## 27. Policy-as-code: YAML cho governance Records Manager

YAML sau mô tả một **schema minh họa**, không phải cấu hình native Spring Boot, Microsoft Purview, OpenText, AWS, PostgreSQL hay mọi EDRMS. Để dùng thật phải có authority, validator, approval workflow và test ngăn fail-open.

~~~yaml
policy_id: RECORDS_MANAGER_GOVERNANCE_EXAMPLE_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Governance
topic: Records manager role
state: EDUCATIONAL_EXAMPLE
version: 1

authority:
  records_manager_team: team/records-management
  records_policy_approver: committee/records-governance
  business_owner_registry: BUSINESS_DATA_OWNERS_V3
  legal_hold_authority: team/legal-matters
  privacy_authority: team/privacy-records
  security_authority: team/security
  technical_custodian_registry: TECHNICAL_ASSET_OWNERS_V4
  approved_record_series: RECORD_SERIES_FILE_PLAN_V3
  approved_retention_schedules: RETENTION_SCHEDULES_V5
  data_classification_registry: DATA_CLASSIFICATION_V4
  purpose_registry: APPROVED_PROCESSING_PURPOSES_V3
  recipient_registry: DATA_RECIPIENTS_V4
  evidence_policy_ref: RECORDS_EVIDENCE_HANDLING_V2

scope:
  service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  require_series_ref: true
  require_business_owner: true
  require_custodian: true
  require_classification: true
  require_purpose: true
  require_source_and_copies_inventory: true
  no_unknown_copy_assumed_erased: true

record_declaration:
  require_trusted_source_event: true
  require_source_version: true
  require_declared_at: true
  require_record_series_mapping: true
  require_minimal_metadata: true
  original_and_derived_copies_are_distinct: true
  no_raw_personal_data_in_common_evidence: true

retention:
  time_zero_source: APPROVED_BUSINESS_EVENT
  time_zone_and_calendar_rule: FROM_SCHEDULE
  illustrative_duration_is_not_regulation: true
  unknown_schedule: RESTRICT_AND_ESCALATE
  unknown_trigger: REVIEW_NO_DESTRUCTIVE_ACTION
  unknown_hold_status: REVIEW_NO_DESTRUCTIVE_ACTION
  preserve_while_applicable_hold: true
  require_other_obligations_review: true
  restrict_expired_purpose_use_separately: true
  hold_release_triggers_re_evaluation: true

disposition:
  require_current_schedule_version: true
  require_current_source_version: true
  require_approved_scope_and_actor: true
  require_pre_execution_hold_recheck: true
  requester_cannot_self_approve_when_sod_required: true
  require_disposition_authorization_ref: true
  require_per_sink_tasks_and_evidence: true
  status_transitions:
    - PROPOSED
    - REVIEW_REQUIRED
    - APPROVED
    - IN_PROGRESS
    - VERIFIED_FOR_SCOPE
    - PARTIAL
    - UNKNOWN
    - BLOCKED_BY_HOLD
  never_claim_global_erasure_from_one_sink: true

copies:
  known_system_types:
    - TRANSACTIONAL_DATABASE
    - READ_REPLICA_AND_CDC
    - CACHE_AND_SEARCH
    - BROKER_MAIN_RETRY_DLQ
    - OBJECT_STORAGE_VERSIONS
    - LOGS_APM_AND_AUDIT
    - BI_AND_DATA_LAKE
    - AI_RAG_VECTOR_AND_PROMPT_LOGS
    - BACKUPS_AND_ARCHIVES
    - PAPER_AND_REMOVABLE_MEDIA
    - EXTERNAL_VENDOR_AND_SUBPROCESSOR
    - CI_TEST_PREVIEW_ARTIFACTS
  unowned_copy: UNKNOWN_WITH_ESCALATION
  external_delete_ack_is_not_verification: true
  restore_requires_current_lifecycle_reconciliation: true

security:
  records_metadata_access: ROLE_AND_SCOPE_AUTHORIZED
  raw_record_content: CASE_SCOPED_MINIMAL_ACCESS
  technical_purge: AUTHORIZED_CUSTODIAN_ONLY
  dual_approval_when_required: true
  break_glass_requires_audit: true
  audit_events_are_metadata_only: true

reporting:
  require_scope_and_method_for_verified: true
  disclose_unknown_vendors_and_backups: true
  no_raw_pii_in_metrics_labels: true
  monitor_overdue_review_and_unknown_sinks: true
  evidence_retention_is_separate: true

review_triggers:
  - NEW_RECORD_SERIES_OR_PURPOSE
  - CLASSIFICATION_CHANGE
  - RETENTION_SCHEDULE_VERSION_CHANGE
  - LEGAL_HOLD_APPLIED_OR_RELEASED
  - NEW_SAAS_VENDOR_OR_SUBPROCESSOR
  - NEW_BROKER_TOPIC_OR_DLQ
  - NEW_BACKUP_REGION_OR_RESTORE_PLAN
  - NEW_LOG_OR_AI_DATA_COPY
  - DATA_SUBJECT_RIGHTS_CASE
  - UNSUPPORTED_DISPOSITION_OR_INCIDENT
~~~

### 27.1. Có YAML không chứng minh đã có control

Policy file là **intended governance contract**. Phải verify implementation: record series mapping, actual holds, DB conditional mutation, broker replay guard, vendor contract và evidence. Một key **require_per_sink_tasks: true** không tự xóa files.

### 27.2. Không tự nhét legal duration vào YAML giáo dục

Duration thật phải đến từ approved schedule. Nếu demo cần 30 ngày, ghi test-only minh họa; không dùng làm policy cho một jurisdiction/industry chưa xác định.

### 27.3. Policy-as-code cần code review

Khi đổi hold logic hoặc scope exclusions, require tested change approval; không cho requester tự đổi YAML rồi chạy purge ngay. Governance config cũng phải version/audit, không hardcode business policy trong source code không review.

## 28. JSON evidence: quyết định quản trị hồ sơ không chứa nội dung thừa

Một disposition request có nhiều giai đoạn. Ví dụ synthetic, **không xác nhận all bytes erased**:

~~~json
{
  "decisionRef": "records-disposition-demo-042",
  "recordSeriesRef": "SUPPORT_CASE_RECORD",
  "recordScopeRef": "test-case-037",
  "sourceSystemRef": "support-service",
  "sourceVersion": 19,
  "scheduleRef": "SUPPORT_CASE_EXAMPLE_V3",
  "scheduleVersion": 3,
  "classificationRef": "CONFIDENTIAL_CASE_DATA",
  "businessPurposeRef": "CASE_RESOLUTION",
  "trustedTriggerAt": "2026-11-30T09:00:00Z",
  "evaluationAt": "2027-12-01T00:00:00Z",
  "preservationDecision": "NO_APPLICABLE_HOLD_IN_TEST",
  "requesterRole": "RECORDS_MANAGER",
  "authorizerRef": "test-disposition-reviewer",
  "approvalStatus": "APPROVED_FOR_ISOLATED_TEST",
  "executionStatus": "PARTIAL",
  "perSinkStatuses": [
    {
      "sinkRef": "test-primary-db",
      "status": "VERIFIED_ABSENT_FOR_SCOPED_QUERY",
      "method": "AUTHORIZED_FIXTURE_QUERY"
    },
    {
      "sinkRef": "test-search-index",
      "status": "VERIFIED_RESTRICTED_FOR_TEST_SOURCE_VERSION",
      "method": "AUTHORIZED_RETRIEVAL_NEGATIVE_TEST"
    },
    {
      "sinkRef": "test-broker-dlq",
      "status": "RETENTION_PENDING",
      "method": "BROKER_POLICY_AND_REPLAY_GUARD"
    },
    {
      "sinkRef": "mock-vendor",
      "status": "ACKNOWLEDGED_NOT_VERIFIED",
      "method": "FAKE_VENDOR_RECEIPT"
    },
    {
      "sinkRef": "backup",
      "status": "RETAINED_UNDER_APPROVED_TEST_DR_POLICY",
      "method": "ISOLATED_RESTORE_GUARD_TEST"
    }
  ],
  "overall": "PARTIAL_WITH_OWNER_REVIEW",
  "rawPersonalContentIncluded": false,
  "limitations": [
    "No production content inspection",
    "No claim of physical erasure of broker/backup bytes",
    "External vendor copies not independently verified"
  ]
}
~~~

### 28.1. Evidence là claim theo scope

Một verifier thấy record absent qua approved query chỉ chứng minh **trong snapshot/role/scope/method đó**. Không suy data gone from WAL, replica, backups hoặc user downloads. Records Manager phải giữ limitations.

### 28.2. Kết quả “bị hold” có thể là compliant

Nếu record đang hold, disposition BLOCKED_BY_HOLD không là job failure. KPI cần phân biệt **preserved correctly vs cleanup overdue**; không ép destroy held records để dashboard đẹp.

### 28.3. EvidenceRef còn có thể linkable

Một safe recordRef có thể tra lại subject identity. Hạn quyền, expiry và audit logs cho evidence store; không đưa vào public dashboards/Prometheus labels.

### 28.4. Nếu không quan sát được sink, dùng UNKNOWN

Không lấy “vendor ACK” hoặc “broker offset commit” làm state VERIFIED. Một evidence standard tốt có các state **REQUESTED, ACKNOWLEDGED, IN_PROGRESS, VERIFIED_FOR_SCOPE, RETENTION_PENDING, PARTIAL, UNKNOWN**.

## 29. Spring Boot/Java: Records Governance Service không tự làm legal oracle

Đoạn skeleton sau minh họa **ủy quyền, chốt version và tách request khỏi purge**. Các interfaces domain là giả định; không thể copy-paste chạy production nếu chưa implement authorities và repository transaction đúng.

~~~java
@Service
public final class RecordsDispositionCoordinator {

    private final CurrentRecordsPolicy recordsPolicy;
    private final TrustedLegalHoldAuthority legalHolds;
    private final AuthorizedRecordRepository records;
    private final DispositionApprovalService approvals;
    private final DispositionOutbox outbox;
    private final RecordsAuditEvents audit;
    private final Clock clock;

    public RecordsDispositionCoordinator(
            CurrentRecordsPolicy recordsPolicy,
            TrustedLegalHoldAuthority legalHolds,
            AuthorizedRecordRepository records,
            DispositionApprovalService approvals,
            DispositionOutbox outbox,
            RecordsAuditEvents audit,
            Clock clock) {
        this.recordsPolicy = recordsPolicy;
        this.legalHolds = legalHolds;
        this.records = records;
        this.approvals = approvals;
        this.outbox = outbox;
        this.audit = audit;
        this.clock = clock;
    }

    @Transactional
    public DispositionVerdict requestScopedDisposition(
            WorkloadIdentity actor,
            String safeRecordRef,
            String approvedScheduleRef,
            long expectedSourceVersion,
            String authorizationRef) {

        recordsPolicy.requirePermittedRequester(actor);
        CurrentRecord record = records.requireScopedCurrent(
                actor, safeRecordRef);

        CurrentSchedule schedule = recordsPolicy.requireApproved(
                approvedScheduleRef,
                record.recordSeriesRef());

        if (record.sourceVersion() != expectedSourceVersion) {
            audit.metadataOnly("SOURCE_VERSION_CHANGED",
                    record.recordSeriesRef());
            return DispositionVerdict.REVIEW_REQUIRED;
        }

        HoldVerdict hold = legalHolds.requireCurrentScopedDecision(
                record.safeRef(), record.recordSeriesRef());

        if (hold == HoldVerdict.ACTIVE) {
            audit.metadataOnly("BLOCKED_BY_HOLD",
                    record.recordSeriesRef());
            return DispositionVerdict.BLOCKED_BY_HOLD;
        }

        if (hold == HoldVerdict.UNKNOWN) {
            audit.metadataOnly("HOLD_UNKNOWN",
                    record.recordSeriesRef());
            return DispositionVerdict.REVIEW_REQUIRED;
        }

        if (!schedule.isExpiredAt(
                record.trustedTriggerAt(), clock.instant())) {
            return DispositionVerdict.NOT_YET_ELIGIBLE;
        }

        approvals.requireApprovedForExactScope(
                authorizationRef,
                actor,
                record.safeRef(),
                schedule.version());

        // Database mutation phải atomic recheck current version,
        // scope, obligations và hold state theo thiết kế thực.
        boolean marked = records.markPendingIfStillEligible(
                record.safeRef(),
                expectedSourceVersion,
                schedule.version(),
                clock.instant());

        if (!marked) {
            return DispositionVerdict.REVIEW_REQUIRED;
        }

        // Outbox task chỉ chứa safe recordRef + policy/version,
        // không đính original CustomerDTO.
        outbox.enqueueScopedPerSinkWork(
                record.safeRef(), schedule.version());

        audit.metadataOnly("DISPOSAL_REQUESTED",
                record.recordSeriesRef());

        return DispositionVerdict.REQUESTED_NOT_VERIFIED;
    }
}
~~~

### 29.1. Transaction DB không cover legal hold service atomicity

Vì legalHolds có thể là hệ ngoài DB, có race giữa lần kiểm hold và mutation. Hệ thực cần **authoritative synchronized hold state/version, transaction-safe final guard, lease/barrier hoặc design fail-safe được review**. Chỉ gắn @Transactional không đảm bảo hold status external không đổi.

### 29.2. SoD/approval không chỉ là role name

Một actor có ROLE_RECORDS_MANAGER chưa chắc được approve hồ sơ của mình. Approval phải gắn **exact record scope, schedule version, reviewer, effective time và evidence**. Không dùng string authorizationRef của client như giấy phép mà không verify server-side.

### 29.3. Kết quả REQUESTED_NOT_VERIFIED rất quan trọng

Outbox mới tạo downstream jobs. DB, broker, vendor, backups/archives có execution và verification riêng. Records Manager dashboard không được hiển thị ERASED ngay.

### 29.4. Clock injection giúp test nhưng không tự chọn policy

Duration/calendar semantics của schedule cần do governance xác nhận. Java Clock hỗ trợ deterministic tests; không thể lấy UTC instant rồi kết luận mọi calendar-month retention tự đúng.

### 29.5. Định nghĩa interface là bài tập, không là implementation production

Cần validate actual Spring version, persistence boundaries, authorization, distributed hold consistency, retries, idempotency, dedup và audit integrity; không giả định skeleton đã bảo đảm toàn bộ.

## 30. Pseudocode: records lifecycle governance end-to-end

~~~text
declareRecord(source, event, actor):
    requireAuthorizedBusinessSource(actor, source)
    series = filePlan.requireApprovedMapping(source.businessProcess)
    purpose = processingPurposeRegistry.requireApproved(series, event)
    classRef = dataClassificationRegistry.requireCurrent(source)
    trigger = trustedBusinessEventResolver.resolve(event, series)

    if missing series/purpose/owner/classification/trigger:
        createReviewTicketWithSafeMetadata()
        restrictUnapprovedUse()
        return RECORD_DECLARATION_INCOMPLETE

    emitMetadataOnlyRecordDeclaration(
        sourceRef, sourceVersion, seriesRef,
        purposeRef, classRef, trustedEventRef
    )
    return DECLARED_FOR_APPROVED_SCOPE

evaluateRecordDisposition(record, asOf):
    schedule = scheduleAuthority.requireEffectiveVersion(record)
    hold = legalHoldAuthority.requireCurrentScopedState(record)
    otherObligations = recordsPolicy.requireOtherPreservationDecisions(record)

    if schedule unknown or trusted T0 missing or hold unknown:
        return REVIEW_NO_DESTRUCTIVE_ACTION

    if hold active or other preservation obligation:
        restrictUnapprovedProcessing(record)
        return PRESERVE_WITH_SCOPE_AND_PURPOSE_RESTRICTIONS

    expiry = schedule.computeReviewedCalendarOrInstantExpiry(record)
    if asOf before expiry:
        return KEEP_NOT_YET_ELIGIBLE

    restrictExpiredPurposeUse(record)
    return ELIGIBLE_FOR_APPROVED_DISPOSITION_REVIEW

authorizeDisposition(request):
    verifyRequesterRoleAndExactRecordScope()
    verifyIndependentApproverAndCurrentScheduleVersion()
    verifyCurrentHoldOtherObligationsAndSourceVersion()
    if any gate fails:
        emitSafeDecision(BLOCK_OR_REVIEW)
        return

    atomicallyMarkPendingWithFinalPolicyGuard()
    enqueueIdempotentPerSinkTasks()
    emitSafeDecision(REQUESTED_NOT_VERIFIED)

verifyRecordCopies(recordRef, verifier):
    requireScopedVerificationPermission(verifier)
    for sink in knownCopyInventory(recordRef):
        result = sinkSpecificVerificationWithMethodAndTime(sink)
        recordStatusAndLimitationsWithoutRawRecordContent(result)

    if sink discovery incomplete or unknown external copies:
        return PARTIAL_WITH_OWNER_AND_REVIEW

    return COMPLETE_ONLY_FOR_VERIFIED_SCOPE

restoreHistoricRecords(snapshot):
    isolateRestoredEnvironment()
    applyCurrentHoldCorrectionDeletionAndPurposeLedger()
    preventOldEventsFromRecreatingDisallowedState()
    testAuthorizedUseAndVersionGates()
    releaseConsumersOnlyAfterApprovedVerification()
    reportBackupPhysicalCopyLimits()
~~~

### 30.1. Governance orchestrator không phải data hoarder

Các APIs nhận safe refs, policy/version và metadata, không gom toàn bộ record contents. Nếu cần legal eDiscovery/forensic inspection, phải có **case-scoped process** và quyền riêng, không bật common record management exporter toàn data.

### 30.2. UNKNOWN là kết quả đáng dùng

Thiếu vendor attestation, backup copy visibility hoặc current hold state phải được ghi UNKNOWN/PARTIAL có owner, không được gán TRUE/FALSE theo tiện lợi của hệ thống.

### 30.3. Audit phải không thể bị sửa tùy tiện

Disposition evidence nên có authorized append history/integrity controls phù hợp; technical executor không thể đơn phương viết lại mọi quyết định để che purge nhầm. Bảo vệ audit chain theo data classification/retention.

## 31. Approval workflow và sự kiện thay đổi trạng thái

### 31.1. State machine

~~~mermaid
stateDiagram-v2
    [*] --> DISCOVERED
    DISCOVERED --> DECLARED: approved series/purpose
    DECLARED --> ACTIVE
    ACTIVE --> RETENTION_ONLY: purpose ends
    RETENTION_ONLY --> HOLD_PRESERVED: valid hold
    HOLD_PRESERVED --> REVIEW_REQUIRED: hold lifted
    ACTIVE --> REVIEW_REQUIRED: time/record lifecycle transition
    RETENTION_ONLY --> REVIEW_REQUIRED: expiry
    REVIEW_REQUIRED --> BLOCKED: missing authority/unknown
    BLOCKED --> REVIEW_REQUIRED: evidence resolved
    REVIEW_REQUIRED --> APPROVED_DISPOSITION: independent approval
    APPROVED_DISPOSITION --> IN_PROGRESS: scoped custodian action
    IN_PROGRESS --> VERIFIED_FOR_SCOPE: verified per sink
    IN_PROGRESS --> PARTIAL: unknown/failed copies
    PARTIAL --> IN_PROGRESS: remediation
    VERIFIED_FOR_SCOPE --> [*]
~~~

### 31.2. Approval before side effects

Đảm bảo **request → purpose/scope check → hold check → owner approval → conditional mutation → per-sink tasks → verification**. Không chạy SQL DELETE trước rồi nhờ Records Manager “ký xác nhận hồi tố”.

### 31.3. Trạng thái không đồng nghĩa mức dữ liệu còn

RESTRICTED có thể còn physical bytes. VERIFIED_FOR_SCOPE có thể có bản lưu ở legal archive/backup theo approved policy. Một overall status cần **per-sink evidence** để giải thích, không chỉ một boolean.

### 31.4. Công việc bị lỗi phải còn owner

Vendor timeout, Object Lock, broker retention pending, wrong-scope verifier và failed migration không nên tự biến COMPLETED sau retry. Gắn backlog, SLA theo policy và escalation.

### 31.5. Tài liệu đào tạo cũng cần QA

Records Manager thường là content domain expert trong review acceptance, nhưng ghi xong một Markdown không đồng nghĩa đã qua **academic Content QA**, legal approval hoặc live system compliance.

## 32. KPI và SLI: đo Records Governance thay vì đếm số tài liệu đã xóa

Một dashboard Records Manager cần đo **coverage, đúng policy, hold safety, tiến độ disposition, copy inventory và evidence quality**. Không tối ưu chỉ bằng số records được purge vì có thể khuyến khích xóa sớm hoặc phá hold.

### 32.1. Bộ chỉ số đề xuất

| KPI/SLI | Cách định nghĩa | Giới hạn/diễn giải |
|---|---|---|
| Record series ownership coverage | Series có owner/Records Manager / known in-scope series | Discovery chưa chắc đầy đủ |
| Approved schedule mapping | Records/series có schedule effective / eligible | Chỉ mapping, chưa thực thi |
| Trusted trigger completeness | Records có T0 evidence được chấp nhận | Không tự lấy updatedAt |
| Classification mapping coverage | Series/copies có current class | Không chứng minh accuracy |
| Purpose mapping coverage | Record flows có approved purpose | Không chứng minh enforcement |
| Legal hold reconciliation | Holds issued/applied/verified for scoped custodians | Không chỉ có notice sent |
| Hold safety incidents | Destructive attempts blocked/misses on active hold | Severity cao dù count ít |
| On-time use restriction | Expired-purpose accesses blocked within approved window | Physical data có thể còn |
| Eligible disposition backlog | Eligible non-held records pending by age | Không coi held records quá hạn |
| Approved disposition completion | Validly approved tasks verified for scope | Một sink success không all erased |
| Copy inventory coverage | Known source→sink copies with owner/policy | Shadow copies UNKNOWN |
| Unknown sink backlog | Copies thiếu evidence/owner | 0 có thể do blind discovery |
| Vendor disposition evidence | Attestations/verification in approved scope | ACK không là erase |
| Restore reconciliation test coverage | Restore flows reapply current lifecycle ledger | Không chứng minh backup bytes gone |
| Records retrieval compliance | Approved retrieval succeeds, unauthorized denied | Không dùng raw payload trong metric |
| Audit evidence completeness | Decisions có requester/approver/time/policy/method | Hoàn chỉnh không bảo đảm quyết định đúng |
| Schedule review freshness | Rules còn review/approval current | Business change có thể đòi review sớm |
| Exception expiry compliance | Exceptions được rà đúng hạn | Không suy mọi exception hợp lệ |
| Training/compliance review | Custodians hoàn thành training theo policy | Attendance không là technical enforcement |
| Incident triage latency | Finding → owner acknowledgement | Không phải recovery completed |
| Premature destruction rate | Confirmed violations per scope | Nhóm có thể báo 0 do thiếu visibility |
| Classification/retention drift | Changes unresolved by age/severity | Việc thêm discovery có thể làm KPI tạm giảm |
| Safe evidence conformance | Audit/metrics/ticket no raw PII in sampled tests | Sampling blind spots |
| Records archive usability | Approved preservation records retrievable/legible | Không mở quyền đọc đại trà |

### 32.2. Không so sánh tỷ lệ thiếu mẫu số

Một team có 10/10 official contract records labeled = 100%, team khác 900/1.000 = 90%. Trung bình hai phần trăm thành 95% là sai nếu mục tiêu là toàn bộ: (10+900)/(10+1000) = 910/1010 ≈ 90,1%. Nêu scope, unit, denominator và snapshot.

### 32.3. Metrics về holds phải hai chiều

Đo **hold notice delivered/applied** và **destructive actions prevented**, đồng thời kiểm **hold quá rộng/đã release nhưng chưa re-evaluate**. Không tính càng nhiều record bị giữ càng tốt.

### 32.4. Metrics về disposal phải theo sink

Có thể có 100 records source DB verified absent nhưng 20 DLQ pending và 5 vendor unknown. Không báo completion=100% all copies, mà hiển thị per-sink statuses kèm owner, age và approval.

### 32.5. Không dùng PII trong metric labels

Prometheus/Micrometer labels nên gồm **series_code, sink_type, outcome, policy_code, environment, severity** lấy từ enums. Không gắn subject ID/email, full storage path hoặc case notes; cardinality và data leakage tăng.

### 32.6. PromQL ví dụ với aggregate metrics

~~~promql
sum by (series_code, sink_type) (
  records_disposition_tasks{
    state="unknown"
  }
)
~~~

Đây là gauge giả định được cấp từ metadata inventory. Không dùng series per recordRef. Kiểm **metric existence/snapshot health**: không có series có thể là collector fail, không có nghĩa unknownCount=0.

~~~promql
sum by (series_code, reason_code) (
  increase(
    records_disposition_decisions_total{
      decision="blocked"
    }[1h]
  )
)
~~~

Counter “blocked” có thể phản ánh controls đang làm đúng; phân biệt hold safety vs unauthorized request attempts. Không gọi block=incident theo mặc định.

### 32.7. KPI không thể độc lập với governance

Ngưỡng/SLAs/retention durations phải lấy từ approved policies. Records Manager không tự áp standard 30/90/365 days cho mọi loại vì một blog cho biết như vậy.

## 33. Governance assurance: audits, evidence và change control

### 33.1. Audit theo vòng đời

Một audit có ý nghĩa cần đánh giá:
1. File plan/series và scope của inventory.
2. Schedule approval authority và effective version.
3. Data classification/owner/purpose mappings.
4. Trusted trigger events và time semantics.
5. Hold register scope, issuance/receipt và release chain.
6. Disposition approval và SoD.
7. Actual per-sink execution/verification.
8. Unknown/failed copies, vendor/backup limitations.
9. Retention của audit evidence chính nó.
10. Corrective action/owners và re-test.

### 33.2. Evidence hierarchy

| Evidence | Khả năng chứng minh | Không chứng minh |
|---|---|---|
| Approved schedule | Intent/authority | DB thực sự dọn |
| Record declaration | Capture happened | Tất cả copies inventory |
| Janitor job log success | Execution step reported | Record không bị giữ trong backup |
| DB scoped verifier | Absence trong DB scope/method | Kafka/vendor/physical wipe |
| Object version listing | Known versions in bucket scope | Client downloads |
| Vendor attestation | Claim theo contract/copy scope | Tất cả subprocessors nếu không được nêu |
| Restore rehearsal | Current ledger gate trong test | Mọi future restore |
| Destruction certificate | Paper lot/media xử lý theo method | Ảnh scan/email copies đã mất |
| Independent audit | Evidence design/control review | Tuyệt đối không có incident |

### 33.3. Records Manager phải quản các khẳng định

Dùng **VERIFIED_FOR_SCOPE** thay “xóa hết”, **ACKNOWLEDGED_NOT_VERIFIED** thay “vendor đã xóa”, **RETAINED_UNDER_APPROVED_POLICY** thay “vi phạm” khi backup/hold còn hợp lệ, và **UNKNOWN/PARTIAL** thay kết luận khi source không quan sát được.

### 33.4. Kỳ review và change triggers

Khi có new product/record series, vendor, data class, sensitive field, purpose, jurisdiction, retention rule, hold release, backup region hoặc AI pipeline, schedule/lineage/contracts và runbooks cần đánh giá lại. Không cần đợi đến kỳ annual review nếu thay đổi làm chính sách cũ không còn phù hợp.

### 33.5. Truy xuất hồ sơ cho audit có thể làm lộ dữ liệu

Nếu auditor chỉ cần proof disposition, cung cấp safe metadata/receipts; khi cần xem nội dung, áp restricted case scope và log access. Không gửi full customer records như attachment email vì “kiểm toán cần bằng chứng”.

### 33.6. Records governance không kết thúc ở thanh tra

Findings cần backlog, root cause, control owner, due date theo approved SLA và re-verification. Nếu sau remediation có new copies hoặc policy version đổi, phải đánh phạm vi lại.

## 34. Threat model: rủi ro nếu thiếu Records Manager hoặc giao quyền sai

| Failure/threat | Cơ chế | Kiểm soát/trách nhiệm |
|---|---|---|
| Không khai báo official record | System không có source event | Record declaration/data map |
| Giữ vô hạn vì không biết duration | Schedule thiếu authority | Review/owner, not guessed forever |
| Xóa sớm vì T0 sai | Dùng createdAt thay case closed | Trusted trigger acceptance |
| Xóa record đang hold | Hold chưa propagate tới janitor | Current hold/version gate |
| Hold quá rộng giữ mọi data | Không scoped matter | Periodic scope review |
| Hold lifted nhưng processing vẫn mở rộng | Nhầm preserve với purpose | Purpose restriction tests |
| Data owner tự approve purge | SoD thiếu | Four-eyes/approval scope |
| Technical admin sửa evidence | Same actor controls journal | Independent audit/integrity |
| Partition drop xóa mixed records | Không kiểm series/hold | Partition eligibility tests |
| FK cascade làm mất required record | Không rà dependencies | Retention dependency matrix |
| SQL DELETE success được gọi all erased | Misinterpreted evidence | Per-sink disposition status |
| Old Kafka replay hồi sinh PII | No current lifecycle check | Version/tombstone barrier |
| DLQ giữ raw personal data lâu | Message lifecycle unknown | Broker copy inventory |
| Object delete marker còn old versions | S3 versioning | Version-aware inspection |
| Backup restore mở services quá sớm | Old state flows out | Pre-reopen ledger reconciliation |
| Vendor ACK coi như wipe | No attestation | Contract/state semantics |
| Archive file không đọc được sau nhiều năm | Format/key obsolescence | Preservation format/readability tests |
| Records Manager xem raw data toàn tenant | Overprivileged catalog role | Metadata-only least privilege |
| Auditor nhận full customer dump | Evidence overcollection | Scoped safe audit process |
| Paper scan bỏ lại network share | Scanning creates copy | Device/spool lifecycle map |
| Destruction certificate sai lot | Weak chain of custody | Reconciliation/witness |
| Retention schedule rule không version | Silent policy change | Effective version and audit |
| Exception vĩnh viễn | No expiry/owner | Exception review and alerts |
| Marketing dùng record đang held | Hold confused with legal use | Purpose enforcement |
| Export/redaction chỉ che hình ảnh | PDF hidden text persists | True redaction validation |
| Secrets nằm trong debug logs | Unsafe evidence logging | Structured metadata-only events |
| RAG index stale sau source delete | Missing lineage | Source version and ACL gate |
| CI artifact chứa production PII | Uncontrolled test copies | Synthetic/provenance/retention |
| AI prompt provider được phép đọc lịch sử rộng | Implicit purpose widening | Recipient/tool authorization |
| Cloud region mới ngoài policy | Copy inventory incomplete | Topology/vendor review |
| Classification labels default PUBLIC | Incorrect handling/retention | Owner review and detector QA |
| Record count zero vì RLS deny | Wrong verifier | Authorized positive control |
| Backlog UNKNOWN bị coi 0 | Sensor missing | Monitor discovery health |
| KPI xóa càng nhiều càng tốt | Destructive incentive | Preservation and quality metrics |
| Legal hold notice không tới custodian | Workflow/receipt gap | Hold delivery proof |
| Role bị vô hiệu mà schedule cũ còn active | Ownership drift | Governance recertification |
| Business change không update record series | Outdated file plan | Change review triggers |
| Cleanup job silent error | Retry/disposition journal missing | Reconciliation/incident runbook |
| Multiple purposes one record | One global TTL | Per-purpose/field obligations |
| Copy classification không theo source | Wrong inherited class | Lineage/classification review |
| No independent QA | Test matches same buggy code | Reviewed policy oracle |

### 34.1. Rủi ro bảo toàn và xóa đều nghiêm trọng

Một official record bị xóa trước nghĩa vụ có thể phá accountability; raw contact giữ quá lâu hoặc bị đưa vào vendor có thể vi phạm privacy/security. Records Manager phải cân bằng **preservation and minimization**, không chọn “keep everything” hoặc “delete everything” làm chính sách.

### 34.2. Rủi ro physical và digital liên quan nhau

Một hợp đồng giấy hủy đúng nhưng file scan còn trong SMB share; một database purged nhưng vendor support ticket có attachment. Governance cần **copy inventory + custody + per-sink evidence**.

### 34.3. Không có chứng cứ không đồng nghĩa không có dữ liệu

Một archived bucket hoặc vendor không kiểm được cần report UNKNOWN; không dùng absence of log/event làm bằng chứng không còn record.

## 35. Bộ 100 tình huống kiểm thử Records Manager role

Các test sử dụng **synthetic records, fake legal hold decisions, approved test schedules, isolated DB/broker/object stores, mock vendors và paper manifest giả**. Không cần đưa production PII/secret vào CI, không chạy purge live chỉ để chứng minh policy.

| ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| T01 | Business process mới chưa có record series | Declaration REVIEW |
| T02 | Series đã có nhưng không có Records Manager owner | Ownership gap/escalation |
| T03 | Data Owner và custodian không được phân biệt | RACI review |
| T04 | One person requests and approves purge trái SoD | Authorization DENY |
| T05 | Auditing role cấp raw SELECT toàn khách hàng | Least-privilege FAIL |
| T06 | Source recordRef chứa customer email | Safe reference policy FAIL |
| T07 | SeriesRef không nằm taxonomy hiện hành | Invalid declaration |
| T08 | Không có purposeRef | RESTRICT/REVIEW |
| T09 | Official record vs cache copy được nhận nhầm | Record/copy mapping correction |
| T10 | New physical paper archive không inventory | Custody gap |
| T11 | Case closed event được xác minh | Trusted T0 accepted |
| T12 | Client tự gửi closedAt để kéo dài retention | Untrusted trigger rejected |
| T13 | UpdatedAt sau note edit reset expiry | Governance regression detected |
| T14 | ScheduleRef không được phê duyệt | No destructive action |
| T15 | Schedule version thay không ghi hiệu lực | Change control FAIL |
| T16 | Calendar months bị chuyển thành fixed days | Time-rule regression |
| T17 | Expiry minus epsilon | No early purge |
| T18 | Exactly at cutoff | Correct inclusive/exclusive semantics |
| T19 | After cutoff, no obligations | Eligible for review, not auto deleted |
| T20 | Multiple business obligations on one record | Per-purpose retention check |
| T21 | Legal issues hold scoped to record A | Preserve A |
| T22 | Hold A không áp cho record B | B evaluated normally |
| T23 | Hold authority offline | REVIEW, no assumed NONE |
| T24 | Hold applied after candidate list | Mutation guarded |
| T25 | Hold released but second hold remains | Continue preservation |
| T26 | Release notice duplicate/out of order | Idempotent, versioned workflow |
| T27 | Hold active, marketing consumer reads notes | Purpose DENY |
| T28 | Legal matter closed but no authorized release | No automatic hold lift |
| T29 | Hold notice sent, custodian chưa ACK | Incomplete propagation alarm |
| T30 | Records Manager self-releases legal hold | Role separation DENY |
| T31 | Applicant self-approves disposition | SoD control failure |
| T32 | Approval refers wrong record series | No authorization |
| T33 | Approval expired before execution | Recheck/block |
| T34 | Approval policy version stale | RE-APPROVAL |
| T35 | Disposal request lacks trusted T0 | REVIEW |
| T36 | System schedules purge before approved review | No destructive dispatch |
| T37 | Current sourceVersion differs from candidate | No stale mutation |
| T38 | Hold added concurrently with DELETE | Atomic/version guard |
| T39 | Two cleaners process same candidate | Idempotent/no double side effect |
| T40 | Job crashes after PENDING mark | Resumable journal state |
| T41 | SQL DELETE row success | VERIFIED only for DB scoped method |
| T42 | RLS hides present row from verifier | Not proof of erase |
| T43 | Parent FK cascade deletes preserved child | Test FAIL/change review |
| T44 | Partition contains held and expired records | Cannot blindly drop partition |
| T45 | Read replica still has stale old data | Freshness/version review |
| T46 | Backup contains record after source delete | Backup policy + restore gate |
| T47 | Audit journal holds raw deleted body | Evidence minimization FAIL |
| T48 | Unknown DB copy in another region | PARTIAL inventory |
| T49 | Schedule change affects historical records | Migration impact review |
| T50 | Data subject erasure request overlaps hold | Privacy/legal coordinated outcome |
| T51 | Kafka offset commit | Not all broker bytes erased |
| T52 | Kafka tombstone issued | Compaction/backup not assumed complete |
| T53 | Retry/DLQ retains original contact payload | Independent copy policy |
| T54 | Old event redrive after revoke | Current purpose/version check |
| T55 | RabbitMQ TTL message dead-letters | DLQ lifecycle retained |
| T56 | SQS DeleteMessage successful | No vendor-copy erasure claim |
| T57 | New unapproved consumer group | Recipient review |
| T58 | CDC snapshot exports raw customer fields | Minimization/flow review |
| T59 | Message key contains direct identifier | Classification/handling finding |
| T60 | Async vendor cleanup times out | UNKNOWN/RETRY, not verified |
| T61 | S3 current key returns 404 with old versions | Partial status |
| T62 | Object lock blocks premature delete | Preserve correctly |
| T63 | Archive cold-tier transition | Still retained |
| T64 | Cross-region replica not in copy inventory | Discovery gap |
| T65 | Signed URL shared beyond recipient scope | Access/handling incident |
| T66 | PDF black overlay leaves text layer | Redaction test FAIL |
| T67 | Paper box lot mismatches destruction certificate | Chain-of-custody review |
| T68 | Paper-to-PDF scan leaves network spool | Copy inventory gap |
| T69 | Digital archive file format unreadable | Usability/preservation issue |
| T70 | Hash baseline changed without authorized revision | Integrity investigation |
| T71 | App log contains raw supportNotes | Safe logging FAIL |
| T72 | APM span attribute contains customer email | Observability copy review |
| T73 | SIEM audit search by caseRef lacks permission | Least-privilege gate |
| T74 | CI artifact contains production-derived dump | Provenance/retention finding |
| T75 | Test teardown leaves DB volume | QA copy status PARTIAL |
| T76 | Security audit has separate retention purpose | Do not blanket delete |
| T77 | Metadata-only destruction event | Safe evidence PASS |
| T78 | EvidenceRef maps to person, dashboard public | Restricted-link risk |
| T79 | Audit log says “all erased” after DB delete | Unsupported claim FAIL |
| T80 | Incident ticket auto-attaches raw record | Evidence self-leak FAIL |
| T81 | RAG vector store retains old deleted chunk | Lineage/disposition gap |
| T82 | RAG retriever reads held data for marketing | Purpose DENY |
| T83 | Provider prompt logs have unknown retention | Vendor copy UNKNOWN |
| T84 | BI final aggregate clean but raw staging exists | Source minimization gap |
| T85 | Hash of customerRef treated PUBLIC | Linkability classification review |
| T86 | Vendor returns HTTP 202 on deletion request | ACKNOWLEDGED_NOT_VERIFIED |
| T87 | Vendor backup not covered by attestation | PARTIAL per-sink status |
| T88 | Contract termination missing data return procedure | Exit plan review |
| T89 | New subprocessor/region created | Governance change trigger |
| T90 | External eDiscovery request for all data without scope | Legal/authorization review |
| T91 | Governance inventory 80/100 complete | Report 80% known scope |
| T92 | Discovery connector down, no new records found | PARTIAL, not “all covered” |
| T93 | Hold preservation success increases pending disposal | KPI interpretation correct |
| T94 | Unknown copies metric suppressed to zero | Data-quality alert |
| T95 | One critical premature destruction among 99 PASS tests | Critical gate FAIL |
| T96 | Release approval signed after purge | Retroactive approval rejected |
| T97 | Archived record restored without deletion ledger | Restore gate blocks reopen |
| T98 | Verification under wrong tenant/role returns 404 | UNKNOWN, not erased |
| T99 | Records Manager retires and ownership no longer valid | Ownership recertification |
| T100 | Primary DB clean, DLQ/vendor/backups unknown | Honest overall PARTIAL |

### 35.1. Nhóm test

- **T01–T10:** Role charter, inventory, RACI và classification.
- **T11–T20:** Trusted business trigger, schedule/time semantics, obligations.
- **T21–T30:** Legal hold issue/scope/release and use restriction.
- **T31–T40:** Authorization, SoD, version, concurrency, failure recovery.
- **T41–T50:** PostgreSQL, verification, backups và privacy requests.
- **T51–T60:** Kafka/RabbitMQ/SQS, retry/DLQ, vendor lifecycle.
- **T61–T70:** Object versions, physical custody, archive integrity.
- **T71–T80:** Logging/APM, CI artifacts, safe evidence và audit claims.
- **T81–T90:** RAG/BI/AI, vendor/supplier/contract governance.
- **T91–T100:** KPIs, blind spots, hold safety, honest scope reporting.

### 35.2. Cần positive controls

Nếu test GET không thấy record vì actor thiếu quyền hoặc fixture chưa được seed, không kết luận physical erasure. Verify record presence/visibility bằng **authorized scoped test verifier** trước action, sau đó kiểm outcome và copies theo method.

### 35.3. Tester không được sửa policy để PASS

Nếu một hold test fail, không tắt hold hoặc đổi approved schedule nhằm làm test xanh. Test expected behavior từ reviewed oracle độc lập với implementation.

### 35.4. Test technical và legal/role scenarios khác nhau

Technical integration test có thể xác minh DB version guard; không tự xác minh một legal hold thật là hợp lệ. Phải có **mock legally authorized decision** trong QA, và tổ chức kiểm approval workflow riêng trong governance audit.

### 35.5. Limitations phải vào test report

Một test mock vendor ACK không chứng minh provider thực đã purge; một isolated restore không chứng minh mọi production backups. Báo environment, authority, scope, source/policy version, real vs synthetic, evidence method và UNKNOWN.

## 36. Runbook xử lý sự cố Records Governance

### 36.1. Runbook A — Đội kỹ thuật sắp hủy hồ sơ không có approved schedule

1. Tạm dừng đúng **destructive action** trong phạm vi rủi ro; không shutdown broad system tùy tiện.
2. Xác minh candidate series/source/purpose/owner và file plan.
3. Xác định policyRef/version có hiệu lực hay UNKNOWN.
4. Kiểm hold/current preservation obligations trước bất kỳ thao tác nào.
5. Không dùng duration mặc định vì “trước giờ vẫn vậy”.
6. Xin Records Manager + Data Owner + Legal/Privacy review theo charter.
7. Lập change approval và scope-restricted disposal plan.
8. Test synthetic candidates trước/đúng/sau cutoff, hold và concurrency.
9. Chạy theo custodian quyền phù hợp, thu per-sink evidence.
10. Báo trạng thái REVIEW/BLOCKED/PARTIAL cho những records chưa đủ thẩm quyền.

### 36.2. Runbook B — Hủy nhầm hồ sơ đang legal hold

1. Ngăn further destructive actions liên quan hold scope.
2. Thu approved hold effectiveAt, matterRef, sourceVersion và job decision audit.
3. Kích hoạt Legal/Records/Security incident theo authority; không suy compliance tự động.
4. Đánh giá data integrity và khả năng restoration qua controlled backup, không mở old data công khai.
5. Kiểm hold propagation, stale cache, batch race, wrong-scope predicates.
6. Không thao tác khôi phục/xóa tiếp khi chưa có thẩm quyền và preservation plan.
7. Sửa final hold/version guard ở mutation boundary.
8. Test synthetic hold applied between scan and delete.
9. Reconcile replicas, archives, physical copies và evidence provenance.
10. Ghi ảnh hưởng, unknowns, corrective owner và independent reviewer signoff.

### 36.3. Runbook C — Bộ phận kinh doanh muốn giữ dữ liệu vô thời hạn “để tiện”

1. Xác định chính xác record series và dữ liệu muốn giữ.
2. Yêu cầu **purpose và basis/obligation** cụ thể từ Business/Legal/Privacy.
3. Phân biệt official record và marketing/debug/test copies.
4. Đánh giá khả năng đáp ứng bằng aggregate/minimal evidence thay raw PII.
5. Kiểm classification, access/recipient và hold conditions.
6. Không bật blanket “FOREVER” cho mọi record vì thiếu decision.
7. Nếu exception hợp lệ, tạo approved scope/expiry/reviewer.
8. Cập nhật schedule/version và downstream copies/contracts.
9. Tạo review trigger khi business purpose đổi.
10. Ghi unapproved uses bị hạn, owners và data minimization actions.

### 36.4. Runbook D — Records Manager bị yêu cầu truy raw PII của tất cả tenant

1. Xác nhận task: audit schedule, policy mapping hay case-specific investigation.
2. Kiểm metadata-only view đủ cho mục tiêu không.
3. Phân tích sensitivity, tenant scope, legal/privacy constraints.
4. Từ chối/route broad unscoped SELECT nếu không có thẩm quyền.
5. Nếu cần content, dùng case-scoped approved access, time-bound.
6. Hạn exports, copy/paste, logs/APM và viewer devices.
7. Ghi safe access audit event theo purpose.
8. Dùng synthetic sample cho test/report thông thường.
9. Revoke temporary permissions sau task.
10. Báo evidence method và giới hạn, không đính raw customer list.

### 36.5. Runbook E — Kafka DLQ giữ original PII quá hạn và có người redrive

1. Inventory main/retry/DLQ topics và owners/recipients.
2. Kiểm broker-specific retention/compaction/ACL và replica/mirror destinations.
3. Hạn unapproved redrive; kiểm current sourceVersion/purpose/hold/deletion ledger.
4. Không download full DLQ messages vào incident ticket.
5. Phân biệt ACK/offset với actual broker retention.
6. Sửa producer minimized event + safe error metadata.
7. Thiết kế bounded retry, version-aware consumer và queue cleanup theo policy.
8. Test synthetic poison message/replay after deletion.
9. Ghi per-copy backlog, vendor/backup UNKNOWN nếu có.
10. Nhắc legal/privacy owner về incident/retention assessment theo scope.

### 36.6. Runbook F — Báo “đã xóa” nhưng S3 còn old versions

1. Xác minh exact object/bucket/region/versioning and owner.
2. Phân biệt current key, delete marker, old versions, archive tiers.
3. Kiểm object lock/legal hold/WORM trước delete.
4. Dùng approved scoped provider APIs/permissions để xác minh.
5. Không dùng GET 404 của user role làm proof all versions absent.
6. Kiểm replication, signed URLs và client/vendor downloads.
7. Lập disposition plan theo đúng policy, tránh delete trái preservation.
8. Bổ sung test isolated versioned bucket.
9. Ghi VERIFIED_FOR_SCOPE/PARTIAL/UNKNOWN theo từng copy.
10. Sửa report/exceptions nếu đã công bố unsupported global claim.

### 36.7. Runbook G — Restore làm hồi sinh record đã hết purpose

1. Cách ly restored workload trước API/consumers.
2. Xác định backup time và trusted current lifecycle ledger.
3. Reapply current correction/deletion/hold/consent decisions.
4. Ngăn stale Kafka upserts/notifications từ snapshot cũ.
5. Test synthetic record v19 restored vs current v22 deletion.
6. Kiểm cache/search/RAG/BI downstream rehydration.
7. Không purge DR backup đang phải giữ theo policy.
8. Verify negative read/use tests với correct authorized identities.
9. Controlled reopen sau reviewer approval.
10. Báo active restriction vs physical copies retained theo DR schedule.

### 36.8. Runbook H — Nhà cung cấp gửi certificate of destruction nhưng thiếu scope

1. Kiểm certificate/attestation ref, lot/asset ids, dates và method.
2. Xem covers active copies, backups, subprocessors và data categories nào.
3. Đối chiếu transfer/custody manifest và contract clauses.
4. Không coi một signed PDF là evidence tất cả clients/devices đã xóa.
5. Yêu cầu clarification/per-copy proof qua Vendor Owner/Legal.
6. Kiểm local copies và vendor data return/exit status riêng.
7. Nếu dùng external disposal provider, kiểm approved handling và access.
8. Ghi ACKNOWLEDGED/PARTIAL/UNKNOWN cho phần thiếu.
9. Sửa future contract/evidence requirements.
10. Audit close chỉ khi scope of claim phù hợp evidence.

### 36.9. Runbook I — Hồ sơ giấy thất lạc sau khi scan hoặc chuyển kho

1. Kích hoạt physical custody incident procedure.
2. Xác minh last check-in/check-out, container/boxRef, recipient signatures.
3. Phân tích data classification, subject scope, potential disclosures.
4. Không đưa raw scans vào incident chat làm bằng chứng.
5. Kiểm bản scan, scanner spool, network share, cloud storage và email.
6. Điều tra missing lot/provider transfer chain.
7. Hạn unauthorized access và phục hồi chain-of-custody records.
8. Review secure scanning/print handling, access, retention.
9. Test fake manifest/lot reconciliation.
10. Báo incident impact, known/unknown copies, owner and remediation.

### 36.10. Runbook J — Vendor/BI/AI vẫn dùng hồ sơ đã chuyển retention-only

1. Kiểm business purpose kết thúc và current policy/version.
2. Hạn future unauthorized transfer/retrieval theo authority.
3. Phân biệt record cần **preserve** với processing purposes phải **stop**.
4. Inventory BI staging, RAG chunks, prompts, vendor recipients, logs.
5. Xem actual access/egress evidence, không tự gọi mọi permission gap là confirmed disclosure.
6. Sửa source projection/consumer ACL/recipient contract.
7. Lập per-sink correction/deletion/restriction plan và owners.
8. Test synthetic source ACL/purpose revocation and stale replay.
9. Đánh backup/provider retention/attestation separately.
10. Closure nêu observed vs unknown và không claim all bytes erased.

### 36.11. Mẫu kết luận runbook có trách nhiệm

> Đã tạm dừng luồng hủy không có approved schedule version, xác minh source records và hold authority, và bổ sung final version guard trước mutation. Test synthetic PostgreSQL đã PASS cho selected record series. Một phần DLQ và vendor backup chưa có bằng chứng disposition; các nguồn này ở trạng thái **PARTIAL/UNKNOWN** với owner và review deadline. Không có cơ sở kết luận tất cả historical copies đã bị xóa vật lý.

## 37. Case study: Records Manager trong hệ thống đặt lịch đa tenant

### 37.1. Bối cảnh

Một tổ chức triển khai Spring Boot Booking API, PostgreSQL primary/read replicas, Redis, Kafka outbox/retry/DLQ, object storage cho PDF/CSV, BI warehouse, support RAG, notification SaaS và backups. Dữ liệu có **booking confirmation, support case, invoices, security audit, export jobs và test artifacts**, thuộc tenant A và B.

Nhóm kinh doanh muốn tra cứu lâu; Legal ra hold cho một số giao dịch; Privacy yêu cầu dừng marketing sau revoke; Security giữ audit metadata; Platform quản backup; SaaS vendor có các bản sao. Records Manager cần thiết kế workflow governance, không đơn giản “DELETE FROM bookings WHERE age > N”.

### 37.2. Record series và owners

| Record series | Bằng chứng cần thiết | Owner phối hợp | Copies |
|---|---|---|---|
| BOOKING_CONFIRMATION | Xác nhận giao dịch theo policy | Booking Data Owner | DB, PDF, notification |
| SUPPORT_CASE_RECORD | Case decision/notes được phép | Support Data Owner | SaaS ticket, RAG, search |
| BILLING_EVIDENCE | Transaction/billing evidence | Finance | Invoices, payment partner |
| SECURITY_AUDIT_RECORD | Minimal access/decision metadata | Security | SIEM, backups |
| LEGAL_HOLD_NOTICE | Hold scope/issue/release | Legal + Records | Custodians, hold registry |
| QA_TEST_EVIDENCE | Synthetic test/report refs | QA | CI, object artifacts |

Mỗi series có retention schedule version/trigger/authority riêng, không áp “giữ 30 ngày cho mọi thứ”. Record series không phải một DB table; có thể chứa bản giấy, PDF và event evidence.

### 37.3. Data map cho một booking giả lập

~~~text
recordRef: synthetic-booking-017
tenantRef: synthetic-tenant-a
recordSeries: BOOKING_CONFIRMATION
sourceVersion: 19
trustedEvent: VERIFIED_BOOKING_CLOSED
classification: CUSTOMER_PERSONAL
approvedPurpose: TRANSACTION_ACCOUNTABILITY
authoritativeStore: postgres/booking
officialDocument: object/pdf-confirmation
operationalCopies:
  - kafka/booking-confirmed
  - kafka/booking-dlq
  - redis/booking-summary
  - warehouse/booking-aggregate
externalCopies:
  - vendor/reminder-delivery
preservationCopies:
  - backup/test-dr
~~~

**Không phải mọi copy là official record**, nhưng mọi copy chứa dữ liệu đều phải có classification, purpose, access và lifecycle phù hợp. Những external/device copies chưa quan sát được phải ghi UNKNOWN.

### 37.4. Governance workflow thực hiện disposition

~~~mermaid
sequenceDiagram
    participant RM as Records Manager
    participant DO as Data Owner
    participant L as Legal Hold Authority
    participant P as Platform Custodian
    participant V as Verifier
    participant S as External sinks

    RM->>DO: Propose scoped disposition based on schedule
    DO-->>RM: Confirm purpose, record series, current version
    RM->>L: Require current scoped preservation verdict
    L-->>RM: No hold for approved synthetic case
    RM->>P: Approved schedule and dispositionRef
    P->>P: Final hold, eligibility and version check
    P->>S: Idempotent minimal copy cleanup tasks
    S-->>P: ACK for some, pending for others
    P->>V: Safe metadata and per-sink receipts
    V-->>RM: Verified for DB; vendor/backup pending
    RM->>RM: Record PARTIAL with owner; avoid global erased claim
~~~

### 37.5. Tình huống 1: Data Owner muốn giữ mọi email lâu để chăm sóc khách hàng

Records Manager phân biệt business record phải preserve với **contact cache, support note, marketing list và BI exports**. Ngay cả khi official booking record cần giữ, không có nghĩa giữ full CustomerDTO/log request body hoặc tiếp tục marketing. Kết quả là field/purpose-based retention và purpose restriction.

### 37.6. Tình huống 2: Hold đến sau khi janitor đã scan

Janitor thấy record v19 expired, nhưng Legal áp hold mới trước mutation. Conditional mark phải kiểm current source/hold version, không tạo downstream destructive task. Nếu code DELETE by ID không revalidate, governance control FAIL; Records Manager phối hợp Legal và Platform xử lý race.

### 37.7. Tình huống 3: Retry gửi liên lạc tới thông tin cũ

Source đã sửa contact ở v22, Kafka DLQ còn event v19. Consumer redrive không được gửi reminder theo dữ liệu stale; cần current state/purpose check, đồng thời broker retention của old event là lifecycle riêng. Test synthetic SUPPRESSED_STALE.

### 37.8. Tình huống 4: Object current đã xóa nhưng historical versions còn

GET current key trả 404, nhưng S3-like object store vẫn giữ old versions, replication và backups. Records Manager ghi **VERIFIED_CURRENT_ABSENT**, **OLDER_VERSIONS_PENDING** và **BACKUP_RETAINED_BY_APPROVED_POLICY** theo thực tế, không “ALL_ERASED”.

### 37.9. Tình huống 5: Vendor xác nhận HTTP 202

Fake vendor nhận deletion request. Status đúng là **ACKNOWLEDGED_NOT_VERIFIED**, cần evidence theo hợp đồng cho active store và subprocessors/backups. Nếu không thể kiểm, ghi UNKNOWN có Vendor Owner; không dùng ACK làm certificate all copies gone.

### 37.10. Tình huống 6: RAG chứa note đã sửa

Support source v21 được corrected; vector index vẫn có chunk v19. AI owner phải review lineage, current source ACL/tenant scope và prompt-to-provider. Test synthetic retrieval và fake provider context; answer không chứa marker chưa chứng minh prompt không lộ.

### 37.11. Tình huống 7: Audit cần thông tin, nhưng không cần raw data

Auditor hỏi “bao nhiêu records đã xử lý đúng schedule?”. Records Manager trả aggregate theo series/sink/evidence với metadata-only permissions, không export toàn customer table. Nếu kiểm từng hồ sơ phải có case-scoped authorization và hạn access.

### 37.12. Case study result

~~~json
{
  "caseRef": "booking-records-governance-synthetic",
  "environment": "isolated-integration",
  "filePlan": "REVIEWED_FOR_EXERCISE",
  "retentionSchedules": "TEST_ONLY_POLICIES",
  "holdConcurrencyGuard": "PASS_FOR_TEST_TRANSACTION",
  "sourceVersionCheck": "PASS",
  "brokerReplaySuppression": "PASS_FOR_MOCK_CONSUMER",
  "primaryRecordDisposition": "VERIFIED_FOR_TEST_SCOPE",
  "oldObjectVersions": "RETENTION_PENDING",
  "vendorEvidence": "ACKNOWLEDGED_NOT_VERIFIED",
  "restorePolicyGate": "PASS_IN_ISOLATED_TEST",
  "realProductionCopies": "NOT_ASSESSED",
  "overall": "PARTIAL_WITH_LIMITATIONS",
  "rawPersonalDataInReport": false
}
~~~

### 37.13. Kết quả quản trị quan trọng

Một Records Manager làm tốt không phải người tự xóa được mọi dữ liệu. Chức năng này đảm bảo **mục đích và căn cứ rõ, lịch giữ được duyệt, holds không bị phá, dữ liệu không tiếp tục dùng sai, các bản sao có owner, disposition có thẩm quyền và evidence không vượt scope**. Tổ chức cần chấp nhận status PARTIAL khi broker, backup, vendor hoặc thiết bị tải về không thể xác minh đầy đủ.

## 38. Năm mươi sai lầm phổ biến về Records Manager role

1. **Đồng nhất Records Manager với DBA có quyền hủy mọi database.**
2. **Cho rằng mọi DB row là official record và giữ cùng thời hạn.**
3. **Cho rằng cache/retry/log không cần quản vì không phải official record.**
4. **Lấy thời hạn retention từ cloud defaults thay approved schedule.**
5. **Tự ấn định 30/90/365 ngày như quy định pháp lý phổ quát.**
6. **Đặt T0 bằng createdAt cho mọi loại record.**
7. **Reset retention vì unrelated updatedAt hoặc lần truy cập cuối.**
8. **Không xác định calendar month/timezone/DST/cutoff.**
9. **Không test preservation trước expiry.**
10. **Coi expiry là physical erase đã hoàn tất.**
11. **Records Manager tự quyết legal hold issue/release ngoài authority.**
12. **Coi hold như một boolean không có matter, scope hay effective time.**
13. **Hold một record nhưng giữ cả table/bucket vô thời hạn.**
14. **Sau release hold tự động purge dù còn nghĩa vụ khác.**
15. **Giữ record theo legal hold rồi dùng lại cho marketing/training.**
16. **Nếu hold registry offline thì mặc định không hold.**
17. **Không recheck hold/version ngay tại mutation.**
18. **Requester tự approve destruction request trái SoD.**
19. **Technical executor được sửa toàn bộ audit journal để che lỗi.**
20. **Cấp SELECT raw data của mọi tenant cho RM vì cần governance.**
21. **Không có owner cho record series, source và copies.**
22. **Không inventory source→broker→vendor→backup lineage.**
23. **Gắn classification UNKNOWN thành PUBLIC cho tiện export.**
24. **Coi record class SECRET nghĩa tự giữ lâu hơn PUBLIC.**
25. **Dùng full CustomerDTO làm official record dù chỉ cần vài fields.**
26. **Phủ ô đen PDF và coi đã redacted dù text layer còn.**
27. **Scan hồ sơ giấy rồi quên scanner spool/network share.**
28. **Coi destruction certificate giấy chứng minh email/file copies đã xóa.**
29. **Coi archive tier là destruction.**
30. **Coi PostgreSQL DELETE hoặc RLS 404 là physical erase toàn hệ.**
31. **Coi Kafka offset commit/tombstone là immediate secure erase.**
32. **Coi RabbitMQ ACK hoặc SQS DeleteMessage là đã xóa vendor copies.**
33. **Không quản DLQ, retry, CDC before-images và BI staging.**
34. **Không recheck current state khi old event replay sau correction.**
35. **Không quản S3 previous versions/delete markers và replication.**
36. **Không quản Object Lock/WORM/immutable backup đúng authority.**
37. **Restore old snapshot rồi mở API trước khi reapply current ledger.**
38. **Coi vendor HTTP 200/202 là verified all-copy deletion.**
39. **Không quy định data return/format/custody khi vendor contract kết thúc.**
40. **Không phân loại RAG chunks/embeddings/prompt logs như copies có rủi ro.**
41. **Cho rằng hashed identifier luôn anonymous và thoát retention.**
42. **Dùng dữ liệu production thật làm fixture để kiểm lịch hủy.**
43. **Không quản CI failure screenshots, JUnit XML và container volumes.**
44. **Log full record/personal content vào audit để chứng minh disposal.**
45. **Xóa hoặc sửa historical schedule version làm mất lý do quyết định.**
46. **Scope exclusions/retention exceptions không có owner và expiry.**
47. **Chỉ đo số records đã delete mà không đo premature destruction.**
48. **Đánh dấu UNKNOWN/PARTIAL là PASS vì thiếu quyền kiểm vendor/backup.**
49. **Coi role title là authorization thay vì kiểm exact scope/approval.**
50. **Đồng nhất records governance checklist với bằng chứng compliance thực tế.**

### 38.1. Vì sao “giữ tất cả” không phải mặc định an toàn?

Giữ raw data không cần thiết tăng bề mặt rò rỉ, nghĩa vụ privacy, chi phí và khó kiểm soát recipients. Records Manager phải phân loại official evidence nào cần bảo toàn và data copies nào không còn purpose. Trường hợp retention-only vẫn phải hạn processing.

### 38.2. Vì sao “xóa tất cả” cũng không an toàn?

Một held transaction, security audit theo nghĩa vụ hoặc record có giá trị pháp lý có thể phải giữ; xóa sớm làm mất accountability. Quyết định cần current schedule/hold/other obligations và approver có thẩm quyền, không một janitor time condition đơn giản.

### 38.3. Lỗi nguy hiểm nhất là kết luận vượt evidence

Một database row absent nhưng backup, vendor và clients chưa kiểm thì status toàn bộ phải PARTIAL/UNKNOWN. Records Manager cần **định nghĩa evidence claims theo sink** và chống “all data erased” sai, không chỉ tạo báo cáo trông đầy đủ.

## 39. Hai mươi lăm bài tập thực hành Records Governance

**Bối cảnh chung:** Hệ thống Spring Boot đa tenant quản booking, support, billing, audit; dữ liệu chạy qua PostgreSQL, Kafka, Redis, object storage, logs/APM, BI, RAG, backups và notification vendor. Tất cả fixtures phải **synthetic**, policies về thời hạn/hold đều **giả lập cho bài tập**, không có quyền tự xử lý destructive trong production.

### Bài tập 1 — Viết role charter

Soạn charter cho Records Manager: mục tiêu, scope, quyền hạn, việc được phép, việc không được phép, escalation, evidence và thẩm quyền khác cần tham vấn. Giải thích vì sao metadata governance access không đồng nghĩa raw data access.

### Bài tập 2 — Phân biệt record và operational copy

Cho booking confirmation, DB row, Redis cache, Kafka retry, support note, PDF export, audit event và backup snapshot. Xác định official record, part of record, operational/derived copy và nghĩa vụ lifecycle tương ứng.

### Bài tập 3 — Records taxonomy/File Plan

Thiết kế các record series BOOKING_CONFIRMATION, SUPPORT_CASE, BILLING_EVIDENCE, SECURITY_AUDIT và QA_EVIDENCE. Gắn purpose, owner, custodian, classification và authority; không đưa duration pháp lý không được duyệt.

### Bài tập 4 — RACI có một accountable owner

Lập RACI cho schedule creation, legal hold issue/release, disposition review, technical purge, external vendor attestation và independent verification. Phát hiện chỗ requester có thể tự approve.

### Bài tập 5 — Record declaration event

Viết JSON event từ trusted booking close bao gồm recordRef, seriesRef, sourceVersion, T0, classification, purpose và scheduleRef. Không chứa raw contact notes, token hoặc full DTO.

### Bài tập 6 — Retention schedule

Tạo một schedule **test-only** với event-based T0, calendar month semantics, timezone, cutoff, hold/other obligations và approved disposal review. Giải thích khác fixed 24-hour duration.

### Bài tập 7 — T0 và ngày lịch

Test 31/01 + một tháng, 29/02, DST và local midnight Asia/Ho_Chi_Minh nếu policy liên quan. Dùng Clock.fixed và expected instants được review; không sleep.

### Bài tập 8 — Multiple purpose records

Một customer có booking record, marketing preference và security audit. Thiết kế chính sách theo từng purpose/field thay vì retention dài nhất cho mọi copy hoặc xóa toàn account.

### Bài tập 9 — Legal hold authority

Mô phỏng hold ACTIVE, UNKNOWN, RELEASED và wrong-scope. Xác định kết quả preserve/review/evaluate; không dùng Records Manager role như authority tự ban hành hold.

### Bài tập 10 — Hold race

Janitor SELECT record v19, hold được áp tại v20, rồi janitor cố DELETE. Thiết kế conditional mutation, fail-safe unknown service và assertion không dispatch destructive downstream.

### Bài tập 11 — Approval và segregation of duties

Một user yêu cầu và tự phê duyệt xóa 1.000 records. Xây rule chặn self-approval; mô tả time-bound dual approval hoặc compensating control nếu tổ chức nhỏ.

### Bài tập 12 — SQL metadata schema

Dùng schema ở mục 20, thêm test fixtures cho record series, schedule version, lifecycle state và per-sink disposition. Viết query aggregate backlog theo series/sink không SELECT raw PII.

### Bài tập 13 — Java disposition coordinator

Thiết kế interfaces CurrentRecordsPolicy, HoldAuthority, ApprovalService, Repository, Outbox và Audit. Test schedule invalid, current version changed, hold unknown, unapproved actor và request created but not verified.

### Bài tập 14 — Paper custody

Mô phỏng 20 hộp hồ sơ giả, check-out, transfer và certificate for a 10-box batch. Kiểm missing boxRef, chain-of-custody, scope mismatch và bản scan còn trên spool.

### Bài tập 15 — EDRMS record capture

Thiết kế manifest với docRef, source, signature/checksum, classification, schedule, hold, access policy, retention và archive transfer receipt. Test version change và unauthorized overwrite.

### Bài tập 16 — Kafka/RabbitMQ/SQS

Cho record event đi qua outbox/main/retry/DLQ. Phân biệt ACK, offset, visibility và compaction; test old message replay sau source deletion, không gọi broker cleanup là universal erase.

### Bài tập 17 — Object versions và WORM

Trong isolated bucket, tạo old/new versions, delete marker và object lock giả lập. Kiểm current absence khác old version retention; không bypass preservation lock chỉ để test pass.

### Bài tập 18 — Backup restore

Tạo synthetic snapshot chứa record v19 rồi current deletion v22. Restore trong isolated environment, reapply current ledger và chứng minh stale event không mở API/notification trước gate.

### Bài tập 19 — SaaS/vendor termination

Thiết kế data return/delete checklist cho notification/support vendor với active store, backups, subprocessors, evidence, recipients và contract owner. Fake deletion API trả 202; status phải ACKNOWLEDGED_NOT_VERIFIED.

### Bài tập 20 — Privacy rights phối hợp Records Manager

Người dùng yêu cầu xóa contact, nhưng một official transaction record còn preservation obligation. Mô tả decision workflow Privacy/Legal/Data Owner/Records/Custodian, use restriction và per-sink result.

### Bài tập 21 — AI/RAG và purpose limitation

Một support note được giữ để giải quyết tranh chấp nhưng không được đưa vào general-purpose RAG/training. Test retrieval ACL, sourceVersion và prompt-to-mock-provider; phân biệt preserve và process.

### Bài tập 22 — Metrics và audit evidence

Thiết kế aggregate KPIs cho schedule coverage, hold safety, pending disposition, vendor unknown, restore gate và unsafe evidence. Chỉ dùng low-cardinality labels; nêu cách kiểm collector health.

### Bài tập 23 — Incident roleplay

Chọn một trong ba tình huống: hủy nhầm held record, leak raw PII trong audit journal, hoặc vendor retention chưa xác minh. Viết containment, roles/RACI, decision authority, case-scoped evidence, copy inventory, remediation, limitations.

### Bài tập 24 — Regression plan 100 cases

Chọn tối thiểu 30 trong T01–T100, bắt buộc bao phủ role/SoD, T0/time, hold, DB version, broker/DLQ, paper, object versions, backups, vendor, AI, logging, permission và evidence. Nêu environment, policy version, synthetic fixture, expected status và positive control.

### Bài tập 25 — Governance acceptance memo

Soạn memo trình Records Governance Committee gồm file plan, record series/owners, approved schedule, legal hold workflow, copy inventory, classification/purpose, disposition controls, SQL/Java evidence, test results, unknown suppliers, backlog, reviewers và go/no-go. Không tuyên bố all records erased khi chỉ DB query pass.

### 39.1. Rubric gợi ý

| Tiêu chí | Yêu cầu |
|---|---|
| Role charter | Chính xác quyền, giới hạn và escalation |
| Ownership | Record series, business owner và custodian rõ |
| Authorization | Legal authority, SoD, exact scope/version |
| Policy | Retention T0, calendar, exceptions, hold |
| Minimization | Tránh thu/log/copy raw data thừa |
| Technology | DB, broker, object, backup, vendor constraints |
| Verification | Per-sink method, positive controls |
| Security | Metadata-only dashboards, case-scoped access |
| Incident | Honest confirmed/unknown states |
| Governance | Approved schedule, RACI, change control |
| Quality | Synthetic data, negative tests, audit trail |
| Conclusion | PARTIAL/UNKNOWN khi evidence thiếu |

### 39.2. Các thao tác không được thực hiện trong bài tập

Không truy full production customer data ngoài quyền, không yêu cầu hủy backup/WORM/held records thực, không gửi canary sang endpoint bên ngoài chưa duyệt và không dùng real secrets làm marker. Nếu môi trường thiếu approval/policy, trả **BLOCKED/REVIEW/UNKNOWN**, không nâng quyền hoặc đổi retention chỉ để hoàn thành bài.

## 40. Lộ trình vận hành Records Manager trong tổ chức

Mục tiêu của lộ trình không phải triển khai một phần mềm EDRMS trước rồi mới nghĩ đến chính sách. Hãy bắt đầu bằng **authority, known records, critical flows, hold safety và evidence**, sau đó mở rộng automation.

### 40.1. Giai đoạn 1 — Quy định thẩm quyền và chốt những rủi ro lớn nhất

- Xác định Records Manager charter, Records Governance Committee và legal/privacy/security counterparts.
- Inventory record series trọng yếu, physical archives và official systems of record.
- Chốt schedule owner, legal hold authority và quy trình chặn destructive action khi thiếu thông tin.
- Phân biệt mandatory preservation với over-retention và unauthorized reuse.
- Đăng ký high-risk copies: external vendors, DLQ, backups, logs/APM, data exports, RAG.
- Tạo safe incident/escalation process cho premature destruction và unknown copies.
- Ban hành RACI và SoD cho requester, approver, executor, verifier.
- Chạy synthetic hold/no-hold/unknown-hold negative tests trước automated purge.

**Deliverables:** Role charter, draft file plan, owner register, candidate schedule matrix, hold workflow, critical asset map, initial control gaps.

### 40.2. Giai đoạn 2 — Chính thức hóa lifecycle và tích hợp ứng dụng

- Review/approve retention schedules theo series/purpose và time semantics.
- Tích hợp trusted lifecycle events từ Spring Boot/DB/custodians.
- Thiết kế records declaration, classification, current sourceVersion và safe refs.
- Kết nối legal hold registry tới disposition eligibility gate.
- Thêm conditional DB mutation, outbox-per-sink cleanup và idempotent retries.
- Cập nhật policy mapping cho Kafka retry/DLQ, object versions, cloud backups, SaaS copies.
- Thiết kế metadata-only audit/evidence và independent verification process.
- Dùng synthetic fixtures để test T0, cutoff, hold race, restore reappearance và per-sink statuses.
- Train Records Custodians/Data Owners và cải thiện physical custody.

**Deliverables:** Approved schedule versions, validated policy engine, test suites, disposition journal, scoped reports, vendor evidence contract.

### 40.3. Giai đoạn 3 — Đo và liên tục cải thiện

- Đo classification, schedule, owner và purpose coverage trên known inventory với denominator rõ.
- Kiểm legal hold delivery/ack và applied controls ở critical sources.
- Theo dõi UNKNOWN/PARTIAL copies theo owner/age và approved escalation.
- Kiểm source/copy lifecycle drift khi thêm product, schema, vendor, broker hoặc AI pipeline.
- Rehearse backup restore gate và paper custody/disposition certificates.
- Thực hiện independent audit sampling và kiểm hiệu quả SoD.
- Review artifacts retention của chính governance/audit/testing systems.
- Thường xuyên kiểm false claim “all erased” từ single-sink events.

**Deliverables:** Governance dashboard với limits, risk-based backlog, evidence quality reviews, corrective-action log, updated file plan/retention schedule.

### 40.4. Governance meeting cần quyết định điều gì?

Một buổi review hiệu quả nên có:
1. Các record series/purpose/schedule mới cần approval.
2. Holds/records đang UNKNOWN và preservation risks.
3. Các trường hợp đề nghị destruction/transfer ngoài pattern.
4. New copies/vendors/regions/AI sinks chưa có data map.
5. Premature deletion hoặc use after expiry findings.
6. Backlog PENDING/FAILED/UNKNOWN per sink, owner và deadline.
7. Changes to approved time semantics hoặc file plan.
8. Auditor findings/corrective actions and evidence gaps.

Không dùng buổi họp để đọc raw hồ sơ khách hàng không liên quan; xem safe metadata và approved restricted case links nếu cần.

### 40.5. Tài liệu nào cần version và review định kỳ?

| Artifact | Owner điển hình | Trigger rà soát |
|---|---|---|
| Role charter/RACI | Governance lead | Org restructure/SoD concern |
| File plan/series taxonomy | Records Manager | New business process |
| Classification scheme | Data Owner/Security | New data class/incident |
| Purpose and recipient register | Business/Privacy | New sharing/AI/provider |
| Retention schedule | Records/Legal | New obligation/contract |
| Legal hold procedure | Legal + Records | New case/hold-system change |
| Disposition runbooks | Custodian + Records | Storage/queue/backup change |
| Vendor data schedule | Vendor Owner/Legal | Renewal/subprocessor/termination |
| Evidence handling policy | Security/Records | New audit sink/access risk |
| Restore/DR governance | Platform + Records | New backup/region architecture |
| QA/CI data handling policy | QA/Security | New runner/fixture/archive |

### 40.6. Định nghĩa DONE của một hoạt động governance

Một đề nghị disposition chỉ có thể **closed for scope** nếu:
- Series và schedule có authority/current version.
- Business trigger và preservation/hold check hợp lệ.
- Actor/approver/executor có quyền đúng.
- Các sink trong phạm vi đã biết được lập plan và kết quả.
- Evidence có thời gian, method, signer/reviewer phù hợp.
- Partial/unknown copies có owner và kế hoạch review, không bị lờ đi.
- Báo cáo tránh overclaim deletion/retention compliance toàn hệ.

Đây là governance process quality, không phải lời cam kết không thể có data loss hoặc rò rỉ trong hệ thống.

## 41. Checklist nghiệm thu Records Manager role

Một checklist không thay legal approval hoặc independent audit. Ghi **PASS_FOR_SCOPE, REVIEW_REQUIRED, BLOCKED, PARTIAL, UNKNOWN**, kèm policy version, snapshot, identity và method theo nơi được kiểm.

### 41.1. Charter, ownership, policy

- [ ] Records Manager có charter, objective, quyền và giới hạn rõ.
- [ ] RACI phân biệt Records Manager, Data Owner, Legal/Privacy, Security và Custodian.
- [ ] Requester, approver, executor, verifier có SoD theo charter.
- [ ] Có quy trình emergency access và post-event independent review.
- [ ] File plan/records taxonomy có version và approver.
- [ ] Mọi critical record series có owner, source system và custodians.
- [ ] Classification/purpose/recipient registry liên kết records inventory.
- [ ] Có quy trình record declaration/trusted source event.
- [ ] Records Manager không mặc định có raw PII read-all permission.
- [ ] Không mặc định mọi DB row hoặc cache key là official record.
- [ ] Exclusions và exceptions có reason, approver, expiry và review.
- [ ] New record series/AI/vendor/region là trigger governance change review.

### 41.2. Record capture và data minimization

- [ ] Official record có content/context/structure để hiểu và sử dụng đúng.
- [ ] RecordRef/sourceVersion/seriesRef/purposeRef được lưu an toàn.
- [ ] Trusted T0 không lấy từ client timestamp không xác minh.
- [ ] Classification label và owner còn current với schema/purpose.
- [ ] Record declaration không nhân full CustomerDTO khi không cần.
- [ ] Field/record scope và tenant segregation được review.
- [ ] Working drafts, exports, temporary copies có lifecycle riêng.
- [ ] EDRMS/DMS/versioning có access/custody/integrity controls.
- [ ] Scanned PDFs được xét OCR/text layer/metadata và spool copies.
- [ ] Restricted redaction xóa đúng bytes/metadata ngoài quyền.
- [ ] Paper media có box/lot manifest và chain of custody.
- [ ] Business record và audit evidence có retention/purpose phân biệt.

### 41.3. Retention schedule và T0

- [ ] ScheduleRef/version có approval, effectiveAt, series và owner.
- [ ] Retention trigger dựa business event có provenance.
- [ ] Fixed duration khác calendar period được định nghĩa theo policy.
- [ ] Timezone, cutoff, leap/DST/precision được test nếu liên quan.
- [ ] Before-expiry tests bảo toàn record đúng hạn.
- [ ] After-expiry tests chặn use ngoài purpose và xử lý theo approved window.
- [ ] Unrelated update không tự reset T0.
- [ ] Case reopen/correction/termination có transition semantics.
- [ ] Nhiều obligations trên một record không bị quy thành một TTL mù.
- [ ] Schedule change migration có impact review/history.
- [ ] UNKNOWN schedule/T0 dẫn tới safe REVIEW, không guessed DELETE.
- [ ] Retention-only record không được dùng tự do cho marketing/AI.

### 41.4. Legal hold và preservation

- [ ] Hold authority có delegation/approval process rõ.
- [ ] Hold có matterRef, scope, effective/release dates và recipients/custodians.
- [ ] Hold notice delivery/ACK/implementation evidence được kiểm.
- [ ] Hold ACTIVE ngăn destructive cleanup trong exact scope.
- [ ] Hold UNKNOWN không bị coi NONE vì service lỗi.
- [ ] Wrong-scope hold không chặn cả hệ vô thời hạn.
- [ ] Multiple overlapping holds/obligations được re-evaluate.
- [ ] Hold released chỉ bởi authority và event version hợp lệ.
- [ ] Legal hold và permission to process được tách.
- [ ] Mutation/cleanup guard rechecks current hold/sourceVersion.
- [ ] Test concurrent hold apply vs janitor mutation.
- [ ] Backup/WORM/paper preservation giữ đúng khi hold có hiệu lực.

### 41.5. Disposition, authorization và evidence

- [ ] Disposition request có recordScope, series, requester, schedule version.
- [ ] Reviewer/approver kiểm exact scope, self-approval bị chặn nếu cần.
- [ ] Custodian execute theo workload permission tối thiểu.
- [ ] Job mark PENDING không bị coi ERASED.
- [ ] Conditional mutation kiểm current source/version/eligibility.
- [ ] Outbox/retry/idempotency/reconciliation có negative tests.
- [ ] Foreign keys/partitions/dependencies không xóa nhầm records cần giữ.
- [ ] Verification dùng đúng role/method và có positive control.
- [ ] Row 404 do RLS không bị coi physical erasure.
- [ ] Disposition journal metadata-only có integrity/access/retention.
- [ ] Evidence claims giới hạn từng sink và time/method.
- [ ] UNKNOWN/PARTIAL/FAILED tasks có owner/remediation.
- [ ] Certificate paper/media disposal gắn exact lot/chain-of-custody.
- [ ] Không có retroactive approval để hợp thức hóa purge sai.

### 41.6. Database, brokers, logs, copies và restore

- [ ] DB primary/read replicas/CDC và physical backup mapped.
- [ ] Kafka main/retry/DLQ, RabbitMQ/SQS semantics được phân biệt.
- [ ] Offset/ACK/tombstone không bị coi all-copy erase.
- [ ] Old event replay bị chặn nếu current purpose/version đã đổi.
- [ ] Redis/cache/CDN/search/RAG có classification/retention owner.
- [ ] BI/export staging raw data được hạn tối thiểu và inventory.
- [ ] Logs/APM/metrics/tickets không chứa raw content/secret không cần.
- [ ] Object store current/old versions/delete markers/replicas được xét.
- [ ] Archive/cold tier không được ghi DELETED.
- [ ] Backup/DR retention và IAM có approved owner.
- [ ] Restore isolation, current ledger reconciliation và pre-reopen gate được test.
- [ ] Immutability/WORM/hold không bị bypass vì cleanup KPI.
- [ ] CI/test/preview screenshots/volumes có cleanup và provenance.
- [ ] AI/RAG chunks/embeddings/prompts/provider logs được inventory.
- [ ] Paper scan và physical custody không tạo copies vô chủ.

### 41.7. Vendors, privacy và audit

- [ ] Vendor contracts có data categories, purpose/recipients/subprocessors.
- [ ] Data return/delete, termination, backup limitations được mô tả.
- [ ] Vendor ACK và verified disposition không bị đồng nhất.
- [ ] External UNKNOWN copies có owner và review.
- [ ] Privacy rights được phối hợp Data Owner/Legal/Records và technical teams.
- [ ] Preservation obligations không bị dùng làm lý do tái xử lý marketing.
- [ ] Independent audit có metadata/approval/evidence đủ mà không đòi raw dump.
- [ ] Metrics có denominator/scope/snapshot/owner/limitations.
- [ ] Hold safety và premature destruction được ưu tiên hơn throughput deletion.
- [ ] Training cho custodians/owners có review và effectiveness test.
- [ ] Policy change có version, migration impact và review.
- [ ] High-risk findings không bị che bởi pass percentage.
- [ ] Report không hứa “zero leak” hoặc “all erased” khi thiếu evidence.

### 41.8. Kiểm thử, rollout và accountability

- [ ] Synthetic fixtures là mặc định cho unit/integration/DR rehearsals.
- [ ] Có test cho T01–T100 theo risk và known environment scope.
- [ ] Cần cases hold ACTIVE/UNKNOWN, SoD, sourceVersion, broker replay và vendor ACK.
- [ ] Positive control xác nhận record có tồn tại trước negative absence assertion.
- [ ] Không purge production backups, held records hoặc external storage ngoài quyền.
- [ ] Security events không chép raw payload vào common metric/alert/CI report.
- [ ] Monitoring collector/connector health được test; missing data không là PASS.
- [ ] Findings có owner, severity, risk, deadline theo approved policy.
- [ ] Scope và limits được ghi cho mỗi VERIFIED_FOR_SCOPE evidence.
- [ ] Content QA, pháp lý review và publish approvals tách khỏi việc hoàn thành bản thảo.
- [ ] Sau deployment có change-triggered revalidation, periodic recertification.
- [ ] Worker/tool thực hiện đúng file/role scope đã được giao.

**Ghi nhớ:** **Records Manager** là vai trò **quản trị hồ sơ và evidence xuyên suốt vòng đời**, không phải một tài khoản DBA có quyền đọc/xóa mọi bản ghi. Người này đảm bảo **record series và file plan có nghĩa, lịch retention có thẩm quyền, T0 đáng tin, data classification/purpose rõ, legal holds được áp đúng scope, disposition có phê duyệt và kiểm soát SoD, bản sao được inventory và kết quả xác minh trung thực**. Phải phối hợp Data Owner, Legal/Privacy, Security, kỹ thuật, auditor và vendor. Một **SQL DELETE, Kafka ACK, S3 404, giấy chứng nhận hủy hộp tài liệu hoặc vendor HTTP 200** chỉ có thể là evidence cho bước và phạm vi nhất định, **không chứng minh mọi bản sao đã bị xóa**. Khi nơi lưu trữ, backup, DLQ, AI hoặc external recipient chưa thể quan sát, hãy ghi **PARTIAL/UNKNOWN có owner và phương án review**, không đưa ra lời cam kết vượt bằng chứng. Quản trị hồ sơ đúng nghĩa vừa bảo toàn những gì có căn cứ phải giữ, vừa tối thiểu hóa và hạn chế xử lý phần dữ liệu không còn mục đích hợp lệ.
