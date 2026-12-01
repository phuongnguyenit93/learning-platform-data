# Subprocessor copy: quản trị bản sao dữ liệu tại bên xử lý phụ trong toàn bộ vòng đời

## 1. Subprocessor copy là gì?

**Subprocessor copy** là bản dữ liệu hoặc dữ liệu dẫn xuất được **bên xử lý phụ (subprocessor)** tiếp nhận, lưu trữ, sao chép, tạo ra hoặc duy trì trong quá trình thực hiện một hoạt động xử lý thay mặt bên xử lý chính theo một chuỗi dịch vụ. Bản sao có thể là **bảng dữ liệu, file đính kèm, queue, cache, search index, log, snapshot, backup, bản trích xuất, nội dung prompt/output AI hoặc dữ liệu hỗ trợ kỹ thuật**; đôi khi chỉ được giữ tạm thời, đôi khi tồn tại lâu hơn bản ở nguồn.

Trong chương **Third-party** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, mục tiêu là nối **phân loại dữ liệu → mục đích và trường cần chia sẻ → nhà cung cấp/bên nhận → mọi bản sao phát sinh → retention, hạn chế truy cập, xóa và kiểm chứng**. Việc chia sẻ một trường với nhà cung cấp chính không tự cho phép mọi nhà thầu phụ nhận cả record; bản sao tại subprocessor cần **purpose, scope, owner, location và lifecycle** rõ ràng.

**Ví dụ:** hệ thống đặt lịch gửi email và trạng thái cuộc hẹn cho SaaS hỗ trợ khách hàng. SaaS này dùng một dịch vụ hạ tầng khác lưu file, một dịch vụ tìm kiếm lập index ticket và một dịch vụ gửi email thông báo. Một bản **support_note** có thể xuất hiện ở **primary SaaS record, search index, email preview, diagnostic log, vendor backup và bản export của nhân viên**. Nếu nguồn xóa note, chỉ xóa database chính của SaaS chưa đủ để kết luận các bản còn lại đã được xử lý đúng.

> **Nguyên tắc:** Không đồng nhất **hợp đồng với nhà cung cấp chính** với **kiểm soát mọi bản copy downstream**. Phải nhận diện quan hệ bên xử lý, luồng dữ liệu, copy type, quyền truy cập, thời hạn và **giới hạn bằng chứng**; không tuyên bố “đã xóa ở mọi nơi” chỉ dựa một API DELETE hoặc thư xác nhận chung chung.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **controller/processor/subprocessor, vendor, recipient, independent controller và infrastructure provider** theo hoạt động xử lý cụ thể.
2. Vẽ **data-flow graph và copy lineage** qua nhiều tầng xử lý, bao gồm log, cache, AI, backups, exports và support access.
3. Xây dựng **subprocessor register** với data categories, field/row scope, purpose, authority, location, retention, deletion method, evidence và owner.
4. Thiết kế **purpose-to-recipient và purpose-to-field rules**, mặc định loại dữ liệu không cần từ trước khi egress.
5. Đánh giá **onward transfers, changes to subprocessor chain, nested vendors, processing locations** mà không suy location từ tên công ty.
6. Phân biệt **kết quả xóa logic, ngừng phục vụ, purge, immutable backup expiry, recipient acknowledgment và trạng thái UNKNOWN**.
7. Kết nối **source deletion/DSAR, retention, incident, restore, token revocation, key access và subprocessor offboarding**.
8. Thiết kế **YAML/JSON/SQL/Java policy controls**, quy trình kiểm thử, sự kiện audit và KPI có thể kiểm chứng.
9. Thực hành **tình huống đa tenant** và xử lý các trường hợp chưa quan sát được dữ liệu của vendor.

## 2. Thuật ngữ và ranh giới vai trò

Không phải cứ một công ty bán dịch vụ cho công ty khác là subprocessor của toàn bộ dữ liệu. **Vai trò được xác định theo hoạt động, mục đích, quyền quyết định và quan hệ xử lý thực tế**, theo thỏa thuận và quy tắc áp dụng. Một nhà cung cấp có thể đóng vai trò khác nhau ở các hoạt động khác nhau.

| Vai trò/khái niệm | Ý nghĩa thực tiễn | Điều cần kiểm tra |
| --- | --- | --- |
| **Data controller / bên quyết định** | Quyết định mục đích và phương tiện thiết yếu trong hoạt động tương ứng theo khuôn khổ áp dụng. | Ai chấp thuận purpose, field scope, recipient, retention và đáp ứng yêu cầu cá nhân? |
| **Data processor / bên xử lý** | Xử lý dữ liệu theo phạm vi chỉ dẫn/hợp đồng trong một hoạt động. | Có quyền tự quyết đổi mục đích hoặc chia sẻ tiếp không? |
| **Subprocessor / bên xử lý phụ** | Bên được processor thuê tham gia xử lý dữ liệu thuộc hoạt động được giao. | Chuỗi ủy quyền, phạm vi tác vụ, controls và onward processing. |
| **Independent controller** | Tự quyết định một mục đích xử lý riêng nếu thực tế phù hợp. | Không tự gắn nhãn subprocessor để bỏ qua quyền/điều kiện chia sẻ khác. |
| **Recipient** | Một tổ chức, hệ thống hoặc cá nhân nhận/truy cập dữ liệu. | Có thể là processor, subprocessor, controller khác hoặc người nhận cuối. |
| **Subcontractor không thấy dữ liệu** | Bên cung cấp dịch vụ không nhất thiết truy cập hay xử lý dữ liệu cá nhân. | Access thực, logical processing, encryption/key custody và contract. |
| **Data copy / derived asset** | Thực thể dữ liệu được lưu/biến đổi hoặc sao chép. | Có dữ liệu nhận diện, metadata, quyền và thời gian lưu riêng không? |
| **Onward transfer** | Dữ liệu đi tiếp từ một bên nhận sang bên nhận khác. | Quyền và scope cho từng cạnh, không chỉ hợp đồng cấp đầu. |

**Ví dụ phân biệt:** một cloud object store giữ dữ liệu theo chỉ dẫn của SaaS có thể là subprocessor trong hoạt động này; một nhà cung cấp gửi email tới chính người dùng cuối là **đường chuyển dữ liệu** và cần xem xét vai trò/điều kiện cụ thể; một nền tảng AI nhận ticket để tự sử dụng nội dung vào mục đích riêng cần review phạm vi **role và purpose** thay vì mặc định đó chỉ là tác vụ thuê ngoài.

### Không dùng tên gọi hợp đồng thay bằng chứng

Thỏa thuận có thể gọi một vendor là “service provider”, nhưng thiết kế bảo vệ phải dựa vào **đường dữ liệu nào thực đi qua vendor đó, dữ liệu gì, account/service/region/config nào và ai có thể đọc**. Nếu chưa rõ, ghi **ROLE_REVIEW_REQUIRED** và không gán quyền dựa trên giả định.

### Không giả mọi cloud infrastructure đều thấy plaintext

Một bên cung cấp hạ tầng có thể lưu ciphertext, song **metadata, access logs, key access, runtime processing và quyền vận hành** vẫn cần đánh giá. Encryption có thể giảm khả năng đọc, không tự loại mọi nghĩa vụ lập bản đồ hoặc đảm bảo location/retention.

## 3. Bản sao là gì: thực thể khác với luồng chuyển

**Data flow** mô tả hoạt động chuyển/đọc/xử lý. **Copy** mô tả một thực thể có thể tiếp tục tồn tại, được query, phục hồi hoặc gửi đi sau khi flow ban đầu kết thúc. Một flow có thể tạo nhiều copies; một copy có thể nhận dữ liệu từ nhiều flows.

| Loại | Ví dụ | Có cần theo dõi riêng? |
| --- | --- | --- |
| **Primary object ở processor** | Ticket record và comment. | Có: data class, owner, retention, delete API. |
| **Subprocessor primary copy** | Ticket attachments trong cloud object storage. | Có: account/bucket, storage location, lifecycle và delete. |
| **Search/index** | OCR/index các note và file. | Có: content derived, query access và index cleanup. |
| **Cache/CDN** | Preview/temporary response cache. | Có: TTL, scope, invalidation và location nếu relevant. |
| **Queue/retry/DLQ** | Webhook payload chờ gửi. | Có: retries, replay, retention và encrypted handling. |
| **Logging/observability** | Diagnostic text, request IDs, exception data. | Có: log classification, content limits, retention và vendor chain. |
| **Backup/DR snapshot** | Snapshot immutable hoặc vùng DR. | Có: expiry, restore policy, key custody và deletion reconciliation. |
| **Manual/scheduled export** | CSV, email attachment, dashboard report. | Có: who exported, where delivered, link/download status. |
| **Derived data** | AI summary, embedding, score hoặc analytics feature. | Có: input lineage, model/index/prompt data-use và retention. |
| **Temporary support artifact** | Screenshot/trace gửi support vendor. | Có: case scope, access window, cleanup evidence. |

Một **bản copy ở subprocessor** không nhất thiết là **file bằng bytes gốc**. Nếu AI tóm tắt ticket và summary còn tên, thời gian, triệu chứng hoặc địa chỉ, summary có thể là **derived personal/sensitive data**. Nếu search index lưu các tokens cho phép tìm tên người, không được bỏ qua chỉ vì không lưu nguyên JSON.

### Không tính bản copy chỉ bằng số đĩa

Một cluster tạo nhiều replica nội bộ, một snapshot có nhiều underlying chunks, hoặc vendor sao lưu trong nhiều availability zones. Data map thường quản lý **logical copy group** với **provider, region, purpose, lifecycle, access, replication policy và evidence**; không cần giả biết chính xác từng storage block. Nếu cần chứng minh xóa vật lý từng bản, phải đánh giá khả năng vendor và giới hạn thực tế.

## 4. Vì sao subprocessor copy làm tăng rủi ro?

| Nguồn rủi ro | Ví dụ | Ảnh hưởng |
| --- | --- | --- |
| **Tăng số người nhận** | Ticket đi từ app → SaaS → AI vendor → logging service. | Nhiều IAM/contract/incident boundaries hơn. |
| **Copy không nằm trong inventory** | Preview cache, backup, support export. | Xóa/retention lệch giữa nguồn và downstream. |
| **Purpose creep** | Dữ liệu hỗ trợ được dùng cho marketing/model training. | Vượt hoạt động ban đầu và điều kiện sử dụng. |
| **Field over-sharing** | Webhook full record dù AI chỉ cần một đoạn đã redacted. | Tăng data categories/subject exposure. |
| **Geography/processing ambiguity** | Primary ở region A nhưng logs/support ở B. | Location hoặc transfer assessment sai. |
| **Retention mismatch** | Source 30 ngày, diagnostic logs 1 năm. | Dữ liệu ở subprocessor tồn tại ngoài nhu cầu. |
| **Access delegation** | Vendor support admin xem plaintext. | Privileged access, insider và incident risks. |
| **Token/credential sprawl** | Integration token cho subprocessor quá rộng. | Bulk read/export và lateral movement. |
| **Deletion not propagated** | Processor xóa record, subprocessor index còn. | Subject request/retention outcomes sai. |
| **Restore resurrection** | Backup cũ được khôi phục và gửi lại event. | Dữ liệu đã xóa tái xuất hiện. |
| **No independent evidence** | Chỉ có contract tuyên bố “secure”. | Không xác định actual copy lifecycle. |

### Threat model có hai hướng

Một bên tấn công có thể **đọc dữ liệu** qua privileges/copies, hoặc **phá tính toàn vẹn lifecycle** bằng cách xóa, trì hoãn purge, restore bản cũ, bật integration và tái chia sẻ. Cả hai cần phân tích, cùng với **thiếu khả năng quan sát** dù các bên không cố ý làm sai.

### Aggregate impact

Một bản export chứa 100 records của một tenant và một subprocessor giữ toàn bộ 10 triệu profiles có blast radius khác nhau. Tính **độ nhạy × quy mô × khả năng liên kết × người nhận × thời gian × quyền truy cập × khả năng phát hiện**, không xếp rủi ro chỉ theo tên vendor.

## 5. Chuỗi processor và subprocessor đa tầng

~~~mermaid
flowchart TD
    SRC[("Ứng dụng nguồn / data owner")] --> P["Processor A: SaaS hỗ trợ"]
    P --> S1["Subprocessor B: object storage"]
    P --> S2["Subprocessor C: search/index"]
    P --> S3["Subprocessor D: transactional email"]
    P --> S4["Subprocessor E: AI summarization"]
    S1 --> B1[("File versions + backup")]
    S2 --> B2[("Index + cache + logs")]
    S3 --> B3[("Delivery + diagnostics")]
    S4 --> B4[("Prompts + outputs + derivative index")]
    S4 -. "Nếu được sử dụng" .-> F["Additional downstream recipient/subprocessor"]
    P --> EXP["Export to external recipient"]
    SRC --> MAP[("Versioned recipient and copy map")]
    P -. "Contract/config/evidence" .-> MAP
    S1 -. "Storage/deletion evidence" .-> MAP
    S2 -. "Index retention evidence" .-> MAP
    S3 -. "Messaging retention evidence" .-> MAP
    S4 -. "AI data-use evidence" .-> MAP
~~~

### Hai đồ thị phải kết nối

1. **Recipient/role graph:** ai xử lý thay ai, theo hoạt động nào, có authority và onward recipients nào.
2. **Data copy/lineage graph:** field/record class nào tạo bản sao nào, nằm trong account/region nào, phát sinh derivative nào, có retention/deletion path nào.

Nếu chỉ có danh sách subprocessor trên website vendor, vẫn chưa biết **mỗi subprocessor có được dùng trong tenant/plan/feature này không**, hay **những field nào thực sự chạm tới họ**. Nếu chỉ có danh sách buckets, cũng không biết **bên kiểm soát và hợp đồng** của từng bucket. Cần nối cả hai.

### Một subprocessor có thể xử lý nhiều mục đích

Cloud storage có thể chứa **ticket attachments**, **marketing exports** và **audit logs**, mỗi loại có **classification, purpose, key, ACL, retention** khác nhau. Không gắn một thuộc tính global **vendor.retention=30d** rồi dùng cho mọi copy.

## 6. Mô hình ranh giới tin cậy cho onward processing

**Processor A** có thể được giao xử lý support requests nhưng không có quyền tự gửi toàn bộ customer DB cho **Subprocessor E** để huấn luyện mô hình. Quyền chuyển dữ liệu phải gắn với **purpose, fields, row scope, recipient, location và processing mode**.

~~~text
Approved activity:
  support_ticket_summary
    source field: redacted issue description
    scope: active case assigned to approved support workflow
    recipient: approved AI service/tenant
    purpose: summary for current support case
    onward use: no unrelated reuse without separate approval

Not implied by this approval:
  entire customer profile
  raw ID/passport/payment fields
  all tickets of all tenants
  marketing analytics on unrelated purposes
  unlimited vendor training use
  indefinite diagnostic storage
~~~

### Data minimization xảy ra trước mỗi egress

Không đủ khi **nguồn → Processor A** đã dùng API trả 5 fields, nếu **A → Subprocessor E** lại gửi **full ticket, attachments và customer profile**. Mỗi cạnh phải có **purpose-to-field allowlist hoặc agreed processing limits**, và **schema drift/feature toggles** cần trigger review. Nếu processor là SaaS closed-box, nhiều enforcement có thể dựa vào account configuration/contract/vendor controls thay vì code của bạn; ghi **mức quan sát**.

### Khu vực xử lý cũng là một phần scope

Country của trụ sở subprocessor không đủ chứng minh **primary storage, runtime processing, support access, logs, replicas hoặc backup** ở đâu. Location cần **theo copy/activity**; thông tin chưa có phải được ghi **UNKNOWN**, không tự sao chép region của processor chính.

## 7. Phân loại dữ liệu quyết định ràng buộc copy

Tùy taxonomy của tổ chức, có thể dùng **Public / Internal / Confidential / Restricted** hoặc nhãn tương đương. Labels đi theo **dữ liệu và kết quả dẫn xuất**, không chỉ theo tên table/source.

| Nhãn tham khảo | Ví dụ | Hướng xử lý với subprocessor copy |
| --- | --- | --- |
| **Public** | Documentation đã phê duyệt công khai. | Vẫn cần license/integrity/retention nếu có nghĩa vụ; ít hạn chế privacy hơn. |
| **Internal** | Workflow metadata, non-sensitive configs. | Recipient scoped, access controls và approved storage. |
| **Confidential** | Contact, order/address, support ticket, employee info. | Field/row minimization, encryption/IAM, recipient contract, audit, deletion path. |
| **Restricted** | Identity documents, authentication secrets, payment/health/security secrets. | Ưu tiên loại khỏi transfer; review chặt, access/key isolation, explicit approval và alternatives. |
| **Unknown / unlabeled** | New custom field, free-text, attachment, JSON blob. | Không mặc định Public; hold/review hoặc exclude trước onward sharing. |

### Label inheritance và derived artifacts

Một report chỉ đếm số ticket theo ngày có thể có risk thấp hơn raw ticket, nhưng **small-cell counts, rare cohorts, query differencing** vẫn có thể lộ cá nhân. Một AI summary không tự được hạ nhãn chỉ vì ngắn. Đánh giá nhãn theo **nội dung, linkability, group size, recipients và impact**, không chỉ format.

### Secrets

Không gửi **passwords, private keys, raw API tokens, session cookies, credentials, signing material** cho subprocessor chỉ vì field có trong object. Secrets cần **vault, key-scoped access và test-only alternatives**; nếu cần trao quyền service-to-service, sử dụng **purpose-scoped workload identity/credentials**, không nhúng secret trong support note hoặc webhook.

## 8. Purpose-to-recipient và purpose-to-field matrix

Giả sử app đặt hàng dùng SaaS hỗ trợ ticket. Bảng dưới đây là **thiết kế minh họa**, không phải tuyên bố các vendors cụ thể thực hiện những flow này.

