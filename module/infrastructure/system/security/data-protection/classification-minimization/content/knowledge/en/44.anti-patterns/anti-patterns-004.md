# Không có data owner: anti-pattern khiến phân loại và tối thiểu hóa dữ liệu mất người chịu trách nhiệm

**Không có data owner** (*ownerless data*, *orphaned data asset*) là một **anti-pattern quản trị dữ liệu** xảy ra khi tổ chức thu thập, tạo, xử lý, lưu, chia sẻ hoặc sao chép dữ liệu nhưng **không có chủ thể có thẩm quyền rõ ràng chịu trách nhiệm về quyết định nghiệp vụ và vòng đời của dữ liệu đó**. Hệ thống vẫn có thể có lập trình viên, DBA, tài khoản cloud, người tạo bảng hoặc người “đang sử dụng”; những người này không tự động là **data owner** đủ quyền phê duyệt mục đích, phân loại, phạm vi chia sẻ, thời hạn lưu và xử lý dữ liệu sau khi hết nhu cầu.

Bài thuộc chương **Anti-pattern** của dịch vụ `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`: thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ; thực hành masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trên toàn bộ vòng đời. Thiếu data owner khiến **những điểm quyết định này bị bỏ trống hoặc bị người không có thẩm quyền quyết định thay**, dù các biện pháp mã hóa, phân quyền và backup có thể đang hoạt động.

> **Luận điểm cốt lõi:** Không thể tuyên bố dữ liệu được tối thiểu hóa hoặc được giữ/chia sẻ có căn cứ chỉ bằng việc “có bảng, có nhãn, có encryption”. Phải biết **ai có quyền xác định mục đích, nhu cầu tối thiểu, người nhận, thời hạn, hold và ngoại lệ**, ai thực thi kỹ thuật, ai kiểm chứng, và **điều gì xảy ra khi owner vắng mặt hoặc không còn hợp lệ**. Ownerless data là **trạng thái quản trị cần xử lý**, không phải lý do mặc định gắn `PUBLIC`, cho phép mọi export hay xóa mọi bản sao.

**Mục tiêu học tập:** Người học nhận diện dữ liệu vô chủ/owner giả/owner quá rộng/owner hết hiệu lực; phân biệt data owner, business owner, data steward, custodian, system owner, privacy/legal và security; lập inventory/lineage và ownership matrix; thiết kế quy trình chỉ định owner, phê duyệt, chuyển giao, escalation và RACI; xây fail-safe decision khi owner chưa rõ; quản trị purpose, field-level classification, access/masking, retention/hold, deletion/restore và copies; áp dụng policy-as-code, PostgreSQL registry, Java/Spring Boot pseudocode, JSON evidence, Mermaid; vận hành KPI, negative tests, runbook và case study.

**Phạm vi và giới hạn:** Các loại nhãn `PUBLIC`/`INTERNAL`/`CONFIDENTIAL`/`RESTRICTED`, tổ chức, ID, schema và quy trình trong bài chỉ là **minh họa**. Vai trò “data owner” ở đây là **accountability trong governance của một tổ chức**, không tự đồng nhất với khái niệm **controller/processor** theo một luật bảo vệ dữ liệu cụ thể. Không tự đặt retention period, legal basis, hold hoặc thông báo sự cố cho mọi nơi; phải xác minh luật, hợp đồng, policy và authorities áp dụng. Mẫu code là thiết kế tham khảo, chưa phải security implementation production và không thuộc vòng Content QA chuyên môn STEP 6.

## 1. Bản chất của anti-pattern “Không có data owner”

Một dữ liệu trở thành **ownerless** khi **không có đầu mối có quyền quyết định và chịu trách nhiệm theo đúng scope**:

- Một bảng `customer_profile` được tạo nhiều năm trước, service owner đã chuyển công tác.
- Warehouse có dataset `raw_orders_archive` từ ETL cũ; không biết business purpose nào còn cần.
- Object storage có `orders_backup_legacy.zip`, bucket owner là tài khoản kỹ thuật chung, không có data/retention owner.
- Kafka topic chứa raw contact do nhiều service publish, consumer nào cũng nói “producer chịu trách nhiệm”.
- Analytics vendor lưu bản export sau khi dự án kết thúc; contract owner và data recipient owner không rõ.
- Một AI vector index từ support notes được tạo để thử nghiệm, nhóm phát triển giải tán, không có người chịu trách nhiệm derived data.
- Một luật `retention=forever` do script cũ đặt mà không có records owner/authority.
- Một owner có tên trong spreadsheet nhưng đã offboard, không có delegate/successor.
- Hai đội cùng gắn tên mình nhưng **không đội nào có quyền quyết định cuối** về raw share/delete.
- Chủ doanh nghiệp nói data thuộc Engineering, Engineering cho rằng Finance là owner, Finance chỉ nhận bản báo cáo đã tổng hợp.

**Dấu hiệu đặc trưng:** Khi hỏi “ai phê duyệt cho collection/processing/export/retention mới?”, câu trả lời là “không rõ”, “người làm hệ thống trước đây”, “chỉ cần security approve”, “chủ bucket” hoặc “đội nào cũng có quyền”. Đó là rủi ro về **quyền quyết định**, không đơn thuần thiếu cột `owner_email`.

## 2. Vì sao đây là anti-pattern đặc biệt nguy hiểm cho data minimization?

Tối thiểu hóa yêu cầu trả lời **dữ liệu nào cần cho mục đích nào**, có thể thay bằng dữ liệu ít chi tiết hơn không, ai còn cần và khi nào dừng xử lý. Không có owner thì:

1. **Không ai chứng minh necessity** của field mới, nên product thu dữ liệu “để dành”.
2. **Không ai xét purpose change**, nên dữ liệu giao hàng bị reuse cho AI/marketing không qua review.
3. **Không ai phê duyệt data category/label**, hệ thống hạ nhãn vì không rõ.
4. **Không ai chịu trách nhiệm giới hạn recipients**, mỗi team xuất full entity cho tiện tích hợp.
5. **Không ai quyết định record-type retention**, phone và invoice cùng bị giữ hoặc xóa bừa.
6. **Không ai rà legal/security hold**, cleanup có thể phá chứng cứ hoặc giữ vô hạn.
7. **Không ai theo dõi secondary copies**, warehouse, log, backup, CI, SaaS tích lũy dữ liệu.
8. **Không ai chịu trách nhiệm khi stale snapshot replay**, raw contact đã xóa có thể hồi sinh.
9. **Không ai duyệt declassification**, developer quyết định `RESTRICTED` → `INTERNAL` để hết cảnh báo.
10. **Không ai nhận finding**, DLP/monitoring báo nhưng ticket chuyển qua lại vô hạn.
11. **Không ai ký duyệt ngoại lệ**, JIT raw access biến thành quyền vĩnh viễn.
12. **Không ai xác nhận thực tế đã sửa**, status “done” chỉ phản ánh PR merge chứ không phải data-plane behavior.

**Hệ quả không chỉ là tăng rủi ro rò rỉ.** Ownerless data còn tạo **chi phí lưu trữ, dữ liệu thừa, debt trong hợp đồng và vận hành, audit gaps và khả năng phục hồi bị hiểu sai**. Xử lý bằng cách xóa hết không phải minimization đúng, vì có thể phá dữ liệu cần cho nghĩa vụ hoặc DR.

## 3. Phân biệt “data owner” với những vai trò thường bị nhầm

| Vai trò | Trả lời câu hỏi gì? | Ví dụ trách nhiệm | Không tự có quyền |
| --- | --- | --- | --- |
| **Data owner** | Dữ liệu này phục vụ mục đích nào, ai được dùng, trách nhiệm quản trị thuộc ai? | Chịu trách nhiệm về category/necessity decisions, chia sẻ/retention trong authority được phân cấp; chỉ định steward. | Truy cập plaintext mọi record, bỏ luật hoặc tự cấp IAM root. |
| **Business/process owner** | Quy trình/giá trị nghiệp vụ nào cần dữ liệu? | Chứng minh use case, outcomes và nhu cầu xử lý. | Tự thay privacy/legal requirements hoặc declassify mọi field. |
| **Data steward** | Metadata, chất lượng, glossary, lineage và review được quản lý thế nào? | Duy trì catalog, kiểm ownership và đề xuất category/purpose. | Tự approve high-risk exception vượt ủy quyền. |
| **Data custodian/platform** | Dữ liệu được lưu, backup, mã hóa và kiểm soát kỹ thuật ra sao? | IAM/DB/network/KMS/retention jobs, vận hành PEP. | Quyết định business purpose chỉ vì có admin access. |
| **System/service owner** | Ứng dụng/infra chạy tốt và thay đổi được quản lý thế nào? | Uptime, deployments, technical contacts, schema migration. | Đại diện data owner cho mọi source/consumer không có authority. |
| **Security/IAM owner** | Kiểm soát confidentiality, access, keys và risk được thực thi thế nào? | Threat model, least privilege, negative access tests. | Tự tuyên bố mục đích kinh doanh hoặc lawful retention. |
| **Privacy/legal/records** | Căn cứ xử lý, retention/holds/rights/contract obligations nào áp dụng? | Policy review, legal hold authority, external transfer constraints. | Tự đảm bảo PEP production đã thực thi. |
| **Vendor/contract owner** | Bên thứ ba được nhận/sử dụng/giữ dữ liệu theo hợp đồng nào? | DPA/processor, subprocessor, offboarding and attestations. | Tự coi vendor cert là proof mọi offline copy đã xóa. |
| **Data consumer** | Cần những trường nào để làm gì? | Đề xuất purpose, field projection và query scope. | Mở rộng raw export chỉ vì có quyền đọc. |
| **Auditor/assurance** | Quyết định và kiểm soát có evidence không? | Independent review, test coverage, residual risks. | Truy cập full production backups chỉ để lấy ảnh minh chứng. |

**Data owner là trách nhiệm và quyền phê duyệt trong phạm vi được ủy quyền**, không phải người có mọi kỹ thuật quyền. Một tổ chức có thể đặt một **domain owner** cùng nhiều **delegated field/record stewards**; quan trọng là **không mơ hồ ai là accountable approver cho loại quyết định nào**.

## 4. Owner không nhất thiết là một cá nhân cố định, nhưng phải có trách nhiệm được xác nhận

Các mô hình ownership hợp lý:

| Mô hình | Khi phù hợp | Điều kiện cần |
| --- | --- | --- |
| **Single accountable owner per data product** | Dataset có một domain rõ. | Named role/active assignee, delegate và escalation. |
| **Domain ownership + field-level delegate** | Orders gồm contact, invoice, fraud signals. | Mỗi category có approval authority/decision rights, không mâu thuẫn. |
| **Joint oversight** | Nhiều đơn vị có nghĩa vụ hợp pháp độc lập. | RACI/arbiter cho từng hành động, tách approvals bắt buộc. |
| **Stewardship committee** | Cross-domain dataset cần quyết định phối hợp. | Quorum/decision recording, hiệu lực rõ, không “ai cũng ký”. |
| **Temporary accountable custodian** | Asset orphaned chờ phân công. | Chỉ làm containment/inventory theo authority; chưa cho phép mở rộng purpose. |
| **External shared data** | Nhiều controller/processors/recipients. | Vai trò hợp đồng và nội bộ rõ, decision rights không tự được đồng nhất. |

**Không ép một email cố định vào mọi bảng**. Nên ánh xạ `asset / field_category / purpose / action` → **đơn vị accountable**, **người đang đảm nhiệm**, **ủy quyền**, **escalation** và **thời hạn xác nhận**. Cơ chế owner change, khi nghỉ việc hoặc tái cơ cấu, quan trọng không kém owner ban đầu.

## 5. “Có owner trên catalog” chưa chắc owner thật

Các kiểu **owner giả** phổ biến:

- **Placeholder owner:** `admin@company`, `team@unknown` hoặc bot service account.
- **Deactivated identity:** chủ cũ nghỉ việc, mailbox vẫn còn trong tag.
- **Nominal owner:** tên lãnh đạo ký lần đầu nhưng không nhận thông báo hoặc không biết hệ đang lưu gì.
- **Technical ownership mistaken:** chỉ có cloud resource owner, không có business/legal decision owner.
- **Circular ownership:** A chỉ B, B chỉ C, C chỉ A; không có final accountable authority.
- **Contradictory approvals:** Finance approve delete, Support approve retain cùng record vì scope không rõ.
- **Self-approval:** developer đề xuất, approve và verify downgrade vì deadline.
- **Unbounded “all data” owner:** một nhóm được gán toàn enterprise không có khả năng phân biệt categories/purposes.
- **Stale ownership:** chưa review sau schema/new vendor/region/tenant split.
- **Coverage illusion:** tất cả primary tables có owner nhưng PDFs, DLQ, backups, logs và SaaS không có.

Vì vậy không đủ kiểm `owner_ref IS NOT NULL`. Cần **identity active, authority scoped, delegation valid, approval evidence, review window, conflict-free decision rights và copy coverage**.

## 6. Data owner trong các quyết định phân loại và nhãn nhạy cảm

Một nhãn dữ liệu có thể được tạo bởi scanner, user, contract hoặc rule. **Data owner/steward** có nhiệm vụ giúp duyệt **ngữ nghĩa và phạm vi**, trong khi security/privacy/records tham gia theo risk và authority.

| Trường hợp | Quyết định cần owner hoặc nguồn thẩm quyền | Rủi ro thiếu owner |
| --- | --- | --- |
| Field mới `delivery_phone` | Category Personal Contact, purpose fulfillment, raw/masked consumers. | Gắn INTERNAL chung rồi phát raw cho BI. |
| `customer_note` dạng free text | Scope, classification candidates, parser coverage. | Lưu secrets/PII nhưng chỉ định nghĩa “notes”. |
| `invoice_ref`, `amount_minor` | Financial Record category, business owner và retention interplay. | Xóa invoice hoặc giữ mọi field vô hạn. |
| `auth_debug_token` | Credential handling/secrets owner. | Log/vault copies không có người nhận incident. |
| Data label `RESTRICTED` ↔ `INTERNAL` | Reclassification authority, downstream rights test. | “Hạ nhãn” để giảm alert mà không có chứng cứ. |
| Vendor-supplied `PUBLIC` | Trusted provenance/contract review. | Client tự hạ label để export. |
| Mixed PDF/Excel document | Bundle floor, embedded fields/OCR/hidden sheets. | Chỉ xem filename/tag, bỏ lộ attachments. |
| Derived embedding/AI summary | Source lineage, inference risk và purpose. | “Vector không đọc được” nên coi Public. |

**Owner không phải người tự tay đọc mọi record nhạy cảm**: có thể dùng schema/lineage, synthetic tests, bounded review và restricted evidence. Không bắt buộc đưa raw PII vào catalog để lấy ý kiến.

## 7. Data owner trong purpose và necessity assessment

Mỗi field hoặc copy cần có **decision dựa mục đích**, không chỉ nhãn. Khi không có owner, producer thường chọn “lưu tất cả phòng khi cần”.

Ví dụ phương pháp xác định dữ liệu tối thiểu:

| Purpose | Data cần cân nhắc | Data thường không cần | Câu hỏi owner phải ký |
| --- | --- | --- | --- |
| `SHIPMENT_FULFILLMENT` | Order ref, address/contact chỉ cho shipment active. | Full support history, password, generic marketing profile. | Cần raw contact ở bước nào, ai xem, ngừng lúc nào? |
| `MONTHLY_SALES_REPORTING` | Amount, currency, period, record ref khi cần. | Raw phone/address/support notes. | Có thể dùng aggregate thay raw rows không? |
| `SUPPORT_CASE_HANDLING` | Case status, assigned order, masked contact hint. | Raw contact tất cả tenant. | Ai được xem raw tạm thời và có alternate ít data không? |
| `REFUND_PROCESSING` | Payment transaction refs, amount, refund status. | Shipment address ngoài điều tra hợp lệ. | Dữ liệu nào đủ đối soát, retention nào thuộc finance? |
| `SECURITY_INVESTIGATION` | Metadata event/actor/asset refs, selected evidence. | Routine full request body. | Có case authority/hold và bounded raw access không? |
| `TEST_REGRESSION` | Synthetic fixtures tái hiện schema/edge cases. | Production DB dumps và live secrets. | Synthetic có đáp ứng test, ai approve ngoại lệ prod-derived? |

**Kết quả đánh giá owner** nên lưu: `purpose_ref`, `field_path`, category, necessity rationale, lower-data alternatives, actor/action/tenant/recipient/time, retention policy ref, approval version và effective tests. Một request nhận `APPROVED` không có owner hợp lệ phải bị coi là **incomplete approval**, không mặc định permit.

