# Replica classification: Phân loại bản sao dữ liệu theo nguồn, nội dung và vòng đời

> **Chương:** Backup và bản sao  
> **Chủ đề:** Replica classification  
> **Ngữ cảnh mô-đun:** SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION — Thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ. Người học áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **replica, backup, snapshot, standby, mirror, CDC copy, materialized view, cache, search projection, export và dữ liệu dẫn xuất**, cùng tác động của từng loại đối với việc phân loại.
2. Thiết kế **inventory và replica lineage graph** nối dữ liệu nguồn tới từng bản sao, bao gồm tenant, field/category, mức nhạy cảm, purpose, owner, vùng lưu trữ, recipient, policy version và lifecycle.
3. Giải thích khi nào bản sao cần **kế thừa phân loại của nguồn**, khi nào **phải đánh giá lại do chuyển đổi/ghép dữ liệu**, và vì sao không được tự hạ nhãn chỉ vì đã mã hóa, nén, token hóa hoặc đặt ở standby.
4. Tách **data category, sensitivity label, access purpose, environment, region, retention, encryption/key scope và disposal state** thành các thuộc tính khác nhau, không thay toàn bộ bằng một cờ Confidential.
5. Đánh giá rủi ro của **sync/async replication, CDC, read replica, failover, restore, cross-region replication, object versioning, managed backups, external provider và test copies**.
6. Đưa nhãn và quyết định quyền vào **replication contract, pipeline, policy engine và destination enforcement**, xử lý missing/conflicting labels, stale updates, race, deletion/retention exceptions.
7. Thiết kế **policy-as-code, JSON contract, SQL inventory, Java/Spring Boot mô hình**, bảng test, chỉ số và tình huống ứng dụng có bằng chứng theo từng replica.
8. Phân biệt chính xác **replica được tạo**, **nhãn đã truyền**, **policy đã áp**, **bản sao đã được kiểm tra** và **xóa/thu hồi đã xác minh**.

## 1. Replica classification là gì?

**Replica classification** là quá trình **xác định, gắn, truyền và kiểm chứng thông tin phân loại dữ liệu** đối với những bản sao được tạo từ một nguồn hoặc từ nhiều nguồn. Mục tiêu là **bản sao không được xử lý, phục vụ hoặc giữ lại với mức bảo vệ thấp hơn mức cần thiết đối với nội dung và ngữ cảnh của nó**, đồng thời không mặc định mở rộng việc sử dụng dữ liệu chỉ vì đã có bản copy.

Ví dụ cơ sở dữ liệu giao vận có bảng đơn hàng chứa **recipientPhone** và **deliveryAddress**. Hệ thống tạo một read replica ở vùng khác để phục vụ tìm kiếm. Nếu nguồn có nhãn Confidential nhưng replica chỉ được nhận diện là “database performance”, tài khoản BI có thể truy vấn trực tiếp dữ liệu nhạy cảm vì pipeline không chuyển thông tin phân loại hay quyền theo mục đích.

Replica classification hỏi:

- Dữ liệu **được sao từ đâu, ở phiên bản nào**?
- Bản sao chứa **đúng dữ liệu gốc**, một phần hay dẫn xuất?
- Nó chứa **những field/category và subject/tenant nào**?
- Classification nào **áp cho dữ liệu thực**, không chỉ tên hệ thống?
- Mục đích replica là **HA/DR, query scaling, analytics, backup, test** hay mục đích mới?
- Ai có thể **đọc, export, restore, decrypt hoặc chuyển tiếp** từ replica?
- Có retention, hold, deletion hoặc correction nào cần được **lan truyền/đối soát**?
- Bằng chứng nào xác nhận **label và enforcement đã có hiệu lực tại destination**?

**Sao chép dữ liệu không tự tạo thêm quyền sử dụng.** Một replica có thể dùng cho phục hồi thảm họa nhưng không có nghĩa mọi service tại vùng phục hồi được truy cập raw customer records.

### 1.1. Ví dụ nhanh

~~~text
Primary orders DB:
  field categories: contact + location + operational note
  label: Confidential / selected fields Restricted
  purpose: order fulfillment, authorized support

Read replica A:
  logical full copy -> giữ classification tương ứng
  purpose: read scaling, chỉ principal theo quyền
  khu vực: vùng được duyệt

Analytics replica B:
  projection: regionCode + approved aggregates
  classification: phải đánh giá lại theo đầu ra thực
  purpose: approved operations reporting

Backup snapshot C:
  chứa ciphertext có thể giải mã qua KMS
  classification: không tự trở thành Public
  purpose: disaster recovery và retention riêng

Test fixture D:
  dữ liệu synthetic đã được xác minh
  classification: theo nội dung và ngữ cảnh fixture
  không được suy rằng snapshot production = synthetic
~~~

Không có một quy tắc đơn giản “mọi replica giống hệt nguồn” phù hợp với **bản tổng hợp đã xử lý khác biệt**. Nhưng bản sao raw đầy đủ không được **tự hạ nhãn** chỉ vì định dạng, vùng hoặc môi trường mới.

## 2. Phân biệt replica với các loại bản sao

| Kiểu | Cơ chế thường gặp | Nội dung tiềm năng | Điểm cần phân loại |
| --- | --- | --- | --- |
| **Synchronous replica** | Ghi/đồng bộ gần giao dịch nguồn | Cùng record hoặc mức gần tương đương | Quyền/nhãn trên mọi node, consistency và promotion |
| **Asynchronous read replica** | Áp dụng log/update trễ | Raw dataset có lag | Lag của data, label, revoke và deletion |
| **Standby/DR replica** | Nhận dữ liệu để failover | Full/partial copy | Quyền dormant, khóa, region, promotion |
| **Database snapshot** | Ảnh chụp tại thời điểm | Record, index, schema, có thể backup key metadata | Retention, restore, scope và quyền |
| **Incremental backup** | Chỉ delta giữa các mốc | Tập backup đầy đủ có thể tái dựng dữ liệu | Dependency chain và old versions |
| **Object replication** | Sao object/version sang bucket/vùng | File, metadata, historical versions | Object tags, ACL, lifecycle, versioning |
| **CDC / event mirror** | Change events được gửi tới consumer | Before/after values và metadata | Payload thừa, DLQ, replay, schema |
| **Materialized view** | Tạo projection/truy vấn đã tính | Field subset hoặc aggregated | Nội dung, join và suy luận |
| **Search index** | Index terms, stored fields, suggestions | Có thể giữ raw text/OCR và embeddings | Nhãn dẫn xuất, user queries và cleanup |
| **Vector store** | Chunks, vectors, metadata | Derived text, identifiers, embeddings | Liên kết cá nhân, scope và deletion |
| **Cache/session copy** | Lưu tạm kết quả/đối tượng | Raw response/fields | Principal isolation, TTL, revoke |
| **File export** | CSV, XLSX, PDF, ZIP | Bản raw hoặc đã redact | Recipient, scope, metadata và permanence |
| **Nonprod copy** | Clone DB hoặc fixture | Raw production nếu thiếu kiểm soát | Test purpose và quyền developer |
| **External processor copy** | SaaS/partner nhận dataset | Theo contract; có thể có onward copies | Recipient/purpose, attestation, xóa |

Đối với bài này, **replica** dùng theo nghĩa rộng là bản sao có quan hệ **nguồn–đích**, nhưng khi đánh giá khả năng nhất quán hoặc xóa, phải xác định **loại cụ thể**. Ví dụ không mô tả độ trễ của backup snapshot giống như read replica.

## 3. Threat model: Điều gì có thể sai khi classification không theo bản sao?

| Sai lệch | Tình huống | Tác động |
| --- | --- | --- |
| Nhãn nguồn bị bỏ khi replication | Replica DB không có metadata Confidential | BI/admin đọc raw ngoài nhiệm vụ |
| Gắn nhãn Public do môi trường | Staging clone có production PII | Người dùng test tiếp cận dữ liệu thật |
| Cross-region không được review | DR copy tới vùng không nằm trong scope phê duyệt | Mở rộng processing location |
| Access rộng ở standby | Tài khoản operator có thể dump DB raw | Tăng blast radius |
| Encryption bị coi là anonymization | Encrypted backup gắn Public | Quản trị quyền/kho không phù hợp |
| Label lag | Dữ liệu đã nâng nhãn Restricted nhưng replica còn Internal | Quyền cũ vẫn có hiệu lực |
| Deletion/correction lag | Source xóa/sửa nhưng bản sao phục vụ giá trị cũ | Rò rỉ hoặc quyết định sai |
| Alias/failover đổi người đọc | DR promotion dùng ACL mặc định rộng | Quyền tăng sau failover |
| Mixed data bị đánh giá thấp | Materialized view join nhiều nguồn nhạy cảm | Tái nhận diện/side channel |
| Dữ liệu phái sinh không có lineage | OCR text/search chunks không được gắn category | Bypass retention/masking |
| Backup mất owner | Snapshot cũ tồn tại sau decommission | Không ai chịu trách nhiệm xóa/restore |
| Truyền raw qua event | CDC trước/sau chứa contact, consumer không cần | Over-sharing và tạo DLQ copies |
| Scanner nhầm | Detector không thấy sensitive field trong ảnh | False confidence |
| Restore đưa nhãn/role cũ trở lại | Snapshot từ trước correction/revoke | Policy regression |

### 3.1. Đối tượng cần bảo vệ

Không chỉ raw data. **Replica inventory, object paths, subject refs, tenant refs, replication credentials, encryption key aliases và access logs** có thể làm lộ thông tin hoặc hỗ trợ truy cập trái phép. Phân loại metadata này theo mức rủi ro riêng; không in toàn bộ vào dashboard công khai.

### 3.2. Phạm vi không thể bảo đảm tuyệt đối

Một inventory không hoàn chỉnh có thể bỏ sót bản copy ngoài công ty, laptop, file email hoặc provider log. Kết quả VERIFIED chỉ có giá trị trong **scope, thời điểm, bằng chứng và topology đã được xác minh**; không đồng nghĩa không có bản copy chưa phát hiện.

