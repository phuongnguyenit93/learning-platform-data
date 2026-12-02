# Provider copy: kiểm soát các bản sao dữ liệu tại nhà cung cấp Cloud và SaaS

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích **provider copy** là gì và phân biệt dữ liệu khách hàng gửi cho Cloud/SaaS với bản sao nội bộ do provider, subprocessor hoặc tích hợp bên ngoài tạo ra.
2. Kiểm kê **primary data, replicas, backups, snapshots, caches, object versions, search indexes, telemetry, support captures, diagnostic dumps, exports, AI/analytics derivatives và disaster-recovery copies** theo mục đích.
3. Thiết kế **data flow và trust boundary** từ ứng dụng tới provider, region, nhà thầu phụ và người nhận tiếp theo, không suy từ một region setting rằng mọi bản sao đều ở một chỗ.
4. Áp dụng **classification, purpose limitation, field/row minimization, masking, pseudonymization và recipient allowlist** trước khi đẩy dữ liệu ra bên ngoài.
5. Phân biệt **quyền truy cập của tenant, provider service, provider support, subprocessor, integration và backup administrator**; xây least-privilege controls cùng audit.
6. Đọc và lập yêu cầu cho **contract/DPA, subprocessor notices, data location, backup/retention, deletion, incident, export, offboarding và evidence**, không mặc định các điều khoản đều giống nhau ở mọi dịch vụ.
7. Phân biệt **logical deletion, soft delete, provider purge, version cleanup, backup expiry, crypto-erasure và physical erasure**; nhận diện nơi không có khả năng xác minh từng byte.
8. Thiết kế **restore reconciliation** để bản snapshot cũ không hồi sinh dữ liệu đã xóa hoặc quyền đã bị thu hồi.
9. Viết ví dụ **Mermaid, YAML policy, SQL inventory/ledger, Java/Spring Boot pseudocode, API contract, Gherkin** và bài kiểm thử cho provider-held copies.
10. Đánh giá **residual risk, shared responsibility, vendor change, legal hold, exit portability, provider incident và sự khác biệt giữa công bố chính sách với thực thi có bằng chứng**.

> **Nguyên tắc:** Dữ liệu đã rời hệ thống và được gửi cho một Cloud/SaaS provider có thể tạo ra nhiều **bản sao có vùng lưu, người xử lý, mục đích và thời điểm xóa khác nhau**. Chỉ biết “dữ liệu nằm trên cloud” hoặc đã bấm “Delete” trong giao diện **không đủ** để kết luận mọi bản sao đã bị xóa. Cần giảm dữ liệu trước egress, xác định trách nhiệm từng đích, thực thi lifecycle và báo cáo đúng phạm vi đã kiểm chứng.

Bài thuộc chương **Cloud và SaaS** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module tập trung thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm, xác định mục đích sử dụng/phạm vi chia sẻ, masking, hạn chế thu thập, retention và xóa dữ liệu; bảo vệ log, bản sao và dữ liệu kiểm thử xuyên toàn bộ vòng đời.

**Giới hạn:** Mọi cấu hình, thời gian, thuật ngữ hợp đồng và ví dụ bên dưới chỉ nhằm minh họa cách thiết kế. Trách nhiệm pháp lý, vai trò controller/processor, yêu cầu chuyển dữ liệu qua biên giới, quyền xóa, yêu cầu backup, legal hold và tiêu chuẩn chứng minh phụ thuộc khu vực, hợp đồng, dịch vụ và tính năng đã mua. Không tự suy một nhà cung cấp cụ thể hỗ trợ một chức năng chỉ vì chức năng đó tồn tại ở dịch vụ khác.

## 1. Provider copy là gì?

**Provider copy** là bản dữ liệu hoặc biểu diễn dữ liệu được lưu, truyền, nhân bản hoặc tạo dẫn xuất tại hạ tầng của nhà cung cấp dịch vụ hay một bên xử lý tiếp theo trong quá trình cung cấp Cloud/SaaS.

Ví dụ một doanh nghiệp dùng CRM SaaS để quản lý customer tickets. Khi upload ticket, một provider có thể có:

- Primary ticket record trong tenant database.
- Replicas phục vụ sẵn sàng cao.
- Search index chứa một phần nội dung ticket.
- Cache hoặc precomputed summaries.
- File attachments/object versions.
- Backup snapshots cho phục hồi.
- Diagnostic logs và error traces.
- Temporary export files.
- Support troubleshooting artifacts.
- Các bản sao phục vụ approved analytics hoặc AI features.
- Bản lưu tại approved subprocessors hay tích hợp.

Không khẳng định **mọi provider có tất cả các bản sao trên**. Danh sách này là những nơi phải điều tra trong **data map** theo dịch vụ, cấu hình và hợp đồng thực tế.

### 1.1. Provider copy không chỉ là cùng file có tên khác

Một search index, vector embedding, transcript, event audit hay hashed identifier có thể được tạo từ dữ liệu gốc, vẫn có khả năng liên kết subject và cần được đánh giá classification/retention.

### 1.2. Copies nội bộ và onward copies

Bản sao trong cùng provider account vẫn có thể thuộc vùng/lớp dịch vụ khác nhau. Bản sao tại external subprocessor hoặc tích hợp do khách hàng cấp quyền lại có **đường xử lý và nghĩa vụ riêng**.

### 1.3. Vì sao subject deletion khó hơn API delete

DELETE trên một primary object có thể gỡ nội dung khỏi active serving path, nhưng không tự xử lý immutable backup, archived diagnostics, message queue, export tải về hoặc recipient đã nhận dữ liệu trước đó.

### 1.4. Provider-managed không có nghĩa không có chủ

Nếu khách hàng không trực tiếp điều khiển internal replicas/backup, vẫn cần ghi trong contract/inventory **ai chịu trách nhiệm, điều kiện giữ, chính sách xóa, cách báo cáo và cách restore an toàn**.

## 2. Phân biệt những loại bản sao hay bị đánh đồng

| Loại | Mục đích phổ biến | Đặc tính | Rủi ro chính |
|---|---|---|---|
| **Primary** | Cung cấp chức năng SaaS | Dữ liệu chính đang phục vụ | IAM, tenancy, use beyond purpose |
| **Replica** | Khả dụng/đọc phân tán | Theo primary, có propagation lag | Stale reads sau revoke/delete |
| **Backup** | Khôi phục sau lỗi | Point-in-time, nhiều thế hệ | Lưu quá hạn, restore resurrection |
| **Snapshot** | Chụp trạng thái hệ thống | Có thể gồm raw và config | Clone/rollback vào môi trường mới |
| **Object version** | Versioning/rollback | Bản cũ còn sau overwrite/delete | Delete marker chưa xóa versions |
| **Cache** | Latency/throughput | Dễ bị tái nạp | TTL sai, stale data, local nodes |
| **Search index** | Search/ranking | Text/metadata/chunks | Nhầm index với primary |
| **Log/trace** | Operability/security | Trường tự do, nhiều sink | Raw payload, token, long retention |
| **Temp artifact** | ETL/export/process | Có thể chỉ vài phút | Crash/retry tạo orphan files |
| **Data warehouse** | Reporting/analytics | Derived/copy theo kỳ | Purpose creep, indirect inference |
| **AI/RAG copy** | Search/summarization/evaluation | Embeddings, prompts, outputs | Retrieval cross-tenant, provider retention |
| **Support capture** | Debug/escalation | Dump, screenshot, ticket | Người nhận mới và raw PII |
| **Subprocessor copy** | Phân công chức năng | Ngoài tenant admin boundary | Vị trí, disclosure, deletion assurance |
| **Customer-created export** | Download/BI/backup | Người tải sở hữu bản mới | Provider delete không thu hồi export |
| **DR environment** | Failover/recovery | Dữ liệu/config có thể cũ | Hồi sinh quyền và bản ghi đã xóa |

### 2.1. Replica không phải backup

Replica thường bắt kịp thay đổi của primary, kể cả sai sót/xóa nhầm; backup lưu trạng thái ở thời điểm khác để phục hồi. Cả hai đều có thể là bản sao nhạy cảm nhưng mục đích và xóa khác nhau.

### 2.2. Index/cache không phải nguồn duy nhất

Một provider có thể xóa primary record nhưng search index, cached preview, AI embedding hoặc object thumbnail cập nhật chậm. Cần hiểu dependency propagation và khả năng ngừng serving dữ liệu trái policy.

### 2.3. Logs không tự trở thành anonymous

Log chỉ chứa requestId có thể vẫn linkable với người dùng qua bảng đối chiếu. Log chứa full URL, headers, emails hoặc exception dump có thể nhạy cảm tương đương nội dung chính.

### 2.4. Export là một ranh giới quyền mới

Khi user xuất file CSV rồi lưu ở shared drive, đó không còn là bản sao mà provider primary-delete có thể tự quản toàn bộ. Data map và offboarding cần biết **ai tải, lưu ở đâu, cho purpose gì**.

## 3. Provider copy nằm ở đâu trong kiến trúc?

~~~mermaid
flowchart TD
    U["Authorized application user"] --> A["Customer application / policy gate"]
    A --> M["Minimize and classify before egress"]
    M --> G["Approved Cloud/SaaS API"]
    G --> P[("Provider primary store")]
    P --> R[("Replicas / HA")]
    P --> B[("Snapshots / backup / DR")]
    P --> C["Caches / indexes / derivatives"]
    P --> O["Operational logs / support tools"]
    C --> AI["Search / analytics / AI feature"]
    O --> S["Approved support / subprocessors"]
    AI --> S
    P --> E["Customer-approved integrations / exports"]
    R --> L["Lifecycle controls"]
    B --> L
    C --> L
    O --> L
    S --> L
    E --> X["Customer/onward-recipient lifecycle"]
    L --> V["Evidence and restore reconciliation"]
~~~

Sơ đồ mô tả các đường có thể có, **không xác nhận** một provider cụ thể thực hiện mọi nhánh. Khi lập data map thực tế, giữ cạnh đã xác minh và ghi UNKNOWN cho đường chưa rõ.

### 3.1. Bốn đường dữ liệu

1. **Input path:** Ứng dụng gửi dữ liệu đến provider.
2. **Serving path:** Provider lưu/đọc để phục vụ người dùng.
3. **Internal copy path:** Provider sao chép vì vận hành, recovery hoặc tính năng.
4. **Onward path:** Dữ liệu hoặc kết quả đi tới subprocessors, integrations, admins hoặc exports.

### 3.2. Mỗi đường cần purpose và actor

Một replica phục vụ availability khác một AI assistant phân tích ticket hay support engineer tải diagnostic archive. Chúng không thể tự chia sẻ một quyền “provider can use all data” vô hạn.

### 3.3. Data can cross boundaries silently

Một setting “region A” cho primary database không tự mô tả vị trí support access, billing data, control plane logs, CDN edges, subprocessors hay backups. Phải kiểm tra **từng dịch vụ, data category và data plane**.

## 4. Data inventory: không chỉ liệt kê tên nhà cung cấp

Một provider inventory tối thiểu có thể gồm:

| Trường | Câu hỏi |
|---|---|
| provider_ref/service/feature | Dịch vụ và tính năng nào xử lý dữ liệu? |
| customer_owner | Đội nào chịu trách nhiệm quan hệ vendor? |
| primary_data_categories | Contact, location, financial, documents, secrets...? |
| derivative_categories | Index, embedding, score, telemetry, output...? |
| purpose | Vì sao gửi và giữ mỗi loại? |
| relationship/roles | Khách hàng/provider/subprocessor làm gì? |
| resource_scope | Tenant, record, subject, department? |
| allowed_fields | Trường nào thật sự cần? |
| storage/copy types | Primary, replica, backup, cache, log, export...? |
| regions/locations | Các location và access zones đã xác minh? |
| recipients/subprocessors | Ai khác được nhận hoặc truy cập? |
| provider_support_access | Điều kiện hỗ trợ, role, audit? |
| encryption/key custody | Bảo vệ at rest/in transit, ai giữ key? |
| retention_anchor | Khi nào bắt đầu đếm thời hạn? |
| deletion_trigger | Xóa record, account closure, contract termination? |
| deletion_semantics | Logical, purge, backup expiry, crypto-erasure...? |
| hold/exception | Có preservation scope hoặc regulatory obligation? |
| evidence_source | Config, contract, API response, audit, assurance? |
| owner_review_due | Khi nào đánh giá lại? |
| unknowns | Những gì chưa có câu trả lời, cần owner? |

### 4.1. Inventory theo từng feature

Cùng một SaaS có thể cung cấp CRM core, BI dashboards, file attachment, AI summary và support diagnostics. Bật thêm feature có thể tạo copies/recipient mới. Ghi theo **feature và data flow**, không chỉ một dòng “SaaS X”.

### 4.2. Không coi một URL data-center là bằng chứng toàn bộ vị trí dữ liệu

Endpoint/API hostname có thể chỉ cho biết entrypoint, không nói rõ replica, backup, support telemetry hoặc external subprocessors ở đâu. Đọc authoritative configuration/contract đúng feature.

### 4.3. Unknown copy là trạng thái cần quản lý

Nếu provider không công bố vị trí diagnostic logs hoặc thời hạn residual backups, ghi **UNVERIFIED**, owner, câu hỏi và điều kiện sử dụng/tiếp tục. Không tự ghi “none” vì dashboard không có tab tương ứng.

## 5. Mục đích xử lý và minimization trước khi gửi

### 5.1. Tách approved use cases

Ví dụ hệ thống commerce dùng provider SaaS cho:
- Email notification.
- Customer support ticketing.
- Order analytics.
- Document storage.
- Fraud signal processing.

Mỗi use case có fields, retention, recipients và risk riêng; không gửi full CustomerEntity đến tất cả.

### 5.2. Ma trận necessity

| Data field | Email provider | Support SaaS | Analytics SaaS | Object storage |
|---|---|---|---|---|
| customerEmail | Chỉ kênh/địa chỉ cần gửi | Chỉ nếu workflow cần | Không mặc định | Không mặc định |
| customerPhone | Không | Có thể cần cho case được duyệt | Không | Không mặc định |
| shippingAddress | Không | Chỉ case giao hàng được phép | Synthetic/generalized nếu cần | Chỉ document purpose |
| orderStatus | Có thể dùng trong template | Có thể | Aggregate phù hợp | Không mặc định |
| productGroup | Không bắt buộc | Khi cần | Có thể cần | Không mặc định |
| paymentSecret | **Không gửi** | **Không gửi** | **Không gửi** | Không dùng làm document chung |
| opaqueCustomerRef | Khi cần correlation có scope | Có thể | Pseudonym nếu cần | Metadata được review |
| supportFreeText | Không | Nội dung đã được giảm theo case | Không | Theo document policy |
| marketingConsent | Chỉ mục đích liên quan | Không mặc định | Chỉ khi approved | Không mặc định |

Đây là ví dụ hướng dẫn, không khẳng định bất kỳ field nào luôn được phép chuyển cho provider trong thực tế.

### 5.3. Source-side minimization

Một API integration phục vụ email delivery chỉ cần approved recipient và template parameters. Không gửi customerOrderHistory, full shippingAddress hoặc auth token của khách chỉ vì SDK cho truyền arbitrary JSON.

### 5.4. Synthetic thay raw khi thử nghiệm

Khi test một vendor integration, dùng fake recipients/IDs, sandbox API, synthetic attachments và mock response. Một vendor sandbox không mặc định an toàn cho raw production data.

### 5.5. Data sharing là action riêng

Một ứng dụng có quyền đọc raw order trong hệ thống nội bộ không tự được phép đẩy raw order sang third-party analytics. Chuyển ra provider là **một trust/recipient boundary**, phải được phê duyệt riêng.

## 6. Classification và propagation của nhãn

### 6.1. Nhãn đi theo nội dung, không theo tên bucket

Các loại minh họa:

~~~yaml
field_policy:
  orderStatus:
    sensitivity: INTERNAL
  customerEmail:
    sensitivity: RESTRICTED_PERSONAL
  shippingAddress:
    sensitivity: RESTRICTED_PERSONAL
  paymentSecret:
    sensitivity: SECRET
    egress_action: OMIT
  supportNote:
    sensitivity: UNSTRUCTURED_REVIEW
~~~

Không suy rằng một field trở nên PUBLIC vì được lưu trong container có tên shared-public hoặc vì provider đã mã hóa.

### 6.2. Derived data cũng cần review

Một analytics score, embedding, search snippet hoặc masked identifier có thể liên kết với subject. Sau biến đổi có thể cần phân loại lại output theo rủi ro thực, nhưng không tự miễn tất cả obligations.

### 6.3. Field label, object label, copy label