| Purpose | Processor → subprocessor | Cần gửi | Loại khỏi request nếu không cần |
| --- | --- | --- | --- |
| **Store support attachment** | Helpdesk → cloud object storage. | Approved file bytes, scoped file_ref, tenant access metadata. | Full customer profile, auth tokens, unrelated attachments. |
| **Index ticket search** | Helpdesk → search service. | Authorized text/fields sau redaction, ACL refs. | Passwords, payment refs, hidden notes và deleted records. |
| **Send ticket notification** | Helpdesk → email provider. | Approved recipient, template ref, minimal variables. | Full chat history, raw identity document, internal admin notes. |
| **Summarize open ticket** | Helpdesk → AI service. | Redacted task-specific text, safe case_ref. | Direct identifiers, other tenants' tickets, unrelated files. |
| **Security diagnostics** | Helpdesk → logging vendor. | Event code, opaque ref, timing/category. | Full request body, token, raw SQL, attachment content. |
| **Disaster recovery** | Storage → DR/backup provider. | Scoped encrypted copy and recovery metadata. | Extra unrelated datasets/snapshots beyond recovery requirement. |
| **Partner report** | Processor → external recipient. | Approved aggregate/report subset. | Customer-level identifiers, rare small cohorts. |

**Điều kiện có quyền** phải được xác minh theo hoạt động thực: một recipient được dùng cho **transactional email** không tự được phép dùng same contact cho **marketing**. Một service có capability **AI summarization** không mặc nhiên được bật cho mọi ticket hoặc được sử dụng prompts cho huấn luyện ngoài mục đích đã duyệt.

### Field-level decisions

Với field nhạy cảm, ghi một trong: **REQUIRED / CONDITIONAL / TRANSFORM_BEFORE_TRANSFER / PROHIBITED / UNKNOWN**. Mỗi CONDITIONAL cần tiêu chí **actor, purpose, tenant, event, recipient, retention** và enforcement/evidence cụ thể, không dùng từ “khi cần thiết” mà không thể test.

## 9. Discovery: tìm subprocessor đang thực sự tham gia

Danh sách vendor/subprocessor công bố là **điểm bắt đầu**, không phải bằng chứng rằng mọi bên trong danh sách đã nhận dữ liệu của một tenant, hay không có bên nào khác trong hệ. Phạm vi thực có thể phụ thuộc **service tier, region, feature flag, API connector, plan, account và thời gian**.

| Nguồn điều tra | Có thể thu thập | Không tự chứng minh |
| --- | --- | --- |
| **Hợp đồng/DPA và danh sách subprocessors** | Danh tính, vai trò dự kiến, service category, notice mechanism. | Thực tế từng record/field đã đi qua họ. |
| **Subprocessor change notice** | Bên mới, thay địa điểm hoặc chức năng xử lý. | Feature thực dùng trong account đã bật. |
| **Vendor account settings** | AI toggle, backup region, integrations và retention config. | Mọi internal diagnostic copy của vendor. |
| **Connector/API inventory** | Endpoints, scopes, workloads và job schedules. | Nội dung file đã download offline hoặc vendor-onward transfers. |
| **Egress/network telemetry** | Destinations được quan sát qua những network paths được quản lý. | Cloud-to-cloud transfer ngoài network visibility; nội dung encrypted traffic. |
| **Vendor audit logs** | Export, user/admin access, sharing event tùy service. | Mọi background processor action và back-end copy. |
| **Storage/backup metadata** | Buckets, snapshots, object versions, lifecycle. | Tất cả bản copy trên vendor-managed systems khác. |
| **Privacy/security questionnaire** | Vendor declaration về retention, access, subprocessors. | Thực thi thực tế hoặc trạng thái account nếu chưa xác minh. |
| **Procurement/billing** | Shadow SaaS hoặc tính năng mới được mua. | Dữ liệu cụ thể hay volume đi qua service. |
| **Incident/DSAR cases** | Những bản copy trước đây bị bỏ sót. | Toàn bộ future copies sau thay đổi hệ thống. |

### Phân loại phát hiện

1. **KNOWN_ACTIVE:** cấu hình hoặc traffic/evidence cho thấy subprocessor tham gia hoạt động đang xét.
2. **KNOWN_POTENTIAL:** được vendor công bố/được cấp quyền nhưng chưa có bằng chứng active trong scope.
3. **DECLARED:** vendor/owner xác nhận một fact với source/date, chưa trực tiếp test.
4. **UNKNOWN:** thiếu thông tin đáng tin về role, region, retention, copy hoặc service.
5. **RETIRED:** đã ngừng flow nhưng có thể còn copies theo retention/backup.

Không dùng **KNOWN_POTENTIAL** để đếm “mọi hồ sơ đã được chuyển” hoặc **không có log** để kết luận “không có copy”. Khi subprocessor sử dụng hạ tầng hoàn toàn do họ quản trị, có thể chỉ có evidence theo hợp đồng và audit report; ghi rõ độ tin cậy thay vì tự dựng nguồn đo.

## 10. Contract và governance: quyền được chia sẻ tiếp

Một hệ xử lý qua subprocessor cần **một chuỗi trách nhiệm và ràng buộc** được xác định theo activity. Văn bản hợp đồng, nghĩa vụ pháp lý cụ thể và tiêu chí chấp nhận thay đổi phụ thuộc khuôn khổ áp dụng; tài liệu kỹ thuật không thay tư vấn pháp lý hoặc tự áp mọi nghĩa vụ giống nhau cho mọi nơi.

### Các điều khoản cần phối hợp review

| Chủ đề | Câu hỏi cần xác minh | Hệ quả đối với copy |
| --- | --- | --- |
| **Authorization to engage** | Processor có được sử dụng subprocessor này cho activity đã nêu không? | Không có approval/condition thì không tự mở flow. |
| **Purpose/instructions** | Bên nhận được thực hiện chính xác tác vụ gì? | Tránh dùng lại dữ liệu cho marketing, product analytics hoặc AI training ngoài scope. |
| **Categories and scope** | Chủ thể/fields/volume/regions nào? | Giới hạn dữ liệu ngay ở entry của mỗi subprocessor. |
| **Equivalent safeguards** | Bên nhận có security/data protection duties phù hợp không? | IAM, encryption, logging, incident, retention và deletion. |
| **Onward chain** | Subprocessor có quyền dùng một bên phụ khác không và dưới điều kiện nào? | Lập nested chain và notice/change review. |
| **Subprocessor changes** | Thông báo khi nào, quyền review/objection và cutover policy ra sao? | Không nhận vendor mới chỉ vì danh sách website đổi. |
| **Geography/transfers** | Processing/backup/support có thể ở đâu? | Ghi từng loại location, basis/controls cần đánh giá. |
| **Confidentiality/access** | Nhân viên/contractor nào có thể đọc plaintext? | Role/JIT/support session audit. |
| **Security/incident** | Phát hiện và thông báo sự cố, evidence assistance, timeline? | Hỗ trợ xác định copies bị ảnh hưởng và response. |
| **Data subject support** | Truy tìm, sửa, hạn chế, xóa hoặc cung cấp dữ liệu theo yêu cầu thế nào? | Cần mapping/target results per subprocessor. |
| **Return/deletion/termination** | Kết thúc dịch vụ có xóa/cấp lại dữ liệu và backup expiry không? | Offboarding không dừng ở token revoke. |
| **Audit/assurance** | Có report, audit rights, evidence về cấu hình/retention không? | Khi không quan sát runtime cần vendor evidence có date/scope. |

### Bằng chứng hợp đồng không giống bằng chứng execution

Văn bản có câu **“delete within contractual period”** cho biết một cam kết; để báo một target đã xóa cần biết **đối tượng, thời điểm, phương pháp, acknowledgment và giới hạn**. Một báo cáo audit vendor có thể kiểm chứng quy trình ở mức thiết kế/vận hành chung, nhưng chưa chắc chứng minh **specific subject_id đã purge khỏi backup**.

### Đăng ký trách nhiệm khi có tranh chấp

Một vấn đề thường gặp là **processor nói subprocessor phải xóa**, subprocessor lại chỉ nhận yêu cầu từ processor, còn data owner không có tài khoản để gọi API. Runbook phải xác định **contractual escalation owner, technical executor, evidence collector, SLA, fallback và liên hệ** trước khi xảy ra DSAR/incident.

## 11. Data flow edge: một lần chuyển cần khai báo gì?

Đối với mỗi **Processor A → Subprocessor B**, map cần một **flow_ref** theo một hoạt động cụ thể. Không ghi gộp “Support SaaS uses cloud providers” rồi coi là đủ.

| Thuộc tính | Ví dụ minh họa | Kiểm tra |
| --- | --- | --- |
| **source/destination** | helpdesk_workspace_01 → ai_summary_tenant_02 | Account/service identity có đúng không? |
| **purpose_ref** | summarize_current_support_case | Có authority/conditions hiện hành? |
| **data subjects** | Customers của tenant đã duyệt | Những tenant/subjects nào bị loại? |
| **fields/categories** | redacted issue_description, case_ref | Có nested/attachment/raw note không? |
| **transform** | drop direct contact IDs, replace reference | Trước hay sau khi gửi? |
| **channel** | API/TLS, cloud event, vendor internal integration | Ai giữ credential và quyền? |
| **flow direction** | A → B, không mặc định B → A | Có response/log/feedback traffic khác không? |
| **frequency/volume** | per-case on approved trigger | Có bulk retries/async replay? |
| **recipient role** | subprocessor within approved activity | Hợp đồng và chain đã review? |
| **processing location** | verified account region + known unknowns | Logs/DR/support ở đâu? |
| **copy creation** | prompt/output/logs/embedding | Có copy registry và TTL không? |
| **retention/deletion** | delete API, vendor expiry, restore guard | Source delete có propagate? |
| **evidence and owner** | TESTED config, vendor declaration dated | Còn missing facts, review due? |

### Một flow có thể tạo hai chiều dữ liệu

Khi API AI nhận prompt và trả summary, cần tách **input content sent** với **generated output returned**; subprocessor có thể vẫn giữ prompts/logs, còn processor lưu summary và cache. Không coi response “200 OK” là xác nhận input đã biến mất khỏi vendor.

### Event data cần xét retry và dead-letter queue

Nếu webhook thất bại và retry 12 lần, nhiều attempts không nhất thiết là 12 **logical copies**, nhưng **queue/DLQ, diagnostic logs và downstream dedup states** có thể giữ payload. Map cần tách **transfer attempts, accepted message, stored logical asset và actual delivered/replayed copies**.

## 12. Subprocessor copy register: cấu trúc tối thiểu

Một **copy_ref** đại diện cho một nhóm bản sao/logical artifact có lifecycle đồng nhất trong một recipient/service scope. Với raw/derived copies khác quyền hoặc retention, cần entries riêng.

| Field | Mục đích |
| --- | --- |
| **copy_ref / version** | Stable ID, version và mối quan hệ parent copy/flow. |
| **processor_ref / subprocessor_ref** | Pháp nhân/service và account/workspace được định danh. |
| **source_asset_ref** | Origin của dữ liệu, không sao raw record vào registry. |
| **parent_flow_ref** | Transfer/copy activity tạo ra bản sao. |
| **processing_purpose_ref** | Vì sao copy được tạo và sử dụng. |
| **subject_scope / tenant_scope** | Nhóm dữ liệu/case/tenant được phép; actual volume/limits. |
| **categories/classification** | Direct ID, free text, audit metadata, Restricted etc. |
| **transformation/derived_state** | Raw, redacted, pseudonymous, aggregate, embedding, log. |
| **storage/service/location** | Primary/DR/diagnostic region/ref, có trạng thái UNKNOWN khi thiếu. |
| **access and encryption** | Role, plaintext/ciphertext, key custody, reader capabilities. |
| **copy_type** | Primary record, backup, index, cache, export, log, AI prompt/output. |
| **creation_trigger/observed_at** | Vì sao tạo, khi phát sinh, bằng chứng thời điểm. |
| **retention_ref** | Trigger và lịch giữ theo mục đích/copy, hold management. |
| **deletion_method_ref** | API, expiry, vendor service ticket, key-disabling, manual follow-up. |
| **last_outcome/state** | Managed delete/readback/accepted/pending/unknown; không overclaim. |
| **evidence_ref/method** | Runtime, tested, contract declaration, support confirmation. |
| **owner/review_due** | Ai chịu trách nhiệm xem lại thay đổi. |

### Vì sao phải có bản copy con?

Ví dụ ticket file ở Subprocessor B có **original blob**, **thumbnail preview**, **search OCR text** và **backup version**. Nếu original DELETE thành công nhưng thumbnail/search index còn, ghi **child copy** hoặc copy group metadata riêng cho những thứ có lifecycle khác. Không phải cứ có cùng file_ref là một object đã được xóa ở mọi nơi.

### Dữ liệu inventory cũng cần bảo vệ

Copy register có thể tiết lộ **tenant, khách hàng, vendors, địa chỉ lưu, support cases và topology hệ thống**. Dùng **opaque IDs, restricted lineage map, encryption, access reviews và audit**; tránh lưu contact email/phone vào register để tiện tra cứu công khai.

## 13. Các kiểu bản sao theo lifecycle

| Copy | Trigger tạo | Mức độc lập với nguồn | Câu hỏi xóa cần trả lời |
| --- | --- | --- | --- |
| **Stored object** | Upload/write API. | Có thể tồn tại cho đến delete/TTL. | Xóa active object và version nào? |
| **Metadata database** | Resource create/update. | Có thể chứa giá trị nhỏ nhưng nhận diện được. | Deletion có cascade tới comments/refs? |
| **Replica** | Đồng bộ/replication. | Thường theo cluster lifecycle, có lag. | Replica có nhận tombstone, có restore độc lập? |
| **Cache/CDN** | Read-through/preview/distribution. | Theo TTL/invalidation, không nhất thiết xóa tức thì. | CDN key/purge strategy, edge expiry, response caching? |
| **Search/vector index** | Tokenize/embedding/index build. | Có thể chậm hơn deletion nguồn. | Index update/tombstone, derived vector lifecycle? |
| **Logging/monitoring** | Request/error/trace/operation. | Retention thường khác business data. | Raw payload có bị lưu và ai có thể query? |
| **Queue/DLQ** | Async delivery, retries. | Có thể replay sau khi nguồn xóa. | Message TTL, replay guard và DLQ cleanup? |
| **Backup/PITR** | Snapshot/WAL/DR replication. | Có thể immutable đến expiry. | Expiry, restore guard và key availability? |
| **Manual export** | User download, file share, support case. | Có thể nằm ngoài technical control. | Owner, recipient follow-up, unknown offline copies? |
| **AI derived asset** | Prompt, summary, embeddings, feedback. | Dẫn xuất có thể riêng purpose. | Data use settings, retention, reindex/model artifact review? |

### Cần phân biệt logical delete và physical purge

- **Access revoked:** user/token không đọc tiếp, chưa xóa stored data.
- **Processing restricted:** data còn nhưng không còn được dùng cho purpose cũ.
- **Soft-deleted/nonservable:** API/UI không hiển thị, có thể còn recycle bin.
- **Purge requested/accepted:** vendor nhận lệnh, chưa chứng minh xong.
- **Managed active copy deletion verified:** kiểm tra target không còn trong phạm vi API có quyền.
- **Backup expiry pending:** backup vẫn còn nhưng bị hạn truy cập, có restore guard.
- **Physical purge attested:** vendor có evidence/statement về phạm vi purge; phải ghi mức confidence.
- **UNKNOWN/external pending:** chưa đủ xác minh hoặc không kiểm soát offline.

Không dùng một Boolean **deleted=true** để đại diện cho mọi trạng thái.

## 14. Diagnostic logs và observability ở subprocessor

Một hệ chỉ gửi **customer_ref** tới API có thể vô tình ghi toàn **HTTP request/response body** ở application gateway, exception logger, APM, trace collector hoặc support tooling của subprocessor. Logs có retention, readers và locations khác business tables.

### Những thông tin thường bị rò

- Raw Authorization header, refresh tokens, API keys, session cookies.
- Email, phone, account/customer IDs, address, case notes.
- SQL statements chứa literal, stack traces với object serialization.
- File URL/signed URL, attachment content previews, input/output prompts.
- Sensitive error messages và debugging screenshots.
- Query parameters, user-agent/IP, actor/tenant correlation đủ để nối cá nhân.

### Thiết kế safe diagnostics

| Cần điều tra | Nên ghi | Không nên ghi mặc định |
| --- | --- | --- |
| **Request failed** | event code, service, correlation_ref, status class. | Full payload, auth header, real contact. |
| **Unauthorized read** | principal/workload_ref, policy result, object category. | Raw target data hoặc arbitrary user-supplied ID ở log rộng. |
| **Latency spike** | duration histogram, endpoint class, size band. | Raw SQL binds hoặc response body. |
| **AI call error** | model/service ref, safe token count band, error code. | Full ticket prompt, secret/attachment. |
| **Storage failure** | copy_ref, operation, provider response category. | Signed download URL, full bucket credentials. |

### Đừng đợi đến SIEM mới xóa dữ liệu thừa

Nếu subprocessor log raw payload vào queue trước khi redaction ở SIEM, data đã tạo thêm một bản copy trong pipeline. Cần **log minimization từ source/framework/gateway**, cấu hình **structured allowlists**, tránh log raw exception object, hạn privilege và TTL ở mọi hop. Nếu vendor không hỗ trợ chặn raw logging theo yêu cầu, ghi gap và cân nhắc giảm dữ liệu gửi ngay từ processor.

## 15. AI subprocessor: prompts, outputs, embeddings và secondary use

Khi SaaS dùng dịch vụ AI để tóm tắt support tickets, subprocessor có thể xử lý **prompts, user content, retrieved context, logs, embeddings, generated summaries hoặc feedback**. Việc “không lưu full text tại business DB” không chứng minh các dữ liệu này không còn.

### Ma trận AI copy

| Asset | Nguồn | Rủi ro | Cần kiểm tra |
| --- | --- | --- | --- |
| **Prompt content** | Ticket body/attachments, tool results. | Direct PII, cross-tenant context, secrets. | Redact/truncate/minimize trước input, recipient config. |
| **Model output** | Summary/decision/recommendation. | Có thể chứa hoặc suy ra sensitive details. | Classification, retention, human review khi high impact. |
| **Embeddings/vector index** | Text chunks/search/RAG. | Membership/linkage và retrieval leakage. | ACL per tenant/document, reindex/delete behavior. |
| **Inference telemetry** | Request count, token usage, error details. | Source IDs, prompts/response được log. | No raw content logging hoặc limited contract-backed retention. |
| **Evaluation/feedback data** | Human rating, prompt-output sample. | Secondary data reuse. | Purpose, opt-in/terms/account settings, expiry. |
| **Training/artifacts nếu được dùng** | Input/output trong điều kiện cụ thể. | Hard-to-reverse learning/reuse. | Contract/plan/data-use options, vendor evidence và mitigation. |

