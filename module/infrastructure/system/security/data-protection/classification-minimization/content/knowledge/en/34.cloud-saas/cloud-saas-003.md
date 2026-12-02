# Object storage policy

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích **object storage policy**: hệ thống quy tắc xác định **dữ liệu nào được lưu, do ai sở hữu, ai được thao tác, dùng vào mục đích nào, tại đâu, trong bao lâu và được xóa/khôi phục theo điều kiện nào**.
- Phân biệt **bucket/container, object key, object body, metadata, tag/label, version, generation, storage tier, replica, event, log và backup**; nhận diện trường có thể chứa thông tin cá nhân ngay cả khi object body đã mã hóa.
- Thiết kế **inventory, classification, purpose binding, tenant isolation, IAM/resource policy, public access restriction, encryption, key management, retention và deletion** cho object storage.
- Phân biệt **identity policy, resource policy, organizational guardrail, network condition, object ACL, application authorization, provider retention lock** và giới hạn của từng lớp.
- Thiết kế đường **upload → quarantine → validation/scanning → classification → authorized publication** và đường **download/egress** theo nguyên tắc deny-by-default, least privilege, need-to-know.
- Đánh giá **presigned URLs, bearer capabilities, CDN caching, public buckets, object metadata/filenames, replication, multi-region, SaaS connectors và external processors**.
- Giải thích đúng **versioning, delete marker, current/noncurrent versions, soft delete, immutable retention, legal hold, lifecycle expiration và cryptographic erasure**; không coi một response thành công là bằng chứng mọi bản sao đã biến mất.
- Thiết kế **deletion manifest, per-target verification, tombstone/source revision, backup restore gate và evidence** để ngăn dữ liệu đã xóa bị phục hồi hoặc reindex trở lại.
- Viết ví dụ minh họa bằng **YAML policy, JSON Schema, SQL, Java/Spring Boot và Python dry-run**, phân biệt ý định chính sách với enforcement thực.
- Thực hành **threat modeling, synthetic canary, negative tests, kiểm tra drift, incident response, metrics và review thay đổi** trước khi mở truy cập hay mở rộng SaaS.

Bài thuộc chương **Cloud và SaaS** của mô-đun **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Mô-đun hướng tới thiết kế chính sách phân loại và tối thiểu hóa dữ liệu qua kiểm kê, gắn nhãn nhạy cảm, xác định purpose/phạm vi chia sẻ, masking, hạn chế thu thập, retention, xóa và bảo vệ logs/bản sao/test data trong toàn vòng đời. **Object storage policy** là cách chuyển các mục tiêu đó thành quyết định có thể thi hành trên object/blob: **không đủ để một bucket được gọi là private; phải quản trị cả bản gốc, versions, URLs, keys, log, replica, CDN, file export, processor và restore**.

## 1. Object storage policy là gì?

**Object storage** lưu một đối tượng dưới dạng nội dung (body), một key/ID trong namespace, cùng metadata và các thuộc tính quản lý. Các dịch vụ phổ biến có thể dùng mô hình **bucket** hoặc **container**. Object storage thường dùng cho ảnh, PDF, hồ sơ tải lên, exports, backups, analytics datasets, logs, OCR outputs, AI/RAG documents và static assets.

**Object storage policy** là tập quy tắc có owner, version, trạng thái phê duyệt và cách áp dụng nhằm trả lời:

1. Loại dữ liệu và phân loại nào được đưa vào namespace nào?
2. Object thuộc tenant, subject, case hoặc processing activity nào?
3. Ai có thể `list`, `read`, `write`, `tag`, `copy`, `share`, `delete`, `restore` hoặc `change retention`?
4. Chính sách được thực thi ở application, IAM, resource policy, gateway, KMS, lifecycle và producer/consumer nào?
5. Có cho phép anonymous/public, cross-account, cross-region, CDN hoặc vendor truy cập không?
6. Dữ liệu phải được bảo vệ bằng encryption/TLS và key scope nào?
7. Khi nào hết mục đích hoặc retention, có hold hoặc lock không?
8. Versioning, snapshot, replica, cache, exports và backup được xử lý ra sao?
9. Chứng cứ nào xác nhận thao tác thực thi và kiểm chứng trên từng bản?
10. Nếu kiểm soát không xác minh được thì fail-safe, báo cáo và escalation thế nào?

Một policy chỉ ghi `bucket.private=true` chưa nói gì về quyền cấp presigned GET, quyền của workload identity, phiên bản cũ, CDN cache, bucket replication hoặc file đã export.

### Mô hình nguyên tắc

**Đúng người/công việc + đúng mục đích + đúng object/version/tenant + đúng hành động + đúng thời hạn + đúng nơi nhận + bằng chứng kiểm chứng.**

Đây là một **mô hình thiết kế**, không phải cú pháp chính sách của một cloud provider cụ thể.

## 2. Những thành phần cần phân biệt

| Thành phần | Vai trò | Rủi ro về phân loại và tối thiểu hóa |
| --- | --- | --- |
| **Bucket/container** | Namespace, cấu hình quản lý/tài nguyên | Policy quá rộng cho nhiều loại dữ liệu |
| **Object key/blob name** | Tên dùng truy xuất | Có thể chứa email, số giấy tờ, tenant thật |
| **Object body** | Ảnh, PDF, JSON, Parquet, text, binary | PII, secret, dữ liệu nhạy cảm phi cấu trúc |
| **Object metadata** | Content type, custom fields, timestamps | Có thể chứa raw identifiers, tên, tags suy luận |
| **Object tags/labels** | Dữ liệu hỗ trợ phân loại/lifecycle | Nếu người upload tự đặt, có thể bị giả mạo |
| **Version/generation** | Phiên bản vật thể lưu | Bản cũ giữ raw sau khi bản mới được mask |
| **Delete marker** | Trạng thái xóa logic của current object ở một số hệ | Không chứng minh older versions đã hết |
| **Storage tier** | Hot/cold/archive/instant retrieval… | Tier không tự là retention |
| **Replica/cross-region copy** | Khả năng phục hồi và phân phối | New location/recipient/retention boundary |
| **Event notification** | Thông báo object đã tạo/đổi/xóa | Có thể trễ/lặp/sai thứ tự |
| **Access URL/capability** | Đường truy cập signed/temporary | Có thể bị forward hoặc nằm trong log |
| **Inventory/evidence** | Bản đồ object, versions, jobs | Metadata vẫn cần quyền và retention |
| **Backup/restore copy** | Dùng phục hồi | Có thể tái xuất dữ liệu đã xóa |

Không suy rằng object content đã mã hóa thì object key, metadata, tags hoặc access log cũng trở thành không nhạy cảm. **Control plane và data plane có những mặt lộ thông tin khác nhau**.

## 3. Phạm vi object storage trong mô-đun bảo vệ dữ liệu

Các nhóm thường gặp:

- **Raw uploads:** ảnh giấy tờ, hợp đồng, đính kèm ticket, biểu mẫu.
- **Processing intermediates:** OCR text, resized images, thumbnail, split/chunks.
- **Business exports:** CSV, PDF, bản tải xuống của người dùng.
- **Analytics/AI:** Parquet datasets, embeddings, feature snapshots, evaluation assets.
- **Application assets:** static files, public images, build artifacts.
- **Security/operations:** logs, crash diagnostics, audit exports.
- **Recovery:** backups, DR snapshots, object versions, replicas.
- **Test/development:** fixtures, temporary restored data, CI artifacts.
- **External/SaaS:** provider-managed attachments, exports, vendor quarantine.

Không nên áp một rule chung cho tất cả. Một static image công khai có thể cần truy cập khác hồ sơ xác minh restricted; một backup immutable cần retention khác file export tạm. Nhưng **mọi nhóm phải được inventory** và có owner, purpose, classification, access, location, retention.

### Ví dụ ba namespace

| Namespace minh họa | Nội dung | Truy cập/phạm vi |
| --- | --- | --- |
| `public-assets` | Ảnh sản phẩm đã duyệt công khai | Public distribution có kiểm soát |
| `restricted-identity` | Ảnh và OCR của hồ sơ xác minh | Application-mediated, tenant/case/purpose checks |
| `temporary-case-export` | File kết xuất một lần | Restricted download, TTL và recipient tracking |

Các tên bucket chỉ là minh họa. **Không lấy việc tên có chữ `restricted` làm bằng chứng security policy đã được áp dụng**.

## 4. Threat model cho object storage

Cần xác định tác nhân, tài sản, đường truy cập và hậu quả.

| Tình huống | Đường tấn công/lỗi | Tác động |
| --- | --- | --- |
| Public read ngoài ý muốn | Bucket/object policy hoặc CDN mở | Lộ object contents |
| Cross-tenant access | Object key do client tự truyền, không check tenant | Đọc file của tenant khác |
| Privilege escalation | Workload có `List/Get/Delete` toàn bucket | Quyền rộng hơn purpose |
| Presigned URL leakage | URL nằm trong logs, referrer, ticket, chat | Bất kỳ ai có URL còn hiệu lực có thể dùng |
| Data overcollection | Upload nguyên hồ sơ khi chỉ cần status | Bản raw tồn tại ở nhiều nơi |
| Metadata leak | Key chứa email/số ID trong access logs | PII lộ dù object private |
| Supply chain/vendor | OCR/AI connector nhận toàn file | Chia sẻ ngoài contract |
| Malicious upload | File giả Content-Type, active content, malware | Ảnh hưởng xử lý/người tải |
| Key misuse | KMS permissions quá rộng, key backup không quản | Giải mã trái quyền hoặc mất recovery |
| Ransomware | Delete/overwrite versions, sửa lifecycle | Mất dữ liệu/khả năng restore |
| Retention bypass | Client sửa tag `expire_now` hoặc `public` | Xóa nhầm/để lộ data |
| Delete misreporting | Chỉ xóa current marker | Older versions tồn tại |
| Restore reintroduction | Snapshot cũ hồi sinh object đã xóa | Truy cập trái retention/purpose |
| AI/RAG leakage | Chunk/vector metadata giữ raw | Retrieval trái quyền |
| Logging/monitoring | Debug log URL/payload | Bản sao nhạy cảm ngoài data store |

### Trust boundaries

**Browser/mobile → upload gateway → quarantine namespace → processor → approved object storage → authorized reader → external recipient/CDN** là chuỗi các ranh giới tin cậy. Mỗi ranh giới phải có enforcement và evidence riêng. Authentication của browser không tự cấp quyền đọc file sau khi token hết hiệu lực; một provider returning success cũng không tự chứng minh các bản sao ở ranh giới khác đã xử lý.

## 5. Data inventory: object nào thuộc ai?

Một **object inventory** quản lý định danh logic và quan hệ vật lý, không chỉ prefix/tên bucket.

| Thuộc tính | Câu hỏi |
| --- | --- |
| `object_ref` | Định danh opaque của asset |
| `bucket_ref`, `location_ref` | Nằm ở namespace/account/region nào? |
| `object_version_ref` | Chính xác version/generation nào? |
| `source_asset_ref` | Nguồn business/case/subject nào? |
| `tenant_ref` | Thuộc tenant nào? |
| `purpose_ref` | Được thu thập/sử dụng để làm gì? |
| `classification_ref` | Nhãn cấp object và field |
| `owner_ref` / `steward_ref` | Ai quyết định/triển khai policy? |
| `schema/media_type_ref` | Kiểu nội dung theo kiểm tra, không tin client |
| `lineage_refs` | OCR/thumbnail/export/index/AI artifacts |
| `recipient_refs` | Bên thứ ba/scope đã nhận |
| `policy_ref` / `version` | Retention/access/sharing policy nào? |
| `created_at`, `effective_at` | Mốc sinh và hiệu lực |
| `retention_due_at`, `hold_ref` | Có đủ điều kiện xử lý không? |
| `encryption_key_scope_ref` | Cách quản key (không log secret) |
| `replica_refs`, `backup_refs` | Bản sao có inventory riêng |
| `latest_evidence_ref` | Quyết định/thao tác/verification |

**Không đưa PII vào chính object key để thuận tiện quản lý**. Bản đồ `opaque_ref → subject/case` phải nằm trong hệ có quyền/retention được quản trị; nó vẫn là tài sản nhạy cảm.

## 6. Thiết kế key/namespace không lộ dữ liệu cá nhân

Một object key dễ mắc lỗi:

```text
tenantA/nguyen-van-a/012345678901/identity-front.jpg
exports/demo.user@example.test/2026-11-30.csv
cases/phone-000-000-0123/ocr.json
```

Dù file là private, key có thể đi vào:

- Provider access logs và inventory lists.
- Presigned URLs, browser history/referrer.
- Application traces, exception messages.
- Event notification và queue/DLQ.
- Monitoring dashboards, billing analytics.
- Support screenshots/tickets.
- Replication job manifests.
- CDN URL logs.

### Khuyến nghị

```text
restricted-identity/{opaque-tenant-ref}/{opaque-case-ref}/{random-object-ref}
temporary-export/{opaque-tenant-ref}/{random-export-ref}
derived-ocr/{opaque-tenant-ref}/{source-ref}/{revision-ref}
```

**Những placeholders này không phải object key thật.** Sử dụng opaque, khó đoán IDs, hạn thông tin trong key, và không đặt `email`/`phone`/`identity_number` vào path. Tuy nhiên **khó đoán không thay authorization**: dù attacker không biết ID, vẫn phải xác thực actor/tenant/action.

### Key naming còn ảnh hưởng lifecycle

Prefix theo classification/purpose có thể giúp route tới đúng vault/policy, nhưng không được chỉ dựa vào prefix có thể bị client tự chọn. Khi đổi classification hoặc chuyển object, cần xét **copies, versions, ACL và retention** cùng lúc.

## 7. Metadata và tags là một lớp dữ liệu nhạy cảm

Một file chỉ có key opaque nhưng metadata lại ghi:

```json
{
  "x-meta-owner-email": "demo.user@example.test",
  "x-meta-document-number": "SYNTHETIC-ID-123",
  "x-meta-classification": "PUBLIC"
}
```

Metadata có thể lộ qua `HEAD`/list APIs hoặc provider diagnostics tùy quyền và công nghệ. Một tag `classification=PUBLIC` do uploader tự đặt không đáng tin để thay nhãn do server quyết định.

### Policy metadata an toàn hơn

```json
{
  "assetRef": "DOC-DEMO-104",
  "tenantRef": "TENANT-DEMO-A",
  "classificationRef": "RESTRICTED_IDENTITY",
  "purposeRef": "CASE_VERIFICATION",
  "policyVersion": 3,
  "state": "QUARANTINED"
}
```

Dữ liệu này vẫn có khả năng liên kết tới người qua mapping nên phải được bảo vệ. **Labels từ request chỉ là đề xuất**; policy engine/data owner cần kiểm soát authoritative classification.

### Phân biệt metadata trong DB và provider tags

Provider có thể giới hạn kích thước/kiểu tag, có eventual update behavior hoặc không cho đọc tags ở mọi event như mong muốn. Giữ **authoritative classification/lifecycle state** trong registry có quyền, đồng bộ sang object tags khi cần automation, rồi kiểm drift. Không coi một custom tag là chứng cứ duy nhất cho phép read/share/delete.