Nếu một support ticket gồm status thông thường và attachment chứa dữ liệu highly restricted, nhãn tổng thể, quyền file và nơi backup có thể phải theo phần nhạy cảm nhất hoặc tách representation. Không lấy label thấp nhất.

### 6.4. Provider metadata có thể là dữ liệu cá nhân

Object key, URL, file name, tags, audit fields, user references, billing/support notes có thể lộ thông tin ngay cả khi nội dung file đã mã hóa. Giảm cả **metadata và log fields**.

### 6.5. Unknown/new fields

Khi API schema thay đổi, generic serializer có thể tự gửi field mới. Dùng allowlist và schema drift gate: unknown field bị **reject/review**, không tự xuất sang vendor.

## 7. Trust boundary và shared responsibility

### 7.1. Trách nhiệm có thể được chia theo loại dịch vụ

Trong SaaS, provider thường vận hành nhiều lớp ứng dụng/hạ tầng; khách hàng quản lý cấu hình tenant, người dùng, dữ liệu nhập, integrations và quyền sử dụng. Trong IaaS/PaaS sự phân chia khác. **Ma trận thực tế phải lấy từ hợp đồng/tài liệu đúng dịch vụ**, không áp một sơ đồ trách nhiệm cho mọi provider.

### 7.2. Customer controls thường gặp

- Chỉ gửi dữ liệu được phép.
- Gắn tenant/resource/purpose và access conditions.
- Quản lý user/role, OAuth scopes, secrets và API tokens.
- Cấu hình export, retention, backup/tính năng khi có hỗ trợ.
- Quy định data subject request và offboarding.
- Theo dõi user-created integrations, files và client copies.
- Kiểm tra/audit các quyền admin thuộc tổ chức.

### 7.3. Provider controls cần xác minh

- Data center/replication/recovery architecture.
- Internal access và support procedures.
- Backup/snapshot policy và restoration.
- Subprocessor oversight.
- Encryption/key custody.
- Incident notification và investigation support.
- Retention/deletion semantics.
- Evidence, assurance/audit reports và change notices.

### 7.4. Không đánh đồng không truy cập được với đã xóa

Khi khách hàng không thể trực tiếp query provider internal backups, việc không thấy record không chứng minh bytes biến mất. Cần contract obligations, API/console semantics, assurance và phân biệt những gì **observed** với **provider-attested**.

## 8. Provider role, hợp đồng và phạm vi nghĩa vụ

### 8.1. Vai trò xử lý phải xét theo activity

Một vendor có thể xử lý customer content để cung cấp dịch vụ, đồng thời xử lý một số account/billing/security metadata theo mục đích riêng. Vai trò và nghĩa vụ có thể khác theo activity/jurisdiction/contract. Không mặc định một nhãn controller/processor áp cho mọi dữ liệu.

### 8.2. Nội dung hợp đồng cần làm rõ

| Nhóm điều khoản | Câu hỏi |
|---|---|
| Purpose/instructions | Provider được dùng dữ liệu để làm gì? |
| Data categories | Những field/record nào thuộc scope? |
| Data location/transfers | Primary, backups, support và subprocessor có thể ở đâu? |
| Subprocessor governance | Ai, khi nào thay đổi, quy trình phản đối/thông báo? |
| Access and confidentiality | Nhân sự provider nào được truy cập, lý do và kiểm toán? |
| Security controls | Mã hóa, tenant isolation, incident handling, testing? |
| Retention | Active, deleted, archived, backup copies được giữ theo rule nào? |
| Deletion/return | Xóa/trả khi request, termination, legal hold và chứng cứ? |
| AI/analytics secondary use | Có sử dụng dữ liệu cho training, eval hoặc improvement không, theo điều kiện nào? |
| Incident | Khi nào thông báo, những dữ kiện/copy/recipient nào được báo? |
| Audit/assurance | Có tài liệu, chứng nhận hoặc audit support nào? |
| Exit/portability | Export format, completeness, deadline, residual deletion? |
| Legal requests | Khi nhận yêu cầu tiếp cận từ cơ quan có thẩm quyền, xử lý/notice thế nào theo luật? |
| Backups/DR | Recovery copies và restore có áp dụng restrictions không? |

### 8.3. Không “lấy một chứng chỉ” làm bằng chứng cho mọi điểm

Một chứng nhận/assurance report có thể hữu ích nhưng phải kiểm tra **scope, service, region, period, exceptions**. Không thay bằng chứng rằng feature X không tạo secondary copies, hoặc một deletion request đã hoàn tất.

### 8.4. Điều khoản mơ hồ phải thành câu hỏi vận hành

Câu “data deleted in accordance with policy” không nói policy nào, tính từ thời điểm nào, áp cho backups nào, ngoại lệ nào, phương pháp xác minh nào. Ghi rõ gaps và yêu cầu provider làm sáng tỏ bằng tài liệu có hiệu lực.

## 9. Subprocessors, onward transfers và integrations

### 9.1. Chuỗi recipient

~~~mermaid
flowchart LR
    C["Customer application"] --> P["Main SaaS provider"]
    P --> S["Approved subprocessor"]
    S --> T["Further approved service, if applicable"]
    C --> I["Customer-installed integration"]
    P --> A["Provider support / diagnostics"]
    I --> E["External recipient/export"]
~~~

Các nhánh phải được xác minh theo feature; không suy subprocessor nào có quyền nhận mọi customer data.

### 9.2. Subprocessor không đồng nghĩa integration do khách hàng cài

Subprocessor có thể do provider dùng để cung cấp dịch vụ. Một app marketplace được admin khách hàng kết nối có thể là **recipient độc lập** do khách hàng lựa chọn, với scope/hợp đồng khác. Data flow inventory nên phân biệt.

### 9.3. Cần giới hạn onward sharing

- Chỉ subprocessors phục vụ purpose được phê duyệt.
- Data categories tối thiểu cho từng provider.
- Điều kiện khu vực/transfer, access và security.
- Có quy trình thông báo/đánh giá provider change.
- Có khả năng chấm dứt hoặc đổi cấu hình nếu risk vượt ngưỡng.
- Xóa/retention nghĩa vụ được chuyển tiếp theo chuỗi đúng phạm vi.

### 9.4. Marketplace scopes nguy hiểm

Một app xin quyền đọc toàn bộ contacts, files và audit logs để chỉ hiển thị một widget có thể vượt necessity. Cần review OAuth scopes, recipient, token lifetime, actual endpoints và access history.

### 9.5. “Provider không bán dữ liệu” không đủ

Một cam kết không bán dữ liệu có thể không trả lời việc dữ liệu được dùng cho product improvement, AI features, troubleshooting, support, telemetry hoặc third-party processing theo điều kiện nào. Đánh giá từng mục đích.

## 10. Data residency, replication và remote access

### 10.1. Data residency là câu hỏi nhiều chiều

Phân biệt:
- **Storage location:** raw bytes nằm ở data centers/regions nào?
- **Processing location:** workloads xử lý ở đâu?
- **Access location:** người vận hành/support từ đâu có thể truy cập?
- **Transfer route:** dữ liệu truyền qua hệ thống/bên nhận nào?
- **Backup/DR location:** snapshots và recovery regions ở đâu?
- **Metadata location:** control plane, billing, logs, telemetry được lưu ở đâu?

### 10.2. Region pinning không tự áp cho mọi dữ liệu

Một tenant có primary database region A nhưng support logs, CDN edge, backup hoặc feature AI có thể có quy tắc khác. Chỉ kết luận từ **service-specific docs/config/contract** đã kiểm chứng.

### 10.3. Multi-region HA/DR

Replication nhằm phục hồi/sẵn sàng; cần biết:
- Region pair và allowed movement.
- Replication lag và consistency.
- Khi failover, actor/access policy có còn hiệu lực?
- Dữ liệu đã xóa có được replay từ snapshot cũ?
- Regional backups/restore retention.
- Dữ liệu vùng đặc biệt cần geo-fencing hay approval riêng?

### 10.4. Remote support không nhất thiết là physical move

Một support engineer truy cập từ vùng khác có thể không chuyển primary storage, nhưng vẫn là một **data access/processing boundary** cần đánh giá theo chính sách áp dụng.

### 10.5. Egress network path không thể thay bằng một checkbox

Nếu ứng dụng chuyển attachments qua external scanning/transcoding service, dữ liệu có thể được processing ngoài region chính. Xác minh end-to-end path, không chỉ region của object storage gốc.

## 11. Feature-specific provider copies: search, preview, cache và index

### 11.1. Một tính năng SaaS có thể làm tăng số representations

Upload một support document có thể kích hoạt:
- Thumbnail/preview rendering.
- Search indexing và snippets.
- OCR/transcription.
- Translation hoặc content classification.
- Data loss prevention scan.
- Caching cho download/view.
- Content delivery network.
- Async processing queue.
- AI summarization hoặc retrieval.

Mỗi representation cần xác định có được **tạo, giữ, chuyển và xóa** theo scope hay không; không mặc định dịch vụ nào cũng có tất cả.

### 11.2. Preview có thể có data nguyên gốc

Một thumbnail đã mask trên UI không chứng minh source file, PDF text layer, original image EXIF hoặc OCR output đã được sanitize. Xử lý **file content, hidden layers và metadata** nếu provider feature cho phép hoặc có thể xuất.

### 11.3. Search index là nơi queryable

Nếu user xóa một support ticket nhưng search snippet cache vẫn trả dòng chứa customer phone, logical deletion chưa được thực thi ở tất cả serving paths. Cần chỉ rõ **index update lag, crawler/reindex behavior và quyền xem search results**.

### 11.4. Client-side/CDN caches

Provider purge cache trung tâm không thể thu hồi chắc chắn screenshots, downloads, browser offline caches hoặc CDN của một bên khác. Báo rõ distinction between **provider-controlled assets** và **recipient-controlled copies**.

### 11.5. Dẫn xuất cần nhãn theo nội dung

Translation, OCR hay summary không tự tạo anonymous output. Nếu dịch đoạn hợp đồng riêng tư, văn bản dịch vẫn thuộc mục đích và classification của nội dung cần bảo vệ.

### 11.6. Feature toggle và copy creation

Khi bật indexing, AI assistant hoặc data export, review data flow theo feature. “Tính năng miễn phí trong gói” không có nghĩa không tạo processing purpose hoặc retention mới.

## 12. Provider support, diagnostic dumps và incident artifacts

### 12.1. Nhân viên hỗ trợ có thể là recipient

Một support workflow có thể cho phép provider staff xem metadata, config, logs hoặc customer content. Cần phân biệt **support access technical capability** với quyền được cấp theo hợp đồng và một support case cụ thể.

### 12.2. Support ticket và attachments

Khách hàng có thể vô tình đính kèm:
- Production database dump.
- Error trace có Authorization header.
- Screenshot có email/phone.
- Customer ID list.
- Private keys hoặc token trong config.
- Sensitive invoice/medical record.

Tốt nhất giảm dữ liệu ngay trước khi gửi: synthetic reproduction, sanitized screenshot, safe error code, minimal query trace và masked/replaced values phù hợp.

### 12.3. Diagnostic capture là bản sao có vòng đời riêng

Nếu provider tạo crash dump hoặc log bundle để xử lý ticket, cần hỏi:
- Ai được xem?
- Trong bao lâu?
- Có quyền export hoặc subprocessor không?
- Có sao chép vào support CRM/issue tracker không?
- Ticket đóng có trigger cleanup không?
- Incident preservation hoặc legal hold có áp không?

### 12.4. Break-glass/support access

Một số provider hỗ trợ customer approval, just-in-time access hoặc customer lockbox. Không giả định tính năng luôn có; kiểm tra gói dịch vụ và cấu hình. Nếu có, áp **time-bound, case-scoped, logged access**, review sau phiên.

### 12.5. Screenshot không “an toàn” vì đã che trên giao diện

Che bằng hình chữ nhật có thể để lại text layer trong PDF, dữ liệu ở thumbnail, browser console hoặc original file. Cần redaction thật với format-aware verification hoặc tạo dữ liệu synthetic.

### 12.6. Support case đóng không phải backup deletion

Sau khi đóng ticket, data vẫn có thể có retention chính đáng cho support history hoặc incident. Trách nhiệm và hạn phải rõ; không hứa mọi byte được xóa ngay nếu provider không hỗ trợ.

## 13. Telemetry, logs, audit và operational copies

### 13.1. Ghi log là tạo bản sao mới

Một provider SaaS có thể thu:
- API access logs.
- Sign-in/security audit.
- Application error logs.
- Query logs.
- Tracing spans và attributes.
- Feature telemetry.
- Abuse/fraud signals.
- Billing/usage metadata.
- Support diagnostics.
- Distributed message traces.

Mỗi category có purpose, data fields và retention khác nhau; không gom mọi thứ thành “provider logs”.

### 13.2. Raw payload là rủi ro lớn

Nếu customer SDK gửi full CustomerEntity, collector có thể log request body, lỗi validation có thể in rejectedValue, và retry queue có thể giữ raw JSON. **Giảm payload trước egress**, cấu hình safe logging, không chỉ tin provider index TTL.

### 13.3. Data classification của telemetry

OrderRef, IP address, URL path, search query, user-agent kết hợp, session IDs và billing references có thể linkable; không tự dán INTERNAL_PUBLIC cho toàn usage logs.

### 13.4. Provider logs vs customer tenant audit

Một SaaS có thể cho khách hàng tải audit events qua API, nhưng internal provider operations logs là kho khác. Việc customer xóa audit event trong tenant không nói gì về internal backups của provider.

### 13.5. SIEM/observability integrations

Nếu SaaS forward logs sang SIEM do khách hàng hoặc một vendor thứ ba quản lý, đây là **onward copy** với quyền, region, retention và deletion riêng. Stop forwarding không xóa các events đã gửi trước.

### 13.6. Retention theo nhãn và purpose

Diagnostic debug raw thông thường không nên giữ theo cùng mục đích với security evidence tối thiểu. Nếu có legal hold, bảo toàn **scoped evidence**, không tự kéo dài toàn bộ raw log store.

## 14. Export, webhooks, SDKs và customer-installed integrations

### 14.1. Provider-generated export

Một SaaS có thể sinh CSV, Excel, PDF, JSON snapshot, database backup hoặc download link. Cần theo dõi:
- Ai yêu cầu và mục đích?
- Fields/rows/tenants nào?
- File được lưu trong hệ thống provider bao lâu?
- Link có quyền tải và hạn sử dụng nào?
- File có replicas/versions không?
- Ai đã tải về hoặc chia sẻ tiếp?
- Có download logs và audit?

### 14.2. Export không tự giữ nhãn

CSV có thể mất data classification metadata từ database; một file email list được tải về desktop vẫn nhạy cảm. Cần labels/access tương ứng hoặc giảm dữ liệu trước export.

### 14.3. Webhooks là push copies

Một provider phát webhook chứa full record có thể đưa data đến endpoint bên nhận; retry queue và DLQ lưu payload. Thiết kế event theo **minimal reference**, không mặc định gửi toàn đối tượng.

### 14.4. SDK instrumentation

SDK cloud/SaaS có thể thu diagnostics hoặc tự động attach user context. Review default capture settings, body capture, cookies, IP, device IDs, screenshots/session replay và external exporter trước khi bật trên production.

### 14.5. OAuth grants và scopes

Một integration có quyền read-all-contacts hoặc export-all-orders có thể nhân dữ liệu quá mức. Dùng minimum scopes, time-bounded credentials và approval theo tenant/action. **Provider supportability không thay application authorization**.

### 14.6. Hủy integration không thu hồi export đã tải

Revoke OAuth token ngăn truy xuất mới nhưng không chắc xóa bản CSV hoặc cache đã được bên thứ ba tải. Cần data flow/contract và deletion requests cho người nhận trong phạm vi.

## 15. AI features, model providers và derived copies

### 15.1. Khi dùng AI trong SaaS

Tính năng có thể tạo:
- Prompts và conversation context.
- Retrieved documents/chunks.
- Embeddings/vector indexes.
- Model completions và summaries.
- Tool call arguments/responses.
- Evaluation/feedback artifacts.
- Caches và telemetry.
- User-facing generated files.

Không khẳng định mặc định nhà cung cấp dùng customer data để training; điều đó phải **xác minh theo sản phẩm, gói, cấu hình và hợp đồng**.

### 15.2. Provider copy khác model memorization

Một stored prompt trong logging/cache là bản sao rõ ràng của dữ liệu. Model memorization là nguy cơ thông tin được biểu diễn trong parameters sau training, với cơ chế và remediation khác. Xóa prompt log không tự chứng minh dữ liệu đã biến mất khỏi model weights nếu đã được dùng để train.

### 15.3. Training/evaluation permission là purpose riêng

