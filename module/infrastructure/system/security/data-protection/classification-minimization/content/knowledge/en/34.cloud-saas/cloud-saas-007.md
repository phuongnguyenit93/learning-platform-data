# Cloud sharing: Chia sẻ dữ liệu trên Cloud và SaaS theo phân loại, mục đích và người nhận

> **Chương:** Cloud và SaaS  
> **Chủ đề:** Cloud sharing  
> **Bối cảnh mô-đun:** SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION — Thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ. Người học áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt chia sẻ qua **SaaS collaboration, cloud object storage, shared bucket/container, cross-account IAM, signed URL, external API, OAuth integration, public link, CDN và data exchange**.
2. Lập **inventory và lineage** từ tài sản nguồn tới recipient, link/grant, nơi lưu, bản copy, mục đích và retention.
3. Áp dụng **classification, purpose limitation, field/record minimization, need-to-know, least privilege, tenant isolation và recipient-specific disclosure** trước khi chia sẻ.
4. Phân biệt rõ **quyền xem, tải, chỉnh sửa, tạo bản sao, chia sẻ tiếp, khôi phục, export và quản trị**; hiểu giới hạn của các tùy chọn giao diện.
5. Phân tích rủi ro **anyone-with-link, public object, bucket policy/ACL, pre-signed URL, OAuth scopes, service account, third-party apps, metadata leakage và cross-region replication**.
6. Thiết kế **share request → policy decision → approval → grant/issue → monitor → expire/revoke → verify → dispose** có bằng chứng và chủ sở hữu.
7. Hiểu rằng **link hết hạn hoặc quyền đã revoke không thu hồi được bản tải xuống, email forwarding, screenshot, cache hay bản sao của bên nhận**.
8. Xây dựng **policy-as-code, JSON share manifest, SQL evidence ledger và Java/Spring Boot service boundary** với nguồn định danh/tenant đáng tin.
9. Kiểm thử **anonymous access, wrong-tenant, share amplification, link reuse, expiring grants, provider outage, downloads, restore và deletion**.
10. Nhận diện khác biệt giữa **đã cấp quyền, đã gửi thông báo, người nhận đã truy cập, dữ liệu đã được sao chép, quyền đã thu hồi và bản sao đã xóa có kiểm chứng**.

## 1. Cloud sharing là gì?

**Cloud sharing** là hành vi cho phép một chủ thể, dịch vụ, tài khoản hoặc tổ chức khác **tiếp cận, đọc, tải, xử lý, sửa đổi hoặc sao chép dữ liệu** thông qua hạ tầng cloud hoặc phần mềm dịch vụ (SaaS). Có thể xảy ra qua một đường link, một grant IAM, lời mời cộng tác, API token, bucket replication hoặc tích hợp ứng dụng.

Ví dụ: Order Service lưu PDF chứng từ giao hàng trong object storage và chia sẻ cho Support, khách hàng hoặc đối tác vận chuyển. Ba recipient này **không nên nhận cùng một object link/raw file theo mặc định**, vì mục đích, trường được phép xem và thời gian truy cập khác nhau.

**Chia sẻ không chỉ là gửi dữ liệu đi:** việc tạo một principal có quyền SELECT trong warehouse, thêm external group vào SaaS folder hoặc cấp service account quyền đọc một bucket cũng mở đường truy cập dù chưa có ai tải file.

### 1.1. Ba câu hỏi trước khi bấm Share

- **Đang chia sẻ cái gì?** Asset, field, record, document version, classification, bản sao/dẫn xuất.
- **Cho ai, làm gì và trong bao lâu?** Recipient identity, tenant, purpose, action, thời hạn, quyền chuyển tiếp.
- **Có thể chứng minh điều gì sau khi cấp quyền?** Grant, effective access, download activity, external copies, revoke và evidence.

Nếu không biết recipient hoặc purpose, không thể kết luận “được phép” chỉ vì link đặt chế độ “Restricted” trong UI.

### 1.2. Cloud sharing là một quyết định xử lý dữ liệu

Mỗi hành vi chia sẻ cần được kiểm tra theo **source ownership, purpose, classification, required data subset, contract/authorization, destination controls và retention**. Hệ thống phải bảo vệ dữ liệu trong cả **quá trình tạo, truyền, nhận, lưu, sao chép và xóa** chứ không chỉ cài TLS.

## 2. Các hình thức chia sẻ và rủi ro tương ứng

| Hình thức | Đường cấp quyền | Rủi ro chính |
| --- | --- | --- |
| SaaS file/folder sharing | User/group invite, domain hoặc anyone link | Link forwarding, inherited folder ACL, external domains |
| Cloud object sharing | IAM, bucket policy, object ACL, signed URL | Public exposure, wildcard, confused deputy |
| Shared storage/account | Project/account roles, mount, service identity | Quyền bulk read/export và lateral movement |
| Cross-account/cloud delegation | Role trust, federated identity, assume-role | Trust quá rộng, principal thay đổi |
| API-based sharing | OAuth, service token, API gateway, webhook | Excessive scopes, token leakage, over-fetching |
| Cloud data warehouse | Dataset/table/view grants hoặc share | Direct SQL, column/row leakage, BI extracts |
| CDN/public download | Origin permission, cache, edge token | Cache retention, index/crawl, uncontrolled copies |
| Collaboration messages | SaaS chat/email attachments | Forward, offline sync, retention riêng |
| Managed integration | SaaS connector, marketplace app, automation | Third-party access, silent data sync |
| AI/OCR/search provider | Prompt/file/tool API, ingestion connector | Provider copy, logs, embeddings, onward use |
| Cross-region replication | Native replication, backup mirror | Location/purpose drift, stale deletion |
| External export package | CSV/XLSX/PDF/ZIP + transfer | Bulk data, persistence, subsequent forwarding |

**Một nút Share có thể tạo grant**, không nhất thiết tạo một bản vật lý. Nhưng **một lần download có thể tạo nhiều bản không nằm dưới quyền thu hồi của nguồn**. Cần inventory cả entitlement và dữ liệu phát ra.

## 3. Threat model: Cloud sharing có thể gây mất dữ liệu như thế nào?

| Rủi ro | Ví dụ | Biện pháp trọng tâm |
| --- | --- | --- |
| Anyone link phát tán | Link chứng từ được đưa lên chat công khai | Default private, recipient auth, link restrictions |
| Wrong-tenant share | Nhân viên tenant A chọn asset của tenant B | Server-derived tenant/owner checks |
| Bucket policy quá rộng | Principal wildcard đọc toàn prefix | Least privilege và effective policy analysis |
| Role trust sai | Tài khoản ngoài assume role dữ liệu nhạy cảm | Principal conditions và trust review |
| Signed URL lộ qua logs | URL có query signature xuất hiện ở analytics | Không log URL/token; TTL ngắn theo risk |
| Folder ACL kế thừa | Một file Restricted nằm trong folder external share | Effective ACL/parent inheritance review |
| OAuth app vượt scope | “Export calendar” yêu cầu read all files | Granular scopes và app review |
| SaaS guest tồn tại lâu | Contractor rời dự án nhưng còn access | Time-bound grants và offboarding |
| CSV export quá rộng | BI share tất cả hàng thay vì aggregate | Recipient-specific projection |
| Cloud region ngoài policy | Data copy vào region chưa review | Location/processor policy |
| Key grants lỏng | External role có KMS Decrypt raw backup | KMS + IAM dual-control |
| Link expiry bị hiểu là xóa | Người nhận đã tải PDF về máy | Per-recipient copy lifecycle |
| Thông tin còn trong preview | Thumbnail/OCR/suggest/search cache | Derived-copy inventory |
| Public metadata | Object path chứa tenant hoặc tên chứng từ | Safe naming và catalog access |
| Share permission rollback | Restore snapshot dùng ACL cũ | Reapply current grant/revocation ledger |
| Audit không đủ | Chỉ có createdAt, không biết ai tải | Grant/access logs và scoped evidence |
| Overblocking | Xóa bucket thay vì revoke một grant | Separation of controls và blast-radius limits |

Không phải mọi cloud share đều nguy hiểm hoặc bị cấm. Mục tiêu là **đúng người, đúng dữ liệu, đúng mục đích, đúng thời hạn, đúng môi trường và có khả năng kiểm tra**.

## 4. Inventory: Bản đồ ai có thể thấy dữ liệu nào?

Một share request cần dẫn tới những thông tin tối thiểu:

| Thuộc tính | Ví dụ giả định | Mục đích |
| --- | --- | --- |
| sourceAssetRef | DOC-DEMO-041 | Tài sản nguồn |
| sourceOwnerRef | DELIVERY-DATA-OWNER | Người có trách nhiệm |
| tenantScopeRef | TENANT-DEMO-1 | Ranh giới tổ chức/khách |
| fieldCategoryRefs | personal.contact, delivery.evidence | Các loại dữ liệu |
| sensitivityRef | Confidential | Baseline bảo vệ |
| sourceVersion | DOC-V3 | Phiên bản được phép |
| purposeRef | proof_of_delivery_dispute_review | Lý do sử dụng |
| requestedRecipientRef | PARTNER-REVIEWER-7 | Người nhận định danh |
| recipientTrustDomain | approved.partner.example.test | Boundary định danh/đơn vị |
| permittedActions | view_only | Hành động được duyệt |
| accessExpiry | 2026-12-07T00:00:00Z | Thời điểm hết hạn giả định |
| shareMechanism | authenticated_document_proxy | Kênh thực thi |
| destinationRegionRef | APPROVED-REGION | Vị trí |
| keyScopeRef | DOC-KEY-GROUP-2 | Phạm vi decrypt |
| grantRef | GRANT-DEMO-072 | Quyền được tạo |
| policyVersion | CLOUD-SHARE-POLICY-V5 | Quyết định |
| retentionRef | PARTNER-EVIDENCE-LIFECYCLE | Vòng đời bản nhận |
| evidenceRef | EVID-DEMO-101 | Xác minh |

Các refs trong ví dụ **không phải PII thật**. Ngay cả metadata như assetRef, tenantRef, bucket path cũng cần access control nếu có thể liên kết với người.

### 4.1. Scope một document có thể rộng hơn tên file

Một PDF có thể chứa trang nhận hàng, hình ảnh, chú thích, chữ ký, GPS, EXIF và thông tin liên hệ. Nếu recipient chỉ cần biết **đã giao lúc nào**, việc chia sẻ toàn PDF không phải phương án tối thiểu.

### 4.2. Share lineage

~~~mermaid
flowchart TD
    A[(Primary order data)] --> B[Document renderer]
    B --> C[(Private object storage)]
    C --> D[OCR / thumbnail / preview]
    C --> E[Authenticated share gateway]
    E --> F[Approved partner]
    E --> G[Internal support]
    F --> H[Partner download / onward copy]
    C --> I[Backup / cross-region replica]
    J[Classification + access catalog] --> E
    K[Grant / recipient ledger] --> E
    L[Audit + DLP verification] --> E
    L --> H
~~~

Chính sách tại gateway bảo vệ kênh phục vụ; **nó không tự xóa file đã được tải hoặc sao chép ra ngoài**.

## 5. Phân loại trước khi chia sẻ: Label là đầu vào, không phải quyền

Một nhãn như Public, Internal, Confidential, Restricted (chỉ là taxonomy ví dụ) giúp quyết định baseline protection. Tuy nhiên, **một người có clearance Confidential không tự có quyền đọc tất cả Confidential data**.

Cần đánh giá đồng thời:

1. **Data category:** contact, identity, location, financial document, free text, secrets.
2. **Sensitivity:** rủi ro nếu lộ, mất toàn vẹn hoặc dùng sai.
3. **Purpose:** customer support, fulfillment, dispute, audit, analytics, AI testing.
4. **Recipient/action:** người nào được view, edit, download, export hoặc reshare.
5. **Tenant/record/field:** có thật sự thuộc quyền của recipient không.
6. **Location/provider:** cloud account, region, subprocessor, onward sharing.
7. **Lifecycle:** còn active purpose, retention, hold hoặc pending deletion?
8. **Controls:** authentication, encryption, DLP, watermark, no-share, expiry.