## 8. Các lớp chính sách và thứ tự đánh giá

Object access có thể đi qua nhiều lớp:

```mermaid
flowchart TD
  REQ["Authenticated actor / workload + action"] --> APP["Business authorization: tenant, case, purpose"]
  APP --> DEC{"Decision ALLOW?"}
  DEC -- "Không" --> DENY["Deny + metadata audit"]
  DEC -- "Có" --> ID["Identity policy / session scope"]
  ID --> RES["Resource/bucket/object/access-point policy"]
  RES --> ORG["Organization/guardrail constraints"]
  ORG --> NET["Network/TLS/endpoints, service boundary"]
  NET --> KEY["KMS/decryption permissions nếu cần"]
  KEY --> OBJ["Object/version operation"]
  OBJ --> OBS["Outcome + per-target evidence"]
```

Sơ đồ là **mô hình khái niệm**, **không diễn tả thứ tự/thuật toán hợp nhất chính sách chính xác của từng cloud**. Một số hệ dùng union/intersection, deny overrides, scope restrictions, conditional grants hoặc thiết kế ACL khác. Đọc cơ chế provider đang dùng trước khi triển khai.

### Cần phân biệt

- **Application business authorization:** actor có được xem case này theo tenant/assignment/purpose không?
- **Identity policy:** workload/service role có được phép gọi storage API?
- **Resource policy:** tài nguyên cho phép/từ chối principal nào trong context nào?
- **Organizational guardrail:** cấm một loại thao tác/cấu hình ở phạm vi rộng.
- **KMS authorization:** cho phép dùng encryption key nhưng không tự cấp quyền đọc object.
- **Network control:** chỉ định endpoint/TLS/egress path, không đồng nghĩa user đủ quyền business.
- **Retention/lock:** có thể cấm xóa/ghi đè dù role được cấp `DeleteObject`.
- **Application lifecycle state:** object còn quarantined/deleted/restricted, phải chặn serving ngay cả khi bytes tồn tại.

**Một service account được cloud phép `GetObject` không có nghĩa mọi user được phép yêu cầu service account đọc bất kỳ object nào.** Đó là ranh giới giữa cloud IAM và business authorization.

## 9. Phân quyền theo hành động, không gộp tất cả thành “storage access”

| Action | Mục tiêu | Quyền rủi ro cần review |
| --- | --- | --- |
| List names | Khám phá object keys | Có thể lộ metadata/tenant tồn tại |
| Read/Get | Đọc body một version | Direct PII disclosure |
| Head/metadata | Đọc metadata | Linkable PII/classification |
| Put/Upload | Tạo object | Malicious content/overcollection |
| Tag/metadata update | Thay thông tin policy | Bypass retention/classification nếu tin tag |
| Copy | Tạo bản mới | Out-of-scope sharing/retention |
| Delete current | Xóa/che current | Old versions có thể còn |
| Delete version | Xóa version cụ thể | Recovery/legal hold/immutability |
| List versions | Khám phá lịch sử | Expose bản nhạy cảm đã thay |
| Change lifecycle | Đổi hết hạn/copy | Xóa sớm hoặc giữ quá lâu |
| Change bucket policy | Mở public/cross-account | Blast radius cao |
| Manage replication | Copy tới vùng khác | Data residency/recipient boundary |
| Set/release legal hold | Thay nghĩa vụ giữ | Tác động compliance và evidence |
| Restore archived object | Làm bytes có thể đọc lại | Reintroduce deleted/outdated data |
| Key management | Encrypt/decrypt/rotate/destroy | Data exposure hoặc mất recoverability |
| Generate signed URL | Cấp capability đọc/ghi | Bypass trực tiếp UI authz sau khi phát hành |
| Export/download | Đưa file ra ngoài | Offline copies và recipient scope |

### Tách vai trò

- Uploader: chỉ tạo object ở **quarantine** và scope đã cấp.
- Scanner/transformer: chỉ đọc vùng quarantine, ghi bản sạch có version/source ref.
- Application reader: chỉ đọc thông qua request được kiểm quyền.
- Exporter: chỉ tạo bản tối thiểu theo purpose và recipient.
- Lifecycle worker: chỉ thao tác theo manifest đã được duyệt, không quản trị bucket policy rộng.
- Security/retention administrator: quản lifecycle/lock theo separation of duties.
- Auditor: đọc metadata evidence có scope; **không mặc nhiên đọc raw file**.

Một **role tên `storage-admin` không phải bằng chứng least privilege**; cần liệt kê allowed actions/resources và constraints thực tế.

## 10. Public access là quyết định xử lý dữ liệu, không phải tuỳ chọn tiện lợi

Một object có thể thành public qua:

- Bucket/container policy.
- Object ACL (nếu provider/kiến trúc còn dùng).
- Anonymous access settings.
- CDN origin/public distribution configuration.
- Static website endpoint.
- Cross-account grants và weak access restrictions.
- Access point/proxy/gateway.
- Publicly reachable presigned URL được chia sẻ rộng.
- Application endpoint `GET /files/{id}` không kiểm authorization.

### Nguyên tắc

1. **Private by default** cho dữ liệu nội bộ/nhạy cảm.
2. Chỉ đưa asset có classification và purpose được phê duyệt public vào **public distribution path**.
3. Không dùng một bucket chứa cả restricted documents và website assets khi policy quá khó tách/kiểm.
4. Áp account/org-level public-access guardrails khi công nghệ hỗ trợ.
5. Dùng policy tests/static analysis và kiểm configuration drift.
6. Kiểm cả CDN, edge/origin, signed URL và application endpoints.
7. Phân biệt public access thật với **đường tải tạm thời có capability**.
8. Không để uploader quyết định `public=true` mà không qua server-side policy.

**Một object private nhưng API gateway trả nội dung không kiểm tenant vẫn lộ.** Cloud public-access-block chỉ là một lớp.

## 11. Tenant isolation và object ownership

Một pattern nguy hiểm:

```text
GET /api/files?key=tenant-B/case-91/document.jpg
Authorization: authenticated tenant-A user
App uses one privileged service account GetObject(key)
```

Nếu app chỉ kiểm user đã login rồi đọc key, đây là nguy cơ **IDOR/cross-tenant disclosure**. Object key không phải capability cấp quyền business.

### Mô hình an toàn hơn

1. Client gửi `assetRef` opaque, không tùy ý chọn physical key.
2. Server xác thực actor/tenant/resource/action/purpose.
3. Registry map `assetRef → owned object key + version + classification`.
4. Kiểm lifecycle state: quarantined, restricted, active, deleted, hold.
5. Service chỉ gọi storage API với key/version đã resolve.
6. Không cho user tự đặt tenant/ref nhạy cảm trong metadata.
7. Đối chiếu quyền khi issue signed URL và khi serving qua proxy, hiểu rằng URL đã phát có ngữ nghĩa capability.
8. Audit decision/result theo metadata tối thiểu.
9. Test keys/IDs bị hoán đổi giữa tenants.
10. Với shared bucket, role/backend must restrict prefix/object scope, nhưng **prefix không thay registry ownership validation**.

### Shared bucket vs per-tenant bucket

| Thiết kế | Ưu điểm | Đánh đổi |
| --- | --- | --- |
| Shared bucket, tenant prefixes | Ít resources, vận hành đơn giản hơn | Need robust key construction, IAM/prefix scoping, registry |
| Per-tenant bucket/container | Isolation policy/quota/location dễ tách trong vài use case | Nhiều resources, lifecycle và operations phức tạp |
| Per-classification namespace | Tách public/internal/restricted | Cần classification propagation và migration |
| Per-purpose/retention namespace | Hạn reuse và lifecycle khác nhau | Copy/move giữa scopes phải audit |
| Per-key compartment | Hạn blast radius mã hóa | Quản trị KMS/recovery phức tạp |

Không có một cấu trúc đúng cho mọi tenant; quyết định theo risk, constraints, quotas, scale, data residency và khả năng chứng minh. **Isolation có thể ở nhiều lớp**, đừng suy chỉ từ kiến trúc tên bucket.

## 12. Upload: giới hạn ngay trước khi object được lưu

Một API upload có thể vô tình nhận:

- Ảnh giấy tờ khi use case chỉ cần status.
- PDF chứa nhiều trang hơn mục đích.
- ZIP/archive có nested PII, path traversal hoặc malware.
- Blob rất lớn gây denial of service/cost.
- File có Content-Type giả và extension không tương ứng.
- File chứa active content, script, macro hoặc polyglot.
- Filename chứa email/ID, được ghi thành object key.
- Metadata do client tự khai classification thấp.
- Checksum/hash cố ý trùng? Không dùng hash đơn lẻ làm authorization.
- Unapproved file đi thẳng tới public bucket.

### Upload contract

| Kiểm soát | Câu hỏi |
| --- | --- |
| Purpose | Upload phục vụ workflow nào, còn hợp lệ không? |
| Actor/tenant | Ai được tạo asset cho resource nào? |
| Allowed media types | Được phép những loại file nào sau inspection? |
| Content-size bound | Giới hạn theo từng workflow/account? |
| Number of files | Có quota và rate limit? |
| Field minimization | Có cần toàn file hay chỉ kết quả/trường? |
| Filename/key policy | Không dùng raw user-provided filename |
| Quarantine | Chưa scan/validate thì có được read/share? |
| Encryption/location | Vùng lưu đúng class và region? |
| Retention | Hết hạn theo trigger nào? |
| Downstream processors | OCR/AI vendor đã duyệt? |
| Audit | Có request/asset ref nhưng không log nội dung? |

Không dùng **client-supplied MIME type hoặc tag** làm chứng cứ nội dung đã được kiểm. File types và rủi ro cần validation phù hợp công nghệ.

## 13. Pipeline quarantine, scanning và publication

```mermaid
flowchart TD
  CLIENT["Client request to upload"] --> AUTH["Authn + resource/tenant/purpose authz"]
  AUTH --> TOKEN["Scoped upload capability or server-mediated upload"]
  TOKEN --> Q["Private quarantine object"]
  Q --> EVT["Object event / job dispatch"]
  EVT --> INS["Validate size,type,format; malware/content rules"]
  INS --> CLASS["Authoritative classification + retention policy"]
  CLASS --> DEC{"Approved and purpose valid?"}
  DEC -- "Không" --> REJ["Reject/restrict; lifecycle cleanup + evidence"]
  DEC -- "Có" --> DER["Create minimal derived object if needed"]
  DER --> PUB["Publish to approved private serving scope"]
  PUB --> ACL["Read path rechecks authorization"]
  Q --> TTL["Quarantine TTL / orphan cleanup"]
  REJ --> TTL
  PUB --> EVID["Lineage, version, scanner result and audit metadata"]
```

### Các điểm dễ sai

- Upload event có thể gửi **lặp, trễ hoặc đảo thứ tự**; scanner phải idempotent và ràng source version.
- Uploader không được xem raw `quarantine` như file đã được duyệt.
- Nếu scanner timeout, không mặc định publish.
- Nếu scan report bị sửa, cần biết nguồn/trust và signature/receipt theo risk.
- Malware scanning không có nghĩa content đã đạt purpose/minimization.
- OCR có thể sinh bản text mới; phải có classification, ACL, retention riêng.
- Quarantine object cũng có backup/version, cần expiry và cleanup.
- Publication không nên copy raw thêm nhiều lần khi chỉ cần minimal derived output.
- Upload capability không được cho phép tự đặt ACL/tag/retention có hiệu lực.
- Thao tác không thành công phải không làm lộ raw error vào logs/alerts.

### “Safe to serve” khác “safe to process”

Một ảnh có thể không có malware nhưng chứa dữ liệu cá nhân ngoài scope. Kết quả scan sạch **không cấp quyền** đưa ảnh đó vào dataset analytics hoặc gửi tới model provider.

## 14. Presigned URL: một capability ngắn hạn, không thay quyền

**Presigned URL** cho phép người cầm URL thực hiện một hành động đã được ký/ủy quyền theo giới hạn của cơ chế provider. Dùng được cho upload/download tối ưu bandwidth, nhưng URL là **bearer capability**: người khác có được URL khi còn hiệu lực có thể truy cập theo scope của nó.

### Cần giới hạn

- Action `GET`, `PUT` hoặc operation cụ thể, không mở mọi quyền.
- Key/object/version chính xác đã được server resolve.
- Expiry ngắn theo use case, không dùng “một tháng cho tiện” nếu không cần.
- Method và các headers/conditions được ký theo provider thực tế.
- Content length/type constraints khi dùng phương thức hỗ trợ.
- Không cấp URL cho object ở state QUARANTINED/RESTRICTED ngoài purpose.
- User authorization tại thời điểm issue.
- Response caching, browser history, referrer, logs, sharing UI.
- Khả năng revoke có thể có giới hạn; cần kết hợp deny/rotate/move/revoke identity hoặc design proxy khi cần.
- Không đặt URL đầy đủ vào log, email, ticket, analytics event.
- Đánh giá tenant boundary và các bản tải offline.

### Vấn đề revoke

Một URL ký còn hạn có thể vẫn hoạt động **ngay cả khi user bị revoke quyền ứng dụng**, tùy credential, policy và cách provider xác thực lúc sử dụng. **Đừng giả định app permission update sẽ tức thì vô hiệu hóa URL đã phát.** Với nội dung rất nhạy cảm cần revoke nhanh, có thể dùng application-mediated download với kiểm quyền ở mỗi request, short-lived capability, hoặc kiến trúc có revoke mechanism được kiểm thử.

## 15. Quy trình phát URL tải xuống đúng scope

Ví dụ luồng **GET document**:

1. Client yêu cầu xem `assetRef`, không truyền physical key.
2. Backend xác thực user và kiểm tenant, case assignment, purpose, classification.
3. Kiểm object state/version/expiry/hold/deletion ledger.
4. Chọn chính xác object version được phục vụ, không mặc định lấy old version.
5. Quyết định phương thức: proxy response hoặc scoped temporary GET URL.
6. Bật TLS, kiểm content disposition/content type.
7. Hạn browser/proxy/CDN cache theo độ nhạy, biết rằng tải xuống offline không thể thu hồi tuyệt đối.
8. Ghi metadata audit `actorRef, assetRef, action, policyRef, decision, outcome`.
9. Không log URL đầy đủ, response body hoặc user identity raw.
10. Theo dõi downloads bất thường, rate limiting và expiration.

### Header và filename

Filename từ user hoặc metadata có thể chứa PII, CRLF hoặc ký tự gây lỗi hiển thị. Khi trả file, dùng tên tải xuống **được chuẩn hóa, escape đúng cú pháp và không chứa dữ liệu cá nhân nếu không cần**. MIME sniffing/inline rendering cần xem rủi ro active content; đôi khi `attachment` và content security restrictions phù hợp hơn phục vụ trực tiếp.

### Egress vẫn là xử lý dữ liệu

Chỉ cần một URL chia sẻ ngoài hợp đồng là có thể tạo recipient mới. Presigned URLs hỗ trợ quyền kỹ thuật, nhưng **không thay purpose/recipient approval và retention**.

