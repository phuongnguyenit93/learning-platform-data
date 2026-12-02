# SaaS export: Xuất dữ liệu đám mây an toàn, tối thiểu và có thể kiểm chứng

Một doanh nghiệp sử dụng phần mềm SaaS để quản lý lịch hẹn và hỗ trợ khách hàng. Nhóm vận hành cần xuất báo cáo tỷ lệ hủy lịch hằng tháng, nhóm hỗ trợ đôi khi phải xuất một ticket cụ thể cho đối tác đã ký hợp đồng, còn nhóm tích hợp muốn đồng bộ dữ liệu sang một dịch vụ phân tích khác. Nút **Export** trong giao diện rất tiện: một thao tác có thể tạo CSV chứa hàng trăm nghìn email, số điện thoại, ghi chú hỗ trợ, mã khách hàng, nhãn phân loại và metadata nội bộ. File được tải về laptop, đồng bộ vào thư mục dùng chung, chuyển tiếp qua email hoặc đưa vào hệ thống khác. Sau đó, xóa file khỏi giao diện SaaS **không thu hồi được những bản đã tải**.

**SaaS export** là việc **trích xuất dữ liệu hoặc đối tượng dẫn xuất từ một ứng dụng/dịch vụ SaaS ra ngoài ranh giới quản lý thông thường của nó**, thông qua giao diện, API, bulk job, báo cáo định kỳ, integration connector, webhook, backup/migration hoặc chuyển dữ liệu tới bên nhận. Trong bảo vệ dữ liệu, không chỉ câu hỏi “export có thành công không?” mà còn là **ai được xuất, xuất cái gì, cho mục đích nào, đến đâu, dưới dạng nào, giữ bao lâu, ai quản bản sao và làm sao kiểm chứng việc hạn chế/xóa dữ liệu sau đó**.

Bài thuộc chương **Cloud và SaaS** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module tập trung vào kiểm kê, phân loại, tối thiểu hóa dữ liệu, xác định mục đích và phạm vi chia sẻ, masking, retention, xóa, bảo vệ log, bản sao và dữ liệu thử nghiệm suốt vòng đời. Bởi vậy, SaaS export được xem là một **điểm chuyển giao trách nhiệm dữ liệu** chứ không chỉ là nút tải file. Không có SPECIAL_NOTE bổ sung cho bài.

Sau bài học, người học có thể:

- Phân biệt **one-off/manual export, scheduled report, bulk API, incremental sync, webhook, data subject export, backup và SaaS-to-SaaS transfer**.
- Xây **export purpose and scope contract** gồm nguồn, data classification, field allowlist, tenant/record scope, người nhận, thời hạn và cách xử lý.
- Đặt kiểm soát **RBAC/ABAC, step-up authentication, service identity, OAuth scopes, approval, dual control và separation of duties** đúng mức rủi ro.
- Áp dụng **server-side projection, masking, pseudonymization có kiểm soát, aggregation, row filters, rate/volume limits và data-loss-prevention**.
- Bảo vệ **file export, object staging, signed URL, encryption, delivery và client download** mà không nhầm cấp quyền truy cập với xóa file.
- Thiết kế export **bất đồng bộ, idempotent, consistent snapshot, pagination/cursor, retry, expiration và lifecycle state**.
- Quản lý **recipient/vendor, subprocessors, cloud region, transfer register, retention, revocation, audit và deletion propagation**.
- Đề xuất YAML policy, SQL allowlist, JSON manifest, Java/Spring Boot, pseudocode và Mermaid cho workflow export.
- Xử lý **CSV formula injection, file metadata, PDF redaction, backup/versioning, stale authorization và multi-tenant leaks**.
- Thực hành threat modeling, kiểm thử, runbook sự cố, KPI và checklist nghiệm thu.

> **Giới hạn:** Không có một thời gian lưu hoặc tiêu chuẩn mã hóa/chứng nhận duy nhất áp dụng cho tất cả SaaS exports. Nghĩa vụ pháp lý, hợp đồng, quyền của chủ thể dữ liệu, yêu cầu lưu giữ, vị trí xử lý và bảo vệ khi chuyển dữ liệu phải được xác định theo bối cảnh thực tế. Các ví dụ chính sách, mã và định danh là mô hình đào tạo, chưa phải cấu hình production.

## 1. Vì sao export là điểm rủi ro cao?

Dữ liệu trong SaaS thường nằm dưới tập kiểm soát tập trung: SSO, MFA, audit, permissions, retention, backup và network controls. Khi xuất dữ liệu:

- Một bản sao có thể tồn trên máy người dùng **không cùng quản trị**.
- Export file có thể chứa nhiều trường hơn giao diện đang hiển thị.
- Download link có thể bị chia sẻ hoặc lưu trong lịch sử truy cập.
- Người nhận có thể tạo bản thứ cấp ở email, drive, BI, ETL, AI hoặc đối tác.
- Dữ liệu có thể rời khỏi khu vực lưu trữ và môi trường đã đánh giá.
- Quy tắc sửa/xóa ở nguồn không nhất thiết áp vào bản export.
- File tạm/bulk jobs có thể nằm trong storage lâu hơn dự định.
- CSV/PDF/JSON cũng có thể chứa metadata hoặc nội dung nhạy cảm ngoài bảng chính.
- Log export có thể vô tình lưu **raw filters, filenames, tokens, PII**.

**Nút Export được cấp quyền không đồng nghĩa mọi nội dung nó có thể xuất đều đã được phê duyệt.** Phải kiểm soát cấp người dùng, mục đích, từng trường, từng dòng, nơi nhận và vòng đời.

### 1.1. Câu hỏi cần trả lời trước khi xây chức năng

1. **Use case nào** cần dữ liệu rời SaaS? Có alternative aggregate, API lookup hoặc view-only?
2. **Ai gửi yêu cầu** và họ được phép truy cập những record/fields nào?
3. **Bản xuất có chứa data classes** nào: public, internal, confidential, personal, secret?
4. **Mục đích/recipient** có phù hợp với policy và hợp đồng không?
5. **Dung lượng và phạm vi** có giới hạn không, hay một tài khoản có thể dump mọi tenant?
6. **Export thực thi ở đâu** và có bản sao tạm nào?
7. **Người nhận giữ và sử dụng thế nào**? Có downstream/vendor/subprocessor?
8. **Kiểm tra, từ chối, lưu bằng chứng và xóa** sau khi purpose kết thúc như thế nào?

### 1.2. Phân biệt export với quyền xem

Một nhân viên được xem ticket trên SaaS không có nghĩa họ được quyền tải xuống **tất cả tickets ở dạng CSV**. Quyền đọc một record trong UI khác quyền bulk-read, export sensitive fields, chia sẻ với domain khác hoặc sao chép để training mô hình.

## 2. Các hình thức SaaS export

| Hình thức | Ví dụ | Rủi ro riêng |
|---|---|---|
| **Manual UI export** | Tải CSV từ dashboard | Người dùng chọn phạm vi rộng, gửi file ngoài hệ |
| **Scheduled export** | Báo cáo mỗi đêm | Credentials lâu dài, job còn chạy khi permission đổi |
| **REST/GraphQL API export** | Tải nhiều pages qua token | Over-fetching, scopes, pagination và rate |
| **Bulk asynchronous job** | Xuất dataset lớn thành file | Staging, download URL, timeout, orphan objects |
| **Incremental sync** | Chỉ lấy records đổi từ cursor | Replay, deletes/tombstones, schema drift |
| **Webhook/event stream** | SaaS đẩy events sang consumer | Payload thừa, retries, DLQ và vendor copies |
| **BI/warehouse connector** | Đồng bộ tables sang DWH | Warehouse staging/raw snapshots, field creep |
| **Report PDF/Spreadsheet** | Tệp gửi lãnh đạo | Hidden sheets, formulas, metadata và forward |
| **Attachment/package export** | Tickets + files + images | PII trong PDF/OCR, archive path và file count |
| **Data subject access/portability** | Dữ liệu trong phạm vi yêu cầu hợp lệ | Identity verification, người nhận, phạm vi quyền |
| **Migration/termination export** | Rời SaaS để chuyển nhà cung cấp | Toàn bộ asset/copies, reconciliation và decommission |
| **Backup-like export** | Snapshot do tenant tự tải | Không thay backup policy hoặc restore testing |

### 2.1. Cùng định dạng nhưng khác mục đích

CSV chứa tổng số lịch theo tháng và CSV chứa email từng khách hàng **không thể có cùng policy** chỉ vì đều là .csv. Classification dựa trên nội dung, độ hạt, khả năng liên kết và recipient.

### 2.2. Export không đồng nhất với data portability

Một yêu cầu cung cấp dữ liệu của chủ thể theo quyền hợp lệ khác với nhân viên quản trị xuất dữ liệu để chuyển vendor. Phạm vi, yêu cầu xác thực, căn cứ, exception, format và thời hạn có thể khác nhau tùy luật/hợp đồng. Không dùng một endpoint “export all” cho mọi luồng mà thiếu policy riêng.

### 2.3. Export có thể bắt đầu khi “đã kết nối app”

Một OAuth connector đọc và đồng bộ dữ liệu định kỳ là **dòng export liên tục**, dù user không nhấn Download. Cần inventory cả token, scopes, scheduled jobs, webhook và data sink.

## 3. Mô hình trust boundary cho SaaS export

~~~mermaid
flowchart TD
    A["Requester / SSO / service identity"] --> B["Export API / UI policy gate"]
    C["Purpose, classification, consent/authority registry"] --> B
    D["Tenant/record/field permissions"] --> B
    B --> E{"Approved scope?"}
    E -- "Không/không rõ" --> F["DENY / REVIEW"]
    E -- "Có" --> G["Minimal field/row projection"]
    G --> H["Scoped export job + manifest"]
    H --> I["Encrypted temporary artifact"]
    I --> J["Authorized delivery channel"]
    J --> K["Recipient / device / SaaS integration"]
    I --> L["Artifact expiry/cleanup/verification"]
    K --> M["Recipient retention and onward sharing"]
    N["Audit metadata + DLP + monitoring"] --> B
    N --> H
    N --> J
    O["Source correction/deletion/change"] --> P["Downstream copy review"]
    P --> K
    P --> L
~~~

Có ít nhất bốn ranh giới cần kiểm tra:

1. **Nguồn SaaS → export service**: trường/dòng có thật sự được phép đọc?
2. **Export service → staging artifact**: file tạm có bị tạo ngoài policy?
3. **Artifact → người nhận**: đúng danh tính, đường truyền và địa điểm?
4. **Người nhận → các bản sao kế tiếp**: retention, sharing, deletion, audit và trách nhiệm?

### 3.1. Export request không được trở thành quyền mới

Client có thể gửi **includeAllFields=true**, **tenantId=other** hoặc **destinationUrl=attacker**. Đây là dữ liệu không đáng tin, không thể override server-side policy và verified identity.

### 3.2. Không coi export là một phương thức GET bình thường

Bulk export có thể truy cập nhiều records và nhiều data categories trong một thời điểm. Cần quyết định **export-specific permission**, volume constraints, approval và monitoring, không dựa duy nhất vào quyền GET một tài nguyên.

## 4. Export contract: mục đích và phạm vi được phê duyệt

Một contract nên có:

| Metadata | Ý nghĩa |
|---|---|
| **export_use_case_ref** | Mục đích và action hợp lệ |
| **source_asset_ref/version** | Nguồn và schema version |
| **requester/workload_ref** | Chủ thể gửi yêu cầu được xác thực |
| **tenant/record scope** | Những dòng được phép |
| **field allowlist** | Những trường được phép xuất |
| **classification/data categories** | Mức nhạy cảm và yêu cầu bảo vệ |
| **transformation/masking** | Cách giảm dữ liệu trước xuất |
| **recipient/destination_ref** | Ai/đích nào sẽ nhận |
| **delivery method** | Download, API push, signed URL, encrypted transfer |
| **policy/approval version** | Quyết định và người có thẩm quyền |
| **retention/expiry ref** | Thời hạn của file tạm và bản nhận |
| **downstream sharing rule** | Giới hạn chia sẻ lại/subprocessor |
| **deletion/correction workflow** | Cách xử lý bản sao khi source đổi |
| **evidence/verification method** | Kiểm chứng phạm vi và kết quả |
| **exception/escalation owner** | Ai xử lý khi không thể đáp ứng |

### 4.1. Ví dụ contract cho báo cáo hủy lịch

**Được xem xét xuất:** tháng báo cáo, trạng thái hủy, số lượng theo cơ sở ở mức nhóm đủ lớn và phạm vi quản trị của requester.

**Không mặc định được xuất:** email, số điện thoại, ghi chú hỗ trợ, địa chỉ, URL có token, customer ID hoặc raw ticket content.

### 4.2. Contract phải ràng buộc phiên bản

Nếu một trường **secondary_email** được thêm vào schema nguồn, export contract v2 không nên tự xuất thêm field đó. Nếu dùng **SELECT *** hoặc serializer full DTO, data drift có thể vượt policy mà không ai sửa code export.

### 4.3. Recipient là một phần của scope

Một cùng dataset có thể được phép cho hệ BI nội bộ nhưng không được chia sẻ với nhà cung cấp marketing. Không đánh giá “export được cho phép” tách khỏi **đích đến và mục đích bên nhận**.

## 5. Phân loại dữ liệu trong file SaaS export

| Dữ liệu | Mức rủi ro | Kiểm soát điển hình |
|---|---|---|
| Public aggregate không nhạy cảm | Thấp theo đánh giá | Không tự cần export approval mạnh |
| Internal operational metrics | Theo tổ chức | Restrict to approved teams/recipients |
| Customer contact email/phone | Personal/linkable | Field minimization, export-specific permission |
| Payment/financial records | Nhạy cảm theo nội dung/điều kiện | Purpose, approval, encryption, retention |
| Authentication tokens/secrets | Rất nhạy cảm | Không export vào report; rotate nếu lộ |
| Free-text support tickets | Có PII ẩn/secret | Content review, redaction, controlled recipients |
| Attachments/PDF/images | Có thể rất nhạy cảm | Scan/classify, previews, metadata checks |
| Pseudonymous/stable IDs | Linkable | Không gọi anonymous nếu có thể tái liên kết |
| Geo/time metadata chi tiết | Quasi-identifiers | Generalization, necessity review |
| AI embeddings/derived labels | Tùy khả năng suy luận/liên kết | Derived classification, scope và deletion |
| Audit logs | Có access/user/activity refs | Metadata minimization, quyền đặc biệt |
| Backup-like full dump | Chứa nhiều data classes | Strong authorization, managed transfer and lifecycle |

