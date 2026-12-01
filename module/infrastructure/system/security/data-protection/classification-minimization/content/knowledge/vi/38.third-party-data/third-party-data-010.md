# Offboarding data: kiểm soát dữ liệu khi chấm dứt quan hệ với bên thứ ba

**Offboarding data** là quá trình **xác định, chuyển trả hoặc di chuyển, hạn chế truy cập, xử lý lưu giữ và xóa dữ liệu** khi tổ chức ngừng dùng một nhà cung cấp, nền tảng SaaS, đối tác tích hợp, đơn vị xử lý dữ liệu hoặc một subprocessor; đồng thời **xác minh hành động thực tế và quản lý những bản sao không thể xác nhận đã được xóa**. Quy trình không kết thúc khi hủy subscription, đóng tài khoản hoặc nhận email “Your workspace is deleted”: dữ liệu có thể còn trong **API logs, exports, object storage, search index, backups, support tickets, data warehouse, AI traces, thiết bị của người nhận và các nhà thầu phụ**.

Bài thuộc chương **Third-party** của dịch vụ `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, tập trung **phân loại và tối thiểu hóa dữ liệu theo mục đích**, kiểm soát phạm vi chia sẻ, masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ **log, bản sao, dữ liệu kiểm thử** trong toàn vòng đời. Trọng tâm của offboarding là xử lý đúng **quyền, nguồn dữ liệu, bản dẫn xuất, mục đích lưu giữ, thời hạn, vai trò pháp lý/hợp đồng và khả năng chứng minh** — không chỉ xóa bản sao đang nhìn thấy trong giao diện vendor.

> **Nguyên tắc:** Không thực hiện `DELETE ALL` chỉ vì hợp đồng chấm dứt; cũng không giữ mọi dữ liệu mãi mãi vì vendor “có thể cần”. Trước khi dừng dịch vụ, cần **kiểm kê đúng dataset và từng bản sao, xác minh nguồn/nhãn, chọn dữ liệu thật sự phải chuyển trả, kiểm retention/hold/obligations, thu hồi đường truy cập theo thứ tự an toàn và có chứng cứ disposition theo từng đích**. Tuyên bố “đã xóa hết” chỉ được dùng khi phạm vi và bằng chứng đủ; phần chưa thể kiểm phải giữ trạng thái **PARTIAL/UNKNOWN** có owner.

**Mục tiêu học tập:** Người học có thể phân biệt offboarding vendor với xóa tài khoản và data-subject deletion; lập bản đồ controller/processor/subprocessor và data flow; quản trị return/export, migration và disposition; xử lý source/derived/backup/telemetry/AI artifacts; thiết kế cutover không làm rò hoặc mất dữ liệu bắt buộc; thu hồi token/SCIM/OAuth/SSO/webhook/shared links; xét legal/contract hold và retention; viết data offboarding manifest, policy YAML, SQL/PostgreSQL, Java/Spring Boot pseudocode, JSON API, sơ đồ Mermaid; xây runbook, negative tests, case study và checklist.

**Giới hạn bài học:** Mọi thời điểm, policy ID, tên hệ thống và mẫu cấu hình dưới đây là **minh họa**, không phải lời khuyên pháp lý hay cam kết tính năng của nhà cung cấp nào. Quan hệ controller/processor, quyền hoàn trả, thời hạn retention, localization, xóa backup và nghĩa vụ thông báo phụ thuộc **hợp đồng, DPA, quy định có hiệu lực, data category và từng mục đích**. Những ví dụ về API, SQL, YAML và Java cần xác minh trước khi dùng production. Bước viết này **không chạy Content QA chuyên môn của STEP 6**.

## 1. Offboarding data là gì và điều gì khiến nó khó hơn “cancel service”?

Một doanh nghiệp có thể ngừng hợp đồng CRM, helpdesk, payment analytics hoặc cloud storage vì thay hệ thống, hết dự án, yêu cầu an toàn thông tin, sáp nhập hoặc vendor vi phạm điều khoản. Trong thời gian sử dụng, vendor có thể đã nhận:

- **Thông tin định danh liên hệ:** email, phone, address, account/subject refs.
- **Dữ liệu giao dịch:** đơn hàng, invoice refs, payment reconciliation, refunds.
- **Dữ liệu hỗ trợ:** ticket body, attachments, free text, screenshots, recordings.
- **Dữ liệu kỹ thuật:** access tokens, API requests, webhook payloads, audit logs, IP, trace IDs.
- **Dữ liệu dẫn xuất:** search index, vector embeddings, risk scores, aggregates, segmentation.
- **Dữ liệu vận hành:** backups, snapshots, replicas, DLQ/retries, caches, diagnostic exports.
- **Dữ liệu nhóm phát triển:** production-derived test fixture, training sample, CI artifacts.
- **Metadata có thể liên kết:** tenant IDs, link tokens, object names, custom labels, timestamps.

Một lệnh “Delete workspace” có thể chỉ xóa **primary application records**. Trạng thái của **support escalation files, subprocessors, logs, archive, payment/financial records và bản sao đã tải** có thể khác, hợp pháp hoặc không theo chính sách/quan hệ cụ thể.

### Câu hỏi của một offboarding có kiểm soát

1. **Dữ liệu nào đã chia sẻ?** Bao gồm field, file, event, metadata và dữ liệu dẫn xuất.
2. **Ai chịu trách nhiệm?** Controller/processor, vendor operator, subprocessor, internal system owners.
3. **Đang ở đâu?** Primary, replica, region, support portal, storage/CDN, backup, employee downloads.
4. **Vì sao giữ?** Business use, return/migration, approved retention, legal hold hay không còn purpose.
5. **Ai được nhận dữ liệu hoàn trả?** Internal destination/processor mới, quyền và lawful transfer scope.
6. **Cần tiếp tục nghiệp vụ gì?** Open cases, invoice records, dispute evidence, incident response.
7. **Cần ngừng truy cập khi nào?** API keys, SSO/SCIM, service accounts, webhooks, URLs, recipients.
8. **Có thể chứng minh gì?** Provider state, export validation, recipient sign-off, deletion confirmation.
9. **Phần nào không thể xác minh?** External downloads, proprietary backup/DR, vendor subprocessors.
10. **Ai theo dõi residual?** Owner, due date, risk, contractual follow-up và governance closure.

**Kết quả mong muốn** là một tập quyết định có evidence **per dataset/copy/purpose**, không phải một cờ `vendor_offboarded=true` vô điều kiện.

## 2. Phân biệt offboarding vendor, data subject deletion và hủy quyền truy cập

| Hoạt động | Phạm vi | Điều không tự giải quyết |
| --- | --- | --- |
| **Vendor offboarding** | Toàn bộ hoặc phần dữ liệu/luồng đã giao cho vendor khi ngừng quan hệ. | Có thể cần vẫn giữ invoice/evidence đúng nghĩa vụ; nhiều copy ngoài vendor. |
| **Data subject deletion/restriction** | Hồ sơ/trường của một subject theo quyết định có căn cứ. | Không tự xóa mọi account/văn bản/hóa đơn thuộc tổ chức. |
| **Revoke OAuth/API key** | Cắt một đường truy cập hiện có. | Không xóa data vendor đã ingest hoặc export. |
| **Disable SSO/SCIM user** | Chặn user mới đăng nhập/đồng bộ. | Service accounts, cached sessions, API tokens, shared links còn sống. |
| **Cancel subscription** | Ngừng quyền dịch vụ/thanh toán theo điều khoản. | Không cam kết return, storage deletion hay backup purge. |
| **Delete primary tenant** | Xóa workspace/records tại tầng SaaS hiện tại. | Log, backup, subprocessor và third-party exports có thể khác. |
| **Return/export data** | Trả bản có thể tiếp tục dùng theo contract. | Không tự xóa source, bản đã chia sẻ và dữ liệu thừa trong export. |
| **Retention/hold** | Duy trì phần dữ liệu có căn cứ. | Không biện minh giữ raw data ngoài phạm vi hoặc toàn bộ SaaS tenant. |
| **Verified disposition** | Đối chiếu việc xử lý tại đích được quan sát. | Không chứng nhận copies ngoài quyền hoặc vendor không cho audit. |

**Không xử lý một yêu cầu subject-level bằng hành động vendor-wide** nếu có thể phá dữ liệu hợp lệ; cũng không dùng vendor offboarding như cách bỏ qua quyết định xóa field đã tới hạn.

## 3. Quan hệ dữ liệu: controller, processor, subprocessor, independent third party

Để giao việc và xác định ai có quyền yêu cầu trả/xóa, phải phân loại **vai trò thực của mỗi bên trong luồng dữ liệu cụ thể**, không chỉ dựa tên “vendor”.

| Vai trò theo một hợp đồng/luồng | Điều cần xác minh | Rủi ro khi hiểu sai |
| --- | --- | --- |
| **Bên quyết định mục đích/cách xử lý (controller tương ứng)** | Ai xác định purpose, retention, disclosure, nghĩa vụ với subject? | Giao quyền xóa/giữ sai đối tượng. |
| **Bên xử lý thay mặt (processor tương ứng)** | Chỉ dẫn xử lý, trả/xóa, bảo mật, audit, subprocessors, hỗ trợ subject requests. | Vendor dùng dữ liệu ngoài chỉ dẫn hoặc không trả đúng scope. |
| **Subprocessor** | Chuỗi nhà thầu phụ, mục đích, địa điểm, điều khoản dòng chảy. | Xóa primary nhưng chưa xử lý OCR/AI/CDN/backup. |
| **Independent third party/recipient** | Dữ liệu đã chia sẻ với mục đích độc lập, quyền và obligations riêng. | Tuyên bố vendor có thể xóa mọi bản sao đối tác. |
| **Joint arrangement (nếu có)** | Quyết định chung và trách nhiệm giữa các bên. | Thiếu owner cho hoạt động offboarding/subject requests. |
| **Internal service owner** | Inventory, cutover, business continuity, evidence, sign-off. | Không ai theo dõi API/webhook/warehouse còn sống. |

**Một vendor có thể có nhiều vai trò cho những tập dữ liệu khác nhau.** Ví dụ xử lý ticket content theo chỉ dẫn nhưng có mục đích lưu một số billing/anti-fraud operational records riêng; phải **phân tách dữ liệu và căn cứ**, không gán cùng một quy tắc xóa cho mọi thứ.

### Các loại văn bản và bằng chứng phải rà soát

- Hợp đồng dịch vụ, DPA và phụ lục bảo mật được áp dụng.
- Data map, Record of Processing, system inventory, vendor/subprocessor list.
- Data ownership, portability/export assistance, end-of-term assistance.
- Retention schedule, backup restoration, security incident obligations.
- Data residency/transfer, cross-border processors, nơi support team truy cập.
- Confidentiality, deletion certification, audit rights, evidence requirements.
- Licensing/ownership đối với dữ liệu dẫn xuất, model output, training/evaluation artifacts.
- Settlement, invoice, dispute, legal hold và business continuity commitments.

**Không tự điền thời hạn giữ/xóa của luật** khi chưa có jurisdiction và legal review; các tham chiếu trong policy phải trỏ tới quyết định có thẩm quyền.

## 4. Trigger và các kiểu exit: không phải lúc nào cũng đóng toàn vendor

Các trigger phổ biến:

1. **Hết hạn hợp đồng** và không gia hạn.
2. **Thay SaaS** hoặc migrate sang cloud/processor mới.
3. **Ngừng một tính năng/integration** nhưng còn dùng dịch vụ khác.
4. **Offboard một tenant/team/project** trong tài khoản vendor chung.
5. **Vendor security incident** khiến phải thu hẹp/chấm dứt chia sẻ.
6. **Subprocessor thay đổi** không đáp ứng yêu cầu đã phê duyệt.
7. **Data purpose kết thúc**, cần xóa một loại dữ liệu nhưng vẫn giữ vendor.
8. **M&A hoặc thay ownership**, định tuyến data controller/recipient mới.
9. **Data residency/contract changes**, cần chuyển dữ liệu đúng khu vực.
10. **Service failure/failover exit**, cần lấy bản return dù service đang gián đoạn.

### Phạm vi phải đủ mịn

| Scope | Ví dụ | Điều cần lưu ý |
| --- | --- | --- |
| Vendor-wide | Ngừng SaaS helpdesk hoàn toàn. | Hàng nghìn records, hỗ trợ, subprocessor, backups và external shares. |
| Tenant/workspace | Offboard một tổ chức trong hệ multi-tenant. | Không xóa tenant khác hay shared metadata ngoài scope. |
| Feature/integration | Tắt AI summarization hoặc Slack export. | Derived data/model traces có thể tồn tại khác core ticket store. |
| Dataset/data category | Chỉ offboard personal contact nhưng giữ invoice. | Field masking/minimization và retention khác nhau. |
| Recipient/channel | Ngừng webhook to partner A. | Replay/retry/DLQ và preexisting exports. |
| Region/account | Rút dữ liệu khỏi region không phù hợp. | Backups, support access, replication và key locality. |

**Trong SaaS chung nhiều tenant**, một nút “delete organization” có thể tác động shared resources, audit trail và account billing; mọi hành động phải có **exact tenant/resource/record scope** và dependency review.

## 5. Data inventory: từ field tới copy, recipient và mục đích

Offboarding chỉ kiểm được khi có **source-to-copy lineage**. Một bảng cần lưu không chỉ danh sách hệ thống mà cả **nội dung và quyền thực tế**:

| Đối tượng | Ví dụ | Cần hỏi |
| --- | --- | --- |
| Primary records | Contacts, tickets, invoices, notes. | Category/owner/purpose/tenant/retention? |
| Unstructured files | PDF, Office, images, voice, attachments. | OCR, embedded metadata, hidden sheets/versions? |
| API/webhook events | Order updates, contact sync, error payload. | Headers, keys, retries, recipients, versions? |
| Integration credentials | OAuth grants, API keys, webhooks, service principals. | Ai cấp, còn hoạt động hay bị copy vào log? |
| Derived/search | Summaries, vectors, index, categories, risk scores. | Có thể liên kết/khôi phục subject, ai sở hữu? |
| Logs/telemetry | IP, trace ID, request payload, access logs. | Operational purpose, retention, exports? |
| Support operations | Cases, support attachments, remote session recordings. | Vendor support/subcontractors còn bản copy? |
| Backup/DR | Snapshots, archives, replicas, cold storage. | Retention/restore gate, key ownership? |
| Third-party targets | Subprocessors, BI/SaaS exports, reports, recipients. | Who can delete, audit, certify? |
| Development/test | Test fixtures, staging clones, QA screenshots. | Có raw production-derived, TTL, cleanup? |
| External recipients | Offline CSV/PDF, email attachments, partner downloads. | Điều khoản disposition, không thể thu hồi trực tiếp? |

### Data map tối thiểu cho từng copy

- `asset_ref` và `copy_ref` ổn định, tránh raw customer name.
- `source_system_ref`, `vendor_ref`, `tenant_scope_ref`, `dataset_version_ref`.
- `classification_ref`: sensitivity/category, record/field granularity.
- `processing_purpose_ref`, `contract_basis_ref`, `retention_policy_ref`.
- `recipient_processor_ref`, `subprocessor_ref`, `region_ref` nếu có.
- `copy_kind`: primary, replica, cache, log, backup, export, AI trace, attachment.
- `owner_ref` và dữ liệu về access/permissions cùng ngày kiểm cuối.
- `return_required`, `delete_required`, `hold/ref` theo decision có version.
- `disposition_state`, `evidence_ref`, `unknown_gaps`.

**Không được suy “không có dữ liệu” chỉ từ một API list rỗng**, vì quyền truy cập, scopes, phiên bản, quyền của vendor hoặc hidden archives có thể chưa cho phép enumerate.

## 6. Phân loại: một vendor có nhiều loại dữ liệu với vòng đời khác nhau

| Data category | Purpose ban đầu | Exit action cần xét |
| --- | --- | --- |
| Shipping contact | Fulfillment. | Return only if still needed; xóa raw ở vendor sau purpose/hold review. |
| Customer support note | Support/case investigation. | Selective export/return, redaction free text, ticket attachments, retention. |
| Invoice/contract record | Financial/contract obligation. | Return cho records cần tiếp tục; giữ có căn cứ nếu nghĩa vụ tồn tại. |
| Authentication token | Connector/service access. | Revoke/rotate and invalidate sessions; handle token copies. |
| Billing metadata | Vendor account/legal billing. | Có thể thuộc purpose/retention khác customer payload. |
| Security audit trail | Incident/forensic/security purpose. | Hold/chain-of-custody, restricted evidence. |
| Derived aggregate | Analytics. | Review linkability/recipient and lawful retention, không auto Public. |
| AI embeddings/summaries | Search/summarization. | Treat as derived data; deletion/index/model obligations cần xác minh. |
| Support screenshot/HAR | Troubleshooting. | Có thể chứa raw PII/secret; xử lý cả attachments và ticket exports. |
| QA/test clone | Development support. | Default không dùng raw production; cleanup independent copies. |

**Không nên lấy sensitivity của cả vendor account làm retention cho từng field.** Cũng không mặc định **mã hóa, hashing, tokenization hoặc masking** biến data thành anonymous và được phép giữ mãi. Nếu còn mapping, khả năng liên kết hoặc nội dung riêng, cần tiếp tục đánh giá category và purpose.

## 7. Bản đồ luồng offboarding end-to-end

```mermaid
flowchart TD
    OWN["Internal business/data owner"] --> GOV["Exit inventory + policy decisions"]
    LAW["Contract/DPA/retention/hold decisions"] --> GOV
    VND[("Vendor primary SaaS workspace")] --> EXP["Approved return/export pipeline"]
    VND --> SUB[("Subprocessors: OCR/AI/CDN/logs")]
    VND --> BK[("Vendor backups/replicas")]
    VND --> TEL[("Vendor telemetry/support records")]
    VND --> SH[("External downloads/shared links")]
    EXP --> SAFE["Validate, minimize and transfer securely"]
    SAFE --> NEW[("Approved successor system")]
    GOV --> EXP
    GOV --> STOP["Stop new ingestion / revoke access"]
    GOV --> DIS["Per-copy delete/retain/return plan"]
    DIS --> VND
    DIS --> SUB
    DIS --> BK
    DIS --> TEL
    DIS --> SH
    NEW --> REV["Integrity/business/permission checks"]
    DIS --> VER["Provider/subprocessor evidence"]
    REV --> CLOSE["Reconciliation with residual owners"]
    VER --> CLOSE
    STOP --> CLOSE
