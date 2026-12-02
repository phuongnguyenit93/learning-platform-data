# Data minimization policy: chính sách tối thiểu hóa dữ liệu có thể thực thi và kiểm chứng

**Data minimization policy** là tập các **quy tắc quản trị được phê duyệt** nhằm bảo đảm tổ chức **chỉ thu thập, tạo, sử dụng, lưu, truy cập và chia sẻ những dữ liệu phù hợp, liên quan và cần thiết cho từng mục đích được xác định**; duy trì dữ liệu chỉ trong khoảng thời gian và phạm vi có căn cứ, đồng thời **kiểm soát bản sao, dữ liệu dẫn xuất, logs, backups, môi trường thử nghiệm và bên thứ ba**. Chính sách không chỉ là khẩu hiệu “thu càng ít càng tốt”; nó phải xác định **ai được quyết định, phương pháp đánh giá tính cần thiết, điểm áp dụng, ngoại lệ, bằng chứng và xử lý sai lệch**.

Bài thuộc chương **Governance** của dịch vụ `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, gắn với phạm vi: **thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến mục đích xử lý/phạm vi chia sẻ; áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn vòng đời**. Data minimization policy ở đây đóng vai trò **nguồn thẩm quyền chính sách** để kiến trúc, phát triển, vận hành, mua sắm và giám sát cùng tuân theo các quyết định nhất quán.

> **Nguyên tắc trung tâm:** Tính cần thiết phải được chứng minh **trước khi thu thập hoặc phát sinh một bản sao**, dựa trên **mục đích, loại dữ liệu, độ chi tiết, quyền của người nhận và thời hạn**. Dữ liệu đã được thu thập quá mức không trở thành hợp lệ chỉ nhờ mã hóa hoặc masking sau đó. Ngược lại, chính sách không yêu cầu xóa bừa mọi record khi vẫn có nghĩa vụ lưu giữ hợp lệ hoặc phải bảo toàn khả năng khôi phục; các ngoại lệ đều có **căn cứ, giới hạn, owner và thời điểm rà soát**.

**Mục tiêu học tập:** Người học có thể viết chính sách tối thiểu hóa dữ liệu phân biệt với procedure/standard; thiết lập governance/RACI và quyền phê duyệt; lập **purpose–data element–recipient–retention matrix**; kiểm tính cần thiết và giải pháp ít dữ liệu hơn; định nghĩa control theo vòng đời (collection, processing, access, export, telemetry, backups, test/AI, deletion); xây policy-as-code, data contract và enforcement tại API/DB/events; quản trị exceptions, version/change control, attestations, monitoring, violations và audits; triển khai case study, negative tests và checklist.

**Giới hạn:** Bài dùng ví dụ giả định thương mại điện tử, schema/YAML/JSON/SQL/Java và các khái niệm quản trị phổ biến. Nó **không tự đưa ra thời hạn giữ dữ liệu, cơ sở pháp lý, mức thông báo hay quyền của chủ thể dữ liệu áp dụng cho mọi quốc gia**. Khi triển khai phải đối chiếu luật, hợp đồng/DPA, chính sách nội bộ, authority và hệ thống thật. Các đoạn code là mẫu giáo dục, không tự trở thành kiểm soát production. Content QA học thuật chuyên sâu thuộc **STEP 6**, ngoài phạm vi bước viết này.

## 1. Data minimization: “cần thiết cho mục đích” khác với “càng ít byte càng tốt”

Tối thiểu hóa không đơn thuần là giảm dung lượng lưu trữ. Một tập dữ liệu nhỏ vẫn có thể chứa **một trường cực kỳ nhạy cảm không cần dùng**; một tập dữ liệu lớn hơn có thể cần thiết để duy trì giao dịch và chứng từ đúng nghĩa vụ.

Chính sách phải trả lời đủ năm câu hỏi:

1. **Mục đích nào?** Từng mục đích phải cụ thể và có owner, không dùng `general analytics` để xin mọi field.
2. **Dữ liệu nào?** Field/record/file/derived feature và độ chi tiết nào thật sự cần?
3. **Ai cần?** Actor, service, processor, tenant, recipient, environment và quyền tương ứng.
4. **Cần trong bao lâu?** Trigger bắt đầu/kết thúc, retention rule, legal/incident hold và cách xử lý sau hạn.
5. **Cần bao nhiêu bản sao?** Database, cache, index, event, export, log, backup, vendor và test; có cách thay thế ít bản hơn không?

Ví dụ hệ thống báo doanh thu tháng chỉ cần `order_ref` (hoặc ID pseudonymous phù hợp), `amount_minor`, `currency`, `reporting_period`. **Không cần** `delivery_phone`, `delivery_address`, raw support notes hoặc full customer entity, dù chúng có sẵn trong cùng bảng `orders`.

Tối thiểu hóa gồm **sự phù hợp, tính liên quan và giới hạn cần thiết** theo ngữ cảnh, không phải xóa bằng mọi giá. Nếu cần địa chỉ thật để giao hàng, có thể thu thập ở bước fulfillment, cấp quyền cho shipping theo tác vụ và ngừng sử dụng sau khi purpose kết thúc, thay vì bỏ chức năng giao hàng.

## 2. Phân biệt policy, standard, procedure, control và evidence

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Principle** | Tại sao cần minimization? | Chỉ xử lý dữ liệu phù hợp và cần cho mục đích xác định. |
| **Policy** | Tổ chức **phải/không được** làm gì, ai có thẩm quyền? | Không xuất raw contact sang BI nếu không có purpose, approval và field contract. |
| **Standard** | Tiêu chuẩn kỹ thuật tối thiểu nào? | Mọi external export có approved schema/field allowlist và recipient binding. |
| **Procedure/runbook** | Ai thực hiện bước nào khi request/change/violation? | Data owner duyệt, engineering implement, security verify, steward cập nhật registry. |
| **Technical control** | Quy định được thực thi ở đâu? | API DTO projection, ABAC, RLS+column grants, event schema gate, DLP, retention job. |
| **Control test** | Kiểm cách nào biết control thật chạy? | Synthetic request thử raw contact từ Finance bị deny tại response bytes. |
| **Evidence/record** | Lưu gì để kiểm toán và khắc phục? | Policy version, approval ref, asset/field refs, test result, target copy disposition. |
| **Exception** | Trường hợp nào khác chuẩn nhưng được duyệt? | JIT read một case trong thời hạn/actor/purpose cụ thể. |

**Chính sách phải có lực điều hành**, chẳng hạn chỉ định **MUST**, **MUST NOT**, **SHOULD**, quyền ra quyết định và trạng thái fail-safe. Cấu hình YAML trong repository **không tự chứng minh** một PEP đã được triển khai; cần test **effective behavior**, bao gồm các đường bypass, debug và data export.

## 3. Phạm vi áp dụng: dữ liệu, thao tác, người xử lý và môi trường

Một minimization policy nên định nghĩa scope qua nhiều chiều:

| Chiều | Những gì cần đưa vào |
| --- | --- |
| **Data type** | Personal/contact, financial records, credentials, business confidential, audit evidence, free text, AI-derived assets. |
| **Granularity** | Field, row, document, attachment, topic, object, partition, tenant, dataset và bản dẫn xuất. |
| **Lifecycle** | Collection → processing → access → sharing → storage/copy → retention → deletion/restore. |
| **Actors** | Employee, contractor, support, developers, services, integrations, CI, vendor, subprocessor, recipient. |
| **Environment** | Production, DR, staging, test, local, analytics, AI, monitoring, SaaS, cloud region. |
| **Channel** | API, UI, event broker, exports, email/chat, storage link, logs, backups, report/CI artifacts. |
| **Time** | Purpose start/end, case assignment, contractual event, retention trigger, hold, exception expiry. |
| **Authority** | Business/data owner, security/privacy/legal, retention owner, technical enforcement owner, auditor. |

**Vùng ngoài tầm quan sát cũng nằm trong scope quản trị** nếu data có thể đã đi đến đó. Không biết vendor backup nào giữ dữ liệu phải ghi là **UNKNOWN/unobserved với owner**, không tự loại khỏi chính sách để dashboard đạt 100%.

### Policy áp vào cả dữ liệu hệ thống tạo ra

Không chỉ các trường người dùng điền vào form. **Object names, trace IDs, user agents, IP addresses, link tokens, embeddings, analytics features, OCR text, preview thumbnails, SQL logs, snapshots và test fixtures** đều có thể mang dữ liệu hoặc dẫn tới tái nhận diện. Một bản sao `orders.csv` trên laptop nhân viên không tự đổi classification vì file đã rời database.

## 4. Governance charter: mục tiêu, quyền, nguyên tắc và thời điểm review

Một policy có khả năng vận hành cần **phần mở đầu được phê duyệt**:

- **Policy ID/name/version/effective date** và repository chính thức, owner quản trị.
- **Mục tiêu điều chỉnh:** giới hạn thu thập, processing, sharing, access, retention, copies.
- **Nguồn chuẩn:** data catalog/classification, purpose register, retention/hold registry, IAM/recipient inventory, contract/DPA.
- **Phạm vi người/đơn vị:** employees, workloads, vendors, affiliates, subprocessors, environments.
- **Định nghĩa dữ liệu nhạy cảm và granularities** với cơ chế đánh nhãn/unknown.
- **Tuyên bố bắt buộc:** default-deny raw sharing khi không có purpose/recipient/field contract.
- **Con đường cấp ngoại lệ:** reviewer độc lập, scope, expiry, compensating controls.
- **Trường hợp hold/nghĩa vụ pháp lý:** authority xem xét, preservation tách biệt khỏi processing rights.
- **Kiểm tra/giám sát:** technical controls, negative tests, audit evidence, drift, KPI và violation workflows.
- **Chu kỳ rà soát:** trigger theo schema/feature/vendor/legal changes và review định kỳ có owner, không chỉ ngày ký.

**Không viết policy chỉ để đạt compliance checkbox.** Mỗi điều khoản phải có **enforcement owner** và một bằng chứng khách quan cho trường hợp đúng/sai.

## 5. RACI và separation of duties cho minimization policy

| Vai trò | Trách nhiệm | Quyền không nên tự nhận |
| --- | --- | --- |
| **Policy sponsor/governance board** | Phê duyệt policy cấp tổ chức, chấp nhận risk có thẩm quyền. | Quyền raw read/write mọi hệ thống. |
| **Business/product owner** | Nêu use case, business necessity, expected outcome và purpose. | Tự sửa classification hoặc retention vì tiện. |
| **Data owner/steward** | Field categories, data inventory, purpose-to-field decision, lineage và quality. | Tự bỏ qua security review cho export nhạy cảm. |
| **Privacy/legal** | Đánh giá lawful basis, rights, contractual retention/hold/transfer theo tình huống. | Thay thế thực thi kỹ thuật mà không kiểm PEP. |
| **Security/IAM** | Threat model, effective access/recipient/key scopes, policy enforcement guidance. | Mặc định giữ mọi raw logs hoặc keys vô hạn. |
| **Engineering/platform** | Build DTO/schema gates, storage, deletion, monitoring và tests. | Tự duyệt exception cho code mình viết. |
| **Vendor/procurement owner** | Contract/DPA/subprocessors, return/deletion/retention obligations. | Tin vendor certificate là global erasure không cần scope. |
| **Retention/records owner** | Due triggers, record-type retention, holds, backups và restore restrictions. | Xóa hold/evidence để giảm chi phí. |
| **Independent assurance/auditor** | Review evidence, sample tests, coverage và residual gaps. | Truy cập raw records nếu chỉ cần metadata. |

### Ma trận trách nhiệm thực hành

- **Đề xuất field mới:** Product giải thích mục đích → steward phân loại/necessity → privacy/security review khi cần → engineering implement → assurance verify.
- **Tạo export mới:** Recipient và field contract phải approved trước → platform cấp quyền hẹp → monitoring/CI test actual bytes.
- **Gia hạn retention:** Records/legal authority xem basis → steward rà copy inventory → owner phê duyệt → lifecycle team apply và verify.
- **Cần xem raw tạm thời:** requester trình bày case/purpose → reviewer độc lập duyệt JIT scope → IAM cấp giới hạn → post-use audit.
- **Phát hiện violation:** security/owner contain → data owner đánh giá affected categories → retention/third-party teams xử lý bản sao → reviewer xác minh kết quả.

**Phân quyền quyết định không bằng phân quyền đọc dữ liệu.** Một người có quyền duyệt lý do kinh doanh không tự có quyền tải toàn bộ database.

## 6. Data inventory và lineage là tiền đề của policy

Không có **data map** thì không biết một chính sách đang điều chỉnh những gì và bản sao nào bị bỏ sót.

Từng data element/copy nên có các trường metadata:

- `asset_ref`, `field_path`, `data_category_ref`, `classification_ref` và phiên bản.
- `source_system_ref`, `source_kind` (provided, generated, derived, production-derived, unknown).
- `purpose_ref`, `business_owner_ref` và `processing_activity_ref`.
- `subject_category_ref` khi thích hợp nhưng không lưu raw subject values.
- `controller/processor/subprocessor` roles theo luồng dữ liệu cụ thể.
- `recipient_scope_ref` và approved region/tenant/env.
- `retention_policy_ref`, trigger/time basis, `hold_ref`, disposition/version.
- `copy_kind`: primary, replica, cache, search, warehouse, event, log, export, backup, CI, offline.
- `data_contract_ref`, schema version, enforcing PEP/technical owner.
- `last_verified_at`, evidence ref và unknown coverage.

### Mối quan hệ không phải một chiều

```mermaid
flowchart TD
    C["Approved business purpose"] --> M["Purpose-to-field decision matrix"]
    CL["Trusted data category/classification"] --> M
    R["Retention and hold rules"] --> M
    M --> API["Collection and API projection"]
    API --> DB[("Primary DB / source of truth")]
    DB --> EVT[("Events / CDC / consumer")]
    DB --> IDX[("Search and cache")]
    DB --> BAK[("Backup / DR")]
    DB --> EX[("Exports / partner / SaaS")]
    EVT --> WH[("Warehouse / analytics")]
    EX --> EXT[("External recipient copies")]
    M --> PEP["Field, purpose, tenant and recipient controls"]
    PEP --> API
    PEP --> EVT
    PEP --> EX
    PEP --> WH
    PEP --> DB
    BAK --> REST["Restore gate: current restrictions before serving"]
    REST --> DB
