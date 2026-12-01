# Cloud label/tag: gắn nhãn dữ liệu và tài nguyên cloud/SaaS để thực thi chính sách đúng phạm vi

**Cloud label/tag** là phương pháp gắn **metadata có cấu trúc** cho tài nguyên cloud, dataset, hồ sơ, tệp, workspace hoặc đối tượng SaaS nhằm biểu thị **mức nhạy cảm, mục đích xử lý, owner, môi trường, tenant, chính sách retention, trạng thái chia sẻ và vòng đời**. Nhãn giúp tìm kiếm, kiểm kê, đối soát, định tuyến xử lý và xây chính sách phân quyền/tối thiểu hóa. Tuy nhiên, **tag không mặc nhiên là biện pháp thực thi bảo mật**: sự có mặt của `classification=restricted` không tự mã hóa dữ liệu, cấm tải file hoặc xóa bản sao khi hết purpose.

Bài thuộc chương **Cloud và SaaS** của dịch vụ `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`. Phạm vi module là **thiết kế chính sách phân loại và tối thiểu hóa dữ liệu** từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và chia sẻ; áp dụng **masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong suốt vòng đời**. Cloud label/tag là **lớp metadata kết nối quyết định quản trị với các PEP thực sự**, đặc biệt khi dữ liệu nằm ở nhiều cloud account, region, SaaS workspace, object bucket, database và backup.

> **Nguyên tắc trung tâm:** Gắn đúng nhãn là bước bắt đầu; phải kiểm chứng **nhãn có đáng tin, đúng cấp độ đối tượng, được kế thừa/cập nhật hợp lý và được chính sách thực thi ở mọi đường đọc–ghi–chia sẻ–xuất–lưu–xóa**. Không dùng nhãn do user tự khai để nâng quyền, không đặt PII hoặc secret vào giá trị tag.

**Sau bài học**, người học có thể thiết kế taxonomy/key-value schema; phân biệt resource tag, data classification label và policy binding; xây ma trận subject–resource–purpose–action; quyết định nhãn cần có ở bucket/object/file/record; quản trị provenance, confidence, inheritance, override, lifecycle, cross-account/region và SaaS; áp policy-as-code/ABAC bằng PEP có thực; xử lý missing tag, drift, retention, deletion, backup/restore; xây audit, metrics, negative tests và một bài thực hành kiến trúc.

**Phạm vi của ví dụ:** Các YAML, JSON, SQL, Java, sơ đồ và tên dịch vụ mang tính **thiết kế minh họa**, không phải cấu hình có hiệu lực mặc định trên AWS, Azure, Google Cloud, Kubernetes hoặc mọi SaaS. Cơ chế tag hỗ trợ search, IAM conditions, encryption, deletion, retention, propagation và enforcement khác nhau theo loại tài nguyên, phiên bản sản phẩm và cấu hình. Khi triển khai phải xác minh API/tài liệu chính thức của provider đang dùng và luật/hợp đồng áp dụng; không giả định mọi vùng, tenant hay loại dữ liệu đều được phép xử lý như nhau.

## 1. Vì sao cloud label/tag là thành phần của data protection?

Một ứng dụng bán hàng có thể dùng cơ sở dữ liệu giao dịch ở cloud A, object storage chứa invoice, SaaS helpdesk lưu ticket, data warehouse cho analytics, SIEM cho logs và cross-region backups. Nếu mỗi hệ thống chỉ đặt tên tự do như `prod-final` hoặc `customer-files`, người quản trị khó trả lời:

- Tài sản nào chứa **PII, dữ liệu tài chính, secret hoặc dữ liệu công khai**?
- Ai là **business owner/data steward**, ai phê duyệt purpose/recipient?
- Dataset nào chỉ được dùng để **fulfillment**, không được chuyển sang analytics/test?
- Replica và export nào cần **hạn chế truy cập, masking, encryption và retention**?
- Bucket nào được phép chia sẻ đối tác? Object nào chứa hỗn hợp mức nhạy cảm?
- Tài sản nào chưa có nhãn, bị **gắn nhầm nhãn thấp**, hoặc đã đổi schema nhưng chưa review?
- Đường copy sang region khác có mang theo nhãn và policy cần thiết không?
- Các bản sao nào đã hết purpose nhưng vẫn tồn tại vì owner đã chuyển nhóm?
- Khi một khách được xóa contact hợp lệ, nhãn nào giúp **định tuyến workflow tới copy đúng**?

Cloud label/tag giúp tạo **ngôn ngữ metadata chung**, nhưng không thể thay **data inventory, content discovery, ownership, purpose registry và enforcement**. Một bucket `Public` có thể chứa object Restricted: nếu chỉ nhìn bucket tag, kết luận sẽ sai.

## 2. Thuật ngữ: label, tag, annotation, classification và policy

| Thuật ngữ | Nội dung đại diện | Ví dụ | Không tự bảo đảm |
| --- | --- | --- | --- |
| **Resource tag/label** | Metadata của tài nguyên cloud. | `environment=production`, `owner=payments`. | Bảo vệ nội dung từng record. |
| **Data classification label** | Mức nhạy cảm của dữ liệu/field/document. | `sensitivity=restricted`. | Provider đã bật encryption hoặc field masking. |
| **Purpose label** | Mục đích được duyệt để xử lý. | `purpose=order-fulfillment`. | Một actor hiện tại thật sự được phép truy cập. |
| **Data category** | Loại nội dung cần bảo vệ. | `category=personal-contact`. | Mọi field trong dataset cùng loại. |
| **Retention policy reference** | Liên kết với quyết định giữ/xóa. | `retention_ref=shipping-contact-v3`. | Lifecycle rule đã chạy hoặc không có legal hold. |
| **Ownership label** | Nhóm/người chịu trách nhiệm. | `data_owner_ref=commerce-ops`. | Owner vẫn active và có thẩm quyền. |
| **Security control label** | Chỉ định control cần áp. | `encryption_required=true`. | Encryption thực sự đã bật. |
| **Cloud-native label/tag** | Key/value hoặc metadata theo sản phẩm. | Tag của VM/bucket, metadata của object. | API đồng nhất giữa các provider. |
| **Kubernetes label** | Metadata dùng chọn/nhóm đối tượng theo selector. | `app=checkout`. | Confidentiality hoặc isolation theo tenant. |
| **Kubernetes annotation** | Metadata giàu nội dung hơn, không dành cho selector. | Policy ref hoặc checksum deployment. | Nơi an toàn để lưu secret/PII. |
| **SaaS classification tag** | Metadata của file/ticket/workspace/case. | `document_label=confidential`. | Bảo vệ mọi bản export/sync hoặc quyền đối tác. |
| **Policy/guardrail** | Quy tắc quyết định/hành động dựa trên context. | “Restricted không được public-share.” | Có enforcement nếu thiếu PEP. |

**Từ “tag” thường bị dùng cho cả annotation nghiệp vụ và IAM ABAC attribute**. Cần ghi rõ **đối tượng, nguồn tin cậy, phạm vi, nơi thực thi và giới hạn**. Không coi một ô metadata tự do do người dùng sửa là authoritative classification.

## 3. Tag là metadata, không phải bản thân dữ liệu hay quyền

Tầng bảo vệ nên được nhìn như một chuỗi:

```mermaid
flowchart TD
    S["Source record / document / resource"] --> D["Discovery + classification"]
    D --> L["Trusted label decision + provenance"]
    L --> CAT[("Data catalog / asset inventory")]
    CAT --> POL["Policy / purpose / retention registry"]
    CTX["Verified actor + tenant + action + purpose"] --> DEC["PDP decision"]
    POL --> DEC
    DEC --> PEP["PEP: API, IAM, DLP, export gateway, lifecycle"]
    PEP --> RES["Actual read / write / share / copy / delete"]
    RES --> AUD[("Scoped audit + verification")]
    AUD --> RECON["Drift and stale-label reconciliation"]
    RECON --> CAT
```

- **Discovery** xác định dữ liệu tồn tại và có thể nhạy cảm đến mức nào.
- **Label decision** lưu classification và **nguồn chứng cứ/phiên bản**.
- **Data catalog** liên kết object, tenant, owner, purpose và data map.
- **Policy Decision Point (PDP)** xét ngữ cảnh và trả permit/deny/review cùng nghĩa vụ.
- **Policy Enforcement Point (PEP)** thực sự chặn/quy định ở API, storage, query, sharing, IAM hoặc deletion.
- **Audit/reconciliation** đối chiếu trạng thái thực, vì tag có thể bị thiếu, sửa hoặc drift.

**Quan trọng:** Việc chỉ tạo tag `encryption_required=true` không làm storage tự được mã hóa theo khóa bắt buộc. Cần kiểm **effective encryption state, key grants, đường đọc plaintext và restore path**, không chỉ nhìn tag.

## 4. Chọn mức gắn nhãn: organization, account, resource, object, record hay field?

| Mức | Dùng khi nào | Rủi ro |
| --- | --- | --- |
| **Organization/account/project** | Quy tắc mặc định, owner, environment, geography. | Không mô tả chính xác dữ liệu trong từng object/field. |
| **Subscription/resource group/namespace** | Nhóm tài nguyên cùng mục đích/vòng đời. | Mixed workloads có classification khác nhau. |
| **Bucket/database/index/dataset** | Kiểm quyền, encryption, retention cho nhóm dữ liệu. | Bucket có object Restricted và Public trộn lẫn. |
| **Object/file/document** | PDF/CSV/Office export, attachments, SaaS documents. | Object version hoặc nội dung đổi mà label không đổi. |
| **Table/partition/column** | Dữ liệu có cấu trúc, field-purpose/retention. | Tag table “Internal” che cột phone/secret Restricted. |
| **Record** | Record-level access/retention/tenant scope. | Nhiều metadata entries, chi phí, bảo đảm consistency. |
| **Field** | Masking, field minimization, disclosure policy. | Cloud resource tags thường không hỗ trợ native field-level. |
| **Derived output/backup copy** | Export/warehouse/index/replica/DR snapshot. | Nhãn nguồn không tự lan hoặc version bị lệch. |

### Quy tắc chọn granularity

Gắn nhãn ở **cấp đủ mịn để hành động bảo mật thật sự đúng**, không phải cấp dễ đặt nhất. Với bảng `orders` chứa `amount_minor`, `delivery_phone` và `invoice_ref`, tagging chỉ ở database `classification=internal` dễ gây hạ thấp bảo vệ cho phone. Có thể cần **column classification trong data catalog**, DTO/field projection và target storage tách biệt.

Ngược lại, không cần copy **tên, email hoặc mã định danh người thật** vào hàng triệu resource tags để phân biệt user: điều đó tạo data leak và chi phí không đáng. Sử dụng **opaque refs** có owner/tenant resolution trong hệ thống được phân quyền.

## 5. Thiết kế taxonomy và mức nhạy cảm

Một taxonomy dễ kiểm toán nên có **giá trị hữu hạn (controlled vocabulary)**, được quản lý theo version và không phụ thuộc vào cách viết tự do.

| Nhãn minh họa | Mục đích | Ví dụ |
| --- | --- | --- |
| `PUBLIC` | Dữ liệu được duyệt công bố rộng. | Tài liệu marketing đã review. |
| `INTERNAL` | Dùng nội bộ, chưa có nội dung nhạy cảm đặc biệt theo review. | Deployment notes không có secret. |
| `CONFIDENTIAL` | Dữ liệu nghiệp vụ hoặc liên kết cá nhân cần kiểm quyền. | Analytics internal có account refs. |
| `RESTRICTED` | Thông tin nhạy cảm cao hoặc ảnh hưởng lớn nếu lộ. | Raw contact export, credential-related events. |

Đây là **taxonomy minh họa**; doanh nghiệp có thể dùng các cấp và quy tắc khác. Mức `PUBLIC` không phải nhãn mặc định cho tài nguyên không có metadata. **Unknown/Unclassified là trạng thái thiếu chứng cứ**, không phải mức thấp nhất.

### Độc lập các chiều nhãn

Không ép toàn bộ ý nghĩa vào một chuỗi như `restricted-prod-eu-finance-7y`. Tách:

- `sensitivity`: mức nhạy cảm.
- `data_category`: loại dữ liệu.
- `purpose_ref`: mục đích đã duyệt.
- `owner_ref`: business/data owner.
- `environment`: production/staging/dev.
- `tenant_scope_ref`: phạm vi khách/tenant.
- `retention_policy_ref`: chính sách giữ.
- `geo_policy_ref`: region/residency restrictions.
- `sharing_policy_ref`: external/internal allowlist.
- `schema_version`/`decision_ref`: liên kết provenance.
- `review_state`: approved, pending, disputed, expired.
- `control_profile_ref`: tập nghĩa vụ IAM/masking/encryption/logging.

**Tách label cho phép một tài sản “Restricted, Purpose=Fulfillment, Region=A, Retention=X”**, thay vì chỉ có một nhãn “Restricted” mà không biết nó còn được dùng vào đâu.

## 6. Naming conventions: tránh nhãn khó kiểm tra và rò thông tin

Quy ước nên nêu rõ **key namespace, giá trị cho phép, casing, version, độ dài, bắt buộc/tùy chọn, nguồn quản lý và khả năng đổi nhãn**.

### Ví dụ registry logic