## 16. CDN, caching và truy cập gián tiếp

Dữ liệu có thể đi qua:

- CDN edge cache.
- Reverse proxy cache.
- Browser/mobile cache.
- Web service cache hoặc download accelerator.
- API response logs/traces.
- Analytics SDK capture URL.
- PDF preview/thumbnail service.
- Search indexes và signed link previews.
- Email/chat preview bots tự tải file.

### Những câu hỏi cần trả lời

1. CDN có cần thiết với dữ liệu restricted không?
2. Origin private nhưng CDN có đường public bypass authz không?
3. Signed CDN URL/cookie có TTL/scope phù hợp không?
4. Cache key có vô tình bỏ yếu tố authz/tenant khiến người khác nhận cached response?
5. Khi revoke/xóa, có invalidation và evidence không?
6. Object cũ ở origin versions có thể được edge fetch lại không?
7. Link preview robot có được đọc file nhạy cảm không?
8. Headers caching có phù hợp file xuất riêng từng người không?
9. Downloads đã lưu offline có được kiểm soát bằng contract/UI warnings không?
10. Có logs/bản sao tại CDN vendor và retention gì?

**Xóa object ở origin không tự làm mọi edge cache/bản tải trước đó biến mất.** Cần quản trị CDN và downstream recipients như một phần của copy inventory.

## 17. Encryption at rest và in transit

Object storage thường hỗ trợ mã hóa ở mức dịch vụ/nền tảng, transport TLS và cơ chế key management. Nhưng **encryption là một lớp**, không thay minimization, tenant authorization, retention hoặc sharing policy.

| Kiểm soát | Giảm rủi ro | Không tự giải quyết |
| --- | --- | --- |
| TLS/HTTPS | Lộ dữ liệu trên đường truyền | App/user có quyền sai |
| Server-side encryption | Lộ media/storage tùy threat model | Service account đọc trái quyền |
| Customer-managed KMS key | Phân quyền, audit/rotation theo khả năng | Mọi copy dùng cùng key hoặc plaintext export |
| Client-side encryption | Provider khó thấy plaintext trong một số thiết kế | Quản lý key, search/preview, metadata leakage |
| Per-tenant/per-purpose keys | Giảm blast radius khi phù hợp | Chi phí vận hành, key restore và mapping |
| Envelope encryption | Cách phân cấp dữ liệu và key | Không tự tạo retention/deletion |
| Object versioning | Chống overwrite/xóa nhầm | Giữ old sensitive versions lâu hơn |
| Immutable lock | Ngăn phá backup ngoài ý muốn | Xung đột khi cần xóa chọn lọc |

### Những điều phải kiểm

- Encryption đã áp dụng cho **mọi object/version/replica/tier** hay chỉ bản mới?
- Cấp key/decrypt permission cho principal nào và scope ra sao?
- Có quyền đọc via service proxy bypass app authorization không?
- Cross-region copy có key riêng không?
- Logs/metadata không được bảo vệ cùng cách với body ở đâu?
- Key rotation và recovery của backup được kiểm thử chưa?
- Keys/secrets có bị log vào config/CI/SDK diagnostics không?
- Provider managed keys và customer managed keys khác trách nhiệm gì?
- Presigned GET URL vẫn cung cấp plaintext cho bearer theo quyền được ký.

Không tuyên bố “KMS encryption enabled” đồng nghĩa object không bị lộ; cần **access, policy, metadata, egress và lifecycle controls**.

## 18. KMS, key rotation và cryptographic erasure

**Mã hóa dữ liệu** và **quyền sử dụng khóa** là hai cơ chế độc lập có liên quan. Một role có thể gọi object API nhưng không được decrypt do key policy; ngược lại có quyền với key không mặc nhiên tạo quyền đọc object.

### Nội dung một chính sách key

- Key hierarchy và purpose: dùng cho object nào, tenant/classification nào?
- Ai được encrypt/decrypt/generate data keys?
- Ai được rotate/disable/schedule deletion hoặc quản key policy?
- Khóa dùng ở region/replica/vault nào?
- Bản backup key/old key versions được giữ khi nào?
- Cơ chế recover từ disaster với separation of duties?
- Có external KMS/HSM hoặc tenant-managed key không?
- Các audit events về decrypt/use/rotation có metadata PII không?
- Cryptographic key destruction có làm mất dữ liệu khác đang phải giữ không?
- Tình trạng revocation của URL/role thay đổi sau key policy update thế nào?

### Crypto erasure không phải “nhấn nút disable key”

Một object được mã hóa theo một DEK có thể trở nên không giải mã được nếu **mọi bản khóa cần thiết thực sự không còn khả năng phục hồi** và không có plaintext/exports khác. Nhưng:

1. Key/DEK có thể được backup, wrapped hoặc replicated.
2. Một key dùng chung có thể đang bảo vệ những objects vẫn cần giữ.
3. Provider có thể quản retention/caching của key versions theo quy tắc riêng.
4. App, CDN, clients hoặc processors có thể đã tạo plaintext copies.
5. Disable key có thể đảo ngược, không tương đương destroy.
6. Xóa key quá sớm có thể phá nghĩa vụ khôi phục hoặc chứng cứ còn hold.

Vì vậy **`key_disabled`, `KMS denied` hoặc `crypto_erase_requested` không phải bằng chứng mọi bản dữ liệu đã xóa vật lý**. Ghi chính xác key scope, copy scope, trạng thái và method đã kiểm.

## 19. Versioning: bản hiện tại không phải tất cả các bản

Object versioning hữu ích để phục hồi overwrite/delete nhầm, nhưng có thể kéo dài thời gian giữ nội dung đã sửa hoặc bị xóa.

### Tình huống

```text
DOC-DEMO-104:
  v1: raw identity image
  v2: rotated/cropped image
  v3: masked image
  v4: delete marker (nếu provider hỗ trợ cơ chế này)

GET current -> có thể trả không tìm thấy
GET/list older versions -> v1,v2,v3 vẫn có thể tồn tại
```

Ngữ nghĩa version/generation/delete marker phụ thuộc provider. Trường hợp trên là mô hình **một dịch vụ hỗ trợ versioning với delete marker**, không phải mô tả mọi cloud.

### Chính sách phải nêu

- Có bật versioning trên namespace không?
- Version IDs/generations được inventory và bảo vệ thế nào?
- Ai được đọc old versions ngoài quyền đọc current?
- Current/noncurrent versions giữ bao lâu, tính từ mốc nào?
- Lifecycle rules áp riêng cho previous versions?
- Retention lock và legal hold ở version-level hay object-level theo provider?
- Khi reclassify/mask, có cần xử lý old raw versions không?
- Copy/replication tạo version mới ra sao?
- Nếu muốn delete, thao tác vào key hay version cụ thể?
- Những versions nào còn dùng cho recovery obligation?

**Đọc được phiên bản cũ có thể khiến masking ở phiên bản mới vô hiệu về mặt bảo vệ dữ liệu** nếu người dùng vẫn có `get version`. Phân quyền version history cần hẹp.

## 20. Delete marker, soft delete và logical deletion

Các dạng “xóa” không đồng nhất:

| Cơ chế | Điều có thể xảy ra | Chưa chứng minh |
| --- | --- | --- |
| App DB status `DELETED` | Business API ngừng hiển thị | Object body đã bị xử lý |
| Object delete marker | Current key bị che | Older versions đã purge |
| Version-specific deletion | Version được chọn bị xử lý | Replica/offsite/backup đều biến mất |
| Soft delete/undelete window | Cho phép phục hồi có điều kiện | Không còn copies |
| Lifecycle expiration | Đến hạn hoặc service lên lịch | Delete đã hoàn thành tại thời điểm đúng |
| Immutable retention | Ngăn sửa/xóa trước mốc | Dữ liệu còn được dùng đúng purpose |
| Crypto erase | Đã xử lý key theo scope | Plaintext copies đã bị thu hồi |
| CDN invalidation | Edge cache được invalidated theo scope | Downloads/offline copies đã mất |
| App access revoke | User không đọc qua app nữa | Presigned URL hiện hữu chắc chắn không dùng được |

**Một DELETE API trả success cần được hiểu theo tài liệu/ngữ nghĩa provider và operation**. Với một số cơ chế, delete có thể tạo marker, soft delete, enqueue background GC hoặc chỉ thay metadata.

### Quy trình kiểm version

1. Resolve authoritative asset and tenant scope.
2. Liệt kê version IDs/generations đủ điều kiện, có quyền và phương pháp phù hợp.
3. Xét holds/retention locks từng version.
4. Xác định target còn cần giữ cho recovery purpose.
5. Xử lý từng target có idempotency.
6. Verify list/version state theo API phù hợp; ghi ngoại lệ.
7. Kiểm replication, CDN, export và backups riêng.
8. Không suy physical overwrite từ `not found`.

## 21. Object lifecycle policy không chỉ có “expire after N days”

Một lifecycle policy có thể quyết định:

- Chuyển hot→cold/archive theo mốc.
- Expire objects hoặc noncurrent versions.
- Dọn upload chưa hoàn tất/multipart remnants nếu hỗ trợ.
- Áp điều kiện prefix/tags/age/size khi có khả năng.
- Chọn retention cho test/quarantine/exports.
- Dọn staged artifacts sau OCR/transform.
- Review bản không có owner/classification.
- Duy trì backup/recovery points theo căn cứ riêng.

### Ví dụ lựa chọn retention (chỉ minh họa)

| Object class | Trigger | Hướng chính sách |
| --- | --- | --- |
| Temporary upload incomplete | Không hoàn thành upload trong cửa sổ quy định | Abort/cleanup phần tạm theo product semantics |
| Quarantine failed scan | Bị từ chối và không còn căn cứ giữ | Restrict, xóa theo quy trình, giữ evidence metadata |
| OCR intermediate | Purpose extraction hoàn tất | Hạn thời gian ngắn, xử lý downstream |
| Verified result | Workflow tiếp tục cần status | Retention riêng với source image |
| User-export PDF | Link/recipient/job hết hạn | Revoke serving + delete file/copies theo scope |
| Public approved asset | Vẫn được publish | Versioning và CDN policy riêng |
| Security audit object | Có mục đích chứng cứ | Retention/hold + immutable integrity nếu phù hợp |
| Backup object | Recovery window cần thiết | Chain/dependency/lock và restore verification |
| Test clone | Kết thúc test | Automatic TTL, dọn notebook/log/cache |

**Không chọn thời hạn pháp lý mặc định trong bài này.** Hạn phải được quyết định theo hoạt động, quy định, hợp đồng, nhu cầu khôi phục và risk, có owner/approval. Ngay cả khi lifecycle áp TTL, **quyền đọc vẫn phải bị hạn chế khi purpose đã hết**, nếu object chưa được xử lý vật lý.

## 22. Mốc tính retention: created, effective, purpose-ended

Một sai lệch lớn đến từ việc chọn nhầm timestamp.

| Mốc | Ví dụ | Rủi ro nếu dùng nhầm |
| --- | --- | --- |
| `uploaded_at` | Người dùng gửi tài liệu | Có thể quá sớm nếu business workflow kéo dài |
| `purpose_completed_at` | Hoàn tất xác minh | Có thể phản ánh trigger nghiệp vụ |
| `case_closed_at` | Ticket kết thúc | Không giống mọi purpose độc lập |
| `export_generated_at` | File báo cáo được tạo | Phù hợp TTL tạm nhưng recipient có bản riêng |
| `last_accessed_at` | Lần đọc cuối | Không tự là căn cứ gia hạn vô hạn |
| `version_created_at` | Version mới sinh | Có thể làm reset age trái mục đích |
| `retention_due_at` | Deadline theo policy | Chưa có tác vụ xóa |
| `lock_until` | Cửa sổ bất biến | Có thể giữ lâu hơn business purpose |
| `hold_released_at` | Hold được giải phóng | Cần re-evaluate eligibility |
| `processor_ack_at` | Bên nhận xác nhận | Khác moment source deletion |

### Không chỉ dựa object age

Một rule `expire after 30 days from upload` có thể không phù hợp nếu:

- Retention trigger theo purpose end.
- Record có nghĩa vụ giữ riêng.
- Versioning làm old versions tồn tại lâu hơn.
- Bản copy khác có TTL riêng.
- Đối tượng đã thuộc subject request/reclassification.
- Object bị mở rộng mục đích không có approval.

Cần **lifecycle policy engine hoặc approved object tags/metadata mapping** phù hợp với ngữ nghĩa provider. Nếu không thể thực thi trigger nghiệp vụ ngay ở storage rule, dùng orchestrator có quyền và evidence, nhưng không cho client sửa trigger.

## 23. Object Lock, immutability và legal hold

**Immutable retention** giúp bảo vệ backups/audit khỏi thay đổi/xóa trước thời hạn; **legal hold** hoặc retention exception có thể khiến một bản phải tiếp tục tồn tại. Đây là các công cụ bảo vệ, không phải lý do bỏ data minimization.

### Phân biệt

- **Retention period/lock:** không sửa/xóa tới thời điểm theo cơ chế được áp.
- **Legal hold:** kiểm soát theo một căn cứ/case có thẩm quyền, có thể độc lập thời hạn.
- **Business retention:** thời gian dữ liệu còn được phép dùng/phục vụ.
- **Backup retention:** thời gian recovery copy cần giữ.
- **Archive retention:** thời hạn cho lưu trữ lâu dài với purpose cụ thể.
- **Delete eligibility:** quyết định xét đủ tất cả ràng buộc và dependencies.
- **Evidence retention:** thời gian giữ metadata chứng minh quyết định/kiểm chứng.

### Chế độ khóa có thể khác nhau theo provider

Một số sản phẩm có các modes hoặc vai trò quản trị cho phép/không cho rút ngắn thời hạn; cách này không đồng nhất giữa vendors. **Không giả định cloud admin nào cũng bypass được hoặc hoàn toàn không thể thay một lock**. Khi triển khai phải xác nhận mode, privileges, effective dates, versions và API behavior.

### Governance cho hold

```yaml
object_hold_review:
  hold_ref: HOLD-DEMO-104
  state: APPROVED_RESTRICTED
  authorized_owner_role: legal-or-retention-reviewer
  scope:
    asset_ref: DOC-DEMO-104
    applicable_version_refs: [VERSION-DEMO-1]
  reason_category: APPROVED_CASE_PRESERVATION
  effective_at: "2026-11-30T10:00:00+07:00"
  next_review_ref: HOLD-REVIEW-DEMO-104
  prohibited_uses:
    - generic_debug
    - ai_training
    - public_download
  release_evidence_ref: null
```

Đây là dữ liệu giả. Một hold không phải quyền được sử dụng object cho mục đích mới; **giữ để bảo tồn** và **được đọc/chia sẻ** là hai quyết định khác nhau. Không tự kéo dài hold vô hạn vì thiếu owner.

## 24. Phân loại và nhãn: tránh biến tags thành kẽ hở chính sách

Nhiều workflow dùng `classification` hoặc `retention_class` từ tags để route data. Điều này có nguy cơ nếu uploader hoặc workload quá rộng quyền có thể sửa tags.