## 8. Data owner trong retention, legal hold và xóa dữ liệu

Anti-pattern thường bộc lộ khi hỏi “dữ liệu này được xóa chưa?”. Không ai biết thì có hai phản ứng đều sai: **giữ vô hạn** hoặc **xóa ngay để giảm chi phí**.

- **Retention owner** cần đối chiếu record type, purpose/authority, trigger và source-to-copy mapping.
- **Records/legal owner** xác nhận hold/obligations trong jurisdiction/contract liên quan.
- **Data owner** chịu trách nhiệm xác định business need và phối hợp decision, không được override lawful hold.
- **Technical custodian** triển khai delete/restrict theo target/version, không tự diễn giải authority.
- **Independent assurance** chứng minh `REQUESTED`, `APPLIED` và `VERIFIED_IN_SCOPE` khác nhau.
- **Backup/DR owner** giữ khả năng recovery đúng căn cứ, đồng thời áp current restrictions khi restore.
- **Vendor/recipient owner** theo dõi third-party copies, deletion/return/attestations và giới hạn quan sát.
- **Data steward** cập nhật map/lineage để một quyết định không chỉ dừng tại primary.

### Một order có nhiều hạn giữ

`invoice_ref` và amount có thể cần giữ theo record-keeping policy; `delivery_phone` có thể hết purpose shipping sớm hơn. Nếu không có owner, script `DELETE FROM orders WHERE closed_at <...` có thể xóa cả invoice; hoặc để `retention=forever` có thể giữ raw contact mãi. **Cần quyết định theo field/record type và scope đã được duyệt**.

**Thiếu owner không tự làm mất hiệu lực legal hold hay current deletion ledger**. Nếu cần bảo toàn evidence trong thời gian xác định owner, phải theo **authority hiện có** và review có hạn, không gắn hold vô thời hạn do thiếu người phụ trách.

## 9. Data owner trong quyền truy cập, masking và xuất dữ liệu

Một người có role DBA, platform admin hoặc Finance không tự được cấp **quyền raw read/export** do thiếu data owner để từ chối. Quyền cần xét:

1. **Identity/workload** đáng tin, không lấy client-supplied `owner=true`.
2. **Purpose đã được approved**, có owner và processing activity cụ thể.
3. **Field/record/tenant scope** và sensitivity/category của source.
4. **Recipient và environment** được cho phép, kể cả third-party/region.
5. **Action**: VIEW_MASKED, VIEW_RAW, EXPORT, SHARE, DECRYPT, RESTORE, DELETE khác nhau.
6. **Time/JIT/exception** theo approver đúng thẩm quyền.
7. **Effective PEP** tại DB/API/serializer/broker/object store/IAM.
8. **Evidence** có scope, outcome và version, không ghi raw data.
9. **Copy lifecycle** nếu action tạo file/export/attachment.
10. **Deny/degraded behavior** khi owner/authority không xác định, với lộ trình tìm owner.

**RLS chỉ hạn chế rows, không tự che columns**. Support thấy đúng row theo tenant vẫn có thể lấy raw phone qua API/CSV nếu projection sai. Không có owner xác định raw vs masked cho từng role, “UI đã mask” chưa đủ.

## 10. Data owner trong backup, replica, logs, CI và AI-derived copies

Một hệ thống có thể có owner cho primary table nhưng **mọi bản sao thứ cấp không ai nhận**:

| Bản sao | Owner/approval cần có | Thất bại điển hình |
| --- | --- | --- |
| Primary PostgreSQL | Business/data owner + technical custodian. | Field thêm không ai đánh giá necessity. |
| Read replica/DR region | Data owner scope + DR/custodian/records authority. | Broad restore key, stale permissions. |
| Search index/vector store | Source owner/derived data owner, purpose và retention. | Deleted document vẫn searchable. |
| Cache Redis | Service and data owner về fields/TTL/refill. | Full customer profile cache dù chỉ cần trạng thái. |
| Kafka topic/DLQ | Producer data owner, consumer purpose owners, platform custodian. | `OrderEntity` raw gửi mọi consumer. |
| Analytics warehouse | Data product owner, finance/BI purpose owner. | Raw contact lưu chỉ để tính sales. |
| Object export/CSV/PDF | Export decision owner, recipient and lifecycle owner. | URL hết hạn nhưng file offline vẫn còn. |
| Operational logs/SIEM | Observability/security evidence owners. | Full request body, customer IDs trong metrics tags. |
| CI/test artifacts | QA/test data owner + source data owner for prod-derived. | “Synthetic” copy thực từ prod; HAR/SQL dump public. |
| Backup/snapshot/archive | Recovery data owner, records/retention, KMS operator. | Restore old contact đã xóa hoặc xóa chain vì hết budget. |
| SaaS/helpdesk/OCR/vendor | Business vendor owner, source data owner, processor-contract owner. | Hidden subprocessors/backups chưa được biết. |
| AI prompt/embedding/output | Use-case owner và source/derived data governance. | Prompt logs/index không có retention hoặc deletion. |

**Không nên tạo một “backup owner” toàn enterprise rồi coi mọi data owner đã rõ**. Người vận hành backup có trách nhiệm kỹ thuật, còn mỗi source/purpose/retention/subject restrictions vẫn cần authority theo dữ liệu. Tương tự, một AI model owner không tự được phép reuse source records để training.

## 11. Kiến trúc: ownership như một dependency của policy decision

```mermaid
flowchart TD
    INV["Source inventory / asset metadata"] --> REG[("Trusted ownership and delegation registry")]
    LINE[("Source-to-copy lineage registry")] --> REG
    HR[("Identity / org / active roles")] --> REG
    POL[("Policy, classification and purpose registry")] --> DEC["Policy decision service"]
    REG --> DEC
    RET[("Retention, holds and deletion ledger")] --> DEC
    EX[("Approved exceptions / contract recipient scope")] --> DEC
    DEC --> GATE{"Owner and authority resolved?"}
    GATE -- "Yes, approved scope" --> PEP["Apply field/tenant/purpose/recipient controls"]
    GATE -- "Missing or contradictory" --> RESTRICT["Restrict high-risk operations and queue review"]
    PEP --> API["API / events / DB / exports"]
    PEP --> COPY["Warehouse / cache / backup / SaaS"]
    API --> TEST["Effective negative tests and output checks"]
    COPY --> TEST
    RESTRICT --> TRIAGE["Steward triage, assignment, escalation"]
    TRIAGE --> REG
    TEST --> AUD[("Metadata-only evidence and coverage")]
```

**Sơ đồ không đồng nghĩa mọi request đọc hợp lệ phải gọi owner directory đồng bộ**. Một hệ thống production thường dùng **versioned approved decisions và cache có thời hạn**, với deny behavior và continuity plan theo action/risk. Điều kiện quan trọng là **không mặc định mở rộng quyền raw khi owner lookup lỗi** và không mất khả năng duy trì nghiệp vụ hợp lệ đã được phê duyệt.

## 12. Phát hiện dữ liệu không có owner: inventory-first, không chỉ SQL NULL

Tìm kiếm ownerless nên dùng nhiều nguồn:

- Data catalog và metadata registry: `owner_ref IS NULL`, status chưa xác nhận.
- Identity/HR directory: owner rời tổ chức, role vô hiệu, group không còn delegate.
- Approved purpose registry: field/copy không có purpose-to-data decision hiện hành.
- Change/approval history: decisions bởi identity không được ủy quyền hoặc approval hết hạn.
- IAM/API/DB ownership: technical account còn active nhưng không tìm được business data owner.
- ETL/CDC/broker lineage: target nhận raw source không có owner hoặc source tự orphaned.
- Object storage/inventory: buckets, versioned objects, exports, snapshots không nằm trong catalog.
- Vendor contracts: người quản lý hợp đồng không phải data owner, subprocessor thiếu đầu mối.
- Source retention/hold: không tìm được records owner hoặc current decision version.
- DLP/ML findings: free text/categories chưa được xác nhận; scanner có coverage limits.
- Monitoring: alerts không có routing owner, ticket bounced/unassigned.
- Restore/test artifacts: derived copies không có lifecycle owner, runner volumes tồn đọng.
- AI/warehouse: derived outputs không nằm trong bảng owner vì chỉ catalog source tables.

### Phân loại trạng thái

| Trạng thái | Ý nghĩa | Hướng xử lý |
| --- | --- | --- |
| `OWNER_VERIFIED` | Active accountable owner có authority/scope và review hiện hành. | Áp approvals tương ứng, kiểm effectiveness. |
| `OWNER_MISSING` | Chưa xác định được owner. | Steward triage, restrictive new processing. |
| `OWNER_STALE` | Có người được gán nhưng đã chuyển vai trò/offboard. | Transfer/reapproval theo scope. |
| `OWNER_AMBIGUOUS` | Nhiều ứng viên/authority conflict. | Escalate đến domain arbiter, không tự chọn. |
| `OWNER_SCOPE_INVALID` | Owner đúng domain nhưng không có quyền phê duyệt action. | Chuyển reviewer/authority đúng cấp. |
| `OWNER_DELEGATION_EXPIRED` | Delegate không còn hợp lệ. | Revoke exception/delegation, reroute. |
| `OWNER_PENDING_ACCEPTANCE` | Được đề cử nhưng chưa nhận trách nhiệm. | Triage/limited action, không tự coi verified. |
| `SOURCE_UNOBSERVABLE` | Inventory/scanner/connector thiếu quyền hoặc unsupported. | Coverage gap với owner tạm quản lý điều tra. |

**“Không thấy asset” không phải “asset không tồn tại”.** Dashboard coverage phải tính gaps ở account/region/format/vendor, không chỉ `SELECT COUNT(*) FROM catalog WHERE owner IS NULL`.

## 13. Triage ownerless data theo rủi ro, không theo thứ tự bảng chữ cái

Không phải tất cả asset chưa có owner đều cần cùng tốc độ và hành động. Phân nhóm bằng **mức độ nhạy cảm, dữ liệu có đang bị chia sẻ ngoài, quyền raw, retention/hold, số copies, lỗ hổng coverage và tác động nghiệp vụ**.

| Tình huống | Mức ưu tiên tham khảo | Hành động an toàn |
| --- | --- | --- |
| Public product description, không có PII, không external unknowns | Review thông thường. | Bổ nhiệm owner, xác nhận publication state và purpose. |
| Finance report có `delivery_phone` không cần | Ưu tiên cao. | Chặn mở rộng export, giới hạn field projection, điều tra copies. |
| Object publicly readable chứa raw credentials | Khẩn cấp theo quy trình incident. | Contain public access trong scope, credential response và evidence. |
| Legal/incident hold asset không có responsible records owner | Ưu tiên cao. | Preserve theo authority hiện hành, assign records escalation; không xóa bừa. |
| Backup/DR copy không rõ source/owner/KMS | Ưu tiên theo risk và recovery criticality. | Restrict decrypt/restore, xác nhận DR dependencies và source lineage. |
| Cache/test report phát sinh có TTL unknown | Theo content/permissions/copies. | Quarantine nếu high risk, xác minh before cleanup, không xóa shared data. |
| External SaaS copy không thể enumerate | Coverage gap, có thể high risk. | Contract owner, vendor evidence, hạn chế ingest/export tiếp. |
| Dữ liệu có current deletion request chưa apply | Ưu tiên cao theo policy/authority. | Owner-independent lifecycle authority hiện hành, verify per-target. |

**Không dùng thời gian tồn tại lâu để mặc định rằng data an toàn hoặc không còn cần**. Ngược lại, một bảng cũ có thể là record-keeping hợp lệ. Score rủi ro giúp **ưu tiên điều tra**, không tự cấp quyền hoặc tự thay thế quyết định legal/records owner.

### Bộ câu hỏi triage tối thiểu

1. Dữ liệu ở đâu; nguồn/copy/version/tenant/category nào?
2. Có thể xác nhận business process nào đã tạo và đang dùng?
3. Quyền public/external/raw hiện hành ra sao, có exposure không?
4. Ai là service custodian/contract owner có thể containment an toàn?
5. Đã có approved purpose/necessity decision hoặc retention/hold nào còn hiệu lực?
6. Có current deletion/restriction nào phải thực thi dù owner chưa tìm thấy?
7. Những bản sao nào ở cache/warehouse/backup/vendor/CI/AI?
8. Asset có ảnh hưởng DR, invoice, incident evidence hoặc giao dịch đang active?
9. Nguồn ownership evidence đáng tin hay chỉ field tự khai?
10. Cần domain arbiter nào phân xử; khi nào review lại residuals?

## 14. Quy trình chỉ định owner và chuyển giao trách nhiệm

Một quy trình đúng không chỉ điền `owner_ref`. Cần **evidence về domain, quyền hạn, nhận trách nhiệm và điểm chuyển giao**.

```mermaid
flowchart TD
    D["Discover ownerless or stale asset"] --> TRI["Record scope, classification floor, copies, risk"]
    TRI --> CAN["Identify candidate domain/process owners"]
    CAN --> REV["Review authority and conflicts"]
    REV --> AMB{"One accountable authority for decision scope?"}
    AMB -- "No" --> ESC["Escalate to governance arbiter / restricted operations"]
    ESC --> REV
    AMB -- "Yes" --> CLAIM["Candidate accepts assigned accountability"]
    CLAIM --> RACI["Confirm delegates, approvers, escalation and retention authority"]
    RACI --> REC["Publish versioned ownership assignment"]
    REC --> PEP["Update workflow routing / policy decision gates"]
    PEP --> TST["Verify approvals, deny tests and data lineage coverage"]
    TST --> CLOSE{"Tests and owner acceptance valid?"}
    CLOSE -- "Yes" --> DONE["OWNER_VERIFIED_IN_SCOPE"]
    CLOSE -- "No" --> TRI
```

### Bước thực hành

1. **Discovery:** Quét catalog, cloud/DB/broker/SaaS/backup registries và approval queues theo scope được phép.
2. **Classify the problem:** MISSING, STALE, AMBIGUOUS, INVALID_SCOPE, DELEGATION_EXPIRED hay UNOBSERVABLE.
3. **Freeze risky changes:** New raw collection/export/share/declassify/long retention exceptions cần review; không tùy tiện ngắt mọi approved operation.
4. **Identify candidate:** Tìm business process/producer, consumers, cost center, contract/legal owner, historical decisions.
5. **Verify authority:** Candidate đang active, có mandate/domain và đúng loại action, không tự chỉ định bằng chuỗi email.
6. **Resolve overlaps:** Nếu Billing và Logistics tranh ownership, governance arbiter phân quyết **per-field/per-purpose**, không chọn người reply trước.
7. **Obtain explicit acceptance:** Candidate xác nhận phạm vi, nghĩa vụ, delegates và review cadence.
8. **Review obligations:** Steward cùng privacy/security/records rà category, necessity, recipients, retention/holds, deletion/copies.
9. **Version/record:** Lưu assignment change, effective interval, predecessor, approval và các target affected.
10. **Wire enforcement:** Change approval routing, PEP and catalog permissions; không cấp raw database read chỉ vì làm owner.
11. **Verify effective behavior:** Test wrong approver, expired delegate, export, field/tenant deny, retention decisions.
12. **Announce and retire temporary stewardship:** Đóng orphan finding theo verified scope, giữ unknown/copy gaps có owner.

**Assignment không được retroactively hợp thức hóa các hành động đã xảy ra khi owner không rõ**. Với ownership thay đổi, lịch sử phê duyệt theo thời điểm vẫn cần giữ đủ cho audit.

## 15. RACI theo từng quyết định, tránh “owner chịu mọi thứ” mơ hồ

Ký hiệu: **A** = accountable decision authority, **R** = thực hiện, **C** = tham vấn, **I** = được thông báo. Bảng dưới là mẫu minh họa; một số quyết định pháp lý yêu cầu **nhiều approvals khác loại**, không đơn giản một A cho toàn tổ chức.

| Công việc | Data owner | Steward | Platform/custodian | Privacy/records | Security | Recipient/vendor owner |
| --- | --- | --- | --- | --- | --- | --- |
| Xác nhận business purpose/necessity | **A** | R | C | C | C | I |
| Đề xuất classification cấp field | **A** theo mandate | **R** | C | C | C | I |
| Xét declassification high risk | C/A theo policy | R | I | **A/C** theo authority | **A/C** theo authority | I |
| Chọn technical masking/PEP | **A** về yêu cầu | C | **R** | C | C | I |
| Cấp IAM/KMS effective grants | C | I | **R** | C | **A** theo IAM policy | I |
| Approved record retention/hold | C | R | R áp dụng | **A** cho authority liên quan | C | C |
| Xác nhận export recipient/purpose | **A** cho data use | R | R chuyển dữ liệu | C | C | **R/C** cho contract |
| Delete/restrict per target | C | R theo dõi | **R** thực thi | **A** cho legal/records decision | C | R ở vendor |
| Backup restore business scope | C/A về allowed use | C | **R** | C | C | C |
| Incident containment | C | R cung cấp lineage | R kỹ thuật | C | **A** theo incident process | C |
| Ownership dispute resolution | C | R chuẩn bị evidence | I | C | C | C, governance arbiter A |
| Independent verification | I | C | C | C | C | I, assurance reviewer A |