Dữ liệu được upload để trả lời ticket không tự được phép dùng để huấn luyện, benchmark hoặc product improvement. Xác định permissible uses, opt-in/out options có hiệu lực và lineage phù hợp.

### 15.4. Embeddings không tự anonymous

Vector embeddings có thể giữ thông tin ngữ nghĩa hoặc khả năng membership/linkage. Gắn classification theo source/context và yêu cầu deletion/reindex/restore đúng scope.

### 15.5. RAG deletion

Nếu source document bị xóa hoặc restrict, cần xác định:
- Vector index document/chunks được loại khi nào.
- Retrieval caches còn chứa gì.
- Generated summaries/completions đã lưu ở đâu.
- Provider logs/feedback copies có quan hệ thế nào.
- User còn được đọc output cũ không.
- Backup restore có rehydrate chunks cũ không.

### 15.6. AI output là onward disclosure

Ngay cả khi backend giữ dữ liệu đúng, model có thể tạo câu trả lời chứa raw contact, internal file path hay secret. Áp **current actor/record/purpose/output permission** trước trả hoặc gửi tool. Không dựa hoàn toàn vào một prompt “đừng tiết lộ”.

## 16. Analytics, warehouse và data-derived provider copies

### 16.1. BI feature có thể sao chép hơn ta tưởng

- Scheduled ETL/ELT.
- Materialized views.
- Query result cache.
- Extracted datasets.
- Dashboard snapshot/email.
- User-generated reports.
- ML feature store/score.
- Temporary join tables.
- Third-party data connectors.

### 16.2. Giảm dữ liệu trước warehouse

Nếu nhu cầu là đếm đơn theo sản phẩm, cân nhắc aggregate/projection source-side thay vì tải toàn CustomerEntity, shipping address và support notes sang BI.

### 16.3. Aggregate không tự anonymous

Một thống kê với một contributor hoặc filtered group nhỏ có thể cho phép inference. Cần disclosure review, contribution bounds, query restrictions và recipient policy, không chỉ “không có cột email”.

### 16.4. Purpose changes

Dataset ban đầu dành cho sales analytics được dùng lại cho AI training hoặc product behavior profiling là **purpose mới**; phải review/authorization tương ứng, không vì dữ liệu đã có sẵn ở provider mà được dùng tùy ý.

### 16.5. Retention của derived reports

Một dashboard export CSV hoặc PDF có thể tiếp tục tồn tại sau khi source table bị xóa. Phải đánh giá derived content có còn liên kết với subject và cần lifecycle riêng hay không.

### 16.6. Materialized state và restore

Nếu job khôi phục report từ historical warehouse snapshots, có thể hồi sinh record đã bị xóa. Cần version/tombstone/current restriction reconciliation trong pipeline.

## 17. Encryption at rest, in transit và giới hạn của mã hóa

### 17.1. Encryption bảo vệ điều gì?

- TLS giúp bảo vệ kết nối giữa components theo cấu hình phù hợp.
- Encryption at rest giúp giảm rủi ro khi storage media/snapshot bị truy cập trái phép.
- Application/field-level encryption có thể giới hạn người xem plaintext.
- Envelope encryption/KMS có thể tách quản lý key khỏi data store.

**Mã hóa không tự giới hạn purpose, retention hoặc quyền dùng plaintext** khi service/provider đã có khả năng giải mã.

### 17.2. Bản sao trước và sau khi giải mã

Một encrypted object có thể được giải mã để indexing, thumbnail generation, search, AI hoặc support. Các derived plaintext copies cần kiểm kê/kiểm soát riêng.

### 17.3. Key custody quan trọng

Một CMK do khách hàng quản lý khác với provider-managed key về phân quyền, thu hồi và audit. Nhưng CMK/BYOK không tự loại bỏ provider copies nếu provider đã xử lý/ghi plaintext hoặc snapshots chứa derived data.

### 17.4. Key rotation và deletion

Rotate key có thể chỉ đổi key bảo vệ trong tương lai hoặc rewrap; không tự thực hiện record deletion. Crypto-erasure có thể hỗ trợ làm dữ liệu không giải mã được **nếu toàn bộ bản phù hợp được mã hóa dưới keys bị hủy và không còn plaintext/key copies**, cần có evidence.

### 17.5. Encryption không ngăn support misuse khi đã có quyền

Nếu support tool có quyền đọc plaintext hợp lệ, encryption at rest không ngăn hành vi đọc sai purpose. Cần scope, JIT, audit và provider governance.

### 17.6. Transport encryption không thay recipient authorization

Một TLS connection tới endpoint sai vẫn là truyền dữ liệu bảo mật tới người không có quyền. Kiểm tra allowlisted destination và content minimization.

## 18. BYOK, CMK, HYOK và key lifecycle

### 18.1. Những thuật ngữ có thể gặp

- **Provider-managed key:** Provider chịu trách nhiệm quản lý key theo mô hình dịch vụ.
- **Customer-managed key (CMK):** Khách hàng điều khiển một phần key policy/lifecycle.
- **Bring your own key (BYOK):** Khách hàng cung cấp key trong phạm vi dịch vụ hỗ trợ.
- **Hold your own key (HYOK):** Mô hình giữ key bên ngoài một số ranh giới provider, nếu thực sự được dịch vụ hỗ trợ.

Các nhãn marketing có thể không phản ánh cùng semantics ở mọi sản phẩm. Phải xem key path và services được áp dụng.

### 18.2. Câu hỏi cần kiểm chứng

1. Dữ liệu và copy types nào được mã hóa dưới key nào?
2. Search, cache, thumbnail, log, analytics, AI outputs có cùng key scope không?
3. Khi revoke key, những chức năng nào ngừng phục vụ?
4. Provider internal backups/replicas có thể giải mã bằng key khác không?
5. Key rotation/recovery có tạo bản key cũ ở đâu?
6. Ai có quyền change policy, decrypt, grant và re-enable?
7. Key deletion có waiting period/recovery window không?
8. Có evidence phục vụ audit mà không lộ key material không?

### 18.3. Không dùng crypto-shred thay retention policy

Hủy key có thể khiến data chính không giải mã được nhưng vẫn còn derived plaintext exports, thumbnails hoặc provider support logs. Cần deletion inventory và kiểm tra từng representation.

### 18.4. Tránh tự phá nghĩa vụ preservation

Không tự hủy encryption key của evidence đang có legal hold hoặc backup phải bảo toàn; cần approved lifecycle và owner để xử lý conflict.

## 19. IAM, workload identity và privileged provider access

### 19.1. Principal classes

- Customer end users.
- Customer tenant administrators.
- Customer service accounts/integration workloads.
- Provider application services.
- Provider operations/support personnel.
- Subprocessors.
- External auditors/investigators theo authority.
- Customer-installed marketplace applications.

Một role ADMIN trong SaaS không tự cho quyền xem raw của mọi tenant hoặc biết provider internal keys, và provider infrastructure role không tự phải có quyền READ_CONTENT.

### 19.2. Least privilege

Áp theo **actor–resource–action–purpose–environment–duration**:
- Hạn chế OAuth/API scopes.
- Role tách VIEW, EXPORT, DELETE, SHARE, SUPPORT_ACCESS.
- Tenant/department/case scoping khi sản phẩm hỗ trợ.
- JIT/time-bound support access.
- Audit of privileged reads/exports.
- Service identities riêng cho production và test.

### 19.3. Admin console cũng là data path

Khi admin tải hàng nghìn customer records qua console, đó là export copy. Authentication mạnh không thay justification/approval cho bulk disclosure.

### 19.4. Support/developer identity separation

Không dùng production support token để test ở staging; không gửi active credentials vào support case. Rotation/revoke khi rò và đánh giá tác động trên provider access logs.

### 19.5. Provider internal access: giới hạn khả năng quan sát

Customer có thể chỉ xem phần audit mà provider expose. Với internal workforce access, cần **contract/assurance, access governance và incident support**; không giả định khách hàng có full raw audit logs của mọi thao tác nội bộ.

### 19.6. Khóa account khác xóa dữ liệu

Disable user và revoke token có thể chặn future reads nhưng không xóa files, exports, backups hoặc provider copies. IAM và data lifecycle là hai control bổ sung.

## 20. Tenant isolation và data commingling

### 20.1. Multi-tenant architecture không tự an toàn

Một provider có thể chia sẻ hạ tầng giữa nhiều tenants. Isolation có thể dựa trên application ACL, logical partition, encryption contexts hoặc physical separation tùy dịch vụ. Cần xác minh effective controls, không mặc định tất cả dữ liệu tách vật lý.

### 20.2. Cross-tenant copy risks

- Shared cache key thiếu tenant scope.
- Search result lẫn tài liệu.
- Analytics query thiếu tenant filter.
- Support admin export sai account.
- Backup restore sai project/tenant.
- AI retrieval index bỏ filter.
- Object storage policy sai prefix.
- Shared monitoring dashboard chứa identifiers khác tenant.

### 20.3. Tenant ID từ client không phải bằng chứng

Một client tự truyền tenantRef=OTHER_TENANT không tạo quyền. Backend phải bind principal/tenant mapping qua authenticated context và current authorization.

### 20.4. Resource existence leakage

Ngay cả khi provider trả 403, một error message có thể lộ document title/owner. Test error/denial, search autocomplete, exports và citations, không chỉ primary read API.

### 20.5. Cross-region và cross-account copies

Cross-account backup sharing hoặc shared analytics project có thể tạo bản sao ngoài boundary của tenant chủ. Governance phải theo **account, project, region, resource, recipient**.

### 20.6. Positive tests

Không chỉ kiểm tra tenant A bị chặn tenant B; user hợp lệ thuộc tenant A vẫn phải đọc đúng tối thiểu, tránh policy làm hỏng business workload mà không cải thiện bảo vệ thực.

## 21. Dev/test/staging copies trong Cloud và SaaS

### 21.1. Sandbox không tự khác production về dữ liệu

Một tenant sandbox có thể được seed bằng production clone. Dữ liệu vẫn cần classification, purpose, permissions, retention và cleanup. Test có thể có IAM rộng và external integrations vô tình đang bật.

### 21.2. Synthetic-first

Với contract/integration/performance tests, ưu tiên synthetic customers/orders/tickets và fake attachments. Nếu cần production-derived sample để tái hiện bug, phải có scope/approval, trusted transformation và isolation.

### 21.3. Sandbox cần chặn side effects

- Không gửi email/SMS tới khách thật.
- Không chạy payment/refund live.
- Không gọi production CRM/webhook.
- Không bật CDC đẩy data quay lại production.
- Không cho test accounts reuse production credentials.
- Không tự mở public files hoặc broad shared links.

### 21.4. Backup của sandbox vẫn là bản sao

Nếu import production-derived data vào test provider, provider có thể backup/log/cache nó giống một tenant khác. Cần xem bản copy của môi trường test có lifecycle riêng; không chỉ xóa dataset hiện tại.

### 21.5. Test logs và CI

SDK/CI logs có thể giữ original payloads khi integration test fail. Dùng synthetic markers và hạn chế raw debugging; đừng thử DLP bằng actual customer data.

### 21.6. Khi offboard test tenant

Xóa resources, secrets, jobs, logs, generated exports và backups theo provider semantics; báo rõ unverified copies nếu provider không hỗ trợ self-service inspection.

## 22. Đánh giá rủi ro provider copy theo data class

### 22.1. Mô hình risk dimensions

Một đánh giá có thể xét:

~~~text
data sensitivity and linkability
volume and concentration
purpose necessity
number and type of copies
number of recipients/subprocessors
privileged access scope
geographic and legal boundaries
retention and delete capability
backup/restore semantics
incident history and controls
verifiability and contractual assurance
impact if leaked
~~~

Không chọn một risk score tùy ý làm luật; định nghĩa trọng số/thang và owner review dựa trên hệ thống thật.

### 22.2. High-sensitivity examples

- Secrets/passwords/payment credentials: thường **không đưa vào vendor payload/log** trừ use case rất chuyên biệt có thẩm quyền và controls nghiêm.
- Identity/contact/location: gửi tối thiểu theo action/recipient.
- Employee/customer health information: review chặt purpose và access/retention.
- Support free-text/uploads: kiểm tra hidden personal information.
- Aggregates/embeddings: đánh giá inference/linkability, không tự anonymous.

### 22.3. Scope của disclosure event

Đánh giá một vendor có thể có internal backups nhưng ciphertext hợp lệ; risk khác việc support admin có quyền export plaintext. **Bản sao và quyền truy cập** cùng quan trọng.

### 22.4. Risk acceptance cần kết quả cụ thể

Nếu provider không hỗ trợ record-level purge trong immutable backups, có thể có approved residual retention + restriction + restore reconciliation. Nếu yêu cầu nghiệp vụ không cho phép residual như vậy, cần đổi kiến trúc hoặc vendor, không tự sửa báo cáo thành “deleted”.

### 22.5. Review triggers

Tái đánh giá khi đổi provider/region, bật AI feature, thêm subprocessor, nâng quyền integration, thay encryption/backup, tăng data category, đổi retention/contract, phát hiện incident hoặc thay processing purpose.

## 23. Backups, replicas và recovery copies do provider quản lý

### 23.1. Vì sao phải xét riêng?

Cloud/SaaS provider có thể tạo backup và replicas để đáp ứng availability, disaster recovery, khả năng khôi phục dữ liệu hoặc nghĩa vụ vận hành. Khách hàng không phải luôn có quyền cấu hình/xem từng bản.

### 23.2. Những câu hỏi tối thiểu

1. Primary và backup có cùng region/residency không?
2. Có bao nhiêu loại snapshot/incremental logs?
3. Backup có mã hóa, key scope và quyền restore ra sao?
4. Retention áp theo time, version, contract hay account deletion?
5. Có granular record delete trong backup không?
6. Backup immutable/WORM hoặc legal preservation có ảnh hưởng thế nào?
7. Provider có hỗ trợ xác minh deletion/expiry ở mức nào?
8. Sau restore, làm sao áp lại current revocations/deletions?
9. Có shared/third-party DR service nào tiếp tục giữ data?
10. Khi hợp đồng chấm dứt, còn residual backup window nào?

### 23.3. Replication consistency khác deletion proof

Một replica trả ACK sau update có thể tăng độ chắc chắn propagation trong cluster, nhưng không nói backup snapshots đã xóa vật lý. Replica lag có thể tạo stale read sau revoke.

### 23.4. Restore phải qua gate

Không mở read access trực tiếp từ old snapshot. Snapshot có thể chứa customer record bị xóa, old OAuth token hoặc role trước khi quyền bị thu hồi.

### 23.5. Backup encryption cần hiểu key

Có thể key của backup khác key primary hoặc có recovery key; một hành động revoke customer key không tự đảm bảo backup trở nên không thể giải mã. Hỏi key coverage và restore process thực.

### 23.6. Versioning không phải retained forever có quyền

Nếu một object có version history, old version vẫn là data asset. Provider hỗ trợ lifecycle rules có thể quản version expiry; cần xác minh **delete marker, noncurrent versions, replication và legal holds** theo sản phẩm.

## 24. Temporary copies, export staging và hidden lifecycle

### 24.1. Bản sao không tồn tại lâu vẫn quan trọng

Một job export có thể ghi file tạm trong object storage vài phút; nếu job crash, artifact có thể còn. Một media transcoding job có thể tạo thumbnail, OCR output hoặc temporary stream chunks.

### 24.2. Những trạng thái thất bại

- Worker chết sau khi ghi raw temp nhưng trước cleanup.
- Retry tạo hai bản export.
- Download URL hết hạn nhưng object chưa xóa.
- Message vào DLQ còn raw payload.
- Temp file bị snapshot/backup.
- Operator chụp screenshot debugging.
- Test pipeline tải raw về CI artifacts.
- Old object version không còn trong UI nhưng vẫn lưu.

### 24.3. Quy định cho temp copies

~~~text
copy_asset_reference
source_job_and_purpose
input_data_label
creation_time
temporary_storage_region
intended_recipient
expiry_or_cleanup_event
cleanup_owner
fallback_on_worker_failure
backup_or_versioning_scope
verification_method
~~~

### 24.4. TTL không là tất cả

Nếu signed URL còn hợp lệ hoặc worker refill file sau expiry, có thể tiếp tục serving. TTL hỗ trợ giới hạn rủi ro nhưng không thay use authorization và job lifecycle.

### 24.5. Hidden copy không đồng nghĩa được phép bỏ qua

Nếu provider không expose internal temp storage, ghi rõ trong inventory/contract assurance và hỏi về automatic cleanup, failed jobs và support handling. Không tự đoán time-to-purge.

### 24.6. Không tạo raw artifacts để debug rủi ro copy

Dùng synthetic reproduction hoặc minimal sanitized payload. Nếu cần real evidence theo authority, lưu ở protected case store với access/retention cụ thể.