### Không đoán chính sách vendor

Một vendor/model/plan/region có thể có settings retention và training use khác nhau, và chúng có thể thay đổi. Ghi **product tier, account settings, feature state, source documentation date và reviewer**, không khẳng định chắc mọi nhà cung cấp AI **có** hoặc **không** sử dụng dữ liệu cho training nếu chưa xác minh.

### AI output là copy theo mục đích, không đương nhiên vô hại

Nếu summary nêu rằng một khách có vấn đề sức khỏe hoặc thông tin tài chính, nó vẫn có thể là dữ liệu nhạy cảm dù không chứa tên. Kết hợp với **case_ref, thời gian, workspace ACL hoặc ticket search** có thể nhận diện. Dùng **same-purpose access, masking/minimization, retention và deletion lineage**.

### Khi model artifact không có per-record delete API

Không báo “xóa training data khỏi model” nếu vendor chỉ xóa stored prompts. Phải phân biệt **input storage deletion, logs expiry, vector index removal, training use restriction và model artifact handling**; nếu không có cơ chế quan sát/xóa granular, escalate theo contract/risk và ghi **PARTIAL/UNKNOWN**.

## 16. Địa lý, data residency và onward transfer

Một vendor nói dữ liệu **được lưu tại một quốc gia/khu vực** có thể chỉ nói về **primary business storage**. Hạ tầng **DR, telemetry, CDN, support access, model inference, messaging service và subprocessor tiếp theo** có thể tạo những hoạt động có địa điểm khác.

| Location dimension | Ví dụ | Evidence mong muốn |
| --- | --- | --- |
| **Primary storage** | Account region do processor chọn. | Account config, vendor statement/contract theo scope. |
| **Backup/DR** | Secondary region/zone. | Replication/backup plan và lifecycle details. |
| **Compute/runtime** | Inference/search engine processing ở nơi khác. | Service/feature-specific regional processing evidence. |
| **Logging/diagnostics** | Observability vendor global/other region. | Log retention/location statement hoặc UNKNOWN. |
| **Support/admin access** | Nhân viên support truy cập từ nơi khác. | JIT access/location policy/audit theo khả năng. |
| **Subprocessor onward service** | Messaging, indexing, storage ở nested provider. | Approved recipient chain/region, data categories. |
| **External export** | Customer admin tải CSV tại nơi khác. | Sharing/recipient manifest, download audit nếu có. |

### Residency không chỉ là country code

Ghi **copy_ref → processing/storage/access location facts**, kèm method **OBSERVED/DECLARED/UNKNOWN**. Đừng lấy trụ sở vendor để suy nơi lưu hoặc tự coi encryption là đã giải quyết mọi vấn đề chuyển dữ liệu xuyên biên giới. Các yêu cầu pháp lý cụ thể phụ thuộc **data subjects, vai trò, quốc gia, loại transfer và cơ chế bảo vệ**.

### Một flow có thể có nhiều location

Ví dụ **contact_email** được lưu trong Processor A region X, gửi tới email subprocessor region Y, sao lưu theo vendor policy ở Z và được người nhận đọc từ nơi khác. Một trường **vendor.region=X** không mô tả đủ. Dùng **copy groups và flow locations** theo thực tế, không tự điền UNKNOWN bằng X.

## 17. Retention tại subprocessor: nhiều lịch giữ cùng tồn tại

Retention của một business record ở processor chính có thể ngắn hơn **log, cache, backup, legal/incident evidence, message retry hoặc export** tại subprocessor. Mục tiêu không phải bắt mọi copy có cùng TTL, mà bảo đảm **mỗi retention có purpose/trigger/owner, giới hạn truy cập và nghĩa vụ xử lý sau khi hết hạn**.

| Copy | Trigger bắt đầu | Trigger kết thúc cần xem xét | Lưu ý |
| --- | --- | --- | --- |
| **Primary business copy** | API create/upload. | Business purpose kết thúc hoặc policy/decision có hiệu lực. | Soft delete, recycle bin, dependent rows. |
| **Search/index** | Index build/update. | Source delete/expire, reindex hoặc index TTL. | Có thể có lag; tombstones cần propagate. |
| **Cache/CDN** | Response/preview cached. | TTL/invalidation/purge. | Edge copies có thể không bị xóa ngay lập tức. |
| **Queue/DLQ** | Message enqueued/retry. | Ack, dead-letter expiry, replay policy. | Stale message không được tái tạo nguồn sau deletion. |
| **Diagnostic log** | Request/error/telemetry event. | Security/operations retention schedule. | Nên tránh raw content; không mặc định có per-subject deletion. |
| **Backup/DR** | Snapshot/replication. | Recovery window/immutable expiry/hold. | Restore guard cần current deletion ledger. |
| **Support artifact** | Vendor hỗ trợ case. | Case closure + policy-backed timeframe. | Screenshots/log samples có thể chứa PII. |
| **External CSV/export** | User/download/job. | Purpose kết thúc/expiry, recipient cleanup. | Offline copies có thể ngoài technical control. |
| **AI prompt/output/index** | Inference, feedback, training nếu áp dụng. | Data-use/retention settings và processing decisions. | Model artifacts khác stored prompts. |

### Không dùng “keep until account deleted” làm lịch mặc định

Một integration có thể tồn tại nhiều năm dù chỉ phục vụ chiến dịch ngắn. Record-level retention hoặc **minimize-to-aggregate** có thể phù hợp hơn account-wide keep-forever. Nếu API không hỗ trợ TTL theo field/row, đánh giá **giảm field ngay trước upload, chia nhỏ dữ liệu theo purpose, xóa qua scheduled API hoặc thay service**; ghi technical gap và residual risk.

### Retention thật và tuyên bố của vendor

**Policy_configured** khác **last_purge_executed**, **backup_expiry_acknowledged** và **physical_purge_verified**. Copy register nên có **policy_ref, effective_at, last_verified_at, observed/configured state, next_due, hold state, evidence_ref**. Chỉ một DPA statement không chứng minh cụ thể từng bản đã hết hạn.

## 18. Xóa dữ liệu xuyên subprocessor chain

Xóa ở source/processor chưa đồng nghĩa xóa mọi bản **downstream**. Một yêu cầu xóa cần lập **target manifest** từ copy graph và triển khai theo quyền của các bên trong chuỗi.

~~~mermaid
flowchart TD
    E["Verified retention/deletion decision"] --> S["Scope: subject, tenant, activity, purpose, hold"]
    S --> MAP["Copy graph and processing recipient register"]
    MAP --> M[("Versioned deletion target manifest")]
    M --> P["Processor primary / attachments"]
    M --> I["Subprocessor index/cache"]
    M --> Q["Subprocessor queue/DLQ"]
    M --> A["AI prompts/outputs/vector index"]
    M --> B["Backup/DR and restore restrictions"]
    M --> X["External recipients and exports"]
    P --> L[("Per-target outcome ledger")]
    I --> L
    Q --> L
    A --> L
    B --> L
    X --> L
    L --> R{"Required targets reconciled?"}
    R -- "No" --> U["Pending, valid hold, vendor escalation or UNKNOWN"]
    R -- "Yes" --> D["Scoped disposition with evidence and limits"]
~~~

### Quy trình 11 bước

1. **Verify decision:** subject/tenant, action, legal/contract scope, identity và purposes liên quan.
2. **Tra xử lý:** source records → processor flows → subprocessor copies → nested recipients.
3. **Kiểm tra hold/retention** riêng cho từng copy; giữ đúng căn cứ không trao quyền dùng tiếp.
4. **Lập immutable manifest** gồm copy_ref, vendor account, record/opaque target, version, action, deadline và owner.
5. **Ngừng tạo bản copy mới**: disable future sync/exports/processing trái điều kiện.
6. **Thực thi scoped delete/restrict/purge** theo API/UI/contract, không dùng broad destructive action thiếu authorization.
7. **Nhận kết quả** và phân biệt HTTP accepted, logical nonservable, active-copy verified, backup expiry.
8. **Theo dõi downstream subprocessor acknowledgments** qua processor khi không truy cập trực tiếp.
9. **Chặn stale queue/CDC/restore** tái tạo record hoặc derived index từ data hết điều kiện.
10. **Escalate pending/unknown** và quyết định compensation theo mức rủi ro.
11. **Báo trạng thái đúng phạm vi**, evidence method, limitations và follow-up due dates.

### Bằng chứng API không bao phủ mọi nơi

Một API trả **204 No Content** có thể chứng minh endpoint xử lý DELETE theo semantic của vendor; không tự chứng minh **backup, audit logs, replicas, search index, external file downloads hoặc model artifacts** đều physical purge. Xác minh **copy-specific** hoặc ghi **DECLARED/UNKNOWN** với reason.

### Legal hold phải có giới hạn

Nếu copy phải giữ theo một yêu cầu hợp lệ, tách **restriction/access revocation, retention under hold, release review và future expiry**. Một nhãn hold không có owner/expiry review có thể tạo over-retention, và không tự cho phép sử dụng cho marketing, analytics hoặc training.

## 19. DSAR và yêu cầu xử lý dữ liệu theo chủ thể

Những workflow như **access, correction, restriction, portability hoặc deletion** có thể cần tìm dữ liệu ở subprocessor. Những quyền, ngoại lệ và thời hạn thực tế phụ thuộc luật/hợp đồng/hoạt động áp dụng; không giả rằng mọi bên xử lý đều trực tiếp nhận yêu cầu của cá nhân hoặc đều có API trả toàn bộ dữ liệu.

### Mapping định danh có quyền

Một customer có thể được ghi bằng **customer_ref ở nguồn, contact_id ở SaaS, object_ref tại storage, message_ref tại email service, ticket_ref tại AI app và profile_ref trong search**. Không nên ghép chỉ bằng email string khi có **alias, đổi email, shared inbox, address reuse hoặc tenant collision**.

| Thuộc tính mapping | Vì sao cần |
| --- | --- |
| **source_subject_ref** | Opaque identity đã xác minh tại hệ nguồn. |
| **processor_record_ref** | ID record trong đúng tenant/workspace processor. |
| **subprocessor_target_ref** | Target ID hoặc copy group cần xử lý downstream. |
| **source/destination tenant_scope** | Tránh xóa nhầm các account có IDs trùng. |
| **mapping_method/confidence** | API create receipt, trusted join, reviewed manual match. |
| **data category/purpose** | Scope đúng records/copies theo hoạt động. |
| **last_sync/version** | Xác định stale mapping và merge/split records. |
| **access/retention** | Vì mapping có khả năng tái nhận diện, cần bảo vệ. |

### Quy trình khi mapping chưa chắc

Nếu tìm được **hai contact_id có cùng email**, không gọi DELETE cả hai vì suy đoán. Mark **AMBIGUOUS**, dừng destructive step, xác minh bằng trusted source/account refs và review. Báo pending trong case ledger; một dữ liệu không thể xác minh không nên được “xử lý xong” nhờ fuzzy matching.

### Đường truy cập dữ liệu khác nhau

Subprocessor có thể không hỗ trợ query theo subject mà chỉ hỗ trợ xóa cả tenant/copy group hoặc expiry. Đánh giá **technical ability, proportionality, hold, processor assistance và constraints**; dùng operational alternatives khi phù hợp, không tự xóa toàn bộ bucket của các tenants khác.

## 20. Chống data resurrection khi restore, replay và resync

Một customer được xóa ở processor chính lúc T2 nhưng **backup từ T1, queue còn message T0 hoặc ETL snapshot T1** có thể tái tạo bản sao khi restore/job chạy lại. Đây là rủi ro lifecycle nghiêm trọng ngay cả khi các API DELETE trước đó đều thành công.

### Nguyên tắc independent current-state

**Current deletion/retention decisions** phải tồn tại ở nguồn tin cậy không bị rollback theo cùng backup cũ mà subprocessor restore. Khi restore dữ liệu, hệ phải **đọc current watermark/decision, apply restrictions, purge invalidated records, rebuild indexes và only then resume serving/egress**.

~~~mermaid
sequenceDiagram
    participant O as Data owner / approved decision
    participant L as Protected current deletion ledger
    participant P as Processor
    participant S as Subprocessor storage/index
    participant R as Recovery process
    O->>L: Record scoped deletion decision v5
    L->>P: Authorized target manifest
    P->>S: Delete/restrict affected current copies
    S-->>P: Scoped outcome and pending backup expiry
    R->>S: Restore historical snapshot from v3
    R->>L: Fetch current decisions and watermarks
    L-->>R: Subject/tenant/purpose restrictions v5
    R->>S: Reconcile expired/deleted records and derived copies
    R->>R: Validate no stale replay or external egress
    R-->>P: Restore allowed only after scoped verification
~~~

### Idempotent commands và version guards

Deletions cần **idempotency key** theo **decision_ref + target_ref + version**, không dùng chỉ email. Một delayed CREATE/UPDATE mang version cũ phải bị từ chối nếu tombstone/newer decision đã có. Consumer cũng cần kiểm tra **tenant and processing-purpose scope** ở execution time, không tin vào flag tự khai rằng request đã được phê duyệt trong stale event.

### Backup immutable không cần phá cấu trúc để “xóa ngay”

Nếu subprocessor có immutable recovery copy chưa hỗ trợ per-record deletion, có thể cần **restricted recoverability, expiry theo window và restore guard**, tùy obligations và contract. Phải ghi **BACKUP_EXPIRY_PENDING**, không nói physical purge. Crypto-erasure chỉ có nghĩa khi **key scope không ảnh hưởng dữ liệu cần giữ, không còn key copies, ciphertext/backup architecture phù hợp**, đã được review; một shared key delete có thể phá nhiều mục đích hợp lệ.

## 21. Thay đổi subprocessor chain: onboarding và notice

Vendors có thể thêm/bỏ subprocessor, đổi region, bật AI feature, chuyển logging vendor hoặc thay một cloud service mà ứng dụng của bạn không deploy code. Vì vậy **change monitoring** phải kiểm tra cả hợp đồng và account configuration.

| Trigger | Ảnh hưởng | Hành động |
| --- | --- | --- |
| **Subprocessor mới** | Một recipient/contract/location/copy mới. | Review purpose, data categories, authority, security và deletion. |
| **Thay service region** | Residency, cross-border, backup/support scope đổi. | Re-evaluate location facts và approved transfer controls. |
| **AI feature enabled** | Prompts, outputs, embeddings/logs có thể phát sinh. | New flow/copy mapping và data-use/retention review. |
| **Diagnostic setting đổi** | Raw payloads có thể vào logs. | Config test, vendor evidence, log minimization. |
| **New API/webhook integration** | Bên nhận mới hoặc data contract rộng hơn. | Field/row allowlist, recipient authorization, test. |
| **Subprocessor retired** | Access ngừng nhưng data/backups có thể còn. | Record lifecycle state RETIRED_PENDING_COPY_CLEANUP. |
| **Contract/subprocessor list update** | New terms/notice/objection process. | Owner review, approval/version và thời hạn phản hồi. |
| **New export/recovery feature** | Copy type và destinations mới. | Update register, retention and restore controls. |

### Đừng cho thay đổi vendor đi qua im lặng

Một website changelog hoặc notice email có thể chỉ báo danh sách toàn cầu. Cần xác định **feature thực dùng, tenant/plan/region, copy effect, whether prior data migrated và deadline**. Nếu cần quyết định trước khi sử dụng, đặt **PENDING_REVIEW/RESTRICTED** cho flow bị ảnh hưởng, không tự coi “đã có hợp đồng cũ” là approval mới.

### Versioning

Mỗi copy/recipient edge có **effective_from, version, supersedes_ref, approver_ref, evidence date và review_due**. Khi flow dừng, giữ lịch sử đủ cho incident/DSAR theo retention của metadata; không xóa dòng cũ khiến không thể lần ra một bản export đã tạo năm trước.

## 22. IAM, encryption và quyền truy cập plaintext

Một subprocessor copy cần được bảo vệ ở cả **data plane, control plane, key plane và human support plane**. Encryption at rest chỉ giảm một phần rủi ro nếu subprocessor application có quyền decrypt và support admin vẫn thấy plaintext.

| Control | Mục đích | Evidence cần |
| --- | --- | --- |
| **Tenant-scoped identity** | Không để tenant A đọc records tenant B. | Effective access tests, role/account mapping. |
| **Field/object restrictions** | Chỉ API/worker cần thiết thấy fields. | Permission/config và outbound contract tests. |
| **Workload-scoped credentials** | Hạn toàn bộ database export. | Token scope, owner, rotation/revocation status. |
| **TLS and endpoint verification** | Chống gửi nhầm/đọc trộm trên đường. | Config và test destination identity. |
| **Encryption at rest** | Hạn truy cập storage ngoài quyền. | Key custody, policy, encryption coverage. |
| **KMS grant and rotation controls** | Chặn decrypt ngoài workflow. | Key use metadata, grant logs, rotation/restore plan. |
| **Support access JIT** | Người vận hành chỉ xem khi có case/time window. | Case, approval, session/access events. |
| **Export/share controls** | Giảm bản sao offline và recipient phụ. | Download/export audit, link ACL, TTL. |
| **Security monitoring** | Detect access/export, permission drift, collector outage. | Coverage matrix, alerts và response SLA. |
| **Subprocessor chain review** | Kiểm soát onward data use. | Contract and account/service evidence theo phiên bản. |

### Token revocation không xóa stored copy

Thu hồi OAuth grant chặn các quyền truy cập tiếp theo theo cơ chế nền tảng, không thể xóa tự động CSV đã tải, prompt đã lưu hoặc backup. Khi offboarding, cần **revoke + stop sync + scoped copy deletion/expiry + recipient follow-up**.

### Field-level encryption và key possession

Nếu subprocessor chỉ giữ ciphertext mà không có khả năng giải mã, risk có thể khác trường hợp xử lý plaintext. Nhưng phải xem **metadata, key access, availability, backups, ciphertext correlation và algorithm/nonce lifecycle**. Nếu subprocessor cần xử lý nội dung (tìm kiếm/tóm tắt/email), có thể họ nhìn plaintext trong runtime; không tuyên bố “end-to-end encrypted” nếu thiết kế không bảo đảm.

## 23. DLP và egress controls qua nhiều nhà cung cấp

Data Loss Prevention (DLP), API gateway, content scanners, CASB/SSPM hoặc egress proxy có thể cung cấp controls, nhưng **không công cụ nào mặc nhiên thấy toàn bộ cloud-to-cloud processing**, nhất là các bản sao nội bộ vendor.