### Quy tắc khắc phục sự mơ hồ

- **Một owner accountable cho quyết định trong một scope**, nhưng có thể có nhiều người **bắt buộc phải duyệt** ở các khía cạnh khác nhau.
- Nếu không có data owner, **privacy/legal không tự đảm nhận business necessity** chỉ vì có vai trò review.
- **Security deny** một raw export thiếu authority là kiểm soát hợp lệ; không đồng nghĩa security trở thành business owner.
- **Custodian được containment kỹ thuật theo runbook** nhưng không tùy ý giữ/xóa dữ liệu ngoài current authorized policy.
- Nhóm xử lý incident phải biết **người phê duyệt chiến thuật**, khác owner xác định mục đích lâu dài.

## 16. Decision rights ở nhiều cấp: table owner, field owner và derived product owner

Một dataset có thể chứa nhiều loại dữ liệu. Ví dụ `orders`:

| Scope | Đầu mối chịu trách nhiệm | Quyết định cần phân định |
| --- | --- | --- |
| `orders.order_ref` và order state | Commerce process owner. | Identity/linkability, transaction purpose. |
| `orders.delivery_phone` | Logistics data owner hoặc delegate được duyệt. | Fulfillment raw use, Support masked, expiry/restriction. |
| `orders.invoice_ref`/amount | Finance/records owner theo mandate. | Financial category, retention basis, invoice view. |
| `orders.support_note` | Support data owner. | Free-text review, assigned case rights, attachments. |
| `orders.risk_signal` | Risk/fraud owner. | Valid necessity, derived feature, restricted disclosure. |
| `orders.auth_debug_token` nếu tồn tại | Security/secret owner + process owner. | Prohibited routine logging, access and credential response. |
| `sales_monthly_aggregate` | Finance analytics data product owner. | No raw contact, approved cohort/retention. |
| `order_search_index` | Search product owner + source owners. | Indexed fields, ACL, deletion propagation. |
| `orders_backup_region_b` | DR custodian + source/retention decision owners. | Authorized restore, key/region, current ledger before serving. |

**Không phải gán một chủ duy nhất cho mọi cột để “đạt 100% owner coverage”.** Thay vào đó dùng **data product accountability + delegated decisions theo category/field/purpose**, có final arbiter khi xung đột. Nếu hai owner cùng hợp lệ, cần rule về trách nhiệm **trên từng action**; không dùng “first approval wins”.

## 17. Các bất biến không được phá trong khi xử lý orphaned data

```text
A. An asset's technical admin is not automatically its data owner.
B. An owner is verified by authority, active identity, scope and acceptance.
C. An ownerless asset is not automatically PUBLIC or free to export.
D. Missing owner cannot authorize new collection, sharing or downgrade.
E. Existing lawful processing may need approved continuity controls.
F. Current deletion/hold/retention authority is independent of owner absence.
G. No delete/retention extension solely because owner cannot be found.
H. Field, record, tenant, purpose, recipient and copy scopes remain distinct.
I. All copied or derived data require lifecycle accountability.
J. Source owner changes cannot resurrect deleted data or stale IAM grants.
K. Owner acceptance is not the same as effective PEP deployment.
L. Security and records approvals cannot be replaced by self-attestation.
M. Audit evidence records decisions without logging raw customer values.
N. Unknown coverage is tracked, not silently marked as owner-verified.
O. Incident closure states exact scope, unresolved copies and owners.
```

### Quyết định khi thiếu owner

Một thiết kế thực dụng thường phân biệt:

- **New high-risk action:** Export raw, public share, new sensitive collection, declassification, extend retention hoặc production-derived copy → **deny/review** đến khi có authority.
- **Already approved routine operation:** Giao hàng và thanh toán đang hoạt động theo policy/grants hiện hành → tiếp tục có kiểm soát **nếu** các approvals còn valid, không tự mở rộng.
- **Deletion/hold:** Đưa tới records/privacy/legal authority hiện có; không trì hoãn vô hạn chỉ vì business owner nghỉ việc.
- **Incident:** Containment khẩn theo incident runbook/SoD, log scope và review, không cần tự tìm “owner mới” trước khi chặn public leak.
- **Disaster recovery:** Giữ recovery safe, áp current restrictions và có continuity authority; không phục hồi raw/grants cũ.
- **Unknown source/labels:** Restrict processing, triage và thông báo risk; không tự ép mọi production request fail nếu không có approved continuity design.

## 18. Governance policy-as-code: owner là điều kiện của quyết định

Ví dụ YAML **minh họa chính sách**, không có runtime engine tự đọc hay tự enforce:

```yaml
data_ownership_governance:
  policy_ref: data_ownership_controls_v6
  policy_version: 6
  status: APPROVED
  policy_owner_ref: enterprise_data_governance
  module_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

  trusted_sources:
    ownership_registry_ref: authoritative_ownership_assignments
    active_identity_registry_ref: enterprise_identity_directory
    asset_classification_ref: data_catalog_verified_labels
    approved_purpose_registry_ref: processing_purposes
    retention_and_hold_registry_ref: records_authority
    deletion_ledger_ref: current_data_restrictions
    recipient_contract_registry_ref: vendor_contracts_and_recipients

  owner_verification:
    require_active_accountable_identity: true
    require_explicit_acceptance: true
    require_approved_scope_and_decision_rights: true
    require_valid_effective_window: true
    reject_self_asserted_client_owner: true
    prevent_conflicting_accountable_assignments: true
    allow_versioned_authorized_delegation: true
    owner_missing: REVIEW_REQUIRED
    owner_stale: REVIEW_REQUIRED
    owner_ambiguous: ESCALATE_TO_GOVERNANCE_ARBITER

  high_risk_actions_without_verified_owner:
    collect_new_sensitive_fields: DENY_OR_REVIEW
    export_raw_records: DENY
    share_to_new_external_recipient: DENY
    declassify_or_remove_masking: DENY
    produce_new_prod_derived_test_copy: DENY
    extend_retention_without_authority: DENY
    delete_or_override_hold_without_records_authority: DENY
    change_backup_key_or_purge_chain: DENY

  continuity:
    existing_approved_business_processing: REVALIDATE_EXISTING_AUTHORITY
    incident_exposure_containment: USE_APPROVED_INCIDENT_RUNBOOK
    subject_restrictions: APPLY_CURRENT_AUTHORITY
    backup_restore: CURRENT_POLICY_AND_LEDGER_BEFORE_SERVING
    policy_registry_unavailable: ACTION_SPECIFIC_FAIL_SAFE

  obligations:
    record_all_ownerless_assets_and_derived_copies: true
    route_findings_to_steward_and_domain_arbiter: true
    review_retention_and_legal_hold_per_record_type: true
    validate_actual_pep_behavior_before_owner_verified_closure: true
    never_log_raw_customer_values_in_catalog_findings: true
    unknown_unobservable_targets: KEEP_OWNER_AND_COVERAGE_GAP

  exceptions:
    independent_approver: true
    requires_actor_action_asset_purpose_recipient_scope: true
    requires_expiration_and_post_use_review: true
    no_retroactive_permission: true
```

**Ý nghĩa `DENY_OR_REVIEW` phải được định nghĩa rõ tại điểm enforcement**. Không dùng toàn bộ enum minh họa làm cấu hình cho Spring Security/IAM mà không có implementation, tests và approval. Một YAML đủ đẹp vẫn có thể **không có tác dụng** nếu API/DB/CI/cloud grants không tra registry hoặc đang dùng version cũ.

## 19. PostgreSQL schema: catalog và ownership registry có lịch sử

Một registry cần **metadata-only**, tách assignment, decision rights, delegates, transfer và related copies. SQL ví dụ dùng bảng mẫu để minh họa, **không tự chứa dữ liệu khách hàng**:

```sql
CREATE TABLE governed_assets (
    asset_ref TEXT PRIMARY KEY,
    asset_kind TEXT NOT NULL,
    source_system_ref TEXT NOT NULL,
    data_category_ref TEXT NOT NULL,
    classification_ref TEXT NOT NULL,
    schema_version_ref TEXT NOT NULL,
    inventory_state TEXT NOT NULL CHECK (
      inventory_state IN ('VERIFIED','REVIEW_REQUIRED','UNKNOWN')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE accountable_owner_identities (
    owner_identity_ref TEXT PRIMARY KEY,
    org_unit_ref TEXT NOT NULL,
    identity_state TEXT NOT NULL CHECK (
      identity_state IN ('ACTIVE','INACTIVE','OFFBOARDED','UNKNOWN')
    ),
    authority_policy_ref TEXT NOT NULL,
    last_verified_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE asset_owner_assignments (
    assignment_ref UUID PRIMARY KEY,
    asset_ref TEXT NOT NULL REFERENCES governed_assets(asset_ref),
    owner_identity_ref TEXT NOT NULL
      REFERENCES accountable_owner_identities(owner_identity_ref),
    decision_scope_ref TEXT NOT NULL,
    accountable_role_ref TEXT NOT NULL,
    assignment_state TEXT NOT NULL CHECK (
      assignment_state IN ('NOMINATED','ACCEPTED','SUSPENDED',
        'SUPERSEDED','REVOKED')
    ),
    accepted_at TIMESTAMPTZ,
    approval_ref TEXT NOT NULL,
    effective_from TIMESTAMPTZ NOT NULL,
    effective_until TIMESTAMPTZ,
    mapping_version BIGINT NOT NULL,
    CHECK (effective_until IS NULL
        OR effective_until > effective_from)
);

CREATE TABLE ownership_delegations (
    delegation_ref UUID PRIMARY KEY,
    assignment_ref UUID NOT NULL
      REFERENCES asset_owner_assignments(assignment_ref),
    delegate_identity_ref TEXT NOT NULL
      REFERENCES accountable_owner_identities(owner_identity_ref),
    action_scope_ref TEXT NOT NULL,
    tenant_scope_ref TEXT NOT NULL,
    approval_ref TEXT NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_until TIMESTAMPTZ NOT NULL,
    delegation_state TEXT NOT NULL CHECK (
      delegation_state IN ('APPROVED','REVOKED','EXPIRED')
    ),
    CHECK (valid_until > valid_from)
);

CREATE TABLE data_asset_copies (
    copy_ref UUID PRIMARY KEY,
    source_asset_ref TEXT NOT NULL REFERENCES governed_assets(asset_ref),
    source_version_ref TEXT NOT NULL,
    destination_ref TEXT NOT NULL,
    recipient_scope_ref TEXT NOT NULL,
    copy_kind TEXT NOT NULL,
    owner_assignment_ref UUID
      REFERENCES asset_owner_assignments(assignment_ref),
    purpose_ref TEXT NOT NULL,
    retention_policy_ref TEXT NOT NULL,
    hold_review_ref TEXT,
    disposition_state TEXT NOT NULL CHECK (
      disposition_state IN ('ACTIVE','RESTRICTED','DUE',
        'DELETE_REQUESTED','DELETE_APPLIED',
        'VERIFIED_IN_SCOPE','PARTIAL','UNKNOWN')
    ),
    observed_at TIMESTAMPTZ
);

CREATE TABLE ownership_findings (
    finding_ref UUID PRIMARY KEY,
    asset_ref TEXT NOT NULL REFERENCES governed_assets(asset_ref),
    finding_code TEXT NOT NULL,
    risk_band TEXT NOT NULL,
    triage_owner_ref TEXT NOT NULL,
    finding_state TEXT NOT NULL CHECK (
      finding_state IN ('OPEN','ASSIGNMENT_PENDING',
        'OWNER_ACCEPTED','EFFECTIVE_VERIFICATION_PENDING',
        'VERIFIED_IN_SCOPE','PARTIAL')
    ),
    evidence_ref TEXT,
    opened_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    next_review_at TIMESTAMPTZ
);

CREATE INDEX asset_owner_validity
  ON asset_owner_assignments(asset_ref, decision_scope_ref,
      assignment_state, effective_from, effective_until);

CREATE INDEX copy_owner_followup
  ON data_asset_copies(disposition_state, owner_assignment_ref);

CREATE INDEX finding_review_queue
  ON ownership_findings(finding_state, next_review_at);
```

### Các điều chưa giải quyết trong schema minh họa

- **“Một A cho mỗi decision scope tại một thời điểm”** cần temporal exclusion/conflict validation; index thường không chặn overlapping accepted intervals.
- `owner_identity_ref` là metadata có thể liên kết người; registry cần ACL/retention và audit.
- `authority_policy_ref` phải được resolve qua **trusted organizational mandate**; chỉ tồn tại chuỗi không chứng minh authority.
- `ACCEPTED` cần current active identity và approved effective interval, không chỉ status column.
- `data_asset_copies.owner_assignment_ref` có thể khác source owner (vendor/copy steward); không đồng nghĩa được tự xóa/thay retention source.
- `hold_review_ref` không phải current authoritative hold; cần service kiểm trước hành động destructive.
- Nếu cần multi-tenant/field-level ownership, phải thêm **scope/field/category/tenant** và versioned approval, không coi một asset_ref là bao hết.
- Audit revision/identity offboarding/transfer cần immutable events, outbox và independent verification.
- Các bản sao không enumerate được chưa có row trong bảng, do đó **cần coverage inventory riêng**.

## 20. SQL phát hiện owner thiếu, stale và xung đột

### 20.1. Asset không có một assignment ACCEPTED còn hiệu lực

```sql
SELECT
    a.asset_ref,
    a.asset_kind,
    a.data_category_ref,
    a.classification_ref,
    a.inventory_state
FROM governed_assets AS a
WHERE NOT EXISTS (
    SELECT 1
    FROM asset_owner_assignments AS oa
    JOIN accountable_owner_identities AS i
      ON i.owner_identity_ref = oa.owner_identity_ref
    WHERE oa.asset_ref = a.asset_ref
      AND oa.decision_scope_ref = :required_decision_scope
      AND oa.assignment_state = 'ACCEPTED'
      AND oa.accepted_at IS NOT NULL
      AND oa.effective_from <= :at_time
      AND (oa.effective_until IS NULL
           OR oa.effective_until > :at_time)
      AND i.identity_state = 'ACTIVE'
)
ORDER BY a.asset_ref;
```

**Giới hạn:** Query trả về **asset không có owner hợp lệ theo tiêu chí và scope đã chọn trong registry**, không chứng minh một owner có đủ authority hoặc data không tồn tại ngoài catalog. `:required_decision_scope` và `:at_time` phải do caller tin cậy xác định.

### 20.2. Assignment được chấp nhận nhưng identity không còn active

```sql
SELECT
    oa.assignment_ref,
    oa.asset_ref,
    oa.decision_scope_ref,
    oa.owner_identity_ref,
    i.identity_state,
    oa.mapping_version
FROM asset_owner_assignments AS oa
JOIN accountable_owner_identities AS i
  ON i.owner_identity_ref = oa.owner_identity_ref
WHERE oa.assignment_state = 'ACCEPTED'
  AND i.identity_state <> 'ACTIVE'
ORDER BY oa.asset_ref, oa.decision_scope_ref;
```

**Lưu ý:** Identity registry có thể lag so với HR/SSO; cần đối chiếu nguồn đáng tin trước khi thu hồi hoặc bổ nhiệm và tránh ghi thông tin nhân sự nhạy cảm vào open ticket.

### 20.3. Multiple active accountable owners cho cùng decision scope

```sql
SELECT
    oa.asset_ref,
    oa.decision_scope_ref,
    COUNT(*) AS candidate_accountable_count
FROM asset_owner_assignments AS oa
JOIN accountable_owner_identities AS i
  ON i.owner_identity_ref = oa.owner_identity_ref
WHERE oa.assignment_state = 'ACCEPTED'
  AND i.identity_state = 'ACTIVE'
  AND oa.effective_from <= :at_time
  AND (oa.effective_until IS NULL OR oa.effective_until > :at_time)
GROUP BY oa.asset_ref, oa.decision_scope_ref
HAVING COUNT(*) > 1;
```

**Không phải mọi trường hợp nhiều owner đều là lỗi**: nếu RACI yêu cầu nhiều approvals độc lập theo authority khác loại, dữ liệu phải được mô hình hóa thành **các scopes/roles khác nhau**, thay vì ghép hết vào một scope. Query giúp tìm candidate conflicts cần review.