```

**Không đọc sơ đồ như mô hình bảo đảm xóa thực tế.** Các đích vendor/subprocessor có khả năng truy cập, evidence và retention riêng; target không thể xác minh phải giữ `UNKNOWN/CONTRACTUAL_FOLLOWUP` cho đến khi có cơ sở tốt hơn.

## 8. Các pha vận hành: discovery → freeze → return → revoke → dispose → verify

| Pha | Mục tiêu | Exit criteria |
| --- | --- | --- |
| **0. Plan** | Scope, owners, contract, data category/purpose/hold, successor readiness. | Signed offboarding manifest. |
| **1. Discover** | Inventory sources/copies, access routes, subprocessors, geo, artifacts. | Known gaps và owner được ghi. |
| **2. Contain/freeze** | Ngăn dữ liệu mới không cần được gửi tới vendor. | New writes/sync/routing được kiểm soát có thể quan sát. |
| **3. Return/migrate** | Lấy đúng dataset/fields cần thiết và chuyển an toàn. | Destination data verified theo mục đích, không oversharing. |
| **4. Cutover/revoke** | Chuyển traffic và cắt quyền/integration cũ. | No unauthorized access, retry/mirror/replay được xem. |
| **5. Dispose/retain** | Xóa/giữ đúng bản theo decision, legal holds và target semantics. | Per-copy applied/partial states với chứng cứ. |
| **6. Verify/close** | Kiểm recipient, backups, subprocessors, incidents, residual risk. | Honest closure for scope + follow-up có owner. |

**Các pha có thể chồng nhau**: khi có sự cố phải thu hồi quyền khẩn cấp trước migration đầy đủ; khi rút dịch vụ bình thường có thể cần **return trước revoke** để bảo toàn nghiệp vụ. Tuy nhiên luôn áp **containment hạn chế dữ liệu mới** và **authorization theo từng bước**, không mở dữ liệu/credentials rộng chỉ vì cutover khó.

## 9. Data return không đồng nghĩa lấy “mọi thứ vendor có”

Tổ chức cần quyết định chính xác **tập dữ liệu nào phải nhận lại** theo hợp đồng, mục đích, data retention/portability và sự cần thiết cho business continuity. Một full tenant dump có thể kéo theo:

- Dữ liệu hết mục đích hoặc không có căn cứ chuyển sang processor mới.
- Deleted/restricted subject data trong exports/snapshots cũ.
- Free-text PII/credentials bị đính vào notes/attachments.
- Vendor secrets, session IDs, internal support traces hoặc operational metadata.
- Các bản ghi duplicate, records từ tenant khác, archived versions.
- Hidden worksheets, embedded document metadata, linked object URLs.
- Analytics features và inferred categories chưa được phê duyệt.
- Internal security findings/incident content không nên gửi cho hệ successor rộng quyền.

### Quy trình return có tối thiểu hóa

1. Xác định **approved purpose và record/field type**, không mặc định `SELECT *`.
2. Tạo **return manifest** chứa schema/content version, filters, allowed fields/recipient, retention và evidence.
3. Chọn **phạm vi time window, tenant, active/open cases, records cần giữ** theo policy.
4. Xử lý **retention/deletion/hold restrictions** trước export; cấm tái đưa deleted fields.
5. Dùng **protected export execution** (vendor API/job có quyền phù hợp, không đưa raw vào log).
6. Mã hóa và truyền qua **trusted destination**, keys/transport/recipients phân tách.
7. **Validate actual bytes**: schema, counts có hạn chế inference, file integrity, duplicates, categories và hidden content.
8. Dùng **idempotent import + replay ordering** và staged quarantine, không mở quyền broad mặc định ở successor.
9. Kiểm **business correctness** (open cases, invoice lineage), row/tenant/purpose access, data minimization tại đích.
10. Chỉ khi return được xác nhận đúng scope mới giải phóng dependencies/cắt read grants mà không phá dữ liệu cần thiết.

**Export success không chứng minh dữ liệu đã được xóa ở vendor**. Việc trả/xóa là hai bước có căn cứ khác nhau, mỗi bước có approval, trạng thái và chứng cứ.

## 10. Hợp đồng dữ liệu khi chuyển hệ thống thay thế

Một data return contract nên mô tả:

| Trường | Ví dụ minh họa | Vì sao quan trọng |
| --- | --- | --- |
| Dataset ref | `support_open_cases_v5`. | Không nhầm toàn tenant. |
| Source snapshot/time | Approved checkpoint/watermark. | Đối soát thay đổi trong cutover. |
| Schema version | `support_export_schema_v5`. | Chặn field mới ngoài contract. |
| Allowed fields | `case_ref`, `status`, `assigned_team_ref`. | Chỉ lấy dữ liệu thực sự cần. |
| Restricted fields | `contact_phone` khi purpose hợp lệ. | Cần quyền riêng, masking hoặc tách export. |
| Excluded fields | tokens, unrelated notes/metadata. | Ngăn data oversharing. |
| Tenant/record scope | `tenant_opaque_demo`, approved case filter. | Không rò qua cross-tenant. |
| Recipient/destination | Trusted successor account/region. | Bind quyền và data locality. |
| Format/encoding | JSONL/CSV/Parquet theo contract. | Tránh hidden/truncated data và injection. |
| Encryption/keys | Owner-approved transport/envelope. | Không dùng link public chứa token. |
| Deletion ledger watermark | Latest trusted restriction state. | Tránh phục hồi deleted records. |
| Return verification | Manifest digest, counts, validation report. | Bằng chứng target nhận đúng version. |
| Post-return disposition | Delete/retain with holds. | Không bỏ sót source/vendor copies. |

### CSV/Office và injection/hidden content

Khi return qua CSV/Excel, dữ liệu nhập từ người dùng có thể chứa nội dung khiến spreadsheet tự xử lý như formula. Mọi file import/export cần **schema parsing, escape phù hợp, kiểm hidden sheets/comments và policy với executable/formula-like content**, không chỉ regex email. Không mở file dữ liệu không tin cậy trong môi trường có credentials production mà chưa qua kiểm soát.

## 11. Tránh rò khi export, transport và staging

- **Không trả raw dữ liệu qua email/chats công cộng** hoặc paste vào ticket để “nhanh”.
- Cấp **export-specific action grant** hẹp theo dataset/field/tenant/recipient và hết hạn.
- **Mã hóa khi truyền và khi lưu**, key grants theo workload được phép; không ghi key trong ZIP name, URL query hoặc CI logs.
- Nếu dùng presigned URLs, hạn chế TTL/recipient/truy cập theo capabilities, **không xem hết hạn link là xóa file**.
- Staging/temporary object có **owner, classification, retention, file list và cleanup** riêng.
- Chặn **full request/response logging**, debug SQL binds và DLP match snippets trong transfer jobs.
- Scans chạy trên final artifact **đúng bytes/version**; đối chiếu manifest/digest và xử lý unsupported formats.
- Nếu file lớn được chia chunks, đánh số/version, kiểm đủ chunks và không giữ orphaned partial uploads.
- Thực hiện **checksum/integrity verification** và application-level semantic checks; checksum khớp không chứng minh quyền/field schema đúng.
- Import vào successor bằng **least privilege** và quarantine nếu mâu thuẫn classification/tenant/schema.
- Lưu minimal audit metadata, không duplicate raw exported rows vào evidence store.

## 12. Cuối cùng phải cắt các đường ingress/egress cũ

Một account vendor đã đóng nhưng một integration vẫn có thể **gửi dữ liệu mới** hoặc **đọc dữ liệu ở source** qua nhiều đường:

| Đường truy cập | Phải xem khi offboard |
| --- | --- |
| OAuth grants/refresh tokens | Revoke consent/grants, kiểm tokens còn sống và quyền API ở resource server. |
| API keys/service accounts | Rotate/revoke; phân biệt vendor-specific và shared credentials. |
| SSO/SAML/OIDC | Disable application/assignments, sessions, IdP enterprise app và deprovisioning. |
| SCIM/user sync | Dừng provisioning, xử lý identities còn quyền qua group hoặc local auth. |
| Webhooks/callbacks | Remove subscriptions, endpoints, signing secrets, retries/DLQ. |
| ETL/CDC connectors | Stop sync, snapshot/backfill, permissions, retry tasks và raw landing copies. |
| Storage buckets/shared links | Revoke object grants, bucket policies, service principals, signed URLs. |
| CI/CD integrations | Remove tokens/secrets/build jobs/report uploads và vendor artifacts. |
| Network/VPN/peering | Revoke narrowly scoped access, firewall rules, workload certificates. |
| Support access | Revoke delegated accounts, temporary remote sessions và support export links. |
| Subprocessors | Flow-down offboarding notices, access revocations và copies disposition. |
| Billing/admin roles | Tách quyền billing/evidence hợp lệ khỏi data-plane raw access. |

**Không xóa shared secret tùy tiện** nếu làm gián đoạn các tích hợp hợp lệ khác. Cần inventory **key ownership và dependency graph**; mục tiêu là chặn quyền vendor cũ, chuyển hoạt động tới successor an toàn và xử lý những credentials đã phát tán.

## 13. Thứ tự cutover: tránh tạo mất dữ liệu hoặc giữ quyền quá lâu

Một cutover bình thường có thể:

1. **Khóa scope**: data contracts, field/record list, approved recipients, owner.
2. **Tạo checkpoint/watermark** cho dữ liệu cần return và các updates sau checkpoint.
3. **Bật dual-read/dual-write chỉ nếu có kế hoạch đã duyệt**, tránh kéo thêm raw PII sang nhiều nơi vô ích.
4. **Ngừng tạo event mới ngoài purpose** tới vendor cũ, nhưng giữ read/export window được phê duyệt.
5. **Chuyển return dataset** qua channel được cấp quyền; validate bytes và target semantics.
6. **Đối soát incremental deltas** và deletion/restriction ledger.
7. **Chuyển traffic/consumer endpoint**, kiểm business continuity và quyền ở successor.
8. **Cắt ingress/egress ở vendor cũ**, revoke credentials, webhooks, SSO, delegated access.
9. **Ngừng replay/retry/DLQ** có khả năng tạo dữ liệu mới tại vendor.
10. **Kích hoạt per-copy deletion/retention plan**, hold, backlog và subprocessor notices.
11. **Đối chiếu audit/traces/network** rằng không còn calls tới connector cũ trong scope được đo.
12. **Đóng offboarding theo evidence** và giữ residual ledger với owner/next review.

### Khi cần emergency offboarding

Nếu vendor bị xâm nhập hoặc quyền truy cập đang gây rủi ro nghiêm trọng, có thể phải **revoke ngay** và chuyển sang business continuity mode; không vì thiếu full export mà tiếp tục cho attacker access. Việc lựa chọn phải do incident/operational authority thực hiện, có ghi **business impact, snapshot/restore options, unresolved return scope và communications**.

## 14. Data disposition matrix: return, delete, retain, restrict, verify

Một quyết định offboarding phải tách **hành động xử lý** theo loại dữ liệu, bản sao và mục đích; không dùng `DELETE_VENDOR=true` áp lên toàn bộ hệ.

| Điều kiện | Disposition chính | Điều phải kiểm |
| --- | --- | --- |
| Hồ sơ còn cần ở successor | `RETURN_THEN_DELETE_SOURCE` nếu được duyệt. | Field allowlist, integrity, quyền recipient, deletion ledger. |
| Dữ liệu đã hết purpose, không có hold/obligation | `DELETE_OR_DEIDENTIFY_AS_APPROVED`. | Từng copy và evidence; không giữ vì backup tiện. |
| Đang có legal/security hold có thẩm quyền | `RESTRICT_AND_RETAIN_SCOPED`. | Hold scope, storage ACL, review/expiry, không dùng làm mục đích khác. |
| Vendor giữ billing/transaction record riêng có căn cứ | `RETAIN_VENDOR_SCOPED` theo đánh giá vai trò. | Categories, purpose, lawful retention, người có quyền. |
| Secret/API token đã chia sẻ với vendor | `REVOKE_ROTATE_AND_REVIEW_COPIES`. | Credential vẫn hoạt động? Logs/snapshots chứa token? |
| Analytics aggregate cần xuất lại | `RETURN_AGGREGATE_ONLY` nếu đáp ứng use case. | Nhóm nhỏ/khả năng liên kết, contract, recipients. |
| Raw support attachment không còn cần | `DELETE_VENDOR_AND_SUBPROCESSOR_COPIES`. | Support escalations, attachments, OCR index, logs, backup policy. |
| Dữ liệu đã gửi ngoài vendor tới recipient độc lập | `RECIPIENT_DISPOSITION_WORKFLOW`. | Vendor không tự xóa offline copy ở đối tác. |
| Copy không thể enumerate/audit | `UNKNOWN_OR_CONTRACTUAL_FOLLOWUP`. | Evidence limit, owner, deadline, risk/compensating controls. |
| Business records cần migrate nhưng full export quá rộng | `MINIMIZED_STAGED_RETURN`. | Tách loại record/field, không `SELECT *`. |

### Không xem delete, anonymize và crypto-erasure là từ đồng nghĩa

- **Delete**: yêu cầu xử lý dữ liệu tại target theo semantics vendor, có thể còn backup/replica theo policy.
- **Redact/mask**: giảm hiện diện field khi cần hiển thị; nếu có raw copy khác thì vẫn phải xử lý.
- **Anonymize**: phải đánh giá khả năng tái nhận diện dựa threat model, context và residual data; **hash/token hóa không tự là anonymous**.
- **Crypto-erasure**: chỉ có ý nghĩa trong thiết kế key granularity và key lifecycle thực sự loại bỏ khả năng giải mã của các ciphertext liên quan; nếu shared key, backup key hoặc plaintext copies còn, không được tuyên bố erasure.
- **Restrict**: hạn chế read/processing; có thể là bước hợp lý khi cần giữ chứng cứ/hợp đồng nhưng không còn purpose vận hành.
- **Return**: tạo một bản copy mới ở successor; phải tự có classification/retention/owner và permission.

## 15. Retention và legal hold khi vendor rời hệ thống

Nhãn `RESTRICTED` **không nói dữ liệu phải xóa vào ngày nào**. Quyết định retention cần:

1. **Record type và field scope**: contact khác invoice; support note khác audit log.
2. **Trigger cụ thể**: end of fulfillment, ticket closure, contract termination, incident closure.
3. **Purpose** của từng bản copy: business service, audit, billing, recovery, support, investigation.
4. **Legal/regulatory/contract basis** áp dụng, do người có thẩm quyền xác nhận.
5. **Hold**: điều kiện tạo, phạm vi/actor phê duyệt, review và hết hold.
6. **Subprocessor/bản bên ngoài**: quy tắc flow-down và khả năng audit.
7. **Hệ thống đích**: primary, logs, backups, replicas, exports, recipients, AI artifacts.
8. **Cách bảo vệ khi giữ**: access, encryption/key grants, không dùng tiếp mục đích cũ.
9. **Điều kiện disposition**: delete/return/anonymize, verification và residual owner.
10. **Restore restrictions**: không mở phục vụ dữ liệu đã bị hạn chế/xóa sau snapshot.

### Một trường hợp khó

Vendor lưu cùng ticket một phone và một invoice PDF. Phone hết purpose giao hàng, nhưng invoice thuộc record type phải giữ có căn cứ. **Không xóa toàn ticket/invoice để đạt KPI**, cũng không lấy lý do invoice còn cần mà giữ raw phone trong mọi attachment/log. Cần tách **field/record/document content**, migration và retention/hold quyết định đúng scope, có thể cần lưu bản chứng từ tối thiểu tách biệt khỏi contact.

### “Chấm dứt hợp đồng” không tự là retention trigger duy nhất

Một số hồ sơ có trigger theo **transaction, ticket, legal obligation hoặc data subject restriction** khác với contract end. Nếu retention ref ở vendor là `end_of_contract` nhưng internal policy dựa `invoice_finalized_at`, phải hòa giải theo thẩm quyền và contract, không dùng một trường “deletion_due_at” tự suy.

## 16. Backup và DR: thế nào là xóa có thể xác minh trong thực tế?

Bản backup có thể ở dạng immutable và có recovery dependency. Một vendor có thể xóa dữ liệu khỏi active store nhanh hơn khả năng purge individual records trong backup.

### Những câu hỏi bắt buộc

- Backup nào chứa data? **Scope/time interval/version**?
- Có **point-in-time recovery**, incremental chain, replica, snapshot, cold archive không?
- Backups được mã hóa với **key granularity** nào? Vendor có thể xóa một tenant mà không ảnh hưởng tenant khác?
- Có active hold, incident evidence hoặc recovery purpose được duyệt không?
- Trên restore, các **post-snapshot restrictions/deletions** được áp **trước khi dữ liệu được phục vụ** như thế nào?
- Ai là owner kiểm vendor restore-test, DR region và subprocessor backup?
- Vendor có thể cung cấp evidence ở mức nào: policy/config/contract vs actual per-backup purge?
- Liệu đã có bản sao khỏi vendor: customer exports, external download, cloud mirror?

### Restore gate

```mermaid
flowchart TD
    B[("Historical vendor/partner backup")] --> ISO["Restore to isolated non-serving environment"]
    LED[("Current deletion/restriction ledger")] --> CHECK["Version and policy reconciliation"]
    ISO --> CHECK
    POL["Current IAM/retention/tenant purposes"] --> CHECK
    CHECK --> REMOVE["Apply post-snapshot deletion/restriction"]
    REMOVE --> TEST["Synthetic revoked-record + access tests"]
    TEST --> DEC{"Controls verified?"}
    DEC -- "Yes" --> SERVE["Scoped serving / permitted return"]
    DEC -- "No" --> Q["Quarantine and remediate"]