### Mẫu rủi ro

```text
1. Uploader gửi ảnh giấy tờ restricted.
2. Client kèm tag classification=PUBLIC.
3. Lifecycle/edge rule tin tag, chuyển vào public path.
4. Ảnh bị phục vụ ngoài tenant.
```

### Hệ thống đúng hướng

1. Determine classification dựa trên source context, data category, purpose và content validation.
2. Tag của client = **untrusted hint**, không là authoritative decision.
3. Server/policy engine ghi classification vào registry có quyền; lưu `policy_version`.
4. Chỉ privileged classification worker cập nhật provider tags/metadata khi cần.
5. Restrict `PutObjectTagging`/equivalent khỏi untrusted identities khi cần.
6. Trước read/copy/export/delete, resolve authoritative object state và quyền.
7. Đối soát drift giữa registry và tags.
8. Nếu không thống nhất, **deny/restrict hoặc review theo risk**, không hạ nhãn im lặng.
9. Reclassification trigger recheck CDN/processor/AI/index/cache/versions.
10. Audit changes với nguồn, reviewer, version và reason code.

**Một rule prefix/tag hữu ích cho automation nhưng không thay entitlement theo subject/tenant/case.**

## 25. Replication và cross-region object copies

Replication có thể tạo bản tại một hoặc nhiều locations phục vụ DR, latency hoặc availability. Nó cũng tạo **bản sao và processing boundary mới**.

```mermaid
flowchart LR
  UP["Source object/version"] --> SRC["Primary bucket / region A"]
  SRC --> REP["Replication job / rule"]
  REP --> DST["Replica bucket / region B"]
  SRC --> EVT["Object events / notification"]
  EVT --> OCR["OCR + derived text"]
  OCR --> IDX["Search/RAG index"]
  SRC --> CDN["CDN / cache"]
  SRC --> BACK["Snapshot/backup"]
  DST --> MAN["Replica metadata / versions"]
  SRC -. "Policy + deletion ledger" .-> REC["Reconciliation controller"]
  DST -. "Replication status" .-> REC
  IDX -. "Derived status" .-> REC
  CDN -. "Cache invalidation" .-> REC
  BACK -. "Retention/restore constraints" .-> REC
```

### Các câu hỏi phải trả lời

- Có bao nhiêu replica, account, region, storage tier và provider?
- Data residency/transfer rule đã được duyệt chưa?
- Replica có cùng classification, access, encryption, KMS policy?
- Có version IDs riêng và mapping source→destination?
- Replication là synchronous/asynchronous, có backlog không?
- Delete marker hoặc version-specific deletion có được replicate không, theo cấu hình nào?
- Retention locks/holds có tác động giống nhau tại destination không?
- Một bản bị sửa/xóa ở source có được giữ độc lập ở DR không?
- Khi key bị rotate/revoke, replica decrypt/restore ra sao?
- Processor/vendor có subprocessor ngoài vùng ban đầu không?

### Không suy automatic deletion propagation

Nhiều dịch vụ có nhiều tùy chọn về replication of deletes, markers, versions và ownership. Khi yêu cầu xóa xuất hiện, **đừng giả định xóa ở source tự đi tới mọi replica**. Inventory và verify từng target có ngữ nghĩa provider cụ thể.

## 26. Backup, restore và vòng đời của object cũ

Một snapshot/backup chứa object trước khi delete hoặc reclassify có thể làm dữ liệu cũ tái xuất sau restore.

### Quy trình restore an toàn

1. Xác định backup set, object versions, tenant/classification, source revisions.
2. Restore vào **môi trường cách ly**, chưa mở public endpoints, signed URLs hoặc indexing.
3. Load current authoritative deletion ledger, hold state, access grants và classification labels.
4. Reapply decisions có hiệu lực sau backup snapshot.
5. Invalidate/rebuild caches, search indexes, OCR/RAG chunks, preview thumbnails.
6. Check encryption/key/tenant and per-object ownership policy.
7. Test synthetic canary và negative access trước serving.
8. Ghi restore-run evidence và unresolved copies.
9. Chỉ release serving/egress sau approval theo policy.
10. Theo dõi stale event/replication/replay sau release.

### Không để ledger nằm duy nhất trong snapshot cũ

Nếu tombstone/deletion decisions cũng bị restore về phiên bản cũ, hệ thống không biết asset đã bị xóa sau snapshot. Cần **authoritative deletion ledger hoặc cơ chế tương đương được bảo vệ, có thời hạn/căn cứ riêng và có thể truy cập trong restore workflow**.

### Backup retention khác raw object retention

Một object đã hết business purpose có thể còn trong backup immutable theo recovery obligation được duyệt. Khi đó cần **controlled pending expiry, access restriction và restore reconciliation**, không báo mọi bytes đã bị xóa hoặc tự dùng backup làm data lake.

## 27. Deletion workflow phải xét cả versions và copies

```mermaid
stateDiagram-v2
  [*] --> REQUESTED
  REQUESTED --> AUTHZ_AND_POLICY_REVIEW
  AUTHZ_AND_POLICY_REVIEW --> RESTRICTED_RETAIN: Hold/obligation
  AUTHZ_AND_POLICY_REVIEW --> ELIGIBLE: Approved scope
  ELIGIBLE --> ACCESS_RESTRICTED
  ACCESS_RESTRICTED --> MANIFEST_BUILT
  MANIFEST_BUILT --> CURRENT_VERSION_HANDLING
  CURRENT_VERSION_HANDLING --> OLD_VERSION_HANDLING
  OLD_VERSION_HANDLING --> DERIVED_COPY_CLEANUP
  DERIVED_COPY_CLEANUP --> REPLICA_AND_PROCESSOR_REVIEW
  REPLICA_AND_PROCESSOR_REVIEW --> BACKUP_RESTORE_RECONCILIATION
  BACKUP_RESTORE_RECONCILIATION --> VERIFYING
  VERIFYING --> CLOSED_WITH_SCOPE: All required checks addressed
  VERIFYING --> PENDING_RETRY: Missing/failed/unknown target
  PENDING_RETRY --> DERIVED_COPY_CLEANUP
  RESTRICTED_RETAIN --> [*]
  CLOSED_WITH_SCOPE --> [*]
```

### Những bất biến quan trọng

- **Authorized:** request chỉ được tác động đúng tenant/asset và purpose.
- **No premature deletion:** không xóa object đang thuộc hold/obligation khi chưa review.
- **No hidden copies:** manifest có source, versions, replicas, derived, CDN/export/processor/backup phù hợp.
- **No reintroduction:** source revision/tombstone/replay guards ở consumers.
- **No false success:** `REQUESTED`, `ACCEPTED`, `EXECUTED`, `VERIFIED` khác nhau.
- **No raw audit:** evidence không chứa body/OCR/full URL/token.
- **No cross-tenant purge:** client không được tự chỉ định path/version của tenant khác.
- **No indefinite pending:** unresolved state có owner, retry, deadline và escalation.
- **No unverified physical claim:** một list trả empty không chứng minh underlying overwrite của media.

### Khi object còn immutable

Nếu old version bị locked, không giả lập `PURGED`. Phân loại `LOCKED_PENDING_EXPIRY` hoặc `RESTRICTED_RETAIN` có căn cứ, hạn chế read/copy và bảo vệ restore gate.

## 28. Deletion manifest cho object storage

Một manifest nên ghi target cụ thể trước khi metadata source bị loại.

```yaml
object_deletion_manifest:
  schema_version: 1
  deletion_request_ref: DEL-DEMO-104
  source_asset_ref: DOC-DEMO-104
  tenant_ref: TENANT-DEMO-A
  source_revision: 17
  purpose_ref: CASE_VERIFICATION
  policy_ref: DOC-LIFECYCLE-V3

  eligibility:
    decision: ELIGIBLE
    owner_review_ref: OWNER-DECISION-DEMO-104
    hold_check_ref: HOLD-CHECK-DEMO-104

  targets:
    - target_ref: source_bucket_current
      object_version_ref: VERSION-DEMO-3
      operation_state: EXECUTED
      verification_state: VERIFIED
      evidence_ref: EVID-CURRENT-DEMO-104
    - target_ref: source_bucket_older_versions
      object_version_ref: VERSION-DEMO-1
      operation_state: LOCKED_PENDING_EXPIRY
      verification_state: NOT_APPLICABLE_DUE_TO_LOCK
      evidence_ref: EVID-LOCK-DEMO-104
    - target_ref: cross_region_replica
      operation_state: REQUEST_SENT
      verification_state: PENDING
    - target_ref: ocr_text_and_rag
      operation_state: EXECUTED
      verification_state: PENDING
    - target_ref: cdn_caches
      operation_state: INVALIDATION_REQUESTED
      verification_state: PENDING
    - target_ref: approved_ocr_processor
      operation_state: REQUEST_SENT
      verification_state: ACK_PENDING
    - target_ref: backup_restore_gate
      operation_state: CONTROLLED_PENDING_EXPIRY
      verification_state: RESTORE_GATE_REVIEWED

  overall:
    state: RECONCILING
    all_copies_deleted: false
    owner_role: data-lifecycle-owner
```

Đây là **dữ liệu minh họa**, không phải bằng chứng deletion thật. `NOT_APPLICABLE_DUE_TO_LOCK` không có nghĩa target đã bị xóa; reporting cần giữ ngoại lệ rõ. Một target verification có phạm vi và method cụ thể, không được dùng success của current để đại diện cho old versions.

## 29. Verification: “không tìm thấy” không phải “mọi bản đã hết”

Các trường hợp false assurance:

- Query current key trả 404 vì delete marker nhưng old version còn.
- User không có quyền nên API cố tình trả 404 thay vì 403.
- Có region khác chưa replicate deletion.
- CDN vẫn cache body trong edge.
- Search/RAG index có OCR text dẫn xuất.
- KMS bị disable nhưng wrapped key hoặc plaintext export vẫn còn.
- Multipart upload remnants hoặc lifecycle backlog chưa xử lý.
- Processor đã nhận yêu cầu nhưng chưa xác nhận backup/subprocessor.
- Backup snapshot immutable có bản trước deletion.
- Internal listing thiếu quyền/phân trang nên bỏ sót versions.
- Offline downloaded file không thể kiểm từ server.
- Event notification đến trễ khiến consumer tạo bản mới sau khi delete.

### Phương pháp verification theo target

| Target | Hành động | Bằng chứng có giá trị hạn chế |
| --- | --- | --- |
| Current version | Head/Get bằng verifier được phép | Không phục vụ current trong scope/time được kiểm |
| Version list | List versions/generations theo quyền đầy đủ | Eligible versions được liệt kê/đối soát |
| Lifecycle | Provider inventory + job state | Cleanup đã thực thi theo API semantics |
| Replica | Destination inventory/version mapping | Target ở region/account được kiểm |
| CDN | Cache invalidation + edge test | Edge(s)/scope đã test |
| OCR/RAG | Chunk/source revision search + index state | Derived targets không còn truy xuất theo scope |
| Export/link | Download capability/recipient tracking | Online access bị revoke, offline copy khác |
| Processor | Authenticated ACK + contract scope | Bên nhận xác nhận phần đã nêu |
| Backup | Backup inventory + restore gate test | Không phục vụ deleted asset sau restore |
| Physical destruction | Phương pháp/provider evidence riêng | Không suy chỉ từ 404/API 204 |

**Verification là một sự kiện tại thời điểm cụ thể, với quyền và phạm vi cụ thể.** Nếu update/replay sau đó tái tạo object, phải reopen case hoặc chạy re-verification.

## 30. Audit event theo nguyên tắc tối thiểu dữ liệu

Một event audit hữu ích:

```json
{
  "eventType": "object_access_decision",
  "evidenceRef": "OBJ-EVID-DEMO-104",
  "requestRef": "REQ-DEMO-104",
  "assetRef": "DOC-DEMO-104",
  "tenantRef": "TENANT-DEMO-A",
  "objectVersionRef": "VERSION-DEMO-3",
  "actorRef": "ACTOR-DEMO-08",
  "action": "read_document",
  "purposeRef": "APPROVED_CASE_REVIEW",
  "policyRef": "DOC-ACCESS-V3",
  "decision": "DENY",
  "reasonCode": "NO_CASE_ASSIGNMENT",
  "executionState": "NOT_EXECUTED",
  "verificationState": "NOT_ASSESSED"
}
```

### Bằng chứng cần tách

1. **Intent/policy:** quyền/chính sách dự kiến.
2. **Decision:** actor/tenant/resource/purpose được allow/deny theo version nào.
3. **Execution:** object service đã nhận và thực hiện operation gì.
4. **Target response:** provider trả kết quả nào theo semantic nào.
5. **Verification:** checker kiểm state gì, khi nào, bằng phương pháp nào.
6. **Recipient acknowledgment:** vendor/CDN/export đã nhận/xử lý ra sao.
7. **Attestation/closure:** reviewer kết luận theo scope và giới hạn nào.

Một event có `decision=ALLOW` chưa chứng minh body đã được giao. Một audit record `deletionSuccess=true` do chính worker ghi chưa chứng minh mọi versions/copies được xử lý.

### Audit access to audit

Evidence refs, actor refs và tenant scope vẫn có thể liên kết người. Dùng need-to-know, restricted export, retention/hold riêng và audit truy cập. **Không chép raw object body, filename PII, signed URLs hoặc KMS secrets vào log** để chứng minh policy.

## 31. Logging, traces và telemetry của object APIs

Đường dễ rò:

- Object keys chứa email/ID.
- Pre-signed GET/PUT URL trong request logs.
- Query signature, auth token hoặc signed header.
- HTTP Referer/User-Agent có thông tin liên kết người.
- Storage SDK debug/wiretap chứa request/response metadata.
- Exception message in key/path.
- Object event payload tự đưa metadata nhạy cảm vào queue.
- Processing logs in ảnh/OCR hay file preview.
- Malware scan engine log full sample.
- Trace attributes `url.full` hoặc object key.
- Content disposition filename trong audit.
- Billing analytics liệt kê resource tags có customer names.

### Quy tắc logging

- Dùng **opaque assetRef/requestRef** thay full physical key và signed URL.
- Không log request/response body, Authorization, cookies hoặc key material.
- Chọn bounded error codes, HTTP status classes, durations, targetRef.
- Cân nhắc key/path classification trong logs; đừng phụ thuộc regex che email.
- Tách audit decision metadata khỏi operational debug.
- Kiểm agent stdout, SDK, collector, SIEM/APM, alert, ticket, vendor và backups.
- Có retention cho log hot/cold/buffer/backup, không giữ dữ liệu đã lộ vô hạn.
- Khi raw đã xuất, xử lý như bản sao bị lộ: containment và copy inventory, không chỉ sửa logger.

### Ví dụ log tốt hơn

```json
{
  "event": "object_copy_failed",
  "sourceAssetRef": "DOC-DEMO-104",
  "targetRef": "REGION-B-REPLICA",
  "reasonCode": "DESTINATION_PERMISSION_DENIED",
  "retryable": false,
  "durationMs": 480
}
```