### 20.4. Bản sao không có ownership assignment

```sql
SELECT
    c.copy_ref,
    c.source_asset_ref,
    c.destination_ref,
    c.copy_kind,
    c.purpose_ref,
    c.retention_policy_ref,
    c.disposition_state
FROM data_asset_copies AS c
LEFT JOIN asset_owner_assignments AS oa
  ON oa.assignment_ref = c.owner_assignment_ref
WHERE c.owner_assignment_ref IS NULL
   OR oa.assignment_ref IS NULL
   OR oa.assignment_state <> 'ACCEPTED'
ORDER BY c.destination_ref, c.copy_kind;
```

Một copy không có `owner_assignment_ref` **chưa được phép xóa ngay**; cần check source owner, current retention/hold, vendor contract và recovery dependencies.

## 21. JSON: một quyết định assignment có thể kiểm toán

Mẫu event lưu metadata **không chứa raw customer values**:

```json
{
  "event_kind": "DATA_OWNER_ASSIGNMENT_ACCEPTED",
  "event_ref": "ownership_event_demo_021",
  "asset_ref": "commerce_orders",
  "field_category_scope_ref": "personal_contact_fields",
  "decision_scope_ref": "SHIPPING_CONTACT_PURPOSE_APPROVAL",
  "prior_owner_assignment_ref": "assignment_legacy_demo",
  "new_owner_assignment_ref": "assignment_demo_v4",
  "accountable_identity_ref": "logistics_data_owner_role",
  "delegation_ref": "steward_delegate_approved_v2",
  "authority_policy_ref": "enterprise_data_authority_v6",
  "approval_ref": "governance_owner_transfer_demo_14",
  "acceptance_state": "ACCEPTED",
  "effective_window_ref": "owner_window_demo_v4",
  "affected_targets_ref": "commerce_copy_inventory_snapshot_v9",
  "technical_routing_state": "PENDING_VERIFICATION",
  "evidence_refs": [
    "owner_acknowledgment_demo",
    "independent_authority_review_demo"
  ],
  "contains_raw_customer_values": false
}
```

**Thông điệp ACCEPTED không tự chứng minh người mới đang nhận alert hoặc cấp được approval tại PEP**. Quy trình phải đo routing, policy binding và effective deny/allow tests. Nếu người nhận không nhận trách nhiệm, state vẫn `PENDING_ACCEPTANCE` hoặc `REVIEW_REQUIRED`.

## 22. Java/Spring Boot pseudocode: chặn export raw khi thiếu owner hợp lệ

Đây là pseudocode **không compile-ready**, minh họa **trusted authority lookup, permission scoping và output contract**:

```java
ExportDecision evaluateSensitiveExport(
        VerifiedWorkloadIdentity caller,
        ExportRequest request) {

    TrustedAsset asset = catalog.findExact(
        request.assetRef(), request.expectedSchemaVersionRef()
    );
    ApprovedPurpose purpose = purposeRegistry.loadApproved(
        request.purposeRef(), caller.workloadRef()
    );
    TrustedRecipient recipient = recipientRegistry.resolveApproved(
        request.recipientRef(), request.expectedContractVersionRef()
    );

    if (asset == null || purpose == null || recipient == null) {
        return ExportDecision.denied("UNAPPROVED_CONTEXT");
    }

    OwnershipDecision owner = ownershipRegistry.resolveEffective(
        asset.reference(),
        request.fieldCategoryScopeRef(),
        purpose.reference(),
        "EXPORT_RAW",
        request.actionTime()
    );

    if (owner == null || !owner.isVerifiedAccepted()
            || !owner.identityIsActive()
            || !owner.approvesDecisionScope("EXPORT_RAW")
            || owner.hasConflictingAuthority()) {
        triageQueue.enqueueMetadataOnly(
            asset.reference(), "OWNER_AUTHORITY_MISSING",
            request.opaqueRequestRef()
        );
        return ExportDecision.denied("OWNER_AUTHORITY_MISSING");
    }

    ApprovedDataContract contract = contractRegistry.loadExactApproved(
        asset.reference(), purpose.reference(),
        recipient.reference(), request.contractVersionRef()
    );

    if (contract == null
            || !iam.canExport(caller, asset, contract)
            || !tenantPolicy.matches(caller, request.verifiedTenantScopeRef())
            || !fieldPolicy.allowsRequestedPaths(
                contract, request.requestedFieldPaths())) {
        return ExportDecision.denied("DATA_CONTRACT_OR_ACCESS_DENY");
    }

    CurrentRestrictions restrictions = lifecycle.loadCurrentFor(
        asset.reference(), request.verifiedTenantScopeRef()
    );
    if (restrictions == null
            || !restrictions.compatibleWith(contract)) {
        return ExportDecision.denied("CURRENT_RESTRICTIONS_UNKNOWN");
    }

    // A permit is NOT a completed export: actual serializer and target
    // permissions must still enforce the approved field/record contract.
    return ExportDecision.allowedWithObligations(
        owner.assignmentVersionRef(),
        contract.reference(), restrictions.versionRef(),
        "STRICT_FIELD_PROJECTION",
        "NO_RAW_VALUES_IN_AUDIT",
        "REGISTER_DERIVED_COPY_AND_RETENTION"
    );
}
```

### Những vấn đề phải triển khai thêm

- Request `purposeRef`/`fieldCategoryScopeRef` là **yêu cầu từ caller**, không phải quyền tự khai. Registry và trusted workload identity phải kiểm scope.
- `request.actionTime()` không cho phép client chọn ngày quá khứ để dùng assignment đã hết hạn; high-risk actions cần server-trusted current time và audit event time đúng.
- Owner assignment hợp lệ **không tự tạo data contract**; còn cần IAM/ABAC, field/record/tenant and recipient enforcement.
- Race: owner revoked sau check nhưng trước export; cần JIT/version binding và revalidation gần điểm phát bytes hoặc bounded authoritative cache policy.
- Nếu policy/owner registry outage, không mặc định permit raw export; degraded mode phải được phê duyệt theo action.
- Kết quả `allowedWithObligations` chỉ là **authorization decision**, còn dữ liệu thật phải qua serializer/schema gate và target copy creation register.
- Không để PII thô vào `triageQueue`, exceptions hoặc response body.
- Không dùng pseudocode như bộ bảo vệ cho mọi API/DB query; phải áp tại các PEP khác nhau.

## 23. Exception và break-glass không được thay thế owner thường trực

Một tổ chức có thể cần mở quyền raw tạm thời trong incident hay vận hành khẩn. Nhưng “owner không có nên bật `debug_all`” không phải exception hợp lệ.

### Trường bắt buộc của exception

| Metadata | Giải thích |
| --- | --- |
| `exception_ref` | Immutable opaque ID và version. |
| `requester_ref` | Người đề nghị và authenticated context. |
| `asset/field/tenant_scope_ref` | Đúng đối tượng, không all tenants. |
| `purpose_ref` và `case_ref` | Mục đích/incident cụ thể. |
| `actor/action/recipient_ref` | VIEW_RAW khác EXPORT/SHARE. |
| `start_at`, `expires_at` | Bound thời gian có hiệu lực. |
| `approver_authority_ref` | Reviewer độc lập/authority phù hợp. |
| `necessity_alternative_ref` | Vì sao không thể dùng masked/aggregate. |
| `controls_ref` | NO_EXPORT, JIT, immutable audit, restricted environment. |
| `retention_and_hold_ref` | Copies/evidence cần giữ/xóa thế nào. |
| `post_use_review_ref` | Ai kiểm quyền đã revoke và copies còn lại. |

**Exception tạm không phải owner mới.** Governance phải tiếp tục tìm accountable owner; hết exception cần revoke effective access và hoàn thành post-use review. Không dùng approval sau sự kiện để xóa historical violation hoặc đổi sai retention/hold.

### Tình huống break-glass hợp lệ minh họa

Khi object backup Restricted đang có public read do cấu hình sai, đội incident có thể **ngăn public access theo runbook được ủy quyền** trước khi tìm business owner. Tuy nhiên không được tự ý **xóa immutable backup** có thể cần cho recovery/forensic và không tự dùng raw data cho mục đích khác.

## 24. Thiết lập data ownership ngay khi onboarding hệ thống hoặc data product

Khắc phục dữ liệu vô chủ tốt nhất là **không cho tạo data flow không có trách nhiệm ngay từ thiết kế**. Một `data-product onboarding contract` nên gồm:

| Trường | Lý do |
| --- | --- |
| `asset_ref`, `schema_version_ref` | Định danh bất biến của data product/field scopes. |
| `business_process_ref` | Liên kết quy trình mà dữ liệu phục vụ. |
| `accountable_owner_assignment_ref` | Ai đã chấp nhận responsibility theo domain/decision scope. |
| `steward_ref` và `custodian_ref` | Ai duy trì metadata và ai vận hành kiểm soát. |
| `classification/category_ref` | Nhạy cảm và loại dữ liệu. |
| `approved_purpose_refs` | Được thu/xử lý để làm gì, các field cụ thể. |
| `approved_recipient_refs` | Internal services, vendor/subprocessors, third-party sharing. |
| `tenant/region_policy_refs` | Phạm vi bản ghi và địa lý. |
| `retention/hold_refs` | Ai có authority về record keeping, expiry và legal hold. |
| `source_to_copy_lineage_ref` | DB→cache→index→warehouse→log→backup→export/recipient. |
| `policy/contract_version_refs` | Version của quyết định/PEP để kiểm drift. |
| `verification_ref` | Negative tests, output checks, routing tests và evidence. |
| `review_at`/`reassignment_trigger` | Khi nào owner cần re-accept. |

### Onboarding checklist cho API/event producer

- Producer khai rõ **data category, owner/purpose và schema**; không để consumer tự giả định.
- Trường nhạy cảm mới cần **necessity assessment** và approved destination/retention.
- Event contract hạn chế full entity và tự động phát raw fields vào broker/DLQ.
- Từng consumer phải có **purpose/recipient owner** và quyền field/tenant cụ thể.
- Logs/metrics/CI artifacts của producer/consumer là copies cần owner.
- Platform giữ **technical custodian** nhưng owner về business use không bị gộp vào platform.
- Khi tạo topic, bucket, data pipeline hoặc vector index mới, catalog/discovery phải tự tạo trạng thái **OWNER_PENDING** nếu approval chưa có.
- Publish/deploy high-risk path cần hard gate khi thiếu owner, thay vì đợi audit quý.

### Mẫu hợp đồng metadata

```yaml
data_product_registration:
  product_ref: commerce_revenue_events_v3
  data_asset_ref: commerce_orders
  schema_version_ref: order_event_schema_v3
  business_process_ref: monthly_revenue_reporting
  accountable_assignment_ref: finance_reporting_owner_v4
  data_steward_ref: finance_data_steward
  technical_custodian_ref: event_platform_team
  approved_purpose_ref: MONTHLY_SALES_REPORTING
  approved_recipient_refs:
    - internal_finance_warehouse
  approved_fields:
    - order_ref
    - amount_minor
    - currency
    - reporting_period
  forbidden_fields:
    - delivery_phone
    - delivery_address
    - auth_debug_token
  copies_and_retention_ref: finance_event_lifecycle_v3
  release_gates:
    - owner_acceptance_current
    - schema_and_field_contract_passed
    - tenant_recipient_scope_verified
    - no_raw_pii_in_event_or_ci_artifact
    - copy_lineage_registered
```

Không nên coi producer khai `accountable_assignment_ref` trong YAML là bằng chứng chắc chắn; release gate phải resolve **current accepted assignment từ trusted registry**.

## 25. Owner nghỉ việc, đổi tổ chức hoặc dịch chuyển sản phẩm: transfer không phải đổi email

Một nguồn thất bại lớn là **owner đã hợp lệ lúc onboarding nhưng không được chuyển giao** khi team/đơn vị thay đổi.

```mermaid
sequenceDiagram
    participant HR as Identity/Org event
    participant REG as Ownership registry
    participant GOV as Governance steward/arbiter
    participant NEW as Candidate accountable owner
    participant PEP as Policy/approval workflows
    participant AUD as Assurance

    HR->>REG: Owner offboarded or mandate changed
    REG->>REG: Mark existing assignment REVIEW_REQUIRED
    REG->>GOV: Route impacted assets, copies and decisions
    GOV->>NEW: Propose bounded scope and responsibilities
    NEW-->>GOV: Explicit accept / reject
    GOV->>REG: Approve versioned transfer
    REG->>PEP: Update approver routing and delegation
    AUD->>PEP: Test wrong approver denied / new authority valid
    AUD-->>REG: Verified-in-scope or partial finding
```

### Những sự kiện phải trigger revalidation

- Người owner offboard, bị khóa identity, nghỉ dài, chuyển phòng ban.
- Service/data product đổi ownership sau M&A, outsourcing, vendor chuyển hợp đồng.
- Dataset tách thành nhiều domains hoặc merge với dataset khác.
- New region, processor hoặc cross-account replica được tạo.
- App thay schema/fields mới, purpose/recipient thay đổi.
- Data category đổi nhãn hoặc hệ thống phát hiện raw data khác dữ liệu khai báo.
- Legal hold/retention authority thay đổi theo luật, contract hoặc case.
- Data migration sang warehouse/AI vendor làm tăng số copies.
- Delegated approver hết thời gian hoặc approval RACI thay đổi.
- Alert không có người nhận trong nhiều chu kỳ hoặc owner mailbox bounce.

### Quy trình chuyển giao

1. **Freeze risky new approvals** của old identity khi authority không còn.
2. Liệt kê **asset/field/copy/recipient/exception/retention** bị tác động.
3. Governance đề cử successor có mandate phù hợp, ghi người tạm triage nếu chưa tìm ra.
4. Successor **acknowledge/accept**, không chỉ gán tên do HR event.
5. Rà lại approved purposes, material data category changes, conflicts, holds và outstanding incidents.
6. Tạo **immutable transfer/version record**, prior owner remains historical for audit.
7. Update approval routing và delegates; revoke old JIT grants/approval capabilities, không tự revoke mọi service runtime access ngoài kế hoạch.
8. Test permission/approval flows với old/new actors và external recipients.
9. Kiểm impact trên vendor portals/backup/data catalogs hoặc workflows chưa sync.
10. Closure chỉ trong scope verified; giữ residual unknowns với owner.

**Một owner rời tổ chức không có nghĩa data phải bị xóa ngay hoặc không còn lawful purpose.** Điều cần sửa là **accountability và risk control**, đồng thời thực thi retention/deletion decisions đã có.

## 26. Ownership và classification không được thay thế nhau

Một lỗi điển hình: hệ thống không tìm được owner, nên set `classification=PUBLIC` hoặc ngược lại set `RESTRICTED` rồi coi bài toán đã xong.

| Tình huống | Hành động có căn cứ | Vì sao |
| --- | --- | --- |
| Owner missing, field known Personal Contact. | Giữ RESTRICTED/approved handling; escalations. | Category hiện hành không biến mất khi owner nghỉ việc. |
| Owner verified, field category UNKNOWN. | Content/schema review; không tự hạ PUBLIC. | Owner tồn tại không chứng minh label đúng. |
| Owner missing, label PUBLIC từ client. | Trusted source/provenance review. | User-supplied label không cấp quyền raw share. |
| Owner verified nhưng purpose chưa approved. | Deny/rework new processing. | Owner không được thay thế necessity và legal review. |
| Owner missing nhưng hold active theo authority. | Preserve/restrict access đúng scope, records escalation. | Không phá hold để “xóa dữ liệu vô chủ”. |
| Owner stale, current deletion order approved. | Lifecycle team thực thi theo authority, track owner transition. | Không trì hoãn indefinitely. |
| Technical owner present, business owner unknown. | Tạm giữ custody an toàn, không mở use mới. | Quản trị hạ tầng khác quyền quyết định dữ liệu. |

**Đừng coi gắn nhãn RESTRICTED là giải pháp lâu dài cho tất cả orphaned datasets.** Nó có thể là protection floor tạm thời nhưng không trả lời **purpose, retention, who decides, copy disposition hoặc deletion**. Governance phải đưa tới owner/authority và xử lý phần dư.

## 27. Ownerless data ảnh hưởng lifecycle và quyết định disposition thế nào?

Một chương trình dọn dữ liệu cần **quy trình ra quyết định theo từng đối tượng**, không “xóa mọi thứ không có owner”.