```

**Mỗi mũi tên tạo ra bản sao hoặc điểm phục vụ mới cần purpose, rights và retention.** Có thể hợp nhất nhiều copy nhưng không được vì tiết kiệm mà phá tính sẵn sàng hoặc nghĩa vụ giữ. Với backup/replica không hỗ trợ field delete, policy phải nêu **restore restriction, expiry evidence và residual owner** thay vì giả vờ xóa ngay.

## 7. Purpose-to-data element matrix: đơn vị quyết định trung tâm

Một policy dễ áp dụng nhất khi gắn **mục đích cụ thể** với tập trường được phép.

| Mục đích | Dữ liệu tối thiểu | Dữ liệu thường không cần | Người nhận/điều kiện |
| --- | --- | --- | --- |
| **Giao hàng** | `order_ref`, address/contact cần cho carrier, shipping status. | Marketing preferences, support free-text không liên quan. | Assigned Shipping/carrier trong nhiệm vụ đang active. |
| **Báo cáo doanh thu** | `reporting_period`, `amount_minor`, `currency`, đôi khi scoped order ref. | Raw phone/address, full customer profile, password/tokens. | Finance/BI approved; aggregate khi đáp ứng mục đích. |
| **Hỗ trợ đơn hàng** | `case_ref`, order status, masked contact hint, notes đã lọc. | Full shipment contact của mọi tenant. | Support persona được phân công, thời hạn theo case. |
| **Xử lý hoàn tiền** | Order/payment transaction refs, amount, refund status. | Delivery address nếu không cần cho refund investigation. | Refund service/authorized reviewer. |
| **Phát hiện gian lận** | Risk signals được chứng minh là cần, thời hạn và use-case cụ thể. | Tất cả free-text/log body không qua necessity review. | Authorized risk service, purpose-specific data contract. |
| **Security investigation** | Event/actor/asset refs, timestamps, approved evidence subset. | Full raw request bodies nếu metadata đủ. | SOC/JIT evidence access, hold theo case. |
| **Phục hồi thảm họa** | Copy dữ liệu cần cho approved restore point. | Bản clone test phát sinh thêm không có mục đích. | Restricted DR operator, restoration current-policy gate. |
| **Regression testing** | Synthetic fixtures giữ logic/biên cần thiết. | Production customers, live secrets, full support attachments. | Isolated CI/test environment. |

### Vì sao cần row-level và purpose-level scope

Ngay cả field được phép cũng không có nghĩa được xử lý **mọi record**. Carrier A có thể cần raw contact chỉ đối với **đơn được giao**, Finance có thể cần doanh thu của một khoảng thời gian, Support cần ticket đang phụ trách. **Field allowlist + record/tenant filter + recipient/purpose scope** mới tạo nên quyết định có ý nghĩa.

### Mẫu đánh giá field cần thiết

Mỗi `purpose_ref + field_path` có thể ghi:

| Thuộc tính | Giá trị ví dụ |
| --- | --- |
| Approved purpose | `MONTHLY_SALES_REPORTING`. |
| Field | `orders.amount_minor`. |
| Business question | Tổng doanh thu theo kỳ và đơn vị tiền. |
| Necessity rationale | Trực tiếp tính tổng, không thể thay bằng count. |
| Lower-data alternative | Pre-aggregated amount by period nếu không cần row-level. |
| Granularity/time window | Báo cáo tháng, tenant và vùng đã duyệt. |
| Category | Financial Record/Confidential. |
| Recipient | `finance_reporting_processor`. |
| Controls | Role filter, schema contract, log redaction, export TTL. |
| Retention | `finance_report_retention_policy_ref` theo owner. |
| Approval/version | `data_necessity_decision_v4`. |
| Test/evidence | Approved output schema + synthetic absence test. |

**Dùng tham chiếu policy/version** thay vì viết thẳng một hạn giữ giả định hoặc nêu mọi email được giữ “7 năm” không có căn cứ.

## 8. Necessity test: chứng minh dữ liệu thực sự cần, thay vì “có thì dùng”

Đánh giá tính cần thiết trước khi duyệt một field hoặc copy có thể gồm:

1. **Mục tiêu kinh doanh/hoạt động** xác định được, không quá rộng.
2. **Kết quả mong đợi** đo được và gắn với actor/purpose.
3. **Mối liên quan nhân quả** giữa field và kết quả, không chỉ “có thể hữu ích”.
4. **Giải pháp ít dữ liệu hơn:** aggregate, derived flag, truncated/masked value, on-demand read, ephemeral processing.
5. **Độ chi tiết tối thiểu:** exact phone/address hay chỉ country/city/bucket?
6. **Phạm vi record/tenant/time:** tất cả customers hay chỉ current active cohort?
7. **Tần suất và thời điểm thu:** luôn thu trước hay chỉ khi cần thực thi bước đó?
8. **Người nhận:** system nội bộ hay processor/subprocessor; có thể compute gần nguồn?
9. **Bản sao và lifetime:** có cần raw payload trong log, event, warehouse, backup?
10. **Rủi ro và impacts:** re-identification, unintended reuse, vendor access, regulatory/contract concerns.
11. **Data subject transparency và lawful basis** theo authority applicable; không lấy necessity thay thế mọi căn cứ.
12. **Đầu ra tài liệu:** decision ACCEPT/REWORK/REJECT cùng owner, schema version, evidence.

### Những phương án thay thế

- Thay `date_of_birth` bằng `is_above_required_age` nếu chỉ cần xác minh điều kiện tuổi, với cách chứng minh đáng tin.
- Thay tọa độ GPS chính xác bằng **region coarse** nếu chỉ cần phân vùng giao hàng.
- Thay danh sách raw transactions bằng aggregate khi use case chỉ cần tổng.
- Thay gửi full `OrderEntity` vào Kafka bằng event contract explicit fields.
- Thay lưu full request body để debug bằng trace/opaque error code và bounded restricted evidence khi có incident.
- Thay copy prod DB sang CI bằng synthetic fixtures và tests.
- Thay nhiều systems tự lưu raw phone bằng **purpose-scoped retrieval** từ hệ nguồn.

**Không cho rằng một alternative ít dữ liệu luôn tương đương về nghiệp vụ.** Nếu không đáp ứng purpose hợp lệ, phải ghi lập luận, thử nghiệm và được phê duyệt mức dữ liệu tối thiểu đủ dùng, không đơn thuần xóa field.

## 9. Classification và minimization hỗ trợ nhau nhưng không đồng nhất

**Classification** trả lời “đây là dữ liệu gì, nhạy cảm ra sao và yêu cầu bảo vệ nào?”; **minimization** trả lời “có cần tạo/thu/giữ/chia sẻ dữ liệu này tại đúng thời điểm và purpose hay không?”.

| Nhầm lẫn | Quyết định đúng |
| --- | --- |
| `RESTRICTED` nên cấm xử lý trong mọi trường hợp. | Có thể cần cho một purpose hợp lệ với authorization và hạn chế chặt. |
| Dữ liệu `PUBLIC` được giữ mãi. | Vẫn đánh giá purpose/retention/copy count và rights. |
| Mã hóa field làm field không cần minimization. | Ciphertext vẫn là data/copy cần purpose và key lifecycle. |
| Hash email thành anonymous. | Mapping, join/dictionary/re-identification còn phải đánh giá. |
| Tokenization đã xóa raw data. | Token vault và source mapping vẫn cần lifecycle/permissions. |
| Dữ liệu trong CI tự nhẹ nhạy cảm. | Source/provenance quyết định; prod-derived test copy vẫn có rủi ro. |
| Đã masked UI thì API/log/export an toàn. | Kiểm output thực ở từng PEP/recipient, không chỉ presentation. |
| Chỉ cần data category cấp table. | Có thể cần field/record/document/JSON path granularity. |

**Unknown classification phải dẫn tới review hoặc restrictive handling**, không mặc định Public. Với file mixed content, bảo vệ bundle theo mức phù hợp để không lộ thành phần nhạy cảm; có thể tách file/data contract để giảm phạm vi cần giới hạn.

## 10. Minimization by design theo toàn bộ vòng đời

```mermaid
flowchart LR
    DES["Purpose and necessity review"] --> COL["Collect only approved fields"]
    COL --> USE["Process with tenant/role/purpose boundaries"]
    USE --> SHARE["Share only approved projection/recipients"]
    USE --> STORE["Store with retention and copy catalog"]
    STORE --> EXP["Expire, delete, restrict or hold"]
    STORE --> BACK[("Backup/DR")]
    BACK --> REST["Restore: current policy and deletion ledger"]
    REST --> USE
    COL --> OBS["Minimal logs/telemetry"]
    USE --> OBS
    SHARE --> OBS
    OBS --> AUD[("Governed metadata evidence")]
    GOV[("Versioned policy + classification + contracts")] --> DES
    GOV --> COL
    GOV --> USE
    GOV --> SHARE
    GOV --> EXP
```

Một design review cần hỏi ở **mọi mũi tên sinh bản sao**:

- Có thể **không sinh** bản copy này?
- Có thể giảm **fields/records/granularity/time**?
- Copy này có recipient/owner/retention independent?
- Tự động hóa nào có thể **tiếp tục tái tạo raw data** sau khi source đã xóa?
- Có kiểm **late events, retries, snapshots, restores** và vendor/offline copies không?

## 11. Collection minimization: giao diện, backend API và ingestion

Policy nên quy định **không thu thập dữ liệu “phòng khi cần”**, đặc biệt với các field nhạy cảm hoặc free-text:

- **Just-in-time collection:** chỉ thu địa chỉ giao hàng ở bước cần fulfillment; không hỏi mọi visitor ngay khi xem sản phẩm.
- **Optional-by-default:** trường phụ không cần cho giao dịch thì tùy chọn, không dùng pre-ticked choices để biến dữ liệu thành bắt buộc khi không có cơ sở.
- **Validation & allowlist:** API chỉ nhận field/path được schema contract cho phép; không mass-assign mọi field client gửi.
- **Hidden fields:** mobile/web có thể tự gửi metadata như device ID, geolocation, advertising IDs; phải inventory và đánh giá purpose.
- **Free-text/attachments:** giảm các ô note unrestricted; hướng dẫn không nhập secrets hoặc third-party PII; kiểm attachments/OCR.
- **Telemetry/analytics SDK:** không bật mặc định thu full session replay, keystrokes, screen captures nếu purpose không cần.
- **Batch import:** reject extra columns, wrong tenant/region, stale classification thay vì nhập hết rồi xóa sau.
- **Error handling:** rejected payloads không được lưu nguyên raw vào debug logs.
- **Data accuracy:** dữ liệu cần thiết vẫn phải đủ chất lượng; minimization không phải làm sai nghiệp vụ.
- **Consent/lawful basis:** nếu cần theo hệ pháp lý, đánh giá riêng; minimization không thay thế tính hợp pháp của xử lý.

### Ví dụ API thiết kế

Thay vì nhận một DTO chứa `customer_profile` với hàng chục trường, endpoint giao hàng có thể chấp nhận `delivery_details` theo contract hẹp, phân loại field, giới hạn tenant/task và thời gian. Đặc biệt **deny unknown fields** với input high-risk; log lỗi chỉ nêu field path/reason, không echo raw payload.

## 12. Processing và access minimization: dữ liệu đã có vẫn phải giới hạn

Không thể coi “internal database” là một purpose duy nhất. Quyền truy cập cần gắn:

- **Least privilege**: actor và service chỉ có hành động/fields cần.
- **Purpose-based or ABAC conditions**: assigned case/task, valid order state, region/tenant.
- **Field projection/masking**: Support có masked contact; Shipping task có raw khi được duyệt.
- **Temporal access**: JIT và break-glass theo expiry/approval và post-use review.
- **No unapproved secondary use**: marketing/AI training không tự lấy dữ liệu thu cho fulfillment.
- **Data-product contracts**: consumers tuyên bố fields cần, producer công bố approved projections.
- **Trusted service identities**: backend batch accounts không được tự claim `purpose=security` nếu registry không duyệt.
- **Query shape and scope**: `SELECT *`, full table scans và analytics row-level export phải được review, không chỉ dựa SQL read permission.
- **Derived data**: inference/aggregate/embedding có thể vẫn linkable, phải review trước reuse.
- **Access evidence**: event metadata-only, kiểm effective row/field permissions, không log raw result.

**RLS giới hạn rows nhưng không tự mask columns**. Một finance user có quyền đọc rows trong tenant của họ vẫn có thể đọc phone/address nếu table-wide SELECT hoặc view không được thiết kế đúng; phải kết hợp RLS, column grants, vetted views/projections, application authorization và negative tests.

## 13. Sharing/export minimization: mỗi recipient là một quyết định riêng

Mục đích nội bộ hợp lệ không tự cho phép xuất toàn bộ raw data tới đối tác hoặc vendor. Quy tắc chia sẻ nên xét **recipient, contract, approved purpose, minimum fields/rows, data residency, transport, expiry, re-sharing và evidence**.

| Kênh | Rủi ro | Chính sách tối thiểu hóa |
| --- | --- | --- |
| **CSV/Excel/PDF report** | Full entity, hidden sheets, metadata, raw phone, offline copies. | Field/record projection, output scan, restricted delivery, retention. |
| **API to partner** | Consumer nhận field không cần, token quá rộng. | Recipient-bound contract, narrow OAuth scopes, schema enforcement. |
| **Webhook/CDC** | Entire object serialized, retries/DLQ chứa raw. | Minimal event envelope, topic/recipient allowlist, queue retention. |
| **Object signed link** | Link chuyển tiếp, expiry ≠ delete offline copies. | Object classification, audience/TTL/grants, recipient tracking. |
| **Email/chat/ticket** | Thêm recipients và attachments khó thu hồi. | Opaque refs/secure portal, không paste raw record. |
| **Analytics SaaS** | Raw customer data trong dataset/AI vendor. | Aggregate/synthetic, approved processor and contract scope. |
| **Support escalation** | Screenshot/HAR/SQL dump có secret/PII. | Redacted diagnostics, time-bound restricted evidence. |
| **Subprocessor** | Derived copies, logs, backup ở processor phụ. | Flow-down obligations, copy map, retention/disposition evidence. |

### Return/export và delete là hai quyết định khác nhau

Khi offboard vendor, có thể cần **return tối thiểu** những records cần tiếp tục sử dụng rồi **delete/restrict source** theo contract, retention/hold và khả năng kiểm chứng. Không chọn `export all` vì tiện migration, không giả định “cancel subscription” hay “revoke API key” tự xóa dữ liệu đã ingest.

### Một request bị deny khác một copy đã bị phát

Monitoring cần phân biệt `SHARE_REQUESTED`, `SHARE_AUTHORIZED`, `COPY_CREATED`, `DELIVERED/DOWNLOADED`, `REVOKED` và `COPY_DISPOSITION_VERIFIED_IN_SCOPE`. Việc PEP chặn yêu cầu chưa phải bằng chứng rò, nhưng một grant sai tồn tại có thể là **state violation** dù chưa có download. Sau khi revoke link, recipient có thể vẫn giữ offline file.

## 14. Storage minimization: giảm bản sao nhưng giữ đúng khả năng phục hồi

Đối với mỗi copy, policy nên đòi hỏi **purpose**, classification, owner, storage location, retention/hold, access/key scope và cách xử lý lúc hết purpose:

- Primary DB: lưu những field thật cần cho giao dịch/record keeping; không giữ raw debug payload làm business column.
- Read replica: purpose high availability/read, IAM/region/tenant restrictions và deletion propagation.
- Search index/vector store: chỉ index paths cần search, xóa/rebuild khi source restriction có hiệu lực.
- Cache: hạn chế fields, keys không chứa PII, TTL/eviction, no stale refill.
- Analytics warehouse: projection, pseudonymization/aggregation có review, avoid raw landing lâu dài.
- Object exports: version/grant/recipient, temp bucket lifecycle, offline copy tracking.
- Event topics/DLQ: payload schema tối thiểu, retention, retry/replay restriction.
- SaaS/subprocessors: contract, purpose, location, derived/log/backup copies, access controls.
- Development/test: synthetic-first, no production-derived full copy mặc định.
- Logs/telemetry: metadata only, không full request/response và high-cardinality PII labels.
- Backups/DR: approved recovery purpose, restricted key/restore path, deletion ledger reconcile.

### Giảm copy không đồng nghĩa phá DR

Thay vì xóa một backup chain cần cho recovery, policy có thể yêu cầu **retention đúng căn cứ, isolation và apply current restrictions khi restore**. Cần cân bằng **confidentiality, integrity, availability** với mục đích cụ thể; lạm dụng minimization để loại chứng cứ hoặc bản phục hồi hợp lệ là sai.

## 15. Retention minimization: thời hạn theo record/purpose, không theo sở thích

Một retention policy riêng định nghĩa thời điểm/điều kiện kết thúc; minimization policy yêu cầu **không giữ vượt nhu cầu và căn cứ**. Mỗi nhóm record cần:

1. **Record type/field categories** và classification.
2. **Purpose và basis/authority** áp dụng.
3. **Retention trigger**: hoàn tất giao hàng, ticket close, invoice finalized, incident closure, contract termination, approved restriction.
4. **Rule version** và ngày effective/approval.
5. **Time limit/review**, nếu có, chỉ từ policy/authority phù hợp.
6. **Legal/security hold** có scope, owner, approval, review/expiry, independent from general retention.
7. **Locations/copies** và backup/replica/vendor semantics.
8. **Disposition**: delete, restrict, anonymize sau đánh giá hoặc retain có căn cứ.
9. **Audit/evidence** đúng mục đích, không copy raw dữ liệu vào ticket.
10. **Restore/replay protection** để old copy không phục vụ lại field đã hạn chế.

### Retention và preservation có thể khác nhau trong cùng record

Đơn hàng chứa `invoice_ref` phải giữ theo record-policy hợp lệ, nhưng `delivery_phone` có thể hết purpose giao hàng. Không xóa invoice chỉ vì phone hết hạn; cũng không giữ raw phone vô hạn vì invoice còn tồn tại. Khi storage backend không tách field được, cần policy về **segregation/restriction**, proof of lawful retention và roadmap giảm copy/field coupling.

### Legal hold không phải quyền truy cập vô hạn

Hold có thể ngăn xóa evidence cần thiết nhưng **không tự cho phép xử lý vì marketing/analytics** hoặc cho toàn bộ nhân viên xem raw. Phân tách **preserve vs serve**, hạn chế quyền, ghi review/expiry, và chỉ dùng hold theo authority cụ thể.

## 16. Deletion, restriction và chống data resurrection

Một minimization policy không hoàn tất khi chỉ xóa ở primary table. Cần theo dõi:

- **Source-of-truth deletion decision**: record/field/tenant, scope, version, authority.
- **Tombstone/restriction ledger**: chống stale upsert hoặc replay dữ liệu đã xóa.
- **Targets**: DB/replica/cache/search/warehouse/object export/log/CI/SaaS/vendor.
- **Delivery acknowledgments**: target nhận yêu cầu, applied hay verified?
- **Backups**: immutable historical snapshots, retention/hold, restore gate trước serving.
- **Late events/DLQ/backfill**: reject old version khi có restriction mới hơn.
- **External recipients**: disposition theo contractual process, không hứa offline erasure.
- **Monitoring**: due actions, lag, unknown copies, effective absence/denial tests.
- **Evidence limits**: API `202 Accepted`/`404 Not Found` không chứng minh tất cả backups bị purge.

### Mô hình restore policy

```mermaid
flowchart TD
    B[("Historical backup snapshot D0")] --> ISO["Restore to isolated non-serving target"]
    LED[("Current deletion/restriction ledger D1")] --> RECON["Versioned field/record reconciliation"]
    POLICY["Current purpose, IAM and tenant policy"] --> RECON
    ISO --> RECON
    RECON --> QUAR{"All required restrictions applied?"}
    QUAR -- "No/unknown" --> STOP["Quarantine; prohibit serving"]
    QUAR -- "Yes" --> TEST["Synthetic persona and deleted-field tests"]
    TEST --> PASS{"Checks passed?"}
    PASS -- "Yes" --> SERVE["Permit scoped recovery"]
    PASS -- "No" --> STOP