## 25. Retention anchors cho provider copies

### 25.1. “Giữ 30 ngày” bắt đầu từ đâu?

Các mốc khác nhau có thể là:
- Lúc upload/record creation.
- Lúc last update.
- Lúc record được soft delete.
- Lúc user xóa khỏi recycle bin.
- Lúc account termination.
- Lúc provider nhận deletion request.
- Lúc backup snapshot được tạo.
- Lúc legal hold được release.
- Lúc support ticket đóng.

Không dùng con số retention khi chưa biết **anchor, scope và exception**.

### 25.2. Retention classes theo mục đích

Ví dụ minh họa, không phải lịch giữ pháp lý:

| Copy category | Time anchor minh họa | Trigger kết thúc | Phải xác minh |
|---|---|---|---|
| Active SaaS content | Resource lifecycle | Approved delete/termination | Serving + indexes/caches |
| Soft-deleted record | Deletion request | Recycle window expires | Không còn dùng ngoài quyền |
| Operational cache | Entry creation/source version | TTL/revoke/update | Stale refill, local copies |
| Support diagnostic | Support case + approval | Case close/review | Ticket attachments, logging |
| Security audit | Event time | Approved evidence retention | Scoped holds, IAM |
| AI prompt/completion | Request/purpose event | Policy deadline/deletion | Provider log/cache, feedback |
| Export staging file | Export job completion | Download/expiry cleanup | File/object versions |
| Backup snapshot | Snapshot time | Backup retention policy | Restore reconciliation |
| Customer-created export | Recipient's processing lifecycle | Separate owner trigger | Outside provider control |

### 25.3. Một copy có thể có nhiều nghĩa vụ

Một support ticket có live use kết thúc nhưng một subset của audit metadata vẫn được giữ cho security investigation. Tách **raw content, operational history, minimal audit evidence** thay vì giữ full ticket quá lâu.

### 25.4. Retention ngắn không hợp thức hóa việc thu thập sai

Một vendor gửi raw credit card secret vào log trong một giờ vẫn tạo rủi ro. Đối với dữ liệu không cần, **không gửi/không log** thay vì chỉ giảm TTL.

### 25.5. Retention của mapping/metadata

Một bảng ID mapping hoặc deletion ledger có thể cho liên kết lại subject; nó có retention/Access control riêng. Đừng xóa raw rồi giữ full mapping, email và support notes trong audit mãi.

### 25.6. Không tự reset window khi migrate hoặc restore

Nếu một record đã quá hạn nhưng import lại vào vùng mới và ghi new created_at, có thể kéo dài retention trái policy. Giữ approved original lifecycle metadata khi migrate/replay.

## 26. Legal hold, preservation và provider obligations

### 26.1. Giữ không đồng nghĩa được dùng

Một preservation order hoặc legal hold có thể yêu cầu giữ một bản sao theo scope, nhưng không cho app thường, analyst hoặc support tiếp tục xử lý raw cho mục đích đã kết thúc.

### 26.2. Các thuộc tính hold

~~~text
hold_reference
authority_and_legal_basis_reference
data_assets_and_copy_types
tenant_subject_or_case_scope
hold_start_and_review_due
approved_preservation_store
access_reviewers
release_authority
conflicting_retention_rule_reference
~~~

Thông tin về hold cũng nhạy cảm, cần quyền và vòng đời riêng.

### 26.3. Provider support for hold là tùy sản phẩm

Một SaaS có thể có eDiscovery/retention hold features, một cloud object store có WORM lock, một dịch vụ khác không có granular hold. Phải xác minh tính năng, giới hạn và compatibility với delete obligations.

### 26.4. Tránh broad over-preservation

Không giữ toàn bộ tenant backups vô hạn chỉ vì một legal case liên quan vài events. Nếu không thể granularity theo record, cần documented impact/risk/owner và giải pháp hạn chế ordinary use.

### 26.5. Release of hold

Khi hold được giải tỏa, tái đánh giá các legitimate retention purposes còn hiệu lực, không tự giữ mãi và cũng không xóa trước khi đánh giá other active holds.

### 26.6. Legal request tới provider

Nếu provider nhận yêu cầu truy cập dữ liệu từ cơ quan có thẩm quyền, các nghĩa vụ notice/challenge/access phụ thuộc luật/hợp đồng. Data governance nên biết provider procedure, không tự giả định khách hàng luôn được thông báo trước.

## 27. Logical delete, purge và physical erasure

### 27.1. Các mức đảm bảo cần phân biệt

| Thuật ngữ | Điều quan sát được | Điều chưa được chứng minh |
|---|---|---|
| UI Delete | Record không còn xuất trong UI thông thường | API/backup/index sạch |
| Soft delete | Flag/trash state đổi | Raw được loại khỏi storage |
| API logical delete | Active resource không trả trên API được kiểm | Mọi replicas/caches đã nhất quán |
| Scoped index/cache purge | Selected serving copies bị invalidate | Backup/temp/export copies đã xử lý |
| Provider purge acknowledgment | Provider báo theo contract/API | Media overwrites ngoài scope |
| Backup expiration | Một nhóm snapshots qua lifecycle | Recipient khác đã xóa |
| Crypto-erasure | Key pathway không còn giải mã theo evidence | Plaintext copies vẫn có |
| Physical erasure | Media-level sanitization theo quy trình | Downstream recipients đã xử lý |
| Verified-with-scope | Đã kiểm chứng đích/hành vi cụ thể | Toàn bộ thế giới đều sạch |

### 27.2. Provider delete API có thể trả ACCEPTED

Một số API xử lý xóa bất đồng bộ; response 202/accepted khác completion. Cần job ID, trạng thái, retry/error và deadline theo vendor semantics.

### 27.3. Provider retention có ngoại lệ

Một provider có thể giữ residual backups hoặc operational records theo approved obligations. Khi báo khách hàng, nêu **bản gì còn, mục đích/điều kiện, giới hạn serving và cách xử lý khi hết hạn**, không biến “delete primary” thành “zero bytes”.

### 27.4. Deleted resource vẫn có derivatives

Xóa CRM contact không tự xóa campaign analytics, customer segmentation, exported report, ticket note, search snippet hoặc AI summary. Phải có data lineage/derivative review.

### 27.5. Dữ liệu bị lộ qua recipient là ngoài khả năng thu hồi tức thì

Một file đã tải bởi third party hoặc người dùng không nhất thiết có remote deletion. Có thể revoke links/cấp quyền, gửi request cho recipient theo thỏa thuận và báo giới hạn, không hứa xóa mọi bản copy ngay.

### 27.6. Tách unavailable và erased

Data unavailable do IAM/key revoke có thể là control tốt để ngừng sử dụng trước khi xử lý backup; nó không đồng nghĩa file bytes đã bị xóa vật lý.

## 28. Delete request: nguồn, tenant, provider và downstream copies

### 28.1. Thao tác xóa cần authority và scope

Input của deletion workflow nên có:
- Request reference và verified origin.
- Tenant/subject/resource.
- Data categories/fields.
- Purpose/reason.
- Effective restriction time/generation.
- Provider, service, feature, region.
- Known derivative copies.
- Holds/retention exceptions.
- Deadline và evidence expectations.

### 28.2. Luồng minh họa

~~~mermaid
flowchart TD
    A["Authorized deletion/restriction request"] --> B["Scope and legal/purpose check"]
    B --> C["Commit authoritative restriction"]
    C --> D["Provider copy inventory / lineage"]
    D --> E["Provider API delete / revoke"]
    D --> F["Search, cache and AI derivatives"]
    D --> G["Exports / subprocessors / recipients"]
    E --> H["Per-target acknowledgment"]
    F --> H
    G --> H
    H --> I{"All scoped outcomes known?"}
    I -- "Partial/unknown" --> R["Retry/escalate + no unsafe serving"]
    I -- "Verified to required level" --> J["Minimal scoped evidence"]
    J --> K["Backup/restore reconciliation"]
~~~

### 28.3. Nên chặn use trước khi physical cleanup hoàn tất

Nếu record đã bị revoke nhưng provider backup chưa hết hạn, application có thể chặn serving/permissions và dùng deletion tombstone để tránh tái sinh. Điều này giảm exposure nhưng không thay backup cleanup.

### 28.4. Idempotency

Một yêu cầu lặp phải không tạo lại record, không xóa nhầm tenant hoặc reset restrictions. Các provider có thể có semantics khác khi DELETE object đã không tồn tại; **NOT_FOUND** cần xét đúng scope.

### 28.5. Không dùng email làm deletion ID tràn lan

Email có thể bị ghi ở API logs, queue, metrics và vendor tickets. Nên dùng opaque authorized reference và chỉ truyền định danh gốc tới nơi thực sự cần, có bảo vệ.

### 28.6. Partial completion phải được báo đúng

Provider A đã xử lý primary nhưng provider B chưa xác nhận backup là PARTIAL/ACKNOWLEDGED. Không báo completed-global khi có đích quan trọng chưa đủ evidence.

## 29. Restore resurrection: dữ liệu đã xóa quay trở lại

### 29.1. Kịch bản

~~~text
T1: Provider tạo snapshot chứa contact A và role READ_ALL.
T2: Contact A được xóa theo yêu cầu hợp lệ.
T3: Quyền READ_ALL bị thu hồi.
T4: Sự cố hệ thống; restore snapshot T1.
T5: Nếu mở serving ngay, contact A và quyền cũ có thể xuất hiện.
~~~

### 29.2. Restore gate

~~~mermaid
flowchart TD
    B["Snapshot from historical time T1"] --> I["Isolated restore"]
    L["Current deletion/revocation ledger T2"] --> R["Reconciliation gate"]
    I --> R
    R --> P["Apply current policy, permissions and tombstones"]
    P --> C["Invalidate old index/cache/AI copies"]
    C --> V["Verify denied reads and allowed workflows"]
    V --> S["Open controlled serving after approval"]
~~~

### 29.3. Tombstone/generation

Có thể dùng monotonic deletion generation hoặc tombstone để ngăn old source/CDC/replay job tái nạp. Tuy nhiên tombstone cũng có thể linkable; cần lifetime đủ cho restore/replay horizon nhưng không giữ vô hạn ngoài nhu cầu.

### 29.4. Provider restore và customer-ledger

Một SaaS không phải lúc nào cũng cho customer kiểm soát restoration internals. Khi không có control trực tiếp, cần vendor attestation, restore test/cases, API verification và contractual requirement để data đã xóa không tiếp tục serving.

### 29.5. Không bỏ qua session/token state

Snapshot có thể chứa old API tokens, roles, access grants và integrations. Revoke/reprovision theo current IAM trước serving; chỉ xóa contact record chưa đủ.

### 29.6. Test restore thật là rủi ro

Không khôi phục live customer data vào sandbox mở quyền để test. Sử dụng isolated restore với authorized staff hoặc synthetic snapshots và kiểm tra policy ở boundary phù hợp.

## 30. Account termination và SaaS offboarding

### 30.1. Termination không tự xóa mọi thứ ngay

Sau khi subscription kết thúc:
- Account có thể disable nhưng dữ liệu còn trong grace/recovery window.
- Provider có thể cho export trong thời gian nhất định.
- Backups/snapshots vẫn theo retention.
- Billing/security metadata có lifecycle khác.
- Marketplace integrations vẫn giữ exports.
- User devices và shared links có copies riêng.

### 30.2. Exit runbook nên có hai đường

**Portability/return:** Export đúng dữ liệu, format, integrity, identifiers, attachments và metadata được phép cần để chuyển hệ thống.

**Deletion/restriction:** Thu hồi access, ngừng ingestion, xóa eligible copies tại provider/recipients, quản backups và xác minh residual.

Không xóa dữ liệu cần migration trước khi kiểm tra export đủ/đúng, cũng không để extraction kéo dài vô hạn vì “có thể cần”.

### 30.3. Những bước tối thiểu

1. Xác định sponsor, inventory và mục đích termination.
2. Freeze creation of new unnecessary copies.
3. Chọn approved export data fields/rows/files.
4. Chuyển và verify data integrity vào đích mới.
5. Hủy integrations, tokens, webhooks và background sync.
6. Revoke user/support/vendor access theo policy.
7. Delete/close tenant theo provider documented workflow.
8. Yêu cầu vendor deletion/return attestation theo contract.
9. Đối soát backups, logs, subprocessor residual windows.
10. Lưu minimal audit evidence và unknown/exception status.

### 30.4. Portability không bằng giữ full raw dump

Nếu mục đích migration chỉ cần active customer records và case history, không mặc định export archived secrets, disabled accounts hoặc unrelated data. Minimization áp cả khi offboard.

### 30.5. Vendor lock-in liên quan data protection

Nếu SaaS không hỗ trợ export dữ liệu có cấu trúc/định dạng hợp lý hoặc tách derived copies, doanh nghiệp có thể khó đáp ứng deletion/portability. Đánh giá từ onboarding, không đợi khi sắp chấm dứt.

### 30.6. Evidence sau termination

Một provider có thể có policy-backed residual deletion thay vì individual backup erase proofs. Báo rõ scope và thời điểm theo nguồn, không tạo “certificate of complete physical destruction” giả.

## 31. Provider deletion assurances và cấp độ bằng chứng

### 31.1. Các nguồn thông tin

- Contract/DPA và service-specific data lifecycle terms.
- Cấu hình tenant/API/console được ghi nhận.
- Provider deletion job status/audit response.
- Assurance reports có scope phù hợp.
- Subprocessor documentation/change notifications.
- Data flow diagrams và region/backup architecture được công bố.
- Test quan sát read path đã revoke.
- Customer-side export/recipient cleanup evidence.
- Incident hoặc exception reports.

### 31.2. Evidence ladder

~~~text
DECLARED: policy says a copy should expire.
CONFIGURED: a retention setting is active.
EXECUTED: deletion job/API was invoked.
ACKNOWLEDGED: provider confirms action in documented scope.
OBSERVED: controlled read paths no longer serve data.
ATTESTED: provider states unobservable copies follow process.
VERIFIED_PHYSICAL: supported evidence of media-level sanitization.
UNVERIFIED: not enough evidence for target and level claimed.
~~~

Các mức có thể bổ sung cho nhau, không phải thang thứ bậc tuyệt đối: observed user API denial không thay attestation về immutable backup; physical media erase không thay deletion của third-party export.

### 31.3. Provider statement có phạm vi

Một email “your data is deleted” phải được diễn giải theo service/tenant, data categories, active copies, residual backups, exception và effective timing nếu nội dung nêu rõ. Nếu không rõ, yêu cầu làm sáng tỏ.

### 31.4. Không upload raw hồ sơ làm proof

Khi yêu cầu provider hỗ trợ, dùng ticket ID, opaque record references và safe metadata; tránh gửi full raw dataset để “chứng minh đã xóa”.

### 31.5. Customer-side negative tests

Một test authenticated query không còn trả resource sau deletion là bằng chứng cho **API/path đó**. Kiểm thêm search, export, cached links, AI retrieval nếu có quyền quan sát. Không suy internal disk blocks.

### 31.6. Exceptions cần owner

Nếu vendor thiếu khả năng granular deletion, ghi risk/compensating controls, exception owner, date review, alternatives và business decision. Không kéo dài exception vì quy trình review không chạy.

## 32. Vendor questionnaire: từ câu hỏi chung đến yêu cầu kiểm chứng

Một bảng kiểm hỏi provider cần nêu **dịch vụ/feature/region/account** để tránh trả lời chung chung.

| Nhóm | Câu hỏi với provider |
|---|---|
| Inventory | Những copies/derivatives nào phát sinh khi bật feature X? |
| Data fields | Có thu raw request, headers, free text, files, device data không? |
| Purpose | Dữ liệu được dùng ngoài cung cấp feature khi nào? |
| AI/model use | Training/evaluation/feedback theo cấu hình/hợp đồng nào? |
| Replication | Replica zones, propagation lag, backup interaction? |
| Backup | Snapshot types, retention anchors, expiry/restore behavior? |
| Search/cache | Khi xóa record, index/cache invalidation thế nào? |
| Logs/telemetry | Nội dung ghi log, retention, providers, masking? |
| Support | Ai được truy cập, phê duyệt, case access/audit? |
| Subprocessors | Danh sách, mục đích, categories, region, changes? |
| Transfers | Customer-controlled residency bao phủ copy classes nào? |
| IAM | Tenant isolation, admin roles, customer-managed access? |
| Encryption | Key custodian, BYOK scope, backup keys, plaintext derivatives? |
| Deletion | API semantics, asynchronous jobs, user/tenant/subprocessor copies? |
| Exit | Export completeness, deletion/return process, residual windows? |
| Legal hold | Scoping, exception, release và audit? |
| Incidents | Notice triggers, scope/evidence, root cause/support process? |
| Assurance | Evidence/report hiện có áp cho service/version nào? |
| Testing | Có thể thử synthetic deletion/restore mà không dùng raw data không? |
| Unknowns | Điểm nào provider không thể cam kết trực tiếp? |