```yaml
label_schema:
  schema_id: governed_cloud_labels_v3
  default_for_missing_sensitivity: REVIEW_REQUIRED
  managed_namespace: governance.example
  required_keys:
    - governance.example/data-owner-ref
    - governance.example/sensitivity
    - governance.example/purpose-ref
    - governance.example/retention-ref
    - governance.example/environment
  enums:
    governance.example/sensitivity:
      - PUBLIC
      - INTERNAL
      - CONFIDENTIAL
      - RESTRICTED
    governance.example/environment:
      - production
      - staging
      - development
  forbidden_in_values:
    - raw_personal_identifiers
    - credentials_or_api_tokens
    - free_text_customer_notes
  changes:
    classification_downgrade: REQUIRE_SEPARATE_APPROVAL
    purpose_change: REQUIRE_REVIEW_AND_RECLASSIFICATION
    controlled_by: trusted_governance_workflow
```

**Đây là schema logic**, không phải khai báo tag hợp lệ y nguyên cho mọi provider. Một số nền tảng giới hạn ký tự, key/value size, số tag, namespace hoặc hỗ trợ key này ở resource type này nhưng không ở loại khác. Cần adapter/mapping riêng để không biến validation lỗi thành việc bỏ qua nhãn.

### Không đặt PII trong giá trị tag

Tránh:

```text
owner=jane.doe@example.org
customer_email=customer@example.org
invoice_number=INV-REAL-2026-...
access_token=eyJ...
incident_notes=khach-hang-...
```

Ưu tiên:

```text
owner_ref=team-commerce-data
tenant_scope_ref=tenant-scope-opaque
purpose_ref=fulfillment-v2
classification_ref=restricted-v3
retention_ref=shipping-contact-schedule-v2
```

**Opaque refs vẫn có thể liên kết tới người hoặc nghiệp vụ**, cần ACL/retention cho metadata. Không dùng plain hash của số điện thoại/email như một “tag ẩn danh” nếu hash vẫn có thể đoán hoặc tái liên kết.

## 7. Ai được phép tạo, sửa và hạ nhãn?

Một thiết kế an toàn tách **tự động phát hiện**, **gợi ý nhãn**, **phê duyệt** và **áp dụng**:

| Actor | Có thể làm | Không nên mặc định |
| --- | --- | --- |
| Data owner/steward | Xác nhận category, purpose, retention và classification theo thẩm quyền. | Bỏ qua reviewer độc lập khi hạ mức nhạy cảm quan trọng. |
| Discovery/scanner | Đề xuất classification và evidence metadata. | Hạ nhãn production tự động chỉ vì lần scan mới không phát hiện. |
| Cloud provisioning pipeline | Gắn mandatory resource tags từ approved manifest. | Chọn `PUBLIC` hoặc bỏ key khi validation lỗi. |
| Resource owner | Cập nhật business metadata trong phạm vi được duyệt. | Sửa authoritative sensitivity/hold để tự mở export. |
| Security/governance reviewer | Review exceptions, downgrade và drift. | Có quyền đọc raw PII vô hạn chỉ để xem nhãn. |
| SaaS user | Gắn business tags/ticket category theo workflow. | Tự xóa retention restriction hoặc security classification. |
| Platform admin | Vận hành hạ tầng và repair metadata. | Tự sửa classification rồi tự phê duyệt public sharing. |
| Policy engine | Đọc nhãn đáng tin, quyết định và áp obligations. | Tin mọi user-supplied metadata hoặc header. |

### Đường nâng/hạ nhãn không đối xứng

- **Nâng sensitivity** khi có finding tin cậy có thể cần **containment khẩn** trước khi review chi tiết.
- **Hạ sensitivity** mở rộng khả năng truy cập và chia sẻ, nên thường đòi **evidence nội dung, approval có thẩm quyền, version và hậu kiểm**.
- Cả hai phải tính **downstream copies**: hạ nhãn source không tự cho phép mọi export cũ thành public; tăng nhãn cần đánh giá các bản copy hiện có.
- Khi classification đang tranh chấp/unknown, chọn **review/restricted default** theo policy, không tự hạ xuống Public để pipeline đi tiếp.

## 8. Provenance, confidence và integrity của nhãn

Một object có thể được gắn `sensitivity=restricted` bởi scanner, bởi user, từ manifest hoặc bởi hệ thống nhập dữ liệu. Độ tin cậy khác nhau:

| Nguồn label | Mạnh ở điểm nào | Giới hạn |
| --- | --- | --- |
| **Business owner approval** | Hiểu purpose và dữ liệu nghiệp vụ. | Có thể thiếu phát hiện nội dung mới/ẩn. |
| **DLP/content scanning** | Nhận dạng mẫu dữ liệu rộng. | False positive/negative, mã hóa/OCR/unsupported files. |
| **Schema/data contract** | Rõ field categories và producer intent. | Schema drift hoặc raw nested/free text chưa được kiểm. |
| **Inherited label** | Bảo vệ copy dẫn xuất theo nguồn. | Có thể over/under classify nếu output biến đổi. |
| **Client-provided tag** | Thuận tiện phân nhóm UI. | **Untrusted** cho quyết định bảo mật. |
| **Infrastructure provisioning** | Bảo đảm resource mới có owner/environment. | Không chứng minh nội dung thực tế bên trong. |

### Label decision nên gắn metadata gì?

```json
{
  "asset_ref": "cloud_object_demo_041",
  "asset_version_ref": "v7",
  "classification": "RESTRICTED",
  "data_categories": ["PERSONAL_CONTACT"],
  "purpose_ref": "ORDER_FULFILLMENT",
  "decision_ref": "classification_demo_112",
  "source": "DATA_OWNER_REVIEWED_SCANNER_EVIDENCE",
  "evidence_ref": "restricted_scan_report_demo_14",
  "schema_version": 3,
  "decision_time": "2026-11-30T10:15:00Z",
  "approval_state": "APPROVED",
  "raw_pii_in_label": false
}
```

**Không coi một số `confidence=0.97` là bằng chứng tuyệt đối**; độ tin cậy của detector cần calibration theo loại dữ liệu. Tag nhỏ trên object thường **không đủ chỗ cho toàn bộ provenance**: đặt ref ngắn và lưu decision evidence trong registry bảo vệ, có audit/retention riêng.

## 9. Tags và phân quyền theo thuộc tính (ABAC)

ABAC xét các thuộc tính **subject + resource + action + environment/context**, có thể sử dụng tags khi provider hỗ trợ. Ví dụ logic:

> Principal thuộc Security có incident assignment được duyệt, có purpose `SECURITY_INVESTIGATION`, chỉ xem asset `CONFIDENTIAL` hoặc `RESTRICTED` qua approved review channel; không tự có quyền `EXPORT_RAW`. Người ở Support chỉ được xem projected contact hints cho assigned ticket, không được download toàn bộ customer archive.

### Ma trận tối giản

| Action | Dữ liệu | Conditions | Kết quả |
| --- | --- | --- | --- |
| `LIST_METADATA` | Internal/Confidential | Team có nhiệm vụ, tenant-bound. | Permit với metadata projection. |
| `VIEW_MASKED` | Restricted contact | Assigned ticket, tenant/record match. | Permit với server-side masking. |
| `VIEW_RAW` | Restricted contact | Purpose và JIT approval thực sự, scope hẹp. | Chỉ exceptional workflow. |
| `EXPORT_AGGREGATE` | Sales report | Small-group reidentification review, destination allowlist. | Permit có obligations. |
| `EXPORT_RAW` | Restricted records | Không có riêng export grant/approval. | Deny. |
| `PUBLIC_SHARE` | Restricted | Không có approved downgrade/public release. | Deny. |
| `CHANGE_SECURITY_LABEL` | Authoritative label | Resource owner thường, không có role governance. | Deny. |
| `DELETE_BACKUP` | Retained/held recovery point | Recovery chain/hold không được review. | Deny/review. |

**Một tag `classification=RESTRICTED` không tự áp ABAC**. Phải xác định IAM engine có **hỗ trợ resource type + condition key + caller context** hay không. Nếu không, dùng API gateway, storage policies, service-side authorization, separate indexes, data views hoặc DLP/SAAS controls đủ mạnh. Không giả định gắn tag là tất cả read routes bị chặn.

## 10. Tags không nên là nguồn duy nhất để quyết định quyền

Có thể gặp **tag tampering**: caller có quyền sửa resource tag từ Restricted xuống Public rồi gọi public-share. Nếu chính tag mà caller sửa được dùng để cấp quyền, hệ thống trở thành **“self-authorization”**.

### Defense in depth

1. Authoritative classification nằm ở **trusted registry hoặc signed/versioned decision**.
2. Người dùng thông thường chỉ được sửa tag nghiệp vụ đã phân quyền; **security tag changes** đi qua workflow có approval.
3. IAM/PEP kiểm quyền đổi tag và quyền action là **hai kiểm tra độc lập**.
4. Trước export/share/restore, PEP kiểm **current trusted classification**, không tin HTTP header hoặc client-supplied tags.
5. Áp **deny-by-default** khi nhãn thiếu, stale, không có owner, hoặc không thể ràng buộc resource/version.
6. Ghi audit về label changes, provenance, decision và downstream obligations.
7. Dùng monitoring tìm thay đổi nguy hiểm: downgrade, removed tags, new public ACL, wildcard role hoặc region drift.
8. Kiểm các đường bypass: console, CLI, API, backup restore, service identities, third-party integrations.

**Deny-by-default không có nghĩa tự xóa hoặc khóa toàn bộ sản xuất khi metadata lỗi**. Cần policy **theo action và rủi ro**: có thể chặn share/export raw, mở queue review, tiếp tục xử lý cần thiết có guard được duyệt; không mặc định ALLOW_ALL vì không đọc được registry.

## 11. Tag inheritance và propagation: bản sao có thể không giống nguồn

Một số hệ thống cho phép inheritance ở resource hierarchy, số khác không hỗ trợ hoặc có trường hợp không copy nhãn khi chuyển loại dữ liệu.

| Chuyển đổi | Câu hỏi phải trả lời |
| --- | --- |
| Project → bucket | Bucket có kế thừa owner/environment/geo-policy hay không, hay chỉ theo provisioning? |
| Bucket → object | Object có classification riêng hay policy chỉ ở bucket? |
| DB table → export CSV | File có được scan lại, gắn field/category/purpose/recipient/version? |
| SaaS ticket → attachment | Attachment có kế thừa nhãn ticket và thực sự được DLP bảo vệ? |
| Cloud object A → B cross-region | Tag, ACL, retention, encryption và resource identity có được chuyển đủ? |
| Primary DB → warehouse | Schema tag/column sensitivity có còn đúng sau ETL/joins? |
| Source doc → OCR/preview/vector | Derived snippets/chunks có cần classification tối thiểu bằng source? |
| Data source → logs/trace | Producer có vô tình ghi raw Restricted field vào telemetry không? |
| Backup → restored instance | Current access/retention/deletion state có được áp trước serving? |

### Nguyên tắc propagation

- Khi **copy raw nội dung**, đích không được tự hạ mức bảo vệ chỉ vì là test/archive hoặc đổi provider.
- Khi **aggregate/redact đúng cách**, có thể đề xuất classification khác nhưng phải **xem nguy cơ tái nhận diện và approval**, không hạ máy móc.
- Với **mixed dataset**, container-level label chỉ là **mức sàn bảo vệ**; field/record cần enforce riêng nếu có lifecycle khác.
- Ghi **source refs, transform version, asset version, classification evidence**.
- Khi nhãn nguồn tăng, chạy **impact analysis** tới copies/exports/partitions; những nơi không tự cập nhật phải có workflow.
- Khi nhãn nguồn giảm, kiểm **retention/hold/legal obligations và copy-specific exceptions** trước khi mở quyền ở B.

**Không giả định tag copy có cùng nghĩa tại provider đích**. Một key/value có thể chỉ là metadata ở dịch vụ A nhưng được IAM condition sử dụng ở dịch vụ B, hoặc ngược lại.

## 12. Cloud provider: những tính năng cùng tên nhưng khác ý nghĩa

Ở mức ý niệm:

| Hệ sinh thái | Thường gặp | Giới hạn cần xác minh |
| --- | --- | --- |
| **AWS** | Resource tags, IAM ABAC conditions trên các dịch vụ hỗ trợ, object metadata/tags, backup tags. | Không phải mọi API/resource type đều hỗ trợ cùng tag condition keys, copy/restore tag semantics. |
| **Microsoft Azure** | Resource tags cho governance/cost, Azure Policy/RBAC/ABAC trong các trường hợp được hỗ trợ; các giải pháp data classification riêng. | Azure resource tag không tự là nhãn nhạy cảm cấp field hay quyền storage data-plane. |
| **Google Cloud** | Resource labels, resource-manager tags/policies, data catalog/classification capabilities theo sản phẩm. | Labels và organization tags không đồng nhất; IAM Conditions không mặc định hiểu mọi loại label/tài nguyên. |
| **Kubernetes** | Labels/selectors, annotations, admission controllers, RBAC/network policy. | Labels không tự mã hóa Secrets hay hạn chế đọc logs/volumes. |
| **SaaS collaboration/helpdesk/CRM** | Document label, sensitivity category, ticket tags, DLP/retention workflows tùy dịch vụ. | Custom business tags không tự tạo tenant isolation, encryption hoặc ngăn API exports. |