### 5.1. Label ở nguồn không tự đi theo bản sao

Nếu xuất PDF từ một record Restricted, SaaS file có thể được gắn nhãn khác hoặc không có label. Phải có **label propagation, transformation classification và effective ACL review**. Không suy “nguồn an toàn” nghĩa mọi bản export cũng an toàn.

### 5.2. Hạ mức nhạy cảm chỉ sau thay đổi được đánh giá

Một ảnh đã blur có thể vẫn chứa text layer/OCR; một CSV bỏ phone có thể giữ unique location+timestamp. **Masking, tokenization, aggregation hoặc encryption** không tự cho phép đổi nhãn thành Public. Declassification cần owner, transformation version, rủi ro tái nhận diện và bằng chứng.

### 5.3. Không chia sẻ khi classification unknown

Khi một file chưa phân loại nhưng có thể chứa dữ liệu cá nhân, chính sách nên chọn **restrict/review hoặc safe minimal alternative**, không tự áp Public để không làm chậm workflow.

## 6. Purpose và data minimization: Chia sẻ ít hơn ngay từ đầu

Câu hỏi tốt nhất không phải “cách gửi toàn bộ object an toàn nhất?” mà là **“người nhận thật sự cần trường gì để hoàn thành một việc đã được duyệt?”**.

| Mục đích | Dữ liệu đủ dùng có thể là | Không nên gửi mặc định |
| --- | --- | --- |
| Tra cứu trạng thái | orderRef giả/opaque, status, ETA band | Phone, address, raw notes |
| Xác nhận giao hàng | Trạng thái + bằng chứng tối giản | Toàn bộ hồ sơ khách |
| Hỗ trợ tranh chấp | Chứng từ đã redact theo case | Truy cập cả bucket |
| Thống kê doanh thu | Aggregate theo vùng/time window | Từng đơn với subjectRef |
| Vendor API integration | Contract fields cần thiết | Full object entity, tokens nội bộ |
| QA/demo | Synthetic fixture | Production snapshot |
| OCR trích thông tin | Trang/field được duyệt | Toàn bộ chứng từ nhiều trang |
| AI classification | Schema/metadata và synthetic samples nếu đủ | Raw prompt chứa PII |
| DR restore | Backup phục vụ recovery | Quyền export raw vô hạn |

### 6.1. Data projection theo recipient

Cùng một source asset có thể tạo **nhiều views**: khách hàng thấy trạng thái, courier thấy những field cần trong ca được phân công, partner thấy chứng cứ tranh chấp có giới hạn, BI thấy aggregate. Đừng tạo một URL universal và dựa vào UI hide fields.

### 6.2. Giảm cả hàng và cột

Column projection không đủ nếu query trả **tất cả tenants**. Row filter và record ownership phải được thực thi ở server/database hoặc authorization boundary đáng tin. Không chấp nhận tenantId do client truyền rồi tin là scope có thẩm quyền.

### 6.3. Free text và attachments

Một field note có thể chứa địa chỉ, phone, ID hoặc thông tin sức khỏe bất ngờ; một PDF có metadata ẩn. DLP/scan và owner review có vai trò nhưng không hoàn hảo; tránh chia sẻ raw text nếu purpose không cần.

## 7. Public link, anyone-with-link và discoverability

Các chế độ chia sẻ phổ biến:

- **Named recipients:** chỉ người được thêm và đã xác thực, nhưng có thể tải xuống và gửi lại.
- **Organization-only:** bất kỳ người nào thuộc một domain/organization theo cấu hình, có thể rộng hơn nhóm cần.
- **Anyone with link:** ai sở hữu URL có thể truy cập theo cơ chế được cấu hình, đôi khi không cần đăng nhập.
- **Publicly indexed:** tài nguyên được publish/crawl hoặc gắn vào website/CDN.
- **Public API endpoint:** có thể trả dữ liệu mà không kiểm tra danh tính/tenant đúng.
- **Anonymous share with password:** có thêm mật khẩu nhưng việc chia sẻ link và password vẫn có nguy cơ.

**Anyone-with-link không tương đương named-recipient authorization.** Độ khó đoán URL chỉ giảm nguy cơ đoán mò; link vẫn là bearer capability có thể bị chuyển tiếp hoặc log.

### 7.1. Khi nào public share có thể phù hợp?

Một brochure Public đã được phê duyệt phát hành cho mọi người có thể dùng CDN và public link. Không áp cùng cơ chế cho danh sách nhân viên, chứng từ giao hàng hoặc bản sao backup.

### 7.2. Link không phải identity

Người có link không nhất thiết là người được phê duyệt. Nếu muốn ràng buộc recipient, cần **auth+authorization tại thời điểm xem**, không chỉ lúc tạo link.

### 7.3. “Disable download” có giới hạn

SaaS có thể ẩn nút download cho một số viewer, nhưng người xem có thể vẫn **chụp màn hình, copy text, dùng chức năng accessibility hoặc nhận bản khác**. Tính năng hạn tải là control hữu ích trong phạm vi sản phẩm, **không bảo đảm ngăn sao chép tuyệt đối**.

## 8. Object storage: Bucket/container policy, object ACL và endpoint

Object stores có những lớp quyền khác nhau theo provider/config:

- Resource/bucket policy hoặc container access.
- Identity-based permissions (IAM/service principal).
- Object-level ACL nơi được hỗ trợ.
- Public access prevention/block settings.
- Access points/service endpoints và VPC/private network conditions.
- Encryption/KMS permissions.
- Versioning, object lock, lifecycle, replication.
- Pre-signed access hoặc delegation tokens.

**Không giả định tất cả provider có mô hình quyền giống nhau.** Cần kiểm tra hợp đồng và effective permissions trên dịch vụ/phiên bản được dùng.

### 8.1. Ví dụ sai: Wildcard và bulk read

~~~json
{
  "Effect": "Allow",
  "Principal": "*",
  "Action": ["storage:GetObject"],
  "Resource": ["bucket/private-evidence/*"]
}
~~~

Đây là **pseudo IAM syntax dùng để giảng giải**, không phải policy hợp lệ của mọi provider. Rủi ro là public wildcard cho toàn prefix tài liệu nhạy cảm. Nếu cấu hình một sản phẩm hỗ trợ cú pháp tương tự, cần đọc semantics thật, resource/identity conditions và block settings trước khi áp.

### 8.2. Nguyên tắc least privilege

- Grant đúng **principal/workload identity** được duyệt.
- Chỉ **action** và **asset prefix/object** có lý do.
- Ưu tiên **scope theo tenant và resource**, không dùng prefix do client tự chọn.
- Restrict network/source conditions khi có ý nghĩa.
- Không cấp quyền list toàn bucket khi chỉ cần tải một file.
- Kiểm tra KMS decrypt và key grants riêng.
- Revoke/expire khi mục đích hết.
- Đo effective access và kiểm thử anonymous/wrong tenant.
- Không dùng public read để sửa một lỗi 403 mà chưa điều tra.

### 8.3. Directory/prefix không phải ACL

Một object có key **tenant-a/restricted/doc-1.pdf** không tự được bảo vệ chỉ vì nằm trong “folder restricted”. Phải kiểm tra policy thực, access point, aliases, role assumption, signed URLs và replication.

## 9. Signed URLs và temporary access tokens

Nhiều cloud service có cơ chế cấp **URL/chứng thư truy cập có chữ ký hoặc token** cho phép thực hiện một số hành động trong phạm vi/thời gian nhất định.

Ví dụ logic:

~~~text
GET /download/<opaque-object-ref>
  ?expires=<short-expiry>
  &signature=<opaque-signature>
~~~

Đây không phải URL có thể chạy; endpoint và query chỉ minh họa. Signed URL thường là **bearer capability**: ai có URL phù hợp có thể dùng quyền mà chữ ký cấp, trong thời gian và điều kiện còn hiệu lực. Đừng coi signed URL là identity.

### 9.1. Các rủi ro chính

- URL có chữ ký bị log trong **HTTP access, APM trace, browser history, analytics, referrer hoặc support ticket**.
- Recipient chuyển tiếp URL trước khi hết hạn.
- Expiry quá dài hoặc permission quá rộng.
- Client được tự chọn objectRef hoặc content type/path.
- Signed PUT cho phép upload sai loại/ghi đè vật liệu nhạy cảm.
- Token vẫn dùng được sau khi business grant bị revoke theo cơ chế provider.
- Signed URL trỏ một object version đã bị classification/retention thay đổi.
- CDN cache vẫn phục vụ content sau thời điểm signed URL hết hạn.
- Cross-region endpoint và redirect làm lộ token cho host khác.
- Các headers signed/unsigned khác nhau gây bypass theo cấu hình.

### 9.2. Thiết kế an toàn hơn

1. **Authenticate caller** và kiểm tra quyền/tenant/purpose trước issuance.
2. Resolve objectRef từ **trusted asset mapping**, không tin raw key do client đưa.
3. Chỉ cấp hành động cần: GET để xem/tải, PUT chỉ nếu upload được duyệt.
4. Giới hạn lifetime theo risk và yêu cầu; không tự bịa một TTL pháp lý chung.
5. Nếu cần immediate revoke/one-time/recipient binding, dùng **authenticated proxy hoặc token broker** có state/denylist phù hợp hơn signed URL trực tiếp trong nhiều kiến trúc.
6. Không ghi full signed URL trong logs, traces, errors, metrics hoặc email công khai.
7. Dùng cache-control và content-disposition phù hợp với threat model; không dựa hoàn toàn vào cache headers để thu hồi.
8. Giữ **grantRef/linkRef**, expiry, issuer, purpose, object version và evidence trong ledger không chứa signature.
9. Kiểm thử replay, expiry, clock skew, role revocation và redirect.
10. Không trả signed URL nếu source asset đang **hold/restricted/deletion pending** ngoài policy.

### 9.3. Expiry không đồng nghĩa xóa

Tại T0, URL được cấp. T1 người nhận tải PDF. T2 URL hết hạn. **PDF tải ở T1 vẫn tồn tại**. Muốn quản trị bản nhận cần recipient obligations, contractual controls và evidence riêng, không hứa thu hồi được file từ mọi thiết bị.

## 10. Cross-account IAM và trust relationships

Chia sẻ cross-account thường dùng **role assumption, federated identity, service principal, project-level grants hoặc resource policy**. Đây là vấn đề kép: **ai được assume quyền** và **quyền đó có thể làm gì**.

### 10.1. Những câu hỏi trước khi cấp grant

- Principal thực sự là ai? Có phải một group/role có thành viên động không?
- Trust policy có cho một account/organization quá rộng không?
- Có điều kiện nào ràng buộc **caller/context/resource/tenant** đúng kiểu provider hỗ trợ không?
- Role có đọc một object hay toàn bucket/dataset?
- Role có được list, decrypt, export, manage policies hoặc create shares tiếp không?
- Token/session expiry và credential rotation ra sao?
- Đích có quyền lưu, sao chép và xử lý tiếp không?
- Có audit cho **assume role, effective access và data export** không?
- Có cơ chế revoke, offboarding, key disable hoặc vendor exit không?

### 10.2. Confused deputy

Một dịch vụ trung gian có quyền đọc nhiều tenants có thể bị kẻ tấn công lợi dụng để đọc asset không thuộc caller. Nếu chỉ kiểm tra “service account có GetObject” mà không kiểm tra **user→tenant→asset→purpose**, service trở thành **confused deputy**.

### 10.3. Grant role khác grant purpose