```mermaid
flowchart TD
    A["Ownerless data/copy discovered"] --> CAT["Classify asset, source, copies and risk"]
    CAT --> CUR["Check existing purpose, retention, hold, deletion and recovery dependency"]
    CUR --> Q{"Authoritative disposition decision available?"}
    Q -- "No/ambiguous" --> REV["Restrict new use, assign lifecycle reviewer"]
    REV --> HOLD["Inventory and review with deadline; no blind purge"]
    Q -- "Yes: retain/hold" --> KEEP["Preserve scoped evidence; restrict unauthorized access"]
    Q -- "Yes: delete/restrict" --> APPLY["Apply to exact target/copy/version"]
    APPLY --> CHECK["Verify provider effective state and downstream copies"]
    CHECK --> REPORT["Record scope, outcome, residual unknowns"]
    KEEP --> REPORT
    HOLD --> REPORT
```

### Các trạng thái không được gộp

| Trạng thái | Nghĩa |
| --- | --- |
| `OWNER_MISSING` | Chưa rõ accountable authority. |
| `PURPOSE_UNAPPROVED` | Use case chưa có necessity/policy decision. |
| `RETENTION_DUE` | Đến hạn theo rule/trigger được duyệt. |
| `HOLD_ACTIVE` | Có preservation authority, không tự xóa. |
| `DELETE_APPROVED` | Có quyết định xóa/restrict theo scope. |
| `DELETE_REQUESTED` | Provider/job đã nhận lệnh, chưa chứng minh áp. |
| `DELETE_APPLIED` | Operation ở một target đã có hiệu lực quan sát. |
| `VERIFIED_IN_SCOPE` | Evidence trong phạm vi đích đã xác nhận. |
| `PARTIAL/UNKNOWN` | Còn target/permission/provider gap. |

### Một failure mode nhiều đội thường bỏ sót

Source owner cũ đã chuyển team, warehouse copy có owner khác, vendor backup không có owner. Một deletion approved ở source **không thể được coi hoàn tất** khi data map chỉ có primary. Data lifecycle owner phải giữ **per-target owner/copy status**, còn governance giải quyết ownership thiếu. Không đưa raw customer IDs vào ticket để “hỏi ai phụ trách”.

## 28. Restore/backup: owner thiếu không được phục hồi quyền và dữ liệu lỗi thời

Hệ DR có thể là nơi **data owner mơ hồ nhất**: operator biết backup vault, nhưng không biết quyền/công dụng từng field.

### Kịch bản D0–D2

```text
D0: Backup contains order R, delivery_phone version 10.
D1: Authorized deletion decision removes R.delivery_phone (v11).
D1: Business owner leaves; assignment becomes OWNER_STALE.
D2: Disaster recovery restores D0 in region B.
Risk: Old phone, old support grants and old ownership tags return.
Required: Apply current classification, IAM and deletion ledger v11
          before serving; require approved recovery authority.
```

**Không dùng owner record từ cùng snapshot D0 làm current authority**. Restore phải có khả năng truy xuất/đối chiếu **trusted current restrictions, approved recovery purpose, field/tenant access và holds**, dù owner chuyển giao. Nếu các inputs không khả dụng, giữ target **non-serving/quarantine** theo recovery policy và escalations; không bật lại raw endpoints để “khôi phục nhanh”.

### Những phép kiểm thực tế

- **Availability**: backup/version/incremental chain có phục hồi được, DR keys có đúng scope không?
- **Confidentiality**: CI/developer/vendor role ngoài scope không decrypt/restore raw Restricted.
- **Current policy**: Support masked, Finance không raw phone, tenant A không đọc B.
- **Deletion ledger**: old snapshot/replay không tạo lại field đã xóa.
- **Retention/hold**: backup immutable có căn cứ không bị xóa tùy tiện; expired copies có xử lý theo authority.
- **Copy inventory**: restore tạo sandbox/volumes/logs/exports mới, có lifecycle owner.
- **Evidence quality**: job succeeded không bằng secure recovery; provider `202` không bằng verified global erasure.
- **Cross-region**: region B có grants/processor/subprocessor và data locality riêng, không tự thừa hưởng chính sách A.

## 29. Bên thứ ba và SaaS: hợp đồng có owner khác dữ liệu có owner

Một trong những dạng ownerless nặng nhất là **“data đã gửi đối tác, nhưng contract owner không biết loại data”**.

| Nghĩa vụ | Data owner | Contract/vendor owner | Technical custodian |
| --- | --- | --- | --- |
| Mục đích và minimum fields | Đề xuất/duyệt trong authority. | Kiểm service purpose phù hợp hợp đồng. | Enforce projection/export. |
| Phân loại raw/derived data | Cùng steward và security. | Thông báo vendor/subprocessor về handling obligations. | Tags/encryption/ACL where possible. |
| Khu vực/recipients | Chấp thuận approved purpose/scope. | Contract/DPA/subprocessor review. | Region/egress restrictions. |
| Retention và hold | Xác định business record needs, consult records. | Flow-down/return/delete obligations. | Lifecycle jobs and verification. |
| Offboarding | Xác định dữ liệu phải trả/giữ/xử lý. | Vendor response, subprocessor confirmations. | Revoke OAuth, ETL, scheduled exports. |
| Sự cố ở provider | Assess affected data/purpose. | Vendor incident contacts and notices. | Contain grants/connections and capture metadata. |

**Có vendor manager không có nghĩa có data owner.** Người ký hợp đồng có thể không biết liệu full contact đã được gửi qua API/AI tool; ngược lại, data owner không thể tự coi external copies đã xóa chỉ vì hợp đồng hết hạn.

### Checklist đối tác khi ownerless

1. Stop unapproved new data transfer bằng export/recipient gates.
2. Map actual source fields, data categories, processors/subprocessors và regions.
3. Assign internal accountable owner và vendor contract owner đúng trách nhiệm.
4. Review existing DPA/contract, retention, training/data use, audit/return/delete requirements.
5. Revoke stale OAuth/service tokens/webhooks theo process, xác minh effective denial.
6. Request per-scope provider evidence/attestation, phân biệt observed và contract-only.
7. Theo dõi historical downloads, support attachments, backups và SaaS logs như copies.
8. Không phát raw PII trong vendor escalation ticket; dùng opaque refs và restricted process.
9. UNKNOWN/unobservable targets được ghi owner/residual risk/next review.
10. Thay ownership assignment không tự sửa các bản sao đã phát.

## 30. AI và dữ liệu dẫn xuất: không có owner cho embeddings vẫn là orphaned data

Trong AI workflow, dữ liệu có thể phân tán qua **prompt, retrieved chunks, model input/output, tool traces, vector index, OCR text, embeddings, summaries, evaluation datasets và vendor logs**. Một AI service có system owner không đủ; cần data use owner và source-data governance.

| Asset AI | Câu hỏi owner phải giải quyết |
| --- | --- |
| **Support summary** | Tóm tắt để phục vụ mục đích gì, chứa contact/incident secret không? |
| **Vector embeddings** | Nguồn Restricted nào, linkability, tenant/recipient scope? |
| **Prompt history** | Có cần lưu nguyên prompt hay metadata đủ? Ai duyệt retention? |
| **OCR extraction** | Ảnh/PDF chứa data category nào, downstream copies? |
| **Model evaluation set** | Synthetic-first hay production-derived có approved exception? |
| **Fine-tuning dataset** | Authority, data selection, lifecycle và model artifact obligations? |
| **Third-party AI logs** | Provider/subprocessor giữ gì, ở đâu, bao lâu, ai có thể đọc? |
| **Feedback/human review** | Reviewer được phép xem raw data nào, có audit không? |

Các câu “`embedding không thể đọc được`” hay “`vendor no-training`” **không đủ** để bỏ classification/retention. Derived data có thể còn linkable hoặc tái hiện thông tin. Nếu source owner rời đi, sản phẩm AI phải có **succession mapping** đến data owners/record restrictions; không được dùng source data cho use case mới chỉ vì derived asset có owner riêng.

## 31. Development/testing và CI: đội QA không tự trở thành owner của data production

Một CI job có thể tạo **bản sao không có owner** khi ingest production fixture để chạy test. Những đối tượng cần quản trị gồm DB clone, object exports, logs, JUnit XML, HAR, screenshots, Docker/OCI image layers, remote caches và self-hosted runner volumes.

### Chính sách mẫu

- **Synthetic-first**: tạo dữ liệu giả phù hợp schema/edge cases để kiểm code, không copy customer records thật.
- **Production-derived exception**: cần data source owner, purpose, transformation risk review, isolated environment và retention/disposition owner.
- **Trusted provenance**: `synthetic=true` tự khai không đủ; hash email/replace name vẫn có khả năng liên kết.
- **CI secrets**: không cấp production backup/KMS/raw DB read grants cho untrusted PR.
- **Artifact allowlist**: không upload wildcard `build/**` nếu có raw screenshots, SQL dumps hoặc HAR.
- **Technical controls**: network egress deny, IAM scoped, temp storage TTL/hold và metadata-only reporting.
- **Cleanup**: per-target copy/version, hold/recovery dependency check, async readback và independent orphan reconciler.
- **Independent test owner**: QA giữ testing lifecycle, data owner chịu trách nhiệm approved source purpose; cả hai có vai trò riêng.

Một pipeline “chạy xanh” chỉ có nghĩa các tests được thực thi trong scope; không tự chứng minh **fixtures hợp lệ, raw data không rò, retention và copies đã dọn xong**.

## 32. Migration, M&A và legacy labels tạo ra ownerless data

Sáp nhập hoặc chuyển nền tảng thường khiến asset ownership/label semantics bị mất:

- Source A có field `creator_user_id` là người tạo, không phải data owner.
- Source B đánh nhãn `PRIVATE` theo cách hiểu riêng, không có source taxonomy owner.
- Warehouse C gộp nhiều source contacts/invoices thành một raw table không có business data owner.
- Một app sunset nhưng Kafka topics/backups/exports vẫn còn.
- Legacy retention flag `KEEP` không biết là legal hold hay operation override.
- IAM group cũ bị bỏ, target có role rộng hơn, không ai chịu trách nhiệm approve.
- SaaS processor hợp đồng mới không phản ánh các bản copy historical.
- Owner spreadsheet có tên team đã giải thể; 30% rows được gán lại bằng script nhưng không có acceptance.
- AI vector index tạo từ source cũ và vendor support logs không được inventory.

**Migration checklist cần chuyển cả ownership semantics**, không chỉ database schema và nhãn. Một map `legacy_team=OPS` → `platform_team` có thể đổi technical custodian nhưng **không xác lập business purpose owner**. Không tự hạ RESTRICTED về INTERNAL hoặc đặt retention “vô hạn” khi chưa giải quyết legacy semantics.

### Quy trình chuyển

1. Inventory source owners/mandates, purpose/field category/retention, historical effective times.
2. Map candidate target organizational roles theo domain và decision scopes.
3. Require acceptance và independent validation, resolve conflicts.
4. Versioned transfer decision gắn source schema/asset/copy, không chép mù email.
5. Deploy approval routing/RACI, keep least-privilege PEP.
6. Test old/new grants, field/tenant rights và retention/hold.
7. Reconcile legacy backups/events/warehouse/vendor copies.
8. Keep UNKNOWN/partial cases with owner and review; don't claim all migrated.

## 33. Monitoring: đo ownership thực tế và tính hiệu lực, không chỉ NULL rate

Một dashboard đáng tin cần **mẫu số theo asset, field category, source-to-copy paths, tenant, region, recipient và action**.

| SLI/KPI | Cách hiểu đúng | Sai lệch thường gặp |
| --- | --- | --- |
| **Accountable owner coverage** | Eligible assets/decision scopes có accepted active owner. | Chỉ đếm non-null owner strings. |
| **Owner authority validity** | Scopes có verified mandate và delegates current. | “Có tên CEO” = mọi quyết định valid. |
| **Stale owner backlog** | Offboard/expired/invalid scope chưa transferred. | Gắn `owner=Platform` tạm rồi báo hết. |
| **Owner ambiguity rate** | Multiple conflicting accountable candidates trên cùng scope. | “Ai approve trước cũng được”. |
| **Purpose/field coverage** | Assets có approved purpose-to-field decision. | Dataset owner tồn tại nhưng purpose vẫn chung chung. |
| **Copy ownership coverage** | Derived/backup/vendor copies có accountable lifecycle refs. | Primary tables có owner nên mọi copy có owner. |
| **Retention/hold review backlog** | Targets due/under hold có records authority review. | Ownerless data giữ mãi hoặc dọn toàn bộ. |
| **Access/export negative tests** | Wrong role/tenant/field/raw sharing được deny ở PEP. | Catalog approval là enough. |
| **Alert assignment quality** | Findings được routing tới active responsible authority. | Ticket auto-assigned bot rồi nằm im. |
| **Time to owner acceptance** | Discovery→đúng owner được verified accepted. | Chỉ đo lúc điền người vào catalog. |
| **PEP/approval routing drift** | Registry đúng nhưng workflow hoặc grants vẫn stale. | “Đã đổi owner” tức đã đổi quyền. |
| **Unknown coverage** | Sources/vendors/regions/parsers chưa quan sát được. | Bỏ unknown khỏi denominator. |
| **Residual case age** | PARTIAL/UNKNOWN per-target còn tồn đọng theo risk. | Đóng ticket khi primary đã xử lý. |
| **Ownerless new data flow prevention** | Release gates cho schema, export, topic mới. | Chỉ làm cleanup trên data cũ. |

### Bốn phân loại phát hiện nên tách riêng

1. **Governance finding:** data owner không xác định hoặc authority không hợp lệ.
2. **Policy/control drift:** owner có nhưng PEP/contracts không theo quyết định.
3. **Blocked attempt:** người dùng thử export/thu thập thêm và PEP đã deny.
4. **Confirmed exposure/incident:** raw data thực sự được phát tới recipient ngoài scope.

**Owner missing không tự là confirmed data breach**; tuy nhiên khi không có owner và data đã public raw trái quyền, cần incident containment ngay, không đợi hoàn tất RACI.

## 34. Audit evidence và cảnh báo định tuyến đúng người

Một ownership decision hoặc finding nên có **metadata có thể tái kiểm**, nhưng không biến ticket/alert thành kho PII:

```json
{
  "event_kind": "DATA_OWNERLESS_ASSET_TRIAGED",
  "finding_ref": "owner_gap_demo_031",
  "asset_ref": "legacy_support_attachments",
  "copy_scope_ref": "document_store_backup_region_b",
  "data_category_ref": "SUPPORT_FREE_TEXT",
  "classification_ref": "RESTRICTED_CANDIDATE",
  "ownership_state": "OWNER_AMBIGUOUS",
  "risk_band": "HIGH_REVIEW",
  "authority_check_ref": "org_assignment_validation_v6",
  "purpose_review_ref": "support_case_handling_v4",
  "retention_and_hold_review_ref": "records_review_demo_18",
  "triage_owner_ref": "data_governance_steward",
  "escalation_ref": "cross_domain_ownership_arbiter",
  "enforcement_state": "NEW_RAW_EXPORT_DENIED",
  "copy_inventory_ref": "copy_lineage_demo_12",
  "evidence_ref": "metadata_only_evidence_demo",
  "unobservable_targets": [
    "external_vendor_archive_pending_attestation"
  ],
  "next_review_ref": "approved_review_window_demo",
  "raw_customer_values_in_evidence": false
}
```

### Evidence quality

- **Direct effective verification:** thử role/API/DB/recipient và đọc đúng state trong scope.
- **Registry record:** có assignment/approval/version và active identity được kiểm, nhưng chưa chắc PEP áp.
- **Provider/contract attestation:** vendor báo theo scope, không tự là readback mọi offline copy.
- **Unobservable/partial:** không biết bản nào hoặc chưa có sensor; vẫn có owner và hạn follow-up.
- **Restricted incident evidence:** nếu phải giữ raw sample có authority, lưu riêng với ACL/hold/retention; open ticket chỉ chứa refs.

**Giữ audit lâu không đồng nghĩa giữ mọi request body lâu.** Khi ownerless, thói quen “log thêm để chắc chắn” có thể làm nhân bản PII không kiểm soát. Nhãn metrics không nên chứa customer emails, subject IDs hay raw file names do người dùng nhập.

## 35. Runbook: phát hiện một kho dữ liệu vô chủ

Runbook này dành cho **tình huống có thật về ownership gap**, không tự động biến mọi trường hợp thành sự cố bảo mật. Khi có exposure thực tế, dùng quy trình incident với thẩm quyền phù hợp.

### Pha A — nhận diện và bảo vệ trạng thái hiện hành