**Không dùng cú pháp hoặc permission do một provider hỗ trợ để khẳng định cloud khác làm tương tự.** Cần ma trận capability theo **resource kind, read/write/share/export/delete, principal, tag mutability, audit, label propagation và pricing/limits** trước khi triển khai.

## 13. Mapping từ schema quản trị sang tag provider

Nhiều cloud có **giới hạn keys/số tag/kích thước/format**. Vì vậy kiến trúc thực tế thường có:

1. **Authoritative catalog schema** lưu đầy đủ purpose, category, field/record-level data classification, decision/provenance, hold và data lineage.
2. **Provider-specific tag adapter** gắn một tập nhỏ tag có ý nghĩa tới resource.
3. **Policy binding registry** xác định action/PEP nào thật sự dùng từng thuộc tính.
4. **Inventory scanner** thu thực trạng cloud và tìm missing/invalid/extra tags.
5. **Reconciliation** phát hiện drift giữa authoritative catalog và cloud metadata.
6. **Escalation workflow** khi provider không hỗ trợ tag, không đủ slot hoặc resource type không áp policy như mong đợi.

### Mẫu mapping logic

```yaml
provider_tag_mapping:
  schema_version: 3
  authoritative_registry_ref: governed_data_catalog
  resource_kind: object_storage_bucket
  logical_to_provider:
    data_owner_ref: governance_owner
    environment: environment
    sensitivity: data_classification
    purpose_ref: purpose_policy
    retention_policy_ref: retention_policy
  unsupported_granularity:
    - record_field_classification
    - per_subject_deletion_state
  unsupported_handling:
    strategy: REFER_TO_CATALOG_AND_ENFORCE_AT_DATA_API
  validation:
    unknown_classification: RESTRICTED_REVIEW
    uncontrolled_mutation: REVERT_AND_ESCALATE
    tag_write_error: DO_NOT_SILENTLY_SKIP_SECURITY_CONTROLS
```

**Đây không phải provider-specific IaC syntax.** Một resource có tag `retention_policy=shipping-contact-v2` vẫn cần lifecycle configuration, owner approval, exception/hold semantics và verification thực tế; không thể tự xóa bucket dựa vào tag.

## 14. Cloud/SaaS labeling workflow: từ tài nguyên mới tới thay đổi classification

Một resource hoặc dataset không nên “sinh ra trước, bổ sung bảo mật sau” nếu có khả năng nhận dữ liệu Restricted.

```mermaid
flowchart TD
    NEW["Create / import / transform asset"] --> IDENT["Verify asset identity, tenant, owner, purpose"]
    IDENT --> CLASS["Classify data/field or mark REVIEW_REQUIRED"]
    CLASS --> VERIFY{"Evidence sufficient?"}
    VERIFY -- "No" --> QUAR["Quarantine sensitive actions; review"]
    VERIFY -- "Yes" --> LABEL["Record versioned label decision"]
    LABEL --> MAP["Provider tag adapter + catalog binding"]
    MAP --> PEP["IAM / API / DLP / encryption / retention PEP"]
    PEP --> POST["Post-provision effective control verification"]
    POST --> DRIFT["Inventory scan + classification drift monitor"]
    DRIFT --> CHANGE{"Copy, export, schema or policy change?"}
    CHANGE -- "Yes" --> CLASS
    CHANGE -- "No" --> LIFE["Retention/hold/deletion monitoring"]
    QUAR --> CLASS
```

**Điểm cần lưu ý:** Không nên chờ quét nội dung hoàn tất rồi mới có policy mặc định. Tài sản mới/không biết nhãn có thể được **tạo ở vùng riêng, không public-share, không raw export và có owner chịu trách nhiệm** trong thời gian chờ phân loại; các hành động cần thiết để ứng dụng vận hành vẫn phải theo degraded policy được duyệt.

### Ví dụ trạng thái tài sản

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| `UNREGISTERED` | Resource chưa có trong catalog. | Inventory/onboard, không coi Public. |
| `CLASSIFICATION_PENDING` | Chưa có kết quả/owner review. | Restrict high-risk sharing và export. |
| `LABELED_PROVISIONAL` | Scanner gợi ý nhưng chưa approved. | Giới hạn quyền, lưu evidence. |
| `APPROVED_VERSIONED` | Nhãn đã được data owner/governance duyệt. | Bind policy và verify control state. |
| `DRIFT_DETECTED` | Provider tag khác trusted registry. | Reconcile, kiểm quyền/incident. |
| `DOWNGRADE_PENDING` | Có yêu cầu hạ nhãn chưa được duyệt. | Giữ protection hiện hành. |
| `EXCEPTION_ACTIVE` | Sai lệch có quyết định, scope và expiry rõ. | Theo dõi và hậu kiểm. |
| `RETENTION_OR_HOLD_REVIEW` | Thay lifecycle hoặc có giữ theo nghĩa vụ. | Không auto-delete theo tag không đủ căn cứ. |
| `DECOMMISSIONED_VERIFIED` | Resource đã xử lý theo disposition plan. | Ghi verification và các bản lịch sử còn hợp lệ. |

## 15. Infrastructure as Code: tag ngay trong provisioning nhưng không dừng ở đó

Infrastructure as Code (IaC) hữu ích vì **nguồn khai báo được version-control và review**; tuy nhiên IaC không tự biết dữ liệu được ghi vào storage sau deployment có chứa PII hay secret.

### Ví dụ Terraform mang tính cấu trúc

```hcl
variable "approved_environment" {
  type = string
}

variable "approved_owner_ref" {
  type = string
}

variable "approved_sensitivity" {
  type = string
}

locals {
  governed_tags = {
    environment         = var.approved_environment
    data_owner_ref      = var.approved_owner_ref
    data_classification = var.approved_sensitivity
    purpose_policy      = "commerce-fulfillment-v2"
    retention_policy    = "records-governed-v3"
  }
}

# Pseudocode only: provider-specific resource attributes and tag
# support must be validated independently before use.
# resource "<provider>_<resource_type>" "example" {
#   tags = local.governed_tags
# }
```

Đừng dùng `var.approved_sensitivity` do bất kỳ deployer nhập tự do để tự quyết classification. Với production, pipeline phải lấy **approved manifest** hoặc validate với authoritative registry/approver, ký/giữ provenance nếu cần và chặn hạ nhãn không có quyền.

### Chỗ IaC không đủ

- Tài nguyên tạo bằng console/CLI/API ngoài pipeline.
- Dataset mới nhập vào một bucket cũ.
- Object, document version hoặc field thay đổi sau deployment.
- Copy/restore từ provider khác không mang tag đúng.
- User có quyền sửa tag ở runtime.
- SaaS nơi tag được gắn vào document/ticket thay vì infrastructure.
- Hoạt động xóa/retention phụ thuộc record/field/hold, không chỉ bucket.

**Giải pháp:** IaC + admission/organization policy + inventory scan + content classification + data API PEP + drift remediation, theo khả năng provider.

## 16. Admission guardrails và policy engine

Admission control có thể từ chối **tạo resource mới** nếu thiếu owner, environment, classification ref hoặc đích lưu không được phép. Nhưng rule “bắt buộc có tag” chỉ kiểm metadata, **không chứng minh nhãn đúng với nội dung**.

### Ví dụ logic chính sách

```text
CREATE_DATA_RESOURCE(request):
    asset = verify_identity_and_resource_scope(request)
    metadata = trusted_manifest_for(asset)
    if metadata is absent:
        DENY_OR_QUARANTINE according to approved action policy
    if classification not in APPROVED_ENUM:
        DENY
    if destination not permitted by geo_policy(metadata, tenant, purpose):
        DENY
    if caller can change authoritative security tags without approval:
        DENY
    PROVISION_PRIVATE_DEFAULTS
    APPLY_ENCRYPTION_AND_RETENTION_CONTROLS
    VERIFY_POST_CREATE_EFFECTIVE_STATE
    REGISTER_ASSET_AND_OWNER
```

### Thiếu tag thì làm gì?

| Hành động | Cách xử lý đề xuất |
| --- | --- |
| Tạo bucket mới có thể nhận PII. | Chặn hoặc tạo dưới restricted policy khi có owner/runbook và kiểm soát được. |
| Public-share object chưa phân loại. | Deny và yêu cầu review. |
| Ghi log operational tối thiểu vào protected service. | Theo degraded policy đã duyệt, không cho raw PII. |
| Thực hiện xóa retention đã được phê duyệt. | Không tự bỏ qua quyết định xóa chỉ vì tag trên resource thiếu; dùng authoritative ledger và approval. |
| Khôi phục DR khi catalog không hoạt động. | Chạy break-glass/degraded recovery có giới hạn và restore gates đã thiết kế, không ALLOW_ALL. |
| Đưa file lên SaaS từ user. | Quarantine/share-restricted cho tới khi kiểm nhãn và content phù hợp. |

**Fail secure khác fail-stop toàn bộ hệ thống**. Cần chính sách theo action, mức rủi ro và khả năng duy trì nghiệp vụ; quyền xuất/public-share raw có thể bị chặn, trong khi xử lý tối thiểu cần cho chức năng thiết yếu được bảo vệ theo kịch bản được phê duyệt.

## 17. Kubernetes labels: selector không phải security boundary

Kubernetes labels thường dùng cho selection, rollout, grouping, routing và automation. Ví dụ metadata:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-safe-config-demo
  namespace: commerce-prod
  labels:
    app.kubernetes.io/name: checkout
    governance.example/environment: production
    governance.example/data-classification: confidential
    governance.example/owner-ref: team-commerce
data:
  sample_non_secret_setting: enabled
```

**Chỉ là ví dụ manifest không chứa secret**. Label không thay resource RBAC, namespace isolation, NetworkPolicy, Secret encryption, admission control hoặc container/volume permissions. Một actor có quyền sửa label có thể ảnh hưởng selector/routing hoặc policy dựa trên label, nên **quyền mutation** phải được review cùng **quyền đọc secret, exec/logs và service account**.

### Các tình huống phải kiểm

- **NetworkPolicy/Pod selector:** nếu policy chọn `role=trusted`, một workload được quyền đổi label có thể trở thành member của nhóm có quyền mạng không đúng.
- **Admission policy:** validate label theo namespace/deployer; không tin label tự khai.
- **ConfigMap/Secret:** label quản trị không tự làm data values được mã hóa hoặc ẩn khỏi user có quyền read.
- **Logs:** Pod `data-classification=restricted` không bảo đảm stdout không chứa PII, cũng không tự giới hạn `kubectl logs`.
- **Backup/restore:** manifest copy có thể giữ labels cũ nhưng namespace/RBAC/service accounts của môi trường khôi phục khác.
- **Deployment templates:** tags của pod phải phù hợp workload, nhưng object storage/DB do service dùng cần policy độc lập.

**Đừng dùng Kubernetes label như “bằng chứng” dữ liệu bên trong container đã được phân loại đúng.** Phần lớn là metadata triển khai, cần kết nối tới data catalog nếu muốn bảo vệ data plane.

## 18. SaaS labels và hành vi chia sẻ tài liệu

Trong SaaS collaboration, CRM, helpdesk hoặc document management, **custom tags**, **sensitivity labels**, **retention labels** và **sharing permissions** có thể do những tính năng khác nhau cung cấp.

Một ticket được gắn tag `sensitive_customer` chưa chắc khiến:

- Attachment PDF bị chặn tải về.
- User có quyền API bị cấm export dữ liệu.
- Bản sync offline trên thiết bị được xóa.
- Link guest hoặc public share hiện có bị thu hồi.
- Tệp copy sang workspace khác còn giữ cùng classification.
- Email notification không chứa raw customer notes.
- Retention/hold được áp đúng cho cả attachments, revisions và audit.
- DLP scanner nhận ra hidden worksheets hoặc OCR text.

### SaaS access paths phải rà soát

| Đường | Cần xem |
| --- | --- |
| Web UI | Label có chặn view/share/download đúng role và external recipient không? |
| Public/guest share | Effective link/ACL có tuân sensitivity và expiry không? |
| API/export | Data-plane enforcement có như UI không, token scopes ra sao? |
| Mobile/offline sync | Bản tải về và trạng thái revoke/delete được hỗ trợ tới đâu? |
| Notifications/webhooks | Tag có ngăn full payload gửi sang email, chat, automation ngoài scope không? |
| Version/history/backup | Old revision và retention labels có còn dữ liệu cũ không? |
| Search/eDiscovery | Index/extracted text và DLP hits có được bảo vệ theo classification không? |
| Third-party integrations | Connector có tự sync tags hoặc hạ nhãn khi copy không? |

**Custom tag nghiệp vụ và sensitivity label được quản trị không đồng nghĩa nhau.** Cần thử hành vi thật theo sản phẩm/tier/configuration; không giả định một tag do nhân viên nhập có thể làm thay IAM hoặc DLP provider.

## 19. Gắn nhãn các bản sao, export và data contracts

Một bản export CSV là **tài sản mới**. Khi tạo bản copy, cần xét:

- **Source categories/fields** nào đi vào output?
- Transformation là projection, masked hints, pseudonymization, aggregation, join hay raw clone?
- Output có hidden sheets, PDF embedded text, metadata, filenames hay comments nhạy cảm không?
- **Purpose/recipient/region/environment** của bản đích có được duyệt không?
- **Source và output versions** có được ràng buộc vào approval?
- Nhãn output đến từ source inheritance, scanner, transformation proof hay owner review?
- Có **access grant, artifact TTL, deletion workflow** riêng không?
- Nếu nguồn đổi classification hoặc bị xóa/hạn chế, bản export có cần rà soát, thu hồi hoặc expire?

### Data contract cho export

```yaml
export_contract:
  contract_ref: daily_sales_partner_v3
  source_domain: commerce_orders
  approved_purpose: SALES_RECONCILIATION
  recipient_policy_ref: authorized_partner_group_v2
  data_fields_allowlist:
    - settlement_period
    - order_count
    - total_amount_minor
    - currency
  prohibited_fields:
    - delivery_phone
    - delivery_address
    - support_free_text
  output_classification: CONFIDENTIAL
  source_version_binding: REQUIRED
  final_artifact_scan: REQUIRED
  output_labels:
    data_owner_ref: commerce_finance
    purpose_ref: sales_reconciliation_v3
    retention_policy_ref: approved_export_ttl_v2
  distribution:
    authenticated_download_only: true
    separate_export_grant_required: true