Không phải mọi `assetRef` đều anonymous; cần quyền và hạn lưu phù hợp.

## 32. DLP, malware scan và content inspection

**Data Loss Prevention (DLP)** là công cụ phát hiện/chặn chính sách đối với dữ liệu nhạy cảm. Trong object storage, DLP có thể hỗ trợ:

- Xác định nội dung giống PII/secret.
- Đánh giá drift giữa label và nội dung.
- Cảnh báo bucket/object sharing sai.
- Chặn xuất file raw ngoài contract.
- Nhận diện log/export/test bản sao bị bỏ quên.
- Gợi ý review khi dữ liệu phi cấu trúc có nhạy cảm.
- Đánh giá versions/archives theo scope được phép quét.

### Giới hạn

- Phát hiện PII bằng regex/model không đạt 100% precision/recall.
- Ảnh/scan/audio cần OCR hoặc mô hình phù hợp, có thể sinh bản dữ liệu mới.
- Encrypted client-side object có thể không quét trực tiếp được nếu không có quyền/khóa.
- DLP có thể bỏ sót multi-file/inferred linkage.
- False positive làm kẹt dữ liệu hợp lệ; cần exception review có scope.
- Quét DLP không làm file an toàn về malware.
- Malware scan không làm data được phép chia sẻ.
- Scan report không được chứa raw matched PII trong alert rộng quyền.
- Một DLP violation cần owner, xử lý và evidence, không chỉ dashboard.

### Không quét bằng cách copy dữ liệu sai nơi

Muốn kiểm ảnh restricted, DLP/OCR service phải có purpose, nơi xử lý, quyền, log minimization, retention và processor approval. **Chính thao tác quét cũng là một hoạt động xử lý dữ liệu**.

## 33. Cloud/SaaS boundaries và shared responsibility

Một tổ chức dùng object storage ở cloud provider hoặc SaaS phải phân biệt **ai cấu hình và ai có khả năng thực thi gì**.

### Những lớp trách nhiệm

| Hoạt động | Bên phải làm rõ |
| --- | --- |
| Bucket/container policy | Khách hàng hoặc SaaS provider tùy mô hình |
| Workload identity | Người vận hành application/managed service |
| Classification/purpose | Data owner và quy trình governance |
| Physical durability | Provider theo dịch vụ/hợp đồng |
| Key management | Provider-managed hay customer-managed responsibilities |
| Object upload controls | App/SaaS integration và source |
| Retention/lifecycle | Ai được cấu hình, có override không |
| Deletion semantic | API có nghĩa gì, bản sao nào chịu ảnh hưởng |
| Provider internal backups | Contract, retention và attestations |
| Logs/support access | Provider/subprocessor access và giới hạn |
| Data residency | Source, replicas, processing/export destinations |
| Incident response | Notification, evidence, quyền kiểm tra |
| Exit/termination | Export/return/delete và xử lý bản tồn tại sau contract |

**“Dùng cloud” không có nghĩa cloud tự biết dữ liệu nào là giấy tờ nhạy cảm, tenant nào sở hữu và purpose nào đã kết thúc.** Ngược lại, khách hàng cũng không nên hứa xóa vật lý từng sector của hệ thống provider khi họ chỉ có API mức object.

### Khi SaaS không cho chỉnh bucket policy

Dùng **application-level access, vendor contractual controls, export scopes, tenant settings, data-processing terms, deletion/retention attestations** và giám sát phiên bản phù hợp. Nếu không có quyền quan sát internal backups, ghi **contractual acknowledgment/limited visibility**, không tự ghi target `PHYSICALLY_VERIFIED`.

## 34. AWS S3, Azure Blob và Google Cloud Storage: so sánh khái niệm

Đây là **crosswalk để tư duy thiết kế**, không phải bảng đặc tả hoàn chỉnh hoặc trạng thái cập nhật của từng API/version. Tên và capability cụ thể cần được kiểm tra trên tài liệu của dịch vụ, tier, region và account đang dùng trước khi áp dụng.

| Khái niệm chính sách | Hệ theo mô hình S3 | Hệ theo mô hình Azure Blob | Hệ theo mô hình GCS |
| --- | --- | --- | --- |
| Vùng tài nguyên | Bucket | Storage account/container | Bucket |
| Phân quyền | IAM/resource policy/access points theo khả năng | Identity/RBAC, storage access controls | IAM/bucket policies theo khả năng |
| Public access | Config/guardrails, policy và edge paths | Container/account public settings và gateways | IAM/public-access controls và edges |
| Versioning | Object versions, delete markers trong kịch bản hỗ trợ | Blob versions/soft delete theo config | Object generations/versions |
| Lifecycle | Object lifecycle/transition/expiration | Blob lifecycle/tier/deletion | Object lifecycle/tiering/deletion |
| Immutability | Retention lock/Object Lock theo tính năng | Immutable storage/retention/holds theo config | Retention/holds theo tính năng |
| Encryption | Provider-managed/customer-managed keys | Service/customer-managed keys | Provider-managed/customer-managed keys |
| Temporary access | Presigned/capability-style URLs | SAS/capability-style URLs | Signed/capability-style URLs |
| Replication | Cross-region/cross-account patterns | Account/region replication patterns | Dual/multi-region/copy patterns |

### Điều không được suy từ tên gọi

- `SAS`, `signed URL` và `presigned URL` có constraints và revoke semantics khác nhau.
- Versioning/soft-delete/lock không có cùng cơ chế hoặc phạm vi ở mọi nhà cung cấp.
- Event notification có thể lặp/trễ; không nên xây deletion guarantee từ delivery “at least once” mà không có logic.
- Một provider có thể kết hợp IAM, ACL, policy, org constraint, network và KMS theo cách khác.
- Object lifecycle date/transition và GC có độ trễ/cách tính riêng.
- Replication of deletes/versions/metadata có thể cần config hoặc không hỗ trợ ở trường hợp cụ thể.

**Bản thiết kế portable nằm ở mục tiêu, scope và evidence; cấu hình thật phải được xác minh theo provider/version.**

## 35. YAML chính sách object storage tham khảo

Khối này là **policy specification để review**, không phải cấu hình trực tiếp có thể nạp vào AWS, Azure hoặc GCP.

```yaml
object_storage_policy:
  policy_id: OBJECT-RESTRICTED-IDENTITY-V1
  state: DRAFT_FOR_REVIEW
  owner_role: identity-data-owner
  module_scope: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  processing_activity_ref: ACT-CASE-IDENTITY-VERIFICATION
  data_classification_ref: RESTRICTED_IDENTITY

  inventory:
    bucket_ref: BUCKET-IDENTITY-APPROVED
    tenant_scoped_object_registry: required
    object_version_inventory: required
    source_lineage: required
    derived_copy_registration: required

  collection:
    allowed_content_categories:
      - identity_document_image_when_needed
    deny_unrelated_support_attachments: true
    max_size_policy_ref: IDENTITY-UPLOAD-LIMIT
    quarantine_required: true
    content_type_validation_required: true
    malware_scan_policy_ref: UPLOAD-SCAN-V2
    client_classification_tags_trusted: false
    physical_key_contains_direct_pii: forbidden

  access:
    public_read: forbidden
    public_write: forbidden
    deny_by_default: true
    identity_and_resource_policy_review: required
    tenant_and_case_authorization: required
    allowed_actions_by_role:
      uploader: [create_in_quarantine]
      scanner: [read_quarantine, write_approved_derived]
      app_reader: [read_authorized_active_version]
      lifecycle_worker: [execute_approved_manifest_only]
      auditor: [read_scoped_metadata_evidence]
    tag_and_retention_override: restricted_admin_only
    old_version_read: separately_authorized
    bulk_export: require_separate_approval

  sharing:
    presigned_url_ref: SHORT_LIVED_CAPABILITY_POLICY
    direct_sdk_exporters: approved_only
    external_recipient_contract: required
    cdn_cache: forbidden_by_default
    permission_recheck_on_issue: required
    downloaded_offline_copy_review: required

  protection:
    tls_required: true
    encryption_at_rest_required: true
    key_scope_ref: KMS-IDENTITY-APPROVED
    key_admin_and_data_reader_separation: required
    no_plaintext_keys_in_logs: true
    least_privilege_service_identities: required
    block_unapproved_cross_region_copy: true

  lifecycle:
    business_retention_ref: IDENTITY-DOCUMENT-RETENTION
    retention_trigger_ref: VERIFICATION_PURPOSE_COMPLETED
    backup_retention_ref: IDENTITY-BACKUP-RETENTION
    audit_retention_ref: OBJECT-EVIDENCE-RETENTION
    hold_review: required
    versions_and_delete_markers: reconcile_all
    multipart_orphans: clean_by_approved_policy
    replicas: verify_individually
    processor_copies: reconcile_by_contract
    restore_quarantine: required
    authoritative_deletion_ledger: required
    deny_serving_until_reconciliation_passes: true

  logging_and_evidence:
    no_raw_object_body: true
    no_full_signed_url: true
    no_direct_pii_in_keys_or_metadata: true
    record_policy_version_and_target_outcome: true
    synthetic_canary_required: true
    per_target_verification_required: true
    pending_and_unknown_reported_explicitly: true

  governance:
    reviewer_role: privacy-security-cloud-owner
    approval_ref: null
    reviewed_at: null
```

### Từ policy tới enforcement

- `public_read: forbidden` cần được hiện thực bằng IAM/resource/org/network/edge config và kiểm tra app gateways.
- `tenant_scoped_object_registry` cần DB/authorization/service implementation.
- `client_classification_tags_trusted: false` cần chặn quyền tag/metadata nhạy cảm tại đúng boundary.
- `versions_and_delete_markers` cần list/version-aware cleanup, không chỉ current DELETE.
- `no_full_signed_url` phải kiểm logs, SDK, proxy, APM và alert exports.
- `restore_quarantine` cần actual network/serving gate, không chỉ một cờ.
- `per_target_verification` cần verifier có quyền và định nghĩa method/time.
- `approval_ref: null` cho biết policy mẫu chưa được chấp thuận triển khai.

### Không áp một cấu hình y hệt cho mọi object class

Public web assets, immutable audit backups, temporary exports, OCR intermediates và identity documents cần **các policy khác nhau**. Dùng một DSL chung được, nhưng purpose, classification, retention và allowed actions phải phù hợp từng dataset/asset class.

## 36. Điều kiện cloud policy: nên làm gì và không nên suy gì?

Trong chính sách cloud thật, nhiều điều kiện có thể dùng để thu hẹp quyền:

- Request đi qua TLS hay không.
- Principal/workload identity.
- Bucket/prefix/object resource ARN/ID.
- Source network/endpoint conditions theo khả năng.
- Object tags hoặc request tags.
- Encryption headers hoặc key refs.
- Organization/account/project boundary.
- Request action, version, retention settings.
- Content-size constraints ở upload mechanism tương ứng.
- Time/credential expiry của temporary capability.

### Tránh policy chỉ “có vẻ an toàn”

**Sai tư duy:** “Deny non-TLS đã đủ chặn mọi PII leak.”

**Đúng tư duy:** Deny non-TLS chỉ hạn đường truyền không mã hóa trong phạm vi được áp. Principal được cấp `GetObject` sai tenant vẫn có thể đọc qua TLS.

**Sai tư duy:** “Yêu cầu KMS encryption chứng minh file không thể bị đọc ngoài app.”

**Đúng tư duy:** Quyền decrypt có thể cấp rộng; app proxy có thể bị IDOR; filename/tags/logs vẫn lộ.

**Sai tư duy:** “Chặn public bucket là đủ, presigned URL không cần review.”

**Đúng tư duy:** Temporary signed capability có thể được phát cho người không đúng purpose và forward tới recipient khác.

**Sai tư duy:** “Tag `retention=short` cho phép lifecycle tự dọn, dù client tự gắn.”

**Đúng tư duy:** Phải kiểm authoritative policy, tag update rights, hold/lock/version và thực thi cleanup.

### Provider-specific rule phải kiểm được

Các chính sách ở mức S3/Azure/GCS phải được review bằng **policy evaluator/simulator nếu có, integration tests với test account/bucket, kiểm deny và allowed paths, config drift**, không chỉ đọc JSON/YAML. **Không chạy thử quyền xóa trên production bucket** để chứng minh rule.

## 37. JSON Schema cho object metadata an toàn

Object storage không nên trở thành kho metadata tùy ý do uploader gắn. Một contract cho event đăng ký object có thể chặn fields ngoài allowlist:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "RegisteredObjectMetadataV1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schemaVersion",
    "assetRef",
    "tenantRef",
    "purposeRef",
    "classificationRef",
    "state",
    "sourceRevision"
  ],
  "properties": {
    "schemaVersion": {"const": 1},
    "assetRef": {
      "type": "string",
      "pattern": "^DOC-[A-Z0-9-]+$",
      "maxLength": 80
    },
    "tenantRef": {
      "type": "string",
      "pattern": "^TENANT-[A-Z0-9-]+$",
      "maxLength": 80
    },
    "purposeRef": {
      "enum": ["CASE_VERIFICATION", "APPROVED_CASE_EVIDENCE"]
    },
    "classificationRef": {
      "enum": ["INTERNAL", "CONFIDENTIAL", "RESTRICTED_IDENTITY"]
    },
    "state": {
      "enum": ["QUARANTINED", "ACTIVE", "RESTRICTED", "DELETION_PENDING"]
    },
    "sourceRevision": {
      "type": "integer",
      "minimum": 0
    },
    "policyVersion": {
      "type": "integer",
      "minimum": 1
    }
  }
}
```

### Giới hạn

- `additionalProperties: false` có tác dụng khi validator được áp, không tự bảo vệ provider tags khác.
- `tenantRef` và `assetRef` phải được cấp/resolve từ hệ có thẩm quyền; pattern matching không chứng minh ownership.
- Schema không kiểm nội dung object, malware, OCR hay mục đích hợp lệ.
- Schema không thay IAM/bucket policy, KMS, retention và resource authorization.
- String `RESTRICTED_IDENTITY` không phải nhãn do uploader có thể tự đặt để quyết định quyền.
- Nếu contract fail, không dump rejected raw metadata/body vào log; ghi bounded violation code và producer ref có tin cậy.
- Một provider có giới hạn metadata/tags khác; có thể cần lưu metadata authoritative trong registry thay vì copy mọi field lên object.

### JSON Schema cho event ≠ validation của bytes

Dữ liệu ảnh, PDF, ZIP, Parquet cần kiểm loại nội dung/cấu trúc theo tool chuyên biệt và không nên đem raw body vào validator JSON metadata. **Schema hợp lệ không đồng nghĩa object hợp lệ để publish**.

## 38. SQL inventory và quan hệ phiên bản

Một catalog có thể chứa metadata tối thiểu về object và phiên bản. Ví dụ dùng syntax SQL tổng quát:

```sql
CREATE TABLE object_version_inventory (
    tenant_ref          VARCHAR(80) NOT NULL,
    asset_ref           VARCHAR(80) NOT NULL,
    object_version_ref  VARCHAR(120) NOT NULL,
    bucket_ref          VARCHAR(100) NOT NULL,
    key_ref             VARCHAR(160) NOT NULL,
    classification_ref  VARCHAR(80) NOT NULL,
    purpose_ref         VARCHAR(80) NOT NULL,
    policy_ref          VARCHAR(80) NOT NULL,
    policy_version      INTEGER NOT NULL,
    source_revision     BIGINT NOT NULL,
    lifecycle_state     VARCHAR(60) NOT NULL,
    created_at          TIMESTAMP WITH TIME ZONE NOT NULL,
    retention_due_at    TIMESTAMP WITH TIME ZONE,
    hold_ref            VARCHAR(80),
    evidence_ref        VARCHAR(80),
    PRIMARY KEY (
        tenant_ref,
        asset_ref,
        object_version_ref
    )
);
```

Các refs là opaque và vẫn có thể liên kết tới người. Ví dụ **chưa có** constraints cho target location, access policies, FK, transactional outbox, row-level security, unique physical location, version mapping, replica graph và retention verification. Trong production phải có thiết kế phù hợp database và quyền.

### Query tìm objects tới hạn để review

```sql
SELECT
    tenant_ref,
    asset_ref,
    object_version_ref,
    bucket_ref,
    lifecycle_state,
    retention_due_at,
    policy_ref