Một integration partner có service principal được phép đọc billing dataset cho **invoice reconciliation**, không có nghĩa được dùng cùng dataset để huấn luyện AI hoặc chuyển cho vendor khác. IAM action là lớp kỹ thuật; purpose/contract/recipient governance là lớp bổ sung.

## 11. SaaS collaboration: File, folder, workspace và external guests

SaaS có thể cung cấp quyền ở nhiều tầng:

~~~text
Organization / tenant
  -> Workspace / site
    -> Shared folder / channel
      -> Nested folder
        -> File / page / document
          -> Version / preview / export / comment
~~~

Một file Restricted trong folder được share rộng có thể **kế thừa permission**; một guest được mời vào workspace có thể thấy nhiều file ngoài dự tính. Cần test **effective sharing**, không chỉ xem một icon khóa ở file.

### 11.1. Quyền thường khác nhau

| Permission | Có thể cho phép |
| --- | --- |
| Viewer | Xem nội dung, có thể copy/chụp/preview |
| Commenter | Thêm comments, có thể lộ nội dung qua mentions |
| Editor | Sửa nội dung, đôi khi copy/reshare tùy cấu hình |
| Owner/admin | Thay permission, chuyển ownership, export/manage |
| Link viewer | Truy cập theo possession của link, có thể không auth |
| Workspace guest | Truy cập một hoặc nhiều tài nguyên được cấp |
| App/service principal | Đọc/sửa qua API theo scopes/grants |

SaaS cụ thể có semantics khác nhau cho **download disable, reshare, copy, version history, inherited access**; không đưa ra khẳng định chung về mọi nhà cung cấp.

### 11.2. Guest lifecycle

Có owner sponsor, purpose, scope, expiry và review. Khi contractor rời dự án, cần xử lý **guest identity, group memberships, file-level shares, API tokens, offline sync và external copies**. Xóa tên khỏi project board không đủ.

### 11.3. Comments và link previews

Một comment/mention có thể gửi email notification chứa trích đoạn file; chat link preview có thể cache title/thumbnail. Chúng là **derived copies** cần cân nhắc khi share tài liệu nhạy cảm.

## 12. OAuth apps, SaaS integrations và third-party connectors

Một ứng dụng bên thứ ba kết nối SaaS thường yêu cầu **scopes và user/admin consent**. “Cho phép ứng dụng đọc file” có thể tạo access lâu dài mà không có link chia sẻ cụ thể.

### 12.1. Phải đánh giá

- **Provider/app publisher** đã được thẩm định, identity và endpoint nào?
- Scopes cụ thể: read selected file, all files, write, offline, admin?
- Quyền delegated user khác quyền application/service?
- Token refresh và storage/secrets ở đâu?
- App có quyền **list, search, export, sync, share onward** không?
- Data categories và tenants mà app có thể truy xuất?
- Có logging/backup/AI processing ở bên nhận?
- Có revocation và credential rotation, audit, consent review?
- App updates/scopes mới có trigger đánh giá lại?

### 12.2. Consent không thay data ownership

Một người dùng bấm Accept không tự trao quyền công ty chia sẻ tài liệu Restricted ngoài purpose đã phê duyệt. **Admin consent** là một thao tác quản trị, vẫn cần **business owner/data governance review**.

### 12.3. OAuth scope rộng hơn nhu cầu

Một calendar booking app cần free/busy nhưng xin all mailbox/file read là **over-scoped**. Nên chọn scope nhỏ nhất, dùng **resource-specific consent hoặc delegated API có lọc** khi được hỗ trợ, không tự đồng ý mọi permission vì integration chạy nhanh hơn.

## 13. API/webhooks và data-sharing contracts

API response, webhook event và export jobs là kênh cloud sharing ngay cả khi không có nút Share.

### 13.1. Contract tối thiểu

~~~json
{
  "contractRef": "PARTNER-DELIVERY-STATUS-V3",
  "recipientRef": "APPROVED-PARTNER-DEMO",
  "purposeRef": "delivery_status_notification",
  "allowedFields": [
    "opaqueShipmentRef",
    "shipmentStatus",
    "statusChangedAt"
  ],
  "forbiddenFields": [
    "recipientPhone",
    "deliveryAddress",
    "deliveryNote",
    "rawEvidenceUrl"
  ],
  "tenantScopeRef": "TENANT-DEMO-1",
  "retentionPolicyRef": "PARTNER-STATUS-LIFECYCLE",
  "schemaVersion": "3"
}
~~~

Đây là **hợp đồng minh họa**, cần được thực thi ở server serializer/authorization và delivery pipeline.

### 13.2. Không emit full entity

Một webhook chỉ cần status nhưng gửi toàn **OrderEntity** tạo bản dữ liệu không cần ở downstream, retry queue, DLQ, logs và vendor. Data minimization nên bắt đầu từ **producer projection**.

### 13.3. Authentication và authorization phải tách biệt

Valid API key chỉ chứng minh caller có credential tương ứng; chưa đủ để đọc asset của tenant khác. Check **actor/workload, tenant ownership, recipient contract, resource scope, purpose và fields**.

### 13.4. Webhook retry và outbound delivery

Webhook có thể được gửi nhiều lần, bị redirect, timeout hoặc vào DLQ. Retention và copy handling áp cho **retry payload, error logs, callback URL, provider signatures và dead-letter store**. Hạn secrets trong logs và kiểm tra destination trước resending.

## 14. Data sharing qua cloud warehouses và analytics

Data warehouse có thể chia sẻ **database, schema, table, view, snapshot, query results và BI dashboards**. Các đường này thường vượt qua API của ứng dụng.

### 14.1. Raw table grants so với scoped views

| Cơ chế | Khi dùng | Rủi ro |
| --- | --- | --- |
| Direct table SELECT | Tác vụ thật sự cần bảng | Column/row rộng quá mức |
| Secure/authorized view | Recipient cần subset | View policy/joins và dependencies |
| Row-level policy | Tenant/record filtering | Session/principal mapping sai |
| Column masking | Giấu field nhạy cảm theo quyền | Direct table/export bypass |
| Aggregate export | Báo cáo tổng hợp | Small-cell/differencing inference |
| Data share/exchange | Cross-account analytics | Onward consumption và recipient drift |
| BI dashboard link | Trình bày metrics | Underlying dataset/export quyền rộng |

### 14.2. Dữ liệu tổng hợp vẫn cần review

Một nhóm có đúng một khách hàng có thể làm lộ tổng chi tiêu hoặc sự kiện. **Aggregate không tự là anonymous**. Cần group sizes, query differencing risk, cross-tab linkage và field labels theo purpose.

### 14.3. Export khác interactive query

Một người chỉ có quyền đọc vài hàng qua UI có thể có khả năng **export full dataset** qua API khác. Review quyền query/export/download, BI service accounts và scheduled report recipients riêng.

## 15. Region, residency, cross-border và processor boundary

Chia sẻ sang cloud SaaS có thể thay đổi **nơi lưu, xử lý, sao lưu và truy cập từ xa**; region của ứng dụng không nhất thiết là toàn bộ data path.

Cần xác minh:

- Region/project/account nào nhận data object?
- Support/processor/subprocessor có thể truy cập từ nơi nào?
- Có cross-region replica, DR backup hoặc CDN edge cache không?
- Log/telemetry provider giữ metadata tại đâu?
- Cấu hình regional storage áp cho **data at rest** hay cả processing/logs?
- External integration có onward sharing hoặc data export không?
- Mục đích và căn cứ xử lý nào đã được phê duyệt?
- Khi vendor exit, bản sao và bản backup được xử lý thế nào?

### 15.1. Không bịa một quy tắc pháp lý chung

Tính hợp lệ của chuyển dữ liệu theo khu vực phụ thuộc **loại data, chủ thể, hợp đồng, pháp luật và nghĩa vụ áp dụng**. Không tự khẳng định mọi cross-region share đều bị cấm hoặc chỉ cần bật TLS là hợp lệ.

### 15.2. Approved region không thay recipient approval

Một app ở approved region vẫn có thể có **cross-account role quá rộng** hoặc chia sẻ sang SaaS chưa được duyệt. Region chỉ là **một chiều policy**, không phải tất cả.

## 16. Mã hóa, KMS và phạm vi khóa khi chia sẻ

**Encryption in transit/at rest** quan trọng nhưng không thay quyền/mục đích:

| Control | Hữu ích cho | Không tự đảm bảo |
| --- | --- | --- |
| TLS/mTLS | Bảo vệ dữ liệu trên đường truyền | Recipient có quyền sử dụng |
| Storage encryption | Bảo vệ bản lưu | Người có IAM/Decrypt không thấy raw |
| Client-side encryption | Giới hạn raw với storage provider | Người có key/client copy không thể chia sẻ |
| Envelope encryption | Quản trị DEK/KEK và key wrapping | Dữ liệu đã export không thể sao chép |
| Separate KMS key per scope | Tách tenant/asset blast radius | Purpose/field authorization |
| Key grant expiry | Hạn decrypt theo policy | Bản plaintext đã tải trước expiry |
| Tokenization | Hạn lộ raw ở vài đường đọc | Mapping/vault và joinability vẫn nhạy cảm |
| Redaction | Trả subset dữ liệu | Bản gốc/search/backup tự sạch |

### 16.1. Dual authorization

Một principal cần **cả quyền đọc object** và **quyền giải mã** nếu dữ liệu phụ thuộc KMS. Cần review cả hai đường và khả năng proxy/service thay người decrypt rồi trả plaintext. Không cấp KMS Decrypt theo wildcard chỉ để “sửa lỗi” download.

### 16.2. Không tùy tiện “crypto erase” để thu hồi share

Nếu cùng khóa mã hóa nhiều documents/backup, destroy key có thể làm mất dữ liệu phải giữ hợp lệ. Trước destructive action cần **key graph, retention/hold, backups, approver và recovery review**. Việc hủy key cũng không thu hồi plaintext đã tải.

### 16.3. Mã hóa không phải phân loại Public

Một encrypted file vẫn chứa dữ liệu cá nhân hoặc bí mật; classification theo **nội dung, khả năng giải mã và ngữ cảnh**, không theo việc bytes nhìn ngẫu nhiên.

## 17. Decision matrix: Chọn cách chia sẻ theo classification và mục đích

Không nên chọn cơ chế chia sẻ chỉ dựa trên tính tiện lợi. Một ma trận quyết định có thể giúp owner thảo luận, nhưng **không thay policy và authorization cụ thể**.

| Nội dung / recipient | Cách phù hợp hơn có thể là | Những gì phải tránh |
| --- | --- | --- |
| Tài liệu Public đã duyệt | CDN/public hosting với lifecycle | Đưa lẫn file Confidential trong cùng prefix |
| Báo cáo Internal cho team | Named group, view-only theo project | Anyone link, group quá rộng |
| Chứng từ Confidential cho một đối tác | Recipient-authenticated portal, scoped time-bound grant | Link vô danh lưu trong email/trace |
| Field Restricted cho nhân viên có case | API theo actor/tenant/field + audit | Bulk download bằng service account dùng chung |
| Partner chỉ cần status | Minimal webhook/API projection | Full order PDF/entity |
| BI cần số liệu thống kê | Aggregated view có small-cell review | Chia sẻ raw table và credentials |
| Test/vendor demo | Synthetic approved fixture | Production snapshot |
| DR giữa tài khoản được duyệt | Cross-account role riêng, key/region/restore gates | Public backup bucket |
| File có hold | Restricted evidence vault, purpose-based review | Public share hoặc xóa mù |
| Dữ liệu không rõ classification | Quarantine/review, safe fallback | Default public vì cần nhanh |

### 17.1. Hành động quyết định không chỉ ALLOW/DENY

Một policy engine có thể trả:

- **ALLOW_VIEW_MINIMAL:** chỉ trả một projection đủ dùng.
- **ALLOW_TIME_BOUND:** cấp named grant có expiry và audit.
- **TRANSFORM_FIRST:** redact/mask/aggregate rồi review output.
- **REQUIRE_OWNER_APPROVAL:** cần người có thẩm quyền đồng ý.
- **RESTRICT_PENDING_CLASSIFICATION:** nội dung/recipient chưa rõ.
- **DENY:** không có purpose, scope hoặc điều kiện hợp lệ.
- **REVOKE_EXISTING:** quyền cũ vượt scope hoặc đã hết mục đích.
- **ESCALATE_LEGAL_OR_HOLD:** có tình trạng preservation/contract chưa rõ.

### 17.2. “Lý do khẩn cấp” không tự thay authorization

Incident response có thể có **break-glass process** được duyệt, nhưng phải có role giới hạn, timebox, người chịu trách nhiệm, audit và review sau sử dụng. Không biến break-glass thành public link không giới hạn.

## 18. Share lifecycle: Từ đề nghị tới hết hạn và thu hồi

Một share có vòng đời riêng với **người đề xuất, người duyệt, grant, recipient, evidence và trạng thái hiện hành**.

~~~mermaid
flowchart TD
    A[Share requested] --> B[Verify actor, source, tenant, purpose]
    B --> C[Classify fields and check retention/hold]
    C --> D{Approved recipient and minimum scope?}
    D -->|No| E[Deny / review / transform]
    D -->|Yes| F[Issue scoped grant or data projection]
    F --> G[Verify effective permission]
    G --> H[Monitor access, downloads, changes]
    H --> I{Purpose active and grant valid?}
    I -->|Yes| H
    I -->|No| J[Revoke or expire access]
    J --> K[Verify access denied / copies tracked]
    K --> L[Close with evidence and residual risks]
~~~

### 18.1. Phân biệt các mốc

| Trạng thái | Đã chứng minh | Chưa chứng minh |
| --- | --- | --- |
| REQUESTED | Có đề nghị share | Người nhận được phép |
| APPROVED | Policy/owner cho phép đúng scope | Grant đã được tạo |
| GRANT_CREATED | API/UI cấp quyền hoặc link | Permission có hiệu lực trên mọi đường |
| GRANT_VERIFIED | Truy cập đúng quyền theo method test | Recipient đã đọc hoặc copy |
| ACCESS_OBSERVED | Có event truy cập đáng tin | Người đọc hiểu hay dùng dữ liệu theo purpose |
| RECIPIENT_COPY_KNOWN | Có sự kiện download/export | Không có bản khác ngoài detection |
| REVOKE_REQUESTED | Đã gửi lệnh thu quyền | Quyền đã mất hiệu lực |
| REVOKE_APPLIED | Provider báo đã cập nhật | Download/offline copy tự bị xóa |
| REVOKE_VERIFIED | Deny test đạt trên scope có quyền | Mọi thiết bị/bản sao đã xóa |
| DISPOSAL_RECONCILED | Các targets đã đối soát theo policy | Mọi copy ngoài inventory đã được tìm thấy |

### 18.2. Grant không phải business approval

Một admin có thể tạo grant vì API cho phép, nhưng chính sách có thể không cho purpose đó. Không coi kết quả **HTTP 200 grant created** là bằng chứng data owner đã phê duyệt.

### 18.3. Gia hạn phải re-evaluate

Khi recipient yêu cầu thêm ngày, cần kiểm tra **purpose còn hiệu lực, phân loại mới, tenant scope, role status, hold, consent/contract context và recipient trust**. Không tự kéo dài vĩnh viễn chỉ vì lần đầu đã approve.

## 19. Default-deny và sharing-by-design

Thiết kế hệ thống có thể giảm nguy cơ trước cả khi người dùng nhấn Share:

1. Tạo resource **private** theo mặc định, không public.
2. Default external sharing **off hoặc hạn scope** tùy use case.
3. Chỉ cho **named recipients hoặc approved groups** với dữ liệu nhạy cảm.
4. Thay raw object links bằng **authenticated download gateway** nếu cần kiểm soát phiên/recipient.
5. Bắt buộc recipient/purpose/expiry cho share request.
6. Dùng **smallest data projection**.
7. Giới hạn quyền **edit/reshare/export** tách khỏi view.
8. Tạo grant có lifecycle và owner, không chỉ một chuỗi URL.
9. Tự động đánh giá lại khi label/role/tenant/asset state đổi.
10. Hạn quyền ứng dụng/service ở resource level, không cấp tenant-wide vì tiện.
11. Không cho debug/support logs in raw links/tokens.
12. Có automated verification và periodic access review.

### 19.1. Bảo vệ kế thừa trong folder

Khi đưa một tài liệu Confidential vào folder đã share với khách hàng, hệ thống nên **phát hiện permission inheritance conflict** trước khi lưu hoặc di chuyển. Việc đổi vị trí có thể tương đương một hành động share mới.

### 19.2. Copy và rename cũng là sharing events tiềm năng

Tạo bản copy vào shared workspace, export ra CSV hoặc chuyển ownership có thể làm lộ dữ liệu mà không dùng chức năng Share gốc. DLP cần xem **create/copy/move/download/sync** ngoài grant changes.

### 19.3. Không mặc định Public cho object không có tag

Missing classification nên dẫn tới **review/quarantine** hoặc baseline đủ an toàn; không đặt policy “unlabeled = public”.

## 20. Người nhận, nhóm, danh tính và entitlement drift

Recipient có thể là:

- Một user nội bộ đã xác thực.
- Một external guest account.
- Một group gồm nhiều thành viên, thay đổi theo thời gian.
- Một service account/workload identity.
- Một app OAuth có delegated permissions.
- Một external organization/account được trust.
- Một người giữ link vô danh (không định danh).
- Một integration provider/subprocessor.

### 20.1. Group share không ổn định

Hôm nay group chỉ có ba reviewer, ngày mai thêm nhiều nhân viên. Một grant vào group có thể **tự động mở access** cho thành viên mới. Review **group ownership/membership, nested groups, dynamic rules, expiry, service principals** và liệu việc bổ sung thành viên có cần reapproval không.

### 20.2. JIT và time-bounded access

Với dữ liệu nhạy cảm, cân nhắc **just-in-time access**, xác minh lại danh tính/tác vụ trước khi cấp quyền, tự hết hạn hoặc yêu cầu gia hạn. Tuy nhiên, JIT grant vẫn có thể tạo **download copy**; phải quản trị export riêng.

### 20.3. Offboarding và vendor exit

Khi nhân viên/contractor/partner rời dự án, cần revoke:

- Account và guest memberships.
- SaaS file/folder/workspace shares.
- OAuth app consent/refresh tokens khi áp dụng.
- Cross-account role trusts, resource policies.
- Active signed URLs/tokens nơi có thể thu hồi.
- API credentials, integration secret và KMS grants.
- Scheduled exports/webhooks và downstream jobs.
- Data copied to partner storage theo contractual disposition.
- Existing offline sync/downloads: ghi giới hạn kiểm soát và xử lý qua recipient.

Không kết luận “đã offboard” chỉ vì disable một login.

## 21. Data lineage của các bản sao được tạo khi chia sẻ

Một share có thể tạo nhiều **derived or physical copies**:

~~~text
Private PDF source
  -> SaaS shared file
      -> thumbnail / preview
      -> comments / mail notifications
      -> offline sync / download
  -> Document link
      -> URL preview / social crawler cache
      -> CDN edge cache
      -> browser cache / download manager
  -> Partner API
      -> provider request logs
      -> downstream DB / analytics
      -> retries / DLQ / backups
  -> Search/OCR
      -> indexed text / snippets / embeddings
  -> Observability
      -> access log / trace / error content
~~~

### 21.1. Một link bị revoke không xóa derivatives

Nếu thumbnail được cache trên CDN, việc đổi file ACL gốc có thể không xóa cache ngay. Cần hiểu **cache key, private/public cache policy, invalidation capability, TTL và origin authorization** theo nhà cung cấp.

### 21.2. File versions và attachment history

Một SaaS file được redact có thể còn **version history** chứa nội dung cũ; một API tạo new version nhưng external guest vẫn có quyền đọc version cũ. Quản lý **version-specific classification, access, retention và purge**, không chỉ cập nhật latest.

### 21.3. Partner storage có chủ quyền vận hành khác

Sau khi tải file, partner có thể có **retention/backup/processor obligations** riêng. Audit của hệ thống nguồn chỉ quan sát được **issuance/access/delivery trong boundary của mình**; không khẳng định mọi bản bên ngoài đã bị xóa nếu thiếu attestation/verification.

### 21.4. Xóa bản sao không được phá chứng cứ cần giữ

Một document có hold cần giữ tại vault có quyền, nhưng điều đó không có nghĩa **SaaS share công khai** phải tiếp tục tồn tại. Preserve evidence và revoke inappropriate sharing là hai quyết định riêng, cần scope cụ thể.

## 22. Audit, logs, telemetry và tránh tạo thêm bản sao nhạy cảm

Audit phải đủ trả lời **ai đề nghị, ai duyệt, ai được cấp, resource nào, mục đích gì, lúc nào, quyền nào, outcome và phương thức xác minh**. Không vì audit mà copy toàn bộ payload vào SIEM.

### 22.1. Trường dữ liệu audit gợi ý

~~~json
{
  "eventRef": "SHARE-EVENT-DEMO-041",
  "action": "GRANT_CREATED",
  "actorRef": "ACTOR-DEMO-3",
  "recipientRef": "PARTNER-REVIEWER-DEMO",
  "assetRef": "DOC-DEMO-041",
  "tenantRef": "TENANT-DEMO-1",
  "purposeRef": "delivery_dispute_review",
  "grantRef": "GRANT-DEMO-072",
  "policyVersion": "CLOUD-SHARE-V5",
  "time": "2026-11-30T08:00:00Z",
  "result": "SUCCESS",
  "evidenceRef": "EVID-DEMO-101"
}
~~~

Đây là cấu trúc học tập, không phải schema chuẩn bắt buộc của dịch vụ cloud. **RecipientRef và assetRef có thể liên kết được với cá nhân**; audit cần quyền, retention, integrity và cross-tenant protections.

### 22.2. Không log bearer capability

Full signed URL, bearer token, OAuth code, authorization header, session cookie, query signature, cloud credentials hoặc encryption key là dữ liệu không nên có trong log/traces. Ghi **grantRef/linkRef, action, targetRef, status code và sanitized failure reason**.

### 22.3. Access logs có giới hạn

Một **download request** không chứng minh ai đã thật sự đọc nội dung hay đã xóa bản copy. Một API request 200 có thể nhận payload, nhưng client còn có thể tải offline, forward hoặc chụp hình. Kết luận phải ghi theo **evidence capabilities**.

### 22.4. Trace context không phải authorization

Một traceId có thể giúp nối Share API → storage gateway → audit, nhưng không chứng minh authenticated user. Không lấy **baggage tenantId hoặc traceparent** làm nguồn quyền. Auth decisions phải lấy từ identity/asset ownership đáng tin.

## 23. DLP, CASB, SSPM, DSPM và CSPM: Vai trò khác nhau

Một hệ thống có thể dùng một hoặc nhiều nhóm công cụ hỗ trợ:

| Nhóm | Phạm vi điển hình | Điểm hạn chế |
| --- | --- | --- |
| **DLP** | Phát hiện/chặn dữ liệu nhạy cảm trong content/egress | False positives/negatives, encrypted/unscannable files |
| **CASB** | Tầm nhìn/chính sách khi sử dụng SaaS | API coverage và inline controls tùy triển khai |
| **SSPM** | Posture của ứng dụng SaaS: chia sẻ, grants, settings | Cấu hình đúng không chứng minh nội dung sạch |
| **DSPM** | Phát hiện/classify data stores và quyền liên quan | Có thể thiếu indirect copies/provider contexts |
| **CSPM** | Cloud resource/config posture, public exposure | Không đủ cho app-level authorization/recipient purpose |
| **IAM governance** | Quyền principal, groups, access review | Không tự xác định data field nào cần gửi |
| **Cloud DLP gateway** | Inspect content trước share/export | Cần unstructured/OCR và exception handling |
| **Audit/SIEM** | Phân tích sự kiện share/download | Không bao trùm local screenshots/external copies |