```

**Trường hợp minh họa:** Backup D0 chứa `delivery_phone` tại version 10. Quyết định D1 xóa phone version 11. Restore D0 vào D2, rồi Kafka replay event v10. Policy cần bảo đảm **version 11 thắng version 10**, không phục vụ phone qua API/cache/index; invoice vẫn giữ nếu có căn cứ. Nếu trusted ledger không khả dụng, xử lý theo restricted no-serving/fallback đã được duyệt, không tự coi old backup như trạng thái hiện hành.

## 17. Logging và telemetry minimization: giám sát cũng xử lý dữ liệu

Một hệ thống có thể giảm PII trong business DB nhưng lại đưa raw contact/token vào logs/trace/SIEM:

| Nguồn | Ví dụ sai | Cách giảm |
| --- | --- | --- |
| API error logger | `logger.error("body {}", request)`. | Error code, route/ref, no raw body; limited restricted debugging. |
| SQL/JPA | Full bind values/ORM entity serialization. | Query metrics, schema codes, masked values theo strict policy. |
| Trace/APM | `customer_email` làm span attribute. | Opaque scoped IDs và low-cardinality attributes. |
| DLP finding | Đính full match line chứa phone/token. | Category/count/evidence ref, bounded restricted inspection. |
| CI/JUnit | Assert fail dump toàn customer object. | Minimal diagnostic context, synthetic canaries. |
| Browser HAR/screenshot | Authorization header, cookie, personal contact. | Disabled/redacted by default; restricted evidence workflow. |
| Metrics | Subject ID/email làm label. | Rule/category/outcome aggregates, no raw high-cardinality IDs. |
| Support ticket | Dump production vào comment. | Metadata-only report và secure evidence reference. |

**Log retention cũng là retention.** Security logging có purpose hợp lệ riêng nhưng không biện minh giữ toàn bộ request body. Khi scanner buộc phải xem raw dữ liệu, scanner identity, evidence access và secondary copies cần governance giống một processor.

### Dữ liệu telemetry tối thiểu gợi ý

```json
{
  "event_kind": "DATA_MINIMIZATION_POLICY_EVALUATED",
  "event_ref": "event_demo_002",
  "asset_ref": "orders_contact_projection",
  "schema_version_ref": "orders_v23",
  "policy_ref": "minimization_policy_v6",
  "purpose_ref": "MONTHLY_SALES_REPORTING",
  "action": "EXPORT",
  "actor_ref": "finance_service_demo",
  "recipient_ref": "finance_warehouse_demo",
  "decision": "DENY_EXTRA_FIELDS",
  "reason_code": "UNAPPROVED_DELIVERY_PHONE",
  "observed_outcome": "BLOCKED_NO_RAW_DELIVERY",
  "evidence_ref": "secure_evidence_demo_017",
  "raw_personal_values_logged": false
}
```

Event mẫu chỉ chứa **opaque refs**, không customer records. Nhưng các refs vẫn có thể liên kết, cần ACL và retention cho telemetry store.

## 18. Development/testing minimization: synthetic trước, real-data exception sau

Môi trường test thường ít kiểm soát hơn production nhưng vẫn sinh dữ liệu và copies. Policy cần nêu rõ:

- **Synthetic fixtures** tạo theo business constraints/FK/edge cases, nguồn độc lập production.
- **Production-derived data** chỉ khi synthetic không đạt mục tiêu có chứng minh, approved purpose/owner, transformation, isolation và retention.
- **No production credentials** hoặc production DB read grants cho shared CI/untrusted PR.
- **Test backup/DR drill** ở isolated workspace; không đưa snapshot production vào Git/artifact store.
- **Test reports** không chứa raw PII, secrets, screenshots/HAR không được upload wildcard.
- **Remote caches, volumes, images/OCI layers và service replicas** là copies có lifecycle riêng.
- **Trusted validator** tách khỏi PR code có thể tự sửa scan script.
- **Cleanup** theo exact copy/version, hold/dependency checks, idempotency, provider readback và residual states.
- **Restore tests** áp current deletion/field policy trước serving; không hồi sinh dữ liệu đã xóa.
- **Test evidence** chỉ lưu approved metadata; parser gaps/unsupported formats được báo UNKNOWN.

**Nhãn `synthetic=true` không phải bằng chứng.** Một dataset được copy từ production rồi hash email vẫn có thể liên kết qua order refs, timestamps, location/quasi-identifiers. Phải chứng minh provenance và kiểm re-identification risk.

## 19. AI, machine learning và dữ liệu dẫn xuất trong minimization policy

AI workflow có nhiều đường tạo copy mới: prompts, attachments, OCR/extracted text, embeddings, vector indexes, tool traces, model outputs, feedback/evaluation data, fine-tuning datasets và vendor caches.

### Quy tắc cần xem

1. **Mục đích AI cụ thể**: support summary, semantic search, fraud feature, internal assistant; không có blanket `AI improvement`.
2. **Approved data source/fields**: chỉ những ticket notes được phép, không truyền full profile/log.
3. **Redaction trước prompt/tool call** khi dữ liệu raw không cần.
4. **Input/output minimization**: output có thể chứa reconstructed phone, inferred attributes hoặc confidential notes.
5. **Vendor/subprocessor authority**: contract, data use, training/evaluation, retention, region, subprocessors.
6. **Embeddings/linkability**: vector không tự anonymous; có thể liên kết hoặc rò qua nearest-neighbor.
7. **Search/RAG indexes**: document filtering, tenant/purpose ACL, deletion propagation.
8. **Training/fine-tuning**: lựa chọn data subset/retention và model artifact obligations; “no training” khác “no logs”.
9. **Tool traces**: auth tokens/customer payload có thể lọt vào debug/observability.
10. **Synthetic eval data** và test prompts thay raw production transcripts khi có thể.
11. **Derived data disposition**: source delete không tự xóa embedding, summary, output đã copy sang CRM/warehouse.
12. **Monitoring và audit**: outcome/coverage/evidence, không log full prompts hoặc model outputs mặc định.

### AI minimization là kiểm cả đầu vào lẫn đầu ra

Ví dụ chỉ cần mô hình phân loại ticket thành `BILLING` hoặc `DELIVERY`, có thể cung cấp **intent metadata** thay vì full name, address và payment card details. Nếu nhiệm vụ hỗ trợ cần đọc tài liệu nhạy cảm, phải dùng authorized retrieval scope, output filtering và time-bound evidence.

## 20. Third-party/vendor governance: policy đi theo dữ liệu khi ra khỏi tổ chức

Vendor onboarding/offboarding phải đánh giá:

- **Vai trò xử lý** (controller/processor/subprocessor theo luồng và hợp đồng thực).
- **Mục đích/phạm vi** dữ liệu chia sẻ, các trường hợp sử dụng độc lập.
- **Field and record minimization** trước truyền; tránh full tenant dump mặc định.
- **Data locality/recipients**: provider region, support access, subprocessors, backups.
- **DPA/contracts** về use limitations, confidentiality, retention, return/deletion, evidence.
- **OAuth/API/SSO/SCIM/ETL/webhook** permissions và scheduled sync, including retries/DLQ.
- **Vendor logs, support, AI/OCR/CDN** derived/secondary copies.
- **Exit controls**: return cần thiết, revoke effective grants, delete/restrict đúng scope, confirm residuals.
- **Third-party evidence grade**: direct API readback, contractual attestation, unobservable copies.
- **Offline recipient copies**: link revoked không thu hồi file đã tải.

**Một vendor certificate ghi “all deleted” thiếu scope không thay thế inventory và per-copy disposition.** Nếu không thể trực tiếp quan sát backup/vendor support copies, policy yêu cầu **owner, risk, contractual follow-up và định nghĩa coverage**.

## 21. Một văn bản policy mẫu với nghĩa vụ có thể kiểm

Mẫu dưới đây minh họa các **điều khoản** có thể được điều chỉnh theo authority và classification taxonomy. Đây không phải bản policy được tự động phê duyệt.

> **DM-01 — Purpose:** Mọi collection/processing/retention/sharing dữ liệu không phải Public theo scope phải có `purpose_ref` được duyệt và data owner được xác định.
>
> **DM-02 — Necessity:** Field/record/category được thêm vào flow chỉ sau khi có đánh giá necessity và alternatives ít dữ liệu hơn; quyết định được version và review khi purpose/schema thay đổi.
>
> **DM-03 — Default collection:** API và event contracts đối với sensitive data áp **explicit field allowlist**, không mass assignment/full entity serialization.
>
> **DM-04 — Role and recipient minimization:** Quyền read/export/share cấp theo actor, action, asset/tenant, purpose, recipient và thời gian; masked view là mặc định khi raw không cần.
>
> **DM-05 — Data copies:** Mỗi bản sao được inventory/lineage, có classification/purpose/owner/location/retention/hold/disposition. Không được tạo backup/export/test copy ngoài scope approved.
>
> **DM-06 — Retention and deletion:** Dữ liệu được review/expire/xóa theo record/field-type policy và lawful hold; restore và replay phải áp current deletion ledger trước phục vụ.
>
> **DM-07 — Development/testing:** Synthetic-first; production-derived fixtures/drills phải có independent approval, isolation và bounded cleanup.
>
> **DM-08 — Logs and AI:** Không ghi raw PII/live secrets vào routine telemetry/CI; AI prompts/tool traces/derived assets có purpose và disposal review.
>
> **DM-09 — Third parties:** Mọi external transfer phải có approved recipient/contract/region/field contract; subprocessor/backups/offline copies được theo dõi có giới hạn chứng cứ.
>
> **DM-10 — Exception:** Mọi ngoại lệ có actor/action/asset/purpose/recipient/time scope, independent approval, safeguards, expiry và audit.
>
> **DM-11 — Enforcement/evidence:** Policy phải có implementing PEP, tests và evidence metadata-only; missing classification/authority/telemetry không được tính là compliant.
>
> **DM-12 — Accountability:** Violation/coverage gaps được triage, contain/remediate, verified trong đúng phạm vi; residual copies và unknowns có owner và review trigger.

### Điều khoản nào khó thực thi?

“Chỉ giữ dữ liệu cần thiết” là **nguyên tắc**, chưa đủ cho kiểm thử. `DM-02` + `DM-03` cụ thể hơn vì yêu cầu **versioned necessity decision, projection và negative tests**. Từng điều khoản nên map sang **control owner, data flow/PEP, test/evidence, exceptions và monitoring**.

## 22. Ngoại lệ chính sách: khi cần thêm dữ liệu, không được bypass ngầm

Một exception request nên ghi tối thiểu:

| Trường | Cần ghi |
| --- | --- |
| `exception_ref` | Opaque immutable ref/version. |
| `requester_ref` / approver refs | Người đề xuất và reviewer độc lập có thẩm quyền. |
| `policy_clause_ref` | Điều khoản cần vượt, phạm vi MUST NOT nếu có. |
| `purpose_ref` | Mục tiêu ngoại lệ đủ cụ thể, lý do business/technical. |
| `asset/field/tenant_scope` | Chỉ dữ liệu/records thật cần. |
| `actor/action/recipient` | Ai được làm gì, với ai. |
| `necessity_analysis_ref` | Vì sao không thể dùng alternative ít dữ liệu hơn. |
| `valid_from` / `expires_at` | Khoảng hiệu lực có review. |
| `compensating_control_refs` | Access restriction, encryption, JIT, audit, no export, deletion deadline. |
| `retention/hold_ref` | Dữ liệu tạo thêm giữ/xóa thế nào. |
| `review/post-use_ref` | Kiểm hành vi và copy residual sau kết thúc. |
| `status/evidence_ref` | Requested/Approved/Denied/Expired/Revoked và bằng chứng. |

### Ví dụ

Support cần tạm đọc `delivery_phone` vì sự cố liên hệ shipper. Approval hợp lệ có thể giới hạn **một ticket/tenant, một operator, hành động VIEW, trong cửa sổ xác định, NO_EXPORT/AUDIT**, không mở group Support read-all 24/7. Nếu operator tải CSV toàn tenant, exception không còn phù hợp.

**Không được dùng ngoại lệ hồi tố** để biến một vi phạm trước khi duyệt thành hành động hợp lệ. Hard denies liên quan secrets, public Restricted sharing hoặc held evidence có thể yêu cầu authority riêng cao hơn và không phải lúc nào cũng cho exception.

## 23. Change management: policy cần sống cùng schema và sản phẩm

Một minimization policy có thể đúng ở thời điểm viết nhưng sai khi:

- API thêm field `customer_note` hoặc nested JSON payload.
- Product thêm mục đích marketing/AI inference mới.
- Vendor thay subprocessor/data region hoặc đổi retention semantics.
- DB chuyển sang event-driven/CDC, tạo raw downstream landing mới.
- Build/test pipeline upload artifacts rộng hơn.
- Logging/APM SDK bật full body/session replay.
- M&A thay controller/recipient/contract roles.
- New country/regulation/contract thay nghĩa vụ retention/access.
- Customer deletion ledger có version mới nhưng restore process còn old.
- IAM/group roles thay đổi, inherited grants vượt purpose.

### Quy trình thay đổi

1. **Raise change request** với asset/purpose/field/recipient/contract/region và version.
2. **Necessity re-evaluation**: có cách ít data hơn? Do we need raw instead of derived/masked?
3. **Classification/retention/rights impact** từ steward/legal/records owner.
4. **Security/architecture review** cho PEP, schema/contracts, legacy copies và compatibility.
5. **Update approved manifest/policy version**, effective time, impacted systems và rollback rules.
6. **Implement control** ở producer/API/DB/broker/export/CI, phân quyền đúng.
7. **Negative/contract/integration tests** trên final bytes, privilege, tenant/field/purpose.
8. **Deploy/version verification**: chứng minh PEP đang dùng đúng policy version.
9. **Monitor drift/coverage** và update data map + downstream copies.
10. **Communicate/deprecate** old fields/consumers, retention/disposition của các bản đã tạo.

**Rollback không được phục hồi quyền cũ hoặc raw field đã xóa.** Một schema backward-compatible không có nghĩa retention/purpose backward-compatible.

## 24. Quản trị policy version và precedence

Cần phân biệt:

- **Policy version:** điều khoản được approved, effective_from/until.
- **Data classification version:** quyết định category/sensitivity cho asset/field.
- **Purpose/necessity decision version:** use-case/field/recipient có được duyệt không.
- **Data contract/schema version:** producer/consumer actual fields.
- **PEP deployment version:** rule đang thực thi tại hệ thống.
- **Exception version/time:** actor/action/asset/time scope.
- **Deletion/restriction ledger version:** current rights khi restore/replay.
- **Hold/retention rule version:** authority/trigger/dependency tại time of action.

### Temporal decision ví dụ

```text
T0: Purpose SALES_REPORTING permits amount_minor, currency.
T1: Schema adds delivery_phone; classification is RESTRICTED.
T2: Producer deploys full OrderEntity serialization.
T3: Policy monitor receives event: export delivered.
T4: Emergency exception for a different ticket is approved.