### 5.1. Một file hỗn hợp áp tiêu chí nghiêm theo phần nhạy cảm

Nếu một ZIP chứa báo cáo public và một CSV SECRET, không thể xử lý ZIP như PUBLIC. Cần phân loại nội dung file lồng nhau, manifest, file-type checks và khả năng phần tử bên trong khó quét.

### 5.2. Export file name và metadata cũng có thể chứa PII

Các tên như **customer_email_john_....csv**, PDF properties, spreadsheet hidden sheets, CSV comments, embedded image EXIF hoặc ZIP entry names có thể tiết lộ dữ liệu. Nên dùng tên file do server sinh, metadata tối thiểu và scrub/validation theo format.

### 5.3. Masking trong UI không đủ

Giao diện có thể hiển thị **a***@domain.example** nhưng endpoint export dùng raw database field. Phải áp dụng transformation/masking ở **data access/export projection boundary**, có test độc lập với UI.

## 6. Quyền xuất dữ liệu: RBAC, ABAC và separation of duties

Một chính sách tốt tách:

- **record:view**: xem một dữ liệu trong UI.
- **report:export_aggregate**: xuất report tổng hợp.
- **customer:export_contact_scoped**: xuất contact theo verified purpose.
- **bulk:export_sensitive**: export dữ liệu có mức rủi ro cao.
- **export:approve**: duyệt đề nghị theo scope.
- **export:execute**: chạy job được duyệt.
- **export:download**: đọc kết quả đúng requester/recipient.
- **export:revoke**: vô hiệu delivery access khi được phép.
- **export:audit_view**: xem metadata/audit theo quyền.
- **export:cleanup**: dọn temp artifacts đúng manifest.

### 6.1. RBAC là điều kiện cần, chưa đủ

Một role “Support Admin” có thể chỉ được xem ticket trong đơn vị A. Phải kiểm tra cả **tenant, region, record ownership, case assignment, data class, requested fields, recipient, purpose, policy version và approval**. Đây là ABAC/record-level scope (hoặc cơ chế tương đương).

### 6.2. Step-up và approval theo rủi ro

Một export aggregate nhỏ có thể không cần cùng quy trình với full tenant dump. Với export nhạy cảm, có thể yêu cầu step-up MFA, just-in-time elevation, người duyệt độc lập, lý do nghiệp vụ, expiry, watermark và recipient confirmation tùy risk.

**Hai người duyệt** không thay kiểm tra các field và nơi nhận; approval vẫn phải ràng buộc manifest cụ thể.

### 6.3. Không gộp approver và executor vô điều kiện

Người có thể phê duyệt scope không nhất thiết phải có quyền đọc raw data hoặc tạo signed download URL tùy ý. Trusted executor chỉ thực hiện request đã duyệt; auditor kiểm tra bằng chứng chứ không tự sửa status.

### 6.4. Revocation và trạng thái job

Nếu user bị vô hiệu tài khoản hoặc thu hồi quyền sau khi enqueue, worker phải **recheck current authorization/approval** trước khi tạo file và trước delivery. Một export đã tải về không thể bị thu hồi chỉ bằng cách hủy tài khoản; cần recipient-copy handling riêng.

## 7. OAuth, API token và SaaS connectors

Các integrations có thể dùng API keys, OAuth tokens hoặc workload identities để đọc SaaS data. Rủi ro thường gặp:

- Cấp **read-all** khi chỉ cần report aggregate.
- Token long-lived hoặc refresh token không được kiểm soát.
- Consumer có quyền nhiều tenants không có filtering.
- Token bị nhúng trong client-side URL, log hay export filename.
- Ứng dụng bị revoke trong UI nhưng job vẫn dùng cached credential.
- Connector sync raw fields mới được thêm bởi SaaS vendor.
- Một integration được tái sử dụng cho mục đích chưa duyệt.

### 7.1. Scope OAuth không luôn tương đương field-level access

Một scope kiểu **read:customers** có thể quá rộng nếu app chỉ cần count theo trạng thái. Cần áp dụng **contractual filtering, data projection, service-side policy và không lưu raw response** ngoài purpose. Không dựa duy nhất vào tên OAuth scope để bảo đảm minimization.

### 7.2. Token handling

- Lưu secrets ở secret manager/identity system thích hợp.
- Không đưa token vào CSV, webhook payload, logs hoặc query params.
- Rotation/revocation theo policy.
- Giới hạn network egress và recipient endpoints.
- Dùng workload identity khi môi trường hỗ trợ phù hợp.
- Audit token grant/scope changes mà không lưu secret plaintext.
- Khi incident, phân biệt **credential misuse** với export request hợp lệ.

### 7.3. Connector change triggers

Khi SaaS nhà cung cấp cập nhật schema, permission model, API pagination, OAuth scopes hoặc giới hạn dữ liệu, phải review lại **export payload và data sharing impact**.

## 8. Multi-tenant: export phải đóng theo record/tenant scope

Một request export có thể chứa filters từ client, nhưng **verified tenant scope** phải đến từ authenticated principal và server-side authorization. Với người dùng quản nhiều tenants, cần danh sách tenant được duyệt và boundaries theo hợp đồng.

### 8.1. Các lỗi phổ biến

- Controller kiểm tra login nhưng SQL query thiếu **tenant_id**.
- Role admin của tenant A được áp cho tenant B.
- Download URL chỉ dùng export job ID tuần tự, không kiểm tra owner.
- Cache của export được dùng lại giữa các tenants.
- Filter dựa vào **tenantId** client tự khai.
- Kết quả join bảng customers và tickets thiếu điều kiện cùng tenant.
- Bulk pagination đưa records mới ngoài approved cohort vào snapshot.
- Filename hoặc manifest lộ ID/metadata tenant khác.

### 8.2. Chống IDOR trong download endpoint

Một người dùng thay **jobId** trên URL không được xem/download export của người khác. Endpoint cần kiểm tra **job owner/approved recipient, tenant scope, expiry, status, current authorization** và artifact reference, không chỉ kiểm tra biết một opaque ID.

### 8.3. Dòng nào cũng có quyền, không chỉ query đầu

Export jobs chạy lâu có thể duyệt hàng triệu records. Nên có policy enforcement ở query/data access layer, snapshot/cursor có scope rõ, và re-evaluation khi permission/approval mất hiệu lực. Một job có quyền ở thời điểm enqueue không tự có quyền đến khi deliver nếu policy đã thay.

## 9. Data minimization: giảm trước khi tạo export file

Mục tiêu thường theo thứ tự:

1. **Không export** nếu view/API aggregate đáp ứng mục đích.
2. Chỉ export **các field cần** từ nguồn bằng allowlist.
3. Chỉ export **những records/tenants** được phép.
4. Giảm độ chi tiết với bucket/aggregation/true redaction khi phù hợp.
5. Chỉ tạo file tạm trong managed zone, với retention/TTL.
6. Bảo vệ file và delivery theo classification.
7. Dọn temporary copies và quản lý recipients/outbound copies.

### 9.1. Sai lầm “xuất đầy đủ rồi xóa cột”

Nếu hệ thống SELECT * vào object storage rồi xóa email trước khi gửi, raw file đã nằm trong staging và có thể đã được backup, log hoặc scanner copy. **Projection phải diễn ra càng gần source và trước materialization càng tốt**.

### 9.2. Masking, tokenization và pseudonymization

- Masking hiển thị có thể giảm mức lộ ở report nhưng **không đồng nghĩa anonymous**.
- Tokenization có mapping có thể tái liên kết, cần key/vault access.
- Hash email không salt/key có thể bị dictionary attack.
- Một file vẫn có thể lộ identity qua tổ hợp fields/time/location dù bỏ tên.
- Aggregation và small groups cần đánh giá inference/differencing.

### 9.3. Data quality và completeness

Không giảm dữ liệu tới mức report mất ý nghĩa, sai nghĩa vụ hoặc migration không còn khả năng phục hồi cần thiết. Tối thiểu hóa phải dựa trên **approved purpose và downstream use**, không cắt cột tùy ý rồi coi mọi sai lệch là chấp nhận được.

## 10. Format và content safety: CSV, Excel, JSON, PDF, archive

| Format | Dễ dùng cho | Rủi ro cần xét |
|---|---|---|
| CSV/TSV | Report/bulk import | Formula injection, encoding, separators, raw fields |
| XLSX | Report cho người dùng | Hidden sheets, formulas/macros/metadata, cell types |
| JSON/NDJSON | API/data pipelines | Nested over-sharing, schema drift, big payload |
| Parquet/columnar | BI/analytics | Full raw columns trong staging, metadata |
| PDF | Báo cáo chia sẻ | Text layer, annotations, embedded files, redaction |
| ZIP/TAR | Bundle nhiều file | Hidden sensitive entries, path, archive bombs |
| Object snapshot/dump | Backup/migration | Toàn bộ sensitive scope, credentials, object versions |
| Images | Attachments/report | EXIF, OCR content, thumbnails, previews |

### 10.1. CSV/Spreadsheet formula injection

Nếu một giá trị do user kiểm soát bắt đầu bằng ký tự mà ứng dụng bảng tính diễn giải như công thức, file export khi được mở có thể thực thi hành vi công thức của ứng dụng. **Escape/encode theo cơ chế an toàn của định dạng và spreadsheet consumer**; không chỉ filter chữ “=” rồi giả định an toàn. Kiểm thử các tiền tố/cách biểu diễn khác nhau, encoding và import options. Không nên cung cấp công thức khai thác trực tiếp trong tài liệu hoặc test reports.

### 10.2. JSON nested fields

Một endpoint JSON có thể trả đúng 8 trường ngoài cùng nhưng nhúng **customer.contactDetails** với email/phone đầy đủ. Schema allowlist phải áp **đệ quy với nested paths**, không chỉ column names ở top level.

### 10.3. PDF redaction không phải vẽ hình đen

Che email bằng rectangle có thể để raw text layer, metadata hoặc embedded content tồn tại. Nếu cần redaction, phải dùng **true redaction + verification** với cả text extraction và embedded objects theo công cụ phù hợp.

### 10.4. Archive safety

Không chỉ kiểm tra extension .zip. Bundle có thể chứa nhiều file nhạy cảm; khi người nhận giải nén có thể gặp path traversal hoặc file count/size không kiểm soát. Tạo manifest, enforce file allowlist, size limits và kiểm tra nội dung sau đóng gói theo policy.

## 11. SaaS export là một chuỗi các bản sao

Một export dù chỉ diễn ra một lần có thể tạo:

~~~mermaid
flowchart TD
    A["SaaS source records"] --> B["Export query/temp worker"]
    B --> C["File generation / multipart upload"]
    C --> D["Temporary object storage"]
    D --> E["Signed download URL"]
    E --> F["Browser / laptop download"]
    F --> G["Email / shared drive"]
    F --> H["BI / ETL / AI input"]
    D --> I["Object versions / snapshots / backups"]
    G --> J["Forwarded recipients"]
    H --> K["Derived datasets / logs / caches"]
    J --> L["Vendor / subprocessor copies"]
    M["Source correction or deletion"] --> N["Copy lineage / recipient review"]
    N --> D
    N --> F
    N --> H
    N --> L
~~~

### 11.1. Phân biệt export job và artifact

- **Export job**: yêu cầu, approval, data scope, query/snapshot, trạng thái.
- **Artifact**: một hoặc nhiều file được tạo, format, classification, location, encryption, TTL.
- **Delivery**: ai đã được cấp truy cập và ai thực sự tải/nhận.
- **Recipient copy**: dữ liệu sau ranh giới điều khiển, có trách nhiệm giữ/xóa riêng.

Một job thành công không có nghĩa file đã đến đúng người; một link đã hết hạn không có nghĩa recipient đã xóa.

### 11.2. Không tạo bản sao vĩnh viễn để làm bằng chứng

Audit nên chứa **safe job refs, policy, field set version, row-count summary, recipient ref, outcome và timestamps**, không đính kèm full CSV và các email như “bằng chứng export”.

### 11.3. Source deletion cần đánh giá downstream

Khi một record được sửa/xóa hoặc mục đích hết, hệ thống phải biết đã có export nào chứa record/copy classes đó. Với file đã tải về, có giới hạn kiểm soát; cần data sharing contract, recipient notification/return/deletion process và audit theo quyền thực tế.

## 12. Async/bulk export: vòng đời có kiểm soát

Đối với dataset lớn, một request đồng bộ có thể timeout, gây nghẽn hệ thống hoặc để lại file chưa hoàn tất. **Asynchronous export job** tách tiếp nhận, phê duyệt, tạo file, kiểm tra, cấp quyền tải và cleanup.

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATING
    VALIDATING --> DENIED: Scope/purpose invalid
    VALIDATING --> APPROVAL_PENDING: Elevated risk
    VALIDATING --> APPROVED: Policy satisfied
    APPROVAL_PENDING --> APPROVED: Valid approval
    APPROVAL_PENDING --> DENIED: Rejected
    APPROVED --> QUEUED
    QUEUED --> RECHECKING
    RECHECKING --> FAILED: Authority changed
    RECHECKING --> GENERATING
    GENERATING --> VERIFYING
    GENERATING --> FAILED: Error/cancel
    VERIFYING --> READY
    VERIFYING --> FAILED: Validation failed
    READY --> DELIVERING
    DELIVERING --> DELIVERED
    DELIVERING --> EXPIRED
    DELIVERED --> CLEANUP_PENDING
    EXPIRED --> CLEANUP_PENDING
    FAILED --> CLEANUP_PENDING
    CLEANUP_PENDING --> CLEANUP_VERIFIED
    CLEANUP_PENDING --> CLEANUP_PARTIAL
    CLEANUP_VERIFIED --> [*]
    DENIED --> [*]
~~~

### 12.1. REQUESTED không đồng nghĩa DELIVERED

HTTP 202 hoặc job accepted chỉ cho biết yêu cầu được tiếp nhận theo API semantics. Nó **chưa chứng minh file đã tạo, kiểm tra hoặc tới đúng recipient**. Tách trạng thái execution, delivery, cleanup và downstream copies.

### 12.2. Recheck quyền ở nhiều thời điểm

- Khi submit: identity, tenant, purpose, field/record scope.
- Khi approve: data class, recipient, requested volume và policy.
- Trước query: current approval, source schema, authorization.
- Trước delivery: current recipient permission, destination/region.
- Khi retry: không dùng approval cũ cho cohort/schema/purpose đã thay.
- Trước cleanup: active jobs/holds và ownership.