1. Ghi `finding_ref`, asset/category/field/tenant, source/copy/version, risk và sensor coverage.
2. Phân biệt **OWNER_MISSING**, STALE, AMBIGUOUS, INVALID_SCOPE, DELEGATION_EXPIRED hay SOURCE_UNOBSERVABLE.
3. Kiểm owner từ catalog với active identity/mandate/acceptance; không tin tên người trong comment hoặc object tag.
4. Tìm data source/producer, business process, actual consumers và contract/records technical contacts.
5. Kiểm **current policy rights** và planned changes: new collection, raw export, vendor transfer, declassification, retention extension.
6. Giới hạn **high-risk new actions** theo approved fail-safe controls, không tự phá workflow có approvals còn hợp lệ.
7. Nếu public access/live secret exposure, dùng incident containment theo quyền: revoke link/grant, credential review, preserve scoped evidence.
8. Kiểm ngay **current deletion/retention/hold**, không để ownerless làm vô hiệu các quyết định đã được duyệt.
9. Không lấy raw customer dump để gửi nhóm chat hỏi owner; dùng metadata/opaque refs và restricted review khi cần.
10. Đưa finding vào triage queue có steward và escalation arbiter, không để `assignee=NULL`.

### Pha B — làm rõ domain và trách nhiệm

11. Dựng lineage primary→replica→cache→index→warehouse→log→backup→CI→vendor/AI.
12. Nhận diện **business process/purpose** từng nơi, phân biệt source data owner với recipient/export/contract owner.
13. Review risk theo sensitivity/category, data subjects/tenant scopes, public exposure, external recipients, copy count.
14. Đề cử **accountable owner** với mandate cụ thể, tránh gán platform admin làm business owner.
15. Giải quyết nhiều domain bằng **decision-scope ownership**, category delegation và governance arbiter.
16. Yêu cầu owner **nhận trách nhiệm bằng approval có hiệu lực**, nêu delegate, escalation và review date.
17. Review purpose-to-field necessity; loại bỏ trường/copy không cần **qua change/retention authority**, không xóa bừa.
18. Xác nhận records/privacy/security authority cho retention, legal hold, raw sharing và current deletion restrictions.
19. Ghi **versioned ownership assignment** cùng acceptance/authority, supersede old identity và chuyển workflow notifications.
20. Phân loại unknown/unobservable sources: không coi không có log là không có data.

### Pha C — triển khai, kiểm thử và đóng có giới hạn

21. Đồng bộ policy registry, API/export approvals, owners của topics/buckets/contracts/derived copies.
22. Revoke stale JIT/delegated approval rights, không tự mở DB SELECT cho owner mới.
23. Chạy **synthetic role/field/tenant/recipient negative tests**, kiểm actual JSON/CSV/event bytes và IAM/KMS.
24. Kiểm scheduled retention/deletion/hold/backup jobs vẫn đúng authority và không bỏ qua current ledger.
25. Theo dõi old snapshot/CDC replay/region B/warehouse/AI copies không làm sống lại deleted data.
26. Verify recipient/vendor processing/contract evidence ở scope quan sát được.
27. Rà alert routing: owner mới thực nhận finding/ticket và escalation hoạt động.
28. Đối chiếu số lượng eligible assets/copies với inventory, ghi gaps và missing scanner paths.
29. Đóng `OWNER_VERIFIED_IN_SCOPE` chỉ với accepted authority và tests; lưu PARTIAL/UNKNOWN có owner/risk/next review.
30. Đưa test chống orphan quay lại onboarding/CI/change procedures để giảm tái diễn.

### Case không được xử lý đơn giản

- **Asset có hold:** Không delete chỉ vì không có business owner; dùng records/incident authority.
- **Asset chứa credentials bị public:** Containment theo incident authority, không chờ transfer owner.
- **Production critical:** Không shutdown tất cả services chỉ vì directory outage; dùng approved continuity policy và review.
- **Vendor không thể enumerate:** Track contractual/indirect evidence, không tuyên bố global erasure.
- **Owner tranh chấp:** Governance arbiter phân quyết, không tự gán người bấm nút đầu tiên.

## 36. Test matrix: chứng minh ownership đã được khắc phục

| ID | Đối tượng | Điều kiện thử | Expected |
| --- | --- | --- | --- |
| O01 | Catalog | Asset mới không owner. | OWNER_PENDING, không tự VERIFIED. |
| O02 | Identity | Owner rời tổ chức. | Stale/reassignment trigger. |
| O03 | Authority | Technical admin claim business owner. | Reject nếu thiếu mandate. |
| O04 | Acceptance | HR gán role nhưng người được gán chưa accept. | PENDING_ACCEPTANCE. |
| O05 | Conflict | Hai owner cùng approve cùng scope trái nhau. | AMBIGUOUS + arbiter, không first-come-wins. |
| O06 | Delegation | Approval từ delegate đã hết hạn. | Deny/review. |
| O07 | Purpose | Field mới không có necessity decision. | Reject new high-risk collection. |
| O08 | Data category | Unknown field tự gán PUBLIC. | Restrict/review. |
| O09 | Recipient | New external raw export khi owner missing. | No delivery/deny. |
| O10 | Tenant | Support A đọc raw B. | Effective deny at API/DB. |
| O11 | Field | Support UI masked nhưng JSON raw phone. | Fail on response bytes. |
| O12 | Retention | Contact due, invoice retained. | Scoped disposition, no blanket delete/retain. |
| O13 | Hold | Owner missing + valid legal hold. | Preserve restricted evidence. |
| O14 | Deletion | Restore D0 after delete v11. | Apply current ledger before serving. |
| O15 | Cloud copy | DR region B no owner/sensor. | UNKNOWN with triage owner, not 100% coverage. |
| O16 | Vendor | SaaS contract active but data purpose owner missing. | Restrict new transfers and review existing copies. |
| O17 | CI | PR tries production backup read. | IAM/network effective deny. |
| O18 | Logs | DLP ticket contains customer sample. | Evidence minimization failure. |
| O19 | Alert routing | Ticket assigned deactivated mailbox. | Reroute to active steward/arbiter. |
| O20 | PEP drift | Owner transferred but raw grants unchanged. | PARTIAL until effective verification. |
| O21 | Governance | Exception approved retroactively. | No retrospective permission. |
| O22 | Coverage | 7 out of 40 eligible flows unobserved. | Denominator includes unknowns. |
| O23 | Cleanup | Job deletes orphan backup with recovery dependency. | Destructive action blocked. |
| O24 | Owner lookup outage | High-risk export without validated owner. | Fail-safe denied/review; no raw fallback. |
| O25 | Continuity | Existing approved shipping runs while owner transfer pending. | Approved continuity plan; do not broaden access. |

### Test data phù hợp

Các test nên dùng **synthetic customers, fake tokens không có hiệu lực, test tenants và isolated copy stores**. Một negative test “thử xuất full production customer profile” không nên thực sự phát data ra internet để xem detector có phản ứng hay không. Kiểm đúng điểm quyết định (PEP) và final bytes trong môi trường được kiểm soát.

### Kết quả cần tách

- **Ownership registry pass:** đúng owner/approval record, chưa chứng minh PEP.
- **PEP effective pass:** current rights/field/tenant/recipient tests đạt trong scope.
- **Lifecycle pass:** retention/deletion/hold đúng target version/copies có evidence.
- **Copy/vendor pass:** direct readback hoặc scope-aware attestation; unknown vẫn tồn tại.
- **Release governance pass:** onboarding/change bắt buộc owner và không còn bypass.
- **Residual:** tổ chức có thể chấp nhận risk trong authority phù hợp nhưng không đổi `UNKNOWN` thành `VERIFIED`.

## 37. Negative tests: bắt các đường dẫn tạo hoặc che giấu ownerless data

Bộ kiểm dưới mô phỏng **quản trị, dữ liệu, IAM/PEP, lifecycle và số liệu sai lệch**. Mỗi test phải ghi source/catalog scope, expected decision, observed behavior, evidence và owner của lỗi. Đừng kiểm bằng cách phát raw PII thật tới recipient không được duyệt.

| Tình huống | Input hoặc failure injection | Kết quả bắt buộc |
| --- | --- | --- |
| **NULL owner auto-public** | Asset không `owner_ref`, mapper chọn PUBLIC. | Reject/flag OWNER_MISSING; giữ protection. |
| **Default platform owner** | Mọi bảng không chủ gán `platform_admin`. | Chỉ technical custodian, không owner verified. |
| **Placeholder mailbox** | `unknown-team@internal` được coi accountable. | Pending with active mandate/acceptance check. |
| **Inactive identity** | Owner nghỉ việc nhưng `accepted` còn true. | OWNER_STALE và transfer escalation. |
| **Identity sync lag** | HR offboard trong lúc catalog chưa sync. | Authority reconciliation, risk-aware alert. |
| **Missing acceptance** | Candidate được gán nhưng chưa acknowledge. | Không marked verified. |
| **Self-assigned authority** | Caller ghi `owner_ref=caller` trong request. | Trusted registry denies self-assertion. |
| **Scope spoof** | User chỉ định owner của tenant khác. | Validate asset/tenant/category mandate. |
| **Stale delegate** | Exception approver đã hết quyền. | Deny/review, revoke effective permission. |
| **Role mismatch** | Technical admin duyệt business-purpose change. | Insufficient authority finding. |
| **Circular ownership** | Finance chỉ Platform, Platform chỉ Finance. | Arbiter escalation with decision scope. |
| **Two accepted owners** | Cùng action scope có approvals mâu thuẫn. | AMBIGUOUS, not first/last-wins. |
| **Single owner all fields** | `orders` gộp invoice/contact/secrets. | Field/category decision review required. |
| **Owner change no notification** | New owner không nhận DLP alerts. | Routing effective test fails. |
| **Owner change no version** | Old approval bị overwrite khỏi audit. | Immutable transfer history required. |
| **Old owner still JIT** | Previous approver vẫn có raw grant. | Effective revoke and negative test. |
| **Owner delegated export-all** | Steward nhận quyền bất kể purpose. | Delegation scope validation denies. |
| **Owner serves as auditor** | Cùng người propose/approve/verify downgrade. | SoD review required. |
| **Owner has DB root** | Newly assigned owner tự được admin grants. | No automatic privilege elevation. |
| **Vague purpose** | `future_analytics` được owner duyệt. | Necessity rework, not raw allow. |
| **Collect for later** | Signup thu GPS chính xác ngoài purpose. | Block/review new sensitive field. |
| **Wrong field allowance** | Finance reporting nhận `delivery_phone`. | Field contract deny and producer remediation. |
| **Client purpose header** | `purpose=SECURITY` để bypass. | Trusted purpose/identity lookup required. |
| **Hidden input field** | Mass assignment gửi `national_id`. | Strict schema rejection. |
| **Free-text secrets** | Support note chứa synthetic fake token. | Restricted handling and scan/coverage. |
| **Unknown category** | Field nested mới default INTERNAL. | UNKNOWN/review and protection floor. |
| **Label declassification** | Developer hạ Restricted→Public vì no owner. | Block unauthorized downgrade. |
| **Mask UI only** | Browser API vẫn trả raw phone. | Actual serialized response test detects. |
| **RLS-only assumption** | Finance đọc đúng row nhưng raw column. | Field-level deny/masked projection. |
| **Cross-tenant bulk query** | Support A query B qua report endpoint. | Tenant/record scope denial. |
| **Inherited IAM read-all** | Service account có SELECT toàn DB. | Effective grant test fails. |
| **KMS cross-account decrypt** | CI role giải mã backup tenant khác. | Explicit deny + audit metadata. |
| **Public object default** | Unowned bucket tạo object Public. | Storage access test/containment. |
| **Signed link expired** | Recipient đã tải file trước expiry. | Offline residual tracked, not erased claim. |
| **Ownerless Kafka topic** | Producer/consumers đổ responsibility cho nhau. | Register producer/data/consumer decision owners. |
| **Full ORM event** | `OrderEntity` chứa phone phát vào BI topic. | Contract gate blocks raw field. |
| **DLQ forgotten** | Retry queue giữ full original messages. | Include copy lineage/retention owner. |
| **Warehouse raw landing** | BI data owner chỉ ký aggregated report. | Raw landing owner/purpose review, restrict unnecessary data. |
| **Search stale contact** | Source field deleted, index vẫn trả raw. | Reconcile index and effective deny test. |
| **Redis old profile** | Cache giữ profile sau owner transfer. | Version/TTL/field controls and lineage. |
| **Vector unowned** | AI embeddings không có owner vì derived. | Derived data ownership and sensitivity review. |
| **AI no-training excuse** | Vendor giữ prompt logs dù “no training”. | Separate log retention/processor review. |
| **OCR attachment copy** | SaaS subprocessor retains extracted text. | Copy/contract/owner gaps tracked. |
| **CI synthetic claim** | Hashed production email fixture gắn synthetic. | Provenance review; no auto declassification. |
| **Test backup leak** | Untrusted PR tải full production snapshot. | IAM/network deny. |
| **CI artifact wildcard** | JUnit HAR/SQL dump public artifact upload. | Trusted allowlist/scanner, no raw. |
| **Docker layer retained** | COPY backup rồi RUN rm ở layer sau. | Layer/build-context policy flags. |
| **Unowned logs** | APM lưu full request bodies không có retention. | Observability owner and data minimization. |
| **PII metric label** | Email được đưa vào Prometheus label. | Reject instrumentation/high-cardinality risk. |
| **Scanner evidence leak** | DLP alert chứa full phone/token match line. | Metadata-only finding, restricted evidence. |
| **DLP false negative** | Scanner không đọc encrypted ZIP. | UNKNOWN coverage; no “clean”. |
| **DLP false positive** | Synthetic fake phone bị coi data breach thật. | Contextual review, scoped suppression. |
| **Ownerless archive `KEEP`** | Cleanup xóa vì không có owner. | Current hold/retention authority check. |
| **Invoice deleted with phone** | Generic delete toàn order. | Preserve authorized invoice, restrict/delete contact. |
| **Contact retained with invoice** | Giữ raw phone vô hạn nhờ invoice hold. | Per-field/record-type lifecycle. |
| **Hold missing owner** | Incident evidence hold không có contract. | Records authority escalation, no blind purge. |
| **Delete API 202** | Provider nhận job nhưng object vẫn active. | REQUESTED, not VERIFIED. |
| **Delete marker only** | Old object versions còn sống. | Per-version disposition status. |
| **Restore old snapshot** | D0 data phone v10 trở lại sau deletion v11. | Current ledger before serving. |
| **Replay stale event** | UPSERT v10 đến sau DELETE v11. | Version guard prevents resurrection. |
| **Old IAM restored** | DR failover bật lại support raw group. | Current IAM grants and role test. |
| **Region B missing** | Backup B không nằm trong inventory. | Coverage gap and owner, not 100%. |
| **Vendor owner mismatch** | Contract signer không biết raw export schema. | Data-purpose owner review. |
| **Offboarding incomplete** | OAuth revoked nhưng refresh/ETL còn active. | Test effective denial and remaining copies. |
| **External download** | Vendor offline file vẫn tồn tại sau link revoke. | Recipient lifecycle follow-up. |
| **Source delete enough** | Primary field null, warehouse/cache/backup còn. | Per-copy reconciliation required. |
| **Unowned cleanup script** | Cron không có technical/lifecycle owner. | Stop risky changes, assign authority. |
| **Exception retroactive** | Approved hôm nay để hợp thức hóa leak hôm trước. | Preserve historical finding, no retroactive permit. |
| **Exception never expires** | `debug_all=true` sáu tháng. | Expiry and post-use audit. |
| **Policy registry outage** | Owner lookup 500, API default permit. | Action-specific fail-safe without raw fallback. |
| **Business interruption** | On owner lookup outage, kill every approved read. | Continuity plan scoped by preapproved rights. |
| **PR edits validator** | CI test script tự đổi `exit 0`. | Trusted independent release gate. |
| **No alert assignee** | Finding queue có `assignee=null` mãi. | Steward/escalation assigned and monitored. |
| **Bot closed issue** | Owner not accepted, ticket closed by automation. | Verify acceptance and effective routing. |
| **Counter only** | Dashboard owner coverage 100% vì names non-null. | Measure active mandate, acceptance and scope. |
| **Missing scanner account** | Không quét region/vendor, no findings. | Denominator includes unknowns. |
| **Provider 404** | Low privilege list thấy empty. | Authorization/coverage check, no erasure proof. |
| **False closure** | Catalog owner updated, DB export still raw. | PEP effective tests before closure. |
| **Ownership rollback** | Deploy old config restores revoked grants. | Current authority and restrictions invariant. |
| **No owner after M&A** | Legacy team names không còn tồn tại. | Domain mapping/acceptance, not email substitution. |
| **Legal authority conflated** | Business owner tự bỏ legal hold. | Records/legal authority enforcement. |
| **Owner approves raw by default** | Người được gán có quyền export mọi data. | Least-privilege/no automatic read rights. |
| **Retention extension by neglect** | Ownerless archive để mãi vì không ai dọn. | Scheduled review/authority, not infinite keep. |
| **Destroy to reduce cost** | Unowned backup chain bị purge. | Block recovery dependency destruction. |
| **Opaque ref linkability** | Audit refs tự liên kết được subjects. | Treat refs as governed metadata. |