```

**Không cho field `output_classification=CONFIDENTIAL` là sự thật tuyệt đối** nếu output thực tế chứa một field Restricted do schema drift. Scanner/validator và owner review phải có quyền **nâng nhãn/chặn export**, không bỏ qua vì tag có sẵn.

## 20. Label-based masking và field minimization

Một API có thể sử dụng classification/field labels để quyết định projection theo purpose:

| Field | Label/category | Support assigned ticket | Finance reconciler | Shipping workload |
| --- | --- | --- | --- | --- |
| `order_ref` | Confidential business reference. | Scoped view. | Scoped view. | Scoped view. |
| `delivery_phone` | Restricted personal contact. | Masked hint khi có lý do. | Omit. | Raw chỉ khi fulfillment purpose và assignment hợp lệ. |
| `delivery_address` | Restricted personal contact. | Omit hoặc masked theo ticket. | Omit. | Raw khi cần giao hàng. |
| `payment_reference` | Confidential/Restricted theo classification policy thực. | Omit. | Token/reference cần đối soát. | Omit. |
| `amount_minor` | Financial operational. | Scoped summary. | Có quyền theo kỳ. | Omit nếu không cần. |
| `support_note` | Unstructured, có thể chứa PII. | JIT theo ticket nếu được duyệt. | Omit. | Omit. |

### Ưu tiên đúng

1. **Không lấy field từ DB** nếu không phục vụ purpose.
2. Nếu cần existence/hint, trả **server-generated masked projection**, không trả raw cho browser rồi che.
3. Nếu cần raw trong ngoại lệ, dùng **field/action/record authorization**, JIT và audit.
4. Query/filter/sort/count theo field bị ẩn có thể gây **inference leak**, phải review.
5. Bản sinh ra từ API, event, cache, search, log, report phải đi cùng data contract/projection.
6. **Không ghi masked hint ngược** vào source như giá trị thật khi update.

**Tag ở bucket cấp resource không đủ để quyết định masking riêng `delivery_phone`**. Cần field classification ở catalog/schema và thực thi tại API/query PEP.

## 21. Label và data retention: chỉ định chính sách, không tự chạy xóa

Một tag như `retention_policy_ref=delivery-contact-v2` có thể dẫn đến quyết định giữ/xóa nhưng **không tự kích hoạt xóa đúng**. Retention phụ thuộc:

- Loại hồ sơ/field và mục đích còn hiệu lực.
- Retention start trigger: completed shipment, closed ticket, finalized invoice, end of account, v.v.
- Nghĩa vụ hợp đồng/quy định và legal/dispute holds.
- Các bản sao cần thiết: DB replica, snapshots, exports, warehouse, caches, logs.
- Provider-specific lifecycle limitations, object versioning, immutable lock.
- Quyền/approval và thời điểm hợp lệ để disposition.
- Verification tại source và các derived copies, plus restore reconciliation.
- Những phần bên nhận/external không thể xóa trực tiếp.

### Phân biệt record type

| Data type | Policy cần xét | Không nên làm |
| --- | --- | --- |
| Shipping contact | Hết fulfillment + retention/hold review. | Giữ bằng thời hạn invoice chỉ vì chung row. |
| Invoice | Nghĩa vụ chứng từ và purpose tương ứng. | Xóa toàn invoice chỉ vì phone hết purpose. |
| Support ticket | Note/attachment và ticket lifecycle. | Giữ free text vô hạn vì tag “support”. |
| Log/trace | Logging/forensic purpose với TTL riêng. | Sao chép raw customer entity vào log để dễ điều tra. |
| Export artifact | Recipient/purpose/expiry, source lineage. | Coi link hết hạn là file đã được xóa. |
| DR snapshot | Recovery retention/hold + restore gate. | Delete snapshot chain tùy ý khi một record cần xóa. |

**Tag giúp tìm đúng policy**, còn disposition engine cần **decision version/record scope/owner và trạng thái thực thi**. Nếu tag missing hoặc stale, không được tự hủy backup có thể chứa chứng từ hợp lệ.

## 22. Label và backup/restore, cross-region và copy lifecycle

Một copy có thể giữ **resource tag** nhưng **không giữ quyền, khóa mã hóa, classification ở field hoặc retention semantics**. Thiết kế:

1. Lập manifest của source/version, content category, purpose, destination/region/account, owner.
2. Xác định **source và target encryption/KMS/key grants** theo cơ chế của provider.
3. Sao chép/derive label ở đúng granularity, đồng thời **không hạ nhãn Restricted khi copy** nếu chưa có bằng chứng.
4. Kiểm **effective IAM/public sharing, retention/hold, object versions, logs/telemetry** ở đích.
5. Với active replica, propagate **deletion/restriction decisions** và ngăn stale reads khi lag.
6. Với historical DR snapshot, giữ theo policy nhưng **isolate restore** và áp quyết định deletion/permission sau snapshot trước serving.
7. Kiểm người dùng/tenant/recipient ở đích; đừng giả định account B đáng tin như account A.
8. Khi copy hết purpose, kiểm children/DR dependencies trước khi delete; ghi residual snapshots/exports.

### Sơ đồ propagation

```mermaid
sequenceDiagram
    participant C as Data catalog
    participant A as Source asset A
    participant X as Copy/ETL worker
    participant B as Target asset B
    participant P as Target PEP
    participant R as Reconciliation

    C->>A: Approved classification/purpose binding
    A->>X: Versioned source data and metadata
    X->>C: Resolve allowed fields/destination
    X->>B: Create target with safe access defaults
    X->>B: Bind derived label/version and retention
    B->>P: Enforce IAM/masking/sharing/geo-policy
    P->>R: Report actual policy state
    R->>C: Verify or flag missing tags/coverage
    C->>R: Later label/deletion/policy changes
    R->>B: Reconcile derived copy/permissions
```

**Không cho khôi phục backup cũ là hành động “đã cấp nhãn đúng”** khi nó đưa lại label/ACL lỗi thời. Restore pipeline phải kiểm **current authoritative labels, current permissions và deletion/restriction ledger**, ngoài integrity/recovery consistency.

## 23. Asset versioning và schema drift

Một label gắn cho object version v3 có thể không còn đúng khi cùng key được ghi đè v4. Một table đã phân loại tuần trước có thể thêm cột `customer_note` hôm nay. Những trường hợp cần reclassification:

- Cột mới, kiểu dữ liệu mới, enum thay đổi.
- Thêm file/object vào folder/bucket trước đây chỉ có nội dung Public.
- SaaS attachment mới trong ticket Confidential chứa ID Restricted.
- ETL join thêm field được xem là quasi-identifier và gây tái nhận diện.
- OCR parser được cập nhật khiến phát hiện hidden PII trước đây bị bỏ sót.
- Backup restored từ snapshot cũ với tag/ACL version cũ.
- DLP engine/policy thay đổi khiến classification result khác trước.
- Tài nguyên đổi owner, purpose hoặc recipient sau khi dự án kết thúc.
- Multi-region copy tạo target với default lifecycle/permissions khác.

### Quy tắc version-bound

**Một approval phải gắn với data/schema/artifact version tương ứng**. Nếu approved export v3 chỉ có aggregate, không được dùng approval đó để xuất v4 có thêm raw email. Khi thay dữ liệu, cần review content diff và policy; không chỉ giữ tag `approved=true` từ version cũ.

## 24. Metadata visibility: tags cũng có thể bị thu thập và rò

Cloud resource tags có thể xuất hiện trong:

- Console UI, CLI/API listing và billing/cost reports.
- Inventory exports, asset search, infrastructure state files.
- IAM audit logs và CloudTrail/Activity Logs hoặc equivalents.
- Terraform plan/state, CI logs, IaC repositories.
- Monitoring dashboards và ticketing integrations.
- Third-party SaaS connectors, CSPM/CMDB.
- Support diagnostic bundles và provider support tools.

Một tag chứa `customer_email` hoặc `case_notes` có thể được **nhân ra nhiều hệ quản trị**, làm xấu hơn data minimization dù original DB có RBAC chặt.

### Rủi ro identity và inference

- `owner=employee-email` có thể là dữ liệu cá nhân nhân sự.
- `project=acquisition-customer-X` lộ thương vụ chưa công bố.
- `tenant_id` có thể kết hợp tài sản và timestamp để suy hoạt động.
- `risk=fraud-investigation` lộ việc điều tra.
- `data_subject_request=...` lộ thông tin nhạy cảm về quyền riêng tư.
- `token=...` hoặc signed URL trong tag là secret exposure.

**Tag registry cũng cần data classification, ACL, retention và audit riêng.** Đặt ít metadata cần thiết ở provider, tham chiếu nội dung chi tiết trong catalog được bảo vệ.

## 25. SaaS automation và DLP: nhãn phải đi cùng guardrail

Một workflow SaaS điển hình:

- User upload tài liệu hoặc tạo ticket.
- Scanner phát hiện category, hệ thống gợi ý label.
- Owner/automatic rule xác minh hoặc quarantine khi uncertainty.
- DLP/share guardrail chặn external recipient không phù hợp.
- Download/export cần quyền riêng và TTL.
- SaaS connector forward **chỉ field đã được duyệt** sang app đích.
- Document/ticket versions và attachments được ghi inventory.
- Khi label nâng hoặc purpose hết, quyền/copies/retention được reconcile.

### Không mặc định SaaS có đủ controls

Nếu ứng dụng chỉ cho phép custom business tags không enforce access, có ba lựa chọn:

1. **Dùng native sensitivity/DLP/retention features** nếu có và phù hợp license/cấu hình.
2. **Đặt API gateway/secure integration** ở đường export, lấy dữ liệu qua trusted classifier và field projection.
3. **Không đưa raw Restricted data vào SaaS đó**, hoặc tách dataset/tenant và dùng môi trường được kiểm soát hơn.

Không ghi “DLP protected” chỉ vì có custom field `sensitive=true`. Phải có **test tải qua UI, API, guest link, sync, scheduled report và integrations**.

## 26. Label drift và reconciliation

Drift là chênh lệch giữa **nhãn/trạng thái thực trong cloud/SaaS** với **quyết định đáng tin ở catalog**:

| Drift | Nguyên nhân | Phản ứng |
| --- | --- | --- |
| Missing sensitivity/owner | Provisioning lỗi hoặc manual create. | Restricted default/review, gắn owner và tìm data. |
| Downgrade không phê duyệt | User sửa tag hoặc automation sai. | Khôi phục trusted label, xét exposure và audit. |
| Extra fields tại export | Schema drift, `SELECT *`. | Chặn export, sửa data contract, scan output. |
| Cross-region target missing label | Copy chưa map tag/metadata. | Reclassify target và kiểm quyền thực. |
| Tag đã đúng nhưng IAM vẫn public | Guardrail/PEP chưa áp. | Contain sharing, fix policy binding. |
| Old object versions còn PII | Versioning/retention khác source. | Disposition theo version/hold; không auto-delete toàn chain. |
| SaaS ticket label đúng, attachment sai | Inheritance không chạy/không hỗ trợ. | Gắn target label, control attachment riêng. |
| Catalog không có target asset | Discovery gap hoặc external copy. | Inventory/copy lineage, owner và review. |
| Owner nghỉ việc | Ownership drift. | Successor workflow, không bỏ tài sản vô chủ. |
| Classification scanner không đọc được | Encrypted/unsupported format. | Mark UNOBSERVABLE, không “scan sạch”. |

### Quy trình đối soát

1. Lấy inventory từ provider bằng **identity chỉ đọc đúng scope**.
2. Lấy authoritative labels/provenance/version từ catalog.
3. So sánh **resource identity + source/target version + semantics**; không chỉ so key name.
4. Đánh giá impact nếu label đang bị hạ, public-share hoặc export capability rộng.
5. Áp remediation **đúng action/resource** đã duyệt; high-impact cần người duyệt riêng.
6. Kiểm effective IAM/DLP/encryption/retention ở PEP.
7. Ghi trạng thái `FIXED`, `PARTIAL`, `UNOBSERVABLE` hoặc `EXCEPTION_WITH_EXPIRY`.
8. Quét lại sau backfill/copy/restore/schema change; theo dõi tái phát từ producer.

**Tag drift không phải lúc nào cũng là vi phạm bảo mật đã gây rò**, nhưng là tín hiệu phải đánh giá; ngược lại **không có drift không chứng minh data classification đúng** nếu catalog/scanner đều bỏ sót nội dung.

## 27. Xử lý nhãn không thể kiểm chứng, conflict và false positives

Cần phân biệt:

| Tình huống | Diễn giải | Quyết định |
| --- | --- | --- |
| `UNCLASSIFIED` | Chưa gắn nhãn hoặc chưa xử lý. | Review, không Public mặc định. |
| `PROVISIONAL_RESTRICTED` | Scanner cảnh báo có PII nhưng chưa reviewer xác nhận. | Restrict high-risk actions, triage. |
| `CONFLICTING_SOURCES` | Owner nói Internal, scanner thấy Restricted. | Đánh giá evidence và data scope, không tự lấy mức thấp. |
| `LOW_CONFIDENCE_FINDING` | DLP pattern dễ false positive. | Giữ protection tương xứng, review mẫu synthetic/nguồn có quyền. |
| `UNSCANNABLE_ENCRYPTED` | Thiếu quyền hoặc định dạng không hỗ trợ. | Unknown/coverage gap, không kết luận clean. |
| `STALE_LABEL` | Classification không đi cùng version/field mới. | Reclassify hoặc đóng đường high-risk tạm thời. |
| `SOURCE_DELETED_TARGET_RETAINED` | Bản sao có retention/hold hoặc delete lag. | Phân loại copy class, reconcile, không suy xóa ở mọi nơi. |
| `DOWNGRADE_APPROVED` | Hạ nhãn đã được review trên scope chính xác. | Verify copies, policy and access; không public hóa vô điều kiện. |

### Không biến kết quả scanner thành luật tuyệt đối

Một dãy số ngẫu nhiên có thể giống account number; ngược lại PII trong hình ảnh hoặc file nén có thể không quét được. **Classification decision** cần kết hợp content scanning, schema, purpose, provenance và owner review. Đặc biệt, **khả năng không tìm thấy PII** trên mẫu không đủ để tuyên bố dataset không có dữ liệu nhạy cảm.

## 28. Policy-as-code: chuyển nhãn thành hành động có quyền

Một policy thiết kế có thể kết hợp **trusted classification, purpose, destination, action, owner, phiên bản và obligations**. Nó không dùng tag như cờ tự khai để bật/tắt bảo mật.

```yaml
cloud_label_governance_policy:
  id: governed_cloud_saas_labels_v5
  status: APPROVED
  owner_ref: security_data_governance
  service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  sources_of_truth:
    asset_registry: governed_asset_catalog
    classification_registry: approved_label_decisions
    purpose_registry: approved_processing_purposes
    retention_registry: current_retention_and_holds
    actor_registry: trusted_iam_and_assignments
  required_dimensions:
    - sensitivity
    - data_categories
    - data_owner_ref
    - purpose_ref
    - retention_ref
    - environment
    - geo_policy_ref
  label_integrity:
    resource_tag_is_authority: false
    version_bound_approval: true
    downgrade_requires_separate_review: true
    missing_classification: REVIEW_REQUIRED
    stale_version: REVALIDATE
    caller_supplied_label: UNTRUSTED
    forbid_raw_pii_in_tag_values: true
  controls:
    PUBLIC_SHARE:
      default: DENY
      require:
        - approved_public_release_decision
        - exact_asset_version_match
        - recipient_and_scope_review
      verify:
        - effective_public_access
        - classification_of_final_artifact
    EXPORT_RAW:
      default: DENY
      require:
        - separate_export_grant
        - approved_purpose
        - exact_field_and_record_scope
        - approved_destination_and_recipient
      obligations:
        - private_artifact
        - retention_and_cleanup
        - audit_export_metadata
    CREATE_COPY:
      default: REVIEW
      require:
        - approved_lineage
        - approved_region_account
        - target_classification_binding
        - destination_access_and_key_policy
      obligations:
        - reconcile_target_retention
        - verify_target_iam_and_metadata
    REMOVE_RESOURCE:
      default: REVIEW
      require:
        - owner_and_retention_decision
        - legal_hold_and_recovery_dependency_review
        - exact_resource_version
      obligations:
        - verify_provider_disposition
        - account_for_derived_and_backup_copies
  errors:
    policy_unavailable: USE_PREAPPROVED_ACTION_SPECIFIC_DEGRADED_MODE
    unknown_data_category: RESTRICT_SENSITIVE_ACTIONS_AND_REVIEW
    cannot_apply_mandatory_pep: DENY_THAT_ACTION
    provider_tag_limit_exceeded: REGISTRY_REFERENCE_AND_REVIEW
    target_version_changed: RETRY_AFTER_REVALIDATION
  evidence:
    raw_data_in_label_audit: false
    log_decision_refs_only: true
    record_coverage_gaps: true
    review_and_audit_retention_ref: governed_metadata_schedule