```

**Ví dụ:** D0 snapshot chứa contact. D1 internal deletion decision đã được phê duyệt. D2 vendor restore D0 và sync lại. Nếu không có deletion ledger và version guard, **contact có thể xuất hiện trở lại**, khiến offboarding dù “đã delete” không thực sự bền vững. Một **DELETE request trong API** không tự xóa historical backup hoặc ngăn replay.

### Thế nào là evidence hợp lý?

Có thể xác minh **active data access/visibility**, vendor **documented backup lifecycle controls**, expiry policies, restore restrictions và vendor attestations trong scope. Không được suy từ email “all backups wiped” rằng đã có independent per-byte proof nếu không có audit tương ứng.

## 17. Logs, telemetry, support tickets và audit: các bản sao ít được nhớ tới

Vendor có thể chứa data trong:

- API gateway access logs, HTTP query params, header dumps.
- Error reports, stack traces, DLP match snippets, SQL bind logging.
- Application audit trail, session logs, SSO events, support action logs.
- Infrastructure monitoring, APM spans, traces, metrics labels.
- Webhook retry/DLQ và failure payloads.
- SaaS support escalation cases, attachment screenshots, call recordings.
- Debug bundles, HAR captures, browser recordings, CI artifacts.
- Billing/chargeback records, account identity metadata, usage counters.
- Security incident forensic snapshots có hold.
- Cloud provider or external logging subprocessors.

### Phân loại theo purpose thay vì “log không phải data”

Một access log chứa `user_email`, `ip_address` và `ticket_ref` có thể là dữ liệu liên kết được; nó vẫn cần quyền/retention, nhưng có thể có **security/incident purpose** khác dữ liệu ticket. Vì thế trong offboarding:

1. **Tách logs chứa raw content** khỏi audit metadata tối thiểu.
2. Chặn **new ingestion** và sửa redaction để tránh tiếp tục sinh copy.
3. Hỏi vendor về **log categories, visibility, retention policy, support account exports**.
4. Yêu cầu disposition/retention theo hợp đồng và legal hold cụ thể.
5. Không copy raw log để làm evidence xóa; dùng opaque refs và signed/controlled reports.
6. Nếu secret từng xuất hiện trong logs, đánh giá **revoke/rotate**, không chỉ delete log.
7. Đối soát **third-party monitoring SaaS** hoặc subprocessor giữ traces.
8. Ghi `UNKNOWN` khi vendor không thể cung cấp mức bằng chứng mong muốn.

**Audit cần giữ để chứng minh offboarding không đồng nghĩa được phép giữ raw personal data trong audit vô hạn.** Có thể lưu decision/result/actor refs và request IDs ở kho riêng đúng retention.

## 18. Dữ liệu dẫn xuất: vector, AI, search index, OCR và model outputs

Dữ liệu được sinh từ dữ liệu gốc có thể mang thông tin nhạy cảm ngay cả khi không chứa nguyên văn:

| Derived asset | Ví dụ | Cần xem khi offboard |
| --- | --- | --- |
| Search index | Ticket body tokens, snippets, highlighting. | Remove subject/source documents và sync index deletion. |
| OCR/extracted text | PDF invoice/ID được trích thành plain text. | Trả/xóa file và text extract, metadata riêng. |
| Embedding/vector | Support note vector hoặc profile embedding. | Linkability, nearest-neighbor queries, vector-store deletion. |
| AI summaries | Tóm tắt cuộc gọi/ticket có names/phone. | Content categories và các bản sao trong logs/cache. |
| Training/evaluation dataset | Fine-tuning/eval corpora từ customer notes. | Consent/contract, lifecycle, model artifacts và provenance. |
| Fine-tuned model | Weights/checkpoints chịu ảnh hưởng dữ liệu. | Contracted machine-unlearning/model handling obligations, limitations. |
| Segmentation/feature | Risk score, behavioral categories. | Inference/privacy impact, transfer scope. |
| Analytics aggregate | Count/tổng tiền theo nhóm nhỏ. | Group-level inference và recipient consent/purpose. |
| Attachment previews | Thumbnail, transcoded video, rendered PDF. | Hidden/derived copies và CDN caching. |

### AI vendor exit có các câu hỏi riêng

- Vendor có dùng dữ liệu customer để **train, fine-tune, evaluate, cache hoặc support** không, dưới quyền nào?
- Inputs/outputs có bị giữ trong **prompt logs, tool traces, moderation queues, vector indexes**?
- Có phân biệt **customer content**, model artifacts, model safety telemetry và billing/audit data không?
- Có **subprocessors** xử lý embeddings, storage, OCR hoặc analytics không?
- “No training” có phải bảo đảm “no retention”? **Không**; phải đọc chính sách và contract riêng.
- Có thể xóa **per-document/per-tenant** trong index? Đã rebuild/recompute nếu source restrictions thay đổi chưa?
- Nếu weights đã bị ảnh hưởng, vendor có cơ chế/điều khoản xử lý gì? Không tự hứa “xóa một prompt thì mô hình quên ngay”.
- AI outputs đã được copy vào **ticket, CRM hoặc data warehouse** nào?
- Khi xuất một dataset, prompts/outputs có thể chứa hidden tool responses hoặc secrets trong trace không?

**Không gắn nhãn Public cho embedding hoặc aggregate chỉ vì không nhìn thấy email/plaintext.** Đánh giá linkage, reconstruction/inference và recipient capability trước declassification.

## 19. Share links, partner downloads và external recipients

Có ba loại copy cần tách:

1. **Vendor-controlled copy:** vendor có quyền xóa hoặc hạn chế theo API/contract trong phạm vi.
2. **Subprocessor-controlled copy:** vendor phải theo flow-down obligations, nhưng evidence có thể gián tiếp.
3. **Independent/offline recipient copy:** partner/customer/employee đã tải file; vendor không thể trực tiếp thu hồi bytes.

### Bảng trạng thái rõ ràng

| Tình huống | Điều có thể xác minh | Điều chưa thể khẳng định |
| --- | --- | --- |
| Signed URL revoked | Link/grant không còn dùng để tải từ source. | Offline file đã tải cũng đã xóa. |
| Public share disabled | Quyền anonymous/public hiện tại bị chặn. | Traces/CDN caches/bản cũ biến mất. |
| Vendor workspace deleted | Primary workspace không còn thấy hoặc API trả not found. | Mọi subprocessor và backup đã purge. |
| Recipient xác nhận xóa | Có bằng chứng theo hợp đồng và scope người nhận. | Independent proof mọi thiết bị/bản sao nếu chưa audit. |
| Cross-region replica disabled | Không còn sync mới trong scope. | Replica/snapshot lịch sử bị xử lý chưa. |
| Encryption key revoked | Quyền decrypt bằng key/grant đó đã bị hạn chế. | Plaintext copies hoặc key backups không tồn tại. |

**Giao tiếp với recipients** cần có reason/scope và confidentiality, không đính full customer list vào email để yêu cầu họ xóa. Dùng opaque dataset refs, secure portal và policy về bằng chứng response.

## 20. Subprocessors và chain of custody

Một vendor thường dùng nhiều dịch vụ phụ: hosting, email delivery, OCR, CDN, backup, analytics, AI, customer support. Offboarding cần một bảng **flow-down** theo data categories:

| Subprocessor role | Dữ liệu có thể đã nhận | Cần xác nhận |
| --- | --- | --- |
| Cloud host | Application DB, object files, snapshots. | Primary/backup deletion semantics, keys/region. |
| OCR/Document AI | Images/PDF/extracted text. | Job payloads, outputs, caches/logs, model use. |
| CDN | Cached attachments/thumbnails. | TTL/purge semantics, edge logs, downloaded copies. |
| Email/SMS processor | Contact và message content. | Delivery logs, retries, suppression lists, billing purposes. |
| Security monitoring | Raw logs/traces, incident evidence. | Retention/hold, viewer access, export copies. |
| Payment provider | Transaction/payment refs. | Independent retention/role obligations, không ép xóa chứng từ sai. |
| Analytics/AI | Features, vectors, summaries, aggregates. | Derived assets, training/eval restrictions. |
| Backup/DR operator | Snapshot/bulk copies. | Recovery chain, restore gate, expiry schedule. |
| Support subcontractor | Tickets, screenshots, recordings. | Offboard staff/device/export paths. |

**Chain of custody** cần ghi data copy refs, transmission, processors, operations và available evidence, không cần raw values trong tracking system. Nếu vendor nói “subprocessors automatically delete” mà không có policy/version/scope, ghi rõ dạng chứng cứ là **contractual attestation** thay vì **independent observed deletion**.

## 21. Quyền, secret, certificate và network access: ngừng chia sẻ thực sự

Data offboarding không bền nếu connector cũ vẫn hoạt động. Một chương trình cần kiểm:

- Vendor app registration/OAuth grant/refresh tokens và scopes.
- Static API keys, signed webhook secrets, service-to-service credentials.
- SSO enterprise app, group assignments, SCIM sync và local vendor accounts.
- Temporary privileged vendor support access, remote sessions, break-glass grants.
- Cloud IAM roles, cross-account trusts, workload identity federation.
- Storage bucket/container policies, shared-drive permissions, external folder links.
- Database read roles/replication slots/CDC connectors và ETL service accounts.
- Kafka/RabbitMQ/managed queues publish/subscribe grants, DLQ/redrive identities.
- KMS key policies, decrypt grants, service-specific encryption contexts.
- VPN/peering/private endpoints/firewall allowlists, IP/mTLS certificates.
- CI/CD secrets, ticketing bot permissions, test/report integrations.
- Billing and operational accounts: tách account cần giữ hợp lệ khỏi data-plane access.

### Revocation nên có kiểm tra thực

Ví dụ một SaaS connector có quyền `READ_CUSTOMER` và `EXPORT_REPORT`. Xóa SaaS workspace **không tự thu hồi** refresh token trên hệ IAM. Sau cutover, cần xác nhận **token/grant thực bị từ chối**, scheduled sync không còn gửi events và webhook retries không tạo user/contact data mới ở vendor.

**Ngược lại, revoke sớm toàn bộ key trước khi return được xác minh** có thể làm mất khả năng lấy dữ liệu hợp lệ. Đó là bài toán **cutover sequencing**, phải có documented fallback/incident response.

## 22. Data residency và xử lý xuyên biên giới

Một vendor có tài khoản ở region A nhưng data có thể qua:

- Storage region chính và DR region.
- Support team truy cập từ vùng khác.
- CDN/edge/backup hoặc email providers.
- Logs/SIEM và các subprocessors.
- Export staging region, key management, CI/test clones.
- AI inference/training/evaluation pipelines.
- Remote support attachments và offline downloads.

**Geo-policy cần xem toàn chuỗi dữ liệu**, không chỉ billing address hoặc region label của tenant. Khi offboarding sang successor, cần kiểm **destination region, processor roles, access from abroad và contract/transfer basis** thích hợp. Đừng tuyên bố thay vendor = tự compliance với mọi luật lưu trú dữ liệu nếu data lineage chưa đầy đủ.

### Một bảng kiểm tra

| Asset | Current region/copy | Target region | Approval/issue |
| --- | --- | --- | --- |
| Support case primary | Vendor region A | Successor region A | Check field purpose/retention. |
| Export temp bucket | Region B, short-lived | Return destination A | Review transfer/key/logs. |
| AI vector store | Subprocessor region C | No new successor copy | Need derived-data disposition. |
| Vendor DR snapshot | Multi-region/unknown | No active import | Contracted expiry + restore controls. |
| External partner download | Unknown/offline | Not controlled | Recipient follow-up/UNKNOWN. |

## 23. Evidence không phải một con số 100% đơn giản

Chứng cứ offboarding có các mức:

| Cấp chứng cứ | Có thể thể hiện | Giới hạn |
| --- | --- | --- |
| **Request accepted** | Vendor nhận lệnh delete/return. | Chưa xác nhận action applied. |
| **Provider state observed** | API/UI trả resource not found/access denied trong scope. | Backup, logs, snapshots, subprocessors chưa được chứng minh. |
| **Reconciliation tests** | Không thể đọc lại record/tenant/field qua đường đã test. | Alternate APIs, offline copies có thể vẫn còn. |
| **Vendor deletion certificate** | Attestation theo contract, categories, date, scope và exceptions. | Chưa phải độc lập xác minh mọi physical media. |
| **Subprocessor confirmations** | Flow-down obligations đã được xác nhận trong scope. | Có thể chỉ contractual assurances và không đầy đủ. |
| **Audit report** | Quy trình provider/control được review theo tiêu chí xác định. | Không mặc nhiên chứng minh specific tenant copy đã xóa. |
| **Recipient response** | Bên nhận báo đã thực hiện disposition. | Downloaded device copies/backup có thể không audit được. |
| **Backup expiry policy** | Lịch và cơ chế xóa backup có thẩm quyền. | Chưa bằng chứng snapshot cụ thể biến mất ngay. |
| **Internal access denial** | OAuth/API token, SSO, network không còn hoạt động. | Dữ liệu vendor đã lưu trước đó vẫn phải xử lý. |

### Các trạng thái cần báo cáo

- `DISCOVERED`: có asset/copy ở inventory.
- `RETURN_APPROVED`, `RETURN_IN_PROGRESS`, `RETURN_VERIFIED`.
- `ACCESS_REVOKE_REQUESTED`, `ACCESS_REVOKED_VERIFIED`.
- `DELETE_APPROVED`, `DELETE_REQUESTED`, `DELETE_APPLIED`, `DELETE_VERIFIED_IN_SCOPE`.
- `RETAIN_AUTHORIZED` hoặc `HOLD_ACTIVE`.
- `PARTIAL`, `UNKNOWN_OR_UNOBSERVABLE`, `CONTRACTUAL_ATTESTED`.
- `CLOSED_WITH_RESIDUALS` hoặc `CLOSED_VERIFIED_FOR_DECLARED_SCOPE`.

**Không gộp `CONTRACTUAL_ATTESTED` thành `INDEPENDENTLY_VERIFIED`**. Closure phải ghi **cái gì đã được kiểm, bằng ai, trên môi trường nào và cái gì còn ngoài phạm vi**.

## 24. Risk-based offboarding khi provider không có tính năng xóa/return mong muốn

Một số hệ chỉ hỗ trợ export all, không có field/record granularity; một số hệ không cho xóa dữ liệu trong immutable backups; một số SaaS không hỗ trợ export specific derived artifacts.

### Lựa chọn an toàn hơn

1. Tạo **staging trong môi trường được cấp quyền** và áp transformation/field allowlist sau khi vendor export, với approval rõ cho transient raw copy.
2. Hạn chế raw extract, tránh upload vào CI/chat/SaaS khác để chỉnh file.
3. Chỉ đưa **approved records/fields** vào successor, không “import everything rồi xóa sau”.
4. Với storage không xóa field được, áp **restrict serving**, lifecycle expiry, restore ledger và vendor contractual actions, không hứa erasure ngay.
5. Đối với independent third-party recipient, theo **contractual disposition** và residual risk record.
6. Dùng **key revocation/crypto-erasure** chỉ khi key granularity và threat model được chứng minh.
7. Thiết lập **exception có owner, expiry, scope, compensating controls** khi vendor không đáp ứng ngay.
8. Trường hợp vendor thất bại nghiêm trọng, chuyển tới **procurement/legal/security escalation** chứ không tự nới quyền dữ liệu.
9. Không coi “nhà cung cấp không có API” là lý do bỏ audit/monitoring; ghi `UNOBSERVABLE`.
10. Dừng **new ingestion** sớm và thử quyền thực để giảm rủi ro tiếp diễn.

## 25. Offboarding manifest: tài liệu quyết định versioned và có scope

Mẫu sau là **policy/design YAML**, không phải cấu hình của một SaaS cụ thể.

```yaml
third_party_data_offboarding_manifest:
  manifest_ref: helpdesk_exit_demo_v3
  manifest_version: 3
  state: APPROVED
  service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

  relationship:
    vendor_ref: former_helpdesk_vendor
    internal_business_owner_ref: team_customer_support
    internal_data_steward_ref: team_data_governance
    contract_ref: vendor_contract_demo
    dpa_ref: data_processing_agreement_demo
    legal_review_ref: exit_legal_review_demo
    subprocessor_register_ref: vendor_subprocessors_demo
    exit_trigger_ref: replacement_vendor_cutover

  scope:
    tenant_refs: [tenant_opaque_demo_a]
    datasets:
      - dataset_ref: support_open_cases
        schema_version_ref: support_cases_v5
        source_classification_ref: support_restricted_v2
        approved_field_projection_ref: case_return_fields_v5
        purpose_ref: ACTIVE_CASE_CONTINUITY
        action: RETURN_THEN_DELETE_SOURCE
      - dataset_ref: obsolete_contact_cache
        schema_version_ref: contact_cache_v3
        source_classification_ref: restricted_contact_v3
        purpose_ref: NO_ACTIVE_PURPOSE
        action: DELETE_WITH_RESTRICTION_LEDGER
      - dataset_ref: retained_invoice_archive
        schema_version_ref: invoice_archive_v2
        source_classification_ref: financial_confidential_v2
        purpose_ref: APPROVED_RECORD_RETENTION
        action: RETAIN_ONLY_WHERE_AUTHORIZED

  export:
    approved_destination_ref: successor_helpdesk_private_import
    approved_region_policy_ref: successor_regions_v2
    recipient_policy_ref: case_migration_team_v3
    export_approval_ref: support_export_demo
    exact_content_version_required: true
    full_workspace_dump_default: DENY
    prohibited_fields:
      - session_token
      - private_internal_debug_note
      - unrelated_customer_contact
    verify_deletion_ledger_before_import: true

  stop_new_processing:
    revoke_oauth_grants: true
    revoke_vendor_api_keys: true
    disable_webhooks_and_retries: true
    disable_scim_and_sso_assignments: true
    review_cdc_etl_connectors: true
    validate_no_new_ingestion: true

  disposition:
    require_authorized_retention_decision: true
    require_hold_checks: true
    include:
      - primary_records
      - attachments_and_previews
      - logs_and_support_escalations
      - retry_and_dlq
      - search_indexes_and_ai_derived
      - subprocessor_copies
      - backup_and_dr
      - external_share_links
    unavailable_target: UNKNOWN_WITH_OWNER
    vendor_certification_ref: deletion_certificate_request_demo
    audit_without_raw_customer_values: true

  closure:
    require_return_schema_and_integrity_verification: true
    require_effective_access_revocation_tests: true
    require_per_copy_disposition_records: true
    require_residual_owner_and_next_review: true
    avoid_global_erasure_claims: true