### 32.1. Hỏi “làm sao kiểm tra” sau “có không”

Ví dụ thay “Do you delete backups?” bằng “Backup retention tính từ thời điểm nào, account deletion ảnh hưởng gì, hỗ trợ record-level purge không, có restore reconciliation và cách xác nhận completion nào?” để có câu trả lời vận hành.

### 32.2. Hợp đồng không thay test runtime

Cần kiểm tra effective IAM, forwarding/export settings và feature toggles thật. Một contract đúng không tự chặn admin bật sharing public hoặc đưa secrets vào log.

### 32.3. Không cần đòi dữ liệu bí mật nội bộ provider

Có thể dùng assurance reports, architectural summaries và contractual attestation; không cần provider tiết lộ private signing keys hay toàn infrastructure logs để kiểm tra data protection.

## 33. Data flow approval gate trước khi gửi sang Cloud/SaaS

### 33.1. Các bước quyết định

~~~mermaid
flowchart TD
    A["New provider/feature/data transfer request"] --> B["Identify purpose, owner and recipient"]
    B --> C["Classify fields, derived data and subject scope"]
    C --> D{"Synthetic / aggregate sufficient?"}
    D -- "Yes" --> E["Use minimal synthetic or approved aggregate"]
    D -- "No" --> F["Minimize source fields and records"]
    E --> G["Review provider copies and onward recipients"]
    F --> G
    G --> H["Check contract, region, access, retention, deletion"]
    H --> I{"Risk/obligations approved?"}
    I -- "No/Unknown critical" --> X["Do not enable transfer; review"]
    I -- "Yes" --> J["Configure IAM, egress, monitoring and lifecycle"]
    J --> K["Synthetic boundary tests and evidence"]
    K --> L["Controlled rollout with owner"]
~~~

### 33.2. Gate phải đánh giá feature, không chỉ vendor

Một vendor đã được phê duyệt cho storage không mặc nhiên được dùng làm AI training/evaluation, live customer support screen capture hoặc data enrichment. Mỗi purpose/feature cần scope.

### 33.3. Gate không cho raw secrets “vì nhà cung cấp đáng tin”

Nếu dịch vụ chỉ cần order status, raw session tokens/payment credentials không nên đi. DPA/certification không thay field minimization.

### 33.4. Gate xử lý UNKNOWN

Nếu chưa rõ subprocessor location hoặc backup retention cho highly sensitive data, không tự ghi PASS; có thể defer, giảm loại dữ liệu, dùng alternate vendor/feature hoặc cần risk acceptance phù hợp.

### 33.5. Rà lại sau change

Một provider update làm bật AI summary hoặc chuyển diagnostic service có thể thay copy graph. Theo dõi change notices, configuration drift, newly granted OAuth scopes và audit.

## 34. Manifest và bản đồ copies có thể đọc được bằng máy

### 34.1. Manifest minh họa

~~~json
{
  "copyGraphReference": "DEMO_CLOUD_COPY_A",
  "sourceAsset": "commerce.order_notification",
  "businessPurpose": "ORDER_STATUS_NOTICE",
  "provider": "EXAMPLE_SAAS",
  "serviceFeature": "TRANSACTIONAL_MESSAGE",
  "dataCategories": ["OPAQUE_ORDER_REFERENCE", "CONTACT_FOR_DELIVERY"],
  "allowedFields": ["recipientChannelRef", "templateId", "statusCode"],
  "verifiedRegionScope": "APPROVED_REGION_SET",
  "copyTypesReviewed": [
    "primary_message_store",
    "operational_logs",
    "retry_queue",
    "provider_backups"
  ],
  "contractReference": "DEMO_CONTRACT_V1",
  "retentionPolicyReference": "DEMO_NOTIFICATION_LIFECYCLE_V1",
  "deletionHandlerReference": "DEMO_PROVIDER_DELETE_ADAPTER",
  "classification": "RESTRICTED_PURPOSE_BOUND",
  "unverifiedCopies": [
    "offline_customer_downloads"
  ],
  "approvalState": "NEEDS_REVIEW"
}
~~~

Các giá trị là **synthetic**, không có vendor hoặc vùng địa lý thực nào được xác minh. Tên provider là placeholder.

### 34.2. Copy graph có owner riêng

Mỗi node hoặc edge nên có: source, destination, region, data categories, purpose, retention, access, processor/subprocessor, deletion mechanism và evidence state.

### 34.3. Không nhét raw identifiers vào manifest

Một manifest dùng customerEmail làm copy ID có thể bị đồng bộ sang CMDB, ticket và audit. Chỉ dùng safe references, giảm linkability và giới hạn người truy cập.

### 34.4. Graph update triggers

Bật exporter, thêm AI, đổi backup/region, support ticket raw, new subprocessor, consent/purpose change và termination đều có thể thay graph.

### 34.5. Nguồn dữ liệu cho inventory

Config hiện hành, approved service architecture, IAM/export logs, provider statements, contracts và test observations. Khi có mâu thuẫn, ghi **CONFLICT/UNVERIFIED**, không chọn dữ liệu thuận tiện nhất.

## 35. YAML policy-as-code cho provider copy

Mẫu sau thể hiện **các quyết định cần có**, không phải cấu hình native của một nhà cung cấp hay engine hoàn chỉnh.

~~~yaml
policy_id: CLOUD_SAAS_PROVIDER_COPY_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Cloud và SaaS
lesson: Provider copy
approval_state: NEEDS_REVIEW
policy_owner: data_protection_owner
technical_owner: platform_integration_owner

request:
  require_named_purpose: true
  require_data_owner_approval: true
  require_provider_service_feature_scope: true
  require_verified_tenant_actor_resource: true
  require_copy_inventory: true
  require_exit_and_deletion_plan: true

data_minimization:
  synthetic_first_for_testing: true
  field_allowlist_registry: APPROVED_PROVIDER_PAYLOAD_FIELDS_V1
  forbid_unreviewed_wildcard_serialization: true
  unknown_field: REJECT_AND_REVIEW
  raw_credentials_or_secrets: DO_NOT_TRANSFER
  free_text: REVIEW_AND_MINIMIZE
  attachments: FORMAT_AWARE_REVIEW

recipients:
  provider_registry_ref: APPROVED_PROVIDER_FEATURES_V1
  required_purpose_binding: true
  approved_regions_ref: APPROVED_DATA_LOCATION_MATRIX_V1
  subprocessor_registry_ref: APPROVED_SUBPROCESSOR_CHAIN_V1
  customer_installed_integrations: SEPARATE_APPROVAL
  unapproved_external_egress: DENY

copies:
  inventory_required:
    - PRIMARY
    - REPLICA
    - SNAPSHOT
    - BACKUP
    - CACHE
    - INDEX
    - LOG_TELEMETRY
    - SUPPORT_ARTIFACT
    - EXPORT
    - AI_DERIVED
  new_feature_trigger: REAPPROVE
  unknown_copy_handling: RECORD_AND_ESCALATE

access:
  least_privilege: true
  split_view_export_delete_permissions: true
  scoped_support_access: true
  rotate_or_revoke_credentials_on_offboarding: true
  tenant_isolation_tests: true

retention:
  registry_ref: APPROVED_PROVIDER_COPY_RETENTION_V1
  require_time_anchor: true
  apply_to_temporaries: true
  backup_policy_ref: APPROVED_BACKUP_LIFECYCLE_V1
  legal_hold_evaluation: true
  prohibit_unapproved_auto_extension: true

deletion:
  authoritative_source_restriction_required: true
  provider_adapter_ref: PROVIDER_COPY_DELETE_ADAPTERS_V1
  per_target_outcomes: true
  idempotent_retry_required: true
  verify_serving_restriction: true
  preserve_residual_backup_limitations: true
  restore_reconciliation_required: true
  report_unknown_recipients: true

observability:
  avoid_raw_data_in_logs: true
  minimal_audit_fields_only: true
  record_policy_and_contract_versions: true
  report_verified_and_attested_separately: true

review_triggers:
  - NEW_PROVIDER_OR_SERVICE_FEATURE
  - NEW_DATA_CATEGORY_OR_FIELD
  - NEW_SUBPROCESSOR_OR_RECIPIENT
  - REGION_OR_DR_CONFIGURATION_CHANGE
  - ENABLE_AI_ANALYTICS_OR_SUPPORT_CAPTURE
  - RETENTION_OR_BACKUP_CHANGE
  - KEY_CUSTODY_CHANGE
  - CUSTOMER_INSTALLED_INTEGRATION_CHANGE
  - PURPOSE_OR_LEGAL_HOLD_CHANGE
  - INCIDENT_OR_OFFBOARDING
~~~

### 35.1. NEEDS_REVIEW không tạo quyền xuất dữ liệu

Policy file là một yêu cầu thiết kế; các references cần owner, approval, implementation, code/config enforcement và test. Không coi YAML đã được lưu là provider có nghĩa vụ tương ứng.

### 35.2. Tách policy với provider capability

Nếu provider không hỗ trợ granular backup purge, policy không được tự đánh dấu đã xóa. Quản lý exception và báo residual; nếu không đáp ứng acceptance criteria, chọn phương án khác.

### 35.3. Runtime evidence

Một API gateway có thể kiểm tra payload fields nhưng không thấy provider internal snapshots. Kết hợp **customer-side enforcement/observations** với **provider-specific assurance**.

### 35.4. Rule version và migration

Thay rule về data category, region hoặc retention phải đánh giá những bản copies **đã tồn tại**. Config chỉ áp cho future uploads có thể không giảm legacy exposure.

## 36. SQL: provider inventory, copy lineage và deletion outcomes

### 36.1. Registry của dịch vụ/provider

~~~sql
-- PostgreSQL-like illustration; not a complete production model.
CREATE TABLE cloud_provider_asset (
    provider_asset_ref VARCHAR(160) PRIMARY KEY,
    provider_ref VARCHAR(120) NOT NULL,
    service_feature_ref VARCHAR(160) NOT NULL,
    customer_owner_ref VARCHAR(160) NOT NULL,
    contract_policy_ref VARCHAR(160) NOT NULL,
    data_category_policy_ref VARCHAR(160) NOT NULL,
    risk_review_state VARCHAR(40) NOT NULL
);
~~~

### 36.2. Copy nodes

~~~sql
CREATE TABLE provider_copy_asset (
    copy_asset_ref VARCHAR(160) PRIMARY KEY,
    provider_asset_ref VARCHAR(160) NOT NULL
        REFERENCES cloud_provider_asset(provider_asset_ref),
    parent_copy_asset_ref VARCHAR(160),
    copy_type VARCHAR(80) NOT NULL,
    region_scope_ref VARCHAR(160),
    purpose_ref VARCHAR(160) NOT NULL,
    classification_ref VARCHAR(160) NOT NULL,
    retention_policy_ref VARCHAR(160) NOT NULL,
    deletion_adapter_ref VARCHAR(160),
    evidence_state VARCHAR(40) NOT NULL
);
~~~

Trong production phải xem ràng buộc graph/FK parent, tenant isolation, validity of region references, missing copy handling và restricted IAM.

### 36.3. Trạng thái deletion theo từng đích

~~~sql
CREATE TABLE provider_copy_deletion (
    request_ref UUID NOT NULL,
    copy_asset_ref VARCHAR(160) NOT NULL,
    requested_action VARCHAR(60) NOT NULL,
    request_policy_version VARCHAR(120) NOT NULL,
    outcome VARCHAR(60) NOT NULL,
    requested_at TIMESTAMPTZ NOT NULL,
    acknowledged_at TIMESTAMPTZ,
    verified_at TIMESTAMPTZ,
    evidence_reference VARCHAR(160),
    PRIMARY KEY (request_ref, copy_asset_ref)
);
~~~

### 36.4. Không giữ raw identifiers ở ledger

Các refs có thể vẫn linkable nên cần purpose, IAM và retention. Không thêm customerEmail, supportBody, API token hay full export file vào bảng evidence chỉ để tiện kiểm tra.

### 36.5. Dùng SQL để tìm thiếu owner/evidence

~~~sql
SELECT
    copy_asset_ref,
    copy_type,
    purpose_ref,
    evidence_state
FROM provider_copy_asset
WHERE evidence_state IN ('UNKNOWN', 'UNVERIFIED', 'REVIEW_REQUIRED');
~~~

Truy vấn này chỉ phát hiện **entries đã biết trong registry**, không chứng minh hệ thống không có copies ngoài inventory.

### 36.6. Không dùng COUNT(delete outcomes) làm total success

Một request có thể có 4 đích known và 1 đích unknown chưa registered. Báo coverage numerator/denominator theo inventory có version, xem nguồn outside scope.

### 36.7. Giới hạn của ví dụ

Các schema minh họa chưa triển khai multi-tenant row-level security, idempotency/version coordination, events/outbox, immutable evidence, active holds, full lineage graph hay retention jobs. Khi code production cần bổ sung tests và quyền.

## 37. Spring Boot: kiểm soát payload trước gọi Cloud/SaaS

### 37.1. Sai lầm: gửi nguyên entity

~~~java
// Anti-pattern: sends fields beyond the vendor feature's need.
providerClient.sendNotification(customerEntity);
~~~

Entity có thể tăng fields theo thời gian, dẫn đến production secrets/PII vô tình đi ra vendor.

### 37.2. Typed minimal DTO

~~~java
record ApprovedNotificationPayload(
    String recipientChannelReference,
    String templateReference,
    String safeOrderStatus
) {}
~~~

Không cho generic map với arbitrary properties từ model/client nếu chưa có schema/field policy.

### 37.3. Purpose-bound API service

~~~java
// Spring Boot-style pseudocode. Actual authorization, provider SDK,
// contract and retries must be implemented and tested by the project.
public ProviderSendResult notifyCustomer(
        AuthenticatedActor actor,
        String orderReference) {

    var authorization = policyGate.requireApprovedAction(
        actor,
        orderReference,
        "SEND_ORDER_STATUS_NOTIFICATION");

    var minimalOrder = orderRepository.readApprovedStatus(
        authorization.verifiedTenantReference(),
        authorization.verifiedOrderReference());

    var channel = channelResolver.requireApprovedDeliveryChannel(
        authorization, minimalOrder);

    var payload = new ApprovedNotificationPayload(
        channel.opaqueReference(),
        "ORDER_STATUS_TEMPLATE_V1",
        minimalOrder.status());

    outboundDataPolicy.validate(
        authorization, payload, "NOTIFICATION_PROVIDER_V1");

    return providerGateway.sendApproved(payload);
}
~~~

**Chú ý:** Các class/method của policyGate, resolver và gateway là khái niệm, không compile độc lập. Cần bind actor/tenant từ trusted context, không tin owner ID do client/model gửi.

### 37.4. Provider API key phải theo purpose

Credentials nên hạn chế theo vendor/account/environment/action nếu provider hỗ trợ. Không reuse production key trong test, không để logs/exception chứa bearer token.

### 37.5. Outbound logging

Ghi requestRef, providerFeature, policyVersion, fieldSetRef, outcome và safe errorCode, **không dump full payload/response**. Khi SDK ném exception, kiểm tra message/stack có lộ credentials/PII.

### 37.6. Consent/purpose update

Nếu user withdraws consent hoặc purpose đóng, future sends phải kiểm tra current eligibility. Một message đã vào provider queue có thể cần cancellation/revocation theo provider capability; không chỉ chặn new sends.

### 37.7. Positive case

Một policy quá nghiêm chỉ trả DENY cho mọi request sẽ làm hỏng workflow. Test cả notifications hợp lệ được gửi qua sandbox với payload đúng trường và không có side effects production.

## 38. Webhook, asynchronous sends, retries và deduplication

### 38.1. Webhook gửi raw full object là rủi ro

~~~json
{
  "eventType": "ORDER_STATUS_UPDATED",
  "tenantReference": "DEMO_TENANT_A",
  "orderReference": "DEMO_ORDER_A",
  "newStatus": "SHIPPED"
}
~~~

Payload trên là **synthetic/minimal example**. Một payload không nên chứa full customer address/card data nếu bên nhận chỉ cần status.

### 38.2. At-least-once có thể tạo nhiều bản sao

Retries có thể gửi lại payload, lưu vào DLQ, provider receipts và remote audit logs. Deduplication giúp giảm duplicate side effects nhưng không tự xóa persisted copies của failed events.

### 38.3. Event schema versioning

Khi thêm field vào webhook, cần necessity/classification và recipient review. Tránh serializer tự include new fields từ source object.