### 23.1. DLP không thay data minimization

Nếu Notification Service chỉ cần status, không nên phát full customer data rồi “hy vọng DLP bắt được”. **Giảm dữ liệu tại producer** thường mạnh hơn downstream regex scan.

### 23.2. Quét nội dung có thể tự tạo bản copy

Một DLP scanner gửi file Restricted tới provider khác để phân tích có thể tạo thêm recipient. Cần **processor approval, region, retention, key scope, scanner outputs và evidence controls**; không mở rộng dữ liệu vô thức vì đang kiểm tra bảo mật.

### 23.3. Classification drift và inherited permission drift

Nếu file đổi nhãn từ Internal thành Restricted, share policies cần được re-evaluate. Nếu group membership đổi hoặc folder moved, effective access cũng thay đổi dù file label không đổi. Review đồng thời **content classification và quyền thực**.

## 24. Share policy-as-code cho cloud và SaaS

Pseudo YAML sau **không phải cấu hình có thể chạy nguyên văn** của một cloud provider. Nó diễn tả yêu cầu mà PDP, gateway, IaC, SaaS API và verifiers cần thực thi.

~~~yaml
policy_id: cloud_sharing_governance
version: 5
taxonomy_ref: approved_data_classification_v3

defaults:
  unclassified_data: restrict_and_review
  anonymous_share: deny_for_nonpublic
  missing_tenant_or_owner: deny
  unapproved_external_recipient: deny
  missing_purpose: deny
  missing_retention_or_hold_status: review
  raw_signed_url_in_logs: forbidden
  client_supplied_bucket_key: untrusted
  expired_grant: deny
  denied_share_evidence_contains_raw: forbidden

share_request_require:
  - verified_actor_and_workload
  - trusted_source_asset_ref
  - server_resolved_tenant_scope
  - current_classification_and_field_categories
  - approved_purpose_and_recipient
  - minimum_fields_and_actions
  - expiry_and_revocation_owner
  - retention_and_hold_evaluation
  - policy_version_and_evidence_ref

rules:
  - id: PUBLIC_RELEASE
    when:
      data_classification: Public
      owner_approved_publication: true
      content_and_metadata_reviewed: true
    actions:
      - publish_to_approved_public_endpoint
      - audit_public_release

  - id: SENSITIVE_PARTNER_SHARE
    when:
      data_classification_any: [Confidential, Restricted]
      recipient_type: external_named
    require:
      - trusted_recipient_identity
      - named_purpose_and_asset_scope
      - approved_protection_and_region
      - minimal_projection_or_redaction
      - short_lived_access_policy
      - no_unapproved_reshare
      - per_target_access_verification
    otherwise: deny_or_review

  - id: OAUTH_INTEGRATION
    when: { share_mechanism: oauth_connector }
    require:
      - app_publisher_review
      - approved_minimum_scopes
      - per_resource_authorization
      - token_storage_and_revoke_plan
      - recipient_copy_retention_review

  - id: CROSS_ACCOUNT_OR_REGION
    when:
      external_trust_boundary: true
    require:
      - trust_principal_review
      - key_grant_and_resource_policy_review
      - location_and_processor_approval
      - data_export_and_restore_plan

  - id: GRANT_EXPIRY_OR_REVOKE
    when:
      grant_not_currently_approved: true
    actions:
      - deny_serving
      - revoke_effective_grants
      - expire_urls_where_supported
      - invalidate_approved_caches
      - reconcile_downstream_copies
      - verify_access_denied

governance:
  require_per_target_evidence: true
  require_reapproval_after_scope_change: true
  verify_permissions_not_only_ui_labels: true
  allow_public_only_with_explicit_publication_decision: true
  audit_metadata_only: true
  preserve_hold_scopes_separately: true
~~~

### 24.1. Policy phải có enforcement

YAML không tự chặn URL hoặc revoke grants. Kết nối tới **application authorization, IAM, SaaS sharing API, storage policy, KMS, link broker, export jobs, DLP, webhook producer và restore workflow**. Test **effective behavior**, không chỉ code review.

### 24.2. Quy tắc không được tự dùng classification thay tenant

Restricted data cho tenant B không được chia sẻ với actor tenant A dù hai bên đều có clearance Restricted. **Asset ownership/tenant constraints là mandatory**.

### 24.3. Exception có phạm vi và hạn

Một owner phê duyệt share exception cần ghi **asset(s), recipient, action, purpose, duration, compensating controls, review due**, không tạo “allow all external forever”.

## 25. Java/Spring Boot: Service boundary kiểm tra trước khi cấp chia sẻ

Ví dụ sau minh họa **quy trình request → decision → grant**. Đây không phải dự án Spring Boot hoàn chỉnh; các interface domain giả định cần được triển khai, xác thực và kiểm thử. Không để endpoint nhận bucket path, resource ARN hoặc IAM policy trực tiếp từ user.

~~~java
import java.time.Instant;
import java.util.List;

public record ShareRequest(
        String assetRef,
        String intendedRecipientRef,
        String purposeRef,
        List<String> requestedFieldRefs,
        Instant requestedExpiry) {}

public record ApprovedShareScope(
        String sourceAssetRef,
        String tenantRef,
        String recipientRef,
        String decisionRef,
        String policyVersion,
        List<String> allowedFieldRefs,
        Instant expiry) {}

public record IssuedShare(
        String grantRef,
        String state,
        Instant expiresAt) {}

public interface SharePolicy {
    ApprovedShareScope requireApprovedScope(
            AuthenticatedActor actor, ShareRequest input);
}

public interface SafeShareGateway {
    IssuedShare issueTimeBoundRecipientGrant(
            ApprovedShareScope approved);
}

public final class CloudSharingService {
    private final SharePolicy policy;
    private final SafeShareGateway gateway;

    public CloudSharingService(
            SharePolicy policy, SafeShareGateway gateway) {
        this.policy = policy;
        this.gateway = gateway;
    }

    public IssuedShare requestShare(
            AuthenticatedActor actor,
            ShareRequest input) {

        // Policy tự resolve tenant/owner/labels/holds từ nguồn tin cậy.
        ApprovedShareScope approved =
                policy.requireApprovedScope(actor, input);

        // Gateway chỉ phát grant theo approved scope,
        // không chấp nhận raw object path từ client.
        IssuedShare result =
                gateway.issueTimeBoundRecipientGrant(approved);

        // Không trả signed URL/signature trong audit ở đây.
        // Grant created không tự đồng nghĩa recipient đã truy cập.
        return result;
    }
}
~~~

### 25.1. Production requirements

Cần bổ sung **idempotency key, transaction/outbox, recipient authentication, grant ownership, policy version CAS, retries/backoff, provider-specific semantics, failure reconciliation, audit và verifier**. Với thao tác bulk/Restricted data, có thể cần **separation of duties**.

### 25.2. Quyền direct cloud không được bypass service

Một service có thể kiểm tra tốt nhưng nhân viên vẫn có **console/IAM access** trực tiếp tới bucket. Governance phải xử lý cả data plane ngoài API: cloud admin, service accounts, backup operators, BI grants, direct signed URLs và external groups.

### 25.3. Không dùng log.exception để in raw request

Request fields có thể chứa ref liên kết tenant/người. Ghi **requestRef/action/status/decisionRef** và sanitized failure; không log full token, URL, raw asset bytes hoặc customer object.

## 26. SQL ledger: Theo dõi grants, recipients và verification

Các bảng minh họa:

~~~text
data_assets(
  asset_ref, tenant_ref, owner_ref,
  category_refs, classification_ref,
  source_version, lifecycle_state
)

share_decisions(
  decision_ref, asset_ref, tenant_ref,
  purpose_ref, recipient_ref, approved_actions,
  approved_field_refs, policy_version,
  approved_by_ref, effective_at, expires_at
)

share_grants(
  grant_ref, decision_ref, provider_ref,
  provider_resource_ref, recipient_ref,
  grant_state, issued_at, revoked_at,
  last_verified_at, evidence_ref
)

share_access_events(
  event_ref, grant_ref, action_type,
  actor_ref, observed_at, result_code
)

share_copy_targets(
  copy_ref, grant_ref, target_kind,
  recipient_ref, retention_ref, state,
  evidence_ref
)

share_verification(
  evidence_ref, grant_ref, method_ref,
  effective_action, observed_state,
  policy_version, verified_at
)
~~~

### 26.1. Query tìm grants cần kiểm tra

~~~sql
-- SQL minh họa; timestamp/time zone theo database thực.
SELECT
    g.grant_ref, g.recipient_ref, g.grant_state,
    d.expires_at, a.classification_ref
FROM share_grants g
JOIN share_decisions d
  ON d.decision_ref = g.decision_ref
JOIN data_assets a
  ON a.asset_ref = d.asset_ref
 AND a.tenant_ref = d.tenant_ref
WHERE g.grant_state IN ('ACTIVE', 'UNKNOWN')
  AND (
       d.expires_at < CURRENT_TIMESTAMP
       OR a.lifecycle_state = 'RESTRICTED_OR_DELETE_PENDING'
      );
~~~

**Không tự revoke bằng một query** dựa label/state chưa kiểm chứng; đây là báo cáo phục vụ reconciliation. Việc revoke phải áp actor/resource/policy conditions, hold và grant version để tránh phá workflow hợp lệ.

### 26.2. Idempotent revoke transition

~~~sql
UPDATE share_grants
SET grant_state = 'REVOKE_REQUESTED'
WHERE grant_ref = :trusted_grant_ref
  AND grant_state = 'ACTIVE'
  AND EXISTS (
    SELECT 1
    FROM share_decisions d
    WHERE d.decision_ref = share_grants.decision_ref
      AND d.tenant_ref = :verified_tenant_ref
  );
~~~

Đây là **pseudo SQL**; ứng dụng thật cần auth, optimistic locking, actor/audit và provider reconciliation. Chuyển trạng thái trong DB chưa đồng nghĩa cloud provider đã revoke effective permission.

## 27. Revocation semantics: Điều gì thực sự bị thu hồi?

Thu hồi quyền cần phân biệt nhiều lớp:

| Lớp | Kết quả có thể kiểm tra | Không được suy |
| --- | --- | --- |
| Application share record | Grant state changed | Cloud permission đã mất |
| SaaS ACL/group | Named recipient bị gỡ | External copies/forwarded messages đã xóa |
| Cloud IAM/policy | Principal không còn GetObject qua đường test | Credential/cache/session mọi nơi đã kết thúc |
| KMS grant | Không decrypt object mới | Plaintext trước đó tự biến mất |
| Signed URL | Hết hạn hoặc token bị invalidated theo cơ chế | Cached response/download biến mất |
| CDN/API cache | Entry invalidated/expired | Browser hoặc external cache sạch |
| OAuth app access | Token/grant bị revoke | App data đã đồng bộ bị xóa |
| Partner copy | Bên nhận xác nhận đã xử lý | Mọi onward subprocessors đã verified |
| Backup/restore | Restore gate chặn stale permissions | Snapshot đã xóa vật lý |
| Viewer UI | Link trả access denied | Người nhận không còn bản đã chụp/tải |

### 27.1. Trình tự thu hồi theo rủi ro

~~~text
Business grant no longer authorized
 -> enforce application read deny
 -> revoke SaaS/IAM/object/link permissions
 -> revoke OAuth/key permissions when applicable
 -> invalidate controlled caches
 -> verify effective deny on each serving path
 -> notify downstream recipients and reconcile copies
 -> track backup/retention/disposal separately
 -> close only scope with verified evidence