| Kênh | Điểm kiểm soát có thể dùng | Blind spot |
| --- | --- | --- |
| **Application REST/Webhook** | Source-side projection, recipient allowlist, schema contract tests. | Vendor internal onward calls ngoài quyền quan sát. |
| **SaaS export** | Role limits, export approval, logging, DLP nơi có hỗ trợ. | Offline CSV/downloads và screenshots. |
| **Email notification** | Template variables allowlist, attachment scanner, recipient verification. | Sent mailbox/recipient local copies. |
| **Cloud drive/share link** | ACL, guest restrictions, link expiry và classification. | Downloads trước khi revoke và duplicated files. |
| **AI API** | Pre-send redaction, prompt templating, trusted tool output filters. | Vendor logging, secondary use và derived artifacts. |
| **CDC/ETL/reverse ETL** | Field/row contracts, authn, tombstone guards. | Silent full-sync/config drift hoặc old queues. |
| **Vendor support diagnostics** | Restricted support bundle, synthetic/truncated evidence. | Internal subprocessor tools không công khai. |

### Field minimization trước phát hành

Một DLP detector có thể miss PII trong **free-text, encoded bytes, scanned PDF hoặc nested JSON**. Không dựa detector như quyền gửi toàn bộ payload. Cần **purpose-specific DTO/projection**, **deny unknown fields** và **restricted copy/recipient controls**; DLP là lớp bổ sung cho rò rỉ không mong muốn.

### Những dữ liệu không cần gửi thì không nên gửi

Nếu subprocessor làm **spam filtering trên transactional email**, có thể cần message content đã loại trường không liên quan, không cần toàn bộ profile khách hàng. Nếu vendor chỉ thực hiện **file storage**, không nhất thiết cần một bảng liên kết tất cả customer details và note history. Tách **function-specific data contracts** để giảm blast radius cho từng bên.

## 24. Kiểm chứng vendor: evidence method và giới hạn

Nhiều chi tiết copy ở hạ tầng SaaS không thể trực tiếp query từ tài khoản khách. Vì vậy quản trị tốt phải **nêu bằng chứng và giới hạn**, không giả một công nghệ kiểm soát hoàn toàn mọi vendor.

| Evidence method | Ví dụ | Mức có thể kết luận |
| --- | --- | --- |
| **OBSERVED** | Scoped API result hoặc account audit cho đúng copy/workspace. | Sự kiện/cấu hình có trong coverage và thời gian test. |
| **TESTED** | Synthetic marker đi đúng flow, được xóa/readback theo supported API. | Behavior trong điều kiện test, không khẳng định mọi backup/human path. |
| **RECONCILED** | Processor receipt + subprocessor ack + independent telemetry phù hợp. | Có thể đối chiếu một target/action cụ thể. |
| **DECLARED** | Vendor contract, report, support statement có date/scope. | Cam kết hoặc mô tả quy trình, chưa chắc là runtime fact. |
| **INFERRED** | Scope/access cho thấy subprocessor có thể đọc dữ liệu. | Potential exposure, không phải actual transfer. |
| **PARTIAL** | Primary copy deleted, backup expiry pending. | Một phần đã xử lý, còn target state khác. |
| **UNKNOWN** | Không có nơi lưu diagnostics hoặc downstream ack. | Phải ghi gap, owner, due date/risk treatment. |

### Effective evidence có tuổi đời

Một câu trả lời questionnaire năm trước có thể không phản ánh **AI feature vừa bật hoặc subprocessor thay đổi**. Copy register nên có **last_verified_at, source_version, account/service scope, evidence_owner, review_due và known gaps**. High-risk copies và changes quan trọng cần review theo risk-based cadence.

### Không tạo dữ liệu thật chỉ để kiểm thử

Để xác minh transform/retention, dùng **synthetic canary records và vendor test tenant** khi khả thi. Không gửi passport, real payment token hoặc private support notes cho subprocessor chỉ để xem họ có xóa được không.

## 25. YAML: policy-as-data cho subprocessor copies

YAML dưới đây mô tả **data contract, recipient/copy registry và governance** của một workflow support-ticket summarization. Các định danh đều là ví dụ giả; đây **không phải** config tự động cho một SaaS cụ thể. Policy cần được triển khai thông qua **approved vendor settings, API integration, identity/key controls, contracts, evidence và lifecycle workflow**.

~~~yaml
policy_ref: subprocessor_copy_control_demo
policy_version: 6
service_name: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Third-party
topic: Subprocessor copy
default_decision: deny
governance:
  business_owner_ref: support_process_owner
  data_owner_ref: customer_data_owner
  procurement_contract_owner_ref: vendor_management_owner
  security_owner_ref: data_security_owner
  privacy_owner_ref: processing_governance_owner
  processor_ref: approved_helpdesk_processor
  current_contract_ref: approved_support_processing_agreement
activity:
  purpose_ref: support_case_summary
  allowed_processing:
    - summarize_approved_open_case
  prohibited_reuse:
    - unrelated_marketing
    - unrestricted_customer_profiling
    - unapproved_model_training
  source_subjects:
    - authorized_tenant_customers
  required_authorization:
    - current_case_assignment
    - tenant_scope_verified_server_side
    - approved_subprocessor_feature_enabled
source:
  asset_ref: helpdesk_case_store
  processing_classification: Confidential
  row_scope: only_current_authorized_case
  allowed_source_fields:
    - issue_category
    - support_note_after_redaction
    - scoped_case_reference
  prohibited_source_fields:
    - direct_customer_contact
    - authentication_token
    - payment_reference
    - unrelated_case_history
    - unapproved_attachment
subprocessor:
  organization_ref: approved_ai_subprocessor_org
  service_ref: support_summary_inference
  account_ref: approved_processor_ai_tenant
  role_review_ref: reviewed_processor_subprocessor_relationship
  authorization_ref: current_approved_onward_processing
  allowed_endpoint_ref: verified_inference_endpoint
  known_processing_location_ref: reviewed_account_location
  diagnostics_location_ref: pending_vendor_evidence
  onward_uses_require_review: true
transfer:
  flow_ref: helpdesk_to_ai_case_summary
  version: 3
  direction: processor_to_subprocessor
  channel: authenticated_tls_api
  verified_workload_ref: helpdesk_summary_worker
  output_contract:
    - redacted_issue_text
    - scoped_request_reference
  unknown_fields: reject
  preserve_tenant_isolation: true
  no_raw_payload_in_general_logs: true
  deny_arbitrary_destination: true
  do_not_send_unapproved_attachments: true
copies:
  - copy_ref: ai_inference_input
    copy_type: transient_or_vendor_retained_prompt
    classification: Confidential
    retention_ref: approved_ai_input_retention
    deletion_method_ref: vendor_input_lifecycle_workflow
  - copy_ref: ai_summary_output
    copy_type: derived_personal_data_possible
    classification: Confidential
    retention_ref: approved_support_summary_retention
    deletion_method_ref: scoped_summary_delete
  - copy_ref: ai_diagnostics
    copy_type: diagnostic_metadata_or_content_if_present
    classification: Confidential
    retention_ref: reviewed_vendor_diagnostics_retention
    deletion_method_ref: vendor_declared_log_expiry
    evidence_state: DECLARED
  - copy_ref: ai_backup_group
    copy_type: backup_or_disaster_recovery
    classification: Confidential
    retention_ref: reviewed_vendor_backup_window
    deletion_method_ref: expiry_and_restore_guard
    evidence_state: DECLARED
deletion:
  propagate_current_source_decision: true
  source_to_copy_mapping_stored_restricted: true
  use_idempotent_scoped_target_actions: true
  verify_per_copy_outcomes: true
  prevent_replay_and_restore_resurrection: true
  report_external_unknowns: true
  prohibit_blanket_physical_purge_claim: true
security:
  require_encryption_at_rest_and_in_transit: true
  restrict_support_and_admin_access: true
  review_subprocessor_key_access: true
  protect_copy_register_and_audit: true
  audit_sensitive_export_and_credential_changes: true
assurance:
  review_contract_and_account_settings: true
  verify_synthetic_canary_field_contract: true
  record_evidence_method_and_date: true
  known_unknowns:
    - exact_diagnostic_processing_location_unverified
    - physical_per_subject_purge_of_immutable_backups_unverified
  review_triggers:
    - new_subprocessor_or_onward_recipient
    - region_or_data_use_policy_change
    - ai_feature_or_account_setting_change
    - new_sensitive_source_field
    - deletion_request_or_security_incident
    - backup_restore_or_contract_termination
~~~

### Cần tránh hai ngộ nhận

**YAML có rule cấm** không tự chặn SaaS vendor ghi prompts vào logs nếu account/product không hỗ trợ control đó. **YAML có retention_ref** cũng không tự tạo per-record deletion API. Mỗi trường phải kết nối với **enforcement point hoặc evidence/fallback**, và những phần chỉ dựa vendor declaration phải hiển thị đúng mức confidence.

### Thay đổi phải có effective version

Nếu AI service thêm optional OCR feature đọc attachments, cần tạo **new flow/copy version**, review purpose, fields, recipient, location, retention và privacy tests. Không sửa một list allowlist rồi gọi đó là approved chỉ vì code build pass.

## 26. JSON: copy inventory record và deletion outcome

Một copy record cần dễ tra theo **subject/flow/recipient** nhưng không chứa full raw content. Dùng opaque refs, protected identity mapping và trạng thái minh bạch.

~~~json
{
  "schema": "SubprocessorCopyRecord:v3",
  "copy_ref": "copy-demo-ai-prompt-042",
  "copy_group_ref": "support-summary-demo",
  "parent_flow_ref": "helpdesk_to_ai_case_summary",
  "source_asset_ref": "helpdesk_case_store",
  "source_tenant_scope_ref": "tenant-demo-A",
  "processor_ref": "approved_helpdesk_processor",
  "subprocessor_ref": "approved_ai_subprocessor_org",
  "subprocessor_account_ref": "approved_processor_ai_tenant",
  "purpose_ref": "support_case_summary",
  "classification": "Confidential",
  "categories": ["redacted_support_text", "scoped_case_metadata"],
  "derived": true,
  "copy_type": "vendor_processing_input",
  "location": {
    "primary_processing_ref": "reviewed_location",
    "diagnostic_location_ref": "UNKNOWN"
  },
  "retention_ref": "approved_ai_input_retention",
  "deletion_method_ref": "vendor_input_lifecycle_workflow",
  "last_evidence": {
    "method": "DECLARED",
    "source_ref": "approved_vendor_statement",
    "observed_at": "2026-11-30T09:00:00Z",
    "limitations": ["physical_backup_purge_not_individually_observed"]
  },
  "owner_ref": "support_vendor_owner",
  "state": "ACTIVE_REVIEWED"
}
~~~

Ví dụ outcome theo một yêu cầu xóa đã được xác minh:

~~~json
{
  "schema": "SubprocessorDeletionOutcome:v2",
  "decision_ref": "deletion-decision-demo-v5",
  "manifest_ref": "manifest-demo-042",
  "copy_ref": "copy-demo-ai-prompt-042",
  "target_ref": "vendor-target-opaque-demo",
  "target_version": 8,
  "requested_action": "DELETE_OR_RESTRICT_AS_APPLICABLE",
  "request_state": "ACCEPTED_BY_PROCESSOR",
  "active_copy_state": "VERIFICATION_PENDING",
  "backup_copy_state": "EXPIRY_PENDING_WITH_RESTORE_GUARD",
  "external_copy_state": "UNKNOWN",
  "valid_hold_ref": null,
  "request_evidence_ref": "protected-request-receipt-demo",
  "vendor_response_evidence_ref": "protected-vendor-ticket-demo",
  "owner_ref": "vendor_deletion_coordinator",
  "last_checked_at": "2026-11-30T10:00:00Z",
  "overall_report_state": "PARTIAL"
}
~~~

### Outcome cần theo sát semantic thật

**ACCEPTED_BY_PROCESSOR** chứng minh workflow nhận request, không có nghĩa subprocessor đã purge mọi copy. **VERIFICATION_PENDING** cho biết còn bước kiểm tra, không được đếm vào “physically deleted”. **Backup expiry pending** có thể là disposition phù hợp cho một immutable recovery layer có hạn dùng được duyệt, nhưng phải có **khả năng hạn chế truy cập và restore reconciliation**.

### Không lưu raw identity trong JSON manifest

Nếu deletion liên quan một subject, manifest có thể chứa **opaque target refs và protected lookup reference**. Không đưa email/passport/phone vào mọi event hoặc dashboard. Copy register là tài sản có thể tái liên kết người dùng, cần IAM, audit-of-audit và retention riêng.

## 27. SQL: registry quan hệ cho subprocessor và copies

Ví dụ dưới dùng cú pháp **gần PostgreSQL** để mô tả metadata model, không phải migration production đầy đủ. Phải bổ sung database privileges, schema versioning, tenants, contract refs, auditing, source integrity và storage design thực tế.

~~~sql
CREATE TABLE third_party_processors (
    processor_ref VARCHAR(120) PRIMARY KEY,
    organization_ref VARCHAR(120) NOT NULL,
    processing_role VARCHAR(40) NOT NULL,
    contract_ref VARCHAR(120),
    owner_ref VARCHAR(120) NOT NULL,
    lifecycle_state VARCHAR(32) NOT NULL,
    CHECK (processing_role IN (
      'PROCESSOR', 'SUBPROCESSOR', 'REVIEW_REQUIRED'
    ))
);

CREATE TABLE subprocessor_relationships (
    relationship_ref VARCHAR(120) PRIMARY KEY,
    parent_processor_ref VARCHAR(120) NOT NULL
      REFERENCES third_party_processors(processor_ref),
    child_processor_ref VARCHAR(120) NOT NULL
      REFERENCES third_party_processors(processor_ref),
    activity_ref VARCHAR(120) NOT NULL,
    authorization_ref VARCHAR(120),
    effective_from TIMESTAMPTZ NOT NULL,
    effective_until TIMESTAMPTZ,
    evidence_state VARCHAR(24) NOT NULL,
    CHECK (parent_processor_ref <> child_processor_ref),
    CHECK (evidence_state IN (
      'OBSERVED', 'TESTED', 'DECLARED',
      'INFERRED', 'PARTIAL', 'UNKNOWN'
    ))
);

CREATE TABLE subprocessor_flows (
    flow_ref VARCHAR(120) PRIMARY KEY,
    flow_version BIGINT NOT NULL,
    relationship_ref VARCHAR(120) NOT NULL
      REFERENCES subprocessor_relationships(relationship_ref),
    source_asset_ref VARCHAR(160) NOT NULL,
    source_tenant_scope_ref VARCHAR(120) NOT NULL,
    destination_account_ref VARCHAR(120) NOT NULL,
    purpose_ref VARCHAR(120) NOT NULL,
    recipient_ref VARCHAR(120) NOT NULL,
    classification_ref VARCHAR(60) NOT NULL,
    channel_ref VARCHAR(80) NOT NULL,
    region_ref VARCHAR(120),
    lifecycle_state VARCHAR(40) NOT NULL,
    last_verified_at TIMESTAMPTZ,
    review_due_at TIMESTAMPTZ
);

CREATE TABLE subprocessor_flow_fields (
    flow_ref VARCHAR(120) NOT NULL
      REFERENCES subprocessor_flows(flow_ref),
    field_ref VARCHAR(120) NOT NULL,
    field_classification_ref VARCHAR(60) NOT NULL,
    necessity VARCHAR(32) NOT NULL,
    transform_ref VARCHAR(120),
    PRIMARY KEY (flow_ref, field_ref),
    CHECK (necessity IN (
      'REQUIRED', 'CONDITIONAL',
      'TRANSFORM', 'PROHIBITED', 'UNKNOWN'
    ))
);

CREATE TABLE subprocessor_copies (
    copy_ref VARCHAR(120) PRIMARY KEY,
    parent_copy_ref VARCHAR(120)
      REFERENCES subprocessor_copies(copy_ref),
    source_flow_ref VARCHAR(120)
      REFERENCES subprocessor_flows(flow_ref),
    subprocessor_ref VARCHAR(120) NOT NULL
      REFERENCES third_party_processors(processor_ref),
    account_ref VARCHAR(120) NOT NULL,
    copy_type VARCHAR(80) NOT NULL,
    classification_ref VARCHAR(60) NOT NULL,
    processing_location_ref VARCHAR(120),
    retention_ref VARCHAR(120),
    deletion_method_ref VARCHAR(120),
    evidence_state VARCHAR(24) NOT NULL,
    owner_ref VARCHAR(120) NOT NULL,
    lifecycle_state VARCHAR(40) NOT NULL,
    last_verified_at TIMESTAMPTZ
);

CREATE TABLE subprocessor_copy_evidence (
    evidence_ref VARCHAR(120) PRIMARY KEY,
    copy_ref VARCHAR(120) NOT NULL
      REFERENCES subprocessor_copies(copy_ref),
    evidence_method VARCHAR(24) NOT NULL,
    source_ref VARCHAR(200) NOT NULL,
    observed_at TIMESTAMPTZ NOT NULL,
    reviewer_ref VARCHAR(120) NOT NULL,
    limitation_code VARCHAR(120)
);

CREATE TABLE subprocessor_deletion_targets (
    manifest_ref VARCHAR(120) NOT NULL,
    target_ref VARCHAR(120) NOT NULL,
    target_version BIGINT NOT NULL,
    copy_ref VARCHAR(120) NOT NULL
      REFERENCES subprocessor_copies(copy_ref),
    decision_ref VARCHAR(120) NOT NULL,
    requested_action VARCHAR(60) NOT NULL,
    request_state VARCHAR(40) NOT NULL,
    active_copy_state VARCHAR(40) NOT NULL,
    backup_copy_state VARCHAR(50) NOT NULL,
    valid_hold_ref VARCHAR(120),
    last_evidence_ref VARCHAR(120),
    updated_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (manifest_ref, target_ref, target_version)
);
~~~

### Schema chưa giải quyết mọi vấn đề