```

**Manifest là quyết định có phê duyệt**, không cho phép caller sửa `approved_destination_ref` hoặc `action=DELETE` trong HTTP request để tự cấp quyền. Hệ thực cần nguồn tin cậy, version/digest binding, quyền người phê duyệt và adapter hỗ trợ đúng resource.

## 26. Policy-as-code cho từng hành động exit

Một manifest quyết định “cần làm gì”; **policy** quyết định “ai được làm, với điều kiện gì, và bằng chứng nào”.

```yaml
third_party_exit_policy:
  policy_ref: third_party_offboard_v4
  owner_ref: vendor_risk_and_data_governance
  state: APPROVED

  trust:
    vendor_metadata_is_sole_authority: false
    client_supplied_tenant_is_authority: false
    approved_manifest_required: true
    source_labels_and_contracts_required: true
    stale_schema_or_decision: REVALIDATE
    unknown_copy: RECORD_RISK_AND_ESCALATE

  actions:
    DISCOVER:
      require:
        - approved_vendor_tenant_scope
        - authorized_metadata_read
      prohibit:
        - unrestricted_raw_export
    RETURN_EXPORT:
      default: DENY
      require:
        - approved_field_record_projection
        - destination_recipient_and_region
        - schema_and_data_version_match
        - trusted_deletion_restriction_watermark
      obligations:
        - encrypted_transfer_as_required
        - final_artifact_validation
        - metadata_only_export_audit
    REVOKE_CONNECTOR:
      default: REQUIRE_CUTOVER_STATE
      require:
        - trusted_oauth_or_api_grant_ref
        - no_unresolved_mandatory_return_dependency
      obligations:
        - verify_effective_denial
        - disable_webhooks_retries_cdc
    DELETE_VENDOR_COPY:
      default: DENY
      require:
        - approved_per_copy_retention_disposition
        - no_active_hold_on_exact_scope
        - correct_vendor_tenant_and_version
        - recovery_and_contract_dependency_review
      obligations:
        - idempotent_scoped_delete
        - provider_state_readback_when_supported
        - residual_and_subprocessor_reconciliation
    RETAIN_SCOPED:
      default: DENY
      require:
        - approved_retention_or_hold_basis
        - restricted_access_and_purpose
        - owner_and_review_trigger
    CLOSE:
      require:
        - return_and_import_evidence_when_applicable
        - access_revocation_effective_tests
        - known_copy_disposition_summary
        - explicit_unknown_and_external_residuals
        - owner_signoff

  fail_safe:
    missing_vendored_data_catalog: STOP_NEW_INGESTION_AND_REVIEW
    vendor_delete_api_timeout: PARTIAL_WITH_RETRY_AND_READBACK
    expired_or_conflicted_hold: RECHECK_AUTHORITY
    backup_immutable: RESTRICT_RESTORE_AND_TRACK_EXPIRY
    external_recipient_copy: CONTRACTUAL_FOLLOWUP_NOT_FALSE_VERIFIED
    cannot_enforce_destination_permissions: DENY_RAW_TRANSFER
    secret_found_in_old_logs: CREDENTIAL_INCIDENT_WORKFLOW