## 4. Taxonomy: Phân loại cái gì trên một replica?

Nên tách ít nhất **sáu chiều**, không nhét vào một chuỗi label:

| Chiều | Ví dụ | Quyết định chịu ảnh hưởng |
| --- | --- | --- |
| **Data category** | contact, identity, location, health note, credential | Loại dữ liệu và yêu cầu xử lý |
| **Sensitivity level** | Public, Internal, Confidential, Restricted (ví dụ nội bộ) | Baseline bảo vệ, quyền và kiểm soát |
| **Purpose/process** | active_delivery, DR_restore, analytics | Dữ liệu có cần cho consumer không |
| **Recipient/environment** | service, tenant, partner, prod, staging | Ai được xử lý, boundary nào |
| **Location/region** | Approved-region-1, Secondary-region-2 | Nơi xử lý, hợp đồng và policy location |
| **Lifecycle/disposition** | active, archived, held, deletion_pending | Có tiếp tục phục vụ, giữ hay xóa |
| **Protection state** | encrypted, masked, tokenized, raw, synthetic_verified | Đặc tính bản sao và key access |
| **Lineage/quality** | sourceRef, transformationRef, version, conflict | Bằng chứng kế thừa hay đánh giá lại |

**Sensitivity** và **location** không thể hợp nhất: một bản sao vẫn Confidential ngay cả khi nó được lưu trong vùng được duyệt. **Encrypted** là trạng thái bảo vệ, không phải bằng chứng nội dung đã vô danh.

### 4.1. Nhãn trên asset khác nhãn trên từng field

Một database có thể chứa nhiều field khác nhau. Có thể áp label toàn asset để thiết lập **baseline bảo vệ phù hợp với dữ liệu nhạy cảm hiện có**, đồng thời lưu **field/category labels** để thực hiện **projection và minimization theo consumer**. Không dùng label chung làm lý do cấp toàn bộ raw asset cho bất kỳ ai đạt clearance.

### 4.2. Nhãn cao nhất là guardrail, không thay phân tích nội dung

Khi lưu nhiều category trong một physical backup, baseline bảo vệ của backup phải **đủ mạnh cho nội dung thực tế**. Nhưng không tự chuyển mọi field thành cùng loại PII hoặc áp cùng retention cho mọi mục đích; metadata chi tiết giúp thiết kế disposition và quyền chính xác hơn.

## 5. Nguyên tắc kế thừa classification từ nguồn

Quy tắc mặc định hữu ích là:

**Một replica giữ nguyên nội dung nhạy cảm của nguồn phải giữ mức bảo vệ tương ứng hoặc mạnh hơn, trừ khi có quá trình chuyển đổi và đánh giá lại được chứng minh.**

Điều này có nghĩa:

1. **Full fidelity logical replica:** giữ category/label hiệu lực của dữ liệu nguồn; kiểm tra cả metadata và cách thực thi.
2. **Encrypted at rest:** không tự hạ classification; plaintext vẫn có thể được đọc bởi principal có quyền key/database.
3. **Compressed/archive format:** không tự hạ label; giải nén có thể phục hồi dữ liệu đầy đủ.
4. **Read-only standby:** read-only không đồng nghĩa ít nhạy cảm.
5. **Raw event mirror:** dữ liệu before/after, metadata và DLQ có thể nhạy cảm như nguồn.
6. **Partial/field-filtered replica:** đánh giá dựa **nội dung thật và khả năng liên kết**, không chỉ số cột đã bỏ.
7. **Aggregated/anonymized derivative:** chỉ cân nhắc phân loại khác sau review **khả năng suy luận, nhóm nhỏ, phép kết hợp, provenance và purpose**.
8. **Synthetic dataset:** phân loại theo dữ liệu thật sự đã tạo và xác minh; không lấy tên file “synthetic” làm bằng chứng.

### 5.1. Vì sao “đã hash” không đủ để hạ nhãn?

Nếu field là email hoặc số điện thoại ít entropy, **hash trần** có thể bị dò hoặc đối chiếu từ một danh sách nhỏ. Tokenization có mapping/vault cũng có khả năng liên kết. Cần đánh giá **reidentification/inference risk** và quyền đối với mapping, không gắn Public chỉ vì không còn thấy raw string.

### 5.2. Vì sao “chỉ lấy 4 chữ số cuối” vẫn có thể nhạy cảm?

Last-four có thể giúp xác minh hoặc liên kết người khi kết hợp tên, địa chỉ, đơn hàng hoặc dữ liệu công khai. Partial masking cần purpose và field review; không mặc định anonymized.

## 6. Phân loại bản sao đã chuyển đổi: Khi nào cần review mới?

Bản sao sau transformation không nhất thiết có cùng classification tổng thể nếu **nội dung và rủi ro thật sự thay đổi**. Nhưng thay đổi cần căn cứ.

| Transformation | Có thể làm gì? | Điều cần kiểm tra trước khi đổi nhãn |
| --- | --- | --- |
| Remove fields | Loại raw phone/address khỏi replica | Free text, keys, logs, retained history còn PII? |
| Coarse location | Thay địa chỉ bằng vùng | Nhóm nhỏ, kết hợp timestamp, lịch giao |
| Aggregate | Tổng số đơn theo khu vực | Differencing, truy vấn lặp, uniqueness |
| Mask values | Thay một phần bằng placeholder | Length/last4/domain leakage, original copy |
| Tokenize | Thay ID bằng scoped reference | Mapping, tính ổn định, joinability |
| Hash identifiers | Tạo hash cho join | Entropy, salt/key, lookup oracle |
| Encrypt | Chuyển plaintext thành ciphertext | Ai có decrypt key, metadata còn gì |
| OCR/extract | Biến ảnh thành searchable text | Có thể **tăng** phạm vi lộ nội dung |
| Join datasets | Tạo bảng enriched | Có thể **tăng** khả năng tái nhận diện |
| Embedding | Text sang vector | Chunk payload, metadata, membership inference |
| Generate synthetic | Sinh dữ liệu giả | Memorization/copying thực từ training input? |

### 6.1. Declassification là một workflow có thẩm quyền

Không để ETL tự gắn **Public** sau khi chạy hàm mask. Một thay đổi label nên có:

- owner/reviewer xác minh;
- transformation version và input/output scope;
- kiểm thử sample/synthetic phù hợp;
- đánh giá nguy cơ liên kết lại qua các nguồn khác;
- kết luận theo category và purpose;
- timestamp/policy version/evidence;
- expiration/re-review trigger khi code, data hoặc recipient thay đổi.

### 6.2. Khi kết hợp nhiều nguồn

Một output chứa join giữa **vùng giao, thời gian và mã khách** có thể suy ra địa chỉ dù từng input được coi là ít nhạy cảm. Classification phải đánh giá **nội dung kết hợp và khả năng suy luận mới**; không dùng quy tắc máy móc “lấy min(label)” hoặc “mask one field là đủ”.

## 7. Data lineage graph: Bản đồ nguồn và bản sao

Để phân loại đúng, phải biết **replica phát sinh từ đâu và đang phục vụ ai**.

~~~mermaid
flowchart TD
    A[(Orders primary)] --> B[(Read replica)]
    A --> C[(DR standby)]
    A --> D[CDC topic]
    A --> E[(Backup snapshots)]
    D --> F[(Warehouse view)]
    D --> G[(Search index)]
    H[(Proof-of-delivery PDFs)] --> I[OCR extraction]
    I --> G
    G --> J[(Vector collection)]
    F --> K[Approved analytics export]
    B --> L[Support API]
    C --> M[Failover serving API]
    N[Classification and lineage registry] --> A
    N --> B
    N --> C
    N --> D
    N --> E
    N --> F
    N --> G
    N --> I
    N --> J
    O[Policy engine and audits] --> L
    O --> M
    O --> K
~~~

### 7.1. Node và edge cần metadata riêng

**Node replica:** assetRef, copyRef, replicaType, tenant scope, fields/category, sensitivity, location, owner, lifecycle, key scope.

**Edge replication:** sourceRef, destinationRef, transformationRef, trigger, sync mode, watermark/version, policyRef, credentialRef, error/retry/lag status.

Không nhất thiết lưu mật khẩu/key trong graph; chỉ cần **safe keyRef/credentialRef và owner**, với quyền hạn chế metadata nhạy cảm.

### 7.2. Lineage không đồng nghĩa tái tạo raw contents

Hãy lưu **schema, field IDs, data categories và fingerprints phù hợp**, không export toàn bộ customer rows vào registry chỉ để chứng minh replica. Metadata và samples cũng cần quyền và retention riêng.

## 8. Metadata contract gắn với mỗi replica

Một JSON contract minh họa:

~~~json
{
  "replicaRef": "REPLICA-DEMO-017",
  "sourceAssetRef": "ORDERS-PRIMARY-DEMO",
  "sourceVersionRef": "SOURCE-SCHEMA-V7",
  "replicaType": "ASYNC_READ_REPLICA",
  "tenantScopeRef": "TENANT-GROUP-DEMO",
  "dataCategories": [
    "personal.contact",
    "personal.location",
    "operational.note"
  ],
  "sensitivity": "Confidential",
  "fieldLabelVersion": "CLASSIFICATION-V6",
  "purposeRefs": ["approved_read_scaling"],
  "regionRef": "APPROVED-SECONDARY-REGION",
  "recipientRefs": ["ORDER-QUERY-SERVICE"],
  "protection": {
    "encryptionAtRest": true,
    "keyScopeRef": "KMS-REPLICA-DEMO",
    "rawReadRestricted": true
  },
  "replication": {
    "mode": "ASYNC",
    "lastAppliedSourceVersion": "EVENT-V234",
    "classificationWatermark": "CLASSIFICATION-V6"
  },
  "retentionPolicyRef": "READ-REPLICA-LIFECYCLE-V4",
  "holdRefs": [],
  "ownerRef": "DATA-OWNER-DEMO",
  "policyVersion": "REPLICA-POLICY-V5",
  "verificationState": "PENDING_TARGET_POLICY_CHECK"
}
~~~