- **Multiple recipients, regions và subprocessor nesting:** cần tables/facts many-to-many theo scope/version, không ép mọi vendor vào một cột country.
- **Graph cycles:** một subprocessor relationship graph không nên có chu trình tự tham chiếu gây recursive traversal vô hạn; enforce qua service validation/recursive query khi add edges.
- **Historical effective relationships:** thay vendor phải giữ **validity interval**, audit changed rights và tránh dùng current relationship cho incident lịch sử.
- **Tenant/subject mapping:** đặt trong restricted registry riêng với permission, không đưa raw IDs vào bảng copy chung.
- **Copy-type enum và state transitions:** enforce bằng workflows, event constraints hoặc schema riêng; không trông chờ tên cột là đủ.
- **Audit retention:** schema này là governance metadata, cũng cần access, integrity, backup và deletion schedule.

### Không dùng FK làm bằng chứng copy đã xóa

Một dòng metadata có trạng thái EXPIRED hoặc không còn trong SQL registry không chứng minh object đã xóa tại vendor. Storage/event evidence và per-target outcome phải tách riêng. Tương tự, xóa dòng khỏi registry có thể làm mất lineage phục vụ incident/deletion; retire có kiểm soát, giữ lịch sử phù hợp.

## 28. SQL: truy vấn impact, thiếu retention và evidence gaps

### 28.1. Xác định subprocessor nào có khả năng nhận field

~~~sql
SELECT
    f.flow_ref,
    f.destination_account_ref,
    f.purpose_ref,
    f.classification_ref,
    x.field_ref,
    x.necessity
FROM subprocessor_flows AS f
JOIN subprocessor_flow_fields AS x
  ON x.flow_ref = f.flow_ref
WHERE x.field_ref = :reviewed_field_ref
  AND f.lifecycle_state = 'ACTIVE_APPROVED';
~~~

Đây là truy vấn **data contract/potential exposure**, không chứng minh field đã được gửi trong mọi execution. Kết quả cần đối chiếu **API payload, log evidence, vendor account/feature state, export receipts** để đánh giá actual affected records.

### 28.2. Tìm copies thiếu retention hoặc deletion path

~~~sql
SELECT
    copy_ref, subprocessor_ref, account_ref,
    copy_type, classification_ref,
    retention_ref, deletion_method_ref,
    evidence_state, owner_ref
FROM subprocessor_copies
WHERE lifecycle_state IN ('ACTIVE', 'REVIEW_REQUIRED')
  AND (
       retention_ref IS NULL
       OR deletion_method_ref IS NULL
       OR evidence_state IN ('PARTIAL', 'UNKNOWN')
  );
~~~

Đây là danh sách **review candidates**, không tự khẳng định vi phạm. Có thể có copy chịu immutable backup window hợp lệ; cần owner rationale, expiry, access restrictions và restore controls.

### 28.3. Xem các target deletion còn pending

~~~sql
SELECT
    manifest_ref, copy_ref, target_ref,
    requested_action, request_state,
    active_copy_state, backup_copy_state,
    last_evidence_ref, updated_at
FROM subprocessor_deletion_targets
WHERE manifest_ref = :approved_manifest_ref
  AND (
       active_copy_state <> 'VERIFIED_WITHIN_SCOPE'
       OR backup_copy_state NOT IN (
           'EXPIRED_VERIFIED', 'NOT_APPLICABLE'
       )
  )
ORDER BY copy_ref, target_ref;
~~~

Một target có active copy VERIFIED nhưng backup pending vẫn xuất hiện; điều này tránh báo complete sai. **Không coi mọi backup phải xóa vật lý ngay** nếu policy/immutable retention cho phép phương án khác; reconcile theo disposition đúng và ghi scope.

### 28.4. Tìm relationships/evidence đã hết hạn review

~~~sql
SELECT
    f.flow_ref, r.parent_processor_ref, r.child_processor_ref,
    f.purpose_ref, f.review_due_at, f.last_verified_at
FROM subprocessor_flows AS f
JOIN subprocessor_relationships AS r
  ON r.relationship_ref = f.relationship_ref
WHERE f.lifecycle_state = 'ACTIVE_APPROVED'
  AND (
       f.review_due_at < :trusted_now
       OR f.last_verified_at IS NULL
       OR r.evidence_state IN ('PARTIAL', 'UNKNOWN')
  );
~~~

### 28.5. Không purge metadata khi một subprocessor nghỉ

~~~sql
UPDATE subprocessor_flows
SET lifecycle_state = 'RETIRED_PENDING_COPY_CLEANUP',
    review_due_at = :approved_retirement_review_due
WHERE flow_ref = :approved_flow_ref
  AND lifecycle_state = 'ACTIVE_APPROVED';
~~~

Update trên registry **không revoke OAuth/token**, không xóa log/backup hay gửi yêu cầu tới vendor. Offboarding workflow phải thực thi các bước đó và lưu evidence.

## 29. Java/Spring Boot: kiểm soát onward egress trước subprocessor

Ứng dụng có quyền kiểm soát một connector **Processor → Subprocessor** nên đảm bảo **purpose/tenant/field/recipient authorization tại backend**, thay vì để caller tự chọn toàn bộ record hoặc URL. Với SaaS closed-box không cho tùy chỉnh connector, thiết kế cần dựa vào **vendor config/contract/feature restrictions**, không giả rằng code của mình kiểm soát nội bộ vendor.

### Request và payload có field contract hẹp

~~~java
package com.example.thirdparty;

public record RequestSupportSummary(
    String approvedCaseRef,
    String approvedFlowRef
) {}

public record MinimalSummaryInput(
    String scopedCaseRef,
    String redactedIssueText,
    String safeIssueCategory
) {}

public record TransferReceipt(
    String transferRef,
    String flowRef,
    String state,
    String safeCorrelationRef
) {}
~~~

**Không** nhận arbitrary **destination_url, tenant_override, external_model_id, fields, account_token** từ client. DTO không có **customer email/phone, raw attachment, payment reference hoặc full profile**. Nếu cần thêm data field, phải thay đổi contract/version và review đúng purpose.

### Service thực thi có scope

~~~java
package com.example.thirdparty;

import org.springframework.stereotype.Service;

@Service
public class SubprocessorSummaryTransferService {

    private final OnwardProcessingPolicy policy;
    private final ApprovedSubprocessorFlowRegistry flowRegistry;
    private final AuthorizedCaseProjectionRepository cases;
    private final ProtectedSubprocessorConnector connector;
    private final SafeCopyAuditWriter audit;

    public SubprocessorSummaryTransferService(
        OnwardProcessingPolicy policy,
        ApprovedSubprocessorFlowRegistry flowRegistry,
        AuthorizedCaseProjectionRepository cases,
        ProtectedSubprocessorConnector connector,
        SafeCopyAuditWriter audit
    ) {
        this.policy = policy;
        this.flowRegistry = flowRegistry;
        this.cases = cases;
        this.connector = connector;
        this.audit = audit;
    }

    public TransferReceipt submit(
        TrustedSupportWorkload actor,
        RequestSupportSummary request
    ) {
        VerifiedOnwardScope scope =
            policy.requireCurrentAuthorizedScope(
                actor, request.approvedCaseRef(),
                request.approvedFlowRef()
            );

        ApprovedSubprocessorFlow flow =
            flowRegistry.requireActiveRecipientAndContract(scope);

        AuthorizedMinimalCase caseData =
            cases.requireScopedProjection(scope);

        // Redaction is enforced before calling a downstream recipient.
        MinimalSummaryInput payload = new MinimalSummaryInput(
            caseData.scopedCaseRef(),
            caseData.approvedRedactedIssueText(),
            caseData.safeIssueCategory()
        );

        policy.requireOnlyAllowedFieldsAndProcessingMode(
            scope, flow, payload
        );

        // The connector resolves a trusted endpoint and workload credential.
        TransferReceipt receipt =
            connector.sendOrEnqueueIdempotently(
                scope, flow, payload
            );

        audit.recordSafeTransferMetadata(
            scope, flow.flowRef(), receipt.transferRef(),
            receipt.state()
        );
        return receipt;
    }
}
~~~

### Giới hạn của code minh họa

Code **không biên dịch độc lập**: TrustedSupportWorkload, OnwardProcessingPolicy, ApprovedSubprocessorFlowRegistry, AuthorizedCaseProjectionRepository, ProtectedSubprocessorConnector, SafeCopyAuditWriter và related records/interfaces cần triển khai. Để đưa vào production phải có **authn, current tenant/object/purpose authorization, approved endpoint/certificate, mTLS/TLS, key/credential vault, rate/volume limits, outbox, retries, current-state revalidation và audit reliability**.

### Kiểm tra lại khi gửi thực tế

Job có thể nằm queue lâu sau khi approval bị thu hồi hoặc source record bị xóa. Khi worker thực thi, phải kiểm tra **effective flow version, tenant/purpose, current deletion decisions, recipient account và field contract**; hoặc dùng **immutable scoped manifest + short validity window + revocation checks**. Không dùng một cờ đã phê duyệt ở thời điểm enqueue như authority vô thời hạn.

### Không ghi payload vào exception logs

HTTP client/ORM có thể log request body, Authorization header, raw JSON hoặc signed URL khi lỗi. Chỉ ghi **safe action/transfer refs, operation class, error code, HTTP status class và retry state**. Nếu forensic capture thật sự cần, phải có controlled case/TTL/restricted evidence store, không mặc định đưa raw content vào SIEM.

## 30. Java: deletion orchestrator qua nhiều target

Ứng dụng có thể điều phối deletion và theo dõi outcomes nhưng **không tự có quyền xóa sâu vào mọi subprocessor**. Khi thiếu API/permission, workflow phải tạo **vendor support/contract escalation**, không giả bằng chứng.

### DTO của deletion target và outcome

~~~java
package com.example.thirdparty;

public record ScopedDeletionTarget(
    String manifestRef,
    String targetRef,
    long targetVersion,
    String copyRef,
    String approvedAction,
    String verifiedTenantScopeRef
) {}

public record SafeDeletionOutcome(
    String manifestRef,
    String targetRef,
    String requestState,
    String activeCopyState,
    String backupCopyState,
    String evidenceRef
) {}
~~~

### Pseudocode điều phối

~~~java
package com.example.thirdparty;

import org.springframework.stereotype.Service;

@Service
public class SubprocessorDeletionCoordinator {

    private final CurrentDeletionPolicy policy;
    private final ProtectedCopyGraphRegistry graph;
    private final AuthorizedDeletionTargetExecutor executor;
    private final DeletionOutcomeLedger ledger;

    public SubprocessorDeletionCoordinator(
        CurrentDeletionPolicy policy,
        ProtectedCopyGraphRegistry graph,
        AuthorizedDeletionTargetExecutor executor,
        DeletionOutcomeLedger ledger
    ) {
        this.policy = policy;
        this.graph = graph;
        this.executor = executor;
        this.ledger = ledger;
    }

    public void execute(
        TrustedDeletionDecision decision
    ) {
        VerifiedDeletionScope scope =
            policy.requireVerifiedCurrentDecision(decision);

        // May include processor, subprocessor, caches, indexes and backups.
        ImmutableDeletionManifest manifest =
            graph.requireVersionedTargetManifest(scope);

        policy.preventUnapprovedFutureReuse(scope, manifest);

        for (ScopedDeletionTarget target : manifest.targets()) {
            policy.requireTargetScopeAndHoldDisposition(
                scope, target
            );

            // Idempotency: decision + copy + target + targetVersion.
            SafeDeletionOutcome outcome =
                executor.deleteRestrictOrEscalate(
                    scope, target
                );

            // Store request/active/backup outcomes separately.
            ledger.appendVerifiedStatusEvidence(scope, outcome);
        }

        ledger.reconcilePendingUnknownAndBackupTargets(
            scope, manifest
        );
    }
}
~~~

Các tên class/interface là abstractions minh họa, **không có implementation các vendor APIs**. Production workflow phải có **transactional state/outbox, retries with backoff, authenticated vendor connectors, scoped idempotency, hold review, independent current deletion ledger, access and exception handling, deadlines, reconciliation và escalation**.

### State machine per target

~~~text
IDENTIFIED
 -> VALIDATED_SCOPE
 -> QUEUED
 -> SENT_TO_PROCESSOR
 -> ACCEPTED_BY_VENDOR
 -> ACTIVE_COPY_NON_SERVABLE
 -> ACTIVE_COPY_VERIFIED_WITHIN_SUPPORTED_SCOPE

Possible independent states:
  DEFERRED_VALID_HOLD
  BACKUP_EXPIRY_PENDING
  DOWNSTREAM_ACK_PENDING
  VENDOR_ACTION_UNSUPPORTED
  REQUIRES_HUMAN_REVIEW
  UNKNOWN
  FAILED_RETRYABLE
  FAILED_PERMANENT_WITH_ESCALATION
~~~

Không xóa các trạng thái pending bằng cách gắn COMPLETED ở manifest cấp cao. Một manifest hoàn thành khi các **required targets** được disposition theo policy, có explicit exceptions và evidence; kết luận phải nêu **scope và limitation**.

### Race conditions

Một update mới có thể tới subprocessor sau DELETE nếu queue cũ còn chạy. Sử dụng **version/tombstone checks, ordered event processing khi cần, retry idempotency, current eligibility at worker execution**, và kiểm tra actual state sau restoration. Một lệnh DELETE gửi lặp không giải quyết được writer tiếp tục recreating.

## 31. Audit và reconciliation đa nguồn

Một chuỗi copy tạo ra **technical events, contract decisions, business processing và vendor outcomes**. Audit đủ dùng phải cho phép ghép chúng bằng **stable refs**, không cần lưu raw PII.

| Event type | Phải chứng minh gì? | Nguồn |
| --- | --- | --- |
| **FLOW_APPROVED** | Data owner/phạm vi/purpose/recipient/version. | Governance decision system. |
| **ONWARD_TRANSFER_REQUESTED** | Trusted workload, target, safe data categories. | Processor integration/app. |
| **SUBPROCESSOR_ACCEPTED** | Vendor endpoint/account chấp nhận message/action. | Connector/API receipt. |
| **COPY_CREATED_OR_DECLARED** | Asset/copy group hoặc vendor lifecycle được ghi nhận. | Vendor API/config/contract. |
| **COPY_ACCESS_OR_EXPORT** | User/workload đọc/xuất trong coverage. | SaaS/storage audit, DLP/CASB khi hỗ trợ. |
| **COPY_DELETE_REQUESTED** | Decision/ref, target/action/version. | Deletion coordinator. |
| **COPY_DELETE_ACKNOWLEDGED** | Vendor nhận xóa, semantic rõ. | Scoped vendor response/support case. |
| **ACTIVE_COPY_VERIFIED** | Đích không còn trong query/readback được hỗ trợ. | Approved target verification. |
| **BACKUP_EXPIRED_OR_RESTORED** | Recovery copy lifecycle/restore guard. | Vendor/control-plane evidence. |
| **POLICY_OR_RECIPIENT_CHANGED** | Subprocessor, region, data-use/settings đổi. | Contract/config monitoring. |

### Chuỗi bằng chứng không phải chuỗi suy đoán

**APPROVED → REQUESTED → ACCEPTED → STORED → PROCESSED → EXPORTED → DELETED** có thể diễn ra ở nhiều hệ với time skew. Nếu chỉ có **REQUESTED và ACCEPTED**, không tự thêm **DELETED** vì business workflow đã kết thúc. Dùng **event time, received time, authenticated source, signed/ref-linked evidence, correlation/version và gap statuses**.

### Audit-of-audit

Ai có thể xem **subject-to-copy mapping, DSAR manifests, incident evidence, vendor contracts**? Audit các lượt đọc/export/update quyền của governance registry, áp **case-scoped access và retention**, không để bảng lineage trở thành directory lộ dữ liệu cá nhân.

### Immutability có giới hạn

Một append-only log trong cùng database mà admin có thể xóa/sửa không tự tamper-proof. Có thể dùng **independent audit store, WORM/immutable retention, integrity hashes/signatures và protected anchors**, nhưng cần test failure domains và chain-of-custody. Integrity of recorded events **không chứng minh source đã ghi đủ mọi copy action**.

## 32. Vendor onboarding và offboarding theo copy lifecycle

### Khi đưa một subprocessor vào hoạt động

1. **Purpose/need:** vì sao service cần data, có lựa chọn không chuyển/transform trước khi gửi không?
2. **Role chain:** ai là processor/subprocessor trong hoạt động, ai quyết định source/recipient.
3. **Categories/fields:** bản dữ liệu nào được phép; cấm secrets/unnecessary identifiers.
4. **Account/workspace:** đúng tenant, environment, region và feature flags.
5. **Contract/change mechanism:** scope, onward parties, incident, retention, termination và evidence assistance.
6. **IAM/security:** roles, support access, workload tokens, encryption/key access, audit availability.
7. **Copy inventory:** primary, search, backup, logs, caches, exports, AI derivatives.
8. **Deletion design:** API/method/backup expiry/DSAR assistance và restore guard.
9. **Synthetic tests:** field allowlist, recipient identity, no unauthorized egress và supported deletion tests.
10. **Approve/version:** review owner, evidence and known gaps; monitor new subprocessor changes.

### Khi kết thúc hợp tác hoặc rút một subprocessor

1. Ngừng **new writes, ingestion, scheduled sync, webhook/retries và purpose use**.
2. Revoke **API tokens/OAuth/keys, support/guest accesses** khi không còn cần; xác minh thực tế.
3. Kiểm kê **stored assets, derived outputs, copies, logs, downloads và backups**.
4. Xét **retention/valid hold** từng target, không xóa tùy tiện evidence đang có nghĩa vụ giữ.
5. Lập **export/return/deletion manifest** đúng tenant/subject scope.
6. Thực thi **target deletion/restriction/vendor support workflow**, ghi results.
7. Theo dõi **subprocessor onward recipients** và chain-specific confirmation.
8. Quản lý **immutable backup expiry, restore prohibitions, access and key policies**.
9. Đóng account/contract sau khi **required outcomes** được disposition phù hợp.
10. Giữ **historical metadata/evidence** đúng lịch, không giữ raw exports làm audit.

### Exit plan không thể chỉ là download và xóa account

Một SaaS có thể mất quyền truy cập trước khi bạn lấy được **lineage/manifest và xóa các bản liên quan**; do đó nên thiết kế **termination assistance, export/deletion endpoints, retention guarantees và evidence handoff** từ onboarding. Nếu account đã bị khóa và không có API, vendor management phải có đường escalation.

### Retired không có nghĩa erased

Đổi flow state thành **RETIRED_PENDING_COPY_CLEANUP** nếu vẫn còn backups/exports/third-party copies. Chỉ gắn fully disposed sau khi xác minh đúng phạm vi; **UNKNOWN** có thể vẫn tồn tại khi vendor không có cơ chế xác minh offline.