### 38.4. Egress allowlist và endpoint verification

HTTPS tới một URL không đủ; phải biết recipient, domain/control owner, purpose, region và account. DNS/proxy/redirect có thể ảnh hưởng path, cần controls phù hợp threat model.

### 38.5. Stop/close integration

Sau khi revoke workflow, disable future publisher, drain/cancel queues theo policy, rotate keys và xử lý remote copies; không chỉ xóa webhook URL khỏi config.

### 38.6. Replay sau deletion

Một old event đã queued có thể tái tạo record/notification sau deletion. Consumer phải kiểm current restriction/version trước side effects khi yêu cầu quyền phụ thuộc state, không tin payload cũ là authority.

## 39. Provider deletion adapter: trạng thái bất đồng bộ và idempotency

### 39.1. Contract cho adapter

~~~text
ProviderDeletionAdapter:
  supports(scope, copyType)
  requestDelete(verifiedRequest) -> providerRequestReference
  pollStatus(providerRequestReference) -> outcome
  verifyAuthorizedReadPaths(scope) -> observations
  describeBackendLimitations() -> declaredCapabilities
  recordResidualCopyTypes() -> list
~~~

Các hàm này là interface khái niệm. Một provider có thể không expose poll/verify cho từng bản; khi đó outcome phải phản ánh giới hạn thay vì giả lập response.

### 39.2. Những outcome nên phân biệt

| State | Ý nghĩa |
|---|---|
| REQUESTED | Đã chấp nhận yêu cầu nội bộ |
| PENDING_PROVIDER | Đã gửi tới vendor, chưa có kết quả |
| ACKNOWLEDGED | Provider báo xử lý theo semantics |
| LOGICALLY_UNAVAILABLE_VERIFIED | Read path đã kiểm tra không phục vụ data |
| RETAINED_UNDER_HOLD | Giữ theo approved preservation |
| RESIDUAL_BACKUP_WINDOW | Backup còn theo policy, ordinary use bị hạn chế |
| PARTIAL | Một số đích xong, số khác chưa |
| UNKNOWN | Không đủ bằng chứng hoặc API timeout |
| FAILED_RETRYABLE | Có thể retry |
| FAILED_PERMANENT | Cần escalated owner/action |
| VERIFIED_WITH_SCOPE | Đạt mức nghiệm thu được định nghĩa cho scope |

### 39.3. State machine

~~~mermaid
flowchart TD
    A["Verified deletion request"] --> B["Restrict current use"]
    B --> C["Resolve provider copy assets"]
    C --> D["Provider delete / revoke / purge adapters"]
    D --> E{"Provider response"}
    E -- "Pending" --> P["Poll/retry within policy"]
    P --> E
    E -- "Error/unknown" --> U["Partial, alert, escalation"]
    E -- "Acknowledged" --> F["Verify available read/recipient paths"]
    F --> G["Record residual backups/holds/limits"]
    G --> H["Scoped evidence + restore reconciliation"]
~~~

### 39.4. Timeout không chứng minh delete fail hoặc success

Khi provider endpoint timeout, request có thể đã xử lý. Dùng idempotency keys/correlation IDs khi được hỗ trợ, kiểm tra status, không tạo uncontrolled repeated delete/export requests.

### 39.5. Không xóa dữ liệu khác do broad purge

Một DELETE tenant-level có thể ảnh hưởng nhiều subjects/jobs. Chỉ dùng khi có authorization tương ứng và đánh giá blast radius; không gọi global-delete vì không biết mapping individual keys.

### 39.6. Không report VERIFIED ngay khi HTTP 202

Một provider có thể xử lý async hoặc delayed replica propagation. Phải chờ/kiểm theo policy và nêu state đúng.

## 40. Evidence, coverage metrics và SLA/SLO theo copy type

### 40.1. Các chỉ số hữu ích

| Metric | Mục đích |
|---|---|
| Provider assets inventoried | Những services/features đã được kiểm kê |
| Copy types per provider | Mỗi vendor tạo những representations nào |
| Unverified copy paths | Chỗ thiếu contract/technical evidence |
| New subprocessor changes | Onward recipient có thay đổi không |
| Sensitive fields transferred | Volume/categories thực gửi ra |
| Over-broad OAuth grants | Quyền tích hợp vượt necessity |
| Provider support accesses | JIT/case/audit coverage |
| Export volume by purpose | Có purpose creep/bulk export không |
| Residual backup windows | Bản còn chờ hết lifecycle |
| Deletion propagation lag | Từ restrict tới provider ACK/observation |
| Provider delete failures | Lỗi theo adapter/service |
| Restore reconciliation findings | Có old data/roles được phục vụ lại không |
| Contract review coverage | DPA/feature/location/retention được review |
| Region residency mismatches | Config/behavior khác approved scope |
| Cache/index stale-serving cases | Primary deleted nhưng derivative còn |
| AI/analytics secondary-use exceptions | Feature mới chưa approved |
| Credential exposure findings | Keys/tokens trong logs/copies |
| Portability test success | Export được đúng, đủ và có thể import |
| Offboarding residual copies | Những đích còn ngoài khả năng xác minh |

### 40.2. Định nghĩa denominator

Tuyên bố “100% providers có policy” cần biết total providers theo **services/features và recipients**; “100% deletion done” cần biết total known copies, provider attestations, backups/third-party exports. Không lấy số records ở primary DB làm mẫu số cho mọi copy.

### 40.3. Dữ liệu metric cũng có thể nhạy cảm

Không đặt full customerEmail hoặc record title trong metric labels/logs. Tách protected audit references khỏi aggregated monitoring để tránh tạo kho PII mới.

### 40.4. SLO nhiều cấp

Có thể cần riêng:
- Thời điểm **data no longer served** cho người không còn quyền.
- Provider logical delete request/ACK lag.
- Replica/cache/index convergence.
- Backup snapshot expiration schedule.
- Offboarding return/export window.
- Incident response/escalation time.

Không gộp chúng thành lời cam kết “mọi bytes biến mất sau N giây”.

### 40.5. Bằng chứng minh họa

~~~json
{
  "copyRequestRef": "DEMO_DELETE_A",
  "providerAssetRef": "DEMO_SAAS_FEATURE_A",
  "copyType": "PRIMARY_RECORD",
  "action": "DELETE",
  "providerOutcome": "ACKNOWLEDGED",
  "readPathObservation": "LOGICALLY_UNAVAILABLE_VERIFIED",
  "verifiedBoundary": "authenticated_customer_api",
  "residualCopyTypes": ["BACKUP_POLICY_CONTROLLED"],
  "unverifiedRecipients": ["CUSTOMER_DOWNLOADED_EXPORT"],
  "rawDataInEvidence": false
}
~~~

Báo cáo này **không tuyên bố** backup hoặc external download đã xóa vật lý. Chỉ thể hiện outcome và gaps được ghi nhận.

## 41. Ma trận kiểm thử: Provider copy và dữ liệu ngoài boundary

Các ca dưới đây dùng **provider test account hoặc mock/synthetic fixtures**, không yêu cầu tải dữ liệu khách thật vào vendor để chứng minh kiểm soát.

| ID | Tình huống | Expected |
|---|---|---|
| P01 | Notification service chỉ cần order status | Payload không có full CustomerEntity |
| P02 | Developer thêm customerSecret vào DTO | Schema allowlist fail/review |
| P03 | Tenant A gọi API với resource tenant B | Provider integration chặn sai quyền |
| P04 | App gửi raw password để test logs | Không gửi; synthetic marker only |
| P05 | Provider SDK capture Authorization header | Field blocked/redacted trước exporter |
| P06 | Vendor webhook gửi full order JSON | Contract test phát hiện field thừa |
| P07 | Webhook retry sau delete | Current lifecycle gate chặn hồi sinh |
| P08 | OAuth integration xin read-all scopes | Approval không tự cho quyền rộng |
| P09 | User revoke OAuth grant | Future access chặn; past copies review |
| P10 | SaaS export CSV có raw contact | Export contract chặn ngoài approved purpose |
| P11 | Export URL hết hạn nhưng object còn | Lifecycle test phân biệt access và erase |
| P12 | User tải file trước deletion | Report outside-provider residual copy |
| P13 | Search index trả snippet record deleted | Invalidation/reconciliation expected |
| P14 | Cache stale sau revoke | Không phục vụ raw trái policy |
| P15 | Preview PDF có hidden text | Format-aware redaction test |
| P16 | Thumbnail/image có EXIF GPS | Metadata minimization test |
| P17 | SaaS AI feature mới bật | New recipient/purpose assessment |
| P18 | Embedding từ restricted document | Derived copy lineage và ACL |
| P19 | Model prompt không chứa PII nhưng logs có | Secondary copy detection |
| P20 | AI provider training term chưa xác minh | UNKNOWN, không tự khẳng định |
| P21 | Support ticket đính raw database dump | Reject/sanitize trước gửi |
| P22 | Provider support JIT hết hạn | Session/permissions được hạn chế |
| P23 | Provider support audit không exposed | Ghi assurance limitation |
| P24 | SaaS region setting chỉ áp primary | Data location matrix phải tách backup/log |
| P25 | DR replica ở ngoài approved region | Risk/approval gate không PASS |
| P26 | Subprocessor thay đổi | Trigger reevaluation/notice workflow |
| P27 | Marketplace integration được cài | Separate receiver approval |
| P28 | Provider gửi dữ liệu tới subprocessor ngoài scope | Contract/data map deviation |
| P29 | Encryption at rest enabled | Không coi đây là permission control |
| P30 | CMK bị revoke | Kiểm tra key scope và plaintext derivatives |
| P31 | Crypto-erasure được yêu cầu | Không overclaim media erase nếu còn copies |
| P32 | API DELETE trả HTTP 202 | Status PENDING_PROVIDER, không VERIFIED |
| P33 | DELETE timeout | UNKNOWN/retry idempotent |
| P34 | DELETE object đã không còn | Idempotent nhưng scope phải đúng |
| P35 | Primary record deleted | Search/cache/export paths review |
| P36 | Backup immutable giữ old record | Report residual window theo policy |
| P37 | Backup restore trước deletion | Current ledger reconcile trước serving |
| P38 | Old snapshot có revoked API key | Token/role refresh trước reopening |
| P39 | Provider metadata logs giữ email ở URL | Review logging field/data label |
| P40 | Support diagnostic raw memory dump | Scope/retention/reviewer controls |
| P41 | Temp export job crash | Orphan temp artifact cleanup |
| P42 | Retry job sinh duplicate export | Idempotent/orphan copy detection |
| P43 | Mixed retention record trong một archive | Không drop nhầm valid hold |
| P44 | Hold release | Reevaluate ordinary retention |
| P45 | Account terminated | Không nói backup physical erase nếu chưa có |
| P46 | User disabled nhưng files vẫn tồn tại | Tách IAM revoke với delete |
| P47 | Data migration export thiếu attachments | Portability fidelity test |
| P48 | Data migration export chứa secrets thừa | Export minimization test |
| P49 | SaaS shared link đã revoked | Source/access tests + downloaded copies gap |
| P50 | Audit evidence chứa full original payload | Audit-minimization FAIL |
| P51 | Inventory thiếu new feature | Drift detection/owner |
| P52 | Data map ghi UNKNOWN copy là none | Validation FAIL |
| P53 | Provider assurance report khác service scope | Không dùng làm proof cho feature |
| P54 | Client console không thấy deleted record | Không kết luận backup purge |
| P55 | API test không có seeded record | Sink activation check FAIL |
| P56 | DPA có thời hạn không rõ anchor | Contract review flag |
| P57 | Restore test dùng production raw ở sandbox | Synthetic/enclave approval required |
| P58 | SaaS dev/test có live SMTP key | Isolation/credential check FAIL |
| P59 | Analytics export nhóm một subject | Disclosure review |
| P60 | Provider outage, fallback chuyển sang vendor khác | New recipient policy check |
| P61 | Provider feature disabled | Historical copies vẫn theo lifecycle |
| P62 | File deletion ở object primary | Noncurrent versions/snapshots review |
| P63 | One copy adapter fails | PARTIAL with retry/escalation |
| P64 | Customer-specific request có broad tenant purge | Reject nếu vượt authority |
| P65 | Retention job run nhưng không quét remote exports | Coverage gap được báo |
| P66 | Legal hold chỉ case A | Không giữ tất cả case B tự động |
| P67 | Data classification tăng từ INTERNAL lên RESTRICTED | Legacy copies/retrieval review |
| P68 | Vendor mở support access ngoài case | Audit/escalation according to scope |
| P69 | Approved positive notification use case | Minimal payload vẫn deliver tới test sink |
| P70 | SaaS exit có residual legal copies | Report hold/contract restrictions rõ |

### 41.1. Test matrices là specification, không phải execution

Bảng liệt kê risk cases, không có nghĩa 70 case đã được chạy. Phải nối test steps tới actual provider API/config/role/region/copy types trong môi trường có authority, và lưu **checked boundary + evidence state**.

### 41.2. Positive tests

Một hệ thống luôn DENY không làm lộ dữ liệu nhưng không đáp ứng use cases; test approved operations, đúng người nhận và minimal fields.

### 41.3. Activation checks

Để xác minh không có raw marker ở provider logs/test inbox, trước hết kiểm tra test collector/sink đang chạy bằng một **known-safe event**. Nếu không có actual observation, không tuyên bố PASS.

### 41.4. Không kiểm thử bằng secrets thật

Tạo chuỗi giả vô hiệu lực và recipients dạng example.invalid/sandbox. Test không nên tự làm phát sinh sự cố security/contract.

## 42. Gherkin: provider copies được kiểm soát

~~~gherkin
Feature: Cloud and SaaS provider copies follow approved purposes

  Scenario: A provider receives only the fields needed for notification
    Given a customer has a synthetic order with contact and payment fields
    And the approved purpose is order status notification
    When the application sends a provider request
    Then the provider payload includes only approved notification fields
    And no payment secret or raw customer profile is transferred

  Scenario: Adding a source field cannot silently widen provider transfer
    Given an approved payload schema contains order status only
    And a new sensitive field is added to the source entity
    When the provider serializer prepares the request
    Then the new field is rejected or reviewed
    And the old approved provider contract remains bounded

  Scenario: Wrong-tenant resource cannot be sent to a provider
    Given actor A belongs to tenant A
    And a synthetic order belongs to tenant B
    When actor A requests a notification for that order
    Then the application denies the unauthorized operation
    And no provider call occurs

  Scenario: A feature cannot create new copies without review
    Given the SaaS tenant was approved for document storage
    When an AI summarization feature is enabled
    Then the new data flow and recipients require review
    Before sensitive production documents are processed

  Scenario: A provider delete acknowledgment is not physical erase proof
    Given the provider returns an accepted deletion job identifier
    When the request state is recorded
    Then the job is marked pending or acknowledged according to the API
    And no unsupported claim about historical backup bytes is emitted

  Scenario: A restored snapshot cannot revive revoked data
    Given an old snapshot contains a synthetic deleted record
    And the current ledger records deletion and access revocation
    When the snapshot is restored into an isolated test environment
    Then current restrictions and credentials are reconciled
    Before the restored data can be served

  Scenario: A subprocessor change triggers reassessment
    Given a provider feature has an approved subprocessor list
    When a new subprocessor is introduced
    Then the relevant transfer, purpose and data categories are reviewed
    And unapproved transfers do not silently proceed

  Scenario: Support debug artifacts remain protected
    Given a support case contains a synthetic private marker
    When a diagnostic bundle is requested
    Then only approved sanitized fields are shared
    And the support artifact has access and retention controls

  Scenario: Exports and downloads remain distinct copies
    Given an approved report has been exported
    When the source SaaS record is deleted
    Then provider-controlled copies follow their deletion policy
    And external downloaded copies are reported separately

  Scenario: Positive approved transfer remains functional
    Given the customer owns the synthetic order
    And notification purpose and recipient are approved
    When the service sends an order status update
    Then the synthetic notification arrives at the test mailbox
    And the payload contains only approved fields
~~~

### 42.1. Gherkin không thay integration test

Dùng mock/provider sandbox và sink observation thật. Các Then về backup/provider internal copies có thể chỉ kiểm tra policy/attestation contract, không ngụy tạo raw visibility.

### 42.2. Test restore phải cô lập

Không chạy test hồi sinh bản ghi đã xóa bằng restore một production snapshot vào staging public. Dùng synthetic snapshot hoặc approved secure enclave.

### 42.3. Test onboarding feature không chỉ kiểm tra checkbox

Việc “AI feature enabled” có thể là config event. Gate phải có actual classification, provider/service decision và network/payload checks chứ không chỉ approval string.

## 43. JUnit/Spring Boot-style test harness cho provider egress