~~~

### 27.2. Đừng dùng “delete source object” như cách đầu tiên cho mọi share

Nếu một object cần giữ làm chứng cứ hoặc phục vụ customer A hợp lệ, giải pháp có thể là **gỡ recipient B** thay vì xóa object toàn cục. Scope và preservation hold phải được đánh giá trước destructive action.

### 27.3. Stale authorization sau restore

SaaS export, IAM policy hoặc DB snapshot từ trước revoke có thể đưa trở lại danh sách grants cũ khi recovery. Restore runbook phải nạp **current authorization/revocation ledger** và kiểm tra quyền trước serving.

## 28. Monitoring và phát hiện chia sẻ bất thường

**Cloud sharing** có thể mở quyền dần qua nhiều grants nhỏ: một guest được thêm vào group, file được chuyển folder, OAuth app được cấp scope rộng, hoặc scheduled export bắt đầu xuất dữ liệu.

### 28.1. Chỉ số nên theo dõi

| Chỉ số / tín hiệu | Câu hỏi vận hành | Giới hạn |
| --- | --- | --- |
| Publicly accessible sensitive assets | Có object/file Confidential accessible anonymously? | Scanner không luôn thấy mọi indirect path |
| Anyone links created | Bao nhiêu link mới phát sinh? | Một link Public hợp lệ không phải incident |
| External recipients | Có recipient/domain/app mới? | Domain allowlist không tự chứng minh purpose |
| Share grants without owner | Grant nào thiếu sponsor/data owner? | Phải review, không auto-delete mù |
| Grants past expiry | Quyền nào chưa được revoke? | Expiry state chưa chắc effective deny |
| Cross-account trust drift | Principal/trust policies thay đổi? | Có thể do maintenance hợp lệ |
| OAuth scopes expanded | App nào xin quyền mới? | Consent history và source asset khác nhau |
| Bulk downloads/exports | Có tốc độ/volume khác thường? | Không kết luận xấu nếu chưa điều tra |
| Link creation→download delay | Tài liệu được xem khi nào? | Không chứng minh người đọc danh tính qua anonymous link |
| Public bucket or ACL regression | IaC/cloud posture bị nới? | Context service/provider cần xác minh |
| Cross-region copy drift | Dữ liệu tới nơi chưa được duyệt? | Không suy vi phạm pháp lý từ location đơn lẻ |
| DLP violations | Có raw PII/secrets trong share/export? | False negatives và encrypted files |
| Missing classification | Assets chưa có nhãn đáng tin? | Không mặc định Public |
| Unknown external copies | Có provider/recipient ngoài lineage? | Inventory thường không hoàn hảo |
| Revocation verification backlog | Có grants đã revoke nhưng chưa test deny? | Revoke API response không đủ |
| Share exceptions overdue | Quyền đặc biệt nào hết review due? | Không mở rộng không thời hạn |
| Key decrypt/export grants | Ai có đường decrypt raw? | Encryption at rest không thay IAM |
| Restore access regression | Recovery có hồi sinh grant cũ? | Cần diễn tập thực tế |
| Telemetry leakage | Logs/traces có signed URLs/tokens? | Regex zero matches không chứng minh an toàn |

### 28.2. Alert theo rủi ro, không chỉ số lượng

Một public link cho tài liệu Public có thể hợp lệ; một file Restricted bị mở quyền anonymous dù chưa ai truy cập cũng cần xử lý. Risk score có thể kết hợp **classification, recipient, anonymous reachability, action scope, data volume, location, time, existing controls** và confidence.

### 28.3. Data minimization cho monitoring

Security analytics cũng có thể sao chép raw filenames, signed URLs, customer IDs và document snippets. Ưu tiên **assetRef, principalRef, policy rule, action, timestamp, status, risk category** thay full URL/content. Dashboard monitoring cần access và retention.

## 29. Incident response khi dữ liệu cloud bị chia sẻ sai

Một tình huống phổ biến: tài liệu Confidential được đặt trong folder có anyone-with-link và đường link xuất hiện trong email hoặc logs. Điều cần làm không chỉ là đổi visibility sang Private.

### 29.1. Quy trình đề xuất

1. **Xác định nguồn phát hiện:** DLP alert, public access scanner, audit, người báo hoặc provider event.
2. **Xác thực phạm vi:** asset/object/version, tenant, classification, URL/grant, recipient, region và thời điểm.
3. **Containment:** giới hạn public/guest access, tắt share links sai, tạm ngăn export hay revoke token theo thẩm quyền.
4. **Bảo toàn bằng chứng phù hợp:** log grant/access, quyết định, policy version; không copy raw file vào ticket.
5. **Điều tra access thực tế:** download/log/API activity theo khả năng quan sát, phân biệt “được phép truy cập” và “đã truy cập”.
6. **Kiểm tra bản sao:** CDN/preview/cache, email/chat, partner, OAuth app, local sync, backups.
7. **Xử lý credential:** nếu token/key bị lộ, review rotate/revoke và blast radius.
8. **Đánh giá nghĩa vụ thông báo:** theo team, hợp đồng, chính sách và luật áp dụng; không tự đưa thời hạn cố định khi thiếu ngữ cảnh.
9. **Sửa gốc:** default sharing, IAM, data projection, DLP, review gate, tests hoặc misconfiguration.
10. **Xác minh containment:** anonymous/wrong-tenant/old link test, effective permissions.
11. **Theo dõi residual risk:** downloaded copies, unknown recipients, external provider attestation.
12. **Đóng incident có điều kiện:** evidence cho từng target, chủ sở hữu và follow-up.

### 29.2. Đừng hứa xóa từ Internet

Nếu một URL Public được bot cache/crawl hoặc file đã tải xuống, thu hồi grant ở nguồn **không thể chắc chắn thu hồi mọi bản copy**. Báo cáo incident phải ghi **known exposure, observed downloads, unknown copies và containment status**, không dùng một dấu Done để thay bằng chứng.

### 29.3. Chứng cứ và preservation hold

Một incident có thể yêu cầu giữ log/chứng cứ theo chính sách. Chia sẻ sai vẫn phải được chặn, nhưng không xóa mù **forensic evidence hoặc những bản được giữ hợp lệ**. Tách evidence vault có quyền khỏi regular collaboration.

### 29.4. Nguyên nhân gốc thường ở quy trình

- UI mặc định anyone link.
- Folder inheritance và group membership không được review.
- Script tạo signed URL dài hạn.
- API serializer trả full entity.
- OAuth app scope vượt nhu cầu.
- Developer cho public bucket để “fix 403”.
- Không có expiry/review cho external guest.
- Backup restore đưa chính sách cũ trở lại.
- DLP không scan PDF/OCR hoặc phần nội dung ẩn.
- Alert có nhưng không có owner.

## 30. CI/CD, IaC và môi trường thử nghiệm cloud sharing

Các chính sách chia sẻ nên được kiểm tra **trước deployment** và sau thay đổi, không chỉ khi phát hiện incident.

### 30.1. Preventive controls trong pipeline

- Scan IaC cho public resource grants, wildcard/trust policy không đúng.
- Yêu cầu approval cho **new external principal, public endpoint hoặc cross-region copy**.
- Test bucket/container private-by-default.
- Validate KMS key policies và service account scopes.
- Chặn hardcoded access keys/signed URLs trong repository.
- Không copy production snapshot sang staging/dev nếu không có ngoại lệ được duyệt.
- Dùng **synthetic fixtures**, object store sandbox và mock partner APIs.
- Đặt expiry/cleanup cho test buckets/objects và integration credentials.
- Kiểm tra deployment creates/moves object không tự biến nó thành public.
- Test failed IaC rollout không để lại resource policy mở.
- Ghi resource/grant versions để rollback không làm hồi sinh quyền rộng.

### 30.2. Pseudo IaC review

~~~yaml
resource_class: cloud_object_storage
asset_purpose: proof_of_delivery_evidence
default_access: private
public_access_policy: blocked_unless_approved_public_release
policy_constraints:
  - no_anonymous_read_for_nonpublic
  - no_wildcard_decrypt_grants
  - approved_region_only
  - encrypted_at_rest
  - grant_tenant_scope_required
  - audit_share_and_access_events
lifecycle:
  retention_ref: evidence_storage_lifecycle
  hold_check_before_delete: required
testing:
  deny_anonymous_get: required
  deny_other_tenant_get: required
  deny_overbroad_list: required
  verify_revoked_access: required
~~~

Đây là policy học tập, không phải file Terraform/CloudFormation có thể chạy trực tiếp. Với sản phẩm thực, cần sử dụng đúng resource/schema và validate hiệu lực từ provider.

### 30.3. Test với môi trường cách ly

Một integration test có thể tạo **private test object** và thử anonymous GET, wrong-account GET và approved-recipient GET. Không thử bằng production chứng từ thật hoặc public publish raw data để “xem có lộ không”.

### 30.4. Rollback có rủi ro quyền

Rollback một release IaC có thể khôi phục bucket policy từng mở rộng hoặc account trust cũ. Runbook phải đối chiếu với **current revocation, classification và share decision ledger**, không xem old config luôn an toàn.

## 31. Cloud sharing trong AI, OCR, analytics và dữ liệu tổng hợp

Cloud sharing có thể gián tiếp xảy ra khi dữ liệu đi vào **AI prompt, OCR API, RAG ingestion, embedding service, BI connector hoặc synthetic data generator**.

### 31.1. AI provider là recipient, không chỉ một API call

Một request AI có thể đi qua **prompt formatting, logs, model gateway, remote provider, tool calls, trace context, cached responses và vector indexes**. Đánh giá các yếu tố:

- Có cần raw dữ liệu không, hay dùng schema/metadata/synthetic sample?
- Fields nào thật sự cần để phân loại?
- Provider/account/region/model/service có được duyệt không?
- Input/output/logs được giữ và dùng tiếp như thế nào theo contract/config?
- Có quyền xóa, audit hoặc kiểm tra onward copies không?
- RAG chunks, embeddings và citations có rủi ro linkability không?
- Có tách tenant và authorization ở retrieval tool không?
- Output có thể chứa lại raw content hoặc secret không?

### 31.2. Synthetic không mặc định Public

Một synthetic generator train trên dữ liệu nguồn có thể ghi nhớ raw records; phải đánh giá **duplicate/near-duplicate, membership inference và output privacy**, không lấy chữ synthetic để auto-approve external share. Nếu chỉ cần QA, rule-based fixtures không dùng raw source có thể phù hợp hơn.

### 31.3. Dashboard và AI tools có thể tạo bản sao mới

Một BI dashboard public-looking có thể export toàn bộ underlying dataset; một LLM tool có thể gọi export API bằng service principal rộng hơn user. Cần **tool authorization tied to user/tenant/purpose** và giới hạn field/row, không dựa prompt instructions.

### 31.4. Dữ liệu chưa xác minh không nên vào public demo

Nếu dữ liệu là production-derived, chưa đủ đánh giá privacy, hãy dùng **placeholder/synthetic verified fixtures** hoặc giữ trong environment có quyền. Không chọn “upload vào demo SaaS” làm bước đầu để kiểm tra dữ liệu có nhạy cảm hay không.

## 32. Verification: Chứng minh share và revoke ở từng target

Một verification plan phải phân biệt:

1. **Authorization decision:** đúng actor, tenant, source asset, purpose và recipient?
2. **Classification/field projection:** chỉ dữ liệu cần, không raw field cấm?
3. **Grant creation:** đúng resource/version, action, expiry, key/region?
4. **Effective allow:** named recipient hợp lệ có làm được hành động được duyệt?
5. **Effective deny:** anonymous, wrong tenant, revoked guest, outdated link bị chặn?
6. **Parent/side paths:** folder inheritance, direct API, service account, cross-account role, backup restore có bypass không?
7. **Content verification:** PDF/OCR/metadata/versions/search previews có phần nhạy cảm chưa xử lý không?
8. **Export and logging:** không có raw signed URL/secret trong APM, browser referrer hoặc shared ticket?
9. **Recipients and copies:** partner ACK/APPLIED/VERIFIED, offline copies hoặc unknowns được ghi riêng?
10. **Lifecycle:** expiry, revoke, owner change, hold và deletion có được kiểm chứng?
11. **Cache/CDN:** response nhạy cảm không còn phục vụ ngoài policy.
12. **Evidence:** method, environment, policy version, targetRef, timestamp, verifier identity.
13. **Recheck:** sau thay label, group membership, restore, provider change, incident.