## 33. Incident response khi subprocessor copy bị lộ

Khi vendor thông báo sự cố, phát hiện public link hoặc có dấu hiệu **privileged access/bulk export** ở subprocessor, điều tra phải dựa trên **data/recipient/copy graph theo thời điểm xảy ra**, không chỉ danh sách vendors hiện hành.

### Runbook 12 bước

1. **Xác nhận sự kiện và nguồn:** alert, vendor notice, log, ticket, thời điểm và mức chắc chắn.
2. **Contain:** thu hồi quyền/API scopes, khóa public link, tắt flow hoặc hạn egress theo authority; tránh xóa chứng cứ quan trọng.
3. **Lưu chứng cứ protected:** original notice, contract/version, account settings, audit events, affected copy/flow refs và chain-of-custody.
4. **Định vị đúng account/region/feature:** nhiều sản phẩm cùng vendor có phạm vi xử lý khác nhau.
5. **Tra graph tại incident time:** active/retired subprocessors, onward recipients, source categories, tenants và copy types.
6. **Phân loại exposure:** OBSERVED reads/downloads, potential access do roles/scopes, unknown log gaps.
7. **Xác định downstream scope:** backups, index, logs, AI derivatives, exports và sub-subprocessors.
8. **Điều tra key/credential plane:** grants, token use, reset/rotate/revoke theo approved process.
9. **Đánh giá nghĩa vụ thông báo và hỗ trợ:** legal/privacy/security/contract owners phối hợp theo luật và hợp đồng áp dụng.
10. **Remediate copies:** restricted access, delete/rotate/rebuild theo decision; track per-target results.
11. **Khôi phục có kiểm soát:** validate current purpose/deletion policies, no stale restoration, DLP, audit.
12. **Post-incident:** update copy map, vendor controls, detection gaps, contracts, tests và owners.

### Observed vs potential impact

Nếu vendor log ghi **hai lần truy cập** trong khi một service account có quyền đọc toàn bộ customer dataset, không khẳng định toàn bộ dataset đã bị tải; cũng không giới hạn chắc chắn vào hai records nếu audit coverage thiếu. Báo **observed facts, maximum plausible/potential scope, uncertainty, evidence age và assumptions**.

### Đừng tạo bản copy mới khi điều tra

Investigator không nên export **toàn bộ CRM records** vào incident ticket chỉ để minh họa. Ưu tiên **counts, category labels, restricted opaque refs, recipient names, time ranges và protected evidence links**. Raw forensic samples nếu cần phải được giữ **trong evidence store hạn quyền**, với purpose và TTL riêng.

### Vendor incident notice cần đọc kỹ

Thông báo “affected service” không tự có nghĩa account cụ thể bị ảnh hưởng; ngược lại một incident chỉ công bố ở cloud infrastructure có thể ảnh hưởng logs/backups không thể quan sát từ customer console. So khớp **service/feature/region/time/config/account/tenant** với actual mapping, xác nhận facts qua vendor channel và ghi UNKNOWN.

## 34. Risk scoring và ưu tiên remediation

Không phải mọi subprocessor copy có rủi ro bằng nhau. Dùng **độ nhạy × volume/linkability × quyền truy cập × xử lý ngoài mục đích × retention × monitoring gaps × khả năng xóa** để ưu tiên review.

| Dimension | Câu hỏi |
| --- | --- |
| **Classification** | Public/Internal/Confidential/Restricted, free text/secrets/identity documents? |
| **Volume** | Một case đã redacted hay bulk toàn tenant/customer base? |
| **Linkability/aggregation** | Join với attributes/copies khác có thể xác định cá nhân? |
| **Purpose fit** | Có thực sự cần fields/rows cho chức năng subprocessor? |
| **Onward recipients** | Có nested/unknown vendors, support và external exports? |
| **Region and controls** | Nơi lưu/xử lý có evidence, transfer/security conditions đã review? |
| **Access/key exposure** | Ai có plaintext, bulk export, support JIT, keys? |
| **Data-use changes** | AI training/analytics hoặc independent purpose ngoài dự kiến? |
| **Retention and reversibility** | Backup immutable, log/raw prompt, delete API, restore guard? |
| **Observability** | Evidence method, log coverage, vendor confidence, review age? |
| **Incident response** | Vendor contact, notify/escalate, evidence and remediation SLA? |

### Hard prohibition đi trước risk score

Nếu flow **không được phép theo purpose, contract, data category hoặc recipient policy**, không dùng điểm rủi ro thấp để hợp thức hóa. **Allow/deny** cần được quyết định riêng; score chỉ giúp sắp xếp **review/mitigation** trong các trường hợp có quyền sử dụng nhưng còn rủi ro.

### Ví dụ định tính

| Tình huống | Ưu tiên gợi ý | Vì sao |
| --- | --- | --- |
| AI subprocessor nhận raw health notes và dùng retention UNKNOWN. | Cao | Sensitive, secondary use/backup/monitoring unknown. |
| Cloud object store chứa file đã mã hóa với access/key controls, retention verified. | Tùy scope, có thể thấp hơn. | Giảm plaintext risk nhưng còn metadata/backup/location. |
| Email provider nhận full ticket thread thay 2 variables. | Cao | Field minimization fail và sent copies khó revoke. |
| Search index chỉ có synthetic test data, TTL/ACL tested. | Thường thấp hơn nếu thật synthetic. | Ít exposure tới người thật, nhưng vẫn cần controls. |
| Unknown offline CSV của partner sau termination. | Cao hoặc cần điều tra ngay. | Không còn direct control, retention/recipient evidence thiếu. |

Đây là **minh họa**, không phải xếp hạng cuối cho mọi môi trường. Các case high-risk cần business/security/privacy owners đánh giá dữ liệu và obligations cụ thể.

## 35. KPI và dashboard về subprocessor copies

Chỉ số cần có **denominator, evidence method và scope**. Một bảng vendor đã được review 100% không chứng minh mọi backup/diagnostic copy đã kiểm kê.

| KPI | Ý nghĩa | Sai lầm cần tránh |
| --- | --- | --- |
| **Processor/subprocessor chain coverage** | Flows có recipient/role chain được nhận diện. | Không thấy cloud-to-cloud flows rồi gọi 100%. |
| **Purpose-to-copy mapping coverage** | Copies có purpose/owner/contract. | Purpose_ref tồn tại nhưng không được enforce. |
| **Field contract coverage** | Onward flows có allowlist/transformation và test. | Vendor config thay đổi sau test không được review. |
| **Unknown subprocessor rate** | Số flow/copy thiếu recipient hoặc vai trò. | UNKNOWN được tính PASS. |
| **Evidence freshness** | High-risk facts còn trong review window. | Screenshot cũ chứng minh current settings. |
| **Processing-location confidence** | Copies có primary/backup/diagnostic location evidence. | Trụ sở vendor = storage region. |
| **Sensitive copy retention coverage** | Copies có owner, schedule, deletion/restore method. | Có TTL field = đã purge thực tế. |
| **Deletion target reconciliation** | Targets có verified disposition hoặc valid pending/hold. | Accepted request = physically erased. |
| **Over-sharing findings** | Flows gửi fields/rows ngoài purpose contract. | Low finding count khi scanner không phủ channel. |
| **AI/diagnostic data-use controls** | Feature/plan/account và logs/use settings được review. | Một model/provider policy áp cho mọi plan. |
| **Privileged export exposure** | Access/export roles được review, có monitoring. | Không có export log = không có export. |
| **Offboarding cleanup** | Retired flows có closed credentials/copy follow-up. | Disable OAuth = xóa hết. |
| **Backup restore anti-resurrection** | Restore tests áp current decision ledger. | Có backups mới nghĩa là an toàn. |
| **Vendor incident evidence completeness** | Incident cases có copy impact scope và gaps. | 100% tickets closed = mọi fact known. |

### Công thức với phạm vi rõ

~~~text
subprocessor_chain_mapping =
  discovered_active_onward_flows_with_reviewed_role_and_recipient_chain
  / discovered_active_onward_flows_in_scope

sensitive_copy_retention_coverage =
  discovered_sensitive_copy_groups_with_owner_schedule_and_deletion_path
  / discovered_sensitive_copy_groups

tested_onward_field_contract_rate =
  active_high_risk_onward_flows_with_current_field_contract_test
  / discovered_active_high_risk_onward_flows

deletion_manifest_disposition_rate =
  required_targets_with_current_verified_outcome_or_valid_defer
  / required_targets_on_approved_manifests

fresh_evidence_coverage =
  high_risk_copy_facts_verified_within_review_window
  / discovered_high_risk_copy_facts_in_scope
~~~

Khi denominator bằng 0, báo **NOT_APPLICABLE/NO_DATA**, không mặc định 100%. Dashboard phải ghi **discovered scope, coverage sources, owner, assessment date, unknowns, pending vendor requests, target type và evidence state**.

### Dashboard không được trở thành danh bạ dữ liệu nhạy cảm

Hiển thị **copy_ref, flow_ref, classification, vendor/account, coarse count/volume bands, retention/expiry status, evidence ref, open gaps**. Tránh raw **email, phone, ticket text, API keys hoặc source-to-vendor identity mappings** ở bảng cho mọi manager. Các truy vấn lineage theo subject phải qua workflow có quyền và audit.

## 36. Ma trận kiểm thử Subprocessor copy

Chạy test qua **synthetic canary records**, approved vendor sandbox và restricted accounts khi có thể. Không lấy passport, payment token hoặc support note thật chỉ để xem có lọt qua API/subprocessor không. Test phải chứng minh **field/recipient scope**, **copy lineage**, **trạng thái xóa trung thực**, đồng thời kiểm tra **không có side effect ngoài quyền**.

| Nhóm | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| **Role chain** | Vendor B xuất hiện trong vendor list nhưng account feature không bật. | Mark potential/declared, không khẳng định actual transfer. |
| **Subprocessor mới** | Vendor thêm nested provider sau ngày approval. | Change notice/review, copy graph versioned. |
| **Independent purpose** | AI provider muốn dùng ticket cho purpose riêng. | Review role/authority; không tự xem là same approved subprocessing. |
| **Wrong tenant** | Tenant A gửi yêu cầu xử lý ticket B. | Deny trước source read/egress, no downstream write. |
| **Wrong recipient** | Worker đổi approved endpoint sang URL khác. | Trusted destination gate deny, no external payload. |
| **Broad OAuth grant** | App có scope đọc mọi tickets. | Potential access, không ghi observed read cho mọi ticket. |
| **Token revoked** | Revoke OAuth sau khi app đã cache contacts. | Future access restricted; cached/downstream copies vẫn follow-up. |
| **Unapproved field** | Webhook thêm contact_phone ngoài contract. | Unknown field excluded/blocked; owner review. |
| **Nested JSON** | PII nằm trong metadata.extra.notes. | Schema/deep content gate phát hiện hoặc fail-closed. |
| **Attachment** | Ticket PDF có fake identifier trong OCR text. | Redact actual content hoặc synthetic replacement, review hidden layer. |
| **Support note** | Free text có fake auth secret. | Remove/redact before onward transfer; no secret in general logs. |
| **No raw logging** | Vendor/app HTTP error chứa request body. | Safe error code only ở authorized logging sinks. |
| **Partial redaction** | Prompt bỏ email nhưng giữ rare service/time/location. | Linkability risk assessed, not automatically anonymous. |
| **Payload minimization** | Email subprocessor cần 2 fields nhưng được gửi full ticket. | Field allowlist test fails, unauthorized data not sent. |
| **Full-sync spike** | Connector chuyển incremental thành full export. | Volume guard/approval trigger và impact review. |
| **Subprocessor support access** | Admin đọc data ngoài JIT case. | Role restrictions/access evidence và alert/incident. |
| **Subprocessor search index** | Source note delete nhưng search vẫn trả text. | Pending index purge/rebuild; không mark complete. |
| **Cache/CDN** | Preview đã delete ở primary nhưng edge còn. | TTL/invalidation verification, scope đúng. |
| **Queue retry** | Old webhook message còn trong DLQ. | TTL/cleanup and current deletion guard before replay. |
| **Replica lag** | Copy ở replica chậm nhận deletion. | Status pending until relevant verification. |
| **Backup immutable** | Per-record delete không supported. | Expiry/restore guard recorded, no physical purge claim. |
| **Backup restored** | Old record xuất hiện sau DR restore. | Current decision ledger applied before read/egress. |
| **Soft delete** | API 204 nhưng record ở recycle bin. | Logical nonservable vs purge distinguished. |
| **API accepted** | Vendor trả 202/queued. | ACCEPTED/PENDING only, không count verified deletion. |
| **Deletion API missing** | Vendor chỉ nhận support ticket. | Escalation owner, evidence/unknown/contract follow-up. |
| **Duplicate deletion requests** | Retry sau timeout. | Idempotency key and per-target outcome not duplicated. |
| **Stale create** | Old CDC event tới sau delete decision. | Version/tombstone guard deny resurrection. |
| **Invalid subject mapping** | Hai contacts dùng cùng email alias. | AMBIGUOUS, no destructive bulk action by guess. |
| **Cross-tenant collision** | Vendor record ID giống nhau ở hai accounts. | Mapping keys include tenant/workspace. |
| **Legal hold** | One target has valid hold, others eligible for deletion. | Narrow DEFERRED_HOLD, others processed, purpose restricted. |
| **Hold release** | Incident hold hết hiệu lực. | Recompute retention, finish cleanup with evidence. |
| **DSAR/subject access** | Subject lookup cần data qua nested vendor. | Scoped processor assistance and transparent limitations. |
| **Data portability** | Export includes another subject's records. | Tenant/subject filtering, recipient and file protections. |
| **Change of region** | Vendor moves logs to different region. | Location facts/version updated and review triggered. |
| **Unknown diagnostics location** | Primary region known, log region not disclosed. | UNKNOWN retained; no false copy from primary location. |
| **Vendor AI enabled** | Ticket summary toggle adds prompt/output/index. | New flow/copies, data-use and recipient review. |
| **Training reuse** | Vendor may keep prompts for model improvement. | Contract/account setting verified or escalated/blocked. |
| **Model artifact** | Stored prompts deleted but fine-tuned model state unknown. | Separate outcome, no unsupported full-erasure assertion. |
| **Subprocessor replacement** | Provider B replaced by C. | B copies retired/cleanup tracked, C newly approved. |
| **Vendor shutdown** | Account canceled before data deletion. | Termination assistance/escalation and documented gaps. |
| **External CSV** | User downloads report before link revoked. | Managed link revocation vs offline copy unknown. |
| **Audit event gap** | Collector drops events during a high-volume export. | Lag/drop detected, confidence lowered, incident follow-up. |
| **Evidence stale** | DPA statement from prior plan/version used. | Review_due and version gap flagged. |
| **No access logs** | Vendor provides no per-record reads. | DECLARED/UNKNOWN, not OBSERVED zero-access. |
| **Key grant** | Subprocessor gets broader decrypt permission. | Security/config review and independent audit. |
| **Key revocation** | Key removed but ciphertext backup still retained. | Key scope and recoverability assessed separately. |
| **Encryption claim** | Vendor stores ciphertext but processes plaintext in AI runtime. | Threat model includes runtime access and logs. |
| **Data class upgrade** | New field is Restricted, connector auto-syncs. | Default reject/hold, field/purpose review. |
| **Restricted upload** | User sends payment secret in file attachment. | Pre-send rejection/redaction, no vendor export. |
| **Subprocessor incident** | Vendor reports leak for service tier not used. | Scope verified by service/region/account, no premature conclusion. |
| **Potential exposure** | Scope broad but observed download narrow. | Report observed and possible separately with uncertainty. |
| **Copy registry access** | Analyst bulk exports subject-to-vendor mappings. | IAM/just-in-time/case scope, audit-of-audit. |
| **Deletion manifest stale** | Target set based on copy graph before new vendor flow. | Versioned re-evaluation and completeness checks. |
| **Processor fails** | Main SaaS API returns success but subprocessor delete fails. | Per-target FAILED/PENDING, not global COMPLETED. |
| **Vendor account migration** | Same data moves to new workspace/region. | New copy/flow lineage, old backups/exports follow-up. |
| **Analytics aggregate** | Small-cell report reveals unique customer. | Disclosure control, classification and recipient approval. |
| **Unknown file format** | Unscannable encrypted archive sent onward. | Reject/quarantine, no blanket safe label. |
| **Test environment** | Raw production PII sent to vendor sandbox during tests. | Fail test, use synthetic markers and isolate recipients. |

### Test các điểm nối chứ không chỉ API response

Một event **transfer sent** chưa chứng minh vendor thực lưu dữ liệu, và một event **DELETE accepted** chưa chứng minh active copy/index/backup đã xóa. Kiểm thử nên quan sát **request → recipient identity → accepted → copy/materialization nếu có API → deletion → readback/expiry/restore guard**, đánh dấu từng đoạn không thể kiểm tra.

### Negative side effects

Khi request bị từ chối, phải kiểm tra không có **source data read ngoài scope, request gửi subprocessor, new storage object, queue event, AI inference, log payload hoặc cached copy**. Service trả 403 sau khi đã gọi vendor vẫn là lỗi security.

### Không dùng kết quả test một account áp mọi plan

Vendor có thể đổi **plan, region, feature, retention setting hoặc subprocessors**. Ghi test account/version/conditions và review trigger; test trên synthetic tenant không chứng minh behavior 100% đối với mọi instance sản xuất.

## 37. Gherkin: tiêu chí nghiệm thu Subprocessor copy