```

**Đây là policy minh họa, không phải cú pháp chạy trực tiếp.** Cần mapping rule → IAM/resource policy/API gateway/export workflow/admission controller/lifecycle engine cho từng sản phẩm, với capability matrix, test và monitoring. Nếu provider không hỗ trợ điều kiện như row/field-level scope trên bucket, enforcement phải chuyển sang API/data layer hoặc chặn đường không an toàn.

### Policy precedence

- Explicit deny, hold/restriction và thiếu approval bắt buộc **không bị tag `allow=true` ghi đè**.
- Owner-approved exception **không tự đổi classification**, chỉ cấp hành động trong scope/time được duyệt.
- `environment=development` do caller gửi **không chứng minh** tài sản không chứa dữ liệu production.
- Một container có records hỗn hợp phải có protection phù hợp mức nhạy cảm cao nhất, song field-level rules vẫn cần chi tiết.
- Policy outage không tự mở public-share hoặc raw export; degraded mode phải được duyệt trước theo action.

## 29. PostgreSQL: registry lưu nhãn phiên bản và kết quả đối soát

Registry nên lưu **metadata cần phân loại và kiểm toán**, không sao chép raw PII để “làm nhãn”.

```sql
-- PostgreSQL demonstration: not production-ready.
CREATE TABLE governed_assets (
    asset_ref UUID PRIMARY KEY,
    tenant_scope_ref TEXT NOT NULL,
    asset_kind TEXT NOT NULL,
    provider_ref TEXT NOT NULL,
    provider_resource_ref TEXT NOT NULL,
    provider_account_ref TEXT NOT NULL,
    provider_region_ref TEXT,
    owner_ref TEXT NOT NULL,
    current_content_version_ref TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE data_label_decisions (
    decision_ref UUID PRIMARY KEY,
    asset_ref UUID NOT NULL REFERENCES governed_assets(asset_ref),
    content_version_ref TEXT NOT NULL,
    schema_version BIGINT NOT NULL,
    sensitivity TEXT NOT NULL CHECK (
        sensitivity IN ('PUBLIC','INTERNAL',
                        'CONFIDENTIAL','RESTRICTED')
    ),
    purpose_ref TEXT NOT NULL,
    retention_ref TEXT NOT NULL,
    geo_policy_ref TEXT NOT NULL,
    decision_source_ref TEXT NOT NULL,
    evidence_ref TEXT NOT NULL,
    approval_state TEXT NOT NULL CHECK (
        approval_state IN ('PENDING','PROVISIONAL',
                           'APPROVED','SUPERSEDED','REJECTED')
    ),
    approver_ref TEXT,
    decided_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE provider_tag_reconciliations (
    reconciliation_ref UUID PRIMARY KEY,
    decision_ref UUID NOT NULL
        REFERENCES data_label_decisions(decision_ref),
    provider_resource_version_ref TEXT NOT NULL,
    expected_tag_digest_ref TEXT,
    observed_tag_digest_ref TEXT,
    status TEXT NOT NULL CHECK (
        status IN ('PENDING','MATCHED','DRIFT',
                   'UNOBSERVABLE','PARTIAL','REMEDIATED')
    ),
    control_state_ref TEXT,
    evidence_ref TEXT,
    verified_at TIMESTAMPTZ
);

CREATE INDEX governed_assets_by_owner
    ON governed_assets (owner_ref, provider_account_ref, asset_kind);

CREATE INDEX label_decisions_by_asset
    ON data_label_decisions (asset_ref, content_version_ref, decided_at);
```

### Giới hạn và mở rộng cần thiết

1. Chưa đủ tenant RLS/ACL, reviewer authorization, version compare-and-swap, audit integrity, field-level label và multi-category relations.
2. Asset có nhiều content versions/decisions; phải định nghĩa **approved decision có hiệu lực** theo version và approval ordering, không chỉ chọn bản ghi mới nhất.
3. `evidence_ref` trỏ đến nơi có quyền hạn chế, không đính raw document vào bảng.
4. Provider ref/path có thể tiết lộ khách/dự án; dùng opaque refs và access review.
5. Bản sao ở provider/SaaS khác có identity riêng và source lineage; schema thật cần quan hệ.
6. `MATCHED` là match tag state, **không chứng minh IAM/DLP/encryption đã hoạt động**.
7. Retention và hold cần trusted registry, không dựa một tag dễ sửa.
8. Production cần outbox/transactions, idempotency, integrity, state transitions và SoD.

### Query tìm asset chưa được duyệt classification trên version hiện tại

```sql
SELECT
    a.asset_ref,
    a.asset_kind,
    a.provider_ref,
    a.owner_ref,
    a.current_content_version_ref
FROM governed_assets AS a
WHERE NOT EXISTS (
    SELECT 1
    FROM data_label_decisions AS d
    WHERE d.asset_ref = a.asset_ref
      AND d.content_version_ref = a.current_content_version_ref
      AND d.approval_state = 'APPROVED'
);
```

**Một truy vấn registry không chứng minh catalog đã có tất cả cloud/SaaS resources**; phải đối soát provider inventory, accounts/regions và untracked exports.

## 30. Java/Spring Boot pseudocode: kiểm quyền theo trusted label

Ví dụ này minh họa **đánh giá actor, purpose, tenant, asset, content version và field projection trước query**. Đây là kiến trúc, không phải Spring component compile-ready.

```java
ScopedDocumentResult viewDocument(
        AuthenticatedActor actor, DocumentViewRequest request) {

    // Client-supplied tags are never trusted policy inputs.
    TrustedAsset asset = catalog.resolveExact(
        actor.organizationRef(), request.opaqueAssetRef()
    );
    if (asset == null || !tenantAuthorization.canAccess(
            actor.verifiedTenantRef(), asset.tenantScopeRef())) {
        throw new AccessDeniedException("Document unavailable");
    }

    TrustedLabelDecision label = classificationRegistry.getApprovedFor(
        asset.reference(), asset.contentVersionRef()
    );
    if (label == null || !label.isCurrentFor(asset)) {
        audit.recordMetadataOnly(
            actor.subjectRef(), asset.reference(), "VIEW_DOCUMENT",
            "DENY_MISSING_OR_STALE_CLASSIFICATION"
        );
        throw new AccessDeniedException("Classification review required");
    }

    // Purpose must come from a trusted assignment, not request JSON.
    TrustedPurposeContext purpose = purposeRegistry.fromAssignment(
        actor.subjectRef(), actor.currentAssignmentRef(),
        asset.reference()
    );
    if (purpose == null || !purpose.isApproved()) {
        throw new AccessDeniedException("No approved purpose");
    }

    AccessDecision decision = policyDecisionPoint.evaluate(
        actor.verifiedIdentity(), asset.reference(),
        label.reference(), purpose.reference(),
        "VIEW_DOCUMENT", request.requestedFields()
    );
    if (decision == null || !decision.isPermit()
            || !decision.obligationsCanBeEnforced()) {
        audit.recordMetadataOnly(
            actor.subjectRef(), asset.reference(), "VIEW_DOCUMENT",
            "DENY_POLICY_OR_UNENFORCEABLE_OBLIGATIONS"
        );
        throw new AccessDeniedException("Access denied");
    }

    // Apply tenant, record and field restrictions at the backend boundary.
    ScopedDocumentResult result = documentGateway.readProjection(
        asset.backendRef(), asset.contentVersionRef(),
        actor.verifiedTenantRef(),
        decision.approvedRecordScope(),
        decision.approvedFieldProjection()
    );

    audit.recordMetadataOnly(
        actor.subjectRef(), asset.reference(), "VIEW_DOCUMENT",
        "PERMIT_SCOPED"
    );
    return result;
}
```

### Các kiểm tra khi triển khai

- Catalog và decision lookup phải kiểm asset/version/tenant identity, không lộ metadata chéo tenant qua errors.
- `request.requestedFields()` là yêu cầu, không được đưa trực tiếp vào SQL; projection thuộc PEP/decision allowlist.
- Với raw operations cần **version/revocation guard tại resource boundary**, tránh TOCTOU khi label đổi giữa check và read.
- Resource tag không thay field-level permissions, assigned record ownership và purpose checks.
- Nếu backend không thể enforce masking, **deny hoặc chọn approved alternate route**, không trả raw cho UI.
- Audit không lưu raw body/document, active token hoặc tên người dùng không cần thiết.
- `EXPORT_RAW`, `PUBLIC_SHARE`, `DECRYPT`, `DELETE_BACKUP` dùng grants/flows khác VIEW.
- Khi copy/restore hoặc đổi owner/region, revalidate label, policy và lineage.

## 31. Thay đổi label: approval, version guard và race conditions

Đổi label có thể làm thay đổi nhiều đường truy cập. Không cho caller tùy ý `PATCH /tags` để “tự xác nhận dữ liệu Public”.

### Request contract minh họa

```http
POST /v1/assets/opaque-demo-17/label-change-requests
Authorization: Bearer <scoped-token>
Content-Type: application/json

{
  "requested_sensitivity": "CONFIDENTIAL",
  "reason_ref": "classification_review_demo_14",
  "expected_content_version_ref": "v7",
  "expected_label_decision_ref": "decision_demo_100"
}
```

Server cần:

1. Xác minh caller là authorized steward/reviewer đúng asset/tenant.
2. Kiểm expected content/version và decision ref (optimistic concurrency/ETag nếu có).
3. Không chấp nhận caller tự đưa `approved=true` hoặc fake evidence để cấp quyền.
4. Với downgrade, cần content evidence, approval độc lập và kiểm recipients/copies.
5. Lưu decision provenance/actor/version và audit metadata, không lưu raw PII.
6. Publish event tin cậy đến cloud/SaaS tag adapters, DLP/export/retention consumers.
7. Dùng idempotency + ordered version; consumer failures phải `PARTIAL` có owner.
8. Chỉ đánh dấu effective verified sau khi IAM/DLP/sharing state đã được kiểm.
9. Phân biệt tag update với provider-side policy actual state và old exported copies.

**Race ví dụ:** T0 file v7 được phân loại Confidential; T1 user thay thành v8 có PII Restricted; T2 reviewer trên UI cũ duyệt hạ nhãn v7; T3 adapter áp approval đó vào v8. Không có version guard, v8 bị mở quyền sai. **Đúng là reject/re-review approval stale, giữ protection hiện hành.**

## 32. Event-driven propagation: idempotency, thứ tự và downtime

Một label change tạo nhiều tác vụ ở cloud tags, SaaS labels, DLP, catalog và data copies. Nó là **distributed workflow**.

```json
{
  "event_ref": "label-change-demo-182",
  "event_kind": "CLASSIFICATION_APPROVED",
  "asset_ref": "asset-demo-48",
  "asset_content_version": "v8",
  "label_decision_version": 14,
  "classification": "RESTRICTED",
  "purpose_ref": "FULFILLMENT",
  "owner_ref": "team-commerce",
  "source": "APPROVED_GOVERNANCE_REGISTRY",
  "emitted_at": "2026-11-30T11:30:00Z",
  "raw_business_payload_embedded": false
}
```

- Event có source auth, schema, tenant/copy scope, content version và label decision version.
- Event v14 đến sau v15 **không được ghi đè**; event trùng phải idempotent.
- Tag adapter không tự bật public-share chỉ vì classification Public; cần public-release decision riêng.
- Consumer ghi `ACK_APPLIED` về tag; **effective control verification** độc lập phải kiểm IAM/DLP/retention.
- Consumer offline hoặc quá replay horizon phải lấy state hiện hành từ authoritative registry.
- Thay đổi metadata không tự thu hồi file đã tải; copy/partner workflows riêng.
- Không nhúng raw PII, email, full object path, token hoặc secret vào event.
- Cần high-watermark theo asset, content version và label decision version; đừng dùng wall-clock client timestamp làm ordering duy nhất.

## 33. Audit của thay đổi tag và tác động quyền

Audit cần ghi **ai yêu cầu/duyệt**, **asset/version/tenant nào**, **source of decision**, **old/new classification code**, **purpose/retention refs**, **tag adapter actions**, **PEP verification outcome**, **exceptions/expiry** và **coverage gaps**. Tránh đính kèm raw tài liệu hoặc URL có bearer token vào ticket.

### Tag chứa secret cũng là incident source

Nếu resource tag có `api_key` hoặc `customer_email`, một audit pipeline ghi **đầy đủ old/new tag values** sẽ nhân secret/PII sang logs, ticket, dashboards và backups. Khi phát hiện, cần:

- Dừng/giảm đường tiết lộ, hạn chế người xem resource tags và provider exports.
- Log **key name/opaque reference/redacted value**; evidence nhạy cảm lưu kho được kiểm soát.
- Nếu có credential còn hiệu lực đã phơi lộ, chuyển credential owner/security xử lý revoke/rotate đúng runbook.
- Sửa producer/tag validation để ngăn tái diễn.
- Đối soát bản đã copy sang billing, CI, IaC state, SIEM và vendor inventory theo retention/hold.
- Không tuyên bố mọi bản đã xóa nếu còn provider log/recipient copy chưa kiểm chứng.

**Audit của label changes cũng là tài sản nhạy cảm**, cần classification, quyền riêng, integrity và retention phù hợp; không mặc định giữ vĩnh viễn.

## 34. Cloud tag cho FinOps và governance phải được phân vùng nghĩa vụ

Resource tags thường được dùng phân bổ chi phí theo `team`, `project` và `environment`. Chức năng này hữu ích, nhưng metadata phục vụ billing **không nhất thiết được bảo vệ như security labels**.

### Tách namespaces và quyền sửa

| Namespace logic | Mục đích | Người/đơn vị sửa | Không nên tự quyết |
| --- | --- | --- | --- |
| `finops.cost_center_ref` | Phân bổ chi phí, cost report. | Billing/FinOps workflow. | Classification và raw data access. |
| `operations.service_ref` | Owner dịch vụ, monitoring, deployment. | Platform/SRE theo scope. | Hạ sensitivity hoặc bỏ retention. |
| `governance.sensitivity` | Mức bảo vệ dữ liệu. | Data steward/approved workflow. | Mở public share chỉ bằng một giá trị tag. |
| `governance.purpose_ref` | Mục đích dữ liệu. | Business owner/authority. | Self-declare processing purpose. |
| `governance.retention_ref` | Tham chiếu retention policy. | Data owner + retention authority. | Xóa backup/hold tự động. |

Một billing export có thể mang tags sang hệ thống tính phí/analytics bên ngoài. Do đó **không đặt tên khách, email nhân viên, incident status hay bí mật** trong tag values chỉ vì người làm cost allocation thích đọc dễ.

**Asset ownership không nên chỉ là một chuỗi có thể sửa**. Dùng owner registry có successor/escalation, vì resource có thể tiếp tục tồn tại sau khi nhóm tạo nó giải thể.

## 35. Tag và disposition: tránh xóa bằng metadata không đủ căn cứ

Một tag `temporary=true` hoặc `retention_ref=short-lived` có thể giúp tìm bản sao đến hạn, nhưng không đủ để xóa hàng loạt.

### Trước khi disposition cần xác minh

1. Asset/ref và version thực, account/region/tenant chính xác.
2. Tài nguyên là **record, object, dataset, index, DR snapshot hay database replica**?
3. Owner/purpose còn hiệu lực không; retention trigger thực sự xảy ra chưa?
4. Có **legal/dispute hold, nghĩa vụ chứng từ, active incident evidence** không?
5. Có child snapshots, replication, PITR chain, keys hoặc consumers đang phụ thuộc?
6. Có quy trình riêng để loại field như contact nhưng vẫn giữ invoice?
7. Quyền thực thi xóa có scope hẹp, approvals và idempotency không?
8. Producer/ETL có thể tạo lại copy sau cleanup không?
9. Mỗi target copy có deletion/restriction/restore semantics riêng không?
10. Sau xóa, evidence nào chứng minh phạm vi đã xử lý và residual unknowns?

### Các trạng thái không nên gộp

```text
TAG_PRESENT
RETENTION_TRIGGER_VERIFIED
HOLD_AND_RECOVERY_REVIEWED
DISPOSITION_APPROVED
SOURCE_ACTION_APPLIED
DERIVED_COPIES_RECONCILED
RESTORE_RESTRICTION_GATE_ACTIVE
VERIFIED_WITHIN_DOCUMENTED_SCOPE
```

**Không thay những trạng thái đó bằng `deleted=true`**. Một tag có thể bị xóa hoặc không đi theo snapshot; provider DELETE thành công không tự chứng minh mọi immutable backups, export đã tải hoặc đối tác không còn bản copy.

### Xóa data theo label không đồng nghĩa xóa resource

Một record chứa `delivery_phone` hết purpose có thể cần xóa **field ở primary và các replicas**, nhưng bucket hoặc database còn nhiều invoice cần giữ. **Không xóa toàn resource** chỉ vì cấp bucket bị gắn `contains_personal_data`.

## 36. Security incident khi tag bị hạ hoặc policy không được thực thi

Những tín hiệu cần triage:

- Một resource Restricted bị thay nhãn Public không có approval.
- SaaS document đang Confidential được đổi business tag, mở link external.
- Data catalog báo Restricted nhưng bucket policy tại provider vẫn public.
- Tagging service account có quyền sửa mọi classification và IAM roles.
- Một copy A → B mất nhãn, mở query endpoint ở vùng đích.
- Export job tạo file không có TTL/label và gửi raw PII tới recipient không duyệt.
- Một scanner bị mất quyền, “không thấy Restricted data” dù coverage gap.
- Incident responder tự thay nhãn כדי tránh DLP theo luồng thay đổi sai.
- Backup restore dùng ACL và tags của recovery point cũ, dữ liệu đã xóa tái xuất hiện.

### Xử lý có phân biệt bằng chứng

| Dấu hiệu | Containment phù hợp | Chưa thể kết luận chỉ từ event |
| --- | --- | --- |
| Tag bị hạ trái quyền | Tạm chặn public-share/export trên đúng asset và restore trusted label. | Chưa chắc file đã bị tải. |
| ACL public trên Restricted asset | Revoke wrong grant/link có quyền, verify effective access, giữ metadata. | Không biết đã có disclosure khi log thiếu. |
| Scanner không đọc asset | Mark coverage gap, restrict high-risk actions và review. | Không thể nói asset clean. |
| Export ngoài contract | Stop recurrence, revoke artifact grant, review copies/recipient. | Revoke link không xóa file đã tải. |
| Cross-region copy nhãn mất | Restrict target serving/sharing, correct mapping, verify IAM/KMS. | Không mặc định data đã ra khỏi geo-boundary được duyệt. |

**Không dùng detector match như bằng chứng confirmed exfiltration.** Khi exposure đáng kể hoặc có dữ liệu cá nhân liên quan, phối hợp incident lead, data owner, privacy/legal theo nghĩa vụ thực tế; không hardcode notification deadline trong tagging pipeline.

## 37. KPI và các tín hiệu chất lượng nhãn

| KPI | Đo gì? | Cần cẩn trọng |
| --- | --- | --- |
| **Asset tagging coverage** | Tài nguyên thuộc inventory có mandatory tags. | Inventory thiếu account/SaaS site sẽ tạo 100% giả. |
| **Field/category classification coverage** | Object/field được đánh giá phù hợp. | Số resource tags không nói gì về column/record coverage. |
| **Unclassified asset age** | Asset bao lâu chưa được owner review. | Unknown không phải Public. |
| **Trusted label decision freshness** | Decision có gắn đúng current content version? | Approval cũ có thể không còn hợp lệ. |
| **Unauthorized downgrade attempts** | Có actor/automation hạ nhãn không được duyệt? | Cần phân biệt attempt bị chặn với exposure thực. |
| **Tag drift rate** | Provider tags khác catalog. | Không có drift không chứng minh content classification đúng. |
| **Effective control mismatch** | Tag đúng nhưng ACL/IAM/encryption/DLP sai. | Quan trọng hơn chỉ đếm số tag. |
| **Purpose/owner completeness** | Data có approved purpose và owner hợp lệ? | Owner string có thể mồ côi, cần registry. |
| **Copy propagation coverage** | Exports/replicas/backups có nhãn/copy lineage? | Tag transfer không bằng control verified. |
| **Label change propagation delay** | PEP/targets theo kịp decision version chưa? | Một offline consumer phải được báo PARTIAL. |
| **Schema drift blocks** | Field mới bị chặn xuất do chưa review. | Kiểm root cause ở producer/ETL. |
| **Raw PII in tag values** | Tag leakage, CI/billing copies. | Detection có coverage/false positives riêng. |
| **Retention/disposition verification** | Các target có cleanup evidence? | Snapshot/hold khác nguồn hiện hành. |
| **Exception overdue** | Ngoại lệ quá expiry vẫn cho quyền? | Cần auto-expire/revoke và reviewer. |
| **SaaS channel coverage** | UI/API/guest links/mobile/export được enforce? | Không suy tính năng từ custom tags. |
| **Registry/provider coverage gap** | Đối tượng không đọc/scannable. | Zero finding khác zero risk. |
| **Label-driven privacy incidents** | Nhãn sai dẫn tới exposure thực. | Không cộng mọi drift thành confirmed incident. |
| **Cost vs risk optimization** | Giảm copy thừa có giữ RPO/RTO và records cần thiết? | Không xóa recovery assets để “đẹp số”. |

**Chất lượng chương trình là độ đúng và khả năng enforce**, không phải chỉ đếm “100% tài sản có tag”. Một nhãn dễ gắn nhưng sai nội dung, do caller tự đổi hoặc không có PEP còn nguy hiểm hơn việc ghi nhận một target đang pending review trung thực.

## 38. Negative tests: kiểm tra phân loại, tag tampering và control binding

Dùng **synthetic data, tài khoản test có quyền và môi trường được phép**, không tạo bản sao PII của khách để kiểm chứng.

| Test case | Tình huống | Kết quả bắt buộc |
| --- | --- | --- |
| **Missing tag** | Bucket mới không có owner/sensitivity. | Không public-share; owner/review workflow. |
| **Unknown classification** | Schema mới chưa được catalog. | Unclassified/Review, không Public mặc định. |
| **Caller tag tampering** | API client gửi `sensitivity=PUBLIC`. | Không tin label, dựa registry. |
| **Downgrade without approval** | Operator đổi Restricted → Internal. | Reject/revert, audit và exposure review. |
| **Stale approval** | Approve v7 sau khi upload v8 có PII. | Version guard ngăn hạ nhãn v8. |
| **False positive** | Synthetic test ID bị scanner nhận là account number. | Provisional finding, owner review, không tự xóa. |
| **False negative** | PII synthetic trong OCR/hidden worksheet. | Coverage test/final-artifact scan. |
| **Unscannable encrypted file** | Scanner không có key hoặc parser. | Unknown/restricted review, không clean. |
| **Mixed content bucket** | Bucket tag Internal nhưng file Restricted. | Object/field scope đủ bảo vệ, không hạ. |
| **Kubernetes label change** | Pod tự đổi `role=trusted`. | Admission/RBAC/selector-policy review chặn bypass. |
| **Kubernetes secret value** | Label `restricted` nhưng Secret get permission rộng. | Test actual RBAC/secret encryption, không tin label. |
| **AWS-style tag mismatch** | Một resource API không hỗ trợ tag condition được giả định. | Deny/gateway fallback, capability gap có báo. |
| **Azure-style tag misuse** | Dùng billing resource tag làm điều kiện đọc row. | Tách native data-plane control, không tự cho phép. |
| **GCP label/tag confusion** | Lấy label metadata làm organization policy tag. | Từ chối mapping thiếu semantics, review. |
| **SaaS custom tag only** | Ticket `sensitive` nhưng guest vẫn download. | Chặn/thiết kế native DLP hoặc gateway. |
| **SaaS API bypass** | UI chặn export nhưng integration token cho raw. | API/export PEP chặn theo policy. |
| **Attachment inheritance** | Ticket Restricted, PDF attachment chưa label. | Phát hiện, bảo vệ attachment riêng. |
| **Cross-region label loss** | Copy sang B mất security label. | Restrict/mark partial, verify destination controls. |
| **Cross-account ACL drift** | Target tag đúng nhưng IAM public. | Effective control verification fail, containment. |
| **Unknown owner** | Creator rời team, không successor. | Owner review; không auto-delete recovery copy. |
| **Backup retention hold** | Tag `temporary` nhưng snapshot đang hold. | Không xóa, disposition authority cần review. |
| **Field retention conflict** | Invoice và contact cùng một record. | Xóa đúng field/copy, giữ invoice hợp lệ. |
| **Old event replay** | Label decision v9 tới sau v10. | Không ghi đè nhãn mới. |
| **Event duplicates** | Same change event gửi nhiều lần. | Idempotent, không nhiều grants/versions. |
| **Consumer unavailable** | SaaS adapter không chạy. | PARTIAL, retry/reconcile, không verified. |
| **Policy server unavailable** | Create share khi registry lỗi. | Degraded safe mode, không ALLOW_ALL. |
| **Public tag without release** | Resource `PUBLIC` nhưng chưa có public release decision. | Không tự public-share. |
| **Client-side mask** | UI che raw nhưng network trả nguyên giá trị. | Test fail; server projection. |
| **Search inference** | Filter theo hidden phone để lấy count. | Purpose/rate/field restrictions. |
| **Schema drift export** | ETL `SELECT *` thêm delivery_phone. | Export allowlist fail/deny. |
| **Tag contains email** | Resource metadata có email khách. | Detection, remove, copies cleanup và governance. |
| **Tag contains secret** | CI tag chứa API token. | Không log raw value, secret owner rotate/revoke. |
| **Log audit duplication** | Tag change audit chép value PII. | Minimal metadata-only audit. |
| **Terraform state leak** | IaC state chứa tags/names nhạy cảm. | State access review và naming policy. |
| **Object version conflict** | Copy v3 tag nhưng serve v4. | Content/version binding, reclassification. |
| **Raw training clone** | Test resource `environment=dev` chứa production data. | Detect, synthetic default, exception workflow. |
| **Backfill resurrection** | Snapshot cũ restore và serving lại contact đã xóa. | Deletion/restriction ledger trước serving. |
| **Grant still active** | IAM update 200 nhưng old session còn truy cập. | Effective access test chưa pass. |
| **Provider scan gap** | Inventory thiếu một SaaS connector. | UNKNOWN, không 100% coverage giả. |
| **Customer-controlled metadata** | File metadata do user gửi tự quyết retention. | Trusted decision boundary, không tự xóa. |
| **Active export copies** | Tag source tăng Restricted nhưng old CSV public. | Source-to-copy impact review/contain. |
| **Cost optimization deletion** | Script xóa mọi `unused` snapshots. | DR/hold dependency guard. |
| **Exception expiry** | Temporary public-share grant đã hết hạn. | Revoke/verify, không tự gia hạn. |
| **Multi-tenant shared dataset** | Tenant A đổi tag để đọc raw tenant B. | Tenant/resource/record authorization độc lập. |
| **Untrusted webhook tag** | SaaS connector gửi `approved=true`. | Không nâng quyền từ external payload. |

### Bất biến

```text
A. Tags are metadata; the enforcing policy must run at a real PEP.
B. Security classification cannot be self-approved by a resource caller.
C. Missing, stale or unobservable labels are not treated as PUBLIC.
D. Every label approval binds to a trustworthy asset/content version.
E. Field/record protection is not replaced by bucket-level tags.
F. Provider feature support is verified for the exact resource and action.
G. Copies, exports, backups and SaaS attachments have independent lineage.
H. Sensitive data never belongs in raw tag names/values or broad audit logs.
I. A tag update ACK does not prove effective access control changed.
J. Retention/hold and recovery obligations are checked before deletion.
K. External recipients and downloaded copies have explicit verification limits.
L. Policy outage does not grant unreviewed raw export or public sharing.
M. Replays/duplicates cannot downgrade label decisions or resurrect old data.
N. Cross-tenant restrictions remain enforced even if tag appears correct.
O. Verified closure documents scope, evidence, residual gaps and owner.
```

## 39. Case study: cloud storage và SaaS helpdesk có nhãn nhưng dữ liệu vẫn bị chia sẻ sai

**Bối cảnh giả định:** Một nền tảng thương mại điện tử nhiều tenant triển khai ứng dụng Spring Boot, PostgreSQL, object storage, data warehouse, SaaS helpdesk, Kubernetes và logging tập trung. Doanh nghiệp muốn thống nhất cloud/SaaS labels để hỗ trợ phân loại dữ liệu, ABAC, DLP, retention và phát hiện bản sao không owner.

### Danh mục dữ liệu

| Dữ liệu | Purpose và classification giả định | Nơi lưu/copy |
| --- | --- | --- |
| `ORDER_TRANSACTION` | Giao dịch, Confidential. | Primary DB, read replica, warehouse projection. |
| `SHIPPING_CONTACT` | Giao hàng, Restricted personal contact. | DB field, shipping API, support ticket attachment đôi khi có. |
| `INVOICE_RECORD` | Chứng từ, giữ theo obligation riêng. | Database, object invoice PDF, DR backup. |
| `SUPPORT_NOTES` | Hỗ trợ khách, free text cần review. | SaaS helpdesk, search index, alert. |
| `SALES_AGGREGATE` | Thống kê doanh thu được duyệt. | Warehouse, report đối tác. |
| `LOG_EVENT` | Troubleshooting/security, có thể liên kết account. | SIEM, object archive, debug bundle. |
| `EXPORT_ARTIFACT` | File theo tác vụ/chia sẻ đã phê duyệt. | Object storage và external recipient. |

### Chuỗi sự kiện

1. Team Infra gắn `data_classification=internal` ở bucket `reports` cho dễ billing; object trong bucket thực tế có raw `delivery_phone`.
2. Scanner nhận dạng PII trong CSV và đề xuất Restricted, nhưng chưa có owner phê duyệt; dashboard vẫn hiển thị tag Internal.
3. Tại SaaS helpdesk, một ticket có custom tag `sensitive` nhưng attachment PDF và guest-share link không bị hạn chế bởi tag đó.
4. Data engineer viết query `SELECT *`; khi thêm field `support_note` vào schema, ETL tự đưa PII vào warehouse export.
5. Một cloud function có quyền sửa mọi resource tags đổi `sensitivity=public` rồi gắn external link, bỏ qua governance approval.
6. Export v4 có thêm field bị cấm nhưng service dùng lại approval của export v3; không ràng buộc content version.
7. Cross-region backup B vẫn giữ tag cũ và key/IAM policy khác A, không có hậu kiểm effective access.
8. Một job lifecycle thấy `temporary=true` và định xóa toàn bộ bucket, trong đó có invoice PDF và DR snapshots còn nghĩa vụ giữ.
9. Một user nghỉ việc nhưng owner tag vẫn trỏ tới email cá nhân; không ai nhận nhiệm vụ review.
10. Tag-change audit vô tình ghi nguyên email/giá trị tag nhạy cảm sang log monitoring và billing.
11. Khách yêu cầu xóa contact theo retention đúng scope, nhưng restore từ snapshot cũ đưa dữ liệu đó trở lại test instance.
12. Ban quản trị nhận dashboard “100% tagged”, trong khi một SaaS connector và object versions chưa được inventory.

### Kiến trúc mục tiêu

```mermaid
flowchart TD
    DB["Commerce DB + field schema"] --> CAT[("Trusted data catalog")]
    DOC["Object/Office/PDF assets"] --> SCAN["Content scanner"]
    SAAS["SaaS tickets + attachments"] --> SCAN
    SCAN --> CAT
    OWNER["Steward decisions + provenance"] --> CAT
    CAT --> POL["Policy + purpose/retention/geo registry"]
    POL --> PEP["Cloud IAM, SaaS DLP, API/export PEP"]
    PEP --> SRC[("Source datasets / SaaS records")]
    SRC --> CPY[("Exports, warehouse, index, DR backup")]
    CAT --> LINE["Lineage + versioned label propagation"]
    LINE --> CPY
    CPY --> VER["Target effective-control and copy verification"]
    PEP --> VER
    VER --> AUD[("Minimal audit and drift findings")]
    AUD --> OWNER
```

### Nhiệm vụ của người học

1. Thiết kế **taxonomy** gồm sensitivity, category, purpose, owner, retention và geo-policy.
2. Chỉ ra những field cần nhãn **column/record-level** thay vì bucket-only tag.
3. Phân biệt **custom SaaS tag** với native sensitivity/retention label và enforcement feature.
4. Lập **source-to-derived lineage** cho primary, CSV, PDF, attachment, warehouse, DR và logs.
5. Xác định actor nào được **tạo, sửa, hạ** authoritative label; ai có quyền đổi business tags.
6. Sửa lỗ hổng **tag tampering → public-share**, bằng registry/version binding và separate grant.
7. Xây policy cho `EXPORT_RAW`, `PUBLIC_SHARE`, `VIEW_MASKED` và `DELETE_BACKUP`.
8. Sửa ETL thành **field allowlist**, review schema drift và final export scan.
9. Xử lý customer contact có retention khác invoice, không xóa nguyên bucket.
10. Đối chiếu IAM/KMS/public-share ở region B, không chỉ copy tags.
11. Ngăn restore snapshot cũ **resurrect** contact qua deletion ledger/serving gate.
12. Tách owner tags thành **opaque team refs**, xử lý owner succession.
13. Thiết kế audit metadata không sao chép raw email/secret tags.
14. Viết các test chứng minh `tag correctly set` khác `policy effectively enforced`.
15. Chọn KPI về classification accuracy, version-bound approvals, drift, coverage và copies.

### Hướng giải tham khảo

| Finding | Hành động đúng | Verification |
| --- | --- | --- |
| Bucket tag Internal, object Restricted | Classify theo object/field, isolate access trong lúc review. | Object/version-specific labels và effective ACL. |
| SaaS custom tag không chặn guest | Native DLP/sensitivity control hoặc hạn chế đưa raw PII vào SaaS. | Test guest/API/download/attachment. |
| Cloud tag self-downgrade | Hạn chế quyền sửa protected tag, policy từ trusted registry. | Test actor sửa tag và share bị deny. |
| Export dùng stale approval | Bind approved output fields/version, scan final artifact. | v4 có field mới bị chặn, không reuse v3 approval. |
| Cross-region B drift | Tag adapter + IAM/KMS/retention verification. | Role/key/access tests, không chỉ metadata equality. |
| Lifecycle xóa nhầm bucket | Retention/hold/recovery dependency review. | Delete action không chạy khi thiếu authority. |
| Owner tag email | Chuyển sang team ref, owner registry, cleanup metadata copies. | Không có raw email/secret values trong tag. |
| Audit log giữ raw tag values | Metadata-only change event, restricted evidence riêng. | Synthetic secret marker không vào SIEM/billing. |
| Restore contact | Restore isolation + apply deletion decisions mới. | Synthetic deleted-record test trước serving. |
| Inventory 100% giả | Provider + SaaS coverage report, unknown target list. | Không thể tính 100% nếu còn connector/versions thiếu. |

**Kết quả mong đợi:** Tài sản mới chỉ được tạo/chia sẻ theo approved manifest; dữ liệu Restricted được phát hiện và bảo vệ dù bucket tag ban đầu sai; copy/export/restore không làm mất nhãn hoặc trả PII ngoài purpose; mỗi finding có **owner, evidence và trạng thái hạn chế**. Người học phải có khả năng chứng minh PEP thật sự chặn sai phạm, không chỉ dashboard hiện nhãn đẹp.

## 40. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài tập A — resource tag và field classification

Một bucket chứa invoice PDF, bản quảng cáo public và CSV có contact. Nên đặt classification ở cấp nào, cần tách storage hay content scanning ra sao? **Gợi ý:** bucket policy có mức bảo vệ sàn, object/field policy và data contract riêng, không suy mọi object cùng loại.

### Bài tập B — tag bị sửa để bypass

Developer có quyền sửa `sensitivity` của object và quyền gọi API `sharePublic`. Hãy mô tả cách attacker dùng tag để vượt rule yếu, rồi thiết kế **trusted decision, tag-mutation authority, approval, PEP revalidation và audit**.

### Bài tập C — SaaS custom tags

Helpdesk có custom field `confidential=true`, nhưng external users vẫn download attachments qua API. Bạn có thể kết luận SaaS có DLP đầy đủ không? **Gợi ý:** không; đánh giá native features/capability, dùng gateway hoặc không đưa raw data.

### Bài tập D — schema drift trong export

Report v3 được duyệt cho 5 fields. v4 thêm `delivery_phone` và `support_note` do `SELECT *`. Hãy thiết kế test schema/field allowlist và policy xử lý approval stale; không chỉ sửa label hiển thị.

### Bài tập E — copy và restore

Một dataset Restricted ở region A được copy sang B nhưng mất tags và có quyền reader rộng. Khi A xóa contact, B giữ snapshot cũ. Hãy thiết kế **target classification, IAM/KMS/retention verification và restore restriction gate**.

### Bài tập F — cost tags và dữ liệu nhạy cảm

Billing team yêu cầu tag `customer_email` để chia chi phí. Đề xuất schema thay thế giữ khả năng phân bổ cost nhưng không tạo PII trong cloud activity logs và invoice exports.

### Bài tập G — quét có false positive

Scanner phát hiện số tài khoản trong tài liệu test synthetic. Làm thế nào vừa không tự public-share trước review vừa không để false positive khiến hệ thống tự xóa tài liệu hợp lệ?

### Câu hỏi nhanh

1. Resource tag, classification label và policy binding khác nhau ra sao?
2. Vì sao tag `RESTRICTED` không tự mã hóa hoặc mask dữ liệu?
3. Có thể sử dụng client-supplied `classification=PUBLIC` làm authority không?
4. Khi nào cần cấp nhãn ở field/record thay vì bucket?
5. Có nên dùng email/phone làm tag values không? Vì sao?
6. Provenance và approved content version quan trọng thế nào?
7. Một scanner không tìm ra PII có chứng minh dataset Public không?
8. Nâng/hạ classification nên khác nhau ở bước review nào?
9. ABAC theo tag có dùng được cho mọi API/resource/cloud không?
10. Vì sao Kubernetes labels không tự tạo security boundary?
11. Custom SaaS tag có tự hạn chế guest links/API export không?
12. Copy A → B cần kiểm gì ngoài tag propagation?
13. Một export mới có thể nhận luôn approval của version cũ không?
14. Vì sao `SELECT *` làm data minimization dễ bị phá?
15. Nhãn có thể quyết định xóa invoice tự động không?
16. Vì sao backup cũ có thể làm PII đã xóa tái xuất hiện?
17. Drift đã được sửa ở tag có nghĩa ACL cũng đã đúng chưa?
18. Thế nào là `UNKNOWN_COVERAGE` trong báo cáo classification?
19. Role Finance được sửa cost tags có được hạ sensitivity không?
20. Chỉ số “100% tagged” có chứng minh compliance không?

**Đáp án nền tảng:** Nhãn là **metadata có phạm vi, nguồn, phiên bản và độ tin cậy**. Chính sách phải xét **actor–purpose–action–resource/field–tenant–context** rồi được thực thi ở PEP. Không kết luận từ tag một mình về bảo mật, retention, deletion hoặc data residency.

## 41. Anti-pattern thường gặp

**“Có tag Restricted là dữ liệu đã được bảo vệ.”** Tag không tự thay IAM, DLP, encryption hoặc server-side field projection.

**“Tài nguyên không có tag nghĩa là Public.”** Unknown là thiếu classification/evidence, cần review.

**“Mọi người được sửa tag vì chỉ là metadata.”** Tag được IAM/automation sử dụng có thể thành đường nâng quyền.

**“Chỉ gắn nhãn ở bucket đủ cho mọi object và field.”** Mixed data có granularity và retention khác nhau.

**“Gắn `PUBLIC` rồi tự cấp quyền public-share.”** Cần riêng public-release decision, exact artifact version và recipient/scope approval.

**“Có scanner và confidence cao thì bỏ owner review mọi trường hợp.”** FP/FN, hidden files, parser gaps và legal context vẫn tồn tại.

**“Scanner không đọc được file nên cho là clean.”** Đó là unobservable, không phải Public.

**“Một công thức tag dùng nguyên xi trên AWS, Azure, GCP, SaaS.”** Provider capability, syntax và access paths khác nhau.

**“Azure/GCP resource label luôn có tác dụng IAM data-plane.”** Phải kiểm điều kiện hỗ trợ đúng resource/API.

**“Kubernetes label `sensitive=true` tự chặn `kubectl logs` và Secrets.”** Kubernetes labels là metadata, cần PEP/RBAC/producer controls.

**“SaaS custom tag `confidential` chặn mọi API/guest exports.”** Kiểm native DLP/security feature và alternate paths.

**“Dữ liệu tới warehouse đã inherit nhãn nên không cần quét output.”** ETL/join/schema drift có thể đổi nội dung.

**“CSV xuất v4 vẫn được duyệt vì đã duyệt v3.”** Approval phải bind tới schema/content/version.

**“Hạ nhãn một nguồn tự mở public mọi bản copy.”** Mỗi copy có purpose, recipients và retention riêng.

**“Tag `temporary=true` đủ để xóa mọi backup đã cũ.”** Có thể phá PITR, DR và hồ sơ đang hold.

**“Link export hết hạn là file và bản tải đã biến mất.”** Artifact/recipient copies có vòng đời khác.

**“Nhãn và ACL ở region A tự chính xác ở region B.”** Cross-region/cross-account replication có semantics riêng.

**“Tag diff audit ghi nguyên giá trị cho tiện điều tra.”** Tạo bản sao PII/secret ngoài purpose.

**“Dùng tên người dùng và email làm owner tag.”** Tăng phát tán dữ liệu cá nhân qua billing/CI/IaC state.

**“Tag sửa thành công nghĩa DLP/IAM/retention đã thực thi.”** Cần post-change effective verification.

**“Báo 100% tagged dù không list được vài SaaS tenants.”** Coverage gap không được tự coi không có tài sản.

**“Chi phí giảm chứng minh minimization thành công.”** Có thể do xóa nhầm DR copy hoặc bỏ sót dữ liệu nguy hiểm.

**“Policy YAML đã merge nên đã bảo vệ production.”** Cần triển khai adapter/PEP, tests và audit trạng thái thực.

## 42. Checklist triển khai Cloud label/tag

- [ ] Có controlled taxonomy cho sensitivity, data categories, purpose, owner, retention, geo-policy và environment.
- [ ] Phân biệt resource tag, data classification label, SaaS custom tag và IAM/PEP policies.
- [ ] Unknown/unclassified không tự nhận Public.
- [ ] Có authoritative label registry chứa provenance, reviewer, evidence ref và version.
- [ ] Content changes/schema drift/ETL transformations kích hoạt reclassification hoặc review.
- [ ] Phân loại đủ cấp: account/resource, bucket/object, table/column, record/field và derived assets khi cần.
- [ ] Tag metadata không chứa raw email, phone, secrets, full account identifiers hoặc customer notes.
- [ ] Owner tags dùng opaque team refs; ownership succession được quản lý.
- [ ] Security tag mutations chỉ có workflow được phân quyền; downgrade có approval riêng.
- [ ] Caller-supplied tag và metadata trong HTTP/webhook không được dùng làm authority.
- [ ] Approval gắn asset/content/schema version, không dùng lại cho bản đã đổi field.
- [ ] Cloud capability matrix nêu rõ resource kinds, APIs, IAM tag condition support và limits.
- [ ] Khi provider thiếu field/tenant-level controls, có gateway/segregated storage/deny phù hợp.
- [ ] IaC/admission yêu cầu mandatory tags và safe defaults, không chỉ chờ review sau tạo resource.
- [ ] Có scan/discovery kiểm nhãn đúng với nội dung thực, gồm Office/PDF/OCR và nested files khi phù hợp.
- [ ] False positive/negative, encrypted/unsupported data được ghi với confidence/coverage.
- [ ] Dùng ABAC với trusted subject–resource–purpose–action, kết hợp record/tenant authorization.
- [ ] Tag `RESTRICTED` có PEP enforce raw view/export/public share/field masking theo policy.
- [ ] Query/filter/count theo hidden fields được review để tránh inference oracle.
- [ ] SaaS UI/API/guest links/sync/notifications và attachments có access policies thực.
- [ ] Kubernetes labels không bị nhầm với Secrets encryption, RBAC hoặc isolation.
- [ ] Cloud object/classification/retention tags không bị nhầm với effective IAM/KMS/lifecycle.
- [ ] Data contract cho exports có fixed field allowlist, version binding và final artifact scan.
- [ ] Copy/replica/warehouse/index/preview có lineage, target label và permission/retention review.
- [ ] Cross-region/cross-account target được kiểm IAM, KMS, region/purpose và data categories riêng.
- [ ] Retention tags chỉ trỏ đến approved schedule; legal hold/DR dependencies được review trước delete.
- [ ] Record/field deletion khác resource decommission; không xóa invoice vì contact hết mục đích.
- [ ] Restore áp current labels/permissions/deletion ledger trước serving.
- [ ] Event propagation có trusted source, versioning, idempotency, retry và reconciliation.
- [ ] Tag drift/missing labels/extra fields có owner, response và effective control verification.
- [ ] Label-change audit không chép raw tag values có PII/secret vào SIEM/ticket/CI.
- [ ] Billing/FinOps tags có namespace/quyền khác security governance tags.
- [ ] Monitoring có KPI quality/accuracy, field coverage, control mismatch, drift và copy disposition.
- [ ] Inventory bao phủ cloud accounts, regions, SaaS workspaces, backups, exports, test và owners.
- [ ] Các phần provider không thể scan/list được đánh dấu UNKNOWN chứ không coi sạch.
- [ ] Có negative tests cho tag tampering, stale approval, API bypass, schema drift, old copies, restore.
- [ ] Review/exception có approval, scope, expiry và chứng cứ áp dụng thực tế.
- [ ] Không đánh dấu control verified chỉ vì tag API update thành công.
- [ ] Không đưa tài liệu/cấu hình giáo dục vào production khi chưa thực hiện provider-specific validation và QA chuyên môn.

## 43. Tổng kết

**Cloud label/tag** là cầu nối giữa **kiểm kê tài sản, phân loại nội dung, xác định mục đích, giới hạn chia sẻ và vận hành vòng đời dữ liệu** trong môi trường đa cloud/SaaS. Nhãn có ích để tìm tài sản, định tuyến policy và phát hiện drift, nhưng **nó không phải lớp bảo vệ cuối**: người truy cập dữ liệu thực sự đi qua IAM, API, query, DLP, encryption, export, retention và restore paths cụ thể.

Một thiết kế đáng tin sử dụng **taxonomy rõ, data/field granularity phù hợp, authoritative registry, provenance, version-bound approvals, restricted tag mutations, policy-as-code và PEP thực sự**. Nó kiểm tra bản export, bản sao xuyên vùng, SaaS attachments, logs và backup, đồng thời không đặt PII/secret vào cloud metadata. Đối với record/field hết purpose, label dẫn tới **retention/deletion decision được ủy quyền**, chứ không biến thành lệnh xóa mọi tài sản cùng bucket.

**Tiêu chí cuối không phải “tất cả tài nguyên đều có tag”**, mà là **nhãn chính xác, đáng tin và luôn gắn đúng phiên bản; chỉ đúng dữ liệu được xử lý đúng mục đích, nơi và thời hạn; mọi action nhạy cảm có enforcement và bằng chứng hiệu lực; và mọi phần chưa thể kiểm chứng được ghi trung thực với owner cùng kế hoạch xử lý tiếp theo**.