### 12.3. Job quotas

Giới hạn số jobs, records, bytes, concurrent downloads và frequency theo risk/tenant. Một service account không được bypass controls bằng cách chia nhỏ 1000 jobs nếu tổng volume vượt policy. Resource controls vừa chống lạm dụng vừa giảm staging artifacts tồn lâu.

### 12.4. Failure handling

Job có thể hỏng vì rate limit, permissions đổi, source version mất, export worker crash, object upload incomplete hoặc delivery timeout. Không ghi SUCCESS chỉ vì queue ACK; phải có bounded retries, idempotency và trạng thái PARTIAL/FAILED có owner.

## 13. Consistent snapshot, pagination và cursor

SaaS APIs thường trả dữ liệu từng trang. Trong lúc export, source có thể thay đổi:

- Records được thêm/xóa/sửa.
- Offset pagination bị lệch do insert/delete.
- Sorting không ổn định.
- Tenant/record permissions đổi.
- Schema có trường mới.
- API trả snapshot eventual consistent.
- Cursor token hết hạn hoặc bị replay.
- Consumer retry làm trùng records.

### 13.1. Offset không tự bảo đảm completeness

OFFSET 0/LIMIT 1000 rồi OFFSET 1000/LIMIT 1000 có thể trả lặp hoặc bỏ record nếu dữ liệu đang thay đổi. Với dữ liệu phải consistent, dùng snapshot/point-in-time semantics do SaaS hỗ trợ hoặc chiến lược reconcile theo khả năng nguồn; không suy ra snapshot từ một vòng pagination.

### 13.2. Keyset và stable ordering

Có thể dùng cursor theo (event_time, unique_ref), source watermark và approved cohort. Tuy nhiên, keyset cũng không loại bỏ hết mutation races; need current permission check và source semantics.

### 13.3. Manifest về tính nhất quán

Ghi source schema/version, selected cohort, snapshot watermark, cursor semantics, field allowlist, expected/verified rows, duplicate/missing controls, per-page status và limitations. Không đưa raw record IDs vào audit rộng; giữ secure reference phục vụ đối soát.

### 13.4. Cursor phải được bảo vệ

Cursor token có thể chứa identifiers, tenant hoặc query state. Ràng buộc với authenticated actor, approved scope, expiry và signature nếu thích hợp; tránh log nguyên token hoặc cho client sửa để phân trang tenant khác.

### 13.5. Reconciliation khác đếm số trang

Một export có 10 pages × 100 rows chưa chắc có 1000 distinct authorized records. Cần đối soát theo source snapshot/cursor guarantee và dedup khi thích hợp, không tạo bản full source chỉ để kiểm tra count nếu phương án ít dữ liệu hơn đủ.

## 14. Incremental sync, webhook và CDC export

SaaS-to-SaaS integration có thể **đẩy dữ liệu liên tục** qua webhook, change feed hoặc periodic API cursor.

### 14.1. Những gì phải định nghĩa

| Yếu tố | Câu hỏi |
|---|---|
| High-watermark | Dựa trên modified time, event ID, sequence? |
| Event semantics | Thứ tự/duplicate/at-least-once thế nào? |
| Source availability | Event đến muộn/backfill có xử lý đúng không? |
| Deletes | Có tombstone/correction event không? |
| Schema | New fields có tự chảy ra recipient? |
| Permissions | Policy đổi giữa các đợt sync có dừng không? |
| DLQ/retry | Raw payload giữ ở đâu, bao lâu? |
| Recipient | SaaS B có thêm processor/region không? |
| Replay | Có thể hồi sinh deleted data không? |
| Evidence | Record/count reconciliation và gaps? |

### 14.2. Token revoke không xóa bản đã đồng bộ

Nếu user gỡ connector, nguồn cần ngừng access theo policy, nhưng **những bản bên nhận đã có** vẫn tồn theo purpose, agreement và deletion/return workflow. OAuth revoke khác vendor copy deletion.

### 14.3. Tombstone phải tối thiểu

Thông báo xóa có thể cần scoped reference và source version. Không gửi lại toàn bộ record chứa PII trong deletion event. Key có thể liên kết về cá nhân nên vẫn cần quyền/retention.

### 14.4. Replay/restore guard

Consumer đọc lại feed cũ hoặc khôi phục snapshot không được làm xuất hiện dữ liệu đã xóa theo chính sách hiện hành. Cần version guards, deletion ledger, current purpose/authority và test recontamination.

## 15. Delivery: link, API push và managed transfer

| Cơ chế | Lợi ích | Điểm kiểm soát |
|---|---|---|
| Authenticated download | Recheck user permission | IDOR, expiry, content headers |
| Signed URL thời hạn ngắn | Delivery tiện từ object store | Link forwarding, logs, object vẫn tồn |
| API push | Tự động giữa systems | Destination validation, auth, retry |
| Managed transfer | Theo quy trình tổ chức | Keys, recipient directory, logs |
| Encrypted archive | Bảo vệ content theo key policy | Key sharing, plaintext staging |
| SaaS connector | Integration định kỳ | Token scopes, changing schema, vendor copies |
| Email attachment | Tiện với recipients | Forwarding, mail backups, staging |
| Browser download | User tự lưu | Local/cloud-sync copies |

### 15.1. Signed URL không phải lệnh xóa

Hết hạn hoặc thu hồi signed URL chỉ hạn quyền dùng liên kết. **File đã tải có thể tồn ở máy, email hoặc cloud drive**. Không gọi ACCESS_REVOKED là COPY_DELETED.

### 15.2. Không để bearer-like download URLs trong logs

URL ký có thể chứa credentials trong query params. Không in nguyên URL vào access logs, ticket, telemetry hay analytics events. Với dữ liệu nhạy cảm, xem xét authenticated gateway, short-lived links và no-store phù hợp với hệ thống, nhưng browser caching/download vẫn có giới hạn.

### 15.3. API push và SSRF/egress

Nếu requester có thể gửi tùy ý destination URL, worker có thể bị lạm dụng để chuyển data sang attacker hoặc truy cập mạng nội bộ. Dùng **destination registry/allowlist và kiểm tra hostname/IP/redirect/egress**, recipient identity, TLS, key/certificate management và outbound approvals theo risk.

### 15.4. Content headers

Cần dùng safe server-generated filenames, content type đúng, no-sniff và cache-control phù hợp. Web headers không thu hồi được file user đã lưu.

## 16. Encryption, key handling và integrity

### 16.1. Encryption in transit và at rest

Bảo vệ các kênh truyền và temporary export artifacts theo classification, vendor agreement và platform threat model. Một encrypted object vẫn phải có owner, access, retention và deletion method.

### 16.2. File-level encryption và key exchange

Nếu dùng envelope encryption/PGP hoặc cơ chế được đánh giá:

- Xác minh đúng recipient key.
- Tách key delivery khỏi file khi phù hợp.
- Quản lý private key, rotation, revocation và backups.
- Tránh gửi password ZIP và encrypted file cùng kênh rồi cho đó là bảo đảm mạnh.
- Xử lý plaintext intermediates trước encryption.
- Không hủy key dùng chung nếu còn data phải giữ hợp lệ.

### 16.3. Integrity evidence khác approval

Checksum có thể phát hiện corruption; chữ ký giúp kiểm tra provenance/integrity nếu tin được signer. **Không cái nào chứng minh recipient được phép nhận hoặc dữ liệu bên trong đã được tối thiểu hóa**.

### 16.4. Key rotation không phải xóa dữ liệu

Cryptographic erasure cần đánh giá key hierarchy/copies, plaintext outputs và hold. Key disable có thể reversible, key rotation thường giữ old key để decrypt. Không tuyên bố đã xóa mọi export từ một KMS API response.

## 17. Cloud region, residency và cross-border transfers

Một SaaS giữ source tại region X nhưng export có thể đi qua region Y:

- Worker staging ở region khác.
- CDN/object replication và backup.
- Email vendor hoặc support center.
- Managed BI/analytics platform.
- Customer laptop/cloud-sync account.
- Third-party connector hoặc AI provider.
- Recipient subcontractors/subprocessors.

### 17.1. Source residency không đủ cho export

Cần kiểm tra **actual egress flow, artifact locations, vendor agreements và recipient region**. Không suy đoán rằng mọi file download tự tuân thủ cùng residency với primary SaaS store.

### 17.2. Không hardcode nhận định pháp lý

Quy tắc về chuyển dữ liệu quốc tế, hợp đồng và bảo vệ dữ liệu phụ thuộc loại dữ liệu, vai trò các bên, quốc gia và thời điểm áp dụng. Thiết kế kỹ thuật nên có **legal/contract review reference** và policy theo destination, thay vì tuyên bố mọi export xuyên region đều bị cấm hoặc luôn hợp lệ.

### 17.3. Region change phải kích hoạt review

Nếu SaaS integration chuyển data center, thêm subprocessor hoặc bật AI processing ở nơi khác, approval ban đầu cần được re-evaluate theo scope và policy. Unknown destination không được mặc định SAFE.

## 18. Vendor và SaaS-to-SaaS data sharing

Khi dữ liệu rời SaaS A tới SaaS B, cần có **recipient/processor mapping và data sharing agreement hoặc cơ chế governance tương ứng**.

| Thành phần | Câu hỏi cần làm rõ |
|---|---|
| Vai trò | Ai quyết định mục đích, ai xử lý theo thỏa thuận? |
| Purpose | SaaS B được dùng dữ liệu cho việc gì, không được làm gì? |
| Data schedule | Field/record categories, volume, frequency |
| Transfer method | API, webhook, object file, managed connector |
| Identity | Token scopes, workload identity, credential owner |
| Residency | Regions, support access, subprocessors |
| Retention | Source, temporary artifacts, destination copies |
| Training/analytics | Bên nhận có thể dùng cho model/training khác không? |
| Deletion/return | Khi contract kết thúc hoặc source correction |
| Audit | Per-transfer manifest, outcome, attestations |
| Incident | Contact, escalation, containment và quyền phối hợp |
| Backup/restore | Subprocessor backups và recovery behavior |

### 18.1. “Đã cài connector” không phải phê duyệt mọi data class

Một nhân viên có quyền cài app thường không có thẩm quyền xuất toàn bộ khách hàng/đối tượng vào app khác. Connector có thể đòi broad OAuth scope; governance phải xác định **scope thực tế**, các field cần thiết và destination controls.

### 18.2. Thay đổi subprocessor và purpose

Một recipient có thể thay region, thuê thêm nhà cung cấp hoặc bật sử dụng dữ liệu để cải thiện AI. Các thay đổi này không tự nằm trong approval ban đầu; cần policy/contract review theo mức rủi ro.

### 18.3. Phân biệt acknowledgment và verified deletion

Bên nhận có thể nói “đã nhận yêu cầu xóa”. Đó là trạng thái **ACKNOWLEDGED**, chưa chứng minh họ đã xử lý cả các bản sao. Ghi mức assurance, phạm vi, thời điểm và limitations của vendor response.

## 19. Retention và data copies sau export

### 19.1. Ba vòng đời khác nhau

1. **Source SaaS record**: purpose và retention của dữ liệu gốc.
2. **Export artifact**: file tạm để generate, scan, deliver và dọn.
3. **Recipient copy**: data sau transfer, theo contract, purpose, location và policy của bên nhận.

Một export file hết TTL không tự động xóa dữ liệu gốc hoặc bản ở recipient.

### 19.2. Temporary copy inventory

Export có thể tạo:

- File trên worker /tmp hoặc container mount.
- Multipart staging/aborted uploads.
- Object current version/previous versions.
- File conversion/virus scanning cache.
- Email attachment spool.
- Queue, retry và DLQ.
- CDN/browser caching.
- SaaS diagnostic logs.
- Snapshots/backups.
- Downstream BI, RAG, ETL và local downloads.

### 19.3. Retention-only và legal hold

Nếu source hoặc một phần export liên quan case cần bảo toàn, phải theo hold/retention authority. **Đừng để cron xóa dữ liệu cần giữ**, nhưng cũng đừng dùng hold làm quyền tiếp tục marketing/AI. Nếu cần bảo toàn artifact, chuyển sang evidence store có owner và ACL thay vì /tmp vô hạn.

### 19.4. Restore reappearance

Restore từ snapshot cũ có thể làm xuất hiện export file/link/job từng bị revoke hoặc hết purpose. Trước khi mở service/delivery, phải áp lại **current authorization, source deletion/correction, hold và artifact retention decisions**.

### 19.5. Không thể thu hồi mọi bản đã download

SaaS có thể xóa object, revoke URL và disable recipient account. Điều này **không xóa file người dùng đã tải về**; cần managed endpoints, recipient agreements, request-to-delete/return và báo đúng giới hạn.

## 20. DLP và egress policy trước delivery

Các lớp kiểm soát phối hợp:

- Data classification và policy metadata.
- Field/record allowlist ngay tại source.
- Output DLP scanning phù hợp format.
- Recipient/domain allowlist và destination trust.
- Volume limits, rate limits, unusual export alerts.
- Time/region/user/device context theo mức rủi ro.
- Approval/step-up authentication khi cần.
- Quarantine/block cho file không kiểm tra được theo policy.
- Audit không lưu matched raw PII.
- Exception với owner, expiry và review.

### 20.1. Detect sau khi gửi không phải prevent

Một alert phát hiện file có 50.000 email sau khi vendor đã nhận không ngăn transfer. Với dữ liệu nhạy cảm, cần **pre-delivery validation và block/quarantine trước khi cấp link hoặc push file** khi policy yêu cầu.

### 20.2. Regex không đủ

OCR trong PDF, hidden spreadsheet fields, nested JSON, encoded content, ZIP encrypted và quasi-identifiers có thể không được detector đơn giản nhìn thấy. Unknown/uninspectable không mặc định SAFE; cần reject, restrict hoặc approved manual review.

### 20.3. DLP có thể tạo thêm data copies

Nếu scanner giữ samples hoặc gửi file ra cloud vendor, đó là **một recipient/data transfer mới**. Cần ghi trong registry/contract, kiểm soát retention và quyền.

### 20.4. Destination hợp lệ không chứng minh mục đích hợp lệ

Một email domain công ty hoặc approved BI bucket có thể vẫn là nơi nhận sai người hoặc wrong use case. DLP phải đi cùng **recipient+purpose+record authorization**, không chỉ whitelist domain.

## 21. Audit export: đủ truy vết nhưng không tạo bản sao PII