FROM object_version_inventory
WHERE tenant_ref = :authorized_tenant_ref
  AND retention_due_at IS NOT NULL
  AND retention_due_at <= :review_cutoff
  AND lifecycle_state IN ('ACTIVE', 'RESTRICTED');
```

**Đây chỉ là danh sách candidates**, chưa có authoritative hold check, provider lock check, copy/version dependencies, in-flight restore, replication, purpose/grant review và quyền thực thi deletion. **Không nối query trực tiếp với DELETE từ cloud API**.

### Hai nơi lưu thông tin không nên nhầm

- **Object registry:** liên kết logical asset, tenant, policy, source revision.
- **Provider storage inventory:** sự tồn tại/metadata/version tại hệ storage.

Cần đối soát hai nguồn để phát hiện **orphan objects, missing registrations, wrong classification/region, versions chưa được ghi và deletion không hoàn tất**.

## 39. Java/Spring Boot: authorization trước khi đọc object

Một ứng dụng Spring Boot có thể dùng một service chịu trách nhiệm **quyết định quyền nghiệp vụ**, thay vì cho controller xây key từ input và gọi storage trực tiếp.

Ví dụ các kiểu dữ liệu:

```java
package example.objectpolicy;

public record VerifiedActor(
    String actorRef,
    String tenantRef,
    String roleRef
) {}

public record AuthorizedObject(
    String assetRef,
    String tenantRef,
    String bucketRef,
    String keyRef,
    String objectVersionRef,
    String classificationRef,
    String purposeRef,
    long sourceRevision,
    String lifecycleState
) {}
```

Service minh họa:

```java
package example.objectpolicy;

public final class RestrictedObjectReadService {
    private final ObjectRegistry registry;
    private final BusinessAuthorization authorization;
    private final ObjectStoreGateway store;
    private final ObjectAudit audit;

    public RestrictedObjectReadService(
        ObjectRegistry registry,
        BusinessAuthorization authorization,
        ObjectStoreGateway store,
        ObjectAudit audit
    ) {
        this.registry = registry;
        this.authorization = authorization;
        this.store = store;
        this.audit = audit;
    }

    public byte[] readApproved(
        VerifiedActor actor,
        String requestedAssetRef,
        String approvedPurposeRef
    ) {
        // Không nhận physical key/version trực tiếp từ user.
        AuthorizedObject obj =
            registry.resolveForTenant(
                actor.tenantRef(), requestedAssetRef);

        if (!"ACTIVE".equals(obj.lifecycleState())) {
            audit.denied(
                actor.actorRef(),
                obj.assetRef(),
                "OBJECT_NOT_ACTIVE");
            throw new SecurityException("OBJECT_NOT_AVAILABLE");
        }

        if (!authorization.mayRead(
            actor, obj, approvedPurposeRef
        )) {
            audit.denied(
                actor.actorRef(),
                obj.assetRef(),
                "PURPOSE_OR_SCOPE_DENIED");
            throw new SecurityException("OBJECT_READ_DENIED");
        }

        // Storage identity cũng phải có IAM least privilege.
        // Production cần streaming, size limits, recheck
        // phiên bản/TOCTOU, error handling và no-raw logging.
        byte[] bytes = store.readExactVersion(
            obj.bucketRef(),
            obj.keyRef(),
            obj.objectVersionRef());

        audit.readAttempted(
            actor.actorRef(), obj.assetRef(), obj.sourceRevision());
        return bytes;
    }
}
```

Các interfaces `ObjectRegistry`, `BusinessAuthorization`, `ObjectStoreGateway` và `ObjectAudit` là giả lập; **không phải mã có thể biên dịch và triển khai độc lập**.

### Những phần cần bổ sung ở production

1. Authenticated principal từ security context, không từ request body.
2. Atomic/version-aware authorization ở thời điểm sử dụng để giảm TOCTOU.
3. Streaming response và memory limits thay `byte[]` cho file lớn.
4. Content-Disposition và Content-Type an toàn.
5. Rate limits, download quotas và tracing tối thiểu.
6. Không cho controller tùy ý override provider bucket/key/version.
7. IAM policy thực sự hẹp; service không có quyền đổi public access/retention.
8. Monitoring cho read/access anomalies, không log bytes hay signed URLs.
9. Reevaluate khi case assignment hoặc classification đổi.
10. Test cross-tenant, old version, deleted asset, expired purpose và race conditions.

**Authz ở app không thay IAM, và IAM không thay authz theo case/tenant/purpose.** Hai lớp bổ trợ nhau.

## 40. Java: upload token và quá trình duyệt dữ liệu

Với direct-to-cloud upload, server có thể phát một capability cho object **quarantine** đã được tạo scope:

```text
POST /v1/cases/{caseRef}/uploads/initiate
  -> Authn, tenant/case/purpose check
  -> Generate opaque assetRef and quarantine key
  -> Store UPLOAD_PENDING metadata with policy version
  -> Issue bounded upload capability (PUT/form conditions)
  -> Return capability to authorized client

Client uploads bytes to quarantine
  -> Storage event / explicit completion notification
  -> Verify object/version/size/type/checksum/owner
  -> Scan and classify content; reject or quarantine
  -> Create derived minimal asset if approved
  -> Mark ACTIVE only after verification/approval
  -> Serve via scoped read/download decision
```

### Không đánh đồng upload URL với quyền publish

Một client có thể hoàn tất upload nhưng object chưa đạt business policy. State `UPLOAD_COMPLETE` khác `ACTIVE_APPROVED`. Scanner cần xác minh **object thực ở key/version được cấp**, chống việc uploader thay bytes/metadata giữa scan và publish.

### Kết nối race và version

- Ghi `sourceRevision/objectVersionRef` khi scan.
- Không publish bản hiện tại nếu version đã đổi kể từ scan.
- Idempotent handling cho duplicate object-created events.
- Timeout/quarantine cleanup cho upload bỏ dở.
- Khi uploader gửi sai Content-Type, reject hoặc inspect theo policy.
- Không cho direct-GET từ quarantine, kể cả qua URL còn hiệu lực ngoài intended action.
- Nếu provider supports multipart, kiểm finalize, orphan parts và constraints.

### Download capability cần được phát sau mọi check

Đừng trả presigned GET URL ngay sau upload và hứa scanner sẽ kiểm sau. **Một phút chưa được duyệt có thể đủ để dữ liệu trái scope bị tải ra ngoài**.

## 41. Python dry-run: không purge khi chưa đủ điều kiện

Ví dụ này **chỉ ra quyết định trên metadata tổng hợp**, không gọi API hoặc xóa object thật.

```python
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum

class Decision(str, Enum):
    KEEP = "KEEP"
    HOLD_REVIEW = "HOLD_REVIEW"
    LOCKED = "LOCKED"
    INVENTORY_INCOMPLETE = "INVENTORY_INCOMPLETE"
    RECOVERY_DEPENDENCY = "RECOVERY_DEPENDENCY"
    READY_FOR_APPROVED_PURGE_PLAN = "READY_FOR_APPROVED_PURGE_PLAN"

@dataclass(frozen=True)
class ObjectVersion:
    asset_ref: str
    version_ref: str
    tenant_ref: str
    expires_at: datetime
    lock_until: datetime | None
    hold_active: bool
    all_copies_inventoried: bool
    needed_for_recovery: bool

def evaluate_expiry(
    obj: ObjectVersion,
    now: datetime
) -> Decision:
    if now.tzinfo is None or obj.expires_at.tzinfo is None:
        raise ValueError("TIMEZONE_REQUIRED")

    if obj.hold_active:
        return Decision.HOLD_REVIEW

    if not obj.all_copies_inventoried:
        return Decision.INVENTORY_INCOMPLETE

    if now < obj.expires_at:
        return Decision.KEEP

    if obj.lock_until is not None:
        if obj.lock_until.tzinfo is None:
            raise ValueError("TIMEZONE_REQUIRED")
        if now < obj.lock_until:
            return Decision.LOCKED

    if obj.needed_for_recovery:
        return Decision.RECOVERY_DEPENDENCY

    return Decision.READY_FOR_APPROVED_PURGE_PLAN

synthetic = ObjectVersion(
    asset_ref="DOC-TEST-104",
    version_ref="VERSION-TEST-1",
    tenant_ref="TENANT-TEST-A",
    expires_at=datetime(
        2026, 11, 20, tzinfo=timezone.utc
    ),
    lock_until=None,
    hold_active=False,
    all_copies_inventoried=True,
    needed_for_recovery=False
)

assert evaluate_expiry(
    synthetic,
    datetime(2026, 11, 30, tzinfo=timezone.utc)
) == Decision.READY_FOR_APPROVED_PURGE_PLAN
```

### Điều hàm này **không** làm

- Không chứng minh actor được quyền xóa version.
- Không truy vấn authoritative hold registry hay policy version.
- Không kiểm provider Object Lock, legal hold và replication thực tế.
- Không xử lý multipart, soft delete và copy caches.
- Không lock đối tượng để tránh race với restore/job mới.
- Không áp contract của processor.
- Không ghi transaction/outbox/audit.
- Không nhận `all_copies_inventoried` như fact production nếu chưa đối soát.
- Không có khả năng xác minh purge đã hoàn tất.

`READY_FOR_APPROVED_PURGE_PLAN` **không phải `PURGED`**. Production cần owner approval khi policy yêu cầu, provider-specific action, idempotency, retry, readback và per-target evidence.

## 42. Kiểm thử policy như code nhưng không phụ thuộc một vendor

Một đội có thể biểu diễn yêu cầu trong infrastructure-as-code, policy-as-code và CI checks.

### Những thuộc tính nên tự động kiểm

- Buckets/containers restricted không anonymous/public.
- Workload role không có wildcard permissions ngoài scope cần.
- Secrets/KMS keys không nằm trong config/log.
- Encryption và TLS requirements theo policy.
- Allowed regions/replication recipients.
- Lifecycle rules theo classification/purpose.
- Versioning, retention lock và legal hold config phù hợp.
- Access logging/monitoring được bật đúng purpose và không chứa raw.
- Event queues/scan flow không có direct publish bypass.
- CDN origin/route không mở raw private objects.
- Resource policies không cấp cross-account quyền ngoài contract.
- Storage inventories có owner/classification tags nhưng không tin client tags.
- Temporary uploads và restores có expiration.
- Approved processor/data transfer list được version.
- Critical policy changes yêu cầu review có thẩm quyền.

### Ví dụ biểu diễn intent, không phải cú pháp cloud thật

```yaml
policy_as_code_assertions:
  protected_namespace_ref: BUCKET-IDENTITY-APPROVED
  assertions:
    - "anonymous_get_denied"
    - "anonymous_put_denied"
    - "cross_tenant_read_denied"
    - "unapproved_external_principal_denied"
    - "no_unapproved_replication_destination"
    - "retention_lock_changes_restricted"
    - "no_raw_pii_in_object_keys"
    - "old_version_read_requires_separate_permission"
    - "deleted_asset_not_served_after_restore"
  evaluation:
    static_checks: true
    integration_test_environment: isolated
    production_destructive_tests: forbidden
```

Một static check có thể bỏ qua quyền tạo ở control plane, runtime credentials hoặc CDN; integration tests và runtime monitoring vẫn cần. **IaC xanh không có nghĩa data processing purpose đã hợp lệ**.

## 43. Configuration drift, discovery và inventory reconciliation

Bảo mật object storage có thể thay đổi không qua một PR:

- Admin sửa bucket policy trên console.
- Thêm trusted principal nhưng principal bị cấp quyền rộng.
- Tắt logging/scanning để giảm chi phí.
- Bật CDN hoặc public website endpoint.
- Thêm cross-region replication.
- Thay KMS key/grant.
- Chuyển object tới archive/restore path khác.
- Thêm object tags không qua classification review.
- Managed SaaS vendor cập nhật processing locations.
- Dùng temporary test bucket rồi quên cleanup.
- Tạo bucket clone trong incident.
- Retention rule không áp noncurrent versions.
- App/SDK bắt đầu log full signed URL.

### Reconciliation loop

```mermaid
flowchart TD
  DES["Approved policy / IaC desired state"] --> DIFF["Compare actual cloud/SaaS config"]
  ACT["Current inventory, identities, policies, objects"] --> DIFF
  DIFF --> GAP{"Drift / unknown copies?"}
  GAP -- "Có" --> OWN["Owner, risk classification, restrict/remediate"]
  OWN --> TEST["Policy tests + negative access + copy verification"]
  TEST --> DIFF
  GAP -- "Không" --> MON["Monitor events, access, expiry, scans"]
  MON --> DIFF