### 43.1. Unit test contract payload

~~~java
// Pseudocode. Test fixtures, gateway and service are application-specific.
@Test
void orderNotificationDoesNotSendRawCustomerEntity() {
    var actor = SyntheticActor.customerOf("DEMO_TENANT_A");
    var gateway = new RecordingProviderGateway();
    var service = new ApprovedNotificationService(gateway);

    service.sendStatusUpdate(actor, "DEMO_ORDER_A");

    var payload = gateway.singleCapturedApprovedPayload();

    assertThat(payload.safeOrderStatus()).isEqualTo("SHIPPED");
    assertThat(gateway.serializedPayload())
        .doesNotContain("FAKE_PRIVACY_MARKER_CONTACT_A");
    assertThat(gateway.serializedPayload())
        .doesNotContain("FAKE_TEST_PAYMENT_SECRET");
}
~~~

Đây là test sketch, không compile-ready. Cần seed synthetic data và chứng minh gateway **đã nhận một call hợp lệ**, tránh test pass vì không có call nào.

### 43.2. Negative test wrong-tenant

~~~java
@Test
void wrongTenantCannotTriggerProviderTransfer() {
    var actorA = SyntheticActor.customerOf("DEMO_TENANT_A");

    assertThatThrownBy(() ->
        service.sendStatusUpdate(actorA, "DEMO_ORDER_TENANT_B"))
        .isInstanceOf(AccessDeniedException.class);

    assertThat(providerGateway.sentRequests()).isEmpty();
}
~~~

Test actual provider-facing adapter, không chỉ assert HTTP 403 trong khi background worker đã enqueue raw payload.

### 43.3. Contract test trước outbound serialization

~~~text
1. Build DTO from approved domain projection.
2. Serialize with actual SDK/HTTP client settings.
3. Capture bytes at test egress boundary.
4. Validate allowed field names and value domains.
5. Inspect headers/query parameters as well as JSON body.
6. Assert no forbidden synthetic marker in request/logs.
7. Assert approved safe field survives.
8. Compare fieldset with versioned policy.
~~~

### 43.4. Fake provider deletion tests

~~~text
Seed a synthetic provider resource and known replicas in test harness.
Invoke deletion adapter with approved request and idempotency key.
Return HTTP 202 job accepted.
Assert ledger records PENDING_PROVIDER.
Simulate asynchronous completion.
Verify active read path no longer serves resource.
Record backup copy as UNKNOWN or policy-controlled when not observable.
Retry same request and ensure scope does not widen.
~~~

### 43.5. Test provider support/telemetry

Một SDK có thể tự log request body khi error; test timeout/5xx/validation failures với fake marker, capture app logs, HTTP client logs, collector và test provider recorder. Không chỉ test happy path.

### 43.6. Test tiêu chuẩn không thể quyết định contract facts

Nếu test không được phép truy cập provider backups, ghi unverified/attested và dùng assurance review. Không tạo "backup deleted" assertion chỉ vì mock provider trả true.

## 44. CI gates và cấu hình drift

### 44.1. Những thay đổi cần đánh giá lại

| Thay đổi | Gate |
|---|---|
| New SaaS/provider feature | Purpose, data categories, recipients |
| Source/entity field added | Field allowlist/schema drift |
| SDK version change | Auto-capture, logs, endpoint defaults |
| New subprocessor | Contract/location/notice review |
| OAuth scope widened | Least privilege and recipient approval |
| New AI/analytics feature | Derived copies and training/eval terms |
| Region/DR setting changed | Copy location/backup controls |
| BYOK/key policy changed | Decrypt/backup/key custody impact |
| Retention updated | Legacy copy lifecycle and holds |
| Deletion API changed | Adapter semantics, async status, retries |
| New webhook/export | New recipient/copy inventory |
| Staging seeded from prod | Privacy transformation and isolation |
| Offboarding initiated | Portability and residual copies |
| Provider incident | Evidence/recipient review |

### 44.2. CI flow

~~~mermaid
flowchart TD
    PR["Integration/config change"] --> I["Provider feature + inventory diff"]
    I --> S["Schema/category/purpose review"]
    S --> C["Recipient/contract/region controls"]
    C --> A["IAM and egress negative tests"]
    A --> P["Minimal payload/serialization tests"]
    P --> L["Retention, delete and restore checks"]
    L --> G{"Release decision"}
    G -- "Fail/unknown critical" --> X["Block or exception review"]
    G -- "Approved" --> R["Controlled rollout + runtime monitoring"]
~~~

### 44.3. Policy review không thay runtime configuration

Một approved YAML không tự ngăn admin bật broad exports hoặc SDK ghi raw tokens. Drift monitoring cần so sánh effective vendor settings, IAM grants, audit logs, network egress và copy inventory.

### 44.4. Không lạm dụng CI để gửi real PII

CI có nhiều artifacts/logs và có thể chạy bởi code chưa tin cậy. Dùng fixtures giả, vendor sandbox hoặc mocks; sensitive production integration tests cần dedicated approved environment.

### 44.5. Rollback có thể tái mở risk

Rollback integration có thể re-enable older payload serialization, old exporter endpoint hoặc long-lived credentials. Kiểm tra policy compatibility, không chỉ app functional tests.

## 45. Runbook onboarding một provider/feature mới

### 45.1. Before contract/config

1. Viết use case/purpose cụ thể; xác định vì sao phải dùng provider này.
2. Lập field/record necessity matrix và classification.
3. Xác định tenant, subject, regions và volume.
4. Khảo sát feature copies, backups, logs, exports, AI và support.
5. Xem subprocessors, onward recipients và customer-installed integrations.
6. Đánh giá contract/DPA, locations, retention, deletion, incident, audit, exit.
7. Xác định shared responsibility và kiểm soát customer phải triển khai.
8. Chọn encryption/key custody và access scopes phù hợp.
9. Xác định evidence, risk owner, review triggers và exceptions.

### 45.2. Before production transfer

1. Dùng synthetic sandbox test.
2. Implement typed minimal DTO và outbound field allowlist.
3. Bind current actor/resource/purpose authorization.
4. Configure least-privilege OAuth/service accounts.
5. Disable automatic raw-body logging và unapproved exporters.
6. Verify regions/feature toggles/retention khi khả dụng.
7. Test wrong-tenant/secret leakage/side effects.
8. Test export/download/retention/deletion semantics.
9. Test failure/timeout paths, retries và DLQ.
10. Record approved config versions và known unknowns.

### 45.3. After launch

- Theo dõi provider change notices và new subprocessors.
- Rà external OAuth grants, exports, support sessions.
- So sánh effective config với approved policy.
- Ghi phát sinh new copy types khi bật tính năng.
- Thực hành deletion/revocation và restore theo sandbox.
- Rà backlog của request xóa và residual windows.
- Đánh giá khi dữ liệu/mục đích/region thay đổi.

### 45.4. Khi thiếu câu trả lời quan trọng

Nếu provider không trả lời được vị trí hoặc retention của sensitive data copy, ghi UNKNOWN và chọn defer/reduce data/alternative vendor hoặc documented risk decision theo thẩm quyền. Không đánh dấu PASS chỉ vì tiến độ dự án.

## 46. Runbook offboarding và xóa bản sao

### 46.1. Chuẩn bị

1. Xác định contract end, data owner, exit authority và deadline.
2. Kiểm kê primary, derivatives, logs, exports, backups, subprocessors, devices.
3. Lập export plan chỉ cho dữ liệu còn cần/hợp lệ.
4. Xác định preservation holds, contractual or legal requirements.
5. Chuẩn bị target system để import/verify fidelity và quyền.

### 46.2. Thực thi

1. Hạn chế creation of new copies và external sync.
2. Export approved data securely, verify count/schema/attachments.
3. Chặn future user/workload access và revoke tokens.
4. Tắt webhooks, integrations, scheduled exports và AI features.
5. Xử lý provider deletion/tenant closure theo documented API/console.
6. Thu thập provider ACK/status/attestation trong scope.
7. Đối soát subprocessor/downstream recipient copies theo hợp đồng.
8. Quản backup/preservation residual với read-use restrictions.
9. Dọn customer-managed copies, exported temp files và sandbox resources.
10. Lưu minimal evidence và unknowns, không copy raw payload vào exit report.

### 46.3. Không tự xóa trước khi migrate đủ

Nếu cần chuyển dịch vụ, kiểm tra export completeness và application behavior trên đích mới trước irreversible deletion. Nhưng không để migration “chưa xong” thành lý do giữ raw vô hạn không review.

### 46.4. Sau khi tenant đóng

Customer dashboard biến mất không chứng minh mọi provider backups đã purged. Evidence phải tách active tenant closure, residual retention, provider attestations, externally downloaded copies và legal holds.

### 46.5. Post-exit review

Thu hồi vendor support access/credentials, kiểm tra DNS/webhooks, shared links, billable orphan resources và incident contact route; owner xác nhận closure theo các mức được chứng minh.

## 47. Incident response khi bản sao ở provider bị lộ hoặc xử lý sai

### 47.1. Những tín hiệu sự cố

- Vendor notification về unauthorized access/incident.
- Customer thấy record tenant khác trong SaaS.
- Public object/export link.
- Support attachment chứa raw token hoặc database dump.
- SaaS AI feature xử lý dữ liệu ngoài purpose.
- Unknown subprocessor/region receiving records.
- Snapshot restore làm xuất hiện deleted records.
- Retention TTL được cấu hình nhưng backup/export còn.
- API key bị lộ trong logs của provider/CI.
- Marketplace app có read-all access không được duyệt.

### 47.2. Các bước xử lý

1. **Khoanh vùng:** provider, service, feature, copy type, data categories, tenants, affected time.
2. **Ngăn lộ thêm:** disable exporter/tool/integration, revoke links/access và chặn outbound sends trong phạm vi có thể.
3. **Bảo vệ credentials:** revoke/rotate active secrets khi có exposure, đánh giá token abuse.
4. **Xác định onward recipients:** support staff, subprocessors, integration vendors, exports, affected users.
5. **Thu thập chứng cứ phù hợp:** provider incident ref, timeline, safe audit logs, contract scope; không paste raw records vào tickets rộng quyền.
6. **Đánh giá nghĩa vụ:** privacy/security/legal/business owners đánh giá thông báo và quyền theo khuôn khổ áp dụng.
7. **Yêu cầu provider remediations:** affected copies, deleted/revoked access, backup isolation, attestation khi khả dụng.
8. **Rà downstream copies:** search/AI/index/cache, exports, browser, logs, backups và third parties.
9. **Sửa nguồn gốc:** overly broad DTO, bad ACL, public links, SDK defaults, region config, drift/hold conflict.
10. **Kiểm thử regression:** synthetic canaries trên đúng egress/read/restore paths, theo dõi recurrence và unknowns.

### 47.3. Không suy delete primary nghĩa sự cố xong

Nếu attacker hoặc recipient đã tải bản sao, xóa primary không thu hồi nội dung đó. Phải đánh giá actual exposure và downstream handling theo thông tin có thể kiểm chứng.

### 47.4. Provider outage không tự cho phép chuyển dữ liệu sang vendor khác

Fallback provider là recipient/service mới. Trước khi chuyển sensitive data qua đó, áp approved alternate, minimization và contract/regional conditions; availability không tự vượt privacy requirements.

### 47.5. Post-incident review

Ghi những controls bị bypass, nguyên nhân, khoảng thời gian, số copy paths/recipients xác minh, những điểm không thể xác minh và owner/plan. Không đưa full personal data vào long-retained postmortem nếu không cần.

## 48. Case study: Order Platform dùng CRM SaaS, Notification Cloud và AI Support

### 48.1. Bối cảnh

Một nền tảng thương mại điện tử có Orders DB nội bộ, Customers, Delivery, Payments và Support. Doanh nghiệp dùng các dịch vụ cloud/SaaS cho:

- **CRM SaaS:** quản lý support tickets và case notes.
- **Notification SaaS:** gửi email/SMS transaction.
- **Object Storage:** lưu invoice/attachments.
- **Analytics SaaS:** dashboard báo cáo hành vi đặt hàng.
- **AI Support:** tóm tắt ticket và tìm kiếm tài liệu bằng RAG.
- **Managed Cache/Queue:** phục vụ performance và retry.
- **Cloud backup/DR:** khôi phục dịch vụ khi có sự cố.

Các nhà cung cấp trong case đều là **giả định**, không đề cập tính năng hay chính sách hiện hành của một vendor cụ thể.

### 48.2. Những dữ liệu nguồn

~~~text
Customer:
  customerRef, email, phone, shippingAddress, preferences

Order:
  orderRef, tenantRef, customerRef, status, productCategory,
  totalAmount, paymentReference

SupportTicket:
  ticketRef, assignedAgentRef, customerRef,
  subject, freeTextNote, attachments

Notification:
  templateId, deliveryChannelRef, statusCode

Audit:
  actorRef, action, outcome, eventTime, policyRef
~~~

Một số fields có thể là personal/financial data hoặc có khả năng liên kết, cần policy thực tế theo owner/purpose.

### 48.3. Thiết kế lỗi ban đầu

1. Notification SDK nhận toàn CustomerEntity.
2. CRM SaaS được sync cả shipping history dù chỉ cần ticket.
3. Object storage bucket có versioning nhưng owner chỉ xóa current version.
4. AI support tool được phép đọc toàn CRM với broad token.
5. RAG index giữ old ticket chunks sau subject deletion.
6. Analytics SaaS nhận raw email và location để tính count.
7. Support debug ticket đính kèm full production SQL dump.
8. Cloud logs chứa full request headers, trong đó có bearer token.
9. Test tenant được clone production không sanitizer.
10. Account offboarding chỉ disable UI tenant.
11. Backup restore làm old deleted records xuất hiện.
12. Marketplace connector tải full contact CSV rồi giữ trong external bucket.

### 48.4. Lập data copy map có phạm vi

| Service | Cần dữ liệu gì? | Copies phải xem | Biện pháp |
|---|---|---|---|
| Notification SaaS | Recipient channel + status template | Delivery queue, logs, provider backup | Minimal DTO, fake sink tests, approved retention |
| CRM SaaS | Assigned case summary | Primary, search, attachment, support logs | Case-level fields, ACL, ticket lifecycle |
| Object Storage | Approved invoice file | Versions, replicas, previews, CDN | File metadata classification, version-aware deletion |
| Analytics SaaS | Approved aggregates | ETL staging, warehouse, query cache, exports | Source aggregation, small-group review |
| AI Support | Authorized ticket excerpts | Index, embedding, prompt, completion, eval logs | RAG ACL, provider review, output gate |
| Managed cache | Short-lived projections | Local/remote, snapshots if enabled | Scoped keys, current data versions |
| Backup/DR | Recover approved service state | Snapshots, replicas, restore environment | Backup policy and deletion ledger |
| Marketplace App | Only approved feature fields | External export and app cache | Separate recipient approval/OAuth scopes |

### 48.5. Approval gate trước egress

~~~mermaid
flowchart TD
    A["Business use case + actor"] --> B["Trusted purpose and resource authorization"]
    B --> C["Approved field/record projection"]
    C --> D["Provider feature, region and recipient review"]
    D --> E{"Approved?"}
    E -- "No/Unknown" --> X["Deny/review; do not transfer"]
    E -- "Yes" --> F["Minimal provider payload"]
    F --> G["Provider service/feature"]
    G --> H["Primary + relevant copies/derivatives"]
    H --> I["Retention, deletion and restore controls"]
    I --> J["Evidence with scope and unknowns"]
~~~

### 48.6. Notification after minimization

Trước: ứng dụng gửi email, phone, address, payment reference, orders và preferences đến Notification SaaS.

Sau: server chỉ gửi **approved delivery channel reference**, template ID và safe orderStatus; provider có đủ thông tin để thực hiện approved send theo integration contract. Không gửi actual payment secret/unused fields.

### 48.7. CRM ticket chỉ với case scope

Support agent được giao một ticket; backend không đồng bộ toàn historical customer profile vào SaaS nếu không cần. Nếu có free-text attachments, review classification và giảm fields. Support upload không chứa production tokens.

### 48.8. Object versioning và signed URLs

Invoice xóa ở primary object pointer nhưng old version còn: deletion adapter phải biết version/lifecycle semantics của dịch vụ, legal hold và replica paths. Signed download link revoke riêng; người đã tải file là recipient ngoài provider copy scope.

### 48.9. AI feature khác use case CRM

Provider CRM được phê duyệt để lưu ticket không tự được dùng toàn bộ tickets để model training/evaluation. Khi bật AI summary, cần review prompt context, vector index, provider/subprocessor, retention, output contracts, deletion.

### 48.10. Analytics tránh raw email