Audit tốt mô tả **ai, mục đích, scope, policy, file/recipient, outcome, thời điểm**, không ghi nội dung file.

~~~json
{
  "eventType": "saas_export_delivery",
  "eventTime": "2026-11-30T08:10:00Z",
  "exportJobRef": "job-demo-042",
  "sourceAssetRef": "booking/appointments",
  "verifiedScopeRef": "tenant-demo-month-approved",
  "purposeRef": "BOOKING_MONTHLY_AGGREGATE",
  "policyVersion": 3,
  "fieldSetVersion": 2,
  "classificationRef": "INTERNAL_AGGREGATE",
  "recipientRef": "approved-internal-bi",
  "destinationRef": "managed-bi-tenant-demo",
  "artifactRef": "export-artifact-demo-042",
  "executionStatus": "SUCCEEDED",
  "deliveryStatus": "ACCESS_GRANTED",
  "cleanupStatus": "PENDING",
  "rowCountSummary": 24,
  "resultCode": "DELIVERY_LINK_ISSUED"
}
~~~

### 21.1. Không ghi vào common audit

- Raw CSV/PDF/attachment hoặc full response body.
- Email/phone/ID cá nhân hoặc tokens.
- Signed download URL, API key, private key, DEK.
- SQL bound parameters chứa personal data.
- File path có tên khách hàng.
- List record IDs thô hoặc DLP matched content.
- Raw request filters có chứa secret/identifier.
- Exception stack traces echo personal payload.

### 21.2. Status cần nhiều chiều

**EXPORT_GENERATED**, **ACCESS_GRANTED**, **DOWNLOADED**, **RECIPIENT_ACKNOWLEDGED** và **CLEANUP_VERIFIED** khác nhau. Không dùng Boolean “exportDone” như bằng chứng mọi bản đã xóa.

### 21.3. Evidence retention cũng cần purpose

Metadata audit có thể phải tồn sau khi file tạm được xóa, nhưng phải có approved retention, viewer roles, access logs và cleanup riêng. Không giữ full export như audit record vĩnh viễn.

## 22. Trạng thái, assurance và phần chưa kiểm chứng

| Status | Khẳng định có căn cứ |
|---|---|
| REQUESTED | Request đã tới |
| DENIED | Quyền/purpose/scope không hợp lệ |
| APPROVAL_PENDING | Đang chờ phê duyệt |
| APPROVED_FOR_SCOPE | Chỉ trong manifest cụ thể |
| GENERATING | Đang tạo file |
| CONTENT_VALIDATED | Schema/fields/row scope đã kiểm tra |
| READY_FOR_DELIVERY | File sẵn sàng, chưa chứng minh tới recipient |
| ACCESS_GRANTED | Có link/quyền download |
| DELIVERED/RECEIVED | Có chứng cứ theo delivery method |
| DELIVERY_FAILED | Transfer không hoàn tất |
| EXPIRED/REVOKED | Access qua kênh đó đã hết |
| CLEANUP_PENDING | Bản tạm cần xử lý |
| CLEANUP_VERIFIED_FOR_SCOPE | Đủ evidence tại managed zone |
| CLEANUP_PARTIAL | Có versions/copies chưa xử lý |
| RECIPIENT_ACKNOWLEDGED | Bên nhận nhận yêu cầu |
| RECIPIENT_ATTESTED | Bên nhận tuyên bố đã xử lý trong scope |
| UNKNOWN | Chưa có evidence |
| RETAINED_ON_HOLD | Dữ liệu bị hạn chế theo nghĩa vụ giữ |

### 22.1. Không gộp tất cả thành SUCCESS

Một export có thể **APPROVED**, **DELIVERED**, **CLEANUP_PARTIAL** và **RECIPIENT_UNKNOWN** cùng lúc. Đánh giá closure phải theo đầy đủ các chiều và limitations; không đổi PARTIAL sang VERIFIED để dashboard xanh.

### 22.2. Integrity không chứng minh nội dung đúng

Checksum/chữ ký giúp chống thay đổi artifact, nhưng không chứng minh recipient có quyền, các fields đã được giảm, hay file ở vendor đã được xóa. **Verification phải gắn với claim cụ thể**.

## 23. YAML: Policy as code cho SaaS export

YAML dưới đây là **schema minh họa phục vụ học tập**, không phải cấu hình có sẵn trong một SaaS, Spring Security hoặc cloud provider.

~~~yaml
policy_id: BOOKING_SAAS_EXPORT_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Cloud và SaaS
topic: SaaS export
policy_version: 1
state: APPROVED_EXAMPLE

governance:
  accountable_data_owner_ref: team/booking-data
  lifecycle_owner_ref: team/data-governance
  security_reviewer_ref: team/security
  privacy_retention_authority_ref: team/privacy-records
  export_approver_ref: role/export-approval
  technical_executor_ref: workload/saas-export-worker
  vendor_owner_ref: team/vendor-management
  missing_owner: BLOCK_AND_ESCALATE

purpose:
  approved_use_case_ref: BOOKING_MONTHLY_AGGREGATE
  permitted_actions:
    - EXPORT_APPROVED_MONTHLY_REPORT
  prohibited_reuse:
    - UNAPPROVED_CUSTOMER_PROFILING
    - UNAPPROVED_MODEL_TRAINING
    - BULK_MARKETING_CONTACT_EXPORT
  new_purpose: REVIEW

source:
  asset_registry_ref: BOOKING_SOURCE_ASSETS_V3
  classification_registry_ref: BOOKING_LABELS_V3
  require_verified_tenant_scope: true
  require_record_level_authorization: true
  unknown_classification: RESTRICT_AND_REVIEW
  source_schema_change: REAPPROVAL_REQUIRED

projection:
  allowed_fields:
    - report_month
    - appointment_status
    - appointment_count
  denied_fields:
    - customer_email
    - phone_number
    - free_text_notes
    - access_token
    - exact_gps
    - raw_customer_id
  no_select_star_or_full_business_dto: true
  nested_paths_also_checked: true
  small_group_disclosure_review: true

request:
  actor_permission_ref: booking:report:export_aggregate
  require_current_identity_and_role: true
  require_purpose_approval: true
  elevated_risk_requires_step_up: true
  elevated_risk_requires_independent_approval: true
  requester_cannot_override_tenant_or_field_policy: true
  volume_quota_policy_ref: APPROVED_EXPORT_LIMITS_V2

recipient:
  registry_ref: APPROVED_SAAS_RECIPIENTS_V2
  require_destination_and_region_review: true
  no_arbitrary_callback_url: true
  new_subprocessor: REVIEW
  new_model_training_use: DENY_UNLESS_APPROVED

artifact:
  managed_zone_ref: APPROVED_EXPORT_STAGING_V2
  encryption_ref: EXPORT_ENCRYPTION_POLICY_V2
  filename_format: OPAQUE_REF_ONLY
  file_lifecycle_ref: EXPORT_ARTIFACT_RETENTION_V2
  object_versioning_review_required: true
  backup_and_restore_review_required: true
  no_public_access: true
  no_raw_pii_in_object_key: true

delivery:
  require_recheck_before_delivery: true
  content_schema_validation: true
  content_dlp_policy_ref: EXPORT_CONTENT_DLP_V2
  permitted_methods:
    - AUTHENTICATED_DOWNLOAD
    - APPROVED_MANAGED_TRANSFER
  signed_link_expiry_policy_ref: EXPORT_LINK_LIFECYCLE_V2
  link_expiry_is_not_deletion: true
  unapproved_destination: DENY
  destination_timeout: UNKNOWN_PENDING_RECONCILIATION

jobs:
  manifest_required: true
  source_version_required: true
  idempotent_retry_required: true
  snapshot_semantics_required: true
  orphan_reconciliation_required: true
  delete_tombstone_propagation_required_for_sync: true
  policy_or_permission_change: RECHECK

evidence:
  metadata_only: true
  keep_policy_and_scope_version: true
  do_not_store_raw_export_file_in_audit: true
  do_not_log_download_secret: true
  retention_ref: EXPORT_EVIDENCE_RETENTION_V2
  per_artifact_cleanup_result_required: true
  recipient_copy_status_must_be_explicit: true

exception:
  unknown_recipient: REJECT_OR_REVIEW
  uninspectable_encrypted_archive: RESTRICT_AND_REVIEW
  active_hold: PRESERVE_BY_AUTHORIZED_WORKFLOW
  missing_cleanup_evidence: PARTIAL_AND_ESCALATE
  do_not_claim_all_copies_deleted_without_proof: true

review_triggers:
  - new_field_or_data_class
  - new_tenant_or_recipient
  - new_vendor_or_subprocessor
  - oauth_scope_change
  - export_format_change
  - source_schema_change
  - new_cloud_region
  - bulk_volume_threshold_change
  - data_deletion_or_retention_rule_change
  - leakage_incident_or_orphan_artifact
~~~

### 23.1. Policy không tự thực thi

YAML ghi **no_select_star_or_full_business_dto: true** không ngăn một SQL query sai ở runtime. Cần source-side ACL/projection, API authorization, code review, integration tests và DLP ở boundary.

### 23.2. Không tự suy TTL từ ví dụ

Các retention references phải trỏ tới rule có thẩm quyền. Tệp export phục vụ incident/legal hold và report hằng tháng có thể có thời hạn khác; không gán chung một số ngày mà không có căn cứ.

### 23.3. Unknown schema/recipient phải fail safely

Khi SaaS thêm field hoặc destination bị thay, một hệ thống an toàn không tự forward payload chưa biết. Có thể block, restrict hoặc review theo risk. Điều đó có thể chậm job nhưng hạn chế rò dữ liệu khó thu hồi.

## 24. JSON: versioned export manifest

Một export manifest có thể dùng:

~~~json
{
  "manifestRef": "export-manifest-demo-042",
  "manifestVersion": 2,
  "sourceAssetRef": "booking/appointments",
  "sourceSchemaVersion": 5,
  "verifiedTenantScopeRef": "approved-tenant-demo",
  "approvedCohortRef": "monthly-booking-aggregate-demo",
  "purposeRef": "BOOKING_MONTHLY_AGGREGATE",
  "policyRef": "BOOKING_SAAS_EXPORT_V1",
  "policyVersion": 1,
  "fieldSetVersion": 2,
  "allowedFields": [
    "report_month",
    "appointment_status",
    "appointment_count"
  ],
  "classificationRef": "INTERNAL_AGGREGATE",
  "requesterRef": "trusted-user-demo",
  "approvalRef": "approved-export-request-demo-17",
  "recipientRef": "approved-internal-bi",
  "destinationRef": "managed-bi-tenant-demo",
  "sourceSnapshotRef": "approved-source-watermark-demo",
  "deliveryMethod": "AUTHENTICATED_DOWNLOAD",
  "artifactZoneRef": "managed-export-staging",
  "artifactExpiryPolicyRef": "EXPORT_ARTIFACT_RETENTION_V2",
  "executionStatus": "QUEUED",
  "deliveryStatus": "NOT_STARTED",
  "cleanupStatus": "NOT_STARTED",
  "recipientCopyStatus": "NOT_APPLICABLE_UNTIL_DELIVERY"
}
~~~

### 24.1. Manifest bất biến theo version

Khi requester đổi field list, destination hoặc approval, nên tạo manifest version/review thay vì sửa âm thầm. Các job retries phải gắn với **manifestRef + version + operation + destination**.

### 24.2. Manifest không thay content validation

Một manifest có ba allowed fields nhưng CSV thật chứa cột thứ tư do serializer lỗi vẫn có thể rò dữ liệu. Cần kiểm tra **actual output file/schema/content** trước delivery.

### 24.3. Giữ reference chứ không lưu bản dữ liệu trong manifest

Manifest nên dùng safe refs và policy IDs, không chứa full email list, auth secrets hoặc signed URLs. Bản thân các references có thể liên kết với tenant/customer; chúng vẫn cần access và retention thích hợp.

## 25. SQL: xuất báo cáo tối thiểu ngay từ nguồn

Giả định hai bảng:

~~~text
appointments(
  appointment_id,
  tenant_id,
  customer_ref,
  appointment_start_at,
  status,
  contact_email,
  phone_number,
  free_text_notes
)

support_tickets(
  ticket_id,
  tenant_id,
  customer_ref,
  description,
  attachment_ref,
  status
)
~~~

### 25.1. Phản ví dụ: bulk export không có field/tenant allowlist

~~~sql
-- PHẢN VÍ DỤ: không chạy để xuất dữ liệu production.
SELECT *
FROM appointments
WHERE appointment_start_at >= :start_at;
~~~

Vấn đề: query có thể trả email, phone, raw notes, toàn bộ tenants, fields mới trong schema. Cả khi sau đó code drop columns, raw data đã có thể đi vào ETL staging/file export.

### 25.2. Aggregate theo scope được xác thực

~~~sql
-- PostgreSQL minh họa, giả định :verified_tenant_id lấy từ
-- trusted authorization context, không từ client query param.
SELECT
    DATE_TRUNC('month', appointment_start_at) AS report_month,
    status AS appointment_status,
    COUNT(*) AS appointment_count
FROM appointments
WHERE tenant_id = :verified_tenant_id
  AND appointment_start_at >= :period_start
  AND appointment_start_at < :period_end
  AND status IN ('CONFIRMED', 'COMPLETED', 'CANCELED')
GROUP BY DATE_TRUNC('month', appointment_start_at), status
ORDER BY report_month, appointment_status;
~~~

Query **không chọn contact_email/phone/free_text_notes**, giúp tránh tạo bản sao thừa. Nhưng nó vẫn cần **database permission, user/tenant authorization và output group-size review**. Một dataset aggregate có nhóm nhỏ hoặc filters kết hợp có thể suy luận cá nhân.

### 25.3. Phân quyền khác phép lọc WHERE

Nếu user có quyền xem một số cơ sở trong tenant, điều kiện tenant_id là **chưa đủ**. Cần verified authorized facility/record set, tenant permissions và, khi phù hợp, RLS hoặc policy enforcement tương đương. Không lấy IDs do client tự gửi làm chứng cứ được phép.

### 25.4. Dữ liệu cần gửi cho đối tác thực sự là từng record

Nếu use case yêu cầu row-level dữ liệu, query phải chọn **explicit allowlisted columns**, approved cohort và recipient scope. Chẳng hạn xuất ticket summary được redacted thay vì full description/attachments. Không dùng một SQL aggregate cho mọi purpose, và không tự redaction bằng regex khi content không có structured guarantees.

### 25.5. Kiểm tra schema của output thực