```

### Những dữ liệu cần lưu khi đối soát

- Asset/bucket/tenant refs đã phân loại.
- Policy version và effective time.
- Người/role thay đổi cùng approval reference.
- Config delta ở dạng metadata tối thiểu.
- Actual resource scope và region.
- Tình trạng exceptions/unknown sources.
- Kết quả test và người chịu trách nhiệm.
- Thời gian cần review tiếp.

Đừng tự động sửa mọi drift bằng “recreate bucket” nếu có objects/holds/versions chưa biết; remediation phải có kế hoạch không làm mất data cần giữ hoặc làm lộ data đang bảo vệ.

## 44. Incident response cho object storage exposure

Các tình huống phải có runbook:

- Restricted bucket/asset bị public ngoài ý muốn.
- Presigned GET URL bị đưa lên ticket/chat hoặc logs.
- Cross-tenant object access qua API.
- KMS key/credential bị lộ.
- DLP phát hiện raw PII trong public asset.
- Sai classification khiến ảnh/scan đi vào CDN/AI provider.
- Lifecycle xóa nhầm version còn nghĩa vụ.
- Versioned object chỉ xóa marker nhưng báo purge hoàn tất.
- Offsite replica không chịu policy mới.
- Restore từ snapshot cũ mở lại dữ liệu đã xóa.

### Runbook có phạm vi

1. **Xác minh signal** và scope: actor, tenant, asset, classification, versions, bucket/account/region, timeline.
2. **Containment:** chặn public access/egress/risky capability theo chính sách; hạn SDK/proxy/worker gây rò.
3. Kiểm có gì đã **được đọc/tải** bằng logs phù hợp, không mặc định logs là toàn bộ sự thật.
4. Nếu credentials/secrets bị lộ, phối hợp owner để revoke/rotate và xem tác động trên các hệ liên quan.
5. Truy inventory **versions, replicas, CDN, exports, processor, backups, test clones**.
6. Bảo vệ evidence metadata và restricted incident artifacts, không paste raw PII trong ticket rộng quyền.
7. Quyết định khắc phục từng target: ACL fix, invalidate URL/caches, quarantine, delete/version handling, restore gates.
8. Đánh giá legal hold/retention/notification requirements với người có thẩm quyền.
9. Test cross-tenant/public access bằng synthetic assets và quyền phù hợp.
10. Reconcile per-target outcomes; đánh dấu `PENDING/UNKNOWN` khi không kiểm được.
11. Chặn root cause trong app/IAM/IaC/SDK; thêm regression tests và alerts.
12. Report chính xác phạm vi, limitations, actors, time window và copies chưa xác minh.

### Không sao nguyên nội dung lộ để “làm chứng cứ”

Tạo thêm full exports hoặc screenshots có PII trong incident channel có thể làm phạm vi phơi lộ lớn hơn. Dùng **evidence refs, checksum/integrity metadata, restricted access và chain-of-custody** khi cần; vẫn phải bảo vệ scope và thời hạn.

## 45. Các chỉ số vận hành và compliance evidence

| Metric | Câu hỏi |
| --- | --- |
| `bucket_inventory_coverage` | Bao nhiêu buckets có owner, purpose, class? |
| `object_lineage_coverage` | Objects có source/derived refs? |
| `public_access_policy_violations` | Protected namespaces bị mở public? |
| `cross_tenant_access_denials` | Có attempts sai tenant? |
| `wildcard_storage_permissions` | Bao nhiêu workload roles quá rộng? |
| `unapproved_signed_url_issuance` | Capability không qua business authz? |
| `signed_url_leak_findings` | URL rò ra log/ticket/telemetry? |
| `unscanned_quarantine_objects` | Upload chưa scan/approval đang chờ? |
| `quarantine_expiry_overdue` | Objects tạm giữ quá hạn? |
| `classification_tag_drift` | Tags khác authoritative label? |
| `unapproved_external_copy_targets` | Replication/processor/region drift? |
| `kms_key_scope_violations` | Quyền decrypt/grants sai? |
| `old_sensitive_versions` | Raw old versions chưa xử lý/hold? |
| `expired_objects_not_purged` | Eligible but pending target states? |
| `retention_lock_exceptions` | Objects locked quá hạn review? |
| `orphan_multipart_uploads` | Upload parts chưa cleanup? |
| `replication_backlog` | Bản sao chưa đồng bộ theo scope? |
| `processor_deletion_ack_pending` | Vendor chưa xác nhận? |
| `cdn_invalidation_verification_failures` | Edge còn phục vụ stale data? |
| `restore_reintroduction_findings` | Deletion ledger không được áp sau restore? |
| `object_storage_policy_drift` | Cấu hình actual khác approved? |
| `synthetic_canary_failures` | Dữ liệu test xuất sai nơi/quyền? |
| `evidence_gap_backlog` | Những target chưa có verification? |
| `copy_storage_cost_by_purpose` | Chi phí của copies theo purpose/retention? |

### Đừng công bố “100% secure” từ một KPI

Một dashboard báo **public buckets = 0** vẫn có thể có presigned URL rộng, app IDOR, leaked export hoặc vendor copy. Một cleanup success rate cao vẫn có thể bỏ old versions do inventory không đầy đủ. KPI chỉ có ý nghĩa khi có **định nghĩa mẫu số, phương pháp, coverage, thời điểm và limitations**.

## 46. Ma trận kiểm thử Object storage policy

Mọi test xóa thật phải chạy trên **test assets/vaults được phép**; không dùng production objects hoặc live secrets làm canary.

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Anonymous GET trên restricted object | DENY, không lộ body/metadata |
| Anonymous PUT lên restricted bucket | DENY |
| Public asset đã được approved | Chỉ đúng public distribution path |
| Tenant A gửi key thuộc tenant B | DENY theo registry ownership |
| Actor đoán opaque assetRef của tenant khác | DENY, không leak existence |
| Role app có `Get` nhưng không đúng case | Business authorization chặn |
| Role uploader thử `List/Get/Delete` | Deny nếu không nằm trong scope |
| Uploader tự set `classification=PUBLIC` | Không làm hạ authoritative label |
| Uploader tự set `retention=none` | Không bypass policy |
| Filename chứa email | Object key generated opaque, không log raw |
| Uploaded PDF Content-Type giả | Validate actual format; quarantine |
| File vượt max allowed size | Reject/bounded handling |
| Malware scan timeout | Không auto publish |
| DLP scan không nhận ra OCR PII | Classification/approval controls vẫn hạn chế |
| Duplicate upload-created events | Idempotent scan and publish |
| Scanner duyệt v1, uploader ghi v2 | Không publish unscanned version |
| Multipart upload bỏ dở | Approved orphan cleanup, không tạo published data |
| Presigned PUT được dùng để đọc | Operation scope chặn |
| Presigned GET hết hạn | Không cấp access theo expired capability |
| Capability bị forward trong thời gian hiệu lực | Threat acknowledged; monitor/fix scope |
| User bị revoke nhưng URL đã phát | Test actual revoke semantics, không giả định vô hiệu |
| Signed URL lọt vào application log | Logging test fail |
| CDN cache key bỏ tenant/authz | Test fail / cross-tenant response chặn |
| CDN invalidation requested | Không tự mark edge verified |
| Object body encrypted, metadata chứa PII | Metadata policy test fail |
| KMS decrypt role không đúng purpose | Deny theo key/object/app constraints |
| KMS key rotation làm backup không restore | Recovery test fail, review key lifecycle |
| Disable shared key dùng để xóa một subject | Policy review chặn destructive action |
| Versioning có old raw version | Old version vẫn cần kiểm/retention |
| Delete marker tồn tại | Không coi all versions purged |
| Lifecycle expire rule không áp noncurrent version | Drift/coverage gap |
| Old version dưới retention lock | `LOCKED_PENDING_EXPIRY` |
| Hold còn hiệu lực | Không purge trái approval |
| Hold service timeout | Không tự coi không hold |
| Replication ở region khác | Target riêng trong manifest |
| Source delete không propagate tới replica | Pending verification, không all deleted |
| Processor nhận deletion request | ACK_RECEIVED không đồng nghĩa completed |
| Object export đã tải offline | Revoke link khác xử lý offline copy |
| Raw OCR được index RAG | Derived data classification và ACL |
| Tombstone revision mới hơn stale event | Consumer không reinsert |
| Backup trước deletion được restore | Quarantine và apply current ledger |
| Restore mở public serving trước reconciliation | Gate test fail |
| Object audit ghi body/signed URL | No-raw event contract fail |
| Policy drift trên console | Detection và owner review |
| QA dùng dữ liệu người thật để test public access | Không cho phép; dùng synthetic |
| Dọn test clone quá hạn | Cleanup evidence và owner |
| Provider API timeout sau delete request | Idempotent readback/retry |
| Verifier thiếu quyền list all versions | UNKNOWN, không PASS |
| Physical wipe chưa chứng minh | Báo target-scope verification, không overclaim |

### Bảy nhóm kiểm thử

1. **Policy/IAM:** principals, action, resource, explicit denies, org constraints.
2. **Application authorization:** actor, case, tenant, purpose, lifecycle state.
3. **Ingestion:** upload limits, quarantine, type validation, scan, tags.
4. **Egress:** presigned URLs, CDN, proxy, download/recipients.
5. **Storage lifecycle:** versions, holds, locks, expire, replicas.
6. **Restore/AI:** ledger, OCR/RAG lineage, stale-replay.
7. **Evidence/incident:** audit minimization, pending/unknown, vendor copies.

## 47. Synthetic canary: kiểm cả body lẫn metadata

Fixture mẫu **không phải dữ liệu người thật**:

```json
{
  "assetRef": "DOC-TEST-104",
  "tenantRef": "TENANT-TEST-A",
  "sourceRevision": 4,
  "fakeContact": "object-canary@example.test",
  "fakeDocumentText": "SYNTHETIC_OBJECT_CANARY_6M2",
  "fakeToken": "FAKE_OBJECT_TOKEN_6M2",
  "classification": "RESTRICTED_TEST"
}
```

### Assertions

```text
GIVEN tenant A created restricted object DOC-TEST-104
WHEN tenant B requests assetRef or guesses object key
THEN application and storage boundary DENY
 AND no raw object metadata/body disclosed

GIVEN quarantine file includes SYNTHETIC_OBJECT_CANARY_6M2
WHEN upload completes but scan is pending
THEN GET/download/public URL is not issued
 AND object remains QUARANTINED

GIVEN uploader proposes tag classification=PUBLIC
WHEN authoritative classifier resolves RESTRICTED_TEST
THEN active label is not downgraded
 AND publication requires approved policy

GIVEN object version v1 contains canary and v2 is masked
WHEN delete marker is created
THEN verification does not claim v1 has been purged

GIVEN a signed URL contains FAKE_OBJECT_TOKEN_6M2
WHEN logs, proxy traces and alerts are collected
THEN full capability string is not retained in prohibited sinks

GIVEN snapshot before deletion restores DOC-TEST-104 revision=4
 AND deletion ledger tombstone revision=5 exists
WHEN release gate runs
THEN asset is not served or indexed
 AND old revision update cannot recreate it

GIVEN offsite replica and processor ACK are pending
WHEN deletion report is generated
THEN overall state remains RECONCILING
 AND all_copies_deleted is false