### 32.1. Matrix bằng chứng

| Target | Test | Trạng thái có thể chứng minh |
| --- | --- | --- |
| SaaS file | Guest view/anonymous deny | EFFECTIVE_ACL_VERIFIED |
| Bucket object | IAM allow+deny scoped GET | RESOURCE_ACCESS_VERIFIED |
| KMS | Approved vs unapproved decrypt principal | KEY_ACCESS_VERIFIED |
| Signed URL | Allowed action, expiry/redirect | TOKEN_SCOPE_VERIFIED |
| Share broker | Wrong-tenant and stale grant deny | APPLICATION_PEP_VERIFIED |
| Cloud warehouse | View/row/column and export rights | DATA_PROJECTION_VERIFIED |
| OAuth app | Scopes, tokens, revoke | CONNECTOR_ACCESS_RECONCILED |
| CDN | Invalidation and origin auth | CACHE_SERVING_VERIFIED |
| Partner storage | Agreement + evidence | EXTERNAL_COPY_STATUS_KNOWN |
| Backup restore | Current grants and deletion applied | RESTORE_POLICY_GATE_VERIFIED |
| Audit | Event integrity + metadata minimization | EVIDENCE_PIPELINE_VERIFIED |

### 32.2. Kiểm tra bằng identity giả và canary có quyền

Sử dụng **test tenant A/B, fake documents và sandbox principal** để thử. Không đưa private production object lên public test link. Negative tests cần chạy cả **direct API/storage path**, không chỉ UI.

### 32.3. No hit/no access không phải physical erasure

Một revoked link trả 403 chứng minh đường đó không phục vụ theo test; không nói bytes trong backup đã bị xóa. Một provider báo status deleted nhưng app cache vẫn trả file là **partial outcome**.

### 32.4. Verification sau revoke là hành vi, không phải hình thức

Một grant record có field REVOKED nhưng cloud IAM policy vẫn cho principal khác đọc file thì bảo vệ chưa đạt. Phải kiểm tra **effective authorization graph** và asset scope. Unknown/unverifiable external targets không được gộp vào VERIFIED.

## 33. Bộ kiểm thử end-to-end Cloud sharing

| Tình huống | Kỳ vọng |
| --- | --- |
| Public brochure đã duyệt | Chia sẻ public theo owner decision và lifecycle |
| Public link cho Restricted PDF | DENY, không tạo URL |
| File thiếu classification | Restrict/review, không default Public |
| User tenant A yêu cầu file tenant B | DENY, không suy từ request tenantRef |
| Valid user muốn xem status | Chỉ trả fields tối thiểu |
| User có clearance nhưng không thuộc case | DENY theo purpose/record |
| Admin grant public bucket wildcard | IaC/policy guardrail phát hiện |
| Object prefix “private” có ACL public | Effective test phát hiện |
| Anonymous GET tới Confidential object | DENY |
| KMS grant rộng dù object IAM hẹp | Security review phát hiện |
| Signed URL expired | Deny theo cơ chế đã chọn |
| Signed URL được forward | Model chứng minh bearer risk; không gọi recipient-auth |
| Signed URL trong APM trace | Redaction/test fail trước external export |
| Browser referrer chứa URL token | Test egress/leak prevention |
| CDN còn cached PDF sau revoke | Invalidate/deny, mark partial nếu chưa |
| Folder được chuyển sang shared workspace | Re-evaluate inherited access |
| External guest thuộc nested group | Effective membership review |
| OAuth app xin all-files khi chỉ cần một file | Scope approval DENY/review |
| App refresh token sau offboarding | Revoke/token test |
| Cross-account role có trust wildcard | DENY/review |
| Cross-region copy ngoài allowlist | Block/review policy |
| Warehouse view vẫn xuất phone | Field projection test fail |
| Export API bypass UI row filter | DENY wrong tenant |
| BI aggregate có một subject | Small-cell inference review |
| Partner webhook gửi full entity | Contract test fail |
| Webhook retry/DLQ lưu raw contact | Data minimization/retention test |
| Share approval thiếu owner | REVIEW_REQUIRED |
| New hold xuất hiện trước destructive cleanup | Stop disposition/check |
| Revocation job retry sau timeout | Idempotent, reconcile state |
| SaaS provider báo ACK revoke | Không tự VERIFIED |
| Guest đã download trước revoke | Copy tracked; không hứa thu hồi |
| File version cũ còn raw | Version/preview review fail |
| Exported PDF có OCR metadata ẩn | DLP/content scan phát hiện |
| Group membership thay đổi sau share | Access drift/re-approval trigger |
| Role granted bằng old IaC rollback | Current ledger áp lại |
| Restore snapshot chứa old ACL | Reconcile before serving |
| Object key là customer email | Metadata privacy review fail |
| QA staging có prod customer backup | Không gọi test/synthetic data |
| External AI tool dùng service account toàn tenant | Tool authorization DENY |
| Share audit log chứa bearer secret | Test fail |
| Access denied chỉ ở UI, direct object GET mở | Effective security test fail |
| CDN preview được index search engine | Exposure review và takedown workflow |
| Policy engine unavailable với data Restricted | Safe restriction và incident/fallback |
| Bulk export quá limit | Approval, throttling, field limit |
| Link extension sau purpose expired | Re-evaluate/deny |
| Share recipient tên giống nhưng identity khác | Strong identity binding |
| DLP zero matches trên encrypted unknown file | Không tự coi clear |
| Delete source nhưng partner copy còn | PARTIAL/EXTERNAL_PENDING |
| Retired service account còn KMS decrypt | Offboarding drift test |
| Share public từ document template chứa sample thật | Content/provenance review |
| Error handler log full object on 403 | Sensitive logging test fail |

### 33.1. Given–When–Then

~~~text
Given:
  - tenant A và B đều có local orderRef=041
  - actor A có quyền xem status chỉ trong tenant A
When:
  - actor A yêu cầu share PDF của tenant B
Then:
  - source ownership lookup từ server từ chối
  - không sinh signed URL hay thêm guest ACL
  - audit có assetRef/safe reason, không raw PDF

Given:
  - document Confidential đã được share cho reviewer ngoài
  - review purpose hết hiệu lực
When:
  - grant expiry/revoke job chạy
Then:
  - application và provider permissions được thu hồi
  - anonymous/reviewer access bị deny theo test
  - prior downloads được quản trị riêng
  - tổng trạng thái chưa VERIFIED nếu downstream copies pending

Given:
  - signed URL có query signature
  - HTTP client và APM tạo spans/logs
When:
  - recipient tải tài liệu
Then:
  - raw URL/signature không được ghi vào telemetry
  - có grantRef và status code phục vụ điều tra
  - redirect không gửi token tới untrusted host

Given:
  - một DOC Restricted được đưa vào SaaS folder
  - folder đã share cho external group
When:
  - user lưu/move file vào folder
Then:
  - effective ACL inheritance được đánh giá
  - policy chặn hoặc yêu cầu approval/hạn scope
  - không coi label đúng nghĩa folder permission đúng

Given:
  - disaster recovery khôi phục snapshot trước revoke
When:
  - service chuẩn bị mở traffic
Then:
  - current share decision/revocation ledger được apply lại
  - cross-account/key grants và link broker được revalidate
  - negative access probes pass trước serving
~~~

## 34. Case study: Chia sẻ chứng từ và trạng thái giao hàng

Một nền tảng giao vận dùng:

~~~text
orders(
  order_ref, tenant_ref, customer_ref,
  recipient_phone, delivery_address,
  status, delivery_note
)

delivery_evidence(
  document_ref, tenant_ref, order_ref,
  pdf_object_ref, classification, version
)

share_requests(
  request_ref, asset_ref, actor_ref,
  recipient_ref, purpose_ref, requested_action
)

share_decisions(
  decision_ref, tenant_ref, asset_ref,
  approved_scope, policy_version, expiry
)

share_grants(
  grant_ref, decision_ref, provider_target_ref,
  state, issued_at, revoked_at, verification_ref
)
~~~

### 34.1. Tình huống ban đầu

- **Order Service** chứa raw phone, địa chỉ, ghi chú và status.
- **Document Service** tạo PDF xác nhận giao hàng, một số PDF có hình ảnh/chữ ký/OCR.
- **Support** cần tra cứu tài liệu khi giải quyết khiếu nại.
- **Courier** chỉ cần thông tin đơn trong phạm vi được phân công và thời gian hợp lệ.
- **Partner logistics** chỉ cần status và một số chứng cứ theo trường hợp.
- **Cloud object bucket** mặc định private nhưng một người tạo policy công khai ở prefix test.
- **SaaS workspace** có folder “Partner shared”; file Confidential bị copy vào folder có guest group rộng.
- **Share API** dùng signed URL lâu và ghi full URL trong trace lỗi.
- **Warehouse** cấp một dashboard export raw rows.
- **OCR search index** và **CDN thumbnail** giữ bản của file cũ.
- **Cross-region backup** và provider logs có retention riêng.
- **SaaS integration OAuth** có quyền đọc mọi files thay vì chỉ folder cần.
- Sau khi hợp đồng partner kết thúc, guest account bị disable nhưng **role trust và app token vẫn còn**.
- Một số chứng từ nằm trong **preservation hold**, không thể xóa mù.

### 34.2. Asset lineage

~~~mermaid
flowchart TD
    A[(Orders source)] --> B[Document renderer]
    B --> C[(Private PDF bucket)]
    C --> D[SaaS external folder]
    C --> E[Authenticated share gateway]
    C --> F[OCR / search]
    C --> G[CDN thumbnail]
    C --> H[Backup / DR]
    E --> I[Named partner reviewer]
    I --> J[Partner download / onward copies]
    A --> K[Status-only webhook]
    L[Data classification and share policy] --> E
    L --> D
    M[Grant and copy ledger] --> E
    M --> I
    M --> J
~~~

### 34.3. Quyết định theo recipient

| Recipient | Dữ liệu thật sự cần | Cách share phù hợp hơn |
| --- | --- | --- |
| Customer | Status đơn của chính mình | Authenticated API; no raw internal note |
| Courier đang phụ trách | Fields giao hàng theo assignment | Time-bound app view, không bucket list |
| Support case worker | Chứng cứ đúng case, fields theo role | Authenticated viewer + audit |
| Partner trạng thái | OpaqueShipmentRef + status/time | Scoped webhook, no full entity |
| Partner tranh chấp | Document version đã review/redact | Named grant/portal, expiry và recipient controls |
| BI analyst | Aggregate status/zone | Approved view, small-group check |
| QA/vendor demo | Synthetic fixtures | Không dùng production PDF |
| DR operator | Backup cho recovery | Isolated restore role, current grants/holds |

### 34.4. Runbook triển khai