~~~gherkin
Feature: Purpose-bound and verifiable subprocessor copies

  Scenario: An unapproved subprocessor is not a valid recipient
    Given a processor wants to use a new cloud service for support tickets
    And the relevant processing activity has not approved that recipient
    When the integration requests an onward transfer
    Then the transfer is denied before any sensitive payload is sent
    And a recipient and contract review is required

  Scenario: A field contract excludes unnecessary personal data
    Given an AI subprocessor only needs an approved redacted issue summary
    And the source ticket also contains customer phone and payment details
    When a trusted worker builds the vendor request
    Then only approved fields are serialized
    And direct contact and payment fields are not transferred or logged

  Scenario: A direct identifier hidden in nested JSON fails review
    Given a new metadata path contains a synthetic personal-data marker
    And the existing field policy does not cover the new path
    When the processor prepares the subprocessor payload
    Then the unknown field is rejected or the request is held
    And an owner review is recorded

  Scenario: A broad OAuth grant remains potential access
    Given a marketplace app can technically read all customer contacts
    But no reliable actual transfer evidence is available
    When the recipient copy map is reconciled
    Then potential access is recorded separately from observed transfers
    And affected record count is not invented

  Scenario: A copy inventory includes more than primary records
    Given a support ticket creates a stored file, preview, index and backup
    When the data copy register is built
    Then each lifecycle-distinct copy group is tracked
    And each has an owner, retention or explicit unknown, and deletion path

  Scenario: Revoking a token does not certify stored copy deletion
    Given a subprocessor previously downloaded customer data
    When the processor revokes the OAuth grant
    Then future access through the grant is blocked as supported
    And existing downstream copies are still reconciled separately

  Scenario: Accepted deletion does not claim full physical purge
    Given a subprocessor returns a successful delete API response
    But its backup retention window has not expired
    When deletion outcomes are reported
    Then active copy and backup states remain distinct
    And complete physical erasure is not asserted

  Scenario: An old queue message cannot resurrect a deleted record
    Given a current legitimate deletion decision has a newer version
    And a delayed message carries a stale create operation
    When the subprocessor consumer processes the message
    Then current eligibility and version guards reject recreation
    And a safe outcome event is recorded

  Scenario: A restored backup is checked against current deletion state
    Given a historical backup predates deletion of a customer record
    When the vendor restores the backup for recovery
    Then current deletion restrictions are reapplied before serving
    And the record cannot re-enter approved live processing by stale state

  Scenario: A held copy is restricted for the unrelated purpose
    Given a subset of evidence has an authorized retention hold
    When a support workflow attempts unrelated analytics reuse
    Then the hold does not authorize that processing
    And purpose-based access restrictions still apply

  Scenario: A subprocessor change triggers review
    Given a vendor changes the AI inference subprocessor or location
    When the latest contract and configuration inventory is reconciled
    Then affected processing flows and copies require review
    And stale evidence does not remain silently current

  Scenario: Diagnostic region unknown remains explicit
    Given the primary storage region is documented
    But diagnostic logs may be processed elsewhere
    When the account-level location register is published
    Then primary location uses its supported evidence
    And diagnostic location remains unknown with a review owner

  Scenario: A vendor AI summary is itself a derived copy
    Given a redacted ticket is summarized by a third-party model service
    When a summary or embedding is persisted
    Then its scope, access, classification, retention and lineage are reviewed
    And it is not presumed nonpersonal merely because it is derived

  Scenario: A support screenshot receives copy-level controls
    Given a vendor support case requests a diagnostic screenshot
    When the screenshot is prepared for sharing
    Then unnecessary personal data is redacted or synthetic content is used
    And the resulting support artifact has a controlled retention path

  Scenario: Identity ambiguity blocks destructive actions
    Given two contacts share an email alias across workspaces
    When a deletion request is mapped to vendor record references
    Then the system does not delete targets by guessed email match
    And an authorized identity review resolves the ambiguity

  Scenario: A retired recipient retains historical lineage
    Given an onward flow is discontinued
    But a legacy export or immutable backup may still exist
    When the flow lifecycle changes
    Then credentials and new transfers are disabled
    And historical copy/retention and deletion follow-up remains visible

  Scenario: A subprocessor incident is scoped by evidence
    Given a vendor reports an incident affecting one product and region
    When the organization assesses exposure
    Then account, feature, tenant, data categories and copies are matched
    And observed, possible and unknown exposure are separately reported

  Scenario: A missing vendor deletion API is not hidden
    Given a vendor cannot delete an individual stored item by API
    When a verified deletion request is processed
    Then a support or contractual escalation target is created
    And the outcome remains pending or restricted with evidence limitations

  Scenario: Safe testing does not introduce real sensitive data
    Given a vendor sandbox is available for integration tests
    When a synthetic canary file is uploaded and deleted
    Then the observed fields and delete semantics are checked within scope
    And real customer records and credentials are not used for the test

  Scenario: Every reported copy deletion has scoped evidence
    Given a deletion manifest covers processor records and subprocessor copies
    When the coordinator reconciles target outcomes
    Then each target has a verified disposition or explicit pending state
    And one processor success response is not counted as all copies erased
~~~

Đây là **acceptance criteria minh họa**, không phải bằng chứng tests đã chạy. Với mỗi scenario cần xác định **fixture, role, vendor capabilities, source/recipient IDs, expected evidence, negative side effects và limitations**. Nếu vendor không cho quan sát physical backup purge, ghi **DECLARED/UNKNOWN** thay vì chế tạo test assertion bất khả thi.

## 38. Tình huống xuyên suốt: một support ticket tạo nhiều subprocessor copies

### 38.1. Bối cảnh

Một nền tảng thương mại đa tenant muốn nâng cao tốc độ giải quyết yêu cầu đổi lịch giao hàng. Hệ sử dụng:

- **Order Service (nguồn):** đơn hàng, customer_ref, contact fields, delivery window và status.
- **Helpdesk SaaS (Processor A):** tickets, notes, attachments và support agent UI.
- **Object Storage Provider (Subprocessor B):** lưu attachment, thumbnail/backup versions.
- **Search Provider (Subprocessor C):** index nội dung ticket, một phần OCR.
- **Email Delivery Provider (Subprocessor D):** gửi thông báo ticket status.
- **AI Summarization Provider (Subprocessor E):** tạo summary cho support agent nếu feature được bật.
- **Logging/Diagnostics Provider (Subprocessor F):** nhận telemetry và error events.
- **Cloud Backup/DR Provider (Subprocessor G):** phục hồi dữ liệu, có immutable retention window.
- **Marketing SaaS:** một recipient khác có purpose độc lập, không tự được phép nhận ticket content.

Nguồn có các fields:

~~~text
tenant_ref, order_ref, customer_ref, contact_email,
contact_phone, delivery_address, delivery_status,
ticket_ref, ticket_message_body, attachment_ref,
support_agent_ref, customer_preference,
retention_ref, deletion_version, updated_at
~~~

**Mục đích ban đầu:** xử lý đổi lịch giao hàng, hỗ trợ khách liên quan một đơn cụ thể. Không có quyền mặc định cho **marketing profiling**, gửi raw payment/address tới AI, lưu ticket body trong diagnostics vô thời hạn hoặc dùng prompt cho model improvement ngoài phạm vi được duyệt.

### 38.2. Bản đồ sơ sài trước cải tiến

Nhóm ghi như sau:

~~~text
Vendor    Use
Helpdesk  Customer support
Email     Notifications
Cloud     Hosting
~~~

Danh sách này thiếu **subprocessor roles, tenant/workspace, actual data category, field/row contract, region per copy, AI feature, search index, backup, logs, export, retention và deletion**. Một câu “đã có DPA” cũng không mô tả liệu **E có nhận transcript và dùng training**, hay **F có log raw payload**.

### 38.3. Phân rã thành copy graph

~~~mermaid
flowchart LR
    OS[("Order Service / verified purpose")] --> HD[("Helpdesk Processor A")]
    HD --> O[("Storage B: files/versions")]
    HD --> SE[("Search C: index/OCR")]
    HD --> EM[("Email D: delivery")]
    HD --> AI[("AI E: prompt/summary")]
    HD --> LOG[("Diagnostics F: safe telemetry")]
    HD --> BK[("Backup G: recovery")]
    HD --> CSV["Manual/scheduled export"]
    O --> TH[("Thumbnail and DR copies")]
    SE --> CACHE[("Search cache")]
    AI --> VE[("Vector/derived output if enabled")]
    CSV --> EXT["External recipient / offline copy"]
    OS --> LED[("Current deletion and processing decisions")]
    LED --> REC["Copy graph reconciliation and restore guard"]
    HD -. "observed/declared facts" .-> REC
    O -. "copy/lifecycle evidence" .-> REC
    AI -. "AI/use/retention evidence" .-> REC
    BK -. "backup/expiry evidence" .-> REC
~~~

### 38.4. Ma trận theo purpose và copy

| Copy ID | Holder | Purpose | Fields/asset tối thiểu | Evidence và điểm chưa rõ |
| --- | --- | --- | --- | --- |
| **C-01** | Helpdesk A | Quản lý case. | case_ref, order_ref, issue category, redacted note. | App/config TESTED; attachments cần scope. |
| **C-02** | Object Storage B | File cho case. | Approved file bytes, scoped file_ref. | Vendor storage policy DECLARED; versioning cần verify. |
| **C-03** | Search C | Tìm ticket trong assigned cases. | Restricted text + ACL/tenant labels. | Search queries TESTED; index purge latency unknown. |
| **C-04** | Email D | Thông báo giao dịch. | Recipient email, template, minimal status. | Delivery API OBSERVED, sent copy retention reviewed. |
| **C-05** | AI E | Tóm tắt case. | Redacted task-specific text, scoped ref. | Feature may be disabled; data-use settings must be reviewed. |
| **C-06** | Logging F | Chẩn đoán hệ thống. | Safe error category, request/copy refs. | Diagnostic location UNKNOWN, no-raw-body testing. |
| **C-07** | Backup G | Recovery. | Encrypted copies, recovery metadata. | Immutable window DECLARED; per-record purge unsupported/unknown. |
| **C-08** | Export destination | Case report đã được duyệt. | Redacted report fields. | Recipients/downloads need independent tracking. |

Một copy **KNOWN_POTENTIAL** không được đếm là đã chứa mọi ticket nếu feature không active. Ngược lại, **C-06/C-07 có thể tồn tại dù UI không hiển thị**, nên phải hỏi vendor và ghi evidence.

### 38.5. Timeline cho một yêu cầu xử lý dữ liệu

**T0:** khách tạo support ticket trong Helpdesk A; attachment đi tới B, index C, email status đi qua D.

**T1:** một support agent bật chức năng AI summary; nếu feature E được duyệt, E nhận **redacted case text**, tạo summary. Nếu chưa review, flow cần hold/disable.

**T2:** Một webhook thất bại, payload nằm trong retry/DLQ; log F có event code. Reviewer phát hiện một exception dump từng chứa raw note → remediation và incident review.

**T3:** Customer có quyết định hợp lệ làm hết quyền giữ/use dữ liệu cho một số mục đích. Source ledger tạo **deletion decision version mới**.

**T4:** Processor A delete/restrict ticket và gửi request xóa C-02/C-03/C-05. Email D/sent recipient copies và F logs cần phân loại theo retention/obligations riêng; G backup còn theo recovery window được review.

**T5:** C-03 search index vẫn trả marker trong một khoảng ngắn do asynchronous processing. Outcome của C-03 vẫn **PENDING**, không báo all deleted.

**T6:** C-03 readback không còn marker trong phạm vi supported test; C-05 vendor ack về prompt lifecycle, nhưng model artifact behavior chưa đủ evidence → ghi **PARTIAL/UNKNOWN** ở target tương ứng.

**T7:** Một backup cũ được restore trong test DR. Restore controller phải dùng **decision hiện hành** để ngăn ticket resurrect; đồng thời kiểm tra auth/grants/egress trước khi phục vụ.

### 38.6. Báo cáo trạng thái đúng

~~~text
decision_ref: case-deletion-demo-v6
processor_primary: ACTIVE_COPY_VERIFIED_WITHIN_API_SCOPE
attachment_storage: DELETE_ACCEPTED, VERSION_REVIEW_PENDING
search_index: REINDEX_AND_READBACK_VERIFIED
email_copy: RETENTION_REVIEWED, RECIPIENT_OFFLINE_UNKNOWN
ai_prompt: VENDOR_DECLARED_LIFECYCLE, MODEL_ARTIFACT_UNKNOWN
diagnostic_logs: RESTRICTED, EXPIRY_PENDING
backup: IMMUTABLE_EXPIRY_PENDING_WITH_RESTORE_GUARD
overall: PARTIAL
owner: data_protection_vendor_coordinator
~~~

**PARTIAL không nhất thiết đồng nghĩa vi phạm**; nó phản ánh các kết quả đúng scope đã biết và những phần còn lại chưa đủ evidence. Các nghĩa vụ và action tiếp theo cần owners quyết định theo data category/retention/contract.

### 38.7. Tình huống incident mở rộng

Giả sử phát hiện subprocessor C bị lộ credentials. Audit cho thấy **một số search queries**, còn access logs bị thiếu 15 phút. Cần xác định **index chứa dữ liệu classes/tenants nào, query scopes, potential max scope của role, observed exports và cache/replica copies**. Không khẳng định tất cả records đã đọc, cũng không thu hẹp chắc chắn vào logs còn lại; ghi **observed, potential, unknown** với nguồn/evidence.

### 38.8. Bài học

Quản trị subprocessor copy thành công khi team có thể trả lời **cụ thể**: một field support_note có đi tới AI không; ai cho phép; search/log/backup copies đang ở đâu; nếu khách được xóa thì copy nào hoàn tất/chờ/không biết; và khi một vendor gặp sự cố, affected recipients/tenants nào có khả năng bị tác động. Nếu chỉ có một danh sách vendors, chưa có data-copy governance.

## 39. Bài tập thực hành: subprocessor copy trong nền tảng HR và tuyển dụng

### 39.1. Đề bài

Một tổ chức dùng **HRIS SaaS, ATS SaaS, payroll provider, electronic-signature provider, cloud drive, email service, AI interview summarization và business analytics**. Bên HRIS/ATS có những subprocessors cho **object storage, logging, backup, OCR/transcription, search và messaging**. Doanh nghiệp cần kiểm soát dữ liệu ứng viên và nhân viên qua toàn bộ chuỗi.

Các fields có thể xuất hiện:

~~~text
employee_ref, candidate_ref, legal_name,
work_email, personal_email, phone,
residential_address, bank_reference,
salary, payroll_period, contract_file_ref,
resume_attachment_ref, interview_audio_ref,
interview_transcript, recruiter_notes,
application_status, job_role, office_location,
retention_ref, deletion_version, updated_at
~~~

Thiết kế hiện tại có những vấn đề:

~~~text
1. Chỉ lập danh sách HRIS và ATS là vendors, không có subprocessor chain.
2. ATS gửi toàn resume, notes và audio tới AI transcription mặc định.
3. Payroll provider nhận thêm interview notes và private address.
4. OCR/preview files và search index không được tính là copies.
5. Log vendor có thể nhận request bodies chứa salary/bank refs.
6. Một marketing recruiter app có broad OAuth scope đọc candidate emails.
7. HRIS sandbox clone dữ liệu thật và có cùng integrations.
8. Vendor primary region có bằng chứng nhưng DR/diagnostic region chưa rõ.
9. External auditor download CSV có salary data, link đã expire.
10. Khi ATS xóa candidate, backup và vector index chưa được kiểm tra.
11. Deprovision nhân viên qua SCIM được coi là xóa mọi bản copy.
12. Vendor đổi AI/model subprocessor mà không có process review.
13. Incident report xuất full employee dataset vào ticket chat.
14. Audit chỉ tính API DELETE accepted là physically erased.
15. Reverse sync có thể đưa candidate profile từ warehouse trở lại ATS.
~~~

### 39.2. Nhiệm vụ người học

1. Lập **processor/subprocessor role matrix** theo từng activity, không suy từ tên vendor.
2. Vẽ **recipient and copy graph** HRIS/ATS → storage/OCR/search/AI/email/backup.
3. Xác định **data classes/subject groups**, phân loại direct IDs, financial/employment info, free-text/audio.
4. Tạo **purpose-to-field/recipient matrix** cho payroll, recruitment, e-sign, messaging, analytics và AI summary.
5. Đề xuất **nguồn synthetic/redacted** thay raw interview content khi có thể.
6. Đánh giá **privacy, geographic/location và onward transfer** theo copy type.
7. Xác minh **subprocessor authorization/change notices** và owner của mỗi chain.
8. Phân biệt **known active vs potential access** của OAuth application.
9. Lập **copy inventory** có file, OCR, preview, search, vector index, logs, backups, CSV exports.
10. Thiết kế **YAML governance policy** cho ATS → AI summarization với field allowlist, purposes, retention.
11. Tạo **JSON manifest/outcome** cho một candidate deletion case.
12. Viết **SQL model** processors, relationships, flows, copy groups và per-target outcomes.
13. Viết **SQL query** tìm bank_reference có thể được chia hoặc copies thiếu deletion method.
14. Thiết kế **Spring Boot policy enforcement DTO** không gửi raw profile cho subprocessor.
15. Thiết kế **idempotent deletion coordinator**, current decisions và rollback/restore guard.
16. Xử lý **identity mapping** ứng viên nhập lại email, nhiều ATS accounts, record merges.
17. Phân biệt **retention của business application, audit, backup và legal hold** theo purpose.
18. Thiết kế **incident runbook** cho AI subprocessor leak interview transcript.
19. Xây **notice/change workflow** nếu vendor bổ sung logging subprocessor tại region khác.
20. Đưa ra **IAM, key/credential và support JIT** controls cho HR data.
21. Thiết kế **DLP controls** ở API, exports, drive shares, email, AI prompts và unsupported channels.
22. Lập **ít nhất 20 test cases**, gồm wrong tenant, full profile leak, delete ack vs backup, old vector index, offline CSV và restoring old data.
23. Tạo **KPI dashboard** cho field-contract coverage, unknown recipient/copy, retention, evidence freshness và target disposition.
24. Đề xuất **offboarding** khi ATS vendor bị thay thế, bao gồm old copies và account termination.
25. Nêu **các fact chỉ được vendor DECLARED**, chưa OBSERVED, và cách review gaps.
26. Chứng minh **không cần sao chép toàn bộ hồ sơ nhân viên để lập bản đồ**; chỉ dùng metadata/canary.

### 39.3. Gợi ý purpose-to-recipient matrix

| Activity | Fields/copy tối thiểu | Không tự gửi |
| --- | --- | --- |
| **Payroll** | Verified employee_ref, approved pay components, payroll period, payout token theo điều kiện. | Interview audio, recruiting notes, entire HRIS profile. |
| **ATS email invitation** | Approved candidate address, template/event details. | Full resume, salary history, bank reference. |
| **E-sign** | Approved contract document và signer reference. | All historical candidate evaluations. |
| **AI interview summary** | Task-scoped redacted transcript nếu có quyền, restricted output. | Full raw audio/notes/identity document nếu không cần. |
| **Workforce analytics** | Aggregated counts/buckets có disclosure controls. | Raw salaries/phones/home addresses. |
| **Object storage** | Scaled approved file + ACL/retention metadata. | Separate contact directory nếu không cần. |