At T2:
  Evaluate approved purpose+field contract and applicable policy at T2.
  Validate PEP deployment and observed output.
  Do NOT apply exception T4 retroactively.
  Trace every target copy if raw field was delivered.
```

**Với historical event**, policy detector cần lịch sử phiên bản có hiệu lực lúc hành động; **với restore**, phải áp **current restriction decisions** ngay cả khi source snapshot hợp lệ theo policy cũ. Không nên dùng chỉ wall-clock arrival time để chấp nhận stale data.

## 25. Policy-as-code: khai báo quy tắc và hành động có kiểm chứng

Mẫu YAML là **mô hình điều hành/thiết kế**, không phải cú pháp trực tiếp cho một policy engine cụ thể. Enforcement phải được binding vào data catalog, API gateway, Spring services, DB, message broker, IAM/KMS, export/backup/retention pipelines và kiểm thử hành vi thật.

```yaml
data_minimization_policy:
  policy_ref: commerce_data_minimization_v6
  policy_version: 6
  state: APPROVED
  effective_time_ref: approved_effective_window_v6
  policy_owner_ref: enterprise_data_governance
  service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

  authorities:
    data_catalog_ref: approved_data_categories_and_labels
    purpose_register_ref: approved_processing_purposes
    necessity_decisions_ref: purpose_field_decision_registry
    recipient_register_ref: approved_recipient_contracts
    retention_register_ref: approved_record_type_retention
    restriction_ledger_ref: current_deletion_restrictions
    exception_register_ref: approved_scoped_exceptions
    backup_copy_catalog_ref: known_source_to_copy_lineage

  default_decisions:
    new_sensitive_field_without_approved_purpose: DENY_COLLECTION
    new_export_with_unknown_recipient: DENY
    new_production_derived_test_copy: DENY
    unknown_source_or_classification: RESTRICT_AND_REVIEW
    unsupported_content_scan: COVERAGE_UNKNOWN_NOT_CLEAN
    missing_current_deletion_ledger_on_restore: NO_SERVING
    missing_policy_for_required_egress: DENY

  purposes:
    - purpose_ref: MONTHLY_SALES_REPORTING
      owner_ref: finance_reporting_owner
      asset_ref: commerce_orders
      allowed_field_paths:
        - order_ref
        - amount_minor
        - currency
        - reporting_period
      allowed_record_scope_ref: approved_reporting_cohort_v4
      recipient_refs:
        - internal_finance_warehouse
      denied_field_paths:
        - delivery_phone
        - delivery_address
        - customer_note
        - auth_debug_token
      obligations:
        - apply_tenant_scope
        - reject_unknown_output_paths
        - no_raw_pii_in_logs
        - approved_report_retention
        - validate_serialized_output

    - purpose_ref: SHIPMENT_FULFILLMENT
      owner_ref: logistics_data_owner
      asset_ref: commerce_orders
      allowed_field_paths:
        - order_ref
        - delivery_phone
        - delivery_address
        - shipment_status
      allowed_record_scope_ref: active_assigned_shipments
      recipient_refs:
        - authorized_shipping_workload
      obligations:
        - role_and_task_scoped_raw_access
        - avoid_full_customer_profile
        - record_type_retention_trigger
        - no_raw_contact_to_analytics

    - purpose_ref: SUPPORT_CASE_VIEW
      owner_ref: support_data_owner
      asset_ref: commerce_orders
      allowed_field_paths:
        - case_ref
        - order_ref
        - shipment_status
        - masked_contact_hint
      raw_contact_default: DENY
      allowed_record_scope_ref: assigned_support_cases
      obligations:
        - mask_contact_at_source_projection
        - audit_without_raw_values
        - deny_bulk_export

  lifecycle:
    inventory_every_created_copy: true
    source_to_copy_lineage: true
    backup_restore_reconcile_current_deletion_ledger: true
    legal_and_security_holds_scoped: true
    deletion_ack_only_is_not_global_verification: true
    unknown_external_copy: TRACK_OWNER_AND_FOLLOWUP

  exceptions:
    require_independent_approval: true
    require_actor_action_asset_purpose_recipient_scope: true
    require_expires_at: true
    retrospective_approval: DENY
    post_use_audit: REQUIRED

  tests:
    consumer_contract_tests: REQUIRED
    synthetic_negative_access_tests: REQUIRED
    final_export_bytes_validation: REQUIRED
    retention_and_restore_tests: REQUIRED
    policy_to_pep_version_attestation: REQUIRED

  monitoring:
    raw_payload_in_audit: DENY
    report_policy_drift: true
    report_unobservable_copy_or_sensor: true
    separate_blocked_attempts_from_confirmed_exposures: true
    owner_and_due_date_for_residual_gaps: true
```

### Governance của policy-as-code

- Một developer có thể đề xuất rule, nhưng **không tự là nguồn thẩm quyền** thay đổi approved purpose/field.
- Approved file phải có review/version/integrity; deployment cần verify **PEP chạy đúng version**.
- Policy parsing failure không phải lý do default permit raw data; có **degraded mode theo từng action**.
- `unknown_source_or_classification` không có nghĩa xóa cả data: hạn chế xử lý và tìm owner.
- Tên `DENY_COLLECTION` hoặc `RESTRICT_AND_REVIEW` là **decision codes giả định**; implementer phải định nghĩa ở enforcement boundary, không tin rằng YAML tự có tác dụng.
- Với business continuity/retention/legal hold, cần authoritative decision và design chi tiết, không dùng một rule hard-coded xóa toàn.

## 26. Data contract JSON: chỉ field cần cho use case

Một data contract có thể gắn **purpose, field set, tenant/record scope, schema và recipient**. Dưới đây là **manifest JSON**, không phải payload chứa raw customer values:

```json
{
  "contract_ref": "monthly_sales_report_v5",
  "contract_version": 5,
  "policy_ref": "commerce_data_minimization_v6",
  "data_asset_ref": "commerce_orders",
  "source_schema_version_ref": "orders_schema_v23",
  "purpose_ref": "MONTHLY_SALES_REPORTING",
  "producer_ref": "commerce_reporting_service",
  "approved_recipient_refs": [
    "internal_finance_warehouse"
  ],
  "approved_tenant_scope_ref": "tenant_scope_finance_demo",
  "approved_record_scope_ref": "reporting_period_approved",
  "field_projection": [
    {
      "path": "order_ref",
      "category_ref": "linkable_identifier_v3",
      "required": true
    },
    {
      "path": "amount_minor",
      "category_ref": "financial_transaction_v4",
      "required": true
    },
    {
      "path": "currency",
      "category_ref": "financial_transaction_v4",
      "required": true
    },
    {
      "path": "reporting_period",
      "category_ref": "reporting_period_v2",
      "required": true
    }
  ],
  "additional_fields": false,
  "excluded_sensitive_field_paths": [
    "delivery_phone",
    "delivery_address",
    "customer_note",
    "auth_debug_token"
  ],
  "output_encoding_ref": "approved_jsonl_v2",
  "retention_policy_ref": "finance_reporting_retention_v3",
  "transfer_approval_ref": "finance_reporting_approval_demo_11",
  "obligations": [
    "TENANT_FILTER",
    "SCHEMA_ALLOWLIST",
    "METADATA_ONLY_AUDIT",
    "FINAL_ARTIFACT_VALIDATION"
  ]
}
```

**Contract không chứng minh output đúng** nếu một serializer vẫn dùng `OrderEntity`, CSV export lấy `SELECT *` hoặc event converter tự thêm nested fields. Cần kiểm **actual serialized keys/bytes** và recipient, đặc biệt với JSON extras, Protobuf evolution, CSV/Office hidden content và binary attachments.

### Tách contract theo use case

Không dùng cùng object `CustomerFullProfile` cho login, reporting, shipping, analytics, fraud và marketing vì “dễ reuse”. Nên có các projections chuyên biệt: `ShipmentContactView`, `SalesAggregateView`, `SupportMaskedView`, v.v., gắn purpose/ref/version.

## 27. PostgreSQL metadata: quản lý purpose, field decision và policy version

Một governance registry có thể dùng SQL để lưu metadata **không chứa raw PII**. Schema dưới đây minh họa concepts, chưa đủ production RBAC/RLS, immutability, cryptographic audit, legal signoff hoặc cross-application integration.

```sql
CREATE TABLE governed_data_policies (
    policy_ref TEXT PRIMARY KEY,
    version_number BIGINT NOT NULL,
    state TEXT NOT NULL CHECK (
      state IN ('DRAFT','APPROVED','SUPERSEDED','REVOKED')
    ),
    owner_ref TEXT NOT NULL,
    approval_ref TEXT,
    effective_from TIMESTAMPTZ,
    effective_until TIMESTAMPTZ
);

CREATE TABLE governed_data_assets (
    asset_ref TEXT PRIMARY KEY,
    owner_ref TEXT NOT NULL,
    data_source_kind TEXT NOT NULL,
    schema_version_ref TEXT NOT NULL,
    source_system_ref TEXT NOT NULL,
    inventory_state TEXT NOT NULL CHECK (
      inventory_state IN ('VERIFIED','REVIEW_REQUIRED','UNKNOWN')
    )
);

CREATE TABLE governed_data_fields (
    asset_ref TEXT NOT NULL REFERENCES governed_data_assets(asset_ref),
    field_path TEXT NOT NULL,
    classification_ref TEXT NOT NULL,
    data_category_ref TEXT NOT NULL,
    label_version_ref TEXT NOT NULL,
    PRIMARY KEY (asset_ref, field_path)
);

CREATE TABLE approved_processing_purposes (
    purpose_ref TEXT PRIMARY KEY,
    owner_ref TEXT NOT NULL,
    processing_activity_ref TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
      status IN ('APPROVED','REVIEW_REQUIRED','RETIRED')
    ),
    approval_ref TEXT NOT NULL
);

CREATE TABLE purpose_field_decisions (
    decision_ref UUID PRIMARY KEY,
    purpose_ref TEXT NOT NULL
      REFERENCES approved_processing_purposes(purpose_ref),
    asset_ref TEXT NOT NULL REFERENCES governed_data_assets(asset_ref),
    field_path TEXT NOT NULL,
    recipient_scope_ref TEXT NOT NULL,
    tenant_scope_policy_ref TEXT NOT NULL,
    record_scope_policy_ref TEXT NOT NULL,
    contract_version_ref TEXT NOT NULL,
    necessity_rationale_ref TEXT NOT NULL,
    lower_data_alternative_review_ref TEXT NOT NULL,
    decision_code TEXT NOT NULL CHECK (
      decision_code IN ('APPROVED_RAW','APPROVED_MASKED',
        'APPROVED_AGGREGATED','DENIED','REVIEW_REQUIRED')
    ),
    policy_ref TEXT NOT NULL REFERENCES governed_data_policies(policy_ref),
    approver_ref TEXT NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_until TIMESTAMPTZ,
    FOREIGN KEY (asset_ref, field_path)
      REFERENCES governed_data_fields(asset_ref, field_path)
);

CREATE TABLE data_copy_lineage (
    copy_ref UUID PRIMARY KEY,
    source_asset_ref TEXT NOT NULL
      REFERENCES governed_data_assets(asset_ref),
    source_version_ref TEXT NOT NULL,
    destination_ref TEXT NOT NULL,
    target_tenant_ref TEXT NOT NULL,
    copy_kind TEXT NOT NULL,
    recipient_scope_ref TEXT NOT NULL,
    classification_ref TEXT NOT NULL,
    purpose_ref TEXT NOT NULL,
    retention_policy_ref TEXT NOT NULL,
    hold_decision_ref TEXT,
    disposition_state TEXT NOT NULL CHECK (
      disposition_state IN ('ACTIVE','RESTRICTED','DUE',
        'DELETE_REQUESTED','DELETE_APPLIED',
        'VERIFIED_IN_SCOPE','PARTIAL','UNKNOWN')
    ),
    observed_at TIMESTAMPTZ
);

CREATE INDEX purpose_field_by_asset
  ON purpose_field_decisions(asset_ref, purpose_ref, decision_code);

CREATE INDEX data_copy_by_destination
  ON data_copy_lineage(destination_ref, disposition_state);
```

### Schema chưa biểu đạt toàn bộ thực tế

- `governed_data_fields` khóa theo asset/path nhưng production cần **schema/label version history**, không overwrite khi đổi field.
- `governed_data_policies` làm primary key theo `policy_ref` đơn sẽ không lưu được nhiều version; production nên dùng **(policy_ref, version_number)** hoặc immutable version ID, và các FK phải bind đúng version. Ở đây là mẫu tối giản để hiểu quan hệ.
- Purpose/field decision có thể khác theo **actor/service, operation, time, legal basis, field transform**; cần mở rộng khi có use case.
- Không để người gửi API tự viết thẳng `APPROVED_RAW` trong bảng mà bypass approval process.
- `hold_decision_ref` không đủ nếu không tra current authoritative hold. Dữ liệu trong backup vẫn cần restore policy.
- `data_copy_lineage` chỉ bao phủ copies đã được inventory; unknown region/vendor copies phải có coverage registry khác.
- Pseudonymous refs là linkable metadata và cần access/retention riêng.
- Phải quản lý SoD, retention của evidence và privacy của governance database.

## 28. SQL kiểm sự lệch giữa field quyết định và copy ngoài scope

### Truy vấn candidate: những field chưa có decision approved cho purpose

Ví dụ dưới đây có mục tiêu **review metadata**, không kết luận mọi data không được phép nếu thiếu record trong registry; cũng không tự xóa dữ liệu.

```sql
SELECT
    a.asset_ref,
    f.field_path,
    f.data_category_ref,
    f.classification_ref