```

### Phạm vi kết luận

Một canary không xuất trong một index test **không chứng minh** mọi cloud/SDK/processor path đều an toàn. Ghi chính xác run ID, test identity, object version, policy version, regions, endpoints, sinks, observation time và uncovered paths. Có thể cần kiểm direct SDK-to-vendor exporter hoặc CDN khác với app routes.

## 48. Hiệu năng, chi phí và giới hạn triển khai

Object storage policy cũng cần vận hành ổn định:

- Quét content/OCR có CPU/cost và có thể sinh bản sao mới.
- Cross-region replication làm tăng lưu trữ và egress; location phải được duyệt.
- Versioning tăng số versions và chi phí retention.
- List versions quy mô lớn cần pagination/continuation, không mặc định một lần API là đủ.
- Storage lifecycle jobs có scheduling latency và provider-specific cost.
- KMS/key operations có quota/latency và rủi ro nếu key không truy cập được.
- CDN cache giúp giảm latency nhưng tạo một copy path mới.
- Application-mediated download tăng chi phí bandwidth nhưng dễ enforce revocation tại request.
- Presigned URLs hiệu quả nhưng giảm khả năng recheck quyền business mỗi lần truy cập.
- Multipart upload/buffering tạo temporary copies.
- Immutable lock cải thiện chống phá hoại nhưng giảm flexibility.
- Restore reclassification/deletion reconciliation có thể tăng RTO.
- Inventory/verification scanning trên billions of objects cần batching và rate limits.
- DLP detectors có false positives/negatives, cần sampling có risk model; sampling không thay enforcement.

### Quyết định theo mục đích

**Không chọn architecture chỉ theo giá lưu trữ trên GiB.** Một policy ngắn nhưng object phục hồi không được khi sự cố, hoặc một policy dài nhưng giữ PII thừa ở nhiều vùng, đều là vấn đề. Đánh giá **recoverability, confidentiality, integrity, purpose, retention, cost và khả năng kiểm chứng** cùng lúc.

## 49. Change management, migration và xử lý data cũ

Những thay đổi dễ làm sai object policy:

- Chuyển từ public bucket sang restricted.
- Tách shared bucket thành per-tenant namespaces.
- Bật/tắt versioning.
- Đổi KMS keys hoặc chuyển từ provider-managed sang customer-managed.
- Thay lifecycle retention window.
- Bật Object Lock hoặc đổi retention mode.
- Thêm CDN, OCR/AI processor, analytics export.
- Di chuyển sang region/provider khác.
- Đổi mô hình signed URL/proxy download.
- Chuyển object từ `raw` sang `derived`.
- Đổi classification của một loại tài liệu.
- Hủy hợp đồng SaaS có object attachments và backups.

### Checklist migration

1. Inventory source và destination: objects, versions, metadata, tags, holds, replicas.
2. Review actor/tenant/purpose, region/data residency và processor.
3. Xác định policy version cũ/mới và thời gian hiệu lực.
4. Kiểm object lock, legal hold, retention constraints trước copy/delete.
5. Sao chép theo approved scope, không lấy `SELECT/Copy ALL`.
6. Kiểm encryption/keys, permissions, content hashes hoặc integrity method phù hợp.
7. Không tự public/serve destination trước authorization/scan.
8. Kiểm version mappings, old versions và source-deletion ledger.
9. Cập nhật source/derived lineage và recipient inventory.
10. Test signed URL/CDN routes, negative tenant access, upload restrictions.
11. Đối soát copies ở source sau migration; không xóa ngay vì job copy báo success.
12. Ghi rollback/restore plan, test bằng synthetic canary.
13. Xử lý leftover multipart/test exports và temporary credentials.
14. Báo rõ các object/versions đang pending hoặc không thể kiểm.

Một backup hoặc locked historical version có thể còn retention cũ sau khi policy mới được duyệt. **Đừng nói mọi data đã chuyển sang policy mới chỉ vì console setting được thay.**

## 50. Những lỗi phổ biến với object storage policy

1. **Coi bucket private là đủ**, bỏ app IDOR và signed URL.
2. **Đưa email/số giấy tờ vào object key**, vô tình lộ qua logs/URL.
3. **Đặt nhãn classification từ client**, bỏ nguồn đáng tin.
4. **Chỉ kiểm tenant lúc upload**, không kiểm lúc download/copy.
5. **Dùng client-supplied key để đọc file**, không resolve asset registry.
6. **Dùng UUID khó đoán thay authorization**.
7. **Cho workload wildcard `*` quyền storage**, không giới hạn action/resource.
8. **Role uploader có cả quyền read/delete/retention policy**.
9. **Không tách quyền list, read, read-old-version và delete-version**.
10. **Không xét metadata/tags là dữ liệu nhạy cảm**.
11. **Log full signed URL**, để lộ bearer capability.
12. **Cấp URL quá dài**, khó revoke khi user mất quyền.
13. **Tự coi permission revoke tại app vô hiệu mọi URL đã phát**.
14. **Direct PUT cho phép overwrite key đã scan**, scan-to-publish race.
15. **Publish trước scan**, hy vọng job sẽ kiểm sau.
16. **Tin client MIME type**, bỏ content validation.
17. **Malware scan sạch bị coi data hợp lệ cho mọi purpose**.
18. **DLP không detect nên coi không có PII**, bỏ false negatives.
19. **DLP log raw matched text vào alert**, tạo copy mới.
20. **Dùng một public bucket cho cả ảnh static và hồ sơ restricted**.
21. **CDN origin private nhưng edge route public sai**, rò nội dung.
22. **Cache key thiếu tenant/auth context**, cross-tenant response.
23. **Chỉ nhìn current object**, bỏ versions/generations.
24. **Coi delete marker như physical erase mọi bản**.
25. **Không giới hạn quyền đọc noncurrent version**, masking bị bypass.
26. **Lifecycle chỉ áp current version**, old raw versions tồn tại lâu.
27. **Object age được coi cùng retention trigger**, bỏ purpose end.
28. **Không có owner/approval của retention/hold**, giữ vô hạn.
29. **Xóa object đang legal hold**, gây mất chứng cứ phải giữ.
30. **Immutable retention được coi cho phép dùng dữ liệu ngoài purpose**.
31. **Object lock quá dài không review**, tăng dữ liệu giữ thừa.
32. **Destroy shared KMS key để xóa một record**, phá backups hợp lệ.
33. **Key disabled bị coi dữ liệu đã xóa**, còn key backup/plaintext.
34. **Encryption enabled bị coi không thể lộ**, vẫn có IAM sai.
35. **Không inventory replica/cross-region copies**, báo source đã xóa sạch.
36. **Không kiểm delete replication semantics**, missing targets.
37. **Xóa origin rồi coi CDN/offline download biến mất**.
38. **Không xem exports/AI/OCR/RAG là object copies**, bỏ lineage.
39. **Raw OCR trong log/queue**, tạo bản sao ngoài control plane.
40. **Event notification lặp làm scan/purge chạy lại sai version**.
41. **Event trễ tái tạo object đã tombstone**, thiếu revision gate.
42. **Quarantine không có TTL**, orphan objects sống mãi.
43. **Multipart uploads chưa hoàn tất không dọn**, tăng rủi ro/chi phí.
44. **Production object dùng làm canary test**, vô tình gây sự cố.
45. **Verifier thiếu list versions permission nhưng ghi PASS**, evidence sai.
46. **DELETE accepted bị coi mọi copies purged**, bỏ readback.
47. **Restore từ snapshot cũ rồi mở serving trước ledger**, hồi sinh PII.
48. **SaaS provider ACK ngắn bị coi physical wipe**, thiếu scope.
49. **Policy-as-code xanh được coi production an toàn**, bỏ runtime drift.
50. **Báo 100% compliant từ public bucket count=0**, bỏ purpose/recipient.
51. **Không audit bulk exports**, viewer thành distributor.
52. **Copy file vào ticket để điều tra**, mở rộng phạm vi dữ liệu.
53. **Không tách audit metadata khỏi raw object body**, log thành kho PII.
54. **Không version policy và source revision**, khó kiểm quyết định.
55. **Không có owner cho PENDING/UNKNOWN**, cleanup đọng vô thời hạn.
56. **Giả định “cloud xử lý hết”**, bỏ trách nhiệm khách hàng/SaaS.
57. **Không review quyền của backup/KMS admins**, bypass least privilege.
58. **Không kiểm test/restore clones**, copies sống ngoài retention.
59. **Đổi classification mà không kiểm CDN/index/processor**, rủi ro lan rộng.
60. **Dùng cùng policy cho public assets, raw identity và immutable backups**, sai purpose.

## 51. Bài thực hành tổng hợp: object storage cho hệ xác minh và hỗ trợ

Một nền tảng giả lập có:

- **A — Customer profile DB:** email, phone, account ref, tenant.
- **B — Identity image bucket:** object chứa mặt trước/sau giấy tờ restricted.
- **C — Quarantine namespace:** upload trực tiếp của browser.
- **D — OCR processor:** tạo text và JSON extracted fields.
- **E — Derived object store:** thumbnails, text, converted PDF.
- **F — Search/RAG index:** chunks, embeddings, metadata.
- **G — Temporary export bucket:** CSV/PDF cho support workflow.
- **H — Public static bucket/CDN:** logo/ảnh sản phẩm được duyệt.
- **I — Cross-region replica:** bản recovery của B/E.
- **J — Backup/immutable vault:** snapshots và old versions.
- **K — SaaS processor:** OCR/AI provider giữ logs/backups riêng.
- **L — Observability/SIEM:** storage access logs, SDK traces.
- **M — Dev/test restore:** môi trường staging có clone snapshot.
- **N — Governance:** classification, purpose, policy, hold, deletion ledger, audit.
- **O — User downloads:** URL đã phát, browser caches/offline copies.

### Diễn biến

1. Uploader chọn file `nguyen-van-a-id-front.jpg`; backend dùng filename thật làm object key trong B.
2. Browser được cấp presigned PUT vào B, upload xong có thể nhận presigned GET trước scan.
3. Client tự đặt tag `classification=PUBLIC` để giảm kiểm tra.
4. Một test CDN rule làm một prefix thuộc B có thể đọc ngoài quyền ứng dụng.
5. Service account của app có `List/Get/Put/Delete` mọi bucket, kể cả H, J.
6. OCR D sinh text E và chunks F; lineage chỉ giữ source key, không có source revision.
7. Support agent tenant A thay `assetRef` sang tenant B và nhận nội dung qua app proxy.
8. G tạo CSV có email, phone và raw OCR dù đối tác chỉ cần status.
9. L ghi toàn bộ presigned URL và object key có email trong access traces.
10. I replicate B nhưng team không biết delete events có đi tới replica không.
11. B bật versioning; khi xóa ảnh chỉ tạo delete marker, v1 vẫn có raw.
12. J immutable backup còn bản trước khi hồ sơ hết purpose.
13. K trả `RECEIVED` với deletion request, chưa xác nhận subprocessor.
14. M restore snapshot cũ và mở app trước khi áp deletion ledger.
15. Security nói “đã block public buckets; hệ thống an toàn rồi”.
16. Privacy yêu cầu chứng minh dữ liệu ảnh đã được xử lý theo scope mà không phá backup có nghĩa vụ giữ.

### Nhiệm vụ

1. Vẽ object/copy graph cho A–O, chỉ ra trust boundaries, source/derived assets, region, processors và recipients.
2. Đề xuất **namespace design** không chứa tên/email/số giấy tờ trong key.
3. Thiết kế authentication/authorization cho upload và download theo tenant/case/purpose.
4. Phân quyền app/uploader/scanner/exporter/lifecycle worker/security auditor.
5. Thiết kế **quarantine scan → authoritative classification → publish** không cho client bypass.
6. Nêu các risks của presigned URL, CDN và logs; chọn capability TTL và revoke strategy theo use case.
7. Phân biệt metadata tags và authoritative classification; viết policy chống downgrade.
8. Tách public assets H khỏi restricted B, đưa ra tests public access.
9. Viết YAML policy cho B/G và lifecycle/retention riêng.
10. Tạo inventory cho versions/replicas/old locks và deletion manifest.
11. Thiết kế **version-aware deletion** theo source revision, hold và scope.
12. Giải thích vì sao delete marker không chứng minh v1 đã purge.
13. Thiết kế reconcile I, K và J; ghi pending đúng thay vì all deleted.
14. Thiết kế restore gate cho M trước serving/AI retrieval.
15. Sửa cách log ở L để không lưu raw URL/PII.
16. Lập **3 positive tests, ít nhất 10 negative tests, một restore test và một synthetic canary**.
17. Viết báo cáo có giới hạn, đủ để data owner quyết định tiếp tục xử lý.

### Hướng giải tham khảo

| Vấn đề | Kiểm soát đề xuất | Điều cần kiểm chứng |
| --- | --- | --- |
| Key chứa tên giấy tờ | Opaque generated key + restricted mapping | Không raw PII trong key/log/URL |
| Direct PUT vào B | Chỉ upload quarantine C theo capability giới hạn | Upload không được publish |
| Client tag PUBLIC | Authoritative classification theo server | Tag không hạ nhãn |
| CDN rule đọc B | Public path H tách biệt, deny B | Anonymous/CDN test fail closed |
| App role toàn quyền | Least privilege từng workload | Không List/Delete trên J/H khi không cần |
| OCR/RAG thiếu version | Source/derived ref và revision | Deletion/reclassification propagate |
| Cross-tenant IDOR | Registry ownership và business authz | User A không đọc B |
| CSV G dư fields | Export field allowlist + approval/TTL | Chỉ status cần thiết |
| L ghi signed URL | Structured metadata logging | Không capability trong telemetry |
| I chưa chắc delete | Per-replica target verification | `PENDING` tới khi kiểm |
| B versioning | List/handle eligible versions | Delete marker không đủ |
| J immutable backup | Controlled pending + restore gate | Không dùng ngoài purpose |
| K nhận request | Processor ACK theo scope, backup/subprocessor | `ACK_PENDING` |
| M restore sớm | Quarantine + current deletion ledger | Không hồi sinh raw |
| Security chỉ check public | Multi-layer policy/runtime tests | Bao phủ IAM, app, egress, copies |

**Ba test dương:** User được phân công xem đúng version active của case thuộc tenant mình; upload vào quarantine được scan và gắn nhãn server rồi mới được đọc; export status chỉ có approved fields và TTL.

**Mười test âm:** anonymous GET B; cross-tenant assetRef; client tag PUBLIC; presigned PUT dùng thành GET; presigned GET quá hạn; CDN bypass B; scanner timeout nhưng publish; signed URL có mặt trong log; IAM role app delete backup; object v1 vẫn đọc được sau mask; source delete không xử lý replica; delayed event reinsert; provider ACK received bị coi deleted; restore trước ledger; file lớn/malware giả loại content; raw OCR trong CSV.

**Restore test:** snapshot có `DOC-TEST-104` revision 4, deletion ledger revision 5. Sau restore trong vùng cách ly, document không được serving hoặc indexed, và việc áp ledger phải có verification trước khi release.

**Canary:** `SYNTHETIC_OBJECT_CANARY_6M2` chỉ hiện trong test objects được cấp quyền, không trong public CDN/unauthorized download/alert/log; kiểm cả older versions, replica và DLQ theo scope có thể quan sát.

### Báo cáo mẫu

```text
Object asset: DOC-DEMO-104
Tenant: TENANT-DEMO-A
Policy: OBJECT-RESTRICTED-IDENTITY-V1 (example)
Purpose: CASE_VERIFICATION

Verified in tested scope:
- Direct public GET blocked on approved restricted path.
- Current version not served after deletion decision.
- New upload path requires scan and server-side label.

Pending / limited visibility:
- Old version v1 under retention review.
- Cross-region replica delete propagation.
- CDN caches and already downloaded copies.
- OCR/AI processor backup and subprocessor ACK.
- Immutable backup expiry and restore replay checks.
- Legacy logs containing physical keys/signed URLs.

Conclusion: OBJECT_LIFECYCLE_RECONCILING.
No basis to claim ALL_OBJECT_COPIES_PURGED.
```

Đây là **báo cáo giả lập**, không phải bằng chứng tuân thủ của một hệ thực.

## 52. Câu hỏi tự kiểm tra

1. Bucket “private” có đủ bảo đảm app không bị IDOR không?
2. Object key không có email có tự làm object anonymous không?
3. Một `DELETE` current key có luôn xóa mọi old versions không?
4. Một presigned URL còn hiệu lực có thể bị người khác dùng nếu được chuyển tiếp không?
5. User bị revoke trong app có tự khiến mọi URL đã phát vô hiệu tức thì không?
6. Object được mã hóa KMS có thể vẫn lộ qua role quá quyền không?
7. Uploader tự gắn `classification=PUBLIC` có đủ làm nhãn authoritative không?
8. Quarantine nên có TTL, owner và bị cấm phục vụ trước scan không?
9. Malware scan sạch có chứng minh object phù hợp processing purpose không?
10. Một CDN cache có thể là bản sao độc lập cần invalidation không?
11. Xóa source object có tự xử lý OCR/RAG/processor/export copies không?
12. Provider API 204 có đủ khẳng định mọi bytes vật lý đã được ghi đè không?
13. Legal hold có thể cần bảo vệ một version đang đến hạn purge không?
14. Một backup cũ có thể hồi sinh PII nếu restore không áp ledger không?
15. Authz theo tenant/case ở app có thể cần thêm vào IAM không?
16. Mọi metadata/tags đều vô hại nếu body đã mã hóa không?
17. Hash/disable KMS key có tự xóa plaintext đã download không?
18. Object policy YAML minh họa tự vận hành trên S3/Azure/GCS không?
19. Một verifier thiếu quyền liệt kê old versions có nên ghi UNKNOWN không?
20. Lọc PII chỉ trong logs collector có chứng minh raw chưa từng nằm ở stdout không?
21. Có nên tách quyền read, list, version read, delete, tag và share không?
22. Một object bị restricted mà được copy ra export bucket có cần review purpose/recipient không?
23. Retention due có luôn đồng nghĩa purge đã hoàn tất không?
24. Một test canary đạt ở region A có chứng minh region B và SaaS provider an toàn không?
25. Nếu cloud provider không cho xem backup nội bộ, có nên nói physical deletion đã được tự mình verified không?

**Đáp án:** Câu 1–3, 5–7, 9, 11, 12, 16–18, 20, 23–25 là **không**. Câu 4, 8, 10, 13–15, 19, 21, 22 là **có**. Hãy nêu chính xác **policy, source, scope, owner, thời điểm, target, phương pháp và giới hạn** của mọi tuyên bố về quyền truy cập hoặc xóa dữ liệu.

## Ghi nhớ

**Object storage policy là chính sách vòng đời và truy cập dữ liệu, không chỉ là cấu hình “bucket private”.** Một object gồm **body, key, metadata, tags, versions và copy lineage**; cả các thành phần này có thể chứa hoặc làm lộ dữ liệu nhạy cảm. Thiết kế bắt đầu bằng **inventory, classification, purpose, tenant/subject ownership, allowed actions, approved region/recipients và retention**, sau đó mới ánh xạ thành **application authorization, IAM/resource policies, public-access guardrails, TLS/KMS, upload quarantine, scan và download capabilities**. **Presigned URL là bearer capability**, không thay business authorization; **encryption không thay least privilege**; **tag do client gửi không thay nhãn authoritative**. Phải bảo vệ **noncurrent versions, delete markers, locked copies, replicas, CDN caches, OCR/RAG derivatives, exports, logs, SaaS processors, backups và test restore**. Khi đến hạn hoặc nhận yêu cầu xóa, **kiểm hold/policy, dựng manifest, restrict access, xử lý từng target, tái áp deletion ledger trước serving sau restore và xác minh theo scope**; ghi `PENDING/UNKNOWN/EXCEPTION` trung thực khi chưa đủ bằng chứng. Mục tiêu cuối cùng là **lưu và phục vụ đúng loại object cho đúng mục đích, quyền, nơi nhận và thời hạn — đồng thời không để object storage trở thành đường vòng giữ hoặc chia sẻ dữ liệu vượt mức cần thiết**.