Contract này là **schema học tập**, không phải chuẩn của một vendor. Những trường **encryptionAtRest=true** và **sensitivity=Confidential** là **tuyên bố cần xác minh**, không đủ để khẳng định key/IAM, ACL hoặc network đã an toàn.

### 8.1. Trạng thái metadata nên tách biệt

- **LABEL_PROPOSED** — label được gợi ý.
- **LABEL_APPROVED** — người có thẩm quyền đã review.
- **LABEL_PROPAGATED** — metadata đã gửi tới destination.
- **LABEL_APPLIED** — destination ghi/đọc được label.
- **POLICY_ENFORCED** — PEP quyền và giới hạn thực sự có hiệu lực.
- **VERIFIED** — có evidence thử đường truy cập và bản sao đúng scope.

Một API nhận tag thành công không tự chứng minh **POLICY_ENFORCED**.

## 9. Một bản sao có nhiều classification dimensions

Giả sử một backup chứa bảng orders với contact và một bảng billing có chứng từ nhạy cảm hơn. Thay vì gộp hết vào một label không rõ nghĩa, metadata có thể lưu:

~~~yaml
replicaRef: DR-SNAPSHOT-DEMO-021
replicaType: DATABASE_SNAPSHOT
baselineProtectionRef: restricted_backup_controls
includedAssets:
  - sourceRef: orders
    categories: [personal.contact, personal.location]
    sensitivity: Confidential
  - sourceRef: billing_evidence
    categories: [financial.document]
    sensitivity: Restricted
scope:
  purpose: approved_disaster_recovery
  recipientRef: recovery_team
  locationRef: approved_recovery_location
  accessRef: time_bounded_restore_role
retentionPolicyRef: approved_backup_policy
classificationState: REVIEWED
~~~

Chính sách backup có thể dùng **baseline bảo vệ đủ cho phần nhạy cảm nhất** trong snapshot, nhưng không suy rằng hai asset có cùng purpose hay lifecycle xóa. Metadata chi tiết vẫn hữu ích khi thiết kế restore, extraction hoặc disposition có scope.

### 9.1. Phân loại metadata của chính replica