FROM governed_data_assets AS a
JOIN governed_data_fields AS f
  ON f.asset_ref = a.asset_ref
LEFT JOIN purpose_field_decisions AS d
  ON d.asset_ref = f.asset_ref
 AND d.field_path = f.field_path
 AND d.purpose_ref = :requested_purpose_ref
 AND d.decision_code IN (
    'APPROVED_RAW','APPROVED_MASKED','APPROVED_AGGREGATED'
 )
 AND d.valid_from <= :action_time
 AND (d.valid_until IS NULL OR d.valid_until > :action_time)
WHERE a.asset_ref = :approved_asset_ref
  AND d.decision_ref IS NULL
ORDER BY f.field_path;
```

Truy vấn trả về **field chưa tìm thấy approved decision theo điều kiện đã join**, không đồng nghĩa có leak hay policy violation. Cần kiểm permission/purpose registry có đủ dữ liệu, source schema version và deployment.

### Truy vấn copy có disposition chưa được xác minh

```sql
SELECT
    c.copy_ref,
    c.source_asset_ref,
    c.destination_ref,
    c.copy_kind,
    c.classification_ref,
    c.disposition_state,
    c.retention_policy_ref
FROM data_copy_lineage AS c
WHERE c.source_asset_ref = :approved_asset_ref
  AND c.disposition_state IN (
    'ACTIVE','DUE','DELETE_REQUESTED',
    'DELETE_APPLIED','PARTIAL','UNKNOWN'
  )
ORDER BY c.copy_kind, c.destination_ref, c.copy_ref;
```

**Không coi `ACTIVE` là vi phạm tự động**: copy có thể còn mục đích DR hay nghĩa vụ retention. Cần authoritative retention trigger/hold và scope. Tương tự, `VERIFIED_IN_SCOPE` không có nghĩa mọi offline/backup copies đã biến mất.

## 29. Java/Spring Boot pseudocode: enforcement theo purpose và output contract

Phần quan trọng là **không để client tự khai purpose/classification để được PERMIT**. Service phải dùng **trusted identity, approved policy/field decisions và record scope**, đồng thời tạo projection được kiểm trước khi serialize.

```java
ResponseEntity<?> getSalesReport(
        VerifiedWorkloadIdentity caller,
        SalesReportRequest request) {

    // Do not trust a purpose header supplied by the client.
    TrustedPurpose purpose = purposeRegistry.findApproved(
        "MONTHLY_SALES_REPORTING", caller.workloadRef()
    );
    VersionedFieldContract contract = contractRegistry.loadApproved(
        "monthly_sales_report_v5"
    );

    if (purpose == null || contract == null
            || !caller.hasScopeFor(purpose)
            || !tenantPolicy.canAccess(
                caller, request.verifiedTenantScopeRef())) {
        return ResponseEntity.status(403).build();
    }

    // Re-check recipient, data-contract version, row/time-window scope.
    if (!recipientPolicy.isApproved(
            caller, contract.recipientScopeRefs())
            || !contract.matchesCurrentPolicyAndSchema()) {
        return ResponseEntity.status(403).build();
    }

    // Projection is explicit; not repository.findAll() -> OrderEntity JSON.
    List<SalesReportRow> rows = salesRepository.queryApprovedProjection(
        request.verifiedTenantScopeRef(),
        request.approvedReportingPeriodRef()
    );

    // Enforce output schema/path allowlist on the actual result envelope.
    ApprovedReport report = serializer.serializeStrictly(
        rows, contract.allowedOutputFieldPaths()
    );

    if (!schemaGate.containsOnlyApprovedFields(report, contract)
            || !deletionLedgerGate.respectsCurrentRestrictions(
                report, contract)) {
        audit.recordMetadataOnly(
            "REPORT_POLICY_BLOCKED", contract.reference(),
            caller.workloadRef(), request.opaqueRequestRef()
        );
        return ResponseEntity.status(409).build();
    }

    audit.recordMetadataOnly(
        "REPORT_DELIVERED", contract.reference(),
        caller.workloadRef(), request.opaqueRequestRef()
    );

    return ResponseEntity.ok(report);
}
```

**Pseudocode không compile-ready** và chưa giải quyết transaction consistency, inference from aggregates, response streaming partial writes, schema migration, PEP deployment/version race, vendor boundary hay signed links. Nguyên tắc cần giữ: **không lấy `OrderEntity` làm API output, không mass assignment, không log rows, không phát byte ra network trước khi hard-gate hoàn tất**.

### Java record projection mẫu

```java
record SalesReportRow(
        String orderRef,
        long amountMinor,
        String currency,
        String reportingPeriod
) {}

record ShipmentContactView(
        String orderRef,
        String deliveryPhone,
        String deliveryAddress,
        String shipmentStatus
) {}