### Các bất biến cần kiểm tự động

```text
1. OWNER_VERIFIED requires active identity, mandate, acceptance and scope.
2. Technical custodian alone does not imply business data ownership.
3. Missing or conflicting owner cannot approve high-risk new data use.
4. Existing approved processing requires continuity, not arbitrary raw expansion.
5. Data classification and purpose decisions remain independent of owner field.
6. Current hold and deletion decisions do not disappear when owner is absent.
7. Per-field/record/tenant/recipient and per-copy lifecycle scopes matter.
8. Owner transfer cannot resurrect stale grants or deleted raw data.
9. Audit/CI/DLP findings must not create uncontrolled copies of PII.
10. UNKNOWN sources and copies remain counted with an accountable triage path.
11. A successful catalog assignment does not prove effective PEP behavior.
12. VERIFIED_IN_SCOPE cannot claim unseen vendor/backup/offline copies.
```

## 38. Case study: hệ thống đơn hàng đa tenant “không ai sở hữu” dữ liệu raw

**Bối cảnh giả định:** Một nền tảng thương mại điện tử vận hành Spring Boot, PostgreSQL, Kafka, Redis, OpenSearch, warehouse BI, object storage, CI/CD, SaaS helpdesk, AI summarizer và DR region B. Công ty vừa tái cơ cấu. Nhiều dữ liệu vẫn vận hành tốt về mặt kỹ thuật nhưng **data owner cũ đã nghỉ, các team mới chỉ nhận service uptime chứ không nhận quyền quyết định dữ liệu**.

### Thành phần và phạm vi dữ liệu

| Data element | Loại/nhãn minh họa | Mục đích có thể cần | Các owner cần phân định |
| --- | --- | --- | --- |
| `orders.order_ref` | Linkable business identifier. | Order processing, support/refund. | Commerce data owner, stewards. |
| `orders.amount_minor`, `currency` | Financial Record/Confidential. | Invoice, refund, revenue. | Finance/commerce record decision authority. |
| `orders.invoice_ref` | Financial Record/Confidential. | Record keeping và finance reconciliation. | Finance + records retention authority. |
| `orders.delivery_phone` | Personal Contact/Restricted. | Assigned shipping tasks. | Logistics contact-data decision authority. |
| `orders.delivery_address` | Personal Contact/Restricted. | Shipment fulfillment. | Logistics + third-party carrier review. |
| `support.case_note` | Free Text/Restricted candidate. | Assigned support case. | Support data owner + content review. |
| `auth_debug_token` | Credential/prohibited in routine logs. | Không cần trong business event/report. | Security/secret handling authority. |
| `event_trace_ref` | Linkable telemetry metadata. | Observability/security operation. | Observability evidence owner. |
| `deleted_contact_version` | Governance metadata. | Chống restore/replay contact đã xóa. | Lifecycle/deletion authority. |
| `support_embedding` | Derived/possibly linkable. | Approved semantic support retrieval. | AI use-case owner + source Support owner. |

**Một dataset có nhiều category, retention và quyền phục vụ khác nhau**. Không thể gán chung mọi field cho “team Java” vì họ chỉ duy trì service.

### Chuỗi sự kiện

1. Trước tái cơ cấu, Product owner A đã duyệt shipping purpose; owner A nghỉ việc mà không có transfer.
2. Catalog vẫn ghi `owner_email=A@old-domain`, hệ kiểm tra chỉ đánh giá non-null.
3. Engineering team nhận vận hành Spring Boot nhưng không được trao authority về purpose và retention.
4. Finance team sở hữu report doanh thu đã tổng hợp, từ chối nhận raw `orders`.
5. Logistics cần phone/address cho shipment active nhưng không xác nhận ownership của historical records.
6. Platform team quản lý database, KMS, backup và Kafka nhưng nói không chịu trách nhiệm “nội dung dữ liệu”.
7. Support team có quyền case-specific, nhưng API trả cả raw phone rồi UI mới mask.
8. Một endpoint `GET /reports/orders` dùng `SELECT *` vì không có field contract/owner phê duyệt.
9. Kafka event `OrderUpdated` xuất full entity bao gồm contact và support notes cho BI.
10. Warehouse region A chứa raw contact dù báo cáo chỉ cần amount/currency/period.
11. Một shadow pipeline replicate warehouse sang region B; catalog không có bản sao này.
12. Redis lưu full customer profile và OpenSearch index cho phép tìm theo phone, không có người duyệt.
13. SaaS helpdesk dùng OCR và AI summaries; subprocessor/vendor backup không vào data map.
14. AI embeddings được gắn `INTERNAL` vì “không phải dữ liệu rõ chữ”; chưa có data owner.
15. CI tạo test fixtures từ production snapshot, đổi email thành hash rồi gọi synthetic.
16. CI logs chứa full JSON lỗi; artifact ZIP/HAR/screenshot được upload lên shared store.
17. Object export CSV được gửi tới đối tác analytics; signed link hết hạn nhưng vendor đã tải offline.
18. `orders_backup_D0` chứa phone version v10; ở D1 có deletion quyết định version v11.
19. Tại D2, DR restore D0 khôi phục raw phone v10 và grants Support cũ.
20. Billing có invoice hợp lệ phải giữ theo records policy, nhưng phone đã hết purpose.
21. Team hạ label `RESTRICTED` thành `INTERNAL` để tránh DLP alerts khi chưa tìm thấy owner.
22. Compliance report nói “100% datasets owned” vì mọi bảng có email, không xác minh active identity.
23. Người phân tích phát hiện raw phone ở warehouse nhưng không biết phải gửi incident ticket cho ai.
24. Một script `cleanup_orphaned_tables` định xóa mọi bảng không có owner và cả incremental backup chain.
25. Một incident hold đang active trên một invoice; người viết cleanup chưa kiểm hold.
26. Contract của vendor hết hạn nhưng OAuth refresh token/scheduled exports còn chạy.
27. DLP collector ở region B không hoạt động nhưng dashboard hiện zero findings.
28. Product đề xuất dùng toàn bộ support notes để training AI mới, không có approval.
29. Một temporary exception `debug_all=true` còn hiệu lực 6 tháng vì không ai review.
30. Governance board yêu cầu có kế hoạch khắc phục **không ngừng toàn bộ giao hàng, không xóa chứng từ/backup hợp lệ và không mở rộng raw access**.

### Minh họa các đường “không ai nhận ownership”

```mermaid
flowchart TD
    SRC[("Orders source DB")] --> API["Spring API: reports/support/shipping"]
    SRC --> EVT[("Kafka OrderUpdated / DLQ")]
    SRC --> BK[("DR backup region B")]
    SRC --> RED[("Redis and Search indexes")]
    EVT --> WH[("Raw warehouse A/B")]
    API --> OBJ[("CSV export / signed links")]
    API --> SVC["SaaS helpdesk / OCR / AI"]
    SVC --> DER[("Summaries, embeddings, vendor backups")]
    SRC --> CI["Prod-derived fixture / CI artifact"]
    CAT["Catalog: owner ref points to offboarded user"] --> GAP{"OWNER_STALE"}
    GAP --> GOV["Steward + governance arbiter"]
    GOV --> DEC["Scope-specific accountable assignments"]
    DEC --> PEP["Purpose/tenant/field/recipient gates"]
    PEP --> API
    PEP --> EVT
    PEP --> WH
    PEP --> RED
    PEP --> OBJ
    PEP --> SVC
    PEP --> BK
    DEC --> AUD["Actual behavior tests + per-copy evidence"]
```

### Nhiệm vụ người học

1. Phân biệt **business data owner**, **system owner**, **platform custodian**, **records owner** và **incident commander** của hệ thống.
2. Xác định các dấu hiệu owner **MISSING**, **STALE**, **AMBIGUOUS** và **SCOPE_INVALID**.
3. Viết governance finding dựa metadata, không sao chép raw customer rows.
4. Đề xuất **decision-scope RACI** cho Contact, Invoice, Support Notes, Credentials, Revenue Report và Derived AI.
5. Thiết kế **owner assignment** có nominated, accepted, active mandate, delegation, effective version và successor.
6. Nêu những high-risk actions phải chặn khi owner chưa xác định: new export, raw share, AI training, declassify, prod-derived fixture.
7. Chọn những routine approved flows có thể tiếp tục **với policy hiện hành** trong khi giải quyết ownership.
8. Lập **purpose-to-field matrix** cho Finance, Shipping, Support và Refund.
9. Giải thích vì sao owner mới không tự có quyền raw SELECT hoặc KMS decrypt.
10. Viết data contract thay `SELECT *` và full `OrderEntity` trong HTTP/Kafka.
11. Thiết kế negative test Support UI masked nhưng network JSON có raw phone.
12. Thiết kế tenant A/B access tests và kiểm inherited DB grants.
13. Kiểm tra vì sao warehouse giữ phone không được hợp thức hóa bằng việc gắn đúng RESTRICTED.
14. Lập source-to-copy inventory gồm Redis, Search, Kafka/DLQ, warehouse A/B, SaaS/OCR/AI, CI, backup, offline CSV.
15. Thiết kế procedure xóa contact nhưng giữ invoice có căn cứ và incident hold.
16. Viết restore test D0→D1→D2 với current deletion ledger v11, không hồi sinh phone.
17. Giải thích vì sao `DELETE_REQUESTED` và một backup delete marker chưa đủ chứng minh đã xử lý mọi versions.
18. Đề xuất cách xử lý vendor offboarding có refresh token, scheduled ETL, support backups.
19. Thiết kế CI synthetic-first, không cho untrusted PR truy cập production backup.
20. Lập cơ chế escalation khi Finance/Platform/Logistics tranh ownership.
21. Đề xuất dashboard denominator đúng để phát hiện unobservable region B và vendors.
22. Viết incident containment plan cho suspected public raw export trước khi có owner chính thức.
23. Xác định vai trò security/legal trong việc bảo toàn invoice evidence và tránh xóa cả backup chain.
24. Thiết kế transfer acceptance và routing alerts sau tái cơ cấu.
25. Đề xuất KPI phân biệt owner accepted, PEP effective, copy reconciled và residual unknown.
26. Viết closure statement có giới hạn, nêu owner, scope, tests và những bản offline/vendor còn chưa xác minh.

### Quyết định không được làm ngay

- **Không** xóa cả bảng `orders` chỉ để giảm unowned storage.
- **Không** giữ raw phone vô hạn vì invoice còn retention obligation.
- **Không** tự map toàn data sang `INTERNAL` khi owner đã offboard.
- **Không** bật raw read/export cho Finance/Support chỉ vì họ đồng ý nhận ownership.
- **Không** đưa backup production vào CI để tạo bằng chứng.
- **Không** coi object link revoke, provider ACK hoặc vendor certificate là global erasure proof.
- **Không** tuyên bố không có vi phạm chỉ vì region B mất sensor.
- **Không** tự disable toàn bộ checkout/fulfillment khi identity registry mất kết nối nếu các policy đã duyệt còn cho phép continuity.

## 39. Hướng giải case study: chuyển từ “team chịu trách nhiệm mơ hồ” sang kiểm soát thực

| Nhóm vấn đề | Quyết định governance | Kiểm soát và bằng chứng |
| --- | --- | --- |
| Owner A offboard | Mark STALE; steward escalates; successor accepts scoped assignment. | Active identity/authority test, approval version và routing acceptance. |
| Orders nhiều category | Accountable commerce owner + delegates theo Contact/Invoice/Notes. | Purpose/field ownership matrix và no-conflict approvals. |
| Finance raw phone trong report | Finance purpose chỉ được amount/currency/period; owner review raw necessity. | Schema projection và negative HTTP/CSV test. |
| Support raw phone qua JSON | Require source-side masked view/assigned case scope. | Network response synthetic marker absent. |
| Kafka full entity | Producer/consumer owners approve event contract. | Contract test, no raw phone trong BI topic/DLQ. |
| Warehouse raw A/B | Assign data product owner, assess need and disposition per target. | Per-region copy/field access + retention evidence. |
| Redis/Search | Source/derived use owner và current delete propagation. | No stale raw result after deletion/replay. |
| AI embeddings/SaaS | Approved AI use owner, support source owner, vendor contract owner. | Input/derived category, purpose/retention/recipient tests. |
| CI production-derived fixture | Data source owner approval required; default synthetic. | CI IAM deny, verified provenance, artifact allowlist. |
| Backup/DR region B | DR custodian + source owners + records authority. | KMS/restore current IAM/ledger tests and copy inventory. |
| Invoice vs phone | Distinct retention/hold decisions; delete/restrict phone according authority. | Invoice preserved, deleted contact absent after restore. |
| Public export recipient | Restrict unapproved sharing, discover downstream copies and contract. | Effective revoke, recipient residual owner, not false erasure. |
| Legacy `INTERNAL` downgrade | Reclassify from trusted category and content, independent review. | RESTRICTED floor + actual field/recipient denies. |
| Vendor offboarding | Revoke refresh/ETL/webhooks, review backups and subprocessors. | Effective access tests and scope-aware attestations. |
| Alert routing | Send to active steward/owner with governance escalation. | Assigned ticket action, no circular queue. |
| Region B missing sensor | Mark UNKNOWN and expand provider observation. | Denominator/heartbeat + per-target evidence. |
| Cleanup script | Disallow wildcard delete without current hold/recovery checks. | Test exact copy/version, deny active hold and chain deletion. |

### Plan theo pha, không đòi một lần khắc phục mọi thứ

**Pha 0 — Containment:** Với public export/live token nghi lộ, security/incident team hạn chế quyền và giữ evidence trong authority được duyệt. Với ownerless high-risk new sharing, chặn mở rộng. Không xóa DR/invoice có holds.

**Pha 1 — Ownership resolution:** Catalog source/copies; governance arbiter phân domain/field decision rights, successor nhận assignment. Cập nhật accepted owner identities và RACI, giữ prior history.

**Pha 2 — Minimization engineering:** Thay full `OrderEntity` bằng projections/events, giảm raw contact ở warehouse/log/CI, source-side masking, tenant/recipient grants và current deletion ledger.

**Pha 3 — Lifecycle and vendors:** Per-field/record retention, reconcile copies/backup, controlled restoration, vendor access/attestations, AI derived assets. Unknown evidence được báo rõ.

**Pha 4 — Assurance:** Negative tests các PEP, role/tenant/field/recipient, restore anti-resurrection, CI provenance, owner alert routing, policy deployment version và per-copy states.

**Pha 5 — Prevention:** Require owner acceptance cho new data products, fields, exports và external recipients; offboarding/HR event revalidation, unknown coverage metrics và periodic review.

### Closure report minh họa

```json
{
  "finding_ref": "ownerless_orders_demo_031",
  "state": "PARTIAL_VERIFIED_WITH_RESIDUALS",
  "source_asset_ref": "commerce_orders",
  "ownership": {
    "business_accountable_ref": "commerce_owner_assignment_v8",
    "contact_decision_ref": "logistics_contact_delegate_v4",
    "invoice_records_authority_ref": "finance_records_authority_v6",
    "support_data_ref": "support_data_delegate_v3",
    "assignment_acceptance_verified": true
  },
  "effective_controls": {
    "finance_raw_contact_denial": "PASS",
    "support_masked_network_response": "PASS",
    "cross_tenant_access_denial": "PASS",
    "deletion_v11_restore_test": "PASS",
    "ci_production_backup_denial": "PASS"
  },
  "copy_reconciliation": {
    "primary": "VERIFIED_IN_SCOPE",
    "warehouse_region_a": "VERIFIED_IN_SCOPE",
    "warehouse_region_b": "UNKNOWN_SENSOR",
    "offline_vendor_export": "CONTRACTUAL_FOLLOWUP",
    "ai_support_archive": "REVIEW_REQUIRED"
  },
  "residual_triage_owner_ref": "enterprise_data_governance",
  "evidence_ref": "metadata_only_case_evidence_demo",
  "contains_raw_customer_values": false
}
```

**Báo cáo đúng là PARTIAL khi còn region/vendor copies chưa kiểm**, dù các owner assignments và PEP tests trong scope khác đã đạt. Một công bố “100% compliant” lúc này sẽ che khuất rủi ro.

## 40. Bài tập vận dụng và câu hỏi tự kiểm tra

### Bài tập A — RACI cho doanh nghiệp nhiều domain