Object path như **tenant-a/users/identity-documents/** có thể chứa thông tin về tenant và loại dữ liệu ngay cả khi object được mã hóa. Classify **names, identifiers, catalog, restore manifests, access logs** phù hợp, tránh rò metadata qua public dashboards.

## 10. Source-of-truth cho classification

Không nên để tất cả replica owners tự chọn nhãn độc lập mà không có cơ chế hòa giải. Thông thường cần:

- **Source data owner:** chịu trách nhiệm category, sensitivity, purpose gốc.
- **Classification catalog:** lưu nhãn được phê duyệt, provenance và version.
- **Lineage registry:** biết source–destination và transformation.
- **Replica owner:** xác nhận dữ liệu thực/đường sử dụng trên destination.
- **Policy decision service:** quyết định cách xử lý khi nhãn thiếu, xung đột hoặc tăng mức.
- **PEP ở destination:** thực thi quyền, encryption, output minimization, share/export.
- **Review/evidence ledger:** chứng minh label và policy đã áp.

### 10.1. Version và nguồn được tin cậy

Một client có thể gửi **label=Public** hoặc **purpose=test**. Không nhận các field đó như quyết định có thẩm quyền khi tạo replica. Registry/destination phải xác minh **source identity, assetRef, labelVersion và approval**, không chỉ tin payload event.

### 10.2. Source label không bất biến mãi

Khi data owner reclassify từ Internal sang Restricted, những replicas đang hoạt động phải được xác định và review. Điều này không luôn chỉ là đổi tag; có thể phải **revoke quyền, block egress, đổi KMS access, xử lý bản sao ở vùng không còn được phép hoặc ngừng query**.

## 11. Classification propagation trong replication pipeline

Một pipeline tốt truyền **data + classification context + policy version** hoặc bảo đảm destination có thể tra cứu dữ liệu phân loại hiện hành một cách tin cậy trước khi phục vụ.

~~~mermaid
flowchart TD
    A[Source data + approved classification] --> B[Replication/CDC adapter]
    B --> C[Auth + schema/version validation]
    C --> D[Destination replica writer]
    D --> E[Apply asset/field labels and controls]
    E --> F{Policy and label verified?}
    F -->|No| G[Quarantine/restrict serving + owner review]
    F -->|Yes| H[(Replica storage)]
    H --> I[Destination PEP: actor/action/purpose]
    I --> J[Allowed scoped output]
    K[Classification changes/retention/revokes] --> B
    K --> I
    L[Verification evidence] --> F
~~~

### 11.1. Không phụ thuộc hoàn toàn vào truyền tag qua một kênh

Một số hệ thống không hỗ trợ tags theo từng row/field, hoặc replication native chỉ copy data pages/log. Khi đó cần **catalog reference + enforcement qua schema/role/PEP và periodic reconciliation**, không giả định tag tự xuất hiện trên mọi database page.

### 11.2. Quyết định nguồn và đích phải tương thích

Destination có thể dùng nhãn khác do taxonomy/mapping. Cần **mapping version và kiểm tra nghĩa**; không tự map Restricted thành Internal vì một hệ thống chỉ có ba mức label. Nếu không biểu diễn được, **restrict/quarantine hoặc nâng baseline bảo vệ và review**, không tự hạ.

## 12. Đồng bộ và bất đồng bộ: Độ trễ của data khác độ trễ của label

**Replication lag** không chỉ là số giây dữ liệu. Có thể tách:

| Loại lag | Ví dụ | Rủi ro |
| --- | --- | --- |
| Data lag | Source có order mới, replica chưa có | Report chưa chính xác |
| Classification lag | Source nâng nhãn, replica còn nhãn cũ | Raw exposure theo policy cũ |
| Access revoke lag | Role/assignment hết nhưng replica PEP còn ALLOW | Stale permission |
| Retention/deletion lag | Source xóa dữ liệu nhưng replica còn | Phục vụ dữ liệu quá hạn |
| Correction lag | Source sửa nhầm khách, read replica trả giá trị cũ | Data quality harm |
| Key/policy lag | KMS grant/policy chưa cập nhật | Decrypt rộng hoặc không thể phục hồi |
| Location/recipient drift | Replica được chuyển đích ngoài scope | Bản sao đi nơi chưa duyệt |

Một replica có dữ liệu trễ vài giây có thể chấp nhận được cho báo cáo, nhưng **stale authorization** cho dữ liệu nhạy cảm có thể không chấp nhận ngay cả khi độ trễ ngắn. Cần risk-based control và **serving gate** tách biệt với lag đo bằng thời gian.

### 12.1. Đừng giả định nhãn được đồng bộ atomically với bytes

Native DB replication có thể chuyển dữ liệu mà không chuyển một catalog ngoài hệ thống trong cùng giao dịch. Thiết kế **version watermark, reconcile, fail-safe khi thiếu nhãn**, tránh phục vụ snapshot mới với policy cũ.

### 12.2. Sync replica cũng có rủi ro

Dù cập nhật dữ liệu gần đồng thời, **IAM grants, key policies, audit config và backup lifecycle** vẫn có thể không đồng bộ. “Synchronous” mô tả cơ chế dữ liệu/commit theo hệ thống, không phải bằng chứng toàn bộ security state giống nhau.

## 13. Object storage replication và metadata/tag drift

Object replication có thể sao nội dung, metadata, tags, ACL hoặc versions theo những quy tắc riêng của nhà cung cấp và cấu hình. **Không mặc định** mọi thuộc tính được sao giống nhau hoặc mọi thay đổi/xóa sau đó tự lan truyền.

Những câu hỏi cần test theo dịch vụ/phiên bản cụ thể:

- Object version nào được replicate? Có **delete marker** hay version trước không?
- Encryption mode và **KMS key** nào áp tại đích?
- Tags/classification custom được copy, transform hay bỏ?
- ACL/bucket policy có rộng hơn nguồn?
- Destination có **public access block** và logging tương đương không?
- Retention/hold/object lock có hiệu lực như mong muốn không?
- Sự kiện chuyển **metadata-only update** có được xử lý?
- Cross-region replication có nằm trong scope mục đích/địa điểm được duyệt?
- Dữ liệu restore từ version cũ có được reclassify trước serving?

### 13.1. Nhãn gắn trên object không đồng nghĩa ACL chặt

Một object tag **Restricted** chỉ có tác dụng bảo vệ nếu **bucket/IAM/policy/PEP** sử dụng tag hoặc baseline khác để thực thi. Một object có tag đúng vẫn có thể bị public share do ACL sai.

### 13.2. Không tin tên bucket

Bucket có tên **secure-backup** không chứng minh không có public policy, cross-account access, weak key grant hoặc storage replication ngoài scope. Classification cần inventory và kiểm tra permission thực tế.

## 14. Database read replicas, standby và failover

Read replica/standby có thể chứa **toàn bộ dữ liệu thô** và được kích hoạt phục vụ khi failover.

| Trạng thái | Cần kiểm tra |
| --- | --- |
| Primary serving | Row/field authorization, masking, encrypted fields |
| Replica read-only | Ai có quyền SELECT, EXPORT hoặc direct query? |
| Standby dormant | Quyền operator, KMS decrypt, replication credential |
| Promotion/failover | IAM/role grants, schema policies, routing, audit |
| Failback | Replica cũ có dữ liệu/policy stale không? |
| Replica decommission | Snapshot, retention, access tokens, DNS/connection refs |

### 14.1. Failover có thể làm quyền tăng bất ngờ

Một API thường kết nối primary qua service PEP nhưng trong DR dùng **read-only user có SELECT rộng** trên standby. Khi promotion, application hoặc BI client có thể truy cập raw ở đường mới. Test DR phải kiểm tra **data classification và effective authorization**, không chỉ RTO và số bản ghi.

### 14.2. Đừng để DR bypass purpose

DR/HA là lý do có bản sao; nó **không trao mục đích xử lý mới** cho mọi nhân viên. Mục đích **restore service** khác **analytics experiment** hoặc **debug bằng raw production copy**.

## 15. Cross-region, cross-account và bên xử lý dữ liệu

Một replica ở vùng địa lý khác hoặc tài khoản cloud khác có thể làm thay đổi:

- ai quản trị resource, network và keys;
- nơi dữ liệu được lưu/xử lý;
- ai có thể truy cập từ xa hoặc qua managed service;
- provider/subprocessor và hợp đồng;
- phạm vi log/snapshot/backup;
- yêu cầu xử lý nếu vendor exit hoặc region failover;
- khả năng xóa hoặc nhận attestation theo từng target.

Không tự tuyên bố một việc replication xuyên vùng **luôn** hợp pháp hoặc **luôn** bị cấm. Cần kiểm tra **chính sách nội bộ, căn cứ xử lý, hợp đồng và nghĩa vụ áp dụng trong ngữ cảnh cụ thể**.

### 15.1. “Approved region” không đồng nghĩa “approved recipient”

Ngay cả khi vùng được duyệt, **cross-account IAM role hoặc provider support identity** vẫn có thể vượt scope. Ngược lại, cùng một cloud account nhưng khác tenant/business process cũng cần permission riêng.

### 15.2. Region mapping cần thông tin đủ chính xác

Không dựa vào friendly name “Asia” hoặc “global” để suy dữ liệu chỉ ở một quốc gia. Dùng **region/locationRef đã được phê duyệt, residency controls, replication topology và provider-specific evidence**.

## 16. Encryption và KMS trên replicas

Mã hóa ở nguồn và đích có thể khác nhau:

| Thiết kế | Điều hỗ trợ | Không bảo đảm |
| --- | --- | --- |
| Storage encryption | Bảo vệ bản lưu trên disk/object theo cấu hình | Không chặn user/service có quyền đọc |
| Application-level field encryption | Có thể hạn chế plaintext ở tầng storage | Service decrypt/key grants vẫn cần kiểm soát |
| Replica-specific KMS key | Tách blast radius và key lifecycle | Không tự thay purpose/tenant authorization |
| Envelope encryption | DEK/KEK và key wrapping theo scope | Không chứng minh data minimization |
| TLS in transit | Bảo vệ đường replication theo cấu hình | Đích nhận sai vẫn là đích sai |
| Tokenization/masking | Giảm raw output khi được áp đúng chỗ | Mapping/last4 vẫn có thể nhạy cảm |
| Key rotation/re-wrapping | Cải thiện key lifecycle theo phương pháp | Không tự xóa old plaintext/backup |

### 16.1. Classification của ciphertext

Một encrypted replica vẫn cần metadata phân loại tương ứng với nội dung có thể được giải mã, nhất là khi principal có **KMS Decrypt** hoặc service trả plaintext. Không hạ nhãn chỉ vì nội dung trên disk trông như bytes ngẫu nhiên.

### 16.2. Crypto-erasure phải xét key graph

Nếu định hủy khóa để loại dữ liệu, cần xem **một khóa phục vụ bao nhiêu replica/asset**, có key copies/backup, plaintext cache hay recipient downloads không. Hủy DEK dùng chung nhiều chứng từ có thể phá dữ liệu phải giữ; decision cần authority, preservation holds và khả năng khôi phục được review.

### 16.3. KMS grant khác classification tag

Một nhãn Restricted không tự đổi IAM/KMS policy. Review phải kiểm tra **principal, key scope, service role, cross-account grants, audit, rotation và revoke** tại destination.

## 17. Classification và access control tại destination

Gắn nhãn bản sao mà không kiểm soát đường đọc là chưa đủ.

### 17.1. Những đường cần xem

- API dùng replica sau read scaling hoặc failover.
- Tài khoản SQL/DBA/BI truy cập trực tiếp replica.
- Job ETL, analytics, notebook hoặc data warehouse connector.
- Export qua service account hoặc snapshot restore.
- Object/download URL và public access.
- Cache/search index và autocomplete.
- Support/vendor/admin break-glass.
- KMS decrypt và key admin.
- Backup restore và DR operation.

### 17.2. Rule theo actor–action–purpose–data

Một actor có role Support và clearance Confidential **không mặc nhiên** xem tất cả orders. Quyền phải xét **tenant, record/case assignment, field, purpose và lifecycle**. Một snapshot có dữ liệu Restricted chỉ được restore bởi recovery identity đúng quyền, không có nghĩa tất cả nhân viên IT được export file.

### 17.3. Khi label chưa sẵn sàng

Với replica nhạy cảm, nếu catalog/label service unavailable, không tự chọn Public hoặc cấp raw query. Dùng **policy dự phòng phù hợp rủi ro** như hạn serving, chỉ cho status tối thiểu hoặc chuyển review, cùng quy trình khôi phục hoạt động cho tác vụ thiết yếu đã được phê duyệt.

## 18. Phân loại dữ liệu test và bản sao non-production

Một lỗi thường gặp là clone snapshot production sang staging rồi gắn “Internal” vì môi trường chỉ để test. Thực tế snapshot vẫn chứa thông tin người dùng và các key/access paths có thể rủi ro hơn.

### 18.1. Những câu hỏi bắt buộc

- Test có thể dùng **synthetic fixtures** không?
- Nếu cần dữ liệu thật, mục đích, owner, phê duyệt và timebox là gì?
- Dữ liệu đã được **minimize/mask/redact hoặc biến đổi có kiểm chứng** trước khi sao chép chưa?
- Có khả năng reidentification qua email, phone, postcode, note hoặc join không?
- Developer, CI/CD, contractor có quyền raw không?
- Có copy trong screenshots, logs, crash dumps, build artifacts hoặc AI prompts?
- Environment có KMS key tách biệt và outbound network policy phù hợp không?
- Khi test kết thúc, replicas/snapshots/temporary indexes được xử lý theo retention nào?

### 18.2. Synthetic verified khác renamed production

Một file tên **synthetic-users.csv** có thể chứa rows đã lấy từ production. Việc đổi filename/label không làm dữ liệu giả. Cần **provenance của generator, validation phù hợp, chống sao chép raw identifiers và cleanup test artifacts**.

### 18.3. Tránh chuyển quyền prod sang nonprod

Khi clone database snapshot, không restore production users, keys hoặc tokens rồi cho developer truy cập thẳng. Sau restore, cần **recreate/restrict IAM, scrub/rotate credentials, kiểm tra field classification và chặn outbound sharing**, theo chính sách đã phê duyệt.

## 19. CDC, event mirror và nhãn trên payload

**Change Data Capture (CDC)** có thể chuyển thay đổi của dữ liệu nguồn tới broker, warehouse, search hoặc replica. Event mang **before/after values**, transaction metadata và record keys; vì vậy có thể chứa nội dung nhạy cảm hơn consumer cần.

| Cách truyền classification | Ưu điểm | Cần kiểm soát |
| --- | --- | --- |
| Gắn category/label vào envelope | Consumer biết baseline protection | Không tin tag từ nguồn không xác thực |
| Consumer tra catalog theo asset/field | Tiếp cận nhãn hiệu lực mới | Cache, version, timeout |
| Tạo recipient-specific projection | Giảm dữ liệu ngay tại producer | Contract và schema evolution |
| Giữ label registry riêng | Có nguồn metadata tập trung | Phải đối soát với dữ liệu thật |

Với Notification Service chỉ cần **orderRef + status**, giải pháp tốt có thể là **không phát raw contact qua broker**, thay vì gửi full entity và mong consumer masking.

### 19.1. Nhãn và dữ liệu có thể đến sai thứ tự

~~~text
T1: contact có label Confidential, revision=12
T2: classification nâng lên Restricted, revision=13
T3: event data mới đến consumer
T4: label-change event đến chậm
T5: replica vẫn cho user với policy Confidential đọc raw
~~~

Cần **label revision, source watermark, reconciliation và serving gate**. Không so bừa timestamp hoặc revision của hai nguồn độc lập. Với field rủi ro cao, PEP có thể tra classification hiện hành ở nguồn tin cậy trước khi phát raw.

### 19.2. Dead-letter queue và replay

DLQ/retry topics là **bản sao chứa dữ liệu** và có vòng đời riêng. Event cũ không được ghi lại dữ liệu đã bị dispose khi consumer replay; cần **current deletion/restriction ledger** trước index/upsert. Không gắn Public cho toàn topic chỉ vì payload có định dạng JSON.

## 20. Reclassification: Khi nhãn nguồn thay đổi

Một lần đổi classification không kết thúc ở catalog; mọi replica liên quan phải được đối soát.

~~~mermaid
flowchart TD
    A[Source classification change] --> B[Trusted owner approval and revision]
    B --> C[Find replica descendants in lineage]
    C --> D[Assess contents, transformations, purposes]
    D --> E{Destination controls adequate?}
    E -->|No| F[Restrict serving or sharing]
    E -->|Yes| G[Update tags and policy]
    F --> G
    G --> H[Recheck IAM, KMS, region, retention]
    H --> I[Verify effective destination policy]
    I --> J[Evidence per replica and pending list]
~~~

### 20.1. Khi tăng độ nhạy

- Hạn raw export ở các đích chưa đáp ứng.
- Truyền label revision, update catalog và tag mapping.
- Kiểm tra **SQL roles, object ACL, KMS, caches, user/session grants**.
- Xem xét **external recipients/cross-region** không còn phù hợp.
- Đối soát snapshots và legacy versions có raw.
- Ghi trạng thái VERIFIED cho mỗi target, không gộp từ source.

### 20.2. Khi hạ độ nhạy

Đích có thể chứa **history, joined datasets hoặc OCR text** khác source hiện tại. Không tự hạ nhãn tất cả descendants; cần review **actual content, source transformation, khả năng liên kết/reidentification và approval**.

### 20.3. Xử lý xung đột

| Conflict | Ví dụ | Cách xử lý |
| --- | --- | --- |
| Catalog vs scanner | Public nhưng detect ID | Restrict/review |
| Source vs target | Restricted nhưng replica Internal | Không mở raw khi chưa reconcile |
| Field vs asset | Field Restricted, backup asset Internal | Nâng baseline và metadata |
| Multi-source join | Bảng tổng hợp tái nhận diện | Đánh giá kết quả kết hợp |
| Legacy taxonomy | Cũ 2 mức, mới 4 mức | Mapping có version/owner |
| Unverified anonymization | Producer claim synthetic nhưng còn source IDs | Review provenance |
| Missing lineage | Replica không rõ nguồn | Needs owner + restrict |
| Owner disagreement | Security và product khác kết luận | Ghi CONFLICTED, escalation |

Trạng thái **CONFLICTED** có thể là kết quả review trung thực; không sửa nhãn cho giống nhau để báo completed.

## 21. Retention và preservation hold trên replicas

Replication không tự kéo dài **business purpose**. Một backup có thể có retention policy riêng, nhưng không có nghĩa mọi field trong backup được phục vụ raw không giới hạn.

| Replica | Retention concern | Không suy |
| --- | --- | --- |
| Read replica | Theo purpose read scaling và source lifecycle | Còn tồn tại là còn quyền raw |
| DR standby | Phục vụ recovery hợp lệ | Được giữ và dùng cho mọi mục đích |
| Backup chain | Snapshots/incrementals có dependency | Không cần classification vì không searchable |
| CDC/DLQ | Replay window và payload retention | Không phải bản sao dữ liệu |
| Analytics projection | Reporting purpose và file exports | Masked/aggregate tự là anonymous |
| Staging clone | Timebox dự án/test | Nonprod không có retention |
| Partner copy | Recipient purpose và contract | ACK là verified deletion |

### 21.1. Hold đúng asset, version và scope

Một hold áp cho **PDF chứng từ V3** không tự áp cho toàn bộ tenant, mọi debug log và temporary indices. Nhưng cũng không được xóa đúng chứng từ đang hold. Cần ghi **authority, asset/version scope, review due, release condition và access restriction**.

### 21.2. Retain khác allow use

Một chứng từ cần giữ ở backup không đồng nghĩa Support/Courier có quyền đọc raw sau khi case kết thúc. **Preservation** và **permission to process/share** là các quyết định khác nhau.

### 21.3. Không bịa retention chung

Thời hạn giữ phụ thuộc **chính sách, mục đích, loại data và nghĩa vụ áp dụng**; không tự khẳng định một mốc ngày cho tất cả khu vực/ngành.

## 22. Deletion, correction và replica propagation

Xóa nguồn không tự xóa các bản sao. Cần phân biệt **xóa nguồn, ngừng quyền phục vụ, cleanup các bản dẫn xuất, backup lifecycle và recipient copy**.

~~~text
REQUESTED
 -> SOURCE_IDENTITY_AND_SCOPE_VALIDATED
 -> RETENTION_AND_HOLDS_EVALUATED
 -> DECISION_APPROVED
 -> READ_RESTRICTION_ENFORCED
 -> REPLICA_TARGETS_DISCOVERED
 -> DELETE_OR_CORRECT_DISPATCHED
 -> TARGETS_VERIFIED
 -> RESTORE_GATE_RECONCILED
 -> CLOSED_WITH_EVIDENCE
~~~

Một target có thể PENDING vì snapshot bất biến còn retention phù hợp; khi đó cần **quyền hẹp, expiration plan và restore gate**, không ghi deleted sai.

### 22.1. Tombstone và ordering

~~~text
sourceVersion=21: phone updated
sourceVersion=22: delete approved

Consumer receives:
  version 22 -> version 21

Required:
  keep authoritative deletion decision
  reject stale upsert
  verify copies and serving paths
~~~

Tombstone phải được giữ/đối soát đủ để chặn replay/reindex từ snapshot cũ. Không dựa vào timestamp client. Nếu source data version và decision version thuộc hai nguồn độc lập, dùng **ledger và precedence logic**, không so các số không cùng hệ quy chiếu.

### 22.2. Sửa dữ liệu sai

Nếu address của A bị gắn nhầm sang record B, dù classification đúng, bản sao vẫn cần **rectification/retraction** trong warehouse, search, event và API. Data accuracy thuộc cùng vòng đời.

### 22.3. Soft delete và access revoke khác physical disposition

Đổi trạng thái deleted hoặc revoke role chỉ ngăn một số đường đọc. Raw rows, snapshots, local exports, vector chunks và remote recipients có thể còn; review phải ghi **đã xử lý target nào**.

## 23. Backup restore và dữ liệu “hồi sinh”

Snapshot có thể chứa **label cũ, grant cũ, contact đã được sửa, dữ liệu đã phải xóa hoặc key policy cũ**. Restore không nên tự trở thành nguồn quyền hiện hành.

### 23.1. Runbook phục hồi

~~~text
1. Restore into isolated environment
2. Verify snapshot identity, region, category, KMS/key access
3. Load current approved classification and lineage policy
4. Load deletion, correction and revocation ledgers
5. Reapply policy decisions newer than snapshot
6. Evaluate retention/holds and allowed purposes
7. Rebuild or scrub search, CDC, cache, OCR and materialized views
8. Validate IAM, tenant/field policies, audit and export controls
9. Run negative tests for stale grants and wrong-tenant reads
10. Open serving only after policy and evidence gates pass
~~~

### 23.2. RPO/RTO không thay classification review

**RPO** là mục tiêu mức mất dữ liệu tối đa chấp nhận được và **RTO** là mục tiêu thời gian khôi phục; chúng không đo nhãn, quyền, retention hoặc data minimization sau restore. DR rehearsal cần **security/privacy acceptance criteria**.

### 23.3. Môi trường restore là replica mới

Recovery sandbox và forensic exports cũng là copy cần **purpose, owner, label, encryption, retention, key scope và cleanup**. Đừng để test restore tạo thêm raw data ở một tài khoản cloud chưa được duyệt.

## 24. Failover/promotion và quyền trên standby

Khi standby được promote, luồng thay đổi từ **recovery copy** sang **production serving**. Rủi ro là dữ liệu vẫn nhạy cảm nhưng IAM, query scope và monitoring không giống primary.

### 24.1. Trước promotion

- Standby giữ labels/categories nào, classification watermark bao nhiêu?
- Nâng nhãn, revoke và deletion gần đây đã được áp chưa?
- SQL users/roles có mở raw SELECT/EXPORT hơn primary không?
- API còn kiểm tra tenant, purpose, case, record, field?
- KMS grants, DR roles và replication credentials có tách?
- Logs/telemetry trên DR có ghi raw response không?
- Region, processor và backup policy có trong scope duyệt?
- DLP/read fences, audit và rate controls có sẵn?
- Những negative tests nào cần pass trước khi chuyển traffic?

### 24.2. Sau promotion và khi failback

Phải kiểm tra **effective permissions, API output, classification version, correction/deletion state, logs, new replica topology**. Failback cũng là một migration cần đối soát, không chỉ đổi DNS.

### 24.3. Không tự mở purpose mới

DR giải thích tại sao dữ liệu được sao, nhưng không cấp một mục đích analytics/debug mới cho user. Một DR administrator không mặc nhiên có quyền tải toàn bộ hồ sơ khách hàng.

## 25. Dữ liệu dẫn xuất: Log, OCR, BI, AI và caches

| Dẫn xuất | Dữ liệu có thể còn | Rà soát |
| --- | --- | --- |
| App logs / SQL logs | Raw parameters, tokens, identifiers | Log minimization, ACL, retention |
| APM traces | Headers, body, exception | Không thu PII vào tags |
| OCR | Text từ PDF/ảnh | Gắn label theo source và actual content |
| Search/suggest | Tokens, stored fields, highlights | Query authorization, cleanup |
| Vector/AI | Chunks, embeddings, prompt context | Recipient/provider, linkability, deletion |
| Materialized view | Aggregation/join | Group size, differencing inference |
| BI export | CSV/XLSX/PDF | Field/row/recipient-specific scope |
| Crash dump | Memory có plaintext/key material | Debug privilege, TTL |
| Browser/mobile cache | Raw JSON response/offline copy | Principal isolation, revoke |
| Partner logs | Payload và event metadata | Contract, onward sharing |

### 25.1. OCR và search tăng khả năng khám phá

Một PDF nằm trong vault có thể được OCR và đưa vào global search. Dù nội dung không đổi, **khả năng tìm thấy và số actor có thể truy cập tăng**. Classification phải xét access surface và purpose mới.

### 25.2. AI provider là recipient

Gửi raw snapshot vào LLM để đo nhãn có thể tạo thêm bản copy ở provider. Ưu tiên **schema, metadata, synthetic samples hoặc pipeline được phép**; raw input cần approval, scope và retention/provider review riêng. Không dùng lời nhắc model để thay quyền hệ thống.

## 26. Policy-as-code cho replica classification

Pseudo YAML là đặc tả học tập, **không phải cấu hình vendor chạy trực tiếp**:

~~~yaml
policy_id: replica_classification_governance
version: 5
taxonomy_ref: approved_sensitivity_taxonomy_v3

defaults:
  missing_source_owner: restrict_and_escalate
  unknown_tenant_scope: deny_replication
  unknown_field_category: require_review
  source_label_missing: do_not_assume_public
  destination_location_unapproved: deny
  recipient_purpose_unapproved: deny
  unverified_declassification: preserve_source_protection
  stale_label_at_sensitive_serving: restrict
  raw_payload_in_inventory_or_audit: forbidden

replica_contract:
  required:
    - sourceAssetRef
    - replicaRef
    - replicaType
    - tenantScopeRef
    - dataCategoryRefs
    - sensitivityRef
    - classificationVersion
    - transformationRef
    - purposeRefs
    - destinationRegionRef
    - approvedRecipientRefs
    - retentionPolicyRef
    - ownerRef
    - sourceVersionWatermark

rules:
  - id: FULL_COPY_INHERITS_CLASSIFICATION
    when: { transformation: full_fidelity }
    decision: preserve_source_sensitivity_and_categories

  - id: TRANSFORMED_COPY_REQUIRES_REVIEW
    when:
      transformation_any: [mask, tokenize, aggregate, anonymize, join]
    require:
      - approved_transformation_version
      - output_content_assessment
      - reidentification_risk_review
      - purpose_and_recipient_review
    otherwise: preserve_or_restrict_source_classification

  - id: CROSS_REGION_REPLICA
    when: { destination_different_region: true }
    require:
      - approved_location_policy
      - approved_processor_or_account
      - key_and_access_review
      - retention_and_delete_plan
    otherwise: deny

  - id: RECLASSIFICATION_PROPAGATION
    when: { source_classification_changes: true }
    actions:
      - identify_replica_targets
      - restrict_unverified_sensitive_egress
      - apply_destination_labels_and_access
      - verify_target_policy

  - id: RESTORE_POLICY_GATE
    when: { event: restore_or_failover }
    require:
      - current_catalog_and_deletion_ledger
      - revocation_and_correction_reconciled
      - tenant_purpose_access_policy_current
      - verification_before_serving

governance:
  destructive_actions_require_scoped_approval: true
  distinguish_acknowledged_applied_verified: true
  audit_metadata_only: true
  verify_effective_permissions_not_tags_alone: true
~~~

### 26.1. Mapping với enforcement

Policy phải nối tới **IaC, replication adapter, catalog/PDP, DB/IAM/object PEP, KMS, export service và restore**. Metadata tag không phải quyền. Phải kiểm tra target nào đang thực thi rule.

### 26.2. Khi đích có taxonomy kém chi tiết

Không tự map Restricted xuống Internal vì hệ thống đích ít mức nhãn. Có thể cần **baseline cao hơn hoặc deny serving** và lưu classification metadata ngoài hệ thống, cùng owner review.

## 27. Java/Spring Boot: Mô hình quyết định replica

Mẫu sau là **kiến trúc minh họa**, với những interface domain cần được hiện thực và kiểm thử; không phải ứng dụng compile độc lập.

~~~java
import java.util.List;

public enum ReplicaKind {
    SYNC_READ, ASYNC_READ, DR_STANDBY,
    BACKUP_SNAPSHOT, OBJECT_COPY,
    CDC_MIRROR, DERIVED_PROJECTION, TEST_COPY
}

public enum ReplicaClassificationState {
    NEEDS_REVIEW, APPROVED, PROPAGATED,
    POLICY_ENFORCED, VERIFIED, CONFLICTED
}

public record ReplicaIntent(
    String sourceAssetRef,
    ReplicaKind kind,
    String destinationRef,
    String purposeRef,
    String transformationRef
) {}

public record ApprovedReplicaScope(
    String replicaRef,
    String sourceAssetRef,
    String tenantScopeRef,
    List<String> categoryRefs,
    String sensitivity,
    String approvedRegionRef,
    String policyVersion
) {}

public interface ReplicaClassificationPolicy {
    ApprovedReplicaScope requireApproval(
        AuthenticatedActor actor, ReplicaIntent intent);
}

public interface ReplicaProvisioningGateway {
    void createWithApprovedControls(ApprovedReplicaScope scope);
}

public final class ReplicaCreationService {
    private final ReplicaClassificationPolicy policy;
    private final ReplicaProvisioningGateway provisioner;

    public ReplicaCreationService(
            ReplicaClassificationPolicy policy,
            ReplicaProvisioningGateway provisioner) {
        this.policy = policy;
        this.provisioner = provisioner;
    }

    public String requestReplica(
            AuthenticatedActor actor, ReplicaIntent intent) {

        // Resolve tenant/owner/labels/retention từ nguồn tin cậy.
        ApprovedReplicaScope approved =
                policy.requireApproval(actor, intent);

        // Tạo replica theo controls đã được duyệt.
        provisioner.createWithApprovedControls(approved);

        // Create API success chưa đồng nghĩa VERIFIED.
        return approved.replicaRef();
    }
}
~~~

### 27.1. Yêu cầu production

Phải có **authorization, catalog/lineage approval, idempotency và outbox, retry/version checks, field transformations, IAM/KMS policies, audit, per-target verification, label/correction/deletion propagation và restore gates**. Không nhận physical destination hoặc classification do client tự khai rồi provision quyền production.

### 27.2. Không copy raw data vào orchestration request

**ReplicaIntent** chỉ chứa refs; worker data plane xử lý payload trong boundary có quyền. Không log raw documents hoặc encryption keys trong exceptions/metrics.

## 28. SQL inventory và phát hiện classification drift

Một relational registry có thể lưu:

~~~text
data_assets(
  asset_ref, source_system_ref, owner_ref,
  taxonomy_version, label_revision,
  sensitivity_ref, category_refs, purpose_refs
)

replica_assets(
  replica_ref, source_asset_ref, replica_kind,
  tenant_scope_ref, destination_ref, region_ref,
  label_revision, effective_label_ref,
  lifecycle_state, policy_version
)

replica_lineage_edges(
  edge_ref, source_ref, destination_ref,
  transformation_ref, source_version_watermark
)

replica_policy_verification(
  evidence_ref, replica_ref, target_ref,
  checked_policy_version, observed_state,
  method_ref, checked_at
)

replica_review_actions(
  action_ref, replica_ref, action_type,
  owner_ref, decision_ref, state, evidence_ref
)
~~~

Các bảng chỉ giữ **refs và metadata**, không chứa raw phone, địa chỉ, tài liệu hoặc KMS keys.

### 28.1. Query tìm replica cần review

~~~sql
-- Ví dụ minh họa với revision là số tăng đơn điệu
-- trong cùng hệ thống classification.
SELECT
    r.replica_ref,
    r.source_asset_ref,
    r.destination_ref,
    r.label_revision
FROM replica_assets r
JOIN data_assets s
  ON s.asset_ref = r.source_asset_ref
WHERE r.label_revision < s.label_revision
   OR r.effective_label_ref IS NULL
   OR r.lifecycle_state = 'NEEDS_REVIEW';
~~~

Nếu revision là chuỗi semver/hash hoặc từ nhiều catalog độc lập, **không được so bằng toán tử nhỏ hơn** như ví dụ. Dùng mapping/revision được thiết kế cụ thể. Hơn nữa, revision bằng nhau **không đủ** chứng minh ACL/KMS/retention trên đích đúng.

### 28.2. Xác minh theo target bằng trạng thái được duyệt

~~~sql
-- Pseudo SQL, không cho client tự gửi cờ pass.
UPDATE replica_review_actions
SET state = 'VERIFIED',
    evidence_ref = :trusted_evidence_ref
WHERE action_ref = :trusted_action_ref
  AND replica_ref = :trusted_replica_ref
  AND state = 'APPLIED'
  AND :server_verified_control_checks = TRUE;
~~~

Trong production cần **actor/tenant authorization, optimistic locking, transaction/audit và kiểm tra precondition**. Server-side verifier tạo bằng chứng riêng, không dùng request user nói “đã kiểm tra”.

## 29. Automation: Đồng bộ nhãn và kiểm tra drift

Một orchestrator có thể xử lý event **source classification changed**, **replica created**, **failover**, **retention changed** hoặc **restore**:

~~~text
function reconcileReplicaClassification(event):
    verifyTrustedSourceAndSchema(event)
    source = catalog.resolveApprovedSource(event.sourceAssetRef)
    targets = lineage.listDescendants(source.assetRef)

    for target in targets:
        current = registry.loadTargetState(target)

        if target.owner missing or tenantScope invalid:
            restrictSensitiveServing(target)
            createOwnerReview(target)
            continue

        effective = evaluateContentsAndTransformation(
            source, target, approvedCategoryEvidence
        )

        if effective.unknown or effective.conflicted:
            restrictSensitiveServing(target)
            scheduleClassificationReview(target)
            continue

        decision = policy.evaluate(
            source, target, effective,
            approvedPurposeAndRecipient(target),
            currentRetentionAndHoldState(target)
        )

        if not decision.authorized:
            restrictOrContainTarget(target)
            createScopedRemediation(target)
            continue

        if target.classificationRevision behind decision.revision:
            applyLabelsAndControlsIdempotently(target, decision)

        verification = verifyDestinationEffectivePolicy(target)
        recordEvidencePerTarget(
            target.ref, verification.method, verification.outcome
        )

        if verification.outcome not VERIFIED:
            markPendingWithOwnerAndRetry(target)

    recordUnknownCopyLocations(source.assetRef)
~~~

### 29.1. Không tạo bản sao thừa khi retry

Connector timeout sau khi tạo replica nhưng trước ACK có thể khiến client retry và tạo thêm 10 snapshots. Dùng **idempotency key, targetRef/version và reconciliation với provider**, không coi UNKNOWN là chưa thực hiện.

### 29.2. Chặn lộ trước khi sửa tag xong

Với replica chứa dữ liệu rủi ro cao mà ACL sai, **restrict export/serving** có thể phải thực hiện trước khi nhãn được cập nhật. Cần biện pháp để nhiệm vụ thiết yếu còn được xử lý theo quyền, tránh chặn mù toàn hệ thống.

### 29.3. Rollback không được hồi sinh quyền rộng

Rollback một policy update không tự cho phép restore các IAM grants, deletion state hoặc data labels cũ. Rollback phải kiểm tra **current purpose, revoked actors và classification revision**.

## 30. Workflow review và evidence theo replica

Một quy trình thực tế:

1. **Scope:** Source, replicaRef, asset/field/category, tenant, purpose, location và snapshot/version.
2. **Discover:** Replicas, versions, derivatives, consumers, external copies và unknowns.
3. **Classify:** Nội dung thực, label nguồn, transformations, joins và reidentification risk.
4. **Compare:** Source classification với target metadata **và effective controls**.
5. **Decide:** INHERIT, RECLASSIFY, RESTRICT, TRANSFORM, MIGRATE, DISPOSE, ESCALATE.
6. **Approve:** Người có thẩm quyền cho thay đổi nhạy cảm, destructive hoặc cross-region.
7. **Apply:** Labels, ACL/IAM, KMS grants, field policy, network, retention, DLP.
8. **Verify:** Quyền đọc/export thực tế, label propagation và cleanup/restore.
9. **Close:** Bằng chứng từng target; ghi PENDING/UNKNOWN và next trigger.
10. **Reopen:** Khi schema, purpose, processor, key, region, failover hoặc classification đổi.

### 30.1. Evidence record

~~~json
{
  "reviewRef": "REPLICA-REVIEW-DEMO-041",
  "sourceAssetRef": "ORDERS-PRIMARY-DEMO",
  "sourceLabelVersion": "CLASSIFICATION-V6",
  "targets": [
    {
      "replicaRef": "READ-REPLICA-DEMO",
      "classificationState": "VERIFIED",
      "verificationMethod": "effective_read_permission_probe",
      "evidenceRef": "EVIDENCE-DEMO-101"
    },
    {
      "replicaRef": "BACKUP-SNAPSHOT-DEMO",
      "classificationState": "POLICY_ENFORCED",
      "restoreGateState": "PENDING",
      "evidenceRef": "EVIDENCE-DEMO-102"
    },
    {
      "replicaRef": "EXTERNAL-PROCESSOR-DEMO",
      "classificationState": "PENDING_EXTERNAL_CONFIRMATION",
      "evidenceRef": null
    }
  ],
  "overallState": "PARTIAL"
}
~~~

Không đưa raw values, tài liệu, token hoặc key vào evidence. AssetRefs và target metadata vẫn có thể nhạy cảm, cần quyền/retention riêng.

### 30.2. Đừng đánh đồng trạng thái

| Trạng thái | Ý nghĩa |
| --- | --- |
| REQUESTED | Yêu cầu truyền nhãn hoặc đổi policy |
| ACKNOWLEDGED | Connector nhận yêu cầu |
| APPLIED | Destination ghi metadata/config mới |
| POLICY_ENFORCED | PEP và quyền được ghi nhận hiệu lực |
| VERIFIED | Verifier kiểm tra đúng target/scope/version |
| PARTIAL | Một số target pass, target khác chưa |
| UNKNOWN | Chưa có bằng chứng |
| CONFLICTED | Nhãn/owner/policy chưa thống nhất |

**Tag đúng không tự chứng minh effective access đúng**, và ACK provider không chứng minh mọi bản sao của họ đã được xử lý.

## 31. Monitoring và chỉ số chương trình replica classification

| Metric | Câu hỏi | Giới hạn |
| --- | --- | --- |
| Inventory coverage | Bao nhiêu replicas có owner/lineage? | Inventory chưa biết hết copies |
| Unclassified replicas | Có bao nhiêu bản thiếu label có thẩm quyền? | Zero không chắc an toàn |
| Label propagation lag | Nâng nhãn mất bao lâu đến target? | Khác access revoke lag |
| Policy enforcement lag | Bao lâu ACL/KMS/PEP cập nhật? | Tag applied không đủ |
| Conflicts awaiting review | Có bao nhiêu label mismatch? | Cần phân biệt false positives |
| Cross-region high sensitivity copies | Replica nhạy cảm ở đâu? | Vị trí không tự xác định tính hợp lệ |
| Cross-account raw grants | Ai có quyền decrypt/export? | Encryption không chặn người có quyền |
| Replicas without retention owner | Snapshot nào vô chủ? | Không xóa mù khi có hold |
| Correction/deletion drift | Có source changes chưa tới target? | Source updated chưa là đủ |
| Nonprod raw production copies | Bao nhiêu test clones chưa xử lý? | Filename test không xác minh synthetic |
| Restore classification gate failures | DR restore có label/grants sai? | RPO/RTO không đo permission |
| Unverified external copies | Bên nhận nào chưa có evidence? | ACK khác VERIFIED |
| Raw values in log/cache | Có bản dẫn xuất không chủ đích? | Detector có thể bỏ sót |
| Time to restrict after reclassify | Có hạn serving đủ kịp không? | Một SLA không phù hợp mọi category |
| Field minimization by purpose | BI/notification đã bỏ raw không cần? | Nhãn cao không thay việc giảm dữ liệu |

### 31.1. “100% tagged” chưa đủ

Một hệ thống có tất cả replicas tagged Restricted nhưng mọi developer vẫn được SQL SELECT raw có thể kém an toàn. Đo cùng lúc **lineage, classification accuracy, effective permissions, copy reduction, drift và verified remediation**.

### 31.2. Metrics cũng phải tối thiểu hóa

Không dùng raw email/phone/customerRef làm high-cardinality metric labels. Có thể dùng **asset class, category, policy version, destination group, state và count bands** phù hợp, với quyền riêng cho observability.

## 32. Bộ kiểm thử end-to-end

| Tình huống | Kết quả kỳ vọng |
| --- | --- |
| Full read replica dữ liệu Confidential | Giữ nhãn và baseline protection |
| Encrypted copy | Không tự hạ label thành Public |
| ZIP/compressed snapshot | Classification theo nội dung |
| CDC before/after raw contact | Event/DLQ được bảo vệ phù hợp |
| Aggregate theo vùng | Review group size và inference risk |
| Hash email có thể dò | Không coi anonymous |
| Tokenized ID có mapping | Mapping/linkability được kiểm soát |
| OCR text từ PDF | Label/source lineage được ghi |
| Vector chunks chứa subjectRef | Derived privacy review |
| Mixed backup chứa Restricted | Baseline storage đủ mạnh |
| Source nâng Internal → Restricted | Hạn raw trước khi policy target pass |
| Source hạ Restricted → Internal | Không hạ derivatives thiếu review |
| Catalog và scanner xung đột | RESTRICT/REVIEW, không mặc định Public |
| Data event đến trước label event | Không mở raw bằng stale policy |
| Sync replica có SQL role rộng | Effective access test phát hiện |
| Async replica chậm revoke | Serving gate/deny theo scope |
| Cross-region chưa duyệt | Chặn provisioning/share |
| Object tag đúng nhưng ACL public | Verification fail |
| Object version mới còn tag cũ | Version reconciliation |
| DR standby được promote | Label, key, IAM và API gates pass |
| Failback từ primary cũ | Reapply revokes/deletes/corrections |
| Restore snapshot cũ | Ledger reconciliation trước serving |
| Record có hold | Không xóa đúng scope hold |
| Record khác không hold | Không giữ tất cả do một hold |
| Production DB clone sang staging | Không tự coi test data |
| Staging dùng production KMS key | Separation test fail |
| Source delete, CDC update cũ đến | Không hồi sinh data |
| Source sửa identity mismatch | Derived copies được sửa/retract |
| Partner chỉ ACK đổi tag | PENDING verification |
| Cache chia raw giữa users | Test isolation/deny |
| Tag Confidential nhưng direct SQL rộng | Policy verification fail |
| Client tự gửi label=Public | Không tin |
| Catalog timeout | Fail-safe theo risk |
| Retry tạo replica sau lost ACK | Không duplicate |
| Copy thiếu owner | Escalation, không tự approve |
| Retention expired nhưng hold active | Preserve đúng scope |
| Key chung cho nhiều backups | Không crypto-erase mù |
| DR sandbox cleanup | Evidence và lifecycle |
| SIEM log có raw sample | Test phát hiện bản sao ngoài scope |

### 32.1. Given–When–Then

~~~text
Given:
  - Orders primary có contact Confidential
  - read replica nhận full copy vào approved region
When:
  - replica được tạo hoặc promote
Then:
  - nhãn và policy baseline tương ứng nguồn
  - direct SQL/raw export grants được kiểm tra
  - không downgrade vì read-only

Given:
  - source nâng chứng từ lên Restricted
  - warehouse vẫn dùng policy Internal
When:
  - label propagation và reconciliation chạy
Then:
  - hạn raw serving trong lúc chờ
  - có owner/action và label revision
  - chỉ mark VERIFIED sau effective PEP test

Given:
  - source đã xóa theo approved decision
  - backup snapshot cũ được restore
When:
  - recovery chuẩn bị mở traffic
Then:
  - reapply current deletion/correction/revocation state
  - reconcile labels, KMS và IAM
  - không phục vụ raw data đã dispose

Given:
  - analytics output chỉ region và counts
  - một vùng có đúng một subject
When:
  - đề xuất hạ classification
Then:
  - review inference/differencing risk
  - không tự coi aggregate là anonymous
  - quyết định có evidence và version
~~~

## 33. Case study: Phân loại bản sao của nền tảng giao vận

Hệ thống lưu:

~~~text
orders_primary(
  order_ref, tenant_ref, customer_ref,
  recipient_phone, delivery_address,
  delivery_note, status, completed_at
)

shipment_evidence(
  document_ref, order_ref, object_ref,
  ocr_text_ref, classification, version
)

replica_registry(
  replica_ref, source_asset_ref, replica_kind,
  destination_ref, region_ref, label_version,
  purpose_ref, retention_ref, owner_ref
)

classification_decisions(
  decision_ref, scope_ref, label_ref,
  source_version, approved_by_ref
)
~~~

### 33.1. Topology và findings

1. **Primary** chứa contact, address, free text notes và chứng từ.
2. **Read replica A** đồng bộ bất đồng bộ cho Support, có SQL role rộng.
3. **DR standby B** ở vùng khác đã có KMS key nhưng catalog thiếu owner.
4. **Warehouse C** nhận full OrderEntity qua CDC, dù báo cáo chỉ cần region/status.
5. **Object replica D** sao chứng từ; một số object tags có version cũ.
6. **OCR/search E** tạo searchable text và autocomplete.
7. **Vector store F** chứa embeddings/chunks cho RAG.
8. **Backup G** có snapshot/incremental chain với retention riêng.
9. **Staging H** clone production snapshot để debug, mở cho developer.
10. Một số chuyến đã kết thúc nhưng courier vẫn có token cũ.
11. Data owner nâng loại chứng từ từ Confidential lên Restricted.
12. Một data disposition yêu cầu xóa raw contact ở search/warehouse; chứng từ thuộc hold phải giữ đúng scope.

### 33.2. Ma trận review

| Replica | Nội dung/chức năng | Kết luận/việc cần làm |
| --- | --- | --- |
| A | Full read copy | Kế thừa label; rà SQL grants, stale policy |
| B | DR full copy | Kế thừa label; owner/region/KMS, restore test |
| C | CDC warehouse raw | Classification như nội dung; giảm producer/ETL projection |
| D | Image objects/versions | Label theo documents, kiểm tra tags, ACL, EXIF |
| E | OCR/suggest | Nhạy cảm và dễ khám phá; giới hạn query + deletion |
| F | Embeddings/chunks | Review data linkage, purpose và lifecycle |
| G | Backup | Baseline theo dữ liệu; retention/hold + restore gates |
| H | Nonprod raw clone | Không gọi synthetic; thay fixture hoặc exception |

### 33.3. Kế hoạch triển khai

1. Inventory primary và A–H, ghi **replica kind, source lineage, owner, tenant, region, transformation**.
2. Chụp classification policy/revision và field categories, không xuất raw data vào registry.
3. Kiểm tra purpose/recipient của Support, DR, BI, OCR, RAG và test.
4. Với A/B/G, giữ baseline source và kiểm tra **SQL/IAM/KMS/DR permissions**.
5. Với C, giảm CDC payload/report xuống status + region; xử lý dữ liệu historical.
6. Với D/E/F, gắn nhãn theo source và actual content, hạn API/search access.
7. Với H, ngừng clone raw; sinh synthetic data, cleanup bản thừa theo policy.
8. Lan truyền label Restricted mới, hạn egress nơi policy target chưa theo kịp.
9. Test retention/hold trên chứng từ riêng, không xóa đồng loạt.
10. Kiểm tra source correction/deletion events không bị replay hồi sinh.
11. Diễn tập restore B/G với current label và revocation/deletion ledger.
12. Ghi VERIFIED/PENDING cho từng target, có owner và evidence method.
13. Chạy negative tests qua direct SQL, API, BI, search, OCR, vector, export, staging.
14. Đóng review khi các target theo scope được xác minh; phần chưa xong giữ trạng thái PARTIAL.

### 33.4. Evidence mẫu

~~~json
{
  "reviewRef": "REPLICA-REVIEW-DEMO-041",
  "sourceRef": "ORDERS-PRIMARY-DEMO",
  "decisionVersion": "CLASSIFICATION-V6",
  "targets": [
    {
      "replicaRef": "READ-A",
      "result": "VERIFIED",
      "evidenceRef": "EVIDENCE-A"
    },
    {
      "replicaRef": "DR-B",
      "result": "POLICY_APPLIED_RESTORE_TEST_PENDING",
      "evidenceRef": "EVIDENCE-B"
    },
    {
      "replicaRef": "WAREHOUSE-C",
      "result": "PARTIAL_REMEDIATION",
      "evidenceRef": "EVIDENCE-C"
    },
    {
      "replicaRef": "STAGING-H",
      "result": "PENDING_DISPOSITION",
      "evidenceRef": null
    }
  ],
  "overallResult": "PARTIAL"
}
~~~

Không báo VERIFIED toàn bộ khi H còn raw production clone hoặc C còn historical contact. **Nhãn đúng, quyền đúng, dữ liệu đã giảm và bản sao đã xử lý** là các mức kết quả khác nhau.

### 33.5. Câu hỏi tự kiểm tra

1. Full replica khác aggregate derivative thế nào khi chọn classification?
2. Backup được mã hóa có tự là Public không? Vì sao?
3. Warehouse có region aggregate nhưng còn subjectRef thì sao?
4. Nếu label nâng mà destination chưa nhận, làm gì với raw serving?
5. Test gì ngoài RPO/RTO khi failover?
6. Vì sao object tag Restricted không chứng minh ACL an toàn?
7. CDC before/after có retention riêng không?
8. OCR và embeddings của PDF có thể nhạy cảm ở đâu?
9. Restore cần reapply những ledgers nào?
10. ACK từ external provider có đủ đóng review không?
11. Phân biệt label lag và revoke lag.
12. Vì sao một backup mixed data cần field/category metadata riêng?
13. Khi nào declassification hợp lý?
14. Vì sao staging clone không phải synthetic?
15. Khi purpose active_delivery hết, có xóa toàn bộ DR ngay không?

## 34. Sai lầm thường gặp

**Sai lầm 1 — “Bản sao chỉ để tăng tốc nên không cần nhãn.”** Full replica vẫn chứa dữ liệu và có đường raw riêng.

**Sai lầm 2 — “Mã hóa đủ để hạ nhãn Public.”** Ciphertext, key grants và metadata còn nhạy cảm.

**Sai lầm 3 — “Tag primary đúng thì replicas được bảo vệ.”** Cần kiểm tra propagation và effective controls.

**Sai lầm 4 — “Synchronous replication đồng bộ luôn IAM.”** Dữ liệu và policy có thể lệch.

**Sai lầm 5 — “Mask một field là anonymous.”** Join, free text, low entropy và nhóm nhỏ còn rủi ro.

**Sai lầm 6 — “Backup không searchable nên ít nhạy cảm.”** Restore/dump có thể phục hồi raw.

**Sai lầm 7 — “Staging được miễn classification.”** Snapshot production vẫn là dữ liệu thật.

**Sai lầm 8 — “Tag đúng tức quyền đúng.”** ACL/KMS/DB/API có enforcement độc lập.

**Sai lầm 9 — “Nhãn cao thay luôn purpose.”** Cần field/recipient/action/retention riêng.

**Sai lầm 10 — “Nguồn xóa là mọi bản copy tự sạch.”** Có CDC backlog, snapshot, external copies.

**Sai lầm 11 — “Failover chỉ đổi IP.”** Promotion đổi serving boundary và quyền.

**Sai lầm 12 — “Provider ACK là đã xử lý.”** ACK khác APPLIED/VERIFIED.

**Sai lầm 13 — “Scanner không match tức không có sensitive data.”** False negatives luôn có thể xảy ra.

**Sai lầm 14 — “Source hạ nhãn thì tự hạ toàn bộ derivatives.”** History/join có thể khác nội dung nguồn.

**Sai lầm 15 — “100% tagged là đạt.”** Cần mục đích, quyền và bằng chứng thực tế.

## 35. Checklist triển khai Replica classification

- **Inventory:** Có source/replicaRef, owner, tenant, categories, copy graph.
- **Type:** Read/standby/backup/object/CDC/derived/test/provider copy tách rõ.
- **Lineage:** Edge, transformation, schema/revision, watermark, recipient.
- **Content:** Đánh giá dữ liệu thực, không chỉ bucket name/filename.
- **Taxonomy:** Category, sensitivity, purpose, location, lifecycle tách biệt.
- **Inheritance:** Full raw copies giữ baseline nguồn.
- **Transformation:** Hạ nhãn chỉ với review chứng minh giảm rủi ro.
- **Mixed data:** Storage baseline đủ cho nội dung nhạy cảm nhất.
- **Provenance:** Nhãn có owner, evidence và xung đột được xử lý.
- **Propagation:** Có cơ chế/lag/versions cho labels và policies.
- **Serving gate:** Missing/stale label không tự mở quyền raw.
- **Effective access:** DB, IAM, API, object, direct export được test.
- **Location:** Region/account/provider nằm trong scope được duyệt.
- **Encryption:** Key scope và plaintext paths, KMS/IAM grants rõ.
- **CDC:** Before/after, retry/DLQ/replay và lifecycle.
- **Derived:** OCR, search, embeddings, BI, caches, logs và files.
- **Nonprod:** Synthetic ưu tiên, production clones có exception.
- **Retention:** Purpose/owner/expiry/holds cho từng copy.
- **Deletion:** Tombstone/ledger và per-target verification.
- **Restore:** Reapply current classification, corrections, revocations.
- **Failover:** DR phục vụ đúng quyền và data lifecycle.
- **External:** ACK/APPLIED/VERIFIED rõ.
- **Evidence:** Không raw PII/keys trong audit, có method/scope.
- **Monitoring:** Drift, stale grants, unknown owners và overdue reviews.
- **Tests:** Wrong tenant, recipient, label, restore, key, replay.
- **Closure:** Không tự ghi VERIFIED nếu target còn PENDING.
- **Next review:** Schema/owner/vendor/region/retention changes kích hoạt review.

## 36. Tổng kết

**Replica classification** là việc xác định và duy trì **phân loại, mục đích và mức bảo vệ hiệu lực trên mỗi bản sao**, kể cả bản sao đã biến đổi. Full replica không tự giảm độ nhạy vì được mã hóa, nén, làm read-only hoặc lưu để DR; dữ liệu tổng hợp/dẫn xuất chỉ có thể mang classification khác khi nội dung và khả năng liên kết đã được review có căn cứ.

Chuỗi thực hành là **inventory source/replica và lineage → phân tích actual content/transformation → kế thừa hoặc review nhãn → xác minh region/recipient/IAM/KMS/PEP → truyền revisions và xử lý drift → quản trị retention, hold, deletion/correction → kiểm tra failover/restore → ghi evidence theo từng target**.

Kết quả đạt yêu cầu khi **nhãn nguồn không thất lạc, bản dẫn xuất không mở cửa hậu truy cập raw, thay đổi classification được áp kịp thời và restore không hồi sinh dữ liệu hoặc quyền đã phải xử lý**. Báo cáo cần phân biệt trung thực **metadata đã truyền, policy đã áp, hiệu lực đã được kiểm tra và bản sao còn chưa xác minh**, không gộp mọi trạng thái thành “đã hoàn thành”.