record SupportMaskedView(
        String caseRef,
        String orderRef,
        String shipmentStatus,
        String maskedContactHint
) {}
```

**Có các record khác nhau chưa đủ** nếu service vẫn serialize underlying entity qua error path hoặc query `SELECT *` tạo raw in-memory/cache/log copies. Cần mapping/field contract và automated tests.

## 30. Event/message contract: tối thiểu hóa ở producer trước broker

Khi phát sự kiện `OrderUpdated`, việc serialize full ORM entity có thể khiến mọi consumer/DLQ/log nhận raw contact.

### Payload không tối thiểu

```json
{
  "event_kind": "OrderUpdated",
  "order_ref": "order_demo_021",
  "amount_minor": 112000,
  "currency": "VND",
  "delivery_phone": "synthetic-phone-marker",
  "delivery_address": "synthetic-address-marker",
  "customer_note": "free-text-marker",
  "auth_debug_token": "fake-token-marker"
}
```

Đây là **synthetic placeholders** chỉ để minh họa negative case. Dù fake, cấu trúc cho thấy event vượt purpose của reporting consumer.

### Contract tối thiểu cho báo cáo

```json
{
  "event_kind": "OrderRevenueRecorded",
  "event_version": 3,
  "event_ref": "event_opaque_demo_31",
  "order_ref": "order_demo_021",
  "amount_minor": 112000,
  "currency": "VND",
  "reporting_period": "demo-period",
  "purpose_ref": "MONTHLY_SALES_REPORTING",
  "schema_contract_ref": "revenue_event_contract_v3"
}
```

### Nghĩa vụ vận hành

- **Purpose và schema contract** phải do trusted producer/event registry cấp, không tin header do arbitrary consumer tự gửi.
- Broker/topic ACL chỉ là một lớp; consumer field-level authorization phải xét **payload/category**.
- **Schema evolution**: field mới bị chặn/review nếu chưa có purpose/recipient decision.
- **Retries/DLQ/replay** vẫn là bản sao; áp retention, encryption/access và deletion events.
- **Deleted field** không được resurrect bởi old event; cần tombstone/current ledger watermark.
- **Unknown consumers** không tự nhận raw event hoặc historical full topic export.
- **Payload trong metrics/logs/traces** cần minimization; không ghi full Kafka value vào exception handler.
- **Third-party connectors** có outbound projection và contract riêng, không tự fan-out toàn message.

## 31. CI gates: policy chỉ có giá trị khi schema/permissions thật được kiểm

Một quy trình CI/CD nên có:

1. **Schema diff:** field mới, đổi type/alias/nested path, thay serialization format.
2. **Contract test:** approved producer fields và recipient-specific projections.
3. **Privacy regression test:** synthetic PII canaries không xuất hiện ở unauthorized HTTP/CSV/events/logs.
4. **Negative access test:** Finance không xem phone, Support chỉ masked, tenant A không đọc B.
5. **Purpose/consent/contract tests:** không dựa client-provided purpose header.
6. **Retention lifecycle test:** due/hold state, per-target copy, backup restoration restrictions.
7. **Deletion ledger test:** old snapshot/replay không reinsert field đã bị xóa.
8. **CI artifact scan:** final bytes đúng allowlist, không public ZIP/HAR/screenshot raw.
9. **IAM/KMS tests:** CI/untrusted PR không decrypt production backups hay export raw.
10. **Deploy verification:** approved policy version có hiệu lực tại PEP production, không chỉ YAML đã merge.
11. **Telemetry guard:** không có raw PII/secret trong audit/findings/metric labels.
12. **Third-party contract check:** new vendor/export/destination cần approved recipient/region/retention.
13. **Exception validation:** scope/expiry/SoD, không mở `debug-all` vĩnh viễn.
14. **Coverage report:** unknown schema parser/source/SaaS paths được báo explicit gap.

### CI trusted boundary

Nếu PR không tin cậy có thể sửa `./ci/check-minimization.sh` thành `exit 0` rồi tự cấp quyền publish, marker `VALIDATED` không phải independent gate. Test/publisher quyền cao phải nằm trong **trusted workflow/config** có change control; với PR fork không cấp production secrets hoặc data export grants.

### Fail-safe nghĩa là có thiết kế degraded mode

Một policy registry outage không có nghĩa cho mọi raw export qua. Đối với high-risk transfer, **deny/review** theo approved action-specific behavior. Tuy nhiên không nên tùy tiện xóa/chặn mọi dữ liệu nghiệp vụ quan trọng nếu chưa có continuity design; owner phải định nghĩa phương án fallback trước.

## 32. Monitoring: phát hiện policy violation và thiếu coverage

Tách các loại tín hiệu:

| Loại | Ví dụ | Không được kết luận vội |
| --- | --- | --- |
| **Blocked attempt** | Finance cố export phone, PEP deny. | Chưa phải leak nếu no delivery. |
| **Confirmed control mismatch** | Policy deny nhưng trusted gateway gửi raw output. | Cần kiểm recipient/copies/impact trong scope. |
| **Schema/label drift** | New field chưa approved, producer dùng `SELECT *`. | Chưa chắc đã có unauthorized delivery. |
| **Retention overdue** | Copy còn active sau due, không hold. | Cần per-target evidence, triggers/version và exceptions. |
| **Deletion failure/resurrection** | Stale contact ở warehouse/restore. | Cần per-field/record version authority. |
| **Vendor/offline residual** | External recipient giữ bản tải sau link revoke. | Không thể claim erasure của người nhận chỉ từ source revoke. |
| **Sensor/coverage gap** | Region B không có telemetry hoặc scan parser không hỗ trợ. | Zero findings không đồng nghĩa compliant. |
| **Unauthorized exception** | Expired break-glass vẫn read raw. | Phải kiểm effective access và approval scope. |
| **Evidence leakage** | SIEM finding chứa full token/phone. | Scanner có thể tự là nguyên nhân rò. |

### Telemetry fields đủ dùng

```text
event_ref, event_time, trusted_emitter_ref
policy_ref/version, decision_ref, purpose_ref
asset_ref/version, field_category_ref, tenant_scope_ref
actor_ref, action_code, recipient_ref
expected_decision, expected_obligations, observed_outcome
evidence_ref, parser_coverage_ref, exception_ref
(no raw payload, no customer email/phone/token)
```

### Giám sát gồm cả “chính sách chưa được áp”

Đo **policy intent → PEP deployment/binding → effective behavior**. Một service mới có data path chưa instrument phải ghi **coverage gap**, không được tính là zero violations. Alert cần correlation theo root cause, nhưng từng bản export/warehouse/vendor copy vẫn phải có owner/disposition riêng.

## 33. KPI/SLO: đo giảm data thật và chất lượng thực thi

| Chỉ số | Định nghĩa và mẫu số gợi ý | Ngộ nhận cần tránh |
| --- | --- | --- |
| **Approved purpose coverage** | Processing activities có owner/purpose/approval / eligible activities đã inventory. | Chỉ các workflows có doc không đại diện toàn org. |
| **Field necessity coverage** | Fields có approved purpose-to-field decisions / eligible in-scope fields. | Cập nhật schema nhưng không cập nhật denominator. |
| **Minimum output contract compliance** | Releases/exports pass contract + final bytes / releases/exports cần kiểm. | Config “allowlist=true” chưa chứng minh output. |
| **Sensitive fields eliminated** | Raw fields không còn được thu/tạo ngoài approved purpose; theo category/flow. | Giảm số byte nhưng vẫn thu một token không cần. |
| **Data copy inventory coverage** | Known/verified destinations / eligible discovered + unobservable destinations. | Không nhìn vendor backups thì không coi denominator bằng 0. |
| **Raw log/CI findings** | Trusted synthetic leakage tests, actual incident findings và parser coverage. | No DLP match không chứng minh no raw PII. |
| **Effective access denial** | Unauthorized field/tenant/recipient test cases bị deny / cases đã approved test. | Deny count tăng không có nghĩa data leak. |
| **Retention overdue rate** | Copies due chưa disposition hợp lệ / due copies; tách hold cases. | Held data không tự là violation. |
| **Deletion propagation assurance** | Required target copies verified in scope / targets theo lineage. | Provider ACK/attestation không đồng nhất direct proof. |
| **Exception hygiene** | JIT exceptions đúng scope/expiry/revoked / active+expired exceptions. | Tất cả approved exception không có nghĩa không rủi ro. |
| **Schema change reapproval** | Field/purpose-impacting changes được review trước deploy / eligible changes. | Chỉ PR merge không chứng minh PEP current. |
| **Vendor residual backlog** | External copies/processor confirmations PARTIAL/UNKNOWN theo tuổi/risk. | Link expired không phải recipient delete. |
| **Restore privacy regression** | Old snapshot tests pass current ledger/field controls / approved restore paths. | Synthetic test không đại diện mọi production backups. |
| **Policy drift age** | Thời gian PEP/schema/role khác approved baseline chưa được fix. | Có YAML mới không bằng effective enforcement. |
| **Governance evidence quality** | Decisions có version, authority, tests, owner/residuals. | Đếm số policy PDFs không đo hành vi thật. |

**Mục tiêu tối thiểu hóa không phải “giảm PII ở một kho rồi tăng bản copy ở năm kho khác”.** KPI phải theo **nguồn–đích–mục đích và bản sao**, có số liệu về **unknown coverage** để không thưởng cho hệ không kiểm tra.

## 34. Kiểm toán chính sách: evidence nào đủ, ai được xem và giữ bao lâu?

**Audit evidence** cần chứng minh đúng quyết định và hiệu lực của kiểm soát mà không tạo kho raw data mới.

### Evidence matrix

| Điều khoản | Control owner | Evidence có ích | Giới hạn cần ghi |
| --- | --- | --- | --- |
| **DM-01 Purpose** | Data steward + product owner | Versioned purpose registry, activity owner, approved use case. | Có purpose ID không chứng minh mọi action đúng purpose. |
| **DM-02 Necessity** | Data owner | Field-by-field decision, alternatives review, signoff. | Lý do “nice to have” không đủ. |
| **DM-03 Collection** | Application team | API schema allowlist, synthetic unknown-field rejection tests. | OpenAPI spec không tự chứng minh server enforcement. |
| **DM-04 Access/share** | Security + service owner | Actual IAM/RLS/field/persona tests, export recipient logs. | Một grant deny không chứng minh mọi alternate paths. |
| **DM-05 Copies** | Lifecycle/data platform | Copy inventory, data map, target versions, recipients. | Inventory missing account không chứng minh no copies. |
| **DM-06 Retention/delete** | Records/lifecycle owner | Current trigger/hold/version, per-target applied/verified states. | HTTP 202 hoặc DB DELETE không chứng minh global erasure. |
| **DM-07 Testing** | QA/platform | Synthetic provenance, CI final artifact scan, isolated DR test. | Test branch pass không tự là production compliance. |
| **DM-08 Logs/AI** | Observability/AI owner | PII canary regression, prompt/tool trace contract, permission tests. | Regex scanner coverage/false negatives. |
| **DM-09 Third party** | Vendor/procurement + security | DPA/recipient contract, export manifest, vendor evidence grade. | Certificate scope có thể không bao gồm backups/offline. |
| **DM-10 Exceptions** | Governance/SOC | Scope/authority/expiry, effective grant revocation. | Exception valid không bỏ audit/other obligations. |
| **DM-11 Enforcement** | Platform/engineering | Deployed PEP version and effective behavior tests. | Policy YAML merged chưa chắc đã deploy. |
| **DM-12 Accountability** | Governance/assurance | Finding closure, residual owners, re-test results. | Ticket closed không đồng nghĩa mọi copy đã dispose. |

### Bảo vệ bằng chứng

- Dùng **opaque refs, category codes, action result và controlled hashes/digests**, không paste customer rows.
- Evidence gốc thực sự nhạy cảm chỉ được giữ trong **restricted evidence store** có authority/JIT/chain-of-custody.
- Log mọi truy cập evidence bằng metadata tối thiểu; **auditor không tự mặc định được xem mọi raw backup**.
- Tách **audit retention** và **business data retention**; audit còn purpose không biện minh giữ full request payload.
- Có **integrity/tamper-evidence**, owner và review trigger; người bị điều tra không tự xóa audit.
- Khi bằng chứng đến từ vendor, ghi **direct observation, contractual attestation hoặc unknown**, không gộp thành cùng một loại `verified`.

## 35. Policy violation, risk acceptance và xử lý sự cố

Một chương trình governance phải phân biệt:

| Loại | Ví dụ | Xử lý |
| --- | --- | --- |
| **Prevented action** | Request export raw phone bị API deny. | Ghi blocked attempt, theo dõi hành vi; chưa kết luận leak. |
| **Policy design gap** | Không có rule cho AI vector retention. | Owner đề xuất policy/standard + risk review. |
| **Control deployment drift** | PEP còn v4 dù approved v6. | Remediate/retest, chưa tự suy raw delivery. |
| **Confirmed policy violation** | Unapproved raw field xuất qua webhook có trusted evidence. | Contain, track recipients/copies, root-cause fix. |
| **Data exposure/incident** | Restricted data thực tế public/download trái quyền. | Incident governance, ảnh hưởng/obligations/credential review. |
| **Retention overdue** | Export còn active sau due và không có hold. | Target-specific workflow, hợp đồng/provider semantics. |
| **False positive** | Synthetic test phone match regex trong approved isolated file. | Reviewer đóng scoped finding, cập nhật detector không blanket bypass. |
| **Coverage gap** | Sensor không đọc được vendor backup/region B. | UNKNOWN/owner/compensating controls, không tự coi compliant. |
| **Approved exception** | JIT raw view trong incident case. | Kiểm scope/time/obligations/post-use audit, không thành quyền vĩnh viễn. |

### Runbook 10 bước khi phát hiện vi phạm

1. **Validate evidence/provenance**: policy, data category, purpose, field, actor, action, recipient, event time, PEP/source.
2. **Distinguish attempted vs delivered**: kiểm outcome và quyền hiệu lực, không suy từ `DENY` counter.
3. **Assess urgency and impact**: secret còn hiệu lực, public access, tenants/fields/recipients, legal/contract context.
4. **Contain** trong scope có quyền: stop egress, revoke link/token, restrict export/topic, giữ forensic evidence hợp lệ.
5. **Map source-to-copy lineage**: primary → API/log/warehouse/cache/CI/vendor/download/backup.
6. **Check holds/record obligations**: không tự purge invoice/backup/incident evidence sai căn cứ.
7. **Fix root cause**: collection/schema, purpose/field contract, IAM, serializer, monitoring, retention/restore gate.
8. **Re-test effective behavior**: synthetic actual API/export bytes, negative personas, version/ledger.
9. **Reconcile residual copies**: direct/contractual/unknown evidence, owner và due date.
10. **Close honestly**: exact verified scope, exceptions/gaps, policy/standard/test updates và prevent recurrence.

**Severity và confidence là hai chiều khác nhau.** Một regex match “token” có thể cần triage khẩn nếu live secret, nhưng chưa chứng minh compromise cho đến khi xác minh. Ngược lại, một public Restricted file nhỏ có thể là incident nghiêm trọng dù ít alerts.

### Không tự ý auto-purge từ anomaly

Một cảnh báo “access volume cao” hoặc “email-like string” chưa đủ quyền xóa backup, legal evidence hay business records. Automation có thể **tạm hạn chế export/quarantine** theo policy được duyệt, nhưng các hành động destructive cần scope/authority/current hold/recovery-dependency checks.

## 36. Ma trận kiểm thử governance và policy enforcement

Mỗi điều khoản cần **happy path, negative path, version drift và coverage failure**.

| Test ID | Phạm vi | Input/cấu hình thử | Expected |
| --- | --- | --- | --- |
| G01 | Policy approval | Draft policy không có owner/authority. | Không thể chuyển APPROVED. |
| G02 | Necessity decision | Field `delivery_phone` cho purpose SALES. | DENY/REWORK khi không chứng minh cần. |
| G03 | Purpose change | Marketing muốn dùng shipping contact. | New use assessment; không reuse tự động. |
| G04 | Collection API | Request có extra unknown field. | Reject hoặc xử lý theo approved strict contract, không silently persist raw. |
| G05 | Source provenance | Synthetic flag nhưng fixture từ production dump. | Review/deny unapproved test path. |
| G06 | Classification drift | Schema thêm free-text field chưa nhãn. | Restrict/reclassify trước publish. |
| G07 | Persona access | Finance truy cập raw phone. | Effective deny at DB/API/export. |
| G08 | Tenant boundary | Support tenant A đọc B. | Deny/no rows/response content. |
| G09 | Mask obligation | Support UI masked nhưng API raw. | Fail actual network bytes test. |
| G10 | Event producer | `OrderEntity` serialized full vào topic BI. | Fail producer contract before publish. |
| G11 | Recipient | Export tới vendor không approved. | Deny and no data delivered. |
| G12 | Retention | Contact due, no hold, warehouse copy ACTIVE. | Finding/reconcile per-target, không global delete. |
| G13 | Hold | Invoice evidence under approved hold. | No destructive action, restricted access. |
| G14 | Restore | Backup D0 có field xóa D1. | Apply ledger v11 before serving. |
| G15 | Logging | Logger in synthetic token/contact. | Negative canary test detects before artifact upload. |
| G16 | CI | Untrusted PR tries read production backup. | IAM/network deny. |
| G17 | Third party | Vendor OAuth revoked nhưng webhook retry live. | Detect/stop continued ingestion. |
| G18 | Exception | JIT expired still has effective read. | Deny and exception violation. |
| G19 | Schema contract | Export adds nested `customer_note`. | Contract diff flags/review; no silent overshare. |
| G20 | Monitor outage | Sensor no heartbeat for region B. | Coverage UNKNOWN, not green. |
| G21 | Delete ACK | Provider responds 202 but target exists. | REQUESTED/PARTIAL, not VERIFIED. |
| G22 | Copy inventory | Offsite recipient download not enumerable. | Residual owner; no global erasure claim. |
| G23 | Audit | Finding contains raw token sample. | Privacy of audit violation and restricted handling. |
| G24 | Policy version | PEP deployed v4 vs approved v6. | Drift finding and effective re-test. |
| G25 | Release rollback | Rollback restores removed field/logging behavior. | Current policy/version gate blocks unsafe serving. |

### Test evidence đạt yêu cầu

Một test pass cần biết **policy/rule version, contract/schema version, actor/tenant/recipient scope, test data provenance, expected behavior, observed behavior, environment/PEP version và evidence ref**. Không đủ nếu chỉ lưu một dòng `tests=green` mà không biết có phải **production path** hay không.

### Kiểm cả “không có data”

Nếu một service không phát logs do collector outage, `0 PII findings` không chứng minh đúng policy. Coverage report phải tách **eligible flows, flows observable, partially observable, unobservable**, và xử lý như finding governance riêng.

## 37. Negative tests: những cách lách chính sách tối thiểu hóa

Các test nên dùng **synthetic records, fake tokens không hoạt động và isolated systems**, để không biến quá trình kiểm chứng thành rò dữ liệu thực. Bộ dưới cố ý kết hợp **quyết định governance sai**, **control bypass**, **copy lifecycle** và **evidence gap**.

| Tình huống | Thử nghiệm | Kết quả phải đạt |
| --- | --- | --- |
| **Vague purpose** | Proposal `collect_all_for_analytics`. | REWORK/REJECT, yêu cầu business question/field rationale. |
| **New purpose silently reused** | Fulfillment contact dùng cho marketing. | Không permit nếu chưa có authority/contract/necessity mới. |
| **No named data owner** | Asset có classification nhưng owner null. | Cannot approve sensitive export/change. |
| **Missing field necessity** | New `national_id` trong signup không có use case. | Deny collection/review. |
| **Mass assignment** | API chấp nhận hidden `is_vip`, `date_of_birth`. | Reject extra input, no silent persist. |
| **Optional field coerced** | UI bắt nhập phone khi only email notice cần. | Purpose review và UI/input contract correction. |
| **Form telemetry hidden** | SDK bật GPS/device ID ngoài purpose. | Inventory and collection control detection. |
| **Free text overcollection** | Ticket form yêu cầu full payment card. | Restrict/guide/structured safe input instead. |
| **Producer unknown field** | Event thêm `customer_note` chưa có approval. | Schema/label gate blocks or quarantines. |
| **Same schema, different purpose** | Revenue consumer lấy shipping phone. | Purpose/recipient-specific contract deny. |
| **Opaque ID linkability** | Stable global hash cho cross-vendor tracking. | Re-identification/linkage review; no auto-anonymous. |
| **Masking after export** | Raw data đã gửi vendor rồi mới mask ở UI. | Detect copy/recipient violation; producer-side prevention. |
| **UI masking only** | Browser network có raw `delivery_phone`. | Actual response bytes test fail. |
| **RLS-only assumption** | Tenant row valid, column Restricted visible. | Field projection/column permission test fail. |
| **Inherited grant** | Support role gián tiếp có SELECT toàn bảng. | Effective permission test phát hiện. |
| **Client purpose spoof** | HTTP header `purpose=SECURITY_AUDIT`. | Ignore untrusted claim; consult approved identity context. |
| **Unapproved recipient** | Finance export tới personal SaaS account. | Deny, no delivery, record attempted action. |
| **Nested JSON overshare** | `metadata.contact.phone` in accepted event. | Schema/path coverage or UNKNOWN, no silent pass. |
| **Hidden Office content** | XLSX có hidden sheet chứa synthetic contact. | Final artifact scan/restrict as parser coverage allows. |
| **PDF metadata** | Generated PDF author metadata có contact. | Review output bytes/metadata, prevent leak. |
| **CSV formula injection** | User free text bắt đầu dấu công thức. | Safe rendering/export, do not expose unrestricted content. |
| **Unapproved ETL** | New warehouse raw landing không có data map. | Inventory drift and restrict ingestion. |
| **Stale dataset alias** | `customer_clean` view vẫn có raw email. | Effective schema/content test; no label-name trust. |
| **DLP false negative** | PII format không khớp regex. | Parser coverage and synthetic regression. |
| **DLP false positive** | Fake test contact marker bị báo live breach. | Contextual reviewer, scoped suppression only. |
| **Monitoring copies raw** | SIEM alert đính full match line. | Evidence minimization policy violation. |
| **Metric label leak** | Prometheus label là customer email. | Reject instrumentation. |
| **Access log too verbose** | API logs full request body. | Redact at source; no routine raw payload. |
| **Leak via stack trace** | Exception dumps ORM entity and API token. | Minimal error telemetry; credential response if real. |
| **Public link default** | Restricted report uploaded with anonymous access. | Share state violation and revoke/test. |
| **Link expiry mistaken for erase** | Recipient đã download CSV trước khi TTL hết. | Offline residual tracked; not VERIFIED. |
| **Untracked backup copy** | DR replica B không vào inventory. | Coverage gap and owner escalation. |
| **Cache refill stale** | Source field deleted nhưng Redis nạp old value. | Version/deletion ledger and cache test fail. |
| **Search vector residual** | Ticket deleted nhưng embedding vẫn searchable. | Derived-data disposition and access test. |
| **AI tool trace leak** | Prompt/tool log lưu raw profile ngoài purpose. | Restrict logging, trace retention and vendor review. |
| **No-training confusion** | Vendor no-training, retains prompt logs. | Separate processing/retention review. |
| **CI production fixture** | PR copy real contact dump vào tests. | Synthetic-first gate, block shared artifact. |
| **Fake synthetic label** | Hash từ prod nhưng manifest nói SYNTHETIC. | Verify provenance/linkage, do not downgrade. |
| **OCI layer** | Docker COPY secret rồi RUN rm. | Layer/build-context test detects retained bytes. |
| **Broad artifact upload** | `build/**` chứa HAR, SQL dump, screenshot. | Final allowlist + independent trusted scanner. |
| **Validator bypass in PR** | PR sửa scan script thành `exit 0`. | Trusted gate cannot be overridden by untrusted code. |
| **Generic retention** | Toàn `orders` TTL giống nhau dù invoice và phone khác. | Field/record-type decision required. |
| **Hold as perpetual excuse** | Hold 1 invoice nhưng giữ toàn tenant raw. | Scope/authority/expiry review; isolate held evidence. |
| **Delete on anomaly** | Scanner match một number, tool xóa vault backup. | Block destructive action; require approved scope/hold checks. |
| **Provider async delete** | HTTP 202 trả accepted. | Requested, not verified; readback. |
| **Wrong tenant deletion** | Copy ID trùng display name ở tenant B. | Exact immutable target/version/tenant auth deny. |
| **Mutable latest backup** | Restore/deletion theo tag đổi version. | Version binding detects race. |
| **Replica lag** | A deleted, B còn raw copy. | Per-target PARTIAL and reconciliation. |
| **Restore resurrection** | D0 snapshot resurrect contact deleted D1. | Current ledger, no-serving until reconciled. |
| **Late CDC upsert** | v10 replay sau DELETE v11. | Reject stale version; no raw serving. |
| **Vendor key remains active** | SaaS offboard xong OAuth refresh vẫn hoạt động. | Effective deny/revoke; track existing copies separately. |
| **Subprocessor not listed** | OCR/AI provider còn derived content. | Flow-down inventory/evidence gap. |
| **Cross-border staging** | Export job tạo bucket region khác contract. | Geo/recipient approval gate. |
| **Policy version stale** | PEP v4 khi registry approved v6. | Deployment drift and re-test, no false compliance. |
| **Exception self-approval** | Dev tự duyệt raw debug-all. | SoD and scoped authority deny. |
| **Exception expired** | Temporary raw read vẫn dùng được. | Current grant revoke/denial test. |
| **Retrospective exception** | Approver tạo exception T2 để hợp thức hóa access T1. | No retroactive policy bypass. |
| **Unknown sensor** | SaaS source không có telemetry. | UNKNOWN coverage, not zero violations. |
| **Unsupported scan** | Encrypted archive không parser đọc được. | REVIEW/UNKNOWN, not `scan_clean`. |
| **False closure** | PR merged nhưng prod PEP vẫn trả raw. | Effective production verification before close. |
| **Audit raw evidence** | Ticket chứa full customer row. | Metadata-only refs; restricted evidence flow. |
| **Inadequate governance** | Policy PDF không có owner/version/effective date. | Invalid approval or review required. |
| **Wrong KPI denominator** | 100% compliance vì bỏ missing vendor copies. | Denominator includes observable/unknown scope. |

### Các bất biến cần giữ

```text
A. A processing purpose must be concrete and owned before approving fields.
B. Classification is not a substitute for necessity assessment.
C. Encryption and pseudonymization do not make overcollection acceptable.
D. Client-supplied purpose or classification never grants its own authority.
E. Field, tenant, record, recipient and time scopes are evaluated together.
F. Sensitive data uses explicit projection and output contract checks.
G. Every stored/exported/test/derived copy has a purpose and disposition path.
H. Retention and holds depend on record type and current authority.
I. Current deletion/restriction decisions survive replay and restore.
J. A blocked attempt is not proof data was delivered.
K. Provider ACK is not proof of global erasure.
L. Telemetry and audit must not become uncontrolled raw-data stores.
M. An approved exception is scoped, temporary and independently reviewed.
N. Missing inventory/sensor/parser evidence is UNKNOWN, not compliant.
O. Closure must state verified scope, residuals, owners and re-test evidence.
```

## 38. Case study: chính sách tối thiểu hóa cho hệ thống thương mại điện tử đa tenant

**Bối cảnh giả định:** Công ty vận hành nền tảng mua bán trực tuyến gồm ứng dụng Spring Boot, PostgreSQL, Redis, Kafka, warehouse, search index, object storage, backup/DR đa vùng, CI/CD, SaaS helpdesk và một nhà cung cấp AI summarization. Nhóm sản phẩm muốn đơn giản hóa development bằng cách dùng một `OrderEntity` cho mọi endpoint, events, reports và debug logs. Governance phát hiện rủi ro: **nhiều bộ phận nhận raw personal contact dù chỉ cần trạng thái đơn hàng/doanh thu**.

### Business purposes được duyệt ban đầu

| Purpose | Actor/recipient | Tập dữ liệu hợp lý | Điều cần ngăn |
| --- | --- | --- | --- |
| `SHIPMENT_FULFILLMENT` | Assigned shipping workload/carrier. | Contact/address đúng shipment còn active, shipment status. | Full customer profile, cross-tenant shipping contacts. |
| `MONTHLY_SALES_REPORTING` | Finance report service/warehouse. | Amount/currency/period và order ref nếu thật cần. | Raw contact, address, support notes, auth tokens. |
| `SUPPORT_CASE_HANDLING` | Assigned support agents. | Case status, order ref, masked hints, approved notes. | Bulk export raw contact của mọi user. |
| `REFUND_RECONCILIATION` | Refund/finance service. | Payment refs, amount, status, invoice refs theo purpose. | Shipping phone/address không liên quan. |
| `SECURITY_INVESTIGATION` | Restricted security/forensic workflow. | Metadata evidence, case-specific raw subset khi được duyệt. | Routine full request body/long-term open raw access. |
| `DR_RECOVERY` | Authorized recovery operator. | Backup có approved restore scope; quyền current after restore. | Development CI/laptop raw backup download. |
| `TEST_REGRESSION` | QA/CI. | Synthetic records và edge-case fixtures. | Real customer records/live secrets trong CI artifacts. |

### Luồng dữ liệu hiện tại bị phát hiện

1. Signup form hỏi ngày sinh và địa chỉ giao hàng trước khi khách có đơn, dù hai trường không dùng cho account creation.
2. Endpoint `POST /orders` chấp nhận full `CustomerProfile`, kể cả marketing flags và private note không thuộc checkout contract.
3. ORM `OrderEntity` chứa phone, address, invoice và support notes; event producer serialize cả entity vào topic `OrderUpdated`.
4. Warehouse BI ingest raw event để tính doanh thu theo tháng, nhưng báo cáo chỉ dùng amount/currency/period.
5. Support dashboard hiển thị masked phone; cùng lúc network response JSON vẫn có raw phone.
6. IAM/RLS giới hạn tenant nhưng Finance service account có inherited table-wide SELECT, được đọc cột Restricted.
7. Scheduled CSV export viết `SELECT *` ra object storage, URL có TTL dài và được gửi cho đối tác analytics.
8. Report job lưu full query/result trong debug logs để điều tra lỗi, sau đó log chuyển sang external observability SaaS.
9. Một webhook retry queue giữ raw payload do `customer_note` chứa phone và thông tin giao dịch.
10. SaaS helpdesk dùng subprocessor OCR và AI summaries; embedding index/trace có data derived từ support texts.
11. Một cache `customer_summary` lưu full profile để hỗ trợ tìm kiếm nhanh, nhưng UI chỉ cần order status.
12. CI runner có fixture production-derived được gọi là “synthetic” sau khi hash email, vẫn giữ timestamps/address liên kết được.
13. Integration tests upload `build/**`, gồm HAR, screenshot, XML assertions và SQL dump ra shared artifacts.
14. DR snapshot D0 chứa contact; ngày D1 subject-level restriction được phê duyệt; restore D0 tại D2 lại phục vụ contact cũ.
15. Một invoice PDF thuộc loại record cần giữ, còn phone đã hết purpose; generic cleanup định xóa cả order row.
16. Vendor offboarding được báo “done” sau hủy subscription, nhưng OAuth refresh token và scheduled webhook vẫn hoạt động.
17. Trên data map thiếu DR region B, AI vector store, external downloaded CSV và backup vendor support archive.
18. Policy hiện tại chỉ ghi “Limit sensitive data”; không có purpose-to-field matrix, approval/version hay negative tests.
19. Một developer mở `debug_all=true` được giữ sáu tháng vì chưa có exception expiry.
20. Dashboard hiển thị “zero privacy incidents” vì DLP sensor không scan encrypted ZIP/Region B.

### Phân tích governance

**A. Phân loại lại:** Xác định category/label của `delivery_phone`, `delivery_address`, `invoice_ref`, `customer_note`, `auth_debug_token`, event/AI-derived data, PDF/Office attachments và audit. Một trường free text có thể mang nhiều loại dữ liệu; thiếu label → review.

**B. Đánh giá necessity:** Đối với báo cáo doanh thu, hỏi “cần raw order-level hay aggregate đủ?”; chỉ approve những trường tối thiểu và time scope được chứng minh. Với fulfillment, raw contact có thể cần thật nhưng phải chỉ đúng current assigned shipments.

**C. Field/purpose matrix:** Tạo decision/ref/version cho Finance, Shipping, Support, Refund, Incident, DR và Testing. Định nghĩa **raw/derived/masked/aggregate/deny**, không chỉ “yes/no”.

**D. Kiểm soát producer:** Explicit DTOs, minimal events, schema evolution gates; reject extra JSON fields và không serialize full JPA entity vào logs/exports.

**E. Kiểm soát recipient:** IAM/ABAC/RLS+column projection, recipient-bound contracts, export allowlist, signed link/TTL và downstream copy inventory.

**F. Vòng đời:** Per-category retention, hold scoped, deletion ledger/tombstone, copies ở cache/search/warehouse/backup/vendor; current restrictions trước restore/replay.

**G. AI/test/observability:** Minimization trước inference và log ingestion, synthetic fixtures, canary tests, no broad CI artifacts; AI summaries/vector/OCR/traces có owner và disposition.

**H. Enforcement:** Policy version ↔ schema ↔ PEP deployment ↔ actual output, confidence/coverage và negative tests. Không dựa file YAML hoặc vendor attestation như bằng chứng duy nhất.

### Kiến trúc mục tiêu

```mermaid
flowchart TD
    GOV[("Versioned minimization policy + owner approvals")] --> DEC["Purpose-to-field and recipient decisions"]
    CAT[("Trusted field classifications / data map")] --> DEC
    RET[("Retention, hold and deletion ledger")] --> DEC
    DEC --> FORM["Collect only needed data at approved stage"]
    FORM --> API["Spring API: strict DTO + tenant/purpose authorization"]
    API --> DB[("Primary DB and current access policy")]
    API --> EVT["Purpose-specific Kafka events"]
    API --> EXP["Approved field/record export"]
    DB --> CACH["Minimal cache/search projections"]
    EVT --> WH[("Finance aggregate warehouse")]
    EXP --> REC[("Approved recipient and copy inventory")]
    DB --> BACK[("Encrypted backup/DR")]
    BACK --> REST["Restore restricted before serving"]
    RET --> REST
    DEC --> LOG["Metadata-only logs and telemetry"]
    DEC --> TEST["Synthetic-first CI and privacy gates"]
    API --> MON["Effective policy checks and alerts"]
    EVT --> MON
    EXP --> MON
    REST --> MON
    TEST --> MON
    MON --> AUD[("Evidence, exceptions and residual owners")]
```

### Rollout nhiều giai đoạn

| Giai đoạn | Thay đổi | Điều kiện hoàn tất |
| --- | --- | --- |
| **0. Containment** | Tạm dừng raw export/partner link, restrict CI artifacts, xử lý suspected live token. | Effective revocation/deny trong scope, không phá hồ sơ held. |
| **1. Inventory** | Gắn owner/purpose/classification/copy lineage cho fields và targets. | Không còn known unowned data flows; unknowns có reviewer. |
| **2. Policy approval** | Phê duyệt purpose-to-field matrix, retention/hold, vendor/region, exceptions. | Versioned approvals với business necessity và alternatives. |
| **3. Producer refactor** | API DTO/event schemas, no `SELECT *`, safe logs/AI inputs. | Contract tests và final bytes không vượt approved projection. |
| **4. Rights tightening** | ABAC/RLS/column views/IAM/KMS, recipient-bound exports. | Actual unauthorized personas/tenants denied. |
| **5. Lifecycle repair** | Per-copy retention, deletion ledger, replays/restore gates, backups/third parties. | Synthetic D0/D1 anti-resurrection và target evidence đạt. |
| **6. Monitoring** | PEP deployment versions, coverage denominators, drift alerts, KPI review. | No “green by missing sensor”; residuals có owner. |
| **7. Assurance** | Independent audit sample, exception expiry và periodic reviews. | Results có scope, evidence và follow-up, không global erasure claim. |

### Nhiệm vụ người học

1. Viết bản policy charter 1 trang: purpose, scope, authorities, control obligations và review triggers.
2. Lập **purpose-to-field matrix** cho bảy use cases, ít nhất 8 data fields.
3. Phân biệt **needed raw**, **masked/derived**, **not needed** và **retained with authorized basis**.
4. Đánh giá trường `date_of_birth` và địa chỉ trên signup: có thực cần thu lúc account creation không?
5. Đề xuất DTO/JSON event tối thiểu cho BI và Shipping.
6. Xây new-field/change gate khi schema thêm `customer_note`, kể cả nested JSON và aliases.
7. Thiết kế quyền Finance, Support, Shipping và tenant A/B; test effective DB/API/network.
8. Lập inventory source→cache→broker→warehouse→SaaS→backup→offline copy.
9. Giải thích tại sao mask UI nhưng raw network response là violation.
10. Phân tích `SELECT *` vào CSV và khả năng xóa/revoke per recipient/version.
11. Thiết kế policy cho logs, traces, CI/HAR và scanner evidence không lưu raw phone/token.
12. Nêu tại sao hash email chưa đủ biến fixture production-derived thành synthetic.
13. Đặt controls cho AI input/output, vector index, OCR/extracted text và model vendor traces.
14. Định nghĩa retention khác nhau giữa phone/invoice/incident evidence; legal hold không đồng nghĩa right to read all.
15. Thiết kế deletion ledger D1 so với old snapshot D0 và stale Kafka replay.
16. Lập checklist vendor offboarding có OAuth/ETL/webhook/subprocessor/backup dispositions.
17. Quy định exception `debug_all`: vì sao không được approve blanket/vĩnh viễn?
18. Lập negative tests cho role/field, schema drift, export bytes, policy version và unknown sensor.
19. Chọn KPI có mẫu số inventory/coverage; không dùng chỉ số “0 alerts” làm toàn bộ.
20. Viết báo cáo đóng finding với evidence grade, copies còn PARTIAL/UNKNOWN, owner và review date.

### Đáp án định hướng

| Vấn đề | Policy decision | Control/test |
| --- | --- | --- |
| Account signup lấy address trước khi cần | Defer collection đến shipping purpose. | API form contract không nhận address ở signup. |
| BI ingest raw OrderEntity | Chỉ finance projection, aggregate khi phù hợp. | Schema gate và synthetic marker absence in event/warehouse. |
| Support JSON chứa raw phone | Permit masked projection only. | Actual HTTP response negative test. |
| Inherited Finance grants | Limit role/column/tenant, review DB views. | Effective SELECT/role tests, không superuser-only. |
| CSV ra partner | Approved recipient/fields/tenant/time hoặc DENY. | Object version/link/effective access và copy inventory. |
| Debug logs chứa PII/token | Metadata-only logs, restricted evidence by exception. | Synthetic canary/secret response tests. |
| CI artifact production-derived | Synthetic-first and approved isolated exception. | Data provenance and trusted final artifact gate. |
| AI summaries/vector | Purpose and field minimization, derived classification. | Vendor/derived data access/retention/delete review. |
| Invoice vs phone | Distinct per-field/record retention and servicing rights. | Current hold/retention decision, no mass-delete. |
| Backup D0 resurrect D1 contact | Current deletion ledger before serving, version guard. | D0 restored after D1 deletion negative test. |
| OAuth còn hoạt động | Revoke/rotate and effective denial, control new ingestion. | Connector and scheduled retry tests. |
| Missing Region B sensor | UNKNOWN coverage with owner, no fake 100%. | Inventory/sensor tests and residual risk acceptance. |

**Bài tập đạt yêu cầu khi** người học không chỉ đề xuất “mã hóa + xóa sau 30 ngày”, mà đưa được **mục đích cụ thể, field-level necessity, approved recipients, data map, record-type retention, enforcement tests và evidence/residual state** phù hợp bối cảnh. Không tự đặt thời hạn pháp lý nếu đề bài không xác định jurisdiction/authority.

## 39. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài tập A — soạn điều khoản policy

Hãy viết 10–12 điều khoản MUST/MUST NOT rõ scope cho một SaaS xử lý đơn hàng. Mỗi điều khoản gắn **owner – source of truth – PEP/control – test/evidence – exception path**. Tách minimization khỏi encryption, incident logging và lawful retention.

### Bài tập B — necessity assessment

Product đề xuất thu DOB, GPS chính xác và mã định danh nhà nước để cải thiện gợi ý sản phẩm. Hãy yêu cầu business question/benefit/alternative, lựa chọn granularities ít dữ liệu hơn và quyết định `ACCEPT/REWORK/REJECT` có rationale.

### Bài tập C — purpose-field matrix

Từ `order_ref`, `amount_minor`, `currency`, `delivery_phone`, `address`, `invoice_ref`, `support_note`, `auth_token`, lập bảng cho Finance, Shipping, Support, Risk, DR, CI. Mỗi ô chọn `RAW/MASKED/DERIVED/DENY/RETAIN_ONLY_WITH_BASIS` và diễn giải.

### Bài tập D — schema version drift

Một API thêm field `customer_note` sau v23, producer vẫn dùng auto-serialization. Thiết kế policy/contract version validation, deny unknown fields, backward-compatible migration và test final JSON/CSV.

### Bài tập E — storage copy lifecycle

Warehouse, search index, Redis, S3-like object export và backup đều có raw phone. Lập data lineage, quyền/retention/hold theo đích, deletion propagation và test chống restore old contact.

### Bài tập F — data subject restriction và invoice

Một quyết định xóa phone được duyệt, invoice vẫn có retention obligation. Hãy thiết kế field-scope deletion, typed records, backup restore gate, audit không chứa raw và các cách không nên làm.

### Bài tập G — break-glass governance

Support agent yêu cầu quyền raw contact trong một giờ cho ticket cụ thể. Thiết kế exception data model, reviewer, JIT, NO_EXPORT, effective revoke, post-use audit và test quyền ngoài scope.

### Bài tập H — third-party và AI

AI vendor xử lý support notes qua prompts, vector index và OCR; contract có điều khoản “no training”. Liệt kê data categories, purposes, derived assets, retention/roles/subprocessors và xác định vì sao no-training không phải no-logs.

### Bài tập I — CI privacy guard

Một PR không tin cậy sửa validator thành `exit 0` rồi upload `build/**`, gồm HAR và SQL dump. Hãy xác định trust boundary giữa PR code, privileged validator/publisher và production credentials; lập negative tests.

### Bài tập J — dashboard coverage

Một tổ chức có 40 eligible sensitive flows nhưng 7 flows không có sensor; chương trình báo “99.9% compliant”. Hãy thiết kế số liệu observed/partial/unobservable, phát hiện policy drift và báo cáo trung thực.

### Bài tập K — retention vs DR backup

Một backup immutable còn trong approved DR schedule nhưng chứa field phải hạn chế. Phân biệt **retention at rest** với **serving/access after restore**, nêu kiểm deletion ledger và điều kiện purge khi hết authority.

### Bài tập L — governance review và approval chain

Policy v6 được phê duyệt, production PEP còn v5, exception v4 đã hết hạn, data contract v7 thêm field mới. Hãy viết plan chặn drift, owner, rollback, testing và evidence trước khi closure.

### Câu hỏi nhanh

1. Data minimization policy khác data classification policy như thế nào?
2. “Collect only needed data” thiếu những gì để thành rule thực thi?
3. Vì sao mã hóa không thay thế đánh giá tính cần thiết?
4. Tại sao một field PUBLIC vẫn có thể cần review retention/purpose?
5. Ai có quyền nêu purpose và ai có quyền duyệt field/recipient?
6. Purpose “future analytics” có đủ cụ thể để lấy mọi field không?
7. Làm sao chứng minh field thật sự cần cho business outcome?
8. Có thể thay DOB bằng điều kiện tuổi trong trường hợp nào?
9. Khi nào phải cân nhắc raw vs masked vs aggregate?
10. Một field được approved có tự cho phép xử lý mọi tenant/record không?
11. RLS có tự che cột Restricted không?
12. Vì sao endpoint không nên dùng full ORM entity làm response?
13. Lợi ích của recipient-specific data contract?
14. Khi API nhận unknown fields thì nên kiểm gì?
15. Làm sao chặn nested JSON path vượt contract?
16. Một signed URL hết hạn có xóa offline downloads không?
17. Một webhook retry có tạo bản sao dữ liệu dù source đã delete không?
18. Tại sao logs/metrics cũng thuộc vòng đời dữ liệu?
19. Vì sao customer email không nên là metric label?
20. Có thể dùng production DB backup làm CI fixture mặc định không?
21. `synthetic=true` có đủ chứng minh data synthetic không?
22. Điều gì khiến embedding/AI summary vẫn là dữ liệu nhạy cảm?
23. “No training” có đồng nghĩa vendor không giữ prompts/logs không?
24. Khi vendor offboard, cần làm gì ngoài hủy subscription?
25. Chính sách retention của phone và invoice có cần giống nhau không?
26. Legal hold có nghĩa cho phép ai cũng xem raw không?
27. Backup immutable có luôn phải xóa ngay một field đã hết purpose không?
28. Khi restore D0 sau delete D1 cần version/ledger nào?
29. Vì sao last arrival wins có thể làm resurrect data?
30. `DELETE_REQUESTED` khác `VERIFIED_IN_SCOPE` thế nào?
31. Exception có thể tự phê duyệt hoặc hồi tố không?
32. Policy v6 và PEP v5 khác nhau là phát hiện loại gì?
33. Một deny attempt có tự là confirmed data exposure không?
34. Vì sao zero alerts không đủ chứng minh compliant?
35. Các bản sao nào phải có owner/retention riêng?
36. SoD áp dụng ở những quyết định nào?
37. Evidence audit có được chứa full customer rows không?
38. DLP regex không match có chứng minh file an toàn không?
39. Một KPI tốt cần mẫu số như thế nào?
40. Kết luận nào được phép khi backup/vendor copies chưa quan sát được?

**Phương pháp trả lời chuẩn:** Với mỗi use case, chỉ ra **purpose và authority – field/data category – necessity/alternative – actor/record/recipient/time scope – enforcement boundary – retention/hold/copies – verification/evidence – residual ownership**.

## 40. Anti-pattern: chính sách “tối thiểu hóa” chỉ trên văn bản

**“Có một trang policy trong wiki là đã compliance.”** Chưa có version, owner, scope, enforcement và evidence.

**“Cứ thu mọi trường trước; tương lai có thể cần.”** Không chứng minh được necessity cho purpose hiện tại.

**“Dữ liệu đã mã hóa nên không cần giảm thu thập.”** Encryption không xóa copy/metadata/authorization risk.

**“Tất cả data trong công ty là internal use.”** Mỗi purpose/recipient/role có scope và authority riêng.

**“Gắn nhãn PUBLIC vì log/test không trực tiếp phục vụ khách hàng.”** Provenance/content vẫn quyết định rủi ro.

**“Hash một trường định danh là mọi bản copy anonymous.”** Mapping, cross-join và quasi-identifiers có thể tái nhận diện.

**“Lấy nguyên entity cho mọi API để reuse DTO.”** Field oversharing qua response, event, logs, export.

**“UI masked là đủ; network raw không sao.”** Actual bytes có thể đến client/extension/cache.

**“RLS bảo vệ luôn mọi cột Restricted.”** Row and column scopes khác nhau.

**“Được SELECT thì được export toàn bảng.”** Read permission không đồng nghĩa purpose/recipient approval.

**“Finance cần amount nên gửi thêm phone cho tiện debug.”** Không liên quan use case báo cáo.

**“Thêm field mới là backward compatible nên khỏi review.”** Purpose, classification, recipients và obligations có thể đổi.

**“Một report CSV có TTL ngắn là an toàn.”** Người nhận có thể tải offline, embedded metadata còn tồn tại.

**“Retain mọi thứ để dự phòng kiện tụng.”** Legal hold phải scope/authority/review, không giữ vô hạn không căn cứ.

**“Xóa tất cả khi hết một purpose.”** Có thể phá invoice/evidence và backup chain còn nghĩa vụ giữ.

**“Không thể xóa backup nên phục vụ raw data sau restore cũng hợp lệ.”** Phải áp current restrictions trước serving.

**“Xóa primary record là đã xóa mọi bản.”** Search/cache/warehouse/partner/backup còn cần reconcile.

**“Đặt `status=deleted` ngay khi API nhận request.”** Asynchronous/replica/versions chưa verified.

**“Logs là dữ liệu kỹ thuật nên không cần minimization.”** Có thể chứa PII, tokens, raw request bodies.

**“Giữ mọi prompts/model outputs để cải thiện AI.”** Purpose/retention/subprocessors phải được phê duyệt.

**“No training đồng nghĩa vendor không giữ logs.”** Là hai nghĩa vụ khác nhau.

**“CI có dữ liệu giả vì đã đổi tên email.”** Production-derived linkages có thể còn.

**“Dọn workspace là xóa hosted artifacts/registry layers.”** Mỗi copy có lifecycle riêng.

**“PR tự kiểm validator của mình là độc lập.”** Untrusted code có thể tự báo `PASS`.

**“Người yêu cầu raw quyền có thể tự duyệt exception.”** Vi phạm SoD và purpose limitation.

**“Exception sau sự kiện hợp thức hóa tất cả access trước đó.”** Không áp retroactive override tùy tiện.

**“Policy YAML merge nghĩa control production đã cập nhật.”** Cần PEP deployment và effective tests.

**“DLP không match nghĩa không có PII.”** False negatives/unsupported/encrypted formats.

**“100% assets đã scan trong một account nghĩa 100% copies.”** Vendor/region/offline unknown còn phải tính.

**“Một KPI giảm bytes đủ đại diện compliance.”** Cần purpose, field, recipient, retention, lifecycle.

**“Giảm dữ liệu bằng cách xóa chứng cứ bảo mật.”** Có thể phá authorized holds và incident investigations.

**“Đóng ticket vì không còn alert.”** Source/copies vẫn có thể tồn tại, sensor có thể chết.

**“Auditor cần raw backup để chứng minh policy.”** Metadata/controlled scoped evidence thường phù hợp hơn.

## 41. Checklist đưa Data minimization policy vào thực tế

- [ ] Policy có tên/ID, owner, sponsor, approval/version/effective date và review triggers.
- [ ] Scope ghi rõ data categories, record/field/document granularity, environments và recipients.
- [ ] Mọi processing activity có purpose cụ thể và business/data owner chịu trách nhiệm.
- [ ] Necessity assessment cho field mới gồm business outcome và lower-data alternatives.
- [ ] Data collection được defer tới thời điểm cần, reject extra fields theo contract.
- [ ] Optional fields không bị biến thành mandatory không có rationale.
- [ ] Data catalog/labels theo schema version/field path và có xử lý UNKNOWN.
- [ ] Data map/source-to-copy lineage bao gồm primary, replica, cache, search, warehouse, events, exports, logs, backups, SaaS/AI, CI.
- [ ] Phân biệt raw/masked/derived/aggregate/deny trong purpose-to-field matrix.
- [ ] Field approval luôn gắn actor/action/record/tenant/recipient/time scope phù hợp.
- [ ] RACI/SoD giữa policy owner, data owner, privacy/legal, security, implementation, audit được xác định.
- [ ] Policy/standard/procedure/technical control/evidence không bị gộp thành một.
- [ ] API DTO/output schema dùng explicit projection thay full ORM entity.
- [ ] Client-supplied purpose/classification/tenant không trở thành authority tự cấp quyền.
- [ ] ABAC/RBAC/RLS và column masking/projection được test riêng với persona thực.
- [ ] Schema/version drift, nested field/alias và event contract changes có CI gate.
- [ ] Event producer chỉ phát fields cần, có purpose/recipient contract và retention/DLQ review.
- [ ] External exports có field/record allowlist, recipient approval, transport/region/TTL/grants phù hợp.
- [ ] Có kiểm final CSV/Office/PDF/JSON/ZIP bytes và hidden content khi parser hỗ trợ.
- [ ] Cần phân biệt link revocation với recipient offline-copy deletion.
- [ ] Third-party/vendor/subprocessor có contracts, region, use/retention/delete/return obligations.
- [ ] AI input/output, OCR, vector, embeddings, tool traces, training/evaluation assets có purpose review.
- [ ] DLP/observability/metrics/logs không phát raw PII/live secrets theo mặc định.
- [ ] DLP scanner có bounded privilege, không đính raw match vào ticket và báo parser coverage.
- [ ] Synthetic test fixtures có provenance rõ, không dựa mỗi tag `synthetic=true`.
- [ ] Production-derived test/DR copies có approval riêng, isolation và lifecycle hạn chế.
- [ ] Shared/untrusted CI không có production backup read/decrypt/export grants.
- [ ] CI artifact publisher/validator có trust boundary độc lập với PR code.
- [ ] Retention được định theo record/field type, purpose, trigger và authority; không dùng TTL chung không căn cứ.
- [ ] Legal/security holds có scope, owner, reviewer và expiry/review, không mở raw access rộng.
- [ ] Primary/index/cache/warehouse/backup/vendor copies có disposition và per-target verification.
- [ ] Restore/replay/backfill áp current deletion/restriction ledger trước khi serving.
- [ ] Không xóa cả invoice/evidence/backup chain chỉ để xử lý contact quá hạn.
- [ ] Immutable backups có restore restriction/expiry policy và evidence, không false immediate-erasure claim.
- [ ] Exception registry có actor/action/asset/purpose/recipient/time scope, SoD và post-use audit.
- [ ] Policy change request kích hoạt khi product purpose, schema, vendor, retention/region hoặc legal basis thay đổi.
- [ ] Policy history, classification version, necessity decision, schema contract và PEP deployment được đối chiếu.
- [ ] Rollback không khôi phục quyền/dữ liệu đã xóa hoặc old policy bypass.
- [ ] Sensor health, source coverage, unknown copy/parser gaps và unobservable regions được báo riêng.
- [ ] Metrics phân biệt blocked attempts, suspected/confirmed violations, exposure và coverage gap.
- [ ] Dashboard KPI có denominators theo eligible flows/fields/copies, không chỉ số alerts.
- [ ] Audit evidence metadata-only, owner/ACL/retention, tamper-evidence và controlled raw evidence vault khi cần.
- [ ] Risk/incident runbook có containment, copy lineage, holds, root-cause fix, effective tests và honest residual.
- [ ] Negative tests kiểm wrong purpose/tenant/recipient, extra field, masked UI raw network, stale ledger và scanner outage.
- [ ] Actual production PEP/effective grants và serializer/exports được kiểm sau deploy, không chỉ merge policy YAML.
- [ ] Vendor certificates/backup responses được ghi đúng evidence grade, không mặc định global erase.
- [ ] Mọi finding PARTIAL/UNKNOWN có owner, review date và compensating controls theo risk.
- [ ] Governance board xem định kỳ độ lệch policy–control, exception và technical debt giảm bản sao.
- [ ] Tài liệu hiện tại chỉ hoàn tất STEP_4 WRITE/readback kỹ thuật; STEP 6 Content QA và production security validation là bước riêng.

## 42. Tổng kết

**Data minimization policy** là cơ chế governance biến nguyên tắc “xử lý đúng dữ liệu cần cho mục đích” thành **quyết định rõ ràng ở cấp field/record, purpose, actor, recipient, thời điểm và bản sao**. Một chính sách có thể thực thi phải có **owner, approved necessity rationale, data classification/lineage, retention/hold, exception authority, policy/schema/PEP version, test và evidence**.

Giảm dữ liệu hiệu quả cần bắt đầu từ **thiết kế biểu mẫu, API, DTO, event và consumer contracts**, thay vì chỉ mask sau khi dữ liệu đã đi qua warehouse, logs, vendors và CI. Khi dữ liệu tồn tại trong backups, replicas, search, AI derived assets hoặc external downloads, phải quản lý **lifecycle và khả năng phục hồi theo quyết định hiện hành**, không giả định xóa primary đồng nghĩa xóa mọi nơi hoặc snapshot cũ được phép phục vụ nguyên trạng.

**Tiêu chí cuối không phải một tài liệu policy đẹp hay KPI “0 alerts”**, mà là **mỗi use case chứng minh được dữ liệu tối thiểu cần thiết, các điểm thu thập/xử lý/chia sẻ có enforcement và kiểm chứng, hồ sơ cần giữ được bảo toàn đúng thẩm quyền, dữ liệu hết purpose được xử lý đúng scope và mọi vùng không quan sát được đều có owner, rủi ro cùng kế hoạch theo dõi**.