Một dataset chứa invoice, shipping contact, support notes và fraud flags. Hãy thiết kế ma trận decision rights theo category/purpose/action; chỉ ra data owner, steward, technical custodian, records authority, security và auditor. Phải giải quyết xung đột giữa Finance và Logistics thay vì gán `everyone`.

### Bài tập B — owner đã offboard

Danh bạ HR báo owner A inactive, nhưng API approval queue vẫn gửi email A. Hãy thiết kế workflow chuyển assignment, routing, version history, JIT revoke, effective tests và xử lý khi successor không chấp nhận.

### Bài tập C — thiếu owner tại giờ cao điểm

Owner registry bị outage, Checkout vẫn có approved shipping purpose và IAM grants còn hợp lệ. Thiết kế degraded mode phân biệt **routine approved order read** với **new raw export/declassification**, tránh cả fail-open và arbitrary total outage.

### Bài tập D — mục đích dữ liệu và quyền truy cập

Finance có bảng `orders` đã được owner mới ký nhận, nhưng muốn query `SELECT *` để làm báo cáo doanh thu. Đề xuất purpose-to-field necessity, field projection và negative tests ở DB/API/CSV.

### Bài tập E — legal hold và deletion

Có một invoice under hold, phone có deletion decision mới hơn snapshot; cleanup script muốn xóa row/cả backup. Hãy xây per-field/record disposition, recovery dependencies, effective read and restore test.

### Bài tập F — SaaS orphaned copies

Một vendor support archive không biết account owner; provider chỉ đưa certificate chung. Lập contract/processor/region/retention map, phân biệt direct/attested/UNKNOWN evidence và follow-up owner.

### Bài tập G — AI derived data

Một vector store được tạo từ helpdesk tickets và không có owner từ khi project pilot kết thúc. Hãy xác định source and AI use-case owners, purpose, classification/derived retention, tenant ACL, logs/prompt/embedding copies và deletion propagation.

### Bài tập H — CI backup copy

QA có production DB dump đã thay tên khách, gọi là synthetic. Hãy đưa provenance controls, re-identification review, CI key/network restrictions, isolated DR drill exceptions và cleanup evidence.

### Bài tập I — dữ liệu catalog không đầy đủ

Có 80 primary tables, tất cả `owner_ref != NULL`; nhưng 12 Kafka topics, 3 SaaS processors và DR region B không có inventory. Xây denominator và KPI thật, phân tích vì sao “100% owned” sai.

### Bài tập J — quy trình phê duyệt bị bypass

Developer có thể edit YAML `owner_ref` trong PR rồi ký exception cho raw export. Thiết kế trusted ownership registry, SoD, release gate, independent reviewer và test self-approval denial.

### Bài tập K — chủ tạm thời và hard-deadline

Steward được chỉ định triage một archive Restricted nhưng chưa xác định domain owner. Viết giới hạn chức năng của steward: containment/lineage/retention review vs raw export/declassification/long-term business purpose; đề xuất escalation.

### Bài tập L — kiểm toán và phản biện

Tổ chức tuyên bố “ownerless assets = 0; data minimization hoàn tất”. Hãy đưa ít nhất 15 câu hỏi kiểm audit: authority, acceptance, classification, purpose, PEP, copy lineage, retention, holds, CI, AI, vendors, backups, sensor coverage, unknown residuals.

### Câu hỏi nhanh

1. “Không có data owner” khác thiếu `owner_email` như thế nào?
2. DBA hoặc cloud administrator có mặc định là data owner không?
3. Business/process owner và data steward khác nhau ra sao?
4. Data custodian có quyền xác định lawful retention một mình không?
5. Data owner có tự quyền xem mọi raw Restricted records không?
6. Tại sao một người được nominated chưa được coi accepted owner?
7. Khi owner offboard, dữ liệu có tự trở thành Public hoặc phải xóa không?
8. Khi có hai accountable owners cùng scope, nên giải quyết thế nào?
9. Làm sao phân chia ownership cho contact và invoice trong cùng order?
10. Vì sao owner asset không thay thế purpose-to-field decision?
11. Owner đã phê duyệt data use có thay legal/security review không?
12. Điều gì xảy ra khi một external recipient không có approved owner?
13. Khi owner registry outage, new raw export nên xử lý ra sao?
14. Những approved operations nào có thể cần continuity trong giai đoạn chuyển owner?
15. Vì sao `owner_ref IS NOT NULL` không chứng minh coverage thật?
16. Copy nào thường bị bỏ sót ngoài primary DB?
17. Dữ liệu AI/embedding có cần owner và retention không?
18. “No training” có đồng nghĩa vendor không giữ logs/backup không?
19. Vì sao signed link expiry không chứng minh offline file bị xóa?
20. RLS có tự che column Restricted không?
21. Đường test nào chứng minh API Support đã mask ở network?
22. Thế nào là legal hold có authority và scope?
23. Vì sao không xóa entire order chỉ vì phone hết purpose?
24. Restore snapshot cũ cần current ledger/permission nào?
25. Tại sao việc gán owner mới không tự cập nhật PEP và IAM?
26. Khi DLP report có raw contact, evidence nên lưu ở đâu?
27. Có thể dùng untrusted PR code làm independent privacy validator không?
28. Khi owner transfer, legacy history nên được giữ thế nào?
29. Thế nào là `OWNER_SCOPE_INVALID`?
30. Vì sao metrics gắn email/subject IDs nguy hiểm?
31. Những đầu mối nào cần tham gia vendor offboarding?
32. Làm sao xử lý unknown cloud region/vendor backup?
33. `DELETE_REQUESTED` khác `VERIFIED_IN_SCOPE` ở đâu?
34. Vì sao blocked attempt chưa chắc là data exposure?
35. Một dashboard ownership đúng cần denominator theo những scope nào?
36. Những quyết định nào cần SoD và exception expiry?
37. Khi chưa có owner, incident containment có bắt buộc đợi không?
38. Cần điều kiện nào để đóng ownership finding?
39. Mô tả một test chống stale role khi restore backup.
40. Liệt kê 10 cách hệ thống có thể có owner giả.

**Mẫu trả lời đầy đủ:** Với mỗi asset/field/copy, nêu **source và lineage – category/label – business purpose – accountable accepted authority – steward/custodian – actor/tenant/recipient – retention/hold/deletion – effective PEP – copy inventory – tests/evidence – unknowns và escalation**.

## 41. Các cách “chữa” sai khiến anti-pattern kéo dài

**“Gán Platform làm owner của tất cả data.”** Platform là custodian; thiếu quyền quyết định purpose/category/retention của từng domain.

**“Đặt email vào catalog, coi như có owner.”** Active identity, mandate, scope, acceptance và reviews mới có ý nghĩa.

**“Tự động gán người tạo bảng làm owner.”** Người tạo bảng có thể là contractor, CI service account hoặc đã offboard.

**“Lấy người trả lời email đầu tiên làm accountable owner.”** Quyền quyết định không do first-response và tránh conflict.

**“Mọi người cùng chịu trách nhiệm.”** Nếu không định nghĩa decision scope và arbiter, chẳng ai chịu trách nhiệm cuối.

**“Owner mới được cấp DB read-all để kiểm kê.”** Có thể review metadata/projections mà không cần raw read-all.

**“Security chịu trách nhiệm tất cả data vì liên quan bảo mật.”** Security đặt controls, không thay business necessity/records authority.

**“Cứ gắn RESTRICTED cho toàn bộ orphaned data là xong.”** Protection floor chỉ giải quyết một chiều, chưa có purpose/lifecycle owner.

**“Owner không rõ nên hạ label INTERNAL để khỏi chặn workflow.”** Silent downgrade tạo raw exposure.

**“Owner không rõ nên mở mọi export để team nào cần tự lấy.”** Bypass purpose/recipient approvals.

**“Owner không rõ nên xóa mọi bảng để tối thiểu hóa.”** Phá invoices, incident evidence, recovery dependencies.

**“Owner không rõ nên giữ vô hạn.”** Không có retention authority, tăng copy/PII burden.

**“Legal hold được giữ, nên mọi team đều được đọc.”** Preservation không tự là broad reuse.

**“Một bảng một TTL chung đủ cho mọi field.”** Contact, invoice, notes và audit có policy khác.

**“Có owner của primary thì tất cả replicas/exports/AI có owner.”** Copy/recipient lifecycles cần trách nhiệm riêng.

**“Owner của app cũng là owner của data gửi vendor.”** Contract/recipient/source data use cần authority rõ.

**“Owner của warehouse chịu trách nhiệm cho mọi dữ liệu raw họ nhận.”** Cần purpose/projection và source owner input, không miễn producer.

**“DLP không có alert nghĩa data an toàn.”** Sensor/parsers/regions có thể không quan sát được.

**“CI dùng data đã hash nên tự thành synthetic.”** Production-derived linkability vẫn cần review.

**“Chỉ cần UI che phone.”** API/CSV/broker/log vẫn có thể lộ raw.

**“Một người duyệt exception, áp policy và tự đóng finding.”** Không đáp ứng SoD cho risk cao.

**“Exception có thể không hạn vì lúc nào cũng cần debug.”** Cần bounded scope, expiry và post-use review.

**“Đã sửa catalog thì incident đã được xử lý.”** Phải kiểm actual PEP/recipient/copies và residuals.

**“Chỉ cần revoke signed link là xóa mọi copy.”** Recipient offline downloads còn có thể tồn tại.

**“Backup immutable nên luôn được restore phục vụ raw.”** Current restrictions và deletion ledger trước serving.

**“Restore job thành công chứng minh quyền đúng.”** Business, IAM/tenant/field và deletion tests độc lập.

**“Xóa source rồi không cần xét search/cache/warehouse.”** Per-target lineage và disposition vẫn cần.

**“Owner mới có thể retroactively approve raw exposure.”** Không được làm biến mất historical violation.

**“Vendor certificate chung là proof hết mọi backup.”** Evidence grade/scope/unknowns khác nhau.

**“Đặt owner vào một nhóm nhưng nhóm đã giải thể.”** Identity/offboarding và transfer triggers bắt buộc.

**“Dashboard 100% vì không còn NULL.”** Coverage và authority validity chưa được chứng minh.

**“Không có owner làm lý do vô thời hạn cho business risk exception.”** Escalation phải có owner, deadline và governance decision.

## 42. Checklist loại bỏ anti-pattern “Không có data owner”

- [ ] Liệt kê data sources, assets, fields, record types, tenants, processing activities và copies.
- [ ] Bổ sung system, dataset, file, nested field, event, logs, cache, search, backup, AI và vendor data inventory.
- [ ] Mỗi data product có responsible business domain và RACI theo decision scope.
- [ ] Phân biệt data owner, business process owner, steward, technical custodian, privacy/legal/records và security authority.
- [ ] Không dùng resource admin/bucket owner/service account làm business data owner tự động.
- [ ] Mỗi accountable owner assignment có active identity, mandate, scope, acceptance và effective version.
- [ ] Có independent approver/arbiter khi owner conflict hoặc high-risk downgrade.
- [ ] Hệ thống phát hiện owner STALE, MISSING, AMBIGUOUS, INVALID_SCOPE và DELEGATION_EXPIRED.
- [ ] Owner chuyển việc/offboard tái định tuyến approvals, alert và exceptions kịp thời.
- [ ] Governance steward có quyền triage, nhưng không tự raw export/declassify ngoài authority.
- [ ] New fields/purposes có necessity assessment và lower-data alternative review.
- [ ] Classification/category theo field/record/asset có source/label version, unknown không default Public.
- [ ] Purpose-to-field matrix có actor/action/tenant/recipient/time và raw/masked/aggregate policies.
- [ ] API/serializer dùng explicit DTO/projections thay full entity khi có sensitive fields.
- [ ] RLS/ABAC và column masking/permission được kiểm riêng với synthetic personas.
- [ ] Không cấp raw DB/KMS/export quyền chỉ vì một người nhận owner role.
- [ ] New sensitive collection/raw sharing/external export/declassification có owner approval gate.
- [ ] Existing approved critical flows có continuity controls theo policy; không default broad permit.
- [ ] Policy registry/owner directory outage có action-specific safe fallback và observability.
- [ ] Từng copy có source owner, copy steward/custodian, purpose, recipient, retention/hold, lifecycle và evidence.
- [ ] Broker/DLQ/CDC events có producer/consumer owner, không mặc định serialize full entity.
- [ ] Search/cache/warehouse có field minimization, tenant ACL, deletion propagation và rebuild plan.
- [ ] Logs/metrics/APM/SIEM không routine ghi raw PII/live tokens hoặc subject IDs trong tags.
- [ ] Scanner/tickets không copy full match line; restricted evidence có authority/retention riêng.
- [ ] Test/CI ưu tiên synthetic, production-derived data cần exception, provenance và isolation.
- [ ] Shared/untrusted CI không có production backup decrypt/read/export grants.
- [ ] CI artifacts/HAR/SQL dump/OCI layers/volumes/caches được inventory và cleanup đúng scope.
- [ ] AI prompts, embeddings, OCR, summaries, evaluations, model artifacts có source/derived owner rõ.
- [ ] SaaS/vendor/subprocessor copies có recipient/contract owners, DPA/region/retention và evidence quality.
- [ ] Offboarding vendor thu hồi effective OAuth/SSO/webhook/ETL access, theo dõi offline data copies.
- [ ] Retention được duyệt theo record/field type, purpose, trigger và records/legal authority.
- [ ] Current holds có scope/authority, không tự biến thành full raw access hoặc infinite keep.
- [ ] Khi contact cần delete, invoice/evidence hợp lệ không bị xóa theo.
- [ ] Deletion ledger version được áp lên primary, CDC, warehouse, search/cache và recovery.
- [ ] Old backup/restore không hồi sinh deleted fields hoặc revoked grants.
- [ ] Cleanup/destructive jobs kiểm exact target/version, current hold và recovery dependencies.
- [ ] `DELETE_REQUESTED` không bị gọi là global verified erasure.
- [ ] Governance/identity transfer có immutable history, delegates, effective window và routing tests.
- [ ] High-risk temporary exceptions có independent approval, expiry, JIT và post-use review.
- [ ] Ownership alert queues có triage owner thật và escalation arbiter, không vòng lặp vô hạn.
- [ ] Incident containment có thể thực hiện đúng authority trước khi xác định business owner, không xóa evidence.
- [ ] KPI đo owner acceptance/authority và PEP effectiveness, không chỉ count non-null tags.
- [ ] Denominator/coverage tính cả unobservable cloud accounts, regions, vendors, parser formats.
- [ ] Bài test negative bao phủ owner spoof, wrong scope, expired delegate, raw field, retention/hold và backup restore.
- [ ] Owner mapping approved không đồng nghĩa production PEP deployed; cần actual readback/role and output tests.
- [ ] Finding closure có exact scope, per-copy evidence và PARTIAL/UNKNOWN residual owners.
- [ ] Sau tái cơ cấu, M&A, schema/product changes và provider change đều trigger ownership review.
- [ ] Không tự chạy STEP 6 Content QA chuyên môn khi chỉ được giao STEP_4 WRITE/readback kỹ thuật.

## 43. Tổng kết

**Không có data owner** là anti-pattern nền tảng của **data classification và data minimization**: dữ liệu vẫn có thể được lưu và xử lý bình thường, nhưng **thiếu người/đơn vị đủ thẩm quyền chịu trách nhiệm về mục đích, loại dữ liệu, nhu cầu tối thiểu, quyền chia sẻ, retention, hold và disposition**. Một tên người trong catalog hoặc tài khoản cloud admin không tự là owner hợp lệ; cần **active identity, mandate, accepted assignment, decision scope, delegates và lịch sử chuyển giao**.

Khắc phục đúng không phải “gán đại Platform làm owner”, “hạ nhãn để bớt lỗi”, “giữ mãi” hay “xóa hết”. Tổ chức cần **inventory và source-to-copy lineage, governance arbiter/RACI, owner acceptance, purpose-to-field approvals, policy-as-code + PEP thực thi thật, current retention/deletion/hold authority, synthetic negative tests và theo dõi unknown coverage**. Khi owner nghỉ việc, current restriction/hold và quyền hợp lệ không biến mất; khi có raw exposure, incident containment vẫn phải diễn ra theo authority hiện hành.

**Một asset chỉ được coi đã xử lý vấn đề ownership trong phạm vi công bố khi có owner phù hợp đã nhận trách nhiệm, approval routing và effective controls được kiểm chứng, các copies liên quan có lifecycle owner và bằng chứng, còn những vùng chưa quan sát được đều có trạng thái PARTIAL/UNKNOWN, người phụ trách triage cùng kế hoạch xử lý rõ ràng**.