Nếu KPI chỉ là số đơn theo productCategory, tạo approved aggregate/projection gần nguồn, hạn chế gửi customerEmail/shippingAddress. Với nhóm nhỏ hoặc filter chồng lấn, làm disclosure review.

### 48.11. Source deletion trigger

Một customer subject được duyệt xóa:
- Ngừng ordinary use từ authoritative source/policy.
- Gửi scoped delete đến CRM.
- Xem liên quan file invoices, export, AI chunks/summaries, cache và analytics.
- Revoke links, integrations và credentials trong scope.
- Ghi provider acknowledgments/backup residuals.
- Chặn old data từ restore/CDC/replay.
- Báo đúng phần không có khả năng verify.

### 48.12. Legal hold

Nếu một order có preservation obligation, original evidence có thể giữ trong kho được duyệt; CRM operational UI và AI summary không tự được đọc raw. Không tự xóa evidence trái hold, cũng không giữ toàn bộ customer profile vô thời hạn vì một case.

### 48.13. Offboarding một vendor

Khi chuyển CRM sang nhà cung cấp khác:
- Export đúng tickets/attachments còn cần với integrity check.
- Không export API keys hoặc khách không còn thuộc scope.
- Revoke old OAuth grants/webhooks.
- Xóa/close tenant và theo dõi provider deletion process.
- Rà search/AI/backup/support copies.
- Xác nhận integrated marketplace app không tiếp tục sync.
- Lưu minimal evidence.

### 48.14. Kết quả kiểm thử

Một kết quả hợp lệ nêu: đã thử wrong-tenant, field allowlist, vendor sandbox, test backup restore, link/access revocation, per-target deletion ACK, snapshot residual limitations. Không tuyên bố providers không có bất kỳ bản copy nào chỉ từ một negative API read.

## 49. Quyết định kiến trúc: dùng provider, giảm dữ liệu hay thay thế?

Một provider không phải lúc nào cũng phù hợp với mọi loại dữ liệu. Cần đối chiếu business utility và **khả năng bảo vệ dữ liệu thực tế**.

### 49.1. Decision table

| Tình huống | Lựa chọn nên xem |
|---|---|
| Contract test không cần dữ liệu thật | Synthetic fixtures |
| Vendor chỉ cần status | Server-side minimal projection |
| Vendor không hỗ trợ region/backup rule bắt buộc | Alternative service hoặc redesign |
| Vendor support cần raw để debug | Sanitized repro/controlled enclave |
| Provider không hỗ trợ granular backup delete | Compensating controls + approved residual, hoặc đổi provider |
| AI feature tạo training-use chưa được duyệt | Không bật cho sensitive content |
| Dashboard chỉ cần aggregate | Source-side aggregation/approved disclosure |
| Full customer export tới marketplace app | Narrow OAuth scopes or reject |
| Legacy SaaS không có data export/exit API | Early portability plan hoặc migration strategy |
| Provider audit chưa bao phủ feature mới | Hold/review thay vì giả định đạt |

### 49.2. Chọn phương án theo evidence

Khi thiếu thông tin, giảm trường dữ liệu và khoanh recipient có thể là giải pháp tạm, nhưng không thay việc xác minh quyền/contract. Một quyết định risk acceptance phải có chủ, điều kiện, hạn review và cách rollback/offboard.

### 49.3. Tránh “provider trusted” như một trạng thái boolean

Tin cậy có phạm vi: vendor có thể đủ cho sending email addresses nhưng không cho health records hoặc model training. Phân biệt service feature, account, data category, region, retention và subprocessors.

### 49.4. Không chọn vendor chỉ vì có nhiều compliance badges

Assurance reports hỗ trợ đánh giá nhưng cần đúng scope/time/service; kiểm tra deletion, backup, data use, access và onward transfer capabilities, không chỉ logo chứng nhận.

## 50. Sai lầm thường gặp về Provider copy

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Cloud region A nghĩa mọi copy ở A | Logs/backup/support khác region | Service-specific data location matrix |
| Bấm Delete trong UI là zero bytes | Backup/index/cache còn | Scoped deletion semantics |
| Provider có encryption nên không cần minimization | Plaintext service/derivatives còn | Field/purpose controls |
| BYOK nghĩa provider không thể đọc gì | Khả năng xử lý/plaintext copies | Review key coverage/access |
| SOC/ISO report chứng minh mọi feature an toàn | Assurance scope có giới hạn | Check service/region/period |
| Provider đã approved, mọi feature đều approved | AI/analytics copy mới | Feature-level review |
| Subprocessor list không cần xem | Onward recipients chưa đánh giá | Vendor chain governance |
| Revoke OAuth xóa exports | Existing copy vẫn tồn tại | Downstream lifecycle |
| Disable user là xóa data | Files/backup còn | IAM plus deletion |
| Export URL hết hạn nghĩa file bị xóa | Object/version tồn tại | Artifact lifecycle |
| Delete primary object nhưng không xóa versions | Historical files còn | Version-aware plan |
| TTL của cache là retention toàn hệ thống | Retry/backup/log còn | Inventory per copy |
| Sao raw dump sang support ticket | Tạo risky recipient | Synthetic/sanitized repro |
| Chỉ test provider normal response | Error logs có raw | Failure-path scans |
| Client tự gửi tenantRef là quyền | Cross-tenant export | Trusted security binding |
| Full entity qua SDK cho tiện | Field creep | Typed minimal DTO |
| SaaS marketplace scopes read-all | Over-sharing | Least privilege |
| Có DPA nghĩa không cần runtime IAM | Người dùng vẫn có broad grants | Effective config tests |
| Provider contract “delete” là đủ | Unknown backup semantics | Clarify anchor/exception/evidence |
| Async DELETE=202 là hoàn tất | Job pending | Poll/observe appropriate paths |
| Backup restore không reconcile | Deleted data sống lại | Current ledger gate |
| WORM lock mọi object vô hạn | Không thể xóa hợp lệ | Scoped preservation |
| Legal hold nghĩa được dùng raw cho mọi mục đích | Purpose creep | Preserve vs use permissions |
| Pseudonym/embedding mặc định anonymous | Linkability/inference | Risk-based classification |
| AI provider chắc chắn dùng train hoặc chắc chắn không | Khẳng định thiếu cơ sở | Verify product config/contracts |
| Provider log là “metadata vô hại” | IP/URLs/tokens lộ | Telemetry minimization |
| Dùng admin export để debug nhanh | Blast radius lớn | Scoped diagnostic copy |
| Customer offboard xóa tenant đủ rồi | Third-party exports/copies còn | Exit inventory and recipients |
| Một read returns 404 = mọi bản sao đã xóa | Scope không bao phủ | Per-target evidence |
| Không biết copy ở đâu = không có | Blind spot | UNKNOWN tracking |
| Không cập nhật inventory sau vendor change | New recipient gap | Continuous re-review |
| Incident report đính full raw records | Tạo thêm leakage | Safe evidence |
| Sandbox tên TEST nên raw hợp lệ | Test backup/log vẫn lưu | Synthetic-first and isolation |
| Rate limit/ACL sai do provider default | Cross-tenant misuse | Tests and configuration review |
| Xóa data nhưng giữ ID mapping vô hạn | Re-identification | Mapping retention/rights |
| Provider xóa data là chấm dứt nghĩa vụ customer | Copies/exports/doctrine vẫn còn | Shared responsibility review |

## 51. Bài tập thực hành: kiểm soát copies của ba nhà cung cấp

**Tình huống:** Một ứng dụng Spring Boot có Customer, Order, SupportTicket và Payment. Tổ chức chuẩn bị tích hợp:
- SaaS A để gửi thông báo.
- SaaS B để quản lý support.
- Cloud C để lưu file và backup.
- Tùy chọn bổ sung AI summary, BI export và marketplace CRM integration.

### 51.1. Nhiệm vụ

1. Mô tả bốn purposes cụ thể và business owner tương ứng.
2. Lập phân loại/necessity matrix cho email, phone, address, order status, payment reference, support note, attachments.
3. Chọn synthetic data cho test; nêu trường hợp ngoại lệ thật sự cần sample từ production.
4. Vẽ copy graph gồm primary, replica, backup, cache, log, support và onward recipient.
5. Tách SaaS subprocessor khỏi marketplace integration do customer cài.
6. Viết câu hỏi cho từng provider về region, backup, support access và residual copies.
7. Xác định loại encryption và key custody cần đánh giá.
8. Thiết kế actor/tenant/field/purpose gate trước egress.
9. Viết minimal DTO cho Notification SaaS.
10. Thiết kế webhook event không chứa full CustomerEntity.
11. Tạo YAML policy có unknown field/recipient safe fallback.
12. Đề xuất cách đo contract/assurance coverage và config drift.
13. Tạo test wrong-tenant, secret in payload, support diagnostic raw, SDK error logging.
14. Mô phỏng asynchronous provider delete và ledger statuses.
15. Tách logical non-serving, backup retention và physical erasure.
16. Thiết kế restore reconciliation khi source record bị xóa sau snapshot.
17. Xử lý case một document có approved legal hold.
18. Tạo kế hoạch offboarding SaaS B có export và deletion.
19. Nêu limits khi recipient đã tải xuống CSV trước khi source bị xóa.
20. Viết incident runbook khi SaaS A bị lộ active API token.

### 51.2. Sketch đáp án

~~~text
Provider A:
  purpose = send approved status notifications
  payload = approved recipient channel + template + status
  disallow = payment secret, order history, support note
  copies = provider message queue, logs, backups (to verify)

Provider B:
  purpose = support cases only
  scope = assigned case and approved fields
  copies = tickets, search index, attachments, support capture
  restrictions = case IAM, feature review, content minimization

Cloud C:
  purpose = approved file storage and recovery
  copies = object versions, replicas, snapshots, CDN if used
  controls = scoped IAM, encryption/key policy, lifecycle, restore gate

Shared controls:
  data map by feature and recipient
  provider contract + copy evidence
  synthetic sandbox tests
  owner-approved retention and exceptions
  per-target deletion/ACK/UNKNOWN
  offboarding portability and recipient cleanup
~~~

### 51.3. Tiêu chí nghiệm thu

- Không copy toàn bộ customer profile khi use case chỉ cần status.
- Có scope cho primary, backups và derivative/service copies.
- Không tự suy dữ liệu ở một region hoặc đã physical erase.
- Phân biệt provider subprocessors và independent integrations.
- Có positive/negative tests, fake sinks và activation checks.
- Có retention, deletion, restore, legal hold và exit plan.
- Evidence nêu checked assets và limitations.
- Có owner xử lý UNKNOWN và exception.

## 52. Checklist triển khai Provider copy

- [ ] Mục đích từng Cloud/SaaS service feature đã được xác định.
- [ ] Data owner và technical owner được giao.
- [ ] Đã phân loại raw, identifiers, free text, files, derived data.
- [ ] Có field/record/tenant necessity matrix và outbound allowlist.
- [ ] Không gửi secrets/credentials khi feature không cần.
- [ ] Dùng synthetic fixtures cho vendor sandbox/test nếu có thể.
- [ ] Provider, service, feature và account nằm trong approved registry.
- [ ] Primary, replicas, backups, snapshots, caches và indexes đã được đánh giá.
- [ ] Support diagnostics, logs, telemetry, AI, analytics và exports được đưa vào copy map.
- [ ] Subprocessors, marketplace apps và external recipients được phân biệt.
- [ ] Vị trí storage, processing, remote access và DR được xem riêng.
- [ ] Không suy region pinning bảo phủ mọi metadata/log/backup.
- [ ] Provider roles/responsibilities được xác minh cho đúng dịch vụ.
- [ ] Contract/DPA làm rõ purpose, access, retention, deletion và exit.
- [ ] Assurance/audit materials có scope/period phù hợp.
- [ ] Unknown provider copies/terms được ghi và có owner.
- [ ] OAuth/API scopes và workload identities tối thiểu.
- [ ] VIEW, EXPORT, SHARE, DELETE và SUPPORT_ACCESS được tách quyền.
- [ ] SDK/HTTP client không log raw body/credentials mặc định.
- [ ] Payload serializers không âm thầm thêm fields mới.
- [ ] Webhook/event schemas dùng minimal references khi phù hợp.
- [ ] Retry queues/DLQ/temp files có lifecycle.
- [ ] Encryption at rest/in transit và key custody được review.
- [ ] BYOK/CMK không được coi là proof of all-copy deletion.
- [ ] Tenant isolation, wrong-account và bulk export tests được chạy.
- [ ] Signed URLs, object versions và shared links có lifecycle.
- [ ] AI/analytics features có purpose/recipient/training-use review riêng.
- [ ] Provider support artifacts có scope, access và retention.
- [ ] Retention anchor/exception rõ cho từng copy type.
- [ ] Legal holds có authority, phạm vi và release process.
- [ ] Logical delete không bị báo thành physical erase.
- [ ] Provider async delete được theo dõi đến trạng thái thích hợp.
- [ ] Deletion adapters có idempotency, retry và per-target evidence.
- [ ] Residual backup windows/unknowns được báo trung thực.
- [ ] Source restriction được áp trước hoặc phối hợp với copy cleanup.
- [ ] Restore/DR exercise đối soát current deletion và revocation ledger.
- [ ] Test instance không gọi production notification/payment/webhooks.
- [ ] Positive tests giữ được workflow hợp lệ.
- [ ] CI/config drift theo dõi feature, region, OAuth, SDK, provider changes.
- [ ] Onboarding/offboarding đều có data map và owners.
- [ ] Portability export được xác minh về completeness và minimization.
- [ ] Provider tenant closure không được đánh đồng với all-copy erasure.
- [ ] Customer-created downloads/exports có owner và scope khác.
- [ ] Logs/evidence không tạo kho PII raw mới.
- [ ] Metrics có mẫu số coverage theo services/features/copy types.
- [ ] Provider incident runbook bao gồm recipient, keys, backups và copies.
- [ ] Không xác nhận compliance chỉ vì badge/certification hoặc một checkbox.
- [ ] Các điểm không thể chứng minh được gắn UNKNOWN/ATTESTED rõ ràng.

## 53. Tổng kết

**Provider copy** là một đặc điểm quan trọng của **Cloud và SaaS**: sau khi dữ liệu được chuyển cho nhà cung cấp, có thể có nhiều bản sao và representations nhằm vận hành, phục hồi, tìm kiếm, phân tích, hỗ trợ hoặc chia sẻ tiếp. Mỗi bản sao có mục đích, classification, nơi lưu, quyền truy cập, retention, deletion semantics và mức evidence riêng.

Mười nguyên tắc cần ghi nhớ:

1. **Không chỉ kiểm kê tên provider.** Phải biết service, feature, dữ liệu, copies, subprocessors, region và recipients.
2. **Giảm dữ liệu trước egress.** Khi use case chỉ cần status, không chuyển nguyên customer profile hoặc secrets.
3. **Đừng nhầm replica, backup, cache, index và export.** Chúng có vòng đời và khả năng xóa khác nhau.
4. **Shared responsibility phải cụ thể.** Customer quản việc nhập dữ liệu, scope, grants và integrations; provider có trách nhiệm vận hành theo đúng dịch vụ và hợp đồng. Ranh giới thực tế phải được xác minh.
5. **Residency không chỉ là primary region.** Cần xét support access, telemetry, backups, processing regions và subprocessor locations.
6. **Encryption không thay authorization và retention.** BYOK/CMK có giá trị nhưng không tự xóa plaintext copies hoặc hạn chế mọi purpose.
7. **Contract/assurance và runtime controls bổ sung nhau.** Một DPA không tự chặn broad export; một API 404 không chứng minh backup đã hết hạn.
8. **Deletion phải có cấp độ rõ ràng.** Logical non-serving, provider ACK, backup expiry và physical erasure là các kết quả khác nhau.
9. **Restore và offboarding có nguy cơ hồi sinh/lưu sót.** Cần reconciliation với current restrictions, portable export và downstream-recipient cleanup.
10. **Bằng chứng luôn có phạm vi.** Nêu rõ actor/purpose, copy type, provider feature, checked boundary, policy version, outcomes và unverified copies.

**Ghi nhớ:** Câu hỏi không chỉ là **“dữ liệu đã lưu trên Cloud/SaaS chưa?”** mà là **“nhà cung cấp đã nhận chính xác dữ liệu nào, những bản sao và người nhận tiếp theo nào có thể xuất hiện, dữ liệu được dùng vì mục đích gì, ai có quyền đọc, điều gì xảy ra khi xóa hoặc khôi phục, và mức nào trong các cam kết có thể được xác minh?”**. Một quy trình vững chắc phải thể hiện ở **data map, classification, purpose-bound minimization, contract/recipient review, IAM, retention, deletion, restore safeguards, tests và evidence**, không chỉ trong giao diện quản trị của provider.