Sử dụng contract tests để bảo đảm header là đúng các trường:

~~~text
report_month
appointment_status
appointment_count
~~~

Nếu xuất hiện **customer_ref, contact_email, phone_number** hoặc nested raw fields, phải **block delivery**, không chỉ in warning.

## 26. SQL: export job registry và evidence

Bảng sau lưu **metadata**, không chứa bản CSV hoặc dữ liệu cá nhân thô.

~~~sql
CREATE TABLE governed_export_jobs (
    job_ref TEXT PRIMARY KEY,
    manifest_version INTEGER NOT NULL,
    source_asset_ref TEXT NOT NULL,
    source_schema_version INTEGER NOT NULL,
    verified_scope_ref TEXT NOT NULL,
    purpose_ref TEXT NOT NULL,
    field_set_version INTEGER NOT NULL,
    classification_ref TEXT NOT NULL,
    requester_ref TEXT NOT NULL,
    approval_ref TEXT NOT NULL,
    policy_ref TEXT NOT NULL,
    policy_version INTEGER NOT NULL,
    recipient_ref TEXT NOT NULL,
    destination_ref TEXT NOT NULL,
    execution_status TEXT NOT NULL,
    delivery_status TEXT NOT NULL,
    cleanup_status TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE export_artifact_inventory (
    artifact_ref TEXT PRIMARY KEY,
    job_ref TEXT NOT NULL
        REFERENCES governed_export_jobs(job_ref),
    storage_zone_ref TEXT NOT NULL,
    format_ref TEXT NOT NULL,
    content_validation_ref TEXT,
    integrity_ref TEXT,
    lifecycle_policy_ref TEXT NOT NULL,
    cleanup_method_ref TEXT NOT NULL,
    cleanup_verification_state TEXT NOT NULL,
    generated_at TIMESTAMPTZ NOT NULL,
    expired_at TIMESTAMPTZ
);

CREATE TABLE export_delivery_outcomes (
    delivery_ref TEXT PRIMARY KEY,
    job_ref TEXT NOT NULL
        REFERENCES governed_export_jobs(job_ref),
    recipient_ref TEXT NOT NULL,
    destination_ref TEXT NOT NULL,
    delivery_method_ref TEXT NOT NULL,
    attempt_version INTEGER NOT NULL,
    execution_outcome TEXT NOT NULL,
    recipient_ack_state TEXT,
    evidence_ref TEXT,
    recorded_at TIMESTAMPTZ NOT NULL
);
~~~

Đây chỉ là thiết kế minh họa. Production cần multi-tenant isolation, access policy, indexes, constraints, immutable/versioned event history, transaction/outbox semantics, encryption, auditable changes và retention cho metadata.

### 26.1. Tìm artifacts chưa được kiểm chứng cleanup

~~~sql
SELECT
    a.artifact_ref,
    a.job_ref,
    a.storage_zone_ref,
    a.cleanup_verification_state,
    j.classification_ref,
    j.cleanup_status
FROM export_artifact_inventory AS a
JOIN governed_export_jobs AS j
  ON j.job_ref = a.job_ref
WHERE a.cleanup_verification_state NOT IN (
    'VERIFIED_FOR_MANAGED_SCOPE',
    'LEGITIMATELY_RETAINED_UNDER_HOLD'
)
ORDER BY a.generated_at;
~~~

Kết quả là danh sách cần review, không phải tập hợp có thể xóa vô điều kiện. Cần current authorization/hold/active job check và actual storage inventory trước action.

### 26.2. Tìm jobs có delivery nhưng cleanup chưa xong

~~~sql
SELECT
    job_ref,
    recipient_ref,
    destination_ref,
    execution_status,
    delivery_status,
    cleanup_status
FROM governed_export_jobs
WHERE delivery_status IN ('DELIVERED', 'ACCESS_GRANTED')
  AND cleanup_status NOT IN (
      'CLEANUP_VERIFIED_FOR_SCOPE',
      'RETAINED_ON_HOLD'
  );
~~~

Một DELIVERY=ACCESS_GRANTED chưa chứng minh recipient đã tải. Một CLEANUP_VERIFIED_FOR_SCOPE chỉ nói về managed artifacts trong scope đã kiểm chứng, không phải mọi bản recipient.

### 26.3. Registry không bảo đảm phát hiện bản ngoài registry

Nếu export worker ghi vào bucket phụ mà không đăng ký, SQL có thể báo mọi artifact đã dọn. Cần reconcile **actual object listings/version inventory, host temps, logs, queues và connector destinations** với registry.

## 27. Java/Spring Boot: tách request, policy và execution

Một thiết kế Spring Boot nên tách các bước:

- **Controller** chỉ nhận yêu cầu và trả receipt, không đọc toàn bộ data.
- **Policy service** xác minh identity, tenant, purpose, fields, recipient và approval.
- **Manifest repository** lưu scope/version có thể kiểm toán.
- **Trusted worker** tạo artifact theo source-side projection.
- **Content validator/DLP** kiểm tra file thực trước delivery.
- **Delivery gateway** xác minh quyền/recipient hiện hành.
- **Cleanup coordinator** dọn managed temp artifacts, ghi evidence.

Ví dụ **skeleton**, các interface là giả định và chưa có toàn bộ implementation.

~~~java
public record ExportRequest(
        String approvedUseCaseRef,
        String reportPeriodRef,
        String approvedRecipientRef) {
}

public record ExportReceipt(
        String jobRef,
        String status) {
}

@Service
public final class SaaSExportService {

    private final ExportPolicy policy;
    private final ExportManifestRepository manifests;
    private final ExportJobDispatcher dispatcher;

    public SaaSExportService(
            ExportPolicy policy,
            ExportManifestRepository manifests,
            ExportJobDispatcher dispatcher) {
        this.policy = policy;
        this.manifests = manifests;
        this.dispatcher = dispatcher;
    }

    @PreAuthorize("hasAuthority('report:export:request')")
    public ExportReceipt requestExport(
            Authentication principal,
            ExportRequest request) {

        // Policy phải tra trusted principal, tenant, record scope,
        // purpose, classification và recipient registry.
        VerifiedExportScope scope =
                policy.requireApprovedExportScope(
                    principal,
                    request.approvedUseCaseRef(),
                    request.reportPeriodRef(),
                    request.approvedRecipientRef()
                );

        // Không nhận field list / tenant ID / arbitrary URL từ client
        // như nguồn quyền. Tập field và destination phải từ policy.
        VersionedExportManifest manifest =
                manifests.createFromVerifiedScope(scope);

        dispatcher.enqueueTrustedJob(manifest.ref());

        // Job đã được gửi, chưa có file/delivery/cleanup evidence.
        return new ExportReceipt(
            manifest.ref(),
            "ACCEPTED_PENDING_EXECUTION"
        );
    }
}
~~~

### 27.1. Worker phải recheck trước query và delivery

~~~java
@Service
public final class TrustedExportWorker {

    private final ExportManifestRepository manifests;
    private final ExportPolicy policy;
    private final ApprovedReportQuery query;
    private final ExportContentValidator validator;
    private final ManagedArtifactStore artifacts;
    private final ApprovedDeliveryGateway delivery;

    public TrustedExportWorker(
            ExportManifestRepository manifests,
            ExportPolicy policy,
            ApprovedReportQuery query,
            ExportContentValidator validator,
            ManagedArtifactStore artifacts,
            ApprovedDeliveryGateway delivery) {
        this.manifests = manifests;
        this.policy = policy;
        this.query = query;
        this.validator = validator;
        this.artifacts = artifacts;
        this.delivery = delivery;
    }

    public void execute(String manifestRef) {
        VersionedExportManifest manifest =
                manifests.requireApproved(manifestRef);

        policy.recheckBeforeExecution(manifest);

        // Query thực hiện field projection tại nguồn.
        // Không fetch CustomerDTO nguyên vẹn rồi drop fields.
        ReportRows rows = query.fetchApprovedAggregate(manifest);

        // Artifact storage phải được bảo vệ, có retention/cleanup.
        ManagedArtifact artifact =
                artifacts.createScopedArtifact(manifest, rows);

        validator.requireMatchingFieldContract(artifact, manifest);
        validator.requireAcceptableDlpResult(artifact, manifest);

        policy.recheckBeforeDelivery(manifest, artifact);

        // Giao diện này phải ràng buộc destination và recipient.
        delivery.deliverToApprovedRecipient(manifest, artifact);

        // Cleanup worker quản lý các bản tạm kể cả khi job failure.
        artifacts.requestLifecycleCleanup(artifact.ref());
    }
}
~~~

### 27.2. Những điều ví dụ Java chưa tự bảo đảm

- Actual authentication/authorization và approved purpose registry.
- Field-level query policy và tenant filtering ở database.
- Consistent snapshot/cursor, timeouts, quotas, streaming.
- Transactional outbox và idempotency nếu dùng queue.
- Exception handling để cleanup khi generator/validator/delivery lỗi.
- Race/TOCTOU checks khi source/approval thay đổi.
- Vendor data schedule, region policy, key encryption.
- CSV injection and format-specific safe encoding.
- Signed link handling/download access controls.
- Audit metadata, per-copy verification, incident/hold workflows.
- Deletion ledger/restore replay safeguards.

Do **không** sao chép skeleton vào production và tuyên bố đã secure export khi các lớp còn thiếu.

### 27.3. Chỉ dùng DTO ít dữ liệu

Một entity **Customer** có thể chứa email, phone, notes. Không serialize nguyên entity sang output hoặc downstream model vendor rồi mong serializer tự lọc. Query và output schema phải explicit allowlist.

## 28. Pseudocode: policy-bound export orchestrator

~~~text
requestSaaSExport(actor, useCase, reportScope, requestedRecipient):
    principal = authenticateTrustedIdentity(actor)
    purpose = purposeRegistry.requireApproved(useCase)
    source = dataCatalog.requireVerifiedAsset(purpose.sourceRef)
    scope = authorization.resolveServerSideScope(
        principal, source, reportScope
    )

    if scope.unknown or scope.notAuthorized:
        return DENY("UNAUTHORIZED_SCOPE")

    recipient = recipientRegistry.requireApprovedForPurpose(
        requestedRecipient, purpose, source.classification
    )
    fields = fieldPolicy.getApprovedFieldProjection(
        purpose, source.schemaVersion, recipient
    )

    if fields.unknown or recipient.unknown:
        return REVIEW("FIELD_OR_RECIPIENT_UNKNOWN")

    quota = exportQuotaPolicy.evaluate(principal, scope, fields)
    approval = approvalRegistry.requireForRisk(
        principal, scope, fields, recipient, quota
    )

    manifest = manifestRegistry.createVersioned(
        actorRef = principal.safeRef,
        sourceRef = source.ref,
        sourceVersion = source.version,
        scopeRef = scope.safeRef,
        fieldSetRef = fields.version,
        recipientRef = recipient.ref,
        approvalRef = approval.safeRef,
        purposeRef = purpose.ref,
        idempotencyRef = trustedJobRef()
    )
    enqueueTrustedWorker(manifest.ref)
    return ACCEPTED(manifest.ref)

executeSaaSExport(manifestRef):
    manifest = manifestRegistry.requireApproved(manifestRef)
    assertTrustedWorkerAndPolicyStillValid(manifest)

    snapshot = sourceAdapter.beginSupportedScopedRead(manifest)
    artifact = managedZone.allocateWithManifest(manifest)

    try:
        streamOnlyApprovedProjection(
            snapshot, artifact, manifest.fieldSet
        )
        verifySchemaAndRecordScope(artifact, manifest)
        runFormatSpecificContentChecks(artifact, manifest)
        requireAcceptableDlpResult(artifact)

        assertRecipientAndAuthorityStillValid(manifest)
        delivery = deliverWithScopedIdempotency(manifest, artifact)
        recordMetadataOnly(delivery)
        return delivery.status
    catch error:
        recordSafeErrorCodeWithoutPayload(error)
        return FAILED_OR_UNKNOWN_BY_STAGE
    finally:
        scheduleCleanupForAllRegisteredTempArtifacts(manifest)

reconcileExport(manifestRef):
    manifest = manifestRegistry.requireCurrent(manifestRef)
    verifyPerArtifactCleanup(manifest)
    verifyRecipientTransferOutcomes(manifest)
    inspectUnknownCopiesAndBackups(manifest)

    if allDeclaredScopesVerified:
        return VERIFIED_FOR_DECLARED_SCOPE
    else:
        assignOwnerAndEscalateOutstandingGaps()
        return PARTIAL_OR_UNKNOWN
~~~

### 28.1. Đừng tin requester-supplied scope trong retries

Idempotency phải ràng buộc **manifest version, actor/tenant scope, purpose, field set, destination và operation**. Retry không tự mở rộng record cohort hoặc đổi recipient khi API trả timeout.

### 28.2. Không có transaction toàn cục qua các SaaS

Một file có thể đã được tạo và vendor đã nhận, nhưng caller thấy timeout. Không được retry bằng cách gửi thêm bản khác vô hạn. Dùng transfer IDs, reconciliation, bounded retry và state UNKNOWN nếu provider không cho xác nhận.

### 28.3. Cleanup on failure cần janitor

Try/finally xử lý nhiều lỗi thông thường nhưng không chạy khi host chết, process kill hoặc storage không truy cập được. Cần orphan reconciler, TTL policy, per-copy outcomes và review backup/object versions.

## 29. Export manifest và receipt không đồng nghĩa

Một receipt gửi người dùng có thể là:

~~~json
{
  "jobRef": "job-demo-042",
  "status": "ACCEPTED_PENDING_EXECUTION",
  "purposeRef": "BOOKING_MONTHLY_AGGREGATE",
  "scopeRef": "approved-report-scope",
  "requestReceivedAt": "2026-11-30T08:00:00Z"
}
~~~

Khi artifact sẵn sàng, chỉ cấp quyền tải sau khi content validation và current authorization đều đạt. **Không nhét signed URL vào common audit event** và không trả file trực tiếp nếu approval vẫn PENDING.

### 29.1. “Đã xuất thành công” nên mô tả trạng thái nào?

- **Generated**: artifact đã tạo.
- **Validated**: schema/content match contract.
- **Delivery attempted**: đã gửi yêu cầu truyền.
- **Recipient received**: có evidence nhận theo method.
- **Access revoked/expired**: link hoặc kênh không còn dùng được.
- **Managed copies cleaned**: dọn trong declared scope.
- **Recipient copies handled**: có confirmation/attestation theo contract.

### 29.2. Tránh full data in status page

Một trang hiển thị “download complete” nên không lặp lại raw list email, output records hoặc token. Status UI có thể hiển thị **scope summary, purpose, approver, destination, expiry, error code**, theo quyền thích hợp.

## 30. Deletion evidence và giới hạn của SaaS export

Một export đã hoàn tất có thể cần xử lý khi source corrected/deleted, recipient contract kết thúc hoặc retention period hết.

### 30.1. Bằng chứng theo bản sao

| Copy | Evidence có thể dùng | Giới hạn |
|---|---|---|
| Managed temp file | Delete request + scoped negative check | Không chứng minh physical blocks/backups |
| Object current version | API outcome + inventory | Previous versions/snapshots |
| Export job staging | Registry cleanup + storage scan | Unknown locations |
| Browser download | Access event | Không kiểm soát local file |
| Email attachment | Delivery outcome + recipient process | Email backups/forwarding |
| BI warehouse | Scoped row/delete and reconciliation | Caches and snapshots |
| Vendor copy | Contractual attestation/verification | Subprocessors/offline files |
| Backup | Policy and restore reapplication tests | Không luôn per-record immediate delete |
| Audit record | Metadata lifecycle status | Không chứa raw export để chứng minh |

### 30.2. “Không tìm thấy” có giới hạn

Một request download trả 404 có thể do URL hết hạn, authentication fail hoặc file bị xóa. Chỉ được claim **object cleaned** khi kiểm tra đúng storage, version/scope với verifier có quyền và evidence phù hợp.

### 30.3. Chứng cứ phải có phạm vi và thời điểm

Một kết luận hữu ích: “Đã cleanup staging artifacts trong managed bucket A theo manifest M, nhưng vendor B đang chờ attestation và browser downloads không thuộc phạm vi xác minh.” Điều đó tốt hơn “đã xóa mọi bản”.

## 31. Threat model: SaaS export có thể gây rò dữ liệu thế nào?

| Rủi ro | Cơ chế | Kiểm soát |
|---|---|---|
| Bulk download ngoài mục đích | User có quyền UI view nhưng có bulk export | Export-specific permission |
| Tenant A đọc tenant B | Thiếu record/tenant filter | Verified scope và query enforcement |
| IDOR download | Đổi job ID để tải file người khác | Owner/recipient check ở từng download |
| Source schema drift | SELECT * hoặc serializer tự thêm field | Field allowlist, schema contract |
| Nested JSON over-sharing | Chỉ validate top-level fields | Recursive field-path validation |
| UI masked, API raw | Backend export lấy source plaintext | Mask/projection tại export boundary |
| Stale approval | Job queued lâu sau khi quyền bị revoke | Recheck trước query/delivery |
| OAuth token quá rộng | Connector read-all | Least scopes, provider/data filtering |
| Token trong log | Query/signed URL bị ghi | Redacted audit, no bearer URLs |
| Arbitrary export destination | User đưa URL lạ | Destination registry và egress policy |
| SSRF trong push URL | Server gọi host nội bộ | Host/IP/redirect validation + network policy |
| CDN/public object | Misconfigured ACL | Private storage, secure delivery |
| Link forwarding | Signed URL bị gửi cho người khác | Auth binding, short validity và risk controls |
| Download copy không thu hồi | File lưu trên laptop | Recipient controls, no false erase claim |
| CSV formula execution | User-controlled cell value | Format-aware safe encoding/tests |
| Hidden spreadsheet sheets | Metadata/hidden data | Output format validation |
| PDF overlay redaction | Text layer vẫn chứa PII | True redaction + verification |
| ZIP nested secret files | Bundling theo wildcard | File allowlist/content inspection |
| DLP bypass do encrypted archive | Scanner không giải mã | Unknown → restrict/review |
| Excess records do pagination | Mutation/offset drift | Snapshot semantics/reconciliation |
| Incomplete export | Cursor expired/worker crash | Partial status và retry logic |
| Replayed webhook | Duplicate/out-of-order events | Versioning/idempotency |
| Source deleted but sync reimports | Replay stale snapshot | Deletion ledger/restore safeguards |
| Vendor recipient changed | Same domain, wrong team | Approved recipient identity/scope |
| Data residency changed | Export worker/region mới | Destination/data-flow review |
| DLP vendor retains sample | Scanner tự tạo bản ngoài | Processor inventory/retention |
| Logs hold raw filters/IDs | Error logging | Metadata-only audit |
| File staging included in backup | Backup agent snapshots temp | Inventory/restore lifecycle |
| Old object versions remain | Delete marker only | Version-aware cleanup |
| Legal hold mistakenly bypassed | Janitor blindly deletes | Hold-aware cleanup |
| Shared encryption key destroyed | Overbroad crypto erase | Key/hold dependency review |
| Unauthorized DSAR | Requester identity không được xác thực | Secure identity verification |
| DSAR cross-person data | Third-party notes in ticket | Scope and rights/exception review |
| Migration export too broad | “Copy everything” during offboarding | Migration inventory/approval |
| Restore republishes old file | Recovery resumes stale delivery job | Current auth/policy replay |
| Service account exported unusually | Compromised token or misuse | Rate, volume and behavior monitoring |

### 31.1. Khác biệt giữa lỗi vận hành và hành vi tấn công

Một worker bị timeout, bỏ file ở staging có thể là lỗi. Một người lạm dụng quyền export dữ liệu khách hàng ngoài scope có thể là vi phạm/tấn công. Xử lý dựa trên **bằng chứng, quyền và tác động**, không tự suy đoán động cơ.

### 31.2. Phân loại theo tác động, không chỉ file size

Một CSV vài kilobyte chứa secret token hoặc hồ sơ cá nhân nhạy cảm có thể nguy hiểm hơn báo cáo aggregate nhiều megabyte. Dùng classification, purpose, recipient và exposure path cùng volume.

## 32. Bộ kiểm thử SaaS export: policy, dữ liệu và vòng đời

Dùng **synthetic tenant/customer data, approved test recipients và mock delivery endpoints**; không xuất raw dữ liệu production vào CI. Các kết quả có môi trường và phạm vi cụ thể.

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| T01 | Requester chưa xác thực | DENY trước export |
| T02 | Role chỉ được view, không export | DENY |
| T03 | Không có approved purpose | DENY/REVIEW |
| T04 | Data owner chưa chỉ định | RESTRICT/ESCALATE |
| T05 | Tenant A xin export tenant B | DENY |
| T06 | Client tự khai tenantId có quyền | Server không tin |
| T07 | Record thuộc tenant nhưng user không có case access | DENY |
| T08 | Download link bị dùng bởi user khác | DENY hoặc policy-aware validation |
| T09 | Đổi job ID để tải artifact khác | IDOR test fail-closed |
| T10 | User có quyền aggregate nhưng chọn full customer records | DENY |
| T11 | Email contact không nằm trong allowlist report | Không có trong output |
| T12 | Phone/notes bị ẩn trong UI nhưng API export raw | Integration test fail |
| T13 | Source thêm secondaryEmail | Không tự chảy sang file |
| T14 | JSON nested object có phone | Recursive schema validation block |
| T15 | SQL SELECT * tạo staging raw | Code/data-flow review fail |
| T16 | Unknown classification | RESTRICT_AND_REVIEW |
| T17 | File ZIP chứa SECRET bên trong | Policy theo nhãn file nhạy nhất |
| T18 | Output PDF có raw text layer sau che đen | True-redaction validation fail |
| T19 | XLSX có hidden sheet chứa PII | Format inspection fail |
| T20 | CSV chứa user-controlled formula-like cell | Safe export encoding test |
| T21 | Trường metadata/filename chứa email | Opaque naming |
| T22 | Export aggregate nhóm 1 người | Disclosure review/suppression |
| T23 | Filter combinations tiết lộ cá nhân | Query/output control |
| T24 | Masking thay email nhưng vẫn stable join link | Không tự anonymous |
| T25 | Export không có record count giới hạn | Quota review |
| T26 | Một user gửi quá nhiều bulk jobs | Throttled/capped |
| T27 | Scheduled export chạy sau role revoke | Recheck, block |
| T28 | Approval hết hạn trước delivery | Không cấp link |
| T29 | Recipient đổi trong khi job đang chạy | Reapproval/version review |
| T30 | Client chỉ định arbitrary destination URL | DENY |
| T31 | Destination redirect tới internal network | Egress/SSRF guard |
| T32 | Connector có broad OAuth scope | Restrict effective data use |
| T33 | OAuth token bị ghi vào log | Logging test fail |
| T34 | User gỡ OAuth connector | Ngừng sync, review existing copies |
| T35 | SaaS provider thêm một field nhạy cảm | Schema drift alert |
| T36 | SaaS provider đổi API pagination | Regression/reconciliation |
| T37 | Offset pagination trong dataset biến động | Detect duplicate/missing |
| T38 | Cursor hết hạn giữa bulk job | Partial + checkpoint/retry |
| T39 | Cursor token dùng tenant khác | Scope binding reject |
| T40 | Snapshot không nhất quán | Limitations rõ, không claim full snapshot |
| T41 | Trang bị lặp sau API retry | Dedup/idempotency |
| T42 | Worker crash sau tạo temp file | Orphan cleanup |
| T43 | Upload artifact thất bại giữa chừng | Abort multipart/cleanup |
| T44 | Queue ACK nhưng generator chưa chạy | Không ghi file completed |
| T45 | File tạo xong nhưng content validation fail | Block delivery |
| T46 | DLP scanner không đọc encrypted archive | RESTRICT/REVIEW |
| T47 | DLP alert phát sau transfer | Incident, không gọi preventive |
| T48 | Scanner cloud nhận một copy mới | Vendor inventory/retention |
| T49 | Generated artifact không được mã hóa theo class | Block hoặc remediate |
| T50 | Signed URL dài hạn với sensitive dataset | Policy fail |
| T51 | Signed URL bị gửi vào support ticket | Safe logging test fail |
| T52 | Signed URL đã hết hạn nhưng object còn | Không báo deleted |
| T53 | Link bị revoke nhưng file đã download | Recipient copy vẫn tồn |
| T54 | Unauthorized download nhận HTTP 404 | Không dùng 404 làm evidence erasure |
| T55 | Public object ACL mở không chủ ý | Block/incident |
| T56 | API push tới approved domain nhưng wrong recipient | Recipient identity validation |
| T57 | Delivery timeout sau vendor receive | UNKNOWN/reconcile, bounded retry |
| T58 | Retry delivery sinh file duplicate | Idempotency/manifest binding |
| T59 | File checksum sai khi chuyển | Fail integrity/retransfer scoped |
| T60 | Chữ ký file hợp lệ nhưng có raw email trái policy | Content validation vẫn fail |
| T61 | Download response bị cache ở shared proxy | Header/runtime review |
| T62 | Browser download tự sync cloud drive | Không claim backend quản lý bản đó |
| T63 | SaaS connector chuyển region mới | Transfer review |
| T64 | Vendor thêm subprocessor | Contract/risk reapproval |
| T65 | Vendor dùng data training ngoài purpose | DENY/contract incident |
| T66 | Recipient ACK nhưng chưa attest delete | Không VERIFIED |
| T67 | Export file nằm trong email backup | Recipient lifecycle review |
| T68 | Object store có old versions | Version-aware cleanup |
| T69 | Cloud replication giữ bản khác region | Replica inventory/verification |
| T70 | Temp file có trong VM snapshot | Backup/restore safeguard |
| T71 | Staging cleanup job lỗi | CLEANUP_PARTIAL |
| T72 | Janitor xóa artifact đang hold | BLOCK theo hold |
| T73 | Janitor xóa pending active download | Lease/status review |
| T74 | Data source đổi khi job queued | Source/version recheck |
| T75 | Source deletion event chưa propagate connector | Downstream reconciliation |
| T76 | Incremental sync bỏ tombstone | Data lifecycle test fail |
| T77 | CDC replay hồi sinh record đã xóa | Reappearance guard |
| T78 | Restore mở old export link | Policy replay phải chặn |
| T79 | Audit chứa raw CSV | Data minimization fail |
| T80 | Audit chứa bearer token/signed URL | Secret leakage fail |
| T81 | Audit userRef có thể liên kết cá nhân | Restricted audit access/retention |
| T82 | Evidence chỉ có HTTP 200 | Không claim all copies verified |
| T83 | Approval có chữ ký nhưng field allowlist sai | Content test fail |
| T84 | Export mục đích support bị tái dùng marketing | DENY |
| T85 | DSAR yêu cầu không xác minh identity | Không xuất |
| T86 | DSAR trả nội dung bên thứ ba ngoài scope | Rights/exception review |
| T87 | Migration export thiếu file attachments | Completeness reconciliation |
| T88 | Migration export có credentials/log secrets | Output sanitization |
| T89 | Tenant chấm dứt hợp đồng, connector vẫn chạy | Revoke/cleanup workflow |
| T90 | Test PASS ở sandbox nhưng production copy chưa xác minh | Không global VERIFIED |
| T91 | One-off report bị đưa vào permanent BI store | New data asset lifecycle |
| T92 | API export gửi data class không được support vendor duyệt | DENY |
| T93 | Worker dùng service token có quyền mọi tenants | Least privilege review |
| T94 | KMS key bị rotate nhưng artifacts vẫn đọc được | Không gọi deleted |
| T95 | Shared key bị destroy khi còn data phải giữ | Chặn destructive action |
| T96 | Download log tăng đột biến ngoài thời gian bình thường | Risk alert và assessment |
| T97 | Screenshot/CI export fixture có PII thật | Synthetic test policy fail |
| T98 | Quarantine file không có owner/expiry | Escalate |
| T99 | Export job completed nhưng cleanup unknown | Overall PARTIAL |
| T100 | Schema/recipient/policy đã thay nhưng job retry dùng manifest cũ | Stale manifest blocked |

### 32.1. Các tầng kiểm thử

**Authorization tests:** SSO, RBAC/ABAC, tenant/record/field scopes, step-up và approval.

**Data correctness tests:** projection, output schema, nested fields, consistency snapshot, pagination, counts và format-specific encoding.

**Security/DLP tests:** recipient, arbitrary destinations, object ACL, secrets, signed links, CSV/PDF/ZIP và scanner capabilities.

**Lifecycle tests:** temporary artifacts, object versions, vendor copies, retention, holds, restore, deletion propagation.

**Governance tests:** data subject requests, migration, contract changes, audit minimization, evidence semantics.

### 32.2. Ví dụ kết quả thử nghiệm có giới hạn

~~~text
TEST_ID: T13
ENVIRONMENT: isolated-saas-export-test
SOURCE: synthetic appointments schema v6
NEW_FIELD: secondaryEmail
APPROVED_FIELD_SET: report_month, status, appointment_count
EXPECTED: no new field in output or staging artifacts
OBSERVED: export schema contains only three approved fields
RESULT: PASS_FOR_TEST_EXPORT_PROJECTION
LIMITATIONS: production, vendor copies and backups not evaluated
~~~

Không gọi **PASS_FOR_TEST_EXPORT_PROJECTION** là chứng cứ mọi bản xuất production đã được cleanup.

## 33. Runbook: sự cố liên quan SaaS export

### 33.1. Sự cố A — Xuất nhầm toàn bộ email khách hàng

1. **Containment:** revoke link/disable export path, chặn job tương tự khi có thẩm quyền.
2. **Scope:** xác định requester, policy, tenant, field set, volume và recipient.
3. **Copies:** inventory worker temp, object versions, downloads, email, vendor, logs và backups.
4. **Protection:** không đính kèm raw CSV vào incident ticket.
5. **Assessment:** security/privacy/legal đánh giá tác động và nghĩa vụ theo bối cảnh.
6. **Remediation:** sửa source projection/allowlist, current auth, schema tests.
7. **Recipient handling:** phối hợp yêu cầu xử lý copies đã nhận theo contract/policy.
8. **Evidence:** ghi trạng thái per-copy VERIFIED/PARTIAL/UNKNOWN, không kết luận từ revoke URL.
9. **Prevention:** test khi schema thêm field, review broad export permissions.
10. **Closure:** người có thẩm quyền ký nhận scope và limitations.

### 33.2. Sự cố B — Download URL công khai bị lộ

1. Hạn truy cập/revoke token nếu phương pháp hỗ trợ.
2. Kiểm tra object ACL và các bản đã download theo logs tin cậy.
3. Không đưa nguyên signed URL vào public incident.
4. Xác định artifact classification/recipients và exposure window.
5. Rotate/adjust signing credentials nếu có bằng chứng compromise phù hợp.
6. Khắc phục việc log URL, referrer/caching và expiry quá rộng.
7. Dùng authenticated download hoặc controls phù hợp risk.
8. Theo dõi vendor/client copies không thể thu hồi tự động.

### 33.3. Sự cố C — Connector xuất sai tenant

1. Dừng connector và token scope bị ảnh hưởng.
2. Xác minh tenant mapping, joins, record lists và output fields.
3. Xác định destination đã nhận bao nhiêu, lúc nào, các bản copy.
4. Bảo vệ audit metadata; không nhân raw datasets.
5. Revoke/quarantine recipient copies khi khả thi, theo thẩm quyền.
6. Sửa verified server-side tenant scope và test negative.
7. Đánh giá impacts/notifications theo chính sách/luật/hợp đồng.
8. Không resume tới khi re-evaluation, canary và owner signoff.

### 33.4. Sự cố D — File export bị bỏ quên trong cloud bucket

1. Hạn quyền public/tải hoặc tách bucket/prefix theo policy.
2. Kiểm tra owner, active jobs, legal holds và purpose.
3. Inventory key, version, replication, multipart uploads, backups.
4. Tạo approved cleanup manifest; tránh bulk delete theo wildcard.
5. Executor dọn đúng objects/versions được phép.
6. Verifier kiểm tra actual storage và limitations.
7. Giữ CLEANUP_PARTIAL nếu còn version hoặc backup chưa xử lý.
8. Thêm lifecycle policy, orphan alert và regression test.

### 33.5. Sự cố E — Restore làm sống lại export đã hết quyền

1. Cách ly restore environment, không mở download API.
2. Đọc current export/deletion/revocation ledger.
3. Kiểm tra file/job/link state từ snapshot cũ.
4. Hủy/quarantine artifacts không còn purpose/authorization.
5. Không replay delivery jobs đã revoke/hết hạn.
6. Rebuild indexes/caches theo source/policy hiện tại.
7. Test truy cập âm tính và tenant isolation trước reopen.
8. Ghi restore evidence/owner signoff và cập nhật DR procedure.

### 33.6. Sự cố F — User yêu cầu export theo quyền cá nhân nhưng chứa dữ liệu người khác

1. Xác minh identity và request scope an toàn.
2. Xác định records có mixed-party content hoặc nghĩa vụ khác.
3. Đưa case cần review theo thẩm quyền, không export all tự động.
4. Chuẩn bị output tối thiểu với redact/withhold có căn cứ khi áp dụng.
5. Kiểm tra attachment/PDF text layer và metadata.
6. Giao qua authenticated/restricted channel phù hợp.
7. Ghi audit metadata về decision và delivery, không lưu full raw file trong log.
8. Phân biệt quyền chủ thể dữ liệu với quyền admin bulk export.

### 33.7. Không dùng chữ “đã xử lý xong” để che UNKNOWN

Báo cáo sự cố nên nêu **đã chặn kênh nào, những bản nào đã kiểm chứng, vùng nào chưa kiểm chứng, người chịu trách nhiệm, mốc review và giới hạn của claim**.

## 34. Case study: xuất dữ liệu SaaS từ nền tảng đặt lịch

**Kiến trúc giả định:** Doanh nghiệp dùng một SaaS quản lý lịch hẹn, Spring Boot integration service, PostgreSQL, API gateway, Redis, Kafka, BI/warehouse, object storage, notification vendor, support ticket system và backup/DR. Khách hàng thuộc nhiều tenants. Dữ liệu có các nhãn như **INTERNAL**, **CONFIDENTIAL**, **PERSONAL_CONTACT** và **SECRET** theo taxonomy giả định.

### 34.1. Yêu cầu 1 — Báo cáo tháng cho bộ phận vận hành

**Business question:** Mỗi tháng có bao nhiêu lịch hoàn tất hoặc hủy, theo từng đơn vị được phép?

**Không cần:** email, phone, raw notes, customerRef, exact IP, marketing identifier.

**Thiết kế:**

1. Data owner duyệt purpose **BOOKING_MONTHLY_AGGREGATE**.
2. Verified actor có quyền report cho đúng tenants/facilities.
3. Source projection chỉ lấy month, status và count.
4. Small-group disclosure review theo recipient/report use.
5. Output schema allowlist và content validation.
6. Lưu artifact trong managed staging có TTL được duyệt.
7. Authenticated download/managed BI delivery.
8. Log safe manifest, job status, row count, recipient, policy version.
9. Dọn các bản tạm và kiểm chứng trong scope.

### 34.2. Yêu cầu 2 — Support partner cần xử lý ticket cụ thể

Một vendor được phép giải quyết sự cố liên quan ticket cụ thể. Họ không cần **toàn bộ lịch hẹn của tenant**, nhưng có thể cần error code, service version và phần nội dung đã được review.

| Thành phần | Thiết kế tối thiểu |
|---|---|
| Scope | Ticket/case refs đã xác minh, không export all |
| Recipient | Partner trong approved recipient registry |
| Purpose | Chỉ giải quyết support case |
| Fields | Error code, technical context đã giảm định danh |
| Sensitive notes | Redaction/manual review khi cần |
| Attachments | Chỉ file cần thiết, scan/classify và true redaction |
| Delivery | Managed recipient channel, hạn quyền theo policy |
| Retention | Theo contract/case lifecycle |
| Audit | Safe ticket/export reference và outcome |
| Deletion | Request and attestation theo hợp đồng |

**Điểm kiểm tra:** Một support admin được xem toàn bộ lịch trong UI không có quyền gửi chúng cho vendor. Approval của **case-specific share** không tự biến thành bulk dataset export.

### 34.3. Yêu cầu 3 — Đồng bộ sang BI SaaS

Một connector đã được duyệt có API token. Trong ngày đầu, nó đọc raw **appointments** table và giữ email ở staging vì adapter mặc định dùng full schema.

**Cách sửa:** chỉ xuất approved dataset projection ngay từ source; ràng buộc token scope, tenant, recipient, region và purpose. Mọi new fields phải được reject/review trước khi materialize. Với historical data đã chuyển sang BI, kiểm kê copies và xử lý theo nghĩa vụ/retention thay vì chỉ sửa pipeline tương lai.

### 34.4. Một chu trình job thực tế

~~~mermaid
sequenceDiagram
    participant U as Requester
    participant A as SaaS Export API
    participant P as Policy & Approval
    participant W as Trusted Worker
    participant S as SaaS Source
    participant O as Managed Artifact
    participant D as Delivery Gateway
    participant R as Recipient

    U->>A: Request approved monthly report
    A->>P: Identity, tenant, purpose, fields, recipient
    P-->>A: Approved manifest scope/version
    A-->>U: ACCEPTED + safe jobRef
    A->>W: Enqueue versioned job
    W->>P: Recheck current authority
    W->>S: Query authorized projection/snapshot
    S-->>W: Minimal report rows
    W->>O: Generate encrypted managed artifact
    W->>P: Validate schema/content/DLP
    P-->>W: Approved for delivery
    W->>D: Bind artifact to verified recipient
    D->>R: Authorized delivery
    D-->>A: Delivery outcome metadata
    W->>O: Cleanup per artifact policy
    O-->>A: Scoped cleanup outcome
    A-->>U: Status with limitations
~~~

### 34.5. Khi job tạo file nhưng chưa được nhận

Giả định object file đã tạo, DLP pass, download link đã cấp, nhưng không có evidence người nhận tải. Trạng thái có thể là:

~~~json
{
  "jobRef": "booking-export-demo-77",
  "manifestVersion": 3,
  "executionStatus": "SUCCEEDED",
  "contentValidation": "PASSED_FOR_DECLARED_FIELDS",
  "deliveryStatus": "ACCESS_GRANTED",
  "recipientCopyStatus": "UNKNOWN",
  "artifactCleanupStatus": "PENDING",
  "overallStatus": "NOT_FULLY_VERIFIED",
  "nextAction": "RECONCILE_DELIVERY_AND_ARTIFACT_LIFECYCLE"
}
~~~

Không ghi “khách đã nhận và xóa file” từ một status ACCESS_GRANTED.

### 34.6. Khi schema đổi hoặc ticket có ghi chú nhạy cảm

SaaS provider thêm **alternateEmail**, trong khi contract đang cho phép đúng ba aggregate fields. Strict allowlist không xuất trường mới; CI/schema drift kiểm tra, data owner review nếu cần thay contract. Với support ticket free-text, không dùng trường đó tự động; cần scanner/structured projection hoặc review phù hợp trước khi chia sẻ.

### 34.7. Khi xóa dữ liệu nguồn sau export

Lifecycle owner kiểm kê: managed artifact, object versions, BI staging, email vendor, downloads, snapshots. Bản nào có evidence đủ thì ghi VERIFIED_FOR_SCOPE; vendor copy chưa có attestation được ghi UNKNOWN. Không tuyên bố “mọi dữ liệu đã xóa” nếu chưa thể kiểm chứng downloaded files hoặc backups.

### 34.8. Hành trình migration khỏi SaaS

Khi kết thúc hợp đồng, migration export có thể cần phạm vi rộng hơn monthly report:

- Inventory business data, attachments, metadata, audit objects và ownership.
- Approved migration purpose/recipient và tenant scope.
- Schema, format, encoding, relationship mapping.
- Data classification và secrets exclusion.
- Completeness/correctness reconciliation.
- Encrypted managed transfer và credential lifetime.
- Destination import verification, ACL/retention.
- Old tenant access revocation và contract exit.
- Return/deletion/backup responsibilities tại SaaS cũ.
- Evidence về unknown/non-exportable fields.

**Migration completeness** không phải lý do bỏ qua quyền và data minimization: phải bảo toàn những dữ liệu có mục đích/nghĩa vụ cần thiết, không tự copy secret, stale log hoặc dữ liệu không cần tới nơi mới.

## 35. KPI và SLO của chương trình SaaS export

| Chỉ số | Điều được đo | Cảnh báo |
|---|---|---|
| Export contract coverage | Tỷ lệ jobs có scope/purpose/owner | Có config chưa chắc runtime đúng |
| Source projection coverage | Trường thực sự được export theo allowlist | Một hidden field vẫn có thể lọt |
| Direct PII export count | Thông tin định danh trong outputs | Không đánh giá chỉ theo size |
| High-risk approval coverage | Sensitive exports được review đúng | Approval không thay content checks |
| Unauthorized export denials | RBAC/ABAC được thực thi | Không mặc định mọi deny là tấn công |
| Cross-tenant leakage incidents | Isolation có bị vi phạm | Cần test negative liên tục |
| DLP pre-delivery block rate | Phát hiện trước transfer | False positive/negative cần review |
| Unknown recipient/data flow | Destination không inventory | Zero có thể vì thiếu visibility |
| Export job completion time | Thời gian xử lý | Tách approval wait, generation, delivery |
| Partial/canceled jobs | Job lỗi và outstanding copies | Không ẩn file bị orphan |
| Row/field reconciliation failures | Completeness/schema correctness | Count pass không chứng minh đúng records |
| Link lifetime violations | Signed URL vượt policy | Hết hạn URL không xóa file |
| Download access anomalies | Lượt tải bất thường | Có thể là dùng hợp lệ cần review |
| Temp artifact cleanup coverage | Managed copies đủ evidence | Không bao phủ client/vendor |
| Previous-version residue | Object versions còn chưa xử lý | Current key delete không đủ |
| Vendor attestation backlog | Bản copy bên nhận chưa confirmed | ACK không là delete |
| Export schema drift alerts | New columns/APIs đã review | Linter đơn giản không đủ |
| Restore reappearance | Old exports hồi sinh | Phải kiểm thử DR |
| Credential scope/age | OAuth/API grants còn hợp lệ | Token rotation không dọn data |
| BI/source duplication | Raw fields không cần đã materialize | Model/report cuối ít cột chưa đủ |
| Audit data minimization | Không log raw files/tokens | Event metadata cũng có retention |
| Quota/egress risk alerts | Bulk exfiltration indicators | Phải xét purpose và user context |
| DSAR/migration scope accuracy | Xuất đúng records/chủ thể | Thời hạn/ngoại lệ theo policy riêng |

### 35.1. SLO cần bắt đầu và kết thúc rõ

- Bắt đầu khi **request received** hay **approved**?
- Hoàn thành khi file **generated**, **validated**, **delivered** hay **cleaned**?
- Approval/hold/recipient outages tính như thế nào?
- Cần SLO riêng cho high-risk exports không?
- Vendor hoặc device copies ngoài quyền kiểm soát được báo ra sao?
- SLO có làm đội ngũ skip kiểm tra DLP/approval không?

Không dùng SLO để biện minh bypass policy hoặc tuyên bố completion khi evidence thiếu.

### 35.2. Không lấy “số file export thành công” làm KPI tốt duy nhất

Một đội xuất ít hơn nhưng đúng report aggregate có thể an toàn và hiệu quả hơn đội sinh hàng nghìn raw CSV. Đo **unnecessary exports avoided, fields minimized, actual recipient scope và verified lifecycle** cùng utility.

## 36. Những sai lầm SaaS export thường gặp

1. **Cho rằng ai xem dữ liệu được thì ai cũng export bulk được.**
2. **Chỉ kiểm tra role, không kiểm tra tenant và record scope.**
3. **Tin tenantId do client tự khai.**
4. **Không kiểm tra job owner ở download endpoint.**
5. **Dùng tuần tự job ID làm quyền truy cập file.**
6. **Dùng SELECT * rồi mới bỏ email khỏi file cuối.**
7. **Không kiểm tra nested JSON fields.**
8. **Giao diện mask nhưng API trả raw.**
9. **Chia sẻ toàn bộ customer dataset khi chỉ cần aggregate.**
10. **Không xem khả năng suy luận từ nhóm rất nhỏ.**
11. **Cho rằng PII không có email nghĩa là anonymous.**
12. **Không phân loại attachments, metadata và ZIP entries.**
13. **Dùng PDF black box thay true redaction.**
14. **Không xử lý CSV formula injection.**
15. **Không giới hạn size/rate/concurrency của bulk jobs.**
16. **Cho rằng OAuth scope tự động tối thiểu hóa fields.**
17. **Service account có read-all tenants vô thời hạn.**
18. **API token được đặt trong URL hoặc logs.**
19. **Cho người dùng chỉ định arbitrary export destination.**
20. **Chỉ kiểm tra domain, bỏ qua recipient identity/purpose.**
21. **Cấp link trước khi content validation/DLP hoàn tất.**
22. **Tin HTTP 202 là export đã tạo xong.**
23. **Tin queue ACK là data đã được delivery.**
24. **Không recheck quyền sau job nằm queue lâu.**
25. **Không xác định snapshot/cursor semantics.**
26. **Offset pagination bỏ sót/lặp dữ liệu mà không đối soát.**
27. **Không kiểm tra schema drift từ SaaS vendor.**
28. **Sync API không truyền deletion/tombstone.**
29. **Replay dữ liệu đã xóa từ backup cũ.**
30. **Gọi signed URL hết hạn là file đã bị xóa.**
31. **Không ghi nhận file đã được tải về laptop.**
32. **Không kiểm soát staging object versions/replication.**
33. **Backup cả temp exports ngoài purpose.**
34. **Giữ file staging không có owner/TTL.**
35. **DLP chỉ cảnh báo sau khi file đã gửi.**
36. **DLP scanner tự lưu bản raw không có retention.**
37. **Coi encrypted archive không quét được là an toàn mặc định.**
38. **Không đánh giá region/subprocessors của SaaS B.**
39. **Tin cài connector nghĩa là mọi transfer được duyệt.**
40. **Không có data schedule và deletion/return contract.**
41. **Tin vendor nhận request là vendor đã xóa.**
42. **Không phân biệt generated, delivered và cleanup verified.**
43. **Ghi full CSV, email hoặc signed URL vào audit.**
44. **Giữ audit metadata vô thời hạn không có policy.**
45. **Không xử lý mục đích hết hạn hoặc user revoke.**
46. **Dùng một export endpoint cho DSAR/migration/report không tách quyền.**
47. **Không kiểm tra third-party data trong DSAR attachments.**
48. **Migration export bỏ qua hidden secrets hoặc thiếu completeness check.**
49. **Một chữ ký số trên file bị nhầm là bằng chứng data minimization.**
50. **Che UNKNOWN/PARTIAL bằng một status SUCCESS chung.**

## 37. Bài tập thực hành: thiết kế SaaS export theo purpose

**Đề bài:** Một doanh nghiệp đa tenant quản lý khách hàng bằng SaaS, cần xuất báo cáo tháng cho BI, trao đổi ticket với support vendor, đồng bộ incremental sang data warehouse và chuẩn bị migration. SaaS có UI, bulk API, webhook, object storage, email và managed cloud backup. Export hiện tại tạo full CSV chứa email/phone/notes, dùng shared link dài hạn và không có recipient inventory.

### Nhiệm vụ 1 — Phân loại use cases

Tách manual aggregate report, case-specific vendor transfer, scheduled incremental sync, data subject export và migration. Nêu vì sao không dùng cùng field set/quyền/retention cho tất cả.

### Nhiệm vụ 2 — Data inventory

Liệt kê source tables, fields, labels, file attachments, report metadata, temp artifact zones, download devices, vendor and backup copies. Gán owner cho từng nơi.

### Nhiệm vụ 3 — Scope contract

Thiết kế contract cho monthly report: purpose, allowed fields, verified tenant/facility scope, user role, recipient, destination, format, policy version, retention và verification method.

### Nhiệm vụ 4 — Quyền export

Thiết kế RBAC+ABAC, phân biệt view, export aggregate, sensitive bulk, approve, execute, download và audit. Viết negative test khi tenant A thử tải file của tenant B bằng job ID.

### Nhiệm vụ 5 — SQL projection

Viết query monthly aggregate không SELECT *, không raw email/phone/notes. Nêu giải pháp xử lý nhóm rất nhỏ và quyền row-level của requester.

### Nhiệm vụ 6 — CSV/XLSX/PDF safety

Thiết kế kiểm tra formula injection, hidden sheets, filename/metadata và PDF redaction. Dùng synthetic fixtures, không tạo payload lạm dụng trong production.

### Nhiệm vụ 7 — Bulk async state machine

Mô tả RECEIVED, APPROVAL_PENDING, GENERATING, VALIDATING, READY, ACCESS_GRANTED, DELIVERED, CLEANUP_PENDING, PARTIAL và EXPIRED. Chỉ rõ recheck ở các bước.

### Nhiệm vụ 8 — Pagination/snapshot

So sánh offset và keyset pagination khi source thay đổi. Đề xuất source snapshot/watermark, cursor binding, duplicate/missing checks và limitations khi SaaS không hỗ trợ consistent read.

### Nhiệm vụ 9 — Incremental sync

Viết pseudocode xử lý upsert/delete/tombstone, idempotency, out-of-order, cursor replay và permissions đổi giữa các kỳ.

### Nhiệm vụ 10 — SaaS-to-SaaS connector

Xác định OAuth scopes, token handling, recipient data schedule, region, subprocessors, training restrictions và contract change triggers.

### Nhiệm vụ 11 — Delivery

So sánh authenticated download với signed URL và API push. Giải thích tại sao revoke link không xóa file đã tải. Thiết kế destination allowlist chống SSRF.

### Nhiệm vụ 12 — Artifact lifecycle

Vẽ bản đồ file temp, object versions, multipart, scanner sample, cache, email, BI và backup. Thiết kế cleanup manifest, owner, TTL policy ref và per-copy evidence.

### Nhiệm vụ 13 — YAML policy

Viết policy cho approved monthly report: field allowlist, data class, recipient/region, quotas, validation/DLP, job recheck, delivery, audit và retention. Giải thích vì sao YAML không thay runtime enforcement.

### Nhiệm vụ 14 — Java/Spring Boot

Viết API nhận request (không client-driven fields/tenant), policy service, trusted worker, content validator, authenticated download và cleanup coordinator. Tách receipt khỏi completed state.

### Nhiệm vụ 15 — Data subject export

Thiết kế identity verification, record scope, third-party content exceptions, output format, delivery và audit phù hợp. Nêu vì sao không thể dùng admin full-export endpoint vô điều kiện.

### Nhiệm vụ 16 — Migration/termination

Thiết kế checklist inventory, scoped transfer, completeness/reconciliation, destination ACL, SaaS source decommission, contract return/delete và backups.

### Nhiệm vụ 17 — Incident runbook

Giả lập signed link chứa full emails đã bị chia sẻ. Viết containment, access investigation, recipient copies, risk assessment, remediation, evidence và preventive tests.

### Nhiệm vụ 18 — Test suite

Chọn ít nhất 25 tình huống từ ma trận 100 tests, bắt buộc gồm cross-tenant, schema drift, DLP, pagination mutation, role revoke, signed URL, vendor ACK, object versions, restore và audit secrets.

### Nhiệm vụ 19 — KPI và thông báo

Đề xuất KPI về unnecessary export reduction, raw field exposure, recipient coverage, cleanup backlog, anomalous downloads, source-deletion propagation và unknown copies. Viết thông báo nội bộ cho job **DELIVERED nhưng CLEANUP_PARTIAL**.

### Nhiệm vụ 20 — Thiết kế một phương án không export

Nếu lãnh đạo chỉ cần xem tháng này có bao nhiêu lịch hủy, so sánh dashboard view-only, parameterized aggregate API và tải CSV. Nêu khi nào **không tạo file** là phương án giảm rủi ro tốt hơn.

### Gợi ý nghiệm thu bài tập

- **Purpose** và approved recipient rõ ràng.
- **Tenant/record/field** được kiểm soát từ server, không tin client.
- **Aggregate/projection** trước materialization.
- **Format-specific safety** và pre-delivery DLP.
- **Async manifest** gắn source/field/policy/version và consistent read semantics.
- **Delivery != deletion**, link expiry != recipient copy cleanup.
- **Vendor/backup/object versions** có owner, policy và evidence.
- **UNKNOWN/PARTIAL** được báo trung thực, không bị gộp SUCCESS.

## 38. Checklist nghiệm thu SaaS export

### 38.1. Mục đích, quyền và phạm vi

- [ ] Mỗi export use case có purpose và business/data owner.
- [ ] Các hình thức UI, API, scheduled, connector, bulk, DSAR, migration được inventory.
- [ ] Requester được authentication và có permission export riêng.
- [ ] Tenant/record permissions được tính server-side.
- [ ] Field allowlist theo source schema và data classification.
- [ ] Không dùng SELECT * / full DTO để tạo file rồi mới giảm dữ liệu.
- [ ] Không tự xuất nested JSON hoặc trường mới sau schema change.
- [ ] Classification/PII/proxy/secret được review trước transfer.
- [ ] Recipient, purpose, format và destination gắn trong scope approval.
- [ ] High-risk export có step-up/independent approval khi chính sách đòi hỏi.
- [ ] Approval và auth được recheck trước query và delivery.
- [ ] Một role view không tự có bulk export rights.
- [ ] DSAR/portability và migration có workflow/quyền riêng.

### 38.2. Kỹ thuật tạo và bảo vệ file

- [ ] Source-side projection và row scope được enforce.
- [ ] Có quotas size, row count, jobs và rate.
- [ ] Bulk jobs có versioned manifest và idempotency.
- [ ] Pagination/snapshot/cursor semantics được xác định.
- [ ] Duplicates, missing records và completeness được đối soát khi cần.
- [ ] Output schema/content được validate theo allowed fields.
- [ ] CSV/Excel formula injection được kiểm thử.
- [ ] XLSX hidden data, PDF text layer, ZIP entries được kiểm tra.
- [ ] Unknown/uninspectable files không tự được coi an toàn.
- [ ] Có DLP pre-delivery gate khi risk yêu cầu.
- [ ] Artifact names/object keys không chứa raw identifiers.
- [ ] Staging lưu trong managed zone có quyền và mã hóa phù hợp.
- [ ] Không log token, signed link hoặc raw export files.
- [ ] Temporary files và incomplete multipart uploads có cleanup.
- [ ] Object versions, snapshots và replication có review.
- [ ] Backup restore không tái publish old export/jobs trái policy.

### 38.3. Delivery và recipient management

- [ ] Người nhận được xác minh và nằm trong approved registry.
- [ ] Không cho arbitrary unvalidated callback URL.
- [ ] OAuth/API token scopes được giới hạn và quản lý lifecycle.
- [ ] Signed URL có expiry và không thay quyền của recipient.
- [ ] Download endpoint chống IDOR/cross-tenant.
- [ ] Access granted, downloaded và recipient received được tách trạng thái.
- [ ] Có policy về local/client downloads và downstream sharing.
- [ ] Vendor/subprocessor/region thay đổi kích hoạt review.
- [ ] Bản copy ở SaaS B có retention, return/delete và evidence.
- [ ] Source correction/deletion được đánh giá downstream.
- [ ] Link revoked/expired không bị báo thành file đã xóa.

### 38.4. Audit, thử nghiệm và vận hành

- [ ] Audit ghi safe refs, policy/approval, scope, recipient và outcome.
- [ ] Không đính kèm full export làm audit evidence.
- [ ] Audit metadata có permission/retention riêng.
- [ ] Có trạng thái PARTIAL/UNKNOWN khi thiếu bằng chứng.
- [ ] Mỗi cleanup failure có owner, retry và escalation.
- [ ] Monitoring theo sensitive volume/recipient/anomaly phù hợp privacy.
- [ ] Contract tests chạy khi SaaS thêm fields hoặc thay API/schema.
- [ ] Test positive/negative về RBAC, ABAC và export IDOR.
- [ ] Test race condition khi quyền bị revoke giữa job.
- [ ] Test object versions, backup restore và data reappearance.
- [ ] Test egress payload thực sự tới destination được duyệt.
- [ ] Test dùng synthetic data, không nhân PII production vào CI.
- [ ] SLO tách time-to-approval, generation, delivery và cleanup.
- [ ] Người phụ trách QA chuyên môn/luật/hợp đồng review ở bước riêng.

**Ghi nhớ:** *SaaS export* là hành động **chuyển dữ liệu ra khỏi ranh giới quản lý thường xuyên của một dịch vụ**. Nó phải tuân thủ **purpose, classification, field/record minimization, export-specific RBAC/ABAC, recipient and destination control, pre-delivery validation/DLP, safe delivery, retention, audit và deletion evidence**. Thiết kế tốt **ưu tiên không xuất file khi view/aggregate đáp ứng mục đích**, chỉ tạo bản copy tối thiểu khi cần, ràng buộc job với manifest/version, và không đánh đồng **job accepted, file generated, link granted, recipient received, cleanup verified**. Với client downloads, vendor, object versions và backups, phải công bố đúng phạm vi đã xác minh và giữ **PARTIAL/UNKNOWN** ở nơi chưa có bằng chứng.