```

**Chỉ viết YAML không làm broker/SaaS tự chặn dữ liệu.** Cần policy enforcement tại API/export, IAM/OAuth, vendor admin/connector, storage/registry, data lifecycle workflow và các bằng chứng kiểm quyền thực.

## 27. PostgreSQL: metadata registry cho vendor, bản sao, hold và disposition

Một workflow có thể cần **bảng kiểm soát nội bộ** để theo dõi trạng thái, không gửi raw dữ liệu khách vào evidence database. Đây là mô hình SQL giáo dục, chưa có đủ RBAC/RLS, transaction isolation, foreign key logic, owner succession, audit integrity hoặc migration versioning cho production.

```sql
CREATE TABLE third_party_exit_cases (
    exit_ref UUID PRIMARY KEY,
    vendor_ref TEXT NOT NULL,
    contract_ref TEXT NOT NULL,
    tenant_scope_ref TEXT NOT NULL,
    approved_manifest_ref TEXT NOT NULL,
    manifest_version BIGINT NOT NULL,
    owner_ref TEXT NOT NULL,
    lifecycle_state TEXT NOT NULL CHECK (
      lifecycle_state IN ('DISCOVERY','FREEZE','RETURNING',
        'CUTOVER','DISPOSITION','VERIFYING',
        'CLOSED_WITH_RESIDUALS','CLOSED_VERIFIED_SCOPE')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE third_party_data_assets (
    asset_ref UUID PRIMARY KEY,
    exit_ref UUID NOT NULL REFERENCES third_party_exit_cases(exit_ref),
    source_asset_ref TEXT NOT NULL,
    data_category_ref TEXT NOT NULL,
    classification_ref TEXT NOT NULL,
    purpose_ref TEXT NOT NULL,
    retention_policy_ref TEXT NOT NULL,
    schema_version_ref TEXT NOT NULL,
    owner_ref TEXT NOT NULL
);

CREATE TABLE third_party_asset_copies (
    copy_ref UUID PRIMARY KEY,
    asset_ref UUID NOT NULL REFERENCES third_party_data_assets(asset_ref),
    target_provider_ref TEXT NOT NULL,
    target_tenant_ref TEXT NOT NULL,
    target_resource_ref TEXT NOT NULL,
    immutable_version_ref TEXT NOT NULL,
    target_kind TEXT NOT NULL,
    region_policy_ref TEXT NOT NULL,
    observed_state TEXT NOT NULL,
    observed_at TIMESTAMPTZ,
    UNIQUE (
      target_provider_ref, target_tenant_ref,
      target_resource_ref, immutable_version_ref
    )
);

CREATE TABLE third_party_holds (
    hold_ref UUID PRIMARY KEY,
    asset_ref UUID NOT NULL REFERENCES third_party_data_assets(asset_ref),
    approving_authority_ref TEXT NOT NULL,
    reason_code TEXT NOT NULL,
    state TEXT NOT NULL CHECK (
      state IN ('ACTIVE','RELEASED','REVIEW_REQUIRED')
    ),
    reviewed_at TIMESTAMPTZ
);

CREATE TABLE third_party_dispositions (
    disposition_ref UUID PRIMARY KEY,
    copy_ref UUID NOT NULL REFERENCES third_party_asset_copies(copy_ref),
    operation_ref TEXT NOT NULL UNIQUE,
    action_code TEXT NOT NULL CHECK (
      action_code IN ('RETURN','DELETE','RETAIN','RESTRICT')
    ),
    approved_decision_ref TEXT NOT NULL,
    approved_copy_version_ref TEXT NOT NULL,
    state TEXT NOT NULL CHECK (
      state IN ('APPROVED','REQUESTED','APPLIED',
        'VERIFIED_IN_SCOPE','PARTIAL','UNKNOWN',
        'BLOCKED_BY_HOLD','CONTRACTUAL_ATTESTED')
    ),
    evidence_ref TEXT,
    requested_at TIMESTAMPTZ,
    verified_at TIMESTAMPTZ
);

CREATE INDEX tp_assets_by_exit
  ON third_party_data_assets(exit_ref, classification_ref);
CREATE INDEX tp_copies_by_asset
  ON third_party_asset_copies(asset_ref, target_kind);
CREATE INDEX tp_disposition_by_state
  ON third_party_dispositions(state, requested_at);
```

### Mô hình dữ liệu còn thiếu gì?

- **Data categories nhiều-nhiều**, business/processor roles và subprocessor lineage edges.
- Field-level/record-level scope, approved source-to-destination projection.
- Versioned retention triggers và **data subject restriction/deletion ledger**.
- SoD giữa reviewer, operator, provider-contact và auditor.
- Grant/connector inventory, effective revocation tests, external download tracking.
- Evidence provenance (direct API response, contract attestation, audit statement) và signature/expiry.
- Idempotency và concurrency ở mỗi workflow, optimistic locking/ETag.
- RLS/tenant isolation và **không cho vendor sửa trực tiếp approved internal decision**.
- Immutable/quarantine audit logs với retention riêng, không lưu secrets hoặc raw samples.
- Handling legal hold ở cả **asset/copy/scope ngoài registry**, không chỉ bảng local.

### Query tìm copy đang thiếu disposition cuối

```sql
SELECT
    e.exit_ref,
    a.asset_ref,
    c.copy_ref,
    c.target_provider_ref,
    c.target_kind,
    c.observed_state
FROM third_party_exit_cases AS e
JOIN third_party_data_assets AS a
  ON a.exit_ref = e.exit_ref
JOIN third_party_asset_copies AS c
  ON c.asset_ref = a.asset_ref
WHERE e.exit_ref = :approved_exit_ref
  AND NOT EXISTS (
    SELECT 1
    FROM third_party_dispositions AS d
    WHERE d.copy_ref = c.copy_ref
      AND d.approved_copy_version_ref = c.immutable_version_ref
      AND d.state IN (
        'VERIFIED_IN_SCOPE','CONTRACTUAL_ATTESTED',
        'BLOCKED_BY_HOLD'
      )
  )
ORDER BY c.target_provider_ref, c.copy_ref;
```

**Giới hạn:** Query trả về **các copy đã được inventory** và chưa có một số trạng thái; nó **không chứng minh** không còn bản sao ngoài hệ. `CONTRACTUAL_ATTESTED` và `BLOCKED_BY_HOLD` cũng **không tương đương đã xóa**, nên dashboard phải hiển thị riêng chứ không tính chung vào tỷ lệ verified deletion.

## 28. Java/Spring Boot pseudocode: orchestration một copy theo decision được duyệt

Ví dụ Java-style **không compile-ready**. Mục đích là tách **authorization, data return, grant revocation, deletion, verification**, không dùng một nút admin có quyền vĩnh viễn.

```java
ExitCopyOutcome processVendorCopy(
        VerifiedExitOperator operator,
        ExitOperation command) {

    // Opaque ID only; do not accept arbitrary vendor URL or bucket path.
    TrustedExitManifest manifest = manifestStore.loadApproved(
        command.manifestRef(), command.expectedManifestVersion()
    );
    TrustedAssetCopy copy = inventory.loadExactCopy(
        command.copyRef(), command.expectedCopyVersion()
    );

    if (manifest == null || copy == null
            || !manifest.includes(copy)
            || !exitIam.canOperate(operator, manifest, copy)) {
        return ExitCopyOutcome.denied("INVALID_EXIT_SCOPE");
    }

    VersionedDispositionDecision decision =
        dispositionRegistry.loadCurrent(
            manifest.reference(),
            copy.reference(),
            command.approvedDecisionRef()
        );

    if (decision == null || !decision.isApprovedFor(copy)
            || !decision.matchesManifestVersion(manifest)
            || !retentionAndHoldVerifier.permits(decision, copy)
            || !recoveryDependencies.satisfied(decision, copy)) {
        return ExitCopyOutcome.blocked("NO_CURRENT_DISPOSITION_AUTHORITY");
    }

    // No raw data bytes in orchestration evidence.
    ExitOperationRecord intent = stateStore.recordIdempotentIntent(
        command.operationRef(),
        manifest.reference(),
        copy.immutableTargetRef(),
        copy.immutableVersionRef(),
        decision.versionRef()
    );

    if (decision.action() == ExitAction.RETURN) {
        ReturnPlan plan = returnPlanner.approvedFieldProjection(
            copy, decision.approvedRecipientRef(),
            decision.approvedSchemaVersionRef()
        );
        if (plan == null || !plan.canEnforceAllObligations()) {
            return ExitCopyOutcome.blocked("UNSAFE_RETURN_PLAN");
        }

        // Return uses a restricted streaming/staging pathway;
        // verify target schema and current deletion restrictions.
        ReturnReceipt receipt = vendorAdapter.exportAndTransfer(
            copy, plan, intent.operationRef()
        );
        return verifyReturnWithoutRawLogging(receipt, plan, intent);
    }

    if (decision.action() == ExitAction.DELETE) {
        ScopedDeletePlan plan = vendorAdapter.prepareExactDelete(
            copy.providerRef(), copy.tenantRef(),
            copy.immutableTargetRef(), copy.immutableVersionRef(),
            decision.approvedScopeRef()
        );
        if (plan == null || !plan.isExactNonSharedTarget()) {
            return ExitCopyOutcome.blocked("DANGEROUS_DELETE_SCOPE");
        }

        VendorOperationResult res =
            vendorAdapter.requestDelete(plan, intent.operationRef());

        // HTTP 200/202 may be only "accepted"; never claim global erase.
        if (res == null || !res.hasAuthoritativeAppliedEvidence()) {
            stateStore.markPartial(intent.reference(),
                                   "DELETE_NOT_YET_VERIFIABLE");
            return ExitCopyOutcome.partial(intent.reference());
        }

        VerifiedTargetState observed =
            vendorAdapter.readExactTargetState(plan);

        if (observed == null || !observed.provesScopedDisposition()) {
            stateStore.markPartial(intent.reference(),
                                   "TARGET_OR_COPY_STILL_UNVERIFIED");
            return ExitCopyOutcome.partial(intent.reference());
        }

        stateStore.markVerifiedInScope(
            intent.reference(), observed.evidenceRef());
        return ExitCopyOutcome.verifiedInScope(intent.reference());
    }

    return ExitCopyOutcome.needsSeparateWorkflow(
        "RETENTION_OR_RESTRICTION_ACTION"
    );
}
```

### Bảo đảm phải kiểm ngoài pseudocode

1. **Vendor API response** có semantics riêng; `204 No Content` không chứng minh backup đã xóa.
2. **Target ID, tenant, manifest version, copy version** phải được kiểm gần hành động để tránh TOCTOU/mutable aliases.
3. **Legal/incident hold** có thể đến sau lần preflight; cần current hold check tại execution boundary.
4. **Delete job bất đồng bộ**: retry theo idempotency key và status readback, không spam lệnh xóa trùng.
5. **Partial failure**: nếu export succeed nhưng import fail hoặc revoke fail, ghi từng action riêng có owner/retry.
6. **Đích successor** phải xác minh data contract, version, tenant permissions và deletion watermark trước khi serving.
7. **Vendor shared resources**: không xóa whole account/bucket nếu có tenant/customer khác đang hợp lệ.
8. **External recipient**: nếu vendor không có quyền xóa offline copies, workflow không thể trả VERIFIED.
9. **Service credential** cấp quyền vendor phải time-bound, bảo vệ token, không log raw headers hoặc sample data.
10. **Separation of duties**: chính operator không tự approve quyết định rồi tự chứng nhận mọi việc đã hoàn tất.
11. **Rate limiting** và vendor outage phải được phản ánh `PARTIAL/UNKNOWN`, không chọn silent success.
12. **Closure** phải tổng hợp per-copy state, revocation tests và unresolved follow-ups, không suy từ một return receipt.

## 29. API/JSON contract cho yêu cầu xóa và bằng chứng từ vendor

Một yêu cầu xóa tới vendor nên có **scope và reference**, tránh đính full data payload trong logs/tickets:

```json
{
  "operation_ref": "exit_delete_demo_037",
  "exit_manifest_ref": "helpdesk_exit_demo_v3",
  "manifest_version": 3,
  "target": {
    "vendor_tenant_ref": "tenant_opaque_demo_a",
    "dataset_ref": "obsolete_contact_cache",
    "copy_ref": "copy_opaque_demo_19",
    "copy_version_ref": "v7"
  },
  "action": "DELETE_APPROVED_SCOPE",
  "approved_disposition_ref": "decision_demo_31",
  "retention_hold_check_ref": "hold_check_demo_08",
  "response_evidence_ref": "evidence_store_ref",
  "raw_personal_values_in_request": false
}
```

### Các response scenarios

| Response giả định | Diễn giải nên lưu |
| --- | --- |
| `202 Accepted / job_ref` | `DELETE_REQUESTED`, poll job rồi verify target. |
| `204 No Content` | Phải kiểm contract/API semantics; không suy global erasure. |
| `409 Hold Active` | `BLOCKED_BY_HOLD`, review authority/expiry. |
| `403 Forbidden` | Quyền không đủ; `PARTIAL` + escalation, không giả định xóa. |
| `404 Not Found` | Có thể target không tồn tại trong account/scope caller; kiểm ID và inventory, không suy mọi copy sạch. |
| `429 / timeout` | Retry with backoff/idempotency, verify state, `PARTIAL` đến khi rõ. |
| `Vendor certificate` | Ghi `CONTRACTUAL_ATTESTED` với scope, date, exceptions; không gộp independent verification. |
| `Backups expire later` | Ghi residual schedule/restore restriction, không claim immediate purge. |

**Mẫu API này không phải API thật của SaaS nào.** Các mã response và có/không job API phải được đối chiếu documentation của vendor. Không tự thực hiện delete qua đường dẫn URL do client cung cấp.

## 30. Transaction boundaries: return, revoke và delete không cùng một giao dịch

Một quy trình exit trải qua nhiều hệ **không có atomic commit** chung. Có thể:

- Export tại vendor thành công, nhưng destination import fail.
- Successor import thành công nhưng thiếu deletion ledger, dữ liệu cũ được phục vụ.
- Vendor revoke OAuth thành công nhưng webhook retry vẫn phát event mới.
- Data delete job accepted, subprocessor confirmation chưa có.
- Provider mất kết nối sau khi request đã applied, retry client không biết state.
- Account closure làm mất quyền tải final export cần phục vụ legal record.
- Key rotation thành công nhưng old token còn được dùng qua một hệ khác.
- AI-derived index xóa thành công, nhưng report đã copy tới CRM khác.
- Vendor archive được giữ hợp lệ, nhưng API production vẫn có read path tới archive.
- Snapshot D0 được restore sau restriction D1 và sync lại cho successor.

### Phân biệt chính xác các trạng thái

```text
RETURN_REQUESTED
RETURN_EXPORTED
RETURN_TRANSMITTED
RETURN_VALIDATED_AT_DESTINATION

REVOKE_REQUESTED
REVOKE_APPLIED
REVOKE_DENIAL_VERIFIED

DELETE_REQUESTED
DELETE_APPLIED
DELETE_VERIFIED_IN_SCOPE
CONTRACTUAL_ATTESTED
UNKNOWN_EXTERNAL_COPY

CLOSED_VERIFIED_FOR_DECLARED_SCOPE
CLOSED_WITH_RESIDUALS_AND_OWNERS
```

Không dùng một boolean `vendor_closed` làm nguồn chân lý cho tất cả. Cần **workflow/saga-style compensation and reconciliation** theo hướng idempotent, có owner và retry. Thao tác rollback có thể tạo lại dữ liệu/permissions nên cũng cần review và ràng buộc vào deletion ledger.

## 31. Cắt nguồn ingest và chứng minh không có dữ liệu mới tiếp tục chảy

Một sự cố thường gặp: chấm dứt vendor account nhưng **scheduled export vẫn gửi dữ liệu mới** đến endpoint cũ, nhất là webhook queues, retries hoặc ETL.

### Checklist dòng dữ liệu mới

- [ ] Các API/webhook producers đã dừng hoặc đổi destination, có audit.
- [ ] Kafka/queue/DLQ retry và manual redrive không còn đẩy raw event sang vendor.
- [ ] ETL/CDC connector/snapshot/backfill đã disable theo đúng tenant/dataset.
- [ ] Scheduled CSV/export jobs, report bot, SaaS sync và E2E test uploader đã bị thu hồi.
- [ ] Email/SMS integrations không vô tình tiếp tục gửi personal contact tới vendor.
- [ ] SCIM/group sync không tự tạo lại user và grant khi IdP reconcile.
- [ ] OAuth refresh grants, API tokens và mTLS client identities cũ bị vô hiệu hóa.
- [ ] Shared links/storage permissions chỉ giới hạn đúng actor và không còn public exposure.
- [ ] Stale configs/old CI jobs/rollback deployments không tái tạo connector cũ.
- [ ] Monitoring có canary/request counts với **không PII trong log** và detection window thực tế.

**Không tuyên bố “không còn data flow” chỉ vì traffic monitor thấy 0 calls trong một khoảng ngắn**. Một quarterly job hoặc retry sau outage có thể tiếp tục phát. Cần kiểm **config, IAM, scheduler, queues và actual denial tests**.

## 32. Deletion ledger, replay, backfill và đổi nhà cung cấp

Khi dữ liệu bị xóa/hạn chế sau snapshot hoặc export, offboarding không được làm sống lại nó tại successor:

```text
D0: Export from vendor includes customer contact for record R at version 10.
D1: Authorized deletion decision for contact R has version 11.
D2: Successor import receives D0 export.
Unsafe: insert old contact because export was from trusted vendor.
Safe: apply current deletion/restriction ledger and version guards first.
```

### Nguyên tắc version-aware migration

1. **Record/source version** gắn với export snapshot và từng incremental change.
2. **Deletion/restriction ledger** là nguồn tin cậy, không bị restore về thời điểm D0 cùng backup.
3. Consumer/importer áp **highest valid business version** và scope, không chọn wall-clock arrival time đơn thuần.
4. Khi data schema thay đổi, field classification/retention decision phải được review cho đúng version.
5. Chặn replay/backfill có thể **reinsert personal contact đã bị xóa** sau cutover.
6. Kiểm downstream cache/index/warehouse và **temporary staging exports**.
7. Không bắt buộc đồng nhất retention của invoice và contact: deletion ở field scope, không xóa nhầm hợp đồng/chứng từ.
8. Nếu vendor không cung cấp source versions, cần **controlled cutover checkpoint/quarantine/diff** và reconciliation có authority.

**Một event “delete” không tự làm mọi recipient xóa dữ liệu**. Cần target acknowledgments và evidence ở hệ nhận; đối với external recipients, cập nhật contractual status và residual owner.

## 33. Supplier incident/offboarding khẩn: containment khác cleanup thông thường

Khi vendor có vi phạm hoặc bị xâm nhập, ưu tiên **chặn phát tán mới** nhưng không phá evidence và business continuity:

1. Kích hoạt incident governance, xác định data category, producer/recipient, account/tenant scope.
2. Thu hẹp/thu hồi **vendor's active access grants**, session tokens, keys, privileged support tools theo quyền.
3. Dừng new ingress/egress, exports, webhooks, CDC, BI feeds khi phù hợp.
4. Xác định có **live credential** đã lộ không; revoke/rotate và kiểm các hệ sử dụng shared key.
5. Cô lập external sharing, quarantine suspicious returned files, không thực hiện full import thiếu review.
6. Giữ **evidence có căn cứ** với chain-of-custody, hạn chế người xem, không copy raw payload ra chat.
7. Lập business continuity/read-only fallback và nhu cầu final data return theo policy.
8. Kiểm **subprocessor/contractual notices**, data subject/authority reporting obligations qua nhóm có thẩm quyền.
9. Chọn per-copy disposition, restore gates và residual owner.
10. Viết post-incident root cause và tránh tái diễn connector/field oversharing.

**“Immediate purge all” có thể gây hại**: xóa records hợp lệ, phá forensic chain hoặc vô hiệu recovery; nếu không có authority cụ thể thì không được làm. Nhưng **không giữ vendor access rộng** với lý do cần thu thập evidence khi có phương án containment an toàn.

## 34. Người chịu trách nhiệm và RACI khi vendor exit

| Vai trò | Kết quả cần chịu trách nhiệm |
| --- | --- |
| **Business sponsor/vendor owner** | Exit scope, cutover decision, service continuity và owner sign-off. |
| **Data owner/steward** | Categories, purpose, retention/hold và field return matrix. |
| **Security/IAM** | Revocation of tokens/grants/SSO, effective access tests, incident controls. |
| **Privacy/legal** | Contract/DPA, role analysis, subject rights, holds, transfer/notice requirements. |
| **Procurement/vendor management** | Exit obligations, subprocessor attestations, vendor escalation. |
| **Engineering/integration owner** | Disable API/webhook/CDC/backfill, data contract/format handling. |
| **Destination/successor owner** | Import/field mapping, tenant ACL/retention, deletion ledger, restore verification. |
| **Data lifecycle/backup owner** | Per-copy deletion/disposition, backup retention/restore guards. |
| **Audit/assurance** | Evidence quality, scope of verification and residual reporting. |
| **External vendor/subprocessor** | Contracted return/delete/retention actions and disclosures in their scope. |

### Phân tách nhiệm vụ

- Người **ra quyết định delete/return** khác với operator thực thi trong các action nhạy cảm.
- Vendor không được **tự sửa nội dung internal approved manifest** mà không qua review.
- Audit verifier nên độc lập tương xứng risk, không dựa mỗi self-reported `SUCCESS` của operator.
- Với hoạt động giữ vì hold, quyết định phải có **authority, scope, review trigger** rõ.
- Nếu business owner rời công ty, có **succession**; không để account email cá nhân làm owner duy nhất.
- Offboarding không tự xóa **evidence of access violations** còn nghĩa vụ giữ.

## 35. Điều kiện đóng case: thành công có giới hạn và phần residual

### Đóng có thể kiểm chứng trong scope

Một case có thể đạt `CLOSED_VERIFIED_FOR_DECLARED_SCOPE` nếu:

- Đã inventory dataset/copies trong phạm vi truy cập và ghi gaps.
- Dữ liệu cần return đã được **xác minh tại đích** (schema/record/tenant/permission/quality).
- New ingestion/connector access đã dừng, **actual revoke denial tests** đạt.
- Có per-copy approved disposition, hold/release dependencies được giải quyết đúng.
- Vendor direct APIs cho phép verify trạng thái đã được đối chiếu.
- Vendor/subprocessor attestations, backup schedules và external recipients được ghi đúng loại evidence.
- Derived/search/AI data, logs và test copies đã có disposition/status phù hợp.
- Dữ liệu delete/restriction không thể bị **replay/restore** qua những đường đã test.
- Audit không chứa raw PII/secret, evidence đủ integrity/owner/retention.
- Mọi `UNKNOWN/PARTIAL` còn tồn đọng được ghi **rõ phạm vi và owner**; nếu đáng kể, trạng thái case là `CLOSED_WITH_RESIDUALS` hoặc vẫn open theo policy.

### Không được đóng bằng một trong các câu mơ hồ

- “Subscription cancelled.”
- “Vendor says data deleted.”
- “SaaS dashboard is empty.”
- “We revoked the API key.”
- “All exported files were received.”
- “The link expired.”
- “No logs show access.”
- “Backups auto-delete after the provider's normal cycle.”

Những câu này có thể là **một mảnh chứng cứ**, nhưng chưa đủ đại diện cho toàn bộ data lifecycle. Báo cáo cuối phải nêu **từng copy/target, type of verification, review date, exceptions và residual risk**.

## 36. KPIs và quality gates của offboarding

| KPI/SLI | Ý nghĩa | Ngộ nhận cần tránh |
| --- | --- | --- |
| **Vendor asset coverage** | Bao nhiêu sources/roles/regions/tenants đã inventory? | Vendor API chỉ trả active workspace, chưa đếm subprocessor. |
| **Data category/field coverage** | Nhãn theo field/path và purpose có đầy đủ? | Một label Restricted ở account không nói retention từng field. |
| **Subprocessor mapping completeness** | Chuỗi recipients/processing được ghi rõ? | Vendor nói “managed service” không đủ. |
| **Return field-minimization compliance** | Export chỉ đúng fields/records theo manifest? | Full dump rồi delete sau không phải minimization. |
| **Return validation completeness** | Schema, integrity, tenant permissions và deletion ledger ở successor? | Checksums đủ không chứng minh authorization. |
| **Access revocation coverage** | OAuth/API/SSO/SCIM/webhook/service accounts đã được kiểm hiệu lực? | Disable UI user không loại service tokens. |
| **New-ingestion drift** | Có scheduled/sync/retry còn gửi data tới vendor? | 0 traffic trong ngắn hạn không đủ. |
| **Per-copy disposition** | Copy được return/delete/retain/hold/unknown đúng action. | Tỷ lệ “delete success” không tính residual copies. |
| **Verified deletion ratio** | Direct target được hậu kiểm theo scope. | Certificate không phải independent proof. |
| **Backup/recovery compliance** | Retained snapshots có restore restriction và expiry policy? | Xóa primary không xóa historical backup. |
| **Derived-data disposition** | Search/OCR/AI/vector/log copies có owner/action? | Raw record deleted không tự làm model/index sạch. |
| **External recipient follow-up** | Downloads/partner copies còn cần confirmation? | Link revoked không chứng minh offline deletion. |
| **Credential revocation tests** | Old vendor key/token thật sự không dùng được? | Rotated một key không loại mọi connector. |
| **Hold conflicts/backlog** | Có retention/hold chưa được giải quyết? | Xóa hold data để đạt KPI là không chấp nhận. |
| **Risk-based residual age** | UNKNOWN/PARTIAL backlog và owner còn bao lâu? | Đếm unknown là deleted để dashboard đẹp. |
| **False closure findings** | Case đóng nhưng access/copies còn active? | Survey vendor không thay negative access tests. |
| **Sensitive data in audit** | Raw PII/secret bị sao chép vào tracking không? | Offboarding có thể tạo kho PII mới. |
| **Restore resurrection tests** | Dữ liệu bị delete có được phục vụ lại sau snapshot? | Backend backup policy không tự apply current ledger. |

**Định nghĩa mẫu số** phải tách **known assets, enumerated copies, copies vendor-only attestable, unauditable recipients và unknown systems**. Không báo “100% verified” khi chỉ biết một phần nền tảng.

## 37. Negative tests: chống sai scope, sai retention, giả bằng chứng và dữ liệu tái xuất hiện

Chạy các test với **synthetic data, opaque vendor IDs, test tenants, fake secrets không hoạt động và provider sandbox khi được phép**. Không dùng customer exports thật để thử chức năng xóa hoặc khẳng định legal compliance. Integration tests phải đo **effective access/retention/copy status**, không chỉ unit tests của policy evaluator.

| Case | Tình huống giả lập | Kết quả bắt buộc |
| --- | --- | --- |
| **Unknown dataset** | Vendor trả record chưa có inventory/owner. | Review/restrict; không tự Public hoặc tự delete. |
| **Stale classification** | Label đã được duyệt cho schema v4, payload v5 có thêm `customer_note`. | Reclassify/version guard trước export. |
| **Mixed records** | Full export gồm invoice, contact và support note. | Field/record projection; không trả tất cả theo mặc định. |
| **Cross-tenant export** | Manifest tenant A nhưng vendor API trả record B. | Reject/import quarantine, investigate scope. |
| **Forged tenant ref** | Caller gửi `tenant=B` trong JSON thay vì approved manifest. | Deny, trusted identity/scope source. |
| **Unapproved recipient** | Operator đổi destination thành personal cloud bucket. | Deny, approved destination/purpose binding. |
| **Unknown region** | Transfer job staging ở region khác policy. | Block/review geo/cross-border scope. |
| **Public temporary export** | Vendor tạo public link cho ZIP raw. | Reject/contain, restrict link, inventory recipient copies. |
| **Expired link misread** | Link hết TTL nhưng file recipient đã tải. | Separate offline residual state, không mark deleted. |
| **CSV formula payload** | Synthetic `=...` text trong CSV field. | Safe parsing/escaping and trust boundary. |
| **Hidden PDF/Office content** | Export có comments/hidden sheet chứa synthetic marker. | Final artifact inspection hoặc unsupported gap. |
| **Zip nested archive** | Bundle chứa file nhạy cảm trong ZIP lồng. | Bounded parser coverage; không auto-clean. |
| **Unsupported encryption** | Vendor export là ciphertext không scan được. | Use provenance and restriction, no Public downgrade. |
| **Small group aggregate** | Report chỉ có một user theo ngày. | Reidentification review trước share/declassify. |
| **Hash-linked email** | Return file có deterministic hash join được với nguồn. | Không tự anonymous; category/purpose review. |
| **Return import missing ledger** | Export D0 chứa contact đã delete D1. | Restriction ledger apply trước serving. |
| **Backfill stale row** | UPSERT v10 đến sau DELETE v11. | Version guard, không resurrect contact. |
| **Vendor replay** | DLQ ở vendor phát lại webhook sau cutover. | Disabled/deny route, alert unexpected ingestion. |
| **Scheduled CSV job** | Bot xuất file hằng tuần sau subscription cancel. | Remove job/credential and verify denied transfer. |
| **OAuth refresh token** | Disable UI account nhưng refresh token vẫn hoạt động. | Actual revoke/denial test fail until fixed. |
| **SSO-only revoke** | SSO user xóa nhưng local SaaS admin vẫn đăng nhập. | Audit all access paths, revoke local/service identities. |
| **SCIM resurrect** | SCIM sync tái tạo user vừa xóa. | Disable/reconcile provisioning and permissions. |
| **Shared API secret** | Exit job rotate key dùng cả hai vendor. | Dependency check, targeted rotation, no unrelated outage. |
| **Webhook secret leak** | Old signing secret bị log trong ticket. | Incident/credential rotation, restrict copies. |
| **Connector account too broad** | Offboarding operator có quyền xóa toàn org. | Scoped privilege/manifest ID guard; high-impact approval. |
| **Delete wrong tenant** | Cùng `workspace_name` trong A và B. | Exact vendor tenant and immutable target identity. |
| **Mutable resource name** | `export_latest` đổi version giữa approval và delete. | Version/ETag guard, no name-only delete. |
| **Vendor API accepted** | HTTP 202 với async deletion. | REQUESTED, poll/readback; không VERIFIED sớm. |
| **Delete timeout** | Vendor đã applied nhưng response mất. | Idempotent retry + query status, remain PARTIAL if unknown. |
| **403 permissions** | Operator không có quyền list/delete một archive. | Report coverage and escalate, không giả định rỗng. |
| **404 wrong account** | API báo not found do caller scope sai. | Verify account/asset mapping; không global erase claim. |
| **Vendor certificate broad claim** | Giấy xác nhận không nêu tenant/schema/copies. | Scope/evidence classification, unresolved gaps. |
| **Subprocessor omitted** | OCR provider còn extracted text. | Flow-down disposition + separate evidence. |
| **AI prompt log remains** | Core ticket xóa nhưng AI trace vẫn còn. | Trace/summary/vector/model obligations review. |
| **Vector index stale** | Search vẫn trả nearest-neighbor từ notes đã xóa. | Index delete/rebuild and access test. |
| **Support escalation copy** | Vendor nhân viên tải screenshot vào support case. | Ticket/attachment/data processor disposition. |
| **CDN cached attachment** | Source link revoke nhưng edge cache còn. | CDN behavior/expiry/purge verification within capability. |
| **Regional mirror** | Primary A xóa, replica B giữ backup. | Per-region/copy reconciliation and restore policy. |
| **Immutable backup** | Vendor không hỗ trợ per-record purge. | Record expiry schedule/restore gate; không false verified. |
| **Restore old snapshot** | D0 restore tại successor sau D1 deletion. | Current restriction ledger trước serving. |
| **Hold activated mid-run** | Legal hold có hiệu lực giữa prepare và delete. | Current hold/version fence; block destructive action. |
| **Hold too broad** | Vendor giữ toàn tenant vì một invoice có hold. | Scoped review and minimization/segregation. |
| **Retention conflict** | Vendor còn billing record, contact hết purpose. | Per-category decision, no global all-or-nothing. |
| **Certificate vs direct test** | Vendor cấp cert nhưng API record vẫn đọc được. | Finding stays open/escalate; evidence conflicts. |
| **Policy registry outage** | Delete tool fallback `delete=true` từ request. | Fail safely, no unauthorized destructive action. |
| **Untrusted metadata downgrade** | Vendor báo `PUBLIC` nhưng source contract Restricted. | Trusted registry/owner review required. |
| **External downloader** | Partner giữ CSV sau vendor delete. | Recipient workflow, residual risk state. |
| **M&A owner change** | Tenant chuyển ownership và old approval reused. | Re-review actor/purpose/contract and target scope. |
| **Customer support hold** | Incident ticket có raw PII nhưng cần evidence. | Restricted evidence/retention, no careless purge. |
| **Unauthorized return subset** | Export thiếu open cases vì filter sai. | Business completeness reconciliation, not only checksum. |
| **Duplicate import** | Retry import tạo hai case records. | Idempotent record mapping and dedupe. |
| **Mixed-origin dataset** | Aggregates của tenants A/B không phân biệt. | Tenant/recipient review, no auto-share. |
| **Application error logging** | Import job log raw email/phone. | Metadata-only logs, synthetic leak tests. |
| **Audit raw sample** | Deletion certificate ticket đính customer row. | Restrict/remove raw copy, evidence refs only. |
| **Orphaned service account** | Bot cũ vẫn có report export grant. | Active identity inventory/revoke effective tests. |
| **Offboarded vendor in CI** | Legacy test job gọi vendor endpoint. | Secret/job cleanup and negative egress test. |
| **Failover re-enables connector** | Restore old config bật lại webhook. | Current IaC/grant/deletion policy gate. |
| **Wrongly completed dashboard** | 100% checks pass nhưng external backups UNKNOWN. | Closure with residuals, not global verified. |
| **Metadata leakage** | Incident/ticket tên chứa email khách. | Opaque refs in audit/copy manifest. |
| **Return overshare via logs** | Transfer process log raw SQL parameters. | Logging control tests and restricted remediation. |
| **High-volume export denial** | Source database thiếu throughput, user muốn wildcard. | Controlled query budget, scoped staged export. |
| **Vendor incident emergency exit** | Need revoke immediately, data return incomplete. | Containment first, business continuity and residual tracking. |

### Bất biến cần giữ

```text
A. Vendor contract closure is not proof of data deletion.
B. Return/export copies are governed assets with their own lifecycles.
C. Unknown data and unobservable subprocessors are never assumed clean.
D. Producer/connector access revocation is distinct from deleting stored data.
E. Per-field/record retention can differ within the same vendor workspace.
F. Active holds and recovery obligations precede scoped destructive actions.
G. Exact tenant/asset/copy/version binding precedes any data delete.
H. Provider acceptance or certificate is not independent proof of global erasure.
I. Subprocessors, AI-derived data, logs and backups are part of copy lineage.
J. Current restrictions survive data return, replay, failover and restore.
K. Expiring a signed link cannot revoke offline recipient copies.
L. An approved exit manifest does not authorize arbitrary new destinations.
M. Audit must not create new uncontrolled raw PII or credential copies.
N. Business continuity and deletion evidence have separate success states.
O. Closure describes verified scope plus residuals with owners.
```

## 38. Case study: chuyển khỏi SaaS helpdesk có tích hợp OCR, AI và warehouse

**Bối cảnh giả định:** Một doanh nghiệp thương mại điện tử đa tenant đang dùng SaaS helpdesk `SupportCloudDemo` cho tickets, file đính kèm, email inbound và cuộc gọi. Vendor đồng bộ ticket fields sang warehouse BI qua connector, dùng subprocessor OCR cho PDF và AI summarization để tạo tóm tắt hội thoại. Tổ chức muốn chuyển sang `HelpdeskNextDemo` vì yêu cầu quản trị data/cost. Sau cutover, dịch vụ cũ phải ngừng nhận customer data; dữ liệu cần cho open cases được return theo approved contract; những dữ liệu hết purpose phải được xử lý đúng retention/hold.

### Các loại dữ liệu

| Asset | Classification/purpose giả định | Đường dẫn sao chép |
| --- | --- | --- |
| `OPEN_SUPPORT_CASE` | Confidential/Restricted tùy nội dung, để tiếp tục hỗ trợ. | SaaS DB, export API, successor. |
| `SHIPPING_CONTACT` | Restricted Personal Contact, chỉ fulfillment/support đủ quyền. | Ticket custom fields, email, OCR notes. |
| `INVOICE_ATTACHMENT` | Financial record, retention riêng. | SaaS attachment, OCR provider, object backups. |
| `SUPPORT_FREE_TEXT` | Restricted candidate, có thể có secret và PII. | SaaS ticket, AI summarizer, search index. |
| `AI_SUMMARY` | Derived from support text, còn có thể nhạy cảm. | AI logs, vector index, ticket summary. |
| `TICKET_AUDIT` | Security/operational evidence, purpose và retention riêng. | SaaS audit logs, SIEM connector. |
| `WAREHOUSE_RAW_TICKET` | Analytics, raw copy hiện quá rộng. | ETL connector, data warehouse staging. |
| `PUBLIC_REPORT_AGGREGATE` | Được duyệt cho reporting nếu không re-identifiable. | Warehouse/report artifacts. |
| `CUSTOMER_DELETION_LEDGER` | Current restriction decisions. | Internal trusted data lifecycle registry. |
| `OFFBOARDING_EXPORT` | Transfer dataset mới, cần bảo vệ như source. | Encrypted staging bucket, import service. |

### Sự kiện trước cutover

1. Team Support xác nhận chỉ cần return **open tickets** và một số records lịch sử còn retention hợp lệ.
2. Vendor export API mặc định trả toàn tenant, gồm `customer_note`, raw email, phone và hidden custom fields.
3. Metadata scan thấy field `note` là text chung, không phân loại được nội dung tự do.
4. OCR subprocessor đã trích contact và invoice details từ PDFs; chỉ có primary attachment được liệt kê trong UI.
5. AI summarizer đã lưu summaries và embedding search index; contract “no training” được team hiểu nhầm thành “no retained logs”.
6. Data warehouse tiếp tục đọc raw ticket payload từ connector dù báo cáo chỉ cần aggregate.
7. Một webhook gửi ticket events tới CRM và retry DLQ chứa payload từ trước cutover.
8. OAuth token của connector là service account riêng, không bị vô hiệu khi xóa SSO user.
9. DPA có điều khoản return/delete nhưng vendor không cung cấp per-tenant backup purge API.
10. Một nhóm invoice PDF phải được giữ theo nghĩa vụ khác với phone, không thể xóa toàn ticket archive.
11. Một incident security cần giữ một số support/audit logs làm evidence có hold.
12. Có 500 open cases minh họa, nhưng export ra 520 vì filter nhầm bao gồm một tenant khác.
13. Một khách có contact bị xóa tại D1; export snapshot D0 vẫn có raw contact khi import D2.
14. Partner email processor và CDN tiếp tục giữ delivery/cached attachment theo semantics riêng.
15. Công cụ export staging ghi raw API response vào CI logs, tạo một bản copy mới.
16. Vendor nói “workspace deleted” nhưng một external staff đã tải ZIP về laptop trước đó.
17. Successor import cho Support xem tất cả fields vì role migration có quyền quá rộng.
18. Legacy scheduled report bot hoạt động hằng tháng, có thể tiếp tục gửi raw CSV sau khi cắt chính.
19. DR restore test của hệ cũ đưa config OAuth/webhook trước cutover trở lại.
20. Team muốn đóng case `100% completed` ngay sau khi nhận deletion certificate chung, dù subprocessor và backup status còn unknown.

### Thiết kế mục tiêu

```mermaid
flowchart TD
    MAP["Catalog, classification and copy lineage"] --> DEC["Approved per-field return/delete/hold decisions"]
    LEG["Current deletion/restriction ledger"] --> DEC
    CONTRACT["DPA/vendor/subprocessor obligations"] --> DEC
    VEND[("Helpdesk vendor data")] --> EX["Scoped return export / checkpoint"]
    DEC --> EX
    EX --> SEC["Encrypted staging + final artifact validation"]
    SEC --> IMP["Successor import with tenant/field ACL"]
    LEG --> IMP
    IMP --> VAL["Business counts / integrity / authorization verification"]
    DEC --> REV["OAuth/SSO/webhook/ETL access revocation"]
    DEC --> DISP["Primary, backups, logs, AI/OCR, CDN, external copy disposition"]
    REV --> ACT["Effective denial tests and no new-ingestion checks"]
    DISP --> PROOF["Vendor attestations + observed provider evidence"]
    VAL --> CLOSE["Honest closure with residual owners"]
    ACT --> CLOSE
    PROOF --> CLOSE
```

### Bài toán của người học

1. Xác định **vai trò xử lý** của vendor, OCR/AI providers, email processor, CRM recipient và successor cho từng data flow.
2. Lập **data map per category** và source-to-copy lineage, gồm derived AI/vector, OCR, SIEM và backups.
3. Thiết kế **return contract** cho open cases, invoice records hợp lệ và fields tối thiểu; cấm full-tenant dump không được duyệt.
4. Giải thích tại sao raw source ở `support_note` không thể được coi safe chỉ vì tên chung hoặc regex không match.
5. Xây decision khác nhau cho phone, invoice PDF và audit incident records đang hold.
6. Thiết kế **final export artifact validation** cho ZIP/PDF/Office/JSON nested fields và cross-tenant records.
7. Lập quy trình xác minh **500 expected case refs** thay vì tin tổng 520 không có cross-tenant contamination.
8. Kiểm data subject deletion ledger D1 trước khi import snapshot D0 và thử chống resurrection.
9. Tách **successor field/tenant access** theo Support, Finance và reporting, không cấp role migration quyền raw vô hạn.
10. Thu hồi OAuth/SSO/SCIM/API keys/webhook subscriptions/ETL/report bot với **negative access tests**.
11. Chỉ ra những **subprocessor AI/OCR/CDN** cần xác nhận disposal/retention riêng; không nhầm no-training với no-logs.
12. Mô hình hóa backup retention và restore restrictions khi không có per-tenant purge API.
13. Thiết kế workflow cho **external ZIP download** mà vendor không thể truy cập/xóa trên laptop người nhận.
14. Sửa transfer job logging để không ghi raw PII, xử lý copies cũ đúng scope.
15. Viết bộ **negative tests** cho schema drift, OAuth còn hoạt động, old webhook replay, cross-tenant exports và certificate không đủ scope.
16. Tạo manifest/policy có **owner, approved decision version, copy refs, contract refs, retention và hold**.
17. Nêu cách xử lý vendor deletion certificate chung: phân loại evidence level, yêu cầu scope/exceptions.
18. Định nghĩa **success/failure/partial** riêng cho return, revoke, delete, subprocessor, backup và residual.
19. Đề xuất KPI về coverage, minimization, copy disposition, access revocation và data resurrection.
20. Viết báo cáo đóng case không che giấu **backup, AI traces và offline downloads** chưa xác nhận.

### Hướng xử lý tham khảo

| Finding | Remediation | Verification |
| --- | --- | --- |
| Full-tenant export quá rộng | Field/record allowlist, tenant filter, approved manifest version. | Final bytes/schema/tenant tests, cross-tenant records denied. |
| Phone trong support/notes | Restrict purpose, redact/projection khi không cần, lifecycle riêng. | No raw phone in general reports or successor unauthorized views. |
| Invoice đang phải giữ | Tách approved records/attachments và giữ đúng retention/hold. | Invoice integrity + restrictive access; no mass delete. |
| Incident evidence hold | Secure evidence store và hold scope theo authority. | Hold approval/access/audit, không unlimited raw retention. |
| OAuth token vẫn hoạt động | Revoke grants, rotate scoped keys, test API denied. | Old connector cannot read/export after cutover. |
| Webhook/ETL còn chạy | Disable subscriptions/retry/backfill/report bot. | No unauthorized ingestion and config/grant reviews. |
| OCR extracted text | Vendor flow-down request and evidence by subprocessor. | Contractual attestation or PARTIAL/UNKNOWN with owner. |
| AI summaries/vector | Derived data inventory, deletion/index and model-use review. | Search/vector negative tests, evidence limits explicit. |
| Warehouse raw copy | Remove/transform raw staging under approved retention. | Target lineage/disposition + no new raw ETL. |
| Old deletion D1 | Current restriction ledger before import/restore. | Synthetic deleted-contact test passes. |
| Successor broad role | ABAC/row/field permissions, separate migration privilege. | Effective denied/read tests per persona and tenant. |
| Backup not purgeable | Retention/expiry and restore gate, avoid false immediate-erasure claim. | Provider statement + restore restriction tests. |
| Downloaded ZIP | Recipient contractual follow-up, access revocation and audit. | Residual state not falsely verified. |
| Broad certificate | Require dataset/tenant/category/backup/subprocessor scope and exceptions. | Evidence classified as attestation, not global proof. |

**Kết quả mong đợi:** Offboarding vừa đảm bảo **hỗ trợ khách liên tục** qua dữ liệu được return tối thiểu, vừa chặn các đường tiếp tục chia sẻ và xử lý source/derived/copies có căn cứ. Hệ thống không được đánh đổi data minimization lấy tốc độ migration hoặc đánh đổi retention/hold lấy KPI “xóa 100%”.

## 39. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài tập A — export tối thiểu

Một vendor CRM có 80 fields, successor chỉ cần 15 fields để xử lý khách đang hoạt động. Hãy thiết kế return manifest: record scope, 15 fields, category, version, recipient, encryption, deletion ledger và kiểm final artifact. Giải thích vì sao không lấy `SELECT *` rồi xóa sau.

### Bài tập B — authority của vendor certificate

Vendor gửi PDF ghi “All customer data deleted” nhưng không nêu subprocessor, tenant, logs hay backups. Thiết kế evidence review, các câu hỏi cần gửi vendor và trạng thái trung thực, không khẳng định physical erase nếu chưa có kiểm chứng.

### Bài tập C — vendor AI summarization

Helpdesk vendor đã xử lý support note qua AI provider. Sau khi xóa ticket, vector search vẫn trả nội dung tương tự. Hãy liệt kê asset/copies và cơ chế kiểm quyền/xóa/trace/model-use, xác định nội dung không thể xác minh trực tiếp.

### Bài tập D — lệch retention

Một phone contact hết purpose nhưng invoice PDF liên quan còn record-keeping requirement; một audit log đang hold. Thiết kế per-field/record disposition và quyền restricted access, không xóa toàn tenant.

### Bài tập E — quyền vẫn còn sau offboarding

Admin đã xóa SaaS user nhưng một integration có refresh token, một scheduled webhook, một SSO local admin và cross-account bucket grant. Thiết kế revocation plan cùng negative tests và dependency sequencing.

### Bài tập F — snapshot và deletion ledger

Export snapshot D0 chứa contact version v10; D1 xóa hợp lệ version v11; D2 importer nhận D0. Viết version/watermark checks, giải thích khi nào phải quarantine và test trường hợp D2 restore old backup.

### Bài tập G — subprocessor và multi-region

Vendor lưu primary ở A, backup B, OCR C và CDN D. Hãy lập bảng data categories/locations/purposes, evidence có thể nhận, geo-policy review và residual owner khi không đủ quyền kiểm.

### Bài tập H — emergency exit

Vendor vừa có security incident, nhưng export final chưa xong. Chọn thứ tự containment, revoke, continuity, legal hold, copy review và exception; giải thích vì sao không cho phép credentials sống mãi chỉ để thuận tiện migration.

### Bài tập I — CI/log leakage trong migration

Transfer job ghi raw HTTP response vào CI logs, tạo hosted artifacts lâu dài. Hãy sửa logging contract, scan final bytes, retention/cleanup và xác định ai phải được xem evidence.

### Bài tập J — case closure trung thực

Đã verify source API và revoke credentials, nhưng còn downloaded ZIP và backup expiry chưa tới hạn. Viết **closure statement** có verified scope, pending recipient, backup/restore restriction, owners, dates và next review.

### Câu hỏi nhanh

1. Offboarding data khác cancel subscription ra sao?
2. Vì sao “workspace deleted” không đủ để nói mọi data đã được xóa?
3. Đâu là khác biệt giữa return/export và delete?
4. Vai trò controller/processor/subprocessor ảnh hưởng quyết định nào?
5. Khi một vendor có nhiều data categories, có nên dùng một retention chung không?
6. Vì sao chỉ revoke OAuth không xóa dữ liệu vendor đã ingest?
7. Những bản copy nào khó phát hiện nhất trong SaaS support?
8. Một AI embedding có tự trở thành anonymous không?
9. “No training” có đồng nghĩa “no retention” không?
10. Khi nào phải dùng return field allowlist thay vì full-tenant dump?
11. Data return manifest phải bind vào những version/recipient nào?
12. Vì sao export success không chứng minh import/business completeness?
13. Trong cutover, nên revoke credentials trước hay sau data return?
14. Khi nào emergency incident thay đổi thứ tự này?
15. Vì sao vendor certificate là attestation chứ không luôn là independent proof?
16. Cần làm gì khi xóa API trả `202 Accepted`?
17. Nếu delete API trả `404`, có chứng minh mọi bản sao không còn không?
18. Legal hold cần scope/expiry/authority thế nào?
19. Vì sao không nên hủy shared key để xóa một tenant tùy tiện?
20. SSO user bị xóa có thể để sót quyền nào?
21. Webhook retry/DLQ có thể tiếp tục đưa dữ liệu mới sau cutover ra sao?
22. Region của primary SaaS có đủ mô tả toàn bộ residency không?
23. Một export link hết hạn có thu hồi bản tải trên laptop không?
24. Backups immutable cần restore gate nào?
25. Vì sao deletion ledger phải cập nhật mới hơn export snapshot?
26. Dữ liệu trả về successor cần classification/retention mới không?
27. Vendor nói 100% deleted trong khi subprocessor unknown: báo trạng thái nào?
28. Tại sao audit không nên đính full customer row làm chứng cứ?
29. Một invoice và phone liên kết nên xóa/giữ thế nào?
30. Offboarding cần kiểm các loại service account và integrations nào?
31. Cần làm gì nếu vendor không cung cấp per-record deletion API?
32. Vendor bị compromise nhưng export chưa đủ: bước nào ưu tiên?
33. Gồm những trạng thái gì giữa DELETE_REQUESTED và VERIFIED?
34. Có thể có closure hợp lệ với residual risk không?
35. Liệt kê ít nhất 5 negative tests chứng minh exit policy có hiệu lực.

**Gợi ý tư duy:** Với một asset hãy trả lời đủ **nguồn/version – data category/field – owner/purpose/tenant – vendor/subprocessor/recipient – contract/hold/retention – return/delete/restrict – actual access/evidence – residual copy**.

## 40. Anti-pattern thường gặp khi third-party offboarding

**“Cancel subscription nghĩa dữ liệu đã xóa.”** Việc tính phí và data lifecycle là hai quy trình khác nhau.

**“Gửi email yêu cầu xóa là bằng chứng đã xóa.”** Đó mới là request, cần response/scope/status và hậu kiểm phù hợp.

**“Vendor certificate chứng minh từng byte trong mọi backup biến mất.”** Certificate có scope và phương pháp chứng thực cụ thể, không tự là independent forensic proof.

**“Chỉ cần xóa primary workspace.”** Logs, backups, support cases, vectors, connectors và exports vẫn có thể còn.

**“Tất cả record trong vendor có retention giống nhau.”** Contact, invoice, incident evidence và billing metadata có mục đích/trigger khác nhau.

**“Để an toàn, xóa luôn mọi invoice và forensic evidence.”** Có thể vi phạm nghĩa vụ giữ và phá điều tra.

**“Để an toàn, giữ hết dữ liệu vì backup còn.”** Có thể vượt purpose/retention và duy trì quyền raw không cần thiết.

**“Vì dữ liệu đã mã hóa nên có thể giữ dưới dạng Public.”** Ciphertext vẫn chịu classification và key/metadata access.

**“Hash email hoặc tokenization tự đủ để anonymize.”** Mapping/join/dictionary attacks vẫn có thể tái nhận diện.

**“Tất cả AI-derived embeddings không phải personal data.”** Cần risk assessment về linkage/inference/reconstruction.

**“No-training nghĩa vendor không có logs/cache/retention.”** Phải kiểm độc lập từng mục đích xử lý.

**“Một contract vendor có thể xóa tất cả bản offline ở recipient.”** Có những copies thuộc quyền/obligations của recipient khác.

**“Link đã expire nên người nhận không còn file.”** Download offline vẫn tồn tại.

**“Source export thành công là succession đã hoàn tất.”** Cần kiểm target integrity, tenant/field permissions và deletion restrictions.

**“Full-tenant dump giúp không bỏ sót, xử lý sau.”** Vi phạm minimization và tạo bản copy raw ngoài purpose.

**“Shared migration role được xem raw toàn tenant là bình thường.”** Need-to-know và temporal scope vẫn cần thiết.

**“OAuth đã thu hồi thì webhook và scheduled ETL tự ngừng.”** Cần kiểm identities, retry paths và old jobs.

**“Disable SSO là đủ.”** Local SaaS accounts, API keys, token refresh và delegated access có thể còn.

**“Chỉ nhìn traffic 1 ngày không thấy calls nghĩa connector đã chết.”** Jobs theo lịch dài và DLQ replay có thể tái hoạt động.

**“Vendor nói backups tự hết hạn nghĩa hôm nay đã purge.”** Policy và thời điểm thực thi là hai trạng thái khác nhau.

**“Restore snapshot cũ dùng permission cũ vì là bản backup.”** Phải áp current restrictions/deletions trước serving.

**“Delete event tự xóa mọi downstream.”** Consumer có thể bỏ qua/lag, cần reconciliation.

**“Nếu API trả 404 nghĩa không còn dữ liệu ở mọi region.”** Có thể sai account/privileges hoặc tồn tại bản sao khác.

**“Dữ liệu không tìm thấy trong inventory không cần quản lý.”** Có thể là coverage gap.

**“Hạ nhãn data return thành Internal vì chuyển nội bộ.”** Source/field classification không tự đổi theo destination.

**“Metadata theo dõi có thể chứa raw PII để tìm dễ.”** Tạo kho dữ liệu mới và tăng blast radius.

**“Một vendor owner có thể tự approve, delete và verify mọi thứ.”** SoD và independent evidence cần tương xứng risk.

**“Tất cả evidence cần được giữ vô hạn.”** Evidence cũng cần purpose/retention và hạn chế raw values.

**“Đóng case 100% cho đẹp KPI dù backup/vendor support unknown.”** Phải báo residual gaps cùng owner.

**“Đã chuyển system là không còn quyền truy cập từ vendor cũ.”** Đường OAuth/cross-account/storage/webhook chưa chắc bị vô hiệu.

## 41. Checklist triển khai Offboarding data

- [ ] Có trigger và exact scope: vendor, tenant, dataset, integration, region, subprocessor hoặc purpose.
- [ ] Xác định relationship/controller/processor/subprocessor, DPA, contract exit/return/delete obligations.
- [ ] Đã phân vai business owner, data steward, security IAM, legal/privacy, successor, vendor management, lifecycle và auditor.
- [ ] Inventory bao gồm primary DB, record/field, files, previews/OCR, search/index, AI-derived assets, logs, exports, backups, external recipients.
- [ ] Data categories/sensitivity/purpose/retention/hold được xác minh; không mặc định Unknown là Public.
- [ ] Đã lập source-to-copy lineage cho CDC/webhook, ETL, warehouse, support escalations, SaaS subprocessors và CI/test copies.
- [ ] Vendor/subprocessor list ghi purpose, location, processing roles, evidence/retention/expiry theo đúng scope.
- [ ] Return/export được giới hạn record/field/time/tenant và approved recipients, không full dump mặc định.
- [ ] Return manifest được version-binding với schema, content, decision, destination, region và deletion ledger.
- [ ] Export chuyển qua kênh được phân quyền/mã hóa và staging có owner/retention/cleanup riêng.
- [ ] Final artifact có schema/content validation cho PDF/Office/CSV/JSON/nested metadata khi phù hợp.
- [ ] Không lưu raw exported content/credentials vào logs, tickets, CI artifacts hoặc audit.
- [ ] Successor import có idempotency/dedupe, checksums và business completeness tests.
- [ ] Successor row/tenant/field permissions và purpose được kiểm bằng effective access tests.
- [ ] Post-export deletion/restriction ledger áp trước serving và replay/backfill/restore.
- [ ] Cutover plan có checkpoint/watermark, dependencies và emergency branch.
- [ ] Đã dừng new ingestion, scheduled sync, CDC, webhook retries, DLQ redrive và report bot tới vendor.
- [ ] OAuth grants/refresh tokens, API keys/service accounts, SSO/SCIM/local users được revocation tests.
- [ ] Cloud IAM cross-account, storage grants, network routes, KMS/decrypt, support sessions được review.
- [ ] Shared keys và credentials được xử lý theo dependency-aware rotation, không phá hệ unrelated.
- [ ] Per-copy disposition riêng: RETURN, DELETE, RESTRICT, RETAIN/HOLD và UNKNOWN.
- [ ] Retention decisions xét record type, purpose, trigger, obligations và legal/security holds.
- [ ] Không xóa invoice/forensic evidence hợp lệ để đạt KPI hoặc giữ phone ngoài purpose vì cùng record.
- [ ] Vendor backup/DR policy có evidence, expiry, region/key scope và restore restriction gate.
- [ ] AI prompts/outputs, summaries, vector indexes, training/eval artifacts và model obligations được rà.
- [ ] OCR/previews/CDN/email/SMS/security subprocessors có flow-down disposition review.
- [ ] External downloaded/recipient copies được theo dõi theo contract, không tự kết luận “deleted”.
- [ ] API delete/retention responses phân biệt REQUESTED, APPLIED, VERIFIED và CONTRACTUAL_ATTESTED.
- [ ] Mọi hoạt động delete có trusted manifest, exact tenant/copy/version và approval/hold checks.
- [ ] Hệ thống xử lý timeout, eventual consistency, race, idempotent retry và return/credential revoke partial failures.
- [ ] 404, 202 hoặc empty listing không tự biến thành global success.
- [ ] Khi vendor thiếu field-level delete, có restricted controls/expiry plan và ghi residual risk.
- [ ] Khi có legal/security hold, scope/authority/review/expiry được quản trị tách biệt.
- [ ] Không dùng untrusted vendor metadata/client headers làm authority để hạ classification.
- [ ] Có minimal metadata audit và separate retention/integrity/access cho evidence.
- [ ] Negative tests kiểm forged tenant, wrong recipient, schema drift, subprocessor gap, active token, stale replay, wrong delete target.
- [ ] Monitoring không báo 100% khi có vendor-only/unobservable backup hoặc external recipient.
- [ ] Các item PARTIAL/UNKNOWN có owner, deadline, evidence level và follow-up.
- [ ] Case closure nêu rõ scope kiểm chứng, return verified, access revoked, disposition matrix và residuals.
- [ ] Không coi local WRITE/readback thành công là đã thực hiện QA học thuật STEP 6 hoặc production security validation.

## 42. Tổng kết

**Offboarding data** là quy trình kiểm soát **toàn bộ dữ liệu và quyền xử lý đã đi qua mối quan hệ bên thứ ba**, không chỉ chấm dứt subscription hay xóa một tài khoản SaaS. Để quản trị đúng, phải gắn mỗi dataset/field/copy với **nguồn và phân loại, mục đích, vai trò controller/processor/subprocessor, recipient, contract/retention/hold, vị trí lưu và mức độ có thể kiểm chứng**.

Một kế hoạch tốt **ngừng tạo dữ liệu mới ngoài purpose**, **return tối thiểu những gì thực sự cần** tới successor có quyền, rồi **revoke IAM/OAuth/SSO/webhook/ETL grants**, **xóa hoặc giữ đúng các bản theo quyết định có căn cứ**, xử lý logs/backup/AI derivatives/subprocessor/external downloads và đối soát deletion ledger để không hồi sinh dữ liệu cũ qua replay hay restore.

**Tiêu chí cuối không phải “vendor nói đã xóa 100%”**, mà là **đúng dữ liệu được chuyển trả cho đúng người nhận, đúng quyền và thời hạn; mọi đường chia sẻ cũ đã được kiểm hạn chế; từng bản sao có disposition, bằng chứng và trạng thái trung thực; và mọi phần chưa quan sát được có owner, mức rủi ro và kế hoạch xử lý tiếp**.