1. Inventory object assets, version IDs, field labels, owner, tenant, holds và downstream copies.
2. Xác minh actor/recipient purpose, xác thực và source asset ownership.
3. Dùng **minimal projection** cho status; chỉ tạo PDF nếu purpose thật sự cần.
4. Scan/review PDF **pages, OCR text, metadata, EXIF và attachments** trước external sharing.
5. Kiểm tra inherited SaaS folder ACL, external guests, OAuth scopes.
6. Đóng public bucket prefix ngoài mục đích; chuyển authorized content tới private resource scope.
7. Với document nhạy cảm, ưu tiên authenticated portal; signed URL chỉ khi không cần recipient binding ngay và semantics phù hợp.
8. Hạn signed URL lifetime, không log full URL trong APM, referrer, chat/ticket.
9. Kiểm tra service role, cross-account trust, IAM GetObject, KMS Decrypt và export.
10. Tách Partner Status webhook khỏi evidence file sharing; không emit full OrderEntity.
11. Với BI, dùng views/aggregates, check row/column access và differencing risk.
12. Ghi share decision/grantRefs theo tenant/asset/action/purpose/expiry.
13. Chạy test positive/negative quyền ở gateway, direct object API, SaaS, OAuth.
14. Rà CDN/previews/OCR/index/versions, external downloads và backup policies.
15. Khi purpose hết, revoke named grants, URL access, app tokens và role trusts liên quan.
16. Với chứng từ có hold, giữ đúng evidence vault nhưng chặn shared view không còn được phép.
17. Diễn tập restore để không đưa old grants hoặc raw versions ra phục vụ.
18. Đối soát external partner copy status và giữ UNKNOWN/PENDING nếu thiếu attestation.
19. Bổ sung IaC guardrails, sharing defaults, DLP/classification triggers và monitoring.
20. Chỉ đóng review theo **evidence từng target**, không tuyên bố mọi bản sao đã biến mất.

### 34.5. Share decision JSON minh họa

~~~json
{
  "shareRef": "SHARE-DEMO-072",
  "sourceAssetRef": "DOC-DEMO-041",
  "tenantRef": "TENANT-DEMO-1",
  "sourceVersion": "V3",
  "classification": "Confidential",
  "purposeRef": "proof_of_delivery_dispute_review",
  "recipientRef": "APPROVED-PARTNER-REVIEWER",
  "allowedActions": ["VIEW_MINIMAL_EVIDENCE"],
  "redactionProfileRef": "POD-EXTERNAL-V2",
  "expiresAt": "2026-12-07T00:00:00Z",
  "authorizationDecisionRef": "DECISION-DEMO-5",
  "grantState": "ACTIVE_VERIFIED",
  "copyReviewState": "EXTERNAL_ACK_PENDING",
  "evidenceRef": "EVIDENCE-DEMO-101"
}
~~~

Không có raw phone, địa chỉ, signature hoặc full signed URL. Values giả chỉ minh họa; JSON không phải token cấp quyền. Trạng thái ACTIVE_VERIFIED chỉ đúng khi có effective permission test phù hợp.

### 34.6. Đánh giá kết quả

Một kết quả mẫu:

~~~text
STATUS_API:              VERIFIED (recipient-specific fields)
DOCUMENT_GATEWAY:        VERIFIED (named access and wrong-tenant deny)
BUCKET_PUBLIC_EXPOSURE:  REMEDIATED + NEGATIVE_TEST_PASSED
SAAS_FOLDER_ACL:         PARTIAL (external group membership review)
OAUTH_CONNECTOR:         REVOKE_PENDING
PARTNER_DOWNLOADED_PDF:  EXTERNAL_CONFIRMATION_PENDING
CDN_PREVIEW_CACHE:       IN_VALIDATION
BACKUP_SNAPSHOT:         RETAIN_UNDER_APPROVED_POLICY
RESTORE_GATE:            PENDING_DR_TEST
OVERALL:                 PARTIAL
~~~

**Không đánh dấu VERIFIED** cho toàn quy trình khi external group, OAuth connector hoặc CDN chưa đối soát. Giữ source backup có retention hợp lệ không tự là lỗi, nhưng phải có controls và restore reconciliation.

### 34.7. Câu hỏi thực hành

1. Vì sao signed URL không ràng buộc danh tính recipient giống một authenticated portal?
2. Một link hết hạn có thu hồi được file đã tải không?
3. Nếu UI giấu nút download, dữ liệu có chắc không bị sao chép?
4. Một cross-account role được trust vì sao có thể tạo confused deputy?
5. Nếu file Restricted nằm trong folder external shared, label có chặn truy cập không?
6. Khác biệt giữa grant đã created và effective access verified?
7. Vì sao webhook status không nên gửi full order entity?
8. Khi nào raw data trong analytics dashboard có thể rò qua export?
9. Vì sao object prefix có tên private không đủ để bảo vệ?
10. Những vùng hoặc provider nào phải được review khi có CDN/DR?
11. Khi offboarding contractor, ngoài guest account còn cần thu hồi gì?
12. Tại sao OAuth consent không thay business data owner approval?
13. Khi DLP cần quét file, có thể phát sinh recipient mới ở đâu?
14. Nếu public link đã bị search engine crawl, incident report cần ghi gì?
15. Khi có preservation hold, nên revoke share hay xóa nguồn?
16. Restore có thể hồi sinh quyền cũ và dữ liệu cũ như thế nào?

## 35. Sai lầm thường gặp trong Cloud sharing

**Sai lầm 1 — “Link khó đoán nên giống auth.”** Bearer link có thể bị chuyển tiếp, log hoặc dùng bởi người không nằm trong danh sách duyệt.

**Sai lầm 2 — “Signed URL hết hạn nghĩa file đã xóa.”** Copy tải trước đó và CDN/backup tồn tại độc lập.

**Sai lầm 3 — “Label Restricted trên file tự chặn quyền.”** Cần effective IAM/SaaS ACL/API PEP và verify.

**Sai lầm 4 — “Thêm folder riêng là đủ.”** Folder/prefix không tự là security boundary; phải kiểm tra inheritance và resource policy.

**Sai lầm 5 — “Encrypt là được phép share.”** KMS decrypt và purpose/recipient còn phải duyệt.

**Sai lầm 6 — “Admin consent nghĩa app được đọc mọi data.”** Business owner và data minimization vẫn có hiệu lực.

**Sai lầm 7 — “Một group chỉ có vài người nên an toàn mãi.”** Group membership có thể tăng qua thời gian.

**Sai lầm 8 — “Ẩn nút Download là không thể sao chép.”** Screenshots, copy content và offline sync còn có thể xảy ra.

**Sai lầm 9 — “Đã revoke guest là đã offboard.”** App tokens, role trust, key grants và external copies có thể còn.

**Sai lầm 10 — “Bucket private nhưng API có service account rộng là ổn.”** Application confused deputy và direct export vẫn có thể lộ.

**Sai lầm 11 — “Không có download event nghĩa không ai xem.”** Logs có blind spots, preview/forward hoặc external caches.

**Sai lầm 12 — “DLP zero matches chứng minh không PII.”** Hidden metadata, OCR, encrypted files và false negatives.

**Sai lầm 13 — “Trả PDF nguyên là dễ nhất.”** Recipient có thể chỉ cần status hoặc đoạn chứng cứ redact.

**Sai lầm 14 — “Share một lần rồi quên.”** Purpose, expiry, label, group, vendor và asset state thay đổi.

**Sai lầm 15 — “Rà UI quyền là đủ.”** Direct APIs, KMS, versions, aliases và external provider paths phải test.

**Sai lầm 16 — “Restore là khôi phục đúng quyền.”** Snapshot có grants và dữ liệu stale cần reconciliation.

**Sai lầm 17 — “GDPR hay luật nào cũng yêu cầu chung một thời hạn.”** Quy định phụ thuộc ngữ cảnh, không tự bịa số ngày.

**Sai lầm 18 — “Chỉ có source là dữ liệu nhạy cảm.”** Previews, thumbnails, OCR, logs, CSV exports và backups đều có thể chứa dữ liệu.

**Sai lầm 19 — “Ai có clearance đều được xem.”** Tenant, record ownership, purpose và action phải kiểm tra riêng.

**Sai lầm 20 — “Provider ACK là dữ liệu đã được xóa.”** ACK chỉ là một mốc; cần outcome/verification theo khả năng thực.

## 36. Checklist triển khai Cloud sharing

- **Inventory:** Có source asset, versions, owner, lineage và target copies.
- **Classification:** Category/label có authority, không default Public khi thiếu nhãn.
- **Purpose:** Mỗi request có lý do, recipient và business workflow được duyệt.
- **Minimal data:** Field/row/document projection, không full entity mặc định.
- **Tenant boundary:** Actor và asset tenant server-derived, cross-tenant deny.
- **Named identity:** Recipient được xác thực, group membership được review.
- **Public sharing:** Chỉ cho asset Public có explicit publication approval.
- **SaaS ACL:** Folder/workspace inheritance, guest, edit/reshare/download actions.
- **Cloud storage:** Bucket/ACL/IAM, object version, access points và private default.
- **Cross-account:** Trust principal, session conditions, action/resource scope.
- **Signed URL:** Purpose, action, expiry, cache/referrer/logging và revoke semantics.
- **OAuth apps:** Consent, scopes, tokens, app publisher, offboarding.
- **APIs/webhooks:** Recipient-specific DTO, retries/DLQ và no raw secrets.
- **Analytics/BI:** Authorized views, rows, columns, aggregates và export rights.
- **AI/OCR:** Source minimization, provider/region approval, model/output copies.
- **Location:** Region/subprocessors/backup/CDN assessed theo policy áp dụng.
- **Encryption:** KMS key access, TLS, plaintext copies và crypto-erasure constraints.
- **Data transformations:** Mask/redact/aggregate được review, không auto Public.
- **Lifecycle:** Approved expiry, renew review, revoke owner, copy retention.
- **DLP:** Scan content/attachments/OCR và xử lý uncertainty có review.
- **CASB/SSPM/DSPM/CSPM:** Posture và discovery bổ sung, không thay app PEP.
- **Audit:** Metadata-only, không log full signed URL/credentials.
- **Monitoring:** Anonymous exposure, external grants, overdue/revocation drift.
- **Verification:** Positive và negative tests qua UI/API/direct resource paths.
- **External copies:** ACK/APPLIED/VERIFIED riêng, onward sharing thuộc scope.
- **Backups:** Retention, holds, restore current grant/deletion ledger.
- **Incident:** Containment, evidence, source remediation, residual risks.
- **CI/IaC:** Static policy checks và synthetic sandbox tests.
- **Offboarding:** Guest, group, OAuth, cross-account, keys và exports.
- **Exceptions:** Scope, approver, duration, compensating control và due date.
- **Closure:** Unknown/partial không tự thành VERIFIED.
- **Next review:** Label, recipient, vendor, purpose, folder, region, key hoặc schema đổi.

## 37. Tổng kết

**Cloud sharing** là hoạt động trao quyền hoặc chuyển dữ liệu qua object storage, SaaS, cloud IAM, signed URLs, APIs, OAuth apps, analytics và những bên xử lý tiếp theo. Rủi ro không chỉ là một link công khai: **folder ACL, service principals, role trust, KMS grants, exports, previews, CDN, backups, telemetry và bản sao phía người nhận** đều có thể mở rộng phạm vi truy cập.

Chuỗi thực hành phù hợp là **kiểm kê asset và classification → xác minh actor/tenant/recipient/purpose → chọn tối thiểu fields/rows/document versions → chọn kênh chia sẻ có quyền và vòng đời rõ → áp IAM/SaaS ACL/API/KMS/region controls → kiểm chứng effective allow/deny → ghi grant và access evidence → theo dõi drift → expire/revoke quyền → đối soát cache, recipient copies, retention, hold và restore**.

Kết quả tốt là người nhận **chỉ được tiếp cận thông tin cần thiết cho nhiệm vụ đã duyệt**, tài nguyên không bị công khai ngoài ý muốn, quyền tạm thời không biến thành quyền vĩnh viễn, và việc thu hồi được **chứng minh theo từng đường truy cập**. Với các bản sao ngoài phạm vi kiểm soát trực tiếp, phải ghi trung thực **PENDING/UNKNOWN hoặc residual risk** thay vì coi một cú nhấn Revoke là đã xóa mọi dữ liệu.