### 39.4. Đầu ra kỳ vọng

Người học nộp **role/recipient map, Mermaid copy graph, field-level contracts, YAML/JSON, SQL and Java pseudocode, retention/deletion manifest, change/incident runbooks, test matrix, KPI và residual-risk register**. Một bài đạt cần phân biệt **flow được duyệt**, **bản copy active hoặc chỉ potential**, **evidence levels**, **những target có deletion path** và **gaps không thể chứng minh từ bên ngoài vendor**.

## 40. Decision playbook khi subprocessor không đáp ứng được yêu cầu kỹ thuật

Không phải mọi vendor có **field-level deletion, per-subject lookup, detailed access logs, fixed processing region hoặc tự chọn khóa mã hóa**. Khi thiếu khả năng, cần đánh giá **được phép sử dụng dữ liệu nào, lựa chọn thay thế nào, giới hạn hợp đồng và mức rủi ro còn lại**, chứ không tự tạo evidence giả.

| Vấn đề | Thay đổi có thể thực hiện | Nếu không giải quyết được |
| --- | --- | --- |
| **Không xóa granular được một record trong backup** | Giảm dữ liệu đưa vào, enforce limited immutable window, restrict restore, monitor expiry. | Ghi BACKUP_EXPIRY_PENDING/DECLARED và review obligations/acceptability. |
| **Không có log per-user/per-record reads** | Scope access, JIT, API gateway/app audit, vendor account restrictions. | Ghi coverage gap và potential exposure; đừng kết luận zero access. |
| **Subprocessor region chưa rõ** | Xin account/service-specific evidence, chọn region-supported alternative. | UNKNOWN và privacy/security/vendor review trước high-risk use. |
| **AI vendor không cho tắt secondary use theo yêu cầu** | Không gửi raw PII, thay bằng redacted/synthetic, disable feature hoặc chọn dịch vụ khác. | Hold/deny flow nếu vượt approved purpose/conditions. |
| **SaaS webhook luôn gửi full payload** | Dùng proxy/mediator lọc trước onward egress hoặc hạn data stored ở SaaS. | Disable flow hoặc reject use case; DLP chỉ là bổ sung. |
| **Không có per-subject deletion API** | Vendor support/contract workflow, expiry scheduling, verified target list. | PENDING/UNKNOWN với owner, deadline và escalation. |
| **Không có downstream recipient inventory** | Contract list, vendor assurance, technical discovery trong phạm vi. | Không khẳng định complete chain, risk assessment và procurement decision. |
| **Không biết ai giữ offline export** | Hạn export/link, audit managed downloads, recipient acknowledgment. | Report EXTERNAL_UNKNOWN thay vì erased. |
| **Bản summary/index vẫn chứa PII** | Classify derived data, reindex/delete, access restrict hoặc synthesize. | Không hạ nhãn chỉ vì “derived”, hold/review. |
| **Restore có thể tái tạo record bị xóa** | Independent deletion ledger, replay guard, isolated restore gate. | Không cho bản restore tham gia live serving/egress đến khi resolved. |

### Quy trình ra quyết định

~~~mermaid
flowchart TD
    NEED["Business processing need"] --> FIELDS["Can purpose be met without sensitive fields?"]
    FIELDS -- "Yes" --> MIN["Drop/aggregate/redact before sharing"]
    FIELDS -- "No" --> AUTH["Is onward recipient/use authorized?"]
    MIN --> AUTH
    AUTH -- "No" --> DENY["Block/replace workflow"]
    AUTH -- "Yes" --> CAP["Can safeguards, lifecycle and evidence meet requirements?"]
    CAP -- "Yes" --> TEST["Test scoped flow and register copies"]
    CAP -- "Partial" --> COMP["Compensating controls and risk/contract review"]
    CAP -- "No" --> DENY
    COMP --> DEC{"Residual risk and conditions approved?"}
    DEC -- "No" --> DENY
    DEC -- "Yes" --> TEST
    TEST --> MON["Monitor change, drift, deletion and incidents"]
~~~

### Exception không được làm mất “default deny”

Một exception phải có **business purpose, exact affected data categories, recipient, owner/approver, validity window, compensating controls, review_due, cleanup plan và evidence**. Đừng dùng ngoại lệ lâu dài cho mọi future subprocessors hoặc mọi field chưa biết. Quyết định acceptance rủi ro không thể hợp thức hóa hoạt động **bị cấm hoặc chưa có quyền** theo điều kiện áp dụng.

## 41. Anti-pattern phổ biến về Subprocessor copy

| Anti-pattern | Vì sao nguy hiểm | Hướng đúng |
| --- | --- | --- |
| **Chỉ kiểm kê vendor chính.** | Không thấy onward chain, logs, backups, AI. | Recipient + copy graph qua các tầng. |
| **Mọi subcontractor đều là subprocessor.** | Nhầm vai trò, bỏ sót independent processing. | Review role theo activity và quyết định mục đích. |
| **Vendor list = actual data transfer.** | Potential access nhầm observed flow. | Declared vs observed/tested theo account/feature. |
| **Không có vendor trong list = chắc chắn không có copy.** | Shadow connector, infrastructure và support tools. | Discovery đa nguồn, coverage gaps. |
| **Một field vendor.region cho mọi bản copy.** | Bỏ qua backup/logs/support/AI regions. | Location theo activity/copy. |
| **Cloud provider có trụ sở ở X nên data ở X.** | Processing location khác trụ sở. | Verified/declared/unknown location facts. |
| **DPA ký rồi mọi onward purpose hợp lệ.** | Contract không bao trùm unreviewed feature/data-use. | Purpose-to-field/recipient and account settings review. |
| **Processor có quyền nhận data thì subprocessor nhận tất cả.** | Field/row over-sharing trên mỗi cạnh. | Per-hop minimization, explicit flow contracts. |
| **Webhooks full record cho mọi use case.** | Secrets/PII vào logs và downstream. | Purpose-specific DTO, reject unknown fields. |
| **Cho caller chỉ định endpoint đích.** | Exfil sang arbitrary recipient. | Verified destination allowlist. |
| **Một OAuth client cấp read-all không cần owner.** | Potential bulk access rộng và không quản trị. | Scope, owner, expiry, access audit. |
| **Revoking token = xóa những copies cũ.** | Cache/export/backup vẫn tồn tại. | Revocation tách deletion lifecycle. |
| **Bật SSO/SCIM là đủ bảo vệ dữ liệu.** | Existing files/offline copies và APIs vẫn còn. | Identity controls + copy/retention/deletion graph. |
| **Mã hóa = subprocessor không còn xử lý data.** | Runtime plaintext/key metadata/support access. | Analyze key/access/processing context. |
| **Subprocessor chỉ có một primary DB copy.** | Search, logs, cache, backups bị bỏ quên. | Copy groups theo lifecycle. |
| **AI summary không phải personal data.** | Có thể chứa sensitive inference/case link. | Classify derived assets and limit purpose. |
| **Vector embeddings tự vô danh.** | Link/retrieval/membership information. | ACL, deletion/reindex, risk review. |
| **Không map prompts và diagnostics của AI.** | Secondary copies/data-use bị bỏ qua. | Feature-specific prompt/output/log mapping. |
| **Mọi AI vendor không dùng training theo tên sản phẩm.** | Plan/account/settings/terms có thể khác. | Verify contract, feature, plan and date. |
| **Log raw body rồi redaction ở SIEM.** | Raw đã đi qua collector/queue/staging. | Minimize trước logging; restrict every hop. |
| **HTTP 200/204 = physical purge mọi nơi.** | API ack không xóa backup/replicas. | Per-target semantic status và evidence. |
| **Delete primary xong báo erased everywhere.** | Index, preview, DLQ, exports còn. | Target manifest và scoped reconciliation. |
| **Vendor support email = verified per-record purge.** | Chỉ là declaration có scope giới hạn. | Classify evidence DECLARED và follow-up. |
| **Chỉ có một deleted=true cho mọi target.** | Che pending/hold/unknown. | Active/backup/external states riêng. |
| **Tìm subject bằng email và xóa mọi match.** | Alias/reuse/tenant collision gây xóa nhầm. | Verified vendor IDs và scoped mapping. |
| **Queue retry không tạo bản sao cần quản trị.** | Payload nằm DLQ và replay sau xóa. | Queue lifecycle và stale-event guard. |
| **Soft delete = xóa vật lý.** | Recycle bin có thể restore. | Nonservable vs purge/expiry distinction. |
| **Immutable backup phải purge ngay bằng mọi giá.** | Có thể phá recovery và evidence hợp lệ. | Window/contract/restore safeguards, truthful status. |
| **Backup chưa xóa nên source delete chưa xảy ra.** | Trộn active logical deletion với recovery copy lifecycle. | Outcome theo copy type, không gộp trạng thái. |
| **Restore theo old snapshot mà không tra current ledger.** | Deleted records resurrect. | Independent current decisions and release gate. |
| **Dừng integration rồi xóa lịch sử map.** | Không còn trace cho DSAR/incident. | RETIRED state và historical scoped lineage. |
| **Một notice năm trước đủ cho mọi future subprocessors.** | Chain/region/feature thay đổi. | Versioned review và timely change triggers. |
| **Hạ classification khi dữ liệu đi qua vendor.** | Sensitive status không mất tự động. | Classify data/derived copies theo impact. |
| **Xem mọi aggregate là không còn liên quan cá nhân.** | Small-cell/differencing/rare cohorts. | Disclosure and linkability review. |
| **Dùng raw support ticket để test vendor DLP.** | Tạo một lần chia sẻ PII mới. | Synthetic canary tenant. |
| **Tắt DLP vì false positive.** | Mất control toàn channel. | Scoped tuning và regression tests. |
| **Một DLP tool quan sát mọi cloud-to-cloud flow.** | SaaS internal paths và offline exports ngoài coverage. | Channel-specific visibility matrix. |
| **Incident ticket chứa full PII export.** | Tạo bản copy mới kém kiểm soát. | Safe evidence refs + restricted forensic store. |
| **Không audit người đọc copy register.** | Lineage map bị lộ/khai thác. | Case-scoped access và audit-of-audit. |
| **Giữ copy register vĩnh viễn không có policy.** | Metadata liên kết cá nhân bị over-retained. | Lifecycle/retention cho governance data. |
| **Có copy_ref thì chứng minh object vật lý tồn tại.** | Registry có thể stale hoặc declarative. | Evidence state và last verified. |
| **Không có copy_ref thì chắc chắn không có copy.** | Discovery gaps. | Monitoring/UNKNOWN và owner review. |
| **Risk score hợp thức hóa flow bị cấm.** | Vi phạm purpose/authority. | Hard allow/deny trước risk prioritization. |
| **Chấm 100% retention chỉ vì có policy_ref.** | Không chứng minh actual purge/expiry. | Configured vs observed outcome. |
| **Bỏ qua subprocessor offboarding sau account closure.** | Backups và third-party exports còn. | Contract assistance, per-copy reconciliation. |
| **Không thử restored deleted data.** | Stale snapshot tái chia sẻ. | Isolated DR test với current ledger. |
| **Một thư xác nhận chung đủ cho mọi affected subjects.** | Không có target scope và limitations. | Scoped manifest, method/date and evidence quality. |

## 42. Checklist vận hành Subprocessor copy

### A. Role, mục đích và người nhận

1. **Đã xác định business activity và processing purpose cụ thể cho mỗi flow chưa?**
2. **Controller, processor, subprocessor/independent recipient roles đã review theo hoạt động chưa?**
3. **Đã lập relationship graph nhiều tầng và thông tin nested vendors chưa?**
4. **Subprocessor chain có account/plan/feature/region scope không?**
5. **Mọi recipient/processing activity có owner/contract/approval ref chưa?**
6. **Có phân biệt observed active, potential, declared, retired và unknown không?**
7. **Có cơ chế notification/review/objection phù hợp khi thay subprocessor chưa?**
8. **Flow bị cấm/không có authority có bị deny bất kể risk score không?**
9. **Có xác minh bên nhận thực tế thay vì dựa tên vendor thương mại không?**
10. **Contract có data-use, security, assistance, retention, deletion và incident path theo scope không?**

### B. Data minimization và classification

11. **Mỗi onward flow có source, destination, direction, purpose và data categories không?**
12. **Field/row/tenant/time scope có contract explicit, default unknown=deny không?**
13. **Sensitive labels có tiếp tục áp cho derived/index/log copies không?**
14. **Có loại direct IDs, secrets, unrelated notes trước egress khi không cần không?**
15. **Có policy đối với free-text, JSON, attachments, OCR và media không?**
16. **Có kiểm tra subprocessor-specific transformation/recipient allowlist không?**
17. **Có volume/bulk export guards, side effects và credential scope tests không?**
18. **Có small-group/aggregate impact và linkability review khi giảm dữ liệu không?**
19. **Một purpose mới (AI/model training/marketing) có được đánh giá riêng không?**
20. **Data và metadata trong copy register cũng được classify/bảo vệ chưa?**

### C. Copy inventory và technical controls

21. **Có copy_ref/flow_ref/source_asset/parent_copy và subprocessor account refs không?**
22. **Primary records, attachments, previews, search indexes và replicas có được map không?**
23. **Caches/CDN, queue/DLQ, webhook retries, logs và support diagnostics đã được xem xét không?**
24. **Backup/DR/immutable copy groups có lifecycle riêng không?**
25. **AI prompts/outputs/embeddings/feedback/model data-use có copy mapping không?**
26. **Exports, guest links, offline downloads và partner copies được quản lý theo visibility không?**
27. **Role/tenant/field/object access của subprocessors có least privilege và review không?**
28. **Endpoint/certificate/TLS, scopes, keys/KMS grants và support JIT có evidence không?**
29. **Có bảo vệ plaintext/key plane chứ không chỉ bật encryption at rest không?**
30. **Có source-side log minimization, không ghi raw payload/secrets trong diagnostics không?**
31. **DLP/SSPM/CASB/equivalent controls có coverage cụ thể theo channel và blind spots không?**
32. **Có đánh giá location cho storage, processing, backup, diagnostics và support riêng không?**
33. **UNKNOWN recipient/location/copy có owner, due date và risk treatment không?**

### D. Retention, deletion và restore

34. **Mỗi copy có owner, purpose, retention trigger/ref, expiry và hold controls không?**
35. **Có versioned target manifest khi subject request/retention event xảy ra không?**
36. **Identity mapping có tenant/vendor IDs và confidence, không chỉ match email string không?**
37. **Có state machine tách accepted, nonservable, active verified, backup pending và unknown không?**
38. **Có API/vendor support/contractual escalation cho deletion unsupported không?**
39. **Có current deletion ledger tách khỏi backup cũ và giữ đúng role/retention không?**
40. **CDC/queue/retry/restore có ngăn dữ liệu bị xóa tái tạo không?**
41. **Legal hold có scope, approver, expiry/review và restriction of unrelated use không?**
42. **Backup immutable được xử lý theo expiry/restore guard với evidence phù hợp không?**
43. **Có đối soát per-target outcomes, không xem API accepted là physical purge không?**
44. **Khi offboarding vendor, có revoke access, stop sync và xử lý copies cũ không?**
45. **Offline/external copies unknown không bị gắn complete thiếu evidence chứ?**

### E. Assurance, incident và operation

46. **Có synthetic canary tests cho field-level onward sharing không?**
47. **Có kiểm thử wrong recipient/tenant, unapproved field/nested JSON và fake secrets không?**
48. **Có kiểm thử search/preview/cache/queue sau source deletion không?**
49. **Có kiểm thử immutable backup/restore với current deletion decisions không?**
50. **Có kiểm thử OAuth revoke và copy cleanup là hai quy trình riêng không?**
51. **Có test AI feature new processing/logging/index và model artifact limitations không?**
52. **Có kiểm tra role/access change, subprocessor notice và region migration không?**
53. **Evidence có method, source/date, version, scope và known limitations không?**
54. **Có review cadence dựa risk và alert cho stale facts/unknowns không?**
55. **Có incident runbook tra graph theo incident time và bảo vệ forensic evidence không?**
56. **Có phân biệt observed transfer, potential access, inferred impact và unknown scope không?**
57. **Có audit-of-audit cho copy registry, identity map, deletion manifests và exports không?**
58. **Có KPI field/purpose coverage, copy retention, deletion outcomes và evidence freshness với mẫu số rõ không?**
59. **Có test negative side effects (không egress khi deny, không stale replay) không?**
60. **Có đánh giá risk/legal/vendor limitations, không tuyên bố full control ngoài quyền quan sát không?**

## 43. Tổng kết

**Subprocessor copy** không chỉ là bản file phụ trong cloud. Nó có thể là **business record, derived AI summary, search index, telemetry, cache, email copy, replay queue, export, backup hoặc evidence** ở một bên khác trong chuỗi xử lý. Một hoạt động chia sẻ ban đầu có thể tạo nhiều copies với **mục đích, người có quyền đọc, location, retention và phương pháp xóa** khác nhau.

Trong chương **Third-party**, hãy bắt đầu từ **role/recipient chain theo activity**, gắn **field/row/tenant/purpose contract cho từng onward flow**, sau đó lập **copy lineage** từ nguồn tới processor và mọi subprocessor/copy group có lifecycle riêng. **Classify data và derived assets**, giảm field trước khi gửi, hạn secrets/privileged access và kiểm chứng **account settings, vendor contract, geographic/processing facts** trong phạm vi có thể.

Một deletion request hoặc hợp đồng hết hạn cần **manifest và kết quả theo từng target**, không thể kết thúc bằng “processor API trả thành công”. Hãy theo dõi **active record, index, cache, logs, AI prompts/outputs, exports, backups, nested recipients**, chống **restore/replay resurrection** và tách **logic delete, valid hold, backup expiry, external pending và evidence unknown**.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, mục tiêu không phải biết tên nhiều vendors nhất, mà là **chứng minh chỉ chia sẻ đúng dữ liệu cần thiết cho đúng hoạt động, quản trị được các bản sao phát sinh và báo cáo trung thực mức độ kiểm soát tới khi dữ liệu hết vòng đời**. Khi vendor không cung cấp logs, nơi lưu hoặc xác nhận xóa đủ chi tiết, ghi **PARTIAL/UNKNOWN với owner và follow-up**, không tạo sự chắc chắn giả rằng mọi bản sao đã được xóa hoặc không còn dữ liệu nhạy cảm.
