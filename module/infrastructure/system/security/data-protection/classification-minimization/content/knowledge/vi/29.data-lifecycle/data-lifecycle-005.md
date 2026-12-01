# Store data

## 1. Store data là gì trong vòng đời dữ liệu?

**Store data** là giai đoạn **ghi, tổ chức, bảo vệ và duy trì dữ liệu trong một hoặc nhiều nơi lưu trữ** để phục vụ những mục đích sử dụng đã được xác định. Hoạt động này không chỉ là gọi lệnh INSERT, ghi một object vào bucket hoặc lưu một bản sao dự phòng. Nó bao gồm **ra quyết định có cần giữ dữ liệu không, giữ những trường nào, tại miền tin cậy nào, theo quyền nào, với tính toàn vẹn ra sao, thời hạn và điều kiện xóa như thế nào**.

Ví dụ một hệ thống giao hàng nhận từ khách tên, số điện thoại, địa chỉ và yêu cầu giao hàng. Không phải service nào cũng cần toàn bộ thông tin. **ShipmentService** cần một số thuộc tính trong lúc giao; **BillingService** cần bằng chứng thanh toán thích hợp; **Analytics** có thể chỉ cần trạng thái đã tổng hợp; **Support** chỉ nên xem trường thuộc ticket đang xử lý. Nếu mọi service cùng lưu một đối tượng CustomerEntity đầy đủ, hệ thống tạo nhiều bản sao, tăng quyền đọc, tăng chi phí backup và kéo dài thời gian hoàn thành yêu cầu xóa.

Bài **“Store data”** thuộc chương **Data lifecycle** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module này hướng đến thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ. Người học áp dụng **masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời**. Trong bài này, lưu trữ là một **quyết định quản trị liên tục** chứ không phải hành động kỹ thuật thực hiện một lần.

**Nguyên tắc xuyên suốt:** không lưu dữ liệu không cần cho một mục đích được phép; với dữ liệu phải lưu, chọn kiến trúc làm **giảm bản sao, giảm người có thể đọc, bảo đảm tính chính xác, tính sẵn sàng cần thiết và khả năng kết thúc vòng đời**.

### Kết quả học tập

Sau bài này, người học có thể:

1. Diễn giải giai đoạn **Store data** so với Collect, Process, Share, Archive và Delete trong toàn bộ data lifecycle.
2. Thiết kế quyết định lưu theo **purpose, data category, verified classification label, tenant, owner, provenance và thời hạn**.
3. Chọn mô hình lưu cho **database, object storage, file, queue, cache, search, vector, log và backup** theo nhu cầu thay vì mặc định copy toàn bộ dữ liệu.
4. Xây **logical/physical data map** và nhận diện bản sao dẫn xuất, version, replica và dữ liệu tạm.
5. Áp **authorization, tenant isolation, encryption, key management và integrity/accuracy** cho dữ liệu đã lưu.
6. Tạo **retention/deletion policy** và xử lý legal hold, correction, restore, cryptographic erasure một cách có giới hạn.
7. Viết **storage policy-as-code, SQL minh họa và pseudocode** cho luồng ghi/đọc/xóa có kiểm soát.
8. Đánh giá **backup, disaster recovery, logs, AI/RAG, test/staging và external processors**.
9. Xây test matrix, KPI và evidence về mức độ tối thiểu hóa, khả năng xóa và quyền truy cập.
10. Nhận diện những sai lầm như “encrypt xong là có thể giữ mãi”, “soft delete là xóa hoàn toàn”, “TTL là mọi bản sao biến mất” và “backup restore luôn an toàn”.

## 2. Đặt Store data đúng vị trí trong data lifecycle

Một record có thể trải qua chuỗi **thu thập → xác thực → xử lý → lưu → sử dụng/chia sẻ → lưu trữ dài hạn khi cần → sửa/xóa → kiểm chứng**. Thực tế vòng đời không luôn tuyến tính: mỗi lần cập nhật có thể tạo một version mới, mỗi lần gửi event có thể tạo thêm bản lưu ở consumer, và mỗi backup có thể tạo một thời điểm khôi phục độc lập.

~~~mermaid
flowchart LR
    PURPOSE[Purpose và data inventory] --> COLLECT[Collect minimum data]
    COLLECT --> VALIDATE[Validate, classify, authorize]
    VALIDATE --> STORE[(Store in approved domain)]
    STORE --> USE[Use/process with scope]
    USE --> SHARE[Share minimum to recipient]
    STORE --> COPY[Cache, index, derived copies]
    STORE --> BACKUP[Backup/replica]
    SHARE --> RECIPIENT[Processor/recipient copy]
    STORE --> REVIEW[Retention and quality review]
    COPY --> REVIEW
    BACKUP --> REVIEW
    RECIPIENT --> REVIEW
    REVIEW --> CORRECT[Correct/update lineage]
    REVIEW --> ARCHIVE[Archive only if justified]
    REVIEW --> DELETE[Delete/dispose on lawful trigger]
    CORRECT --> STORE
    ARCHIVE --> DELETE
    DELETE --> VERIFY[Verify scope, exceptions and residual copies]
~~~

### 2.1. Đầu vào của Store data

Trước khi ghi một tài sản vào storage, thường cần biết **nguồn và sự kiện tạo dữ liệu, owner/steward, mục đích, quyền xử lý, nhãn và loại dữ liệu, nơi nhận, data contract, retention trigger, độ tin cậy nội dung và storage controls**. Nếu thiếu, việc “cứ lưu rồi phân loại sau” dễ tạo shadow database khó xóa.

### 2.2. Đầu ra của Store data

Một thao tác lưu thành công không chỉ tạo một row/object mà phải tạo hoặc liên kết được **định danh tài sản, owner, classification, retention policy reference, access scope, storage location, object/version reference và thông tin evidence phù hợp**. Các hệ thống có thể lưu metadata ở catalog độc lập thay vì lặp đầy đủ trong mỗi row, miễn **nguồn thẩm quyền và quan hệ tham chiếu** được kiểm chứng.

### 2.3. Store không đồng nghĩa xử lý hợp pháp

Dữ liệu được mã hóa, đặt trong region được duyệt và cấp quyền chặt vẫn có thể **được giữ quá mục đích hoặc thu quá nhiều**. Mã hóa không tự tạo purpose, authorization hay retention.

## 3. Phân biệt logical record, physical copy và derived data

**Logical record** là một đơn vị nghiệp vụ, ví dụ đơn hàng, ticket, ảnh chứng cứ. **Physical copy** là bản dữ liệu thật nằm trong database, replica, object version, cache, export hoặc backup. **Derived data** là thông tin tạo từ dữ liệu nguồn, ví dụ preview, OCR transcript, tổng hợp BI, embedding hoặc AI summary.

| Đối tượng | Ví dụ | Điều quản trị riêng |
| --- | --- | --- |
| **Logical asset** | shipment-204 | Owner, purpose, label, lifetime, quyền nghiệp vụ |
| **Primary row** | shipment table ở primary DB | Schema, field allowlist, row/tenant access |
| **Read replica** | Bản sao DB ở region khác | Encryption, location, reader grants, backup |
| **CDC stream** | Thay đổi shipment sau update | Payload minimization, retention, consumer scope |
| **Cache entry** | shipment:204 được dùng trong vài phút | TTL, tenant isolation, bản plaintext nếu có |
| **Search document** | Index cho Support | Field projection, indexing metadata và quyền tìm |
| **File attachment** | Ảnh chứng minh giao hàng | Object versions, EXIF, preview, access, deletion |
| **OCR text** | Văn bản trích từ ảnh | Nhãn riêng, nơi lưu, xóa theo nguồn |
| **Export CSV** | Báo cáo để đối soát | Recipient, file copy, TTL và quy định lưu |
| **Backup snapshot** | DB tại một thời điểm | Key dependency, restore, retention và ledger |
| **AI vector chunk** | Embedding và metadata | Linkability, scope, model/service access |
| **Audit event** | Có thay đổi trạng thái | Không raw PII/secret, retention riêng |

### 3.1. Một asset có thể có nhiều vị trí và phiên bản

Một trường số điện thoại có thể nằm trong **primary DB, cache, search index, file export, event body, logs và backup**. Việc xóa ở primary DB chưa chứng minh những bản khác đã được xóa. Data map cần **source → copy → derivative → recipient → retention/deletion action**.

### 3.2. Không nhân đôi dữ liệu chỉ để tiện truy vấn

Trước khi denormalize hoặc copy một profile, hỏi:
- Có thể **join/reference đến nguồn được ủy quyền** thay vì lưu toàn bộ không?
- Có thể tạo **projection tối thiểu** theo tác vụ?
- Copy có được cập nhật/xóa khi nguồn sửa, thay nhãn, hết mục đích không?
- Chi phí đồng bộ, tăng quyền và backup có tương xứng với latency cần thiết không?

Đôi khi một **immutable minimal snapshot** là cần thiết cho audit/đối soát; nhưng phải xác định rõ các field cần giữ và nghĩa vụ, không dùng “audit” làm lý do lưu mọi thứ mãi mãi.

## 4. Quyết định “có cần lưu không?” trước quyết định “lưu ở đâu?”

Một dữ liệu có thể **cần xử lý tạm thời** mà không cần **lưu lâu dài**. Ví dụ, hệ thống kiểm tra điều kiện giao hàng có thể cần địa chỉ lúc tính tuyến nhưng service thống kê không cần lưu địa chỉ gốc.

### 4.1. Ma trận purpose–field–necessity

| Field hoặc tài sản | Purpose minh họa | Có cần lưu ở service này? | Phạm vi/điều kiện |
| --- | --- | --- | --- |
| shipment_id | Theo dõi vận đơn | Có | Key định danh, tránh chứa PII |
| status | Cập nhật giao hàng | Có | Phiên bản trạng thái và thời gian |
| delivery_contact | Giao nhận đang hiệu lực | Có điều kiện | Chỉ service liên hệ cần, hạn thời gian |
| recipient_address | Điều phối giao hàng | Có điều kiện | Lưu khi thực sự cần, quyền hẹp |
| identity_document_raw | Xác minh ngoại lệ | Chỉ trong quy trình được duyệt | Kho riêng, access theo case, hạn giữ |
| payment_card_secret | Không phải nhiệm vụ ShipmentService | Không | Dùng token/payment service phù hợp |
| marketing_preference | Phân tích giao hàng | Không | Không thêm vào Shipment payload |
| error_stack_with_customer | Chẩn đoán kỹ thuật | Không lưu raw | Safe refs/reason codes trong log |
| shipment_summary | BI/analytics | Có thể | Tổng hợp phù hợp, không raw contact |
| short-lived signed URL | Phân phối tạm | Không lưu lâu ở log | Token scope/expiry, tránh telemetry |

**Quy tắc:** lưu một trường chỉ khi có **purpose rõ, nhu cầu thực, owner và chính sách vòng đời**; nếu chỉ cần tính một kết quả, cân nhắc lưu **kết quả tối thiểu** thay vì nguyên liệu thô.

### 4.2. Phân biệt “must store”, “may store” và “must not store”

- **MUST_STORE**: một hồ sơ có nghĩa vụ hoặc nhu cầu nghiệp vụ được phê duyệt, phải giữ trong phạm vi xác định.
- **MAY_STORE_IF_REQUIRED**: chỉ giữ trong tình huống/tác vụ cụ thể, có trigger và điều kiện.
- **DO_NOT_STORE**: service không có purpose, dữ liệu quá mức hoặc bị cấm đưa vào pipeline đó.
- **PROCESS_EPHEMERALLY**: xử lý trong memory/temporary secure execution, không tạo bản lưu dài hạn ngoài cần thiết.
- **REVIEW_REQUIRED**: chưa đủ thông tin về purpose/label/recipient; không tự lưu như dữ liệu bình thường.

Một trường có thể MUST_STORE ở service A nhưng DO_NOT_STORE ở service B. **Không có một thuộc tính “lưu hay không” đúng cho mọi hệ thống**.

## 5. Classification: nhãn ảnh hưởng mức bảo vệ, không tự định nghĩa thời hạn

Thang nhãn **PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED, UNKNOWN** dưới đây chỉ là ví dụ. Cần gắn thêm **data category, tenant, purpose, recipient, environment, source provenance và regulatory/contract obligations khi áp dụng**.

| Nhãn/category | Thiết kế nơi lưu cần cân nhắc | Điều không được suy |
| --- | --- | --- |
| PUBLIC/published | Integrity, version, nguồn bản được công bố | Bản gốc chưa duyệt cũng public |
| INTERNAL/operations | IAM nội bộ, managed encryption, retention theo purpose | Ai trong tổ chức cũng có quyền |
| CONFIDENTIAL/personal_contact | Need-to-know, tenant/record scope, copy hạn chế | Mọi service đã mã hóa được lưu cả contact |
| CONFIDENTIAL/financial_record | Tính chính xác, provenance, audit, compartment | Phải giữ cùng thời gian với contact |
| RESTRICTED/identity_document | Key/domain hẹp, scan/preview riêng, control export | Mã hóa nghĩa là có thể index công khai |
| RESTRICTED/authentication_secret | Secret manager, scoped workload, không log/traces | Một bảng DB chung là nơi lưu secret phù hợp |
| derived_sensitive | Đánh giá nội dung và khả năng suy luận | Aggregate/embedding luôn anonymous |
| UNKNOWN/REVIEW_REQUIRED | Protection tạm, kiểm tra nhãn và purpose | Chưa có nhãn tức là mức thấp |

### 5.1. Verified effective label

Client, file name hoặc AI classifier có thể tự khai một nhãn. Chính sách runtime phải dựa vào **effective label có nguồn thẩm quyền/version**, có quy tắc xử lý xung đột. Nếu phát hiện file “internal.txt” chứa ảnh giấy tờ, không tin extension hoặc tên file để đưa sang kho INTERNAL.

### 5.2. Nhãn không phải đồng hồ retention

Một tài sản RESTRICTED lưu tạm để xác minh có thể cần xóa sớm; một record CONFIDENTIAL phải giữ theo nghĩa vụ có thể tồn tại lâu hơn. **Thời hạn giữ đến từ record class, purpose, retention trigger, legal hold và nghĩa vụ thực tế** chứ không chỉ từ nhãn.

### 5.3. Nhãn tăng/hạ ảnh hưởng bản sao

Khi một attachment chuyển CONFIDENTIAL → RESTRICTED, không chỉ đổi một cột label mà phải **xem lại bucket, access grants, cached preview, search index, CDN, object version và key domain**. Khi hạ nhãn để phát hành, nên tạo **bản đã redacted/approved riêng** thay vì tự chuyển quyền của bản gốc.

## 6. Data inventory và storage registry

Trước khi lưu, hệ thống cần một **registry hoặc data catalog** đáng tin để biết asset thuộc domain nào và quy định nào áp. Registry nên theo dõi cả bản copy mà service có thể tạo tự động.

| Trường catalog | Câu hỏi |
| --- | --- |
| asset_class/record_class | Loại dữ liệu nghiệp vụ nào? |
| asset_safe_ref | Định danh an toàn, không mã hóa email vào primary key |
| owner/steward | Ai quyết định purpose và classification? |
| verified_label/category_tags | Mức bảo vệ và loại nhạy cảm nào? |
| purpose_ref | Lý do nào cho việc lưu và dùng? |
| tenant/compartment | Miền dữ liệu nào, ai có quyền? |
| source/provenance | Dữ liệu đến từ đâu và version nào? |
| storage_domain | Database/bucket/topic/index ở đâu, environment/region nào? |
| encryption_key_domain | Key nào, principal nào decrypt? |
| authorization_policy | Policy ID/version và relation checks |
| retention_policy_ref | Anchor, deadline, review và disposition |
| legal_hold_ref | Có hold cụ thể nào đang hiệu lực? |
| lineage/derived_refs | Bản sao, index, export, OCR, AI output |
| backup/replica refs | Các hệ thống có bản thứ hai |
| lifecycle_state | ACTIVE, RESTRICTED, ARCHIVED, DELETION_PENDING, DISPOSED… |
| evidence | Last scan, policy version, verification outcome |

### 6.1. Catalog cũng là dữ liệu cần bảo vệ

Key alias, object path, tên file hoặc asset ID có thể chứa thông tin nhạy cảm. Catalog nên dùng **opaque refs**, phân quyền, retention và log tối thiểu; không ghi raw customer profile hoặc secret trong metadata nhằm tăng tiện tra cứu.

### 6.2. Catalog không tự phản ánh mọi bản sao vật lý

Khi backend tạo cache, database tự tạo snapshot, observability agent log payload hoặc BI export sang SaaS, **registry cần được reconcile với actual infrastructure**. Thiếu dòng trong catalog không có nghĩa bản sao không tồn tại.

## 7. Chọn kiểu storage từ yêu cầu nghiệp vụ và bảo vệ dữ liệu

| Storage | Phù hợp khi | Rủi ro nếu dùng thiếu kiểm soát |
| --- | --- | --- |
| **Relational DB** | Quan hệ, transaction, constraints, query có cấu trúc | Full-row access, logs/query dump, backup/replica |
| **Document/NoSQL** | Schema linh hoạt, aggregate documents | Dễ serialize dư field, nested PII, TTL khác semantics |
| **Object storage** | File, ảnh, PDF, bản binary lớn | Public link, object versions, metadata, preview |
| **Key-value cache** | Dữ liệu lặp được tái tạo, TTL ngắn | Plaintext cache, tenant collisions, persistent snapshots |
| **Search index** | Text search, filtering, relevance | Index giữ raw PII, ACL không tương ứng nguồn |
| **Vector store** | RAG/semantic retrieval theo chunk | Chunks/metadata có thể nhạy cảm, tenancy và deletion |
| **Message broker/event log** | Truyền trạng thái bất đồng bộ, replay trong scope | Payload quá rộng, DLQ, retention dài, consumer copies |
| **Data warehouse/lake** | Phân tích và tổng hợp có mục đích | Copy nhiều tenant, nhóm nhỏ, exports, query result cache |
| **Log/APM/tracing store** | Giám sát kỹ thuật, điều tra có giới hạn | Raw headers, prompts, tokens, lỗi ứng dụng |
| **Secret manager** | Credentials, keys/short-lived secrets được quản trị | Lộ vì copy secret sang bảng/log khác |
| **Backup/archive** | Khôi phục và nghĩa vụ giữ hợp lệ | Key dependency, rủi ro restore, dữ liệu quá hạn |
| **Client/offline** | Cần dùng không mạng hoặc latency đặc biệt | Khó thu hồi, thiết bị không quản lý, local cache |

**Không chọn storage chỉ vì rẻ hoặc dễ triển khai.** Quyết định nên dựa vào **consistency, transactionality, indexing, volume, availability, recoverability, ranh giới dữ liệu, IAM, key custody, nơi lưu, chi phí xóa và khả năng chứng minh chính sách**.

### 7.1. Storage design khác data model

Một record có thể đặt trong database được mã hóa, nhưng entity chứa quá nhiều trường. Cần phân biệt **chọn công nghệ lưu trữ** với **thiết kế contract dữ liệu**. Thêm TDE không làm CustomerEntity full payload trở nên tối thiểu.

## 8. Kiến trúc Store data có điểm quyết định trước ghi

Một đường ghi có kiểm soát gồm **authorization, input validation, classification, projection, storage policy lookup, transactional write và lineage/evidence**. Tùy nghiệp vụ, các bước có thể được thực hiện trong service khác nhau; tính quan trọng là **không có đường bypass**.

~~~mermaid
flowchart TD
    API[Approved inbound API/event] --> ID[Authenticate actor/service]
    ID --> AUTH[Authorize action tenant asset purpose]
    CLASS[Trusted label category owner registry] --> DECIDE[Storage Policy Decision]
    PURPOSE[Purpose and retention registry] --> DECIDE
    AUTH --> VALIDATE[Validate format provenance and integrity]
    VALIDATE --> PROJECT[Select minimum fields and versions]
    PROJECT --> DECIDE
    DECIDE -->|DENY| STOP[No persistent raw copy]
    DECIDE -->|REVIEW| Q[Restricted quarantine with TTL]
    DECIDE -->|ALLOW| TX[Transactional versioned write]
    KEY[Key domain and encryption controls] --> TX
    TX --> DB[(Approved primary store)]
    TX --> OUTBOX[Minimal event/outbox]
    DB --> CACHE[(Bounded cache or index only if needed)]
    DB --> BACKUP[(Approved backup/replica)]
    OUTBOX --> CONSUMER[Approved consumer projection]
    DB --> META[Catalog lineage and retention metadata]
    CACHE --> META
    BACKUP --> META
    CONSUMER --> META
    META --> RECONCILE[Periodic reconcile and deletion/restore checks]
~~~

### 8.1. Policy Enforcement Point không chỉ ở gateway

Một gateway có thể chặn request không hợp lệ, nhưng **batch job, ETL, admin script, CDC consumer và background worker** có thể ghi trực tiếp vào storage. Các đường ghi cần đi qua **cùng chính sách hoặc PEP tương đương** được kiểm chứng; storage IAM chỉ cấp role tối thiểu cho từng workload.

### 8.2. Kiểm soát fail-safe

Nếu catalog không trả verified label hoặc retention policy bị mất, không tự gán INTERNAL rồi ghi bình thường. Tùy rủi ro, có thể **DENY, REVIEW hoặc lưu tạm ở quarantine hạn quyền/TTL** theo policy được phê duyệt; không lưu mãi trong trạng thái chưa phân loại.

### 8.3. Tránh ghi vào log trước khi kiểm tra

Một request có thể bị DENY nhưng middleware đã log raw JSON, khiến dữ liệu vẫn được **store** ở observability. Thiết kế yêu cầu **log allowlist từ đầu vào**, không chỉ từ database write code.

## 9. Thiết kế schema và data contract để lưu tối thiểu

Một data contract nên xác định **field, data type, nullable, max length, validation, sensitivity, purpose, consumer, retention disposition và update semantics**. Đừng dựa vào entity class thuận tiện rồi serialize toàn bộ.

| Field | Storage decision | Validation/integrity | Privacy note |
| --- | --- | --- | --- |
| tenant_ref | Required reference | Trusted auth context | Không tin tenant tự khai |
| shipment_ref | Required | Stable opaque ID, unique scope | Không encode số điện thoại |
| delivery_status | Required | Enum/version, transition rules | Không lưu text tùy ý chứa PII |
| recipient_contact_ref | Conditional | Reference tới service/contact domain | Tránh copy raw contact ở service khác |
| dropoff_window | Conditional | Timezone/precision phù hợp use case | Không suy location nhạy cảm quá mức |
| raw_address | Conditional in delivery domain | Format validation, field-level rights | Retention riêng sau giao |
| identity_document_ref | Restricted flow only | Object version và verification state | Không đưa full PDF vào row |
| processing_purpose_ref | Required governance metadata | Approved registry | Hạn data use |
| retention_anchor | Required when stored | Business event/date có thẩm quyền | Không tự lấy created_at cho mọi policy |
| label_version | Required governance reference | Verified effective label | Không tin client |
| updated_version | Required concurrency | Optimistic locking khi phù hợp | Phòng ghi đè dữ liệu chính xác |
| user_supplied_notes | Optional and controlled | Length, content risk, encoding | Có thể chứa PII vô tình |

### 9.1. Tránh cột JSON “misc” không kiểm soát

Một cột metadata JSON tự do rất tiện nhưng có thể bị **đẩy số định danh, secret, attachment base64** vào mà không qua review. Cần schema/version/allowlist hoặc một vùng dữ liệu phi cấu trúc có **classification và retention được quản trị**.

### 9.2. Giữ references thay raw duplicates khi phù hợp

Ví dụ ShipmentService lưu **recipient_contact_ref** thay vì toàn bộ số điện thoại. Khi cần, nó gọi dịch vụ có thẩm quyền, dùng identity/tenant/task scope và thời hạn hợp lệ. Trade-off là **availability, latency, consistency và rate limiting**. Nếu cần immutable snapshot cho bằng chứng hợp lệ, chỉ giữ tập trường cần thiết dưới policy riêng, không tự full-copy profile.

## 10. Tách vùng lưu theo tenant, category và mục đích

Một physical database có thể chứa nhiều tenant, nhưng **logical segmentation** và quyền đọc phải được cưỡng chế. Với dữ liệu nhạy cảm hơn, có thể cần **schema/database/bucket/compartment/key domain** riêng tùy rủi ro và vận hành.

| Biện pháp | Điểm mạnh | Điểm cần kiểm chứng |
| --- | --- | --- |
| Tenant ID trong row | Dễ quản trị nhiều khách hàng | Query và admin tooling luôn filter đúng tenant? |
| Row-level security | Bổ sung policy ở DB khi hỗ trợ | Session identity/config và bypass roles |
| Separate schema/database | Giảm blast radius và quyền liên kết | Migrations, key management và vận hành |
| Separate bucket/prefix | Dễ định nghĩa object IAM theo nhóm | Prefix alone có thể không phải security boundary |
| Compartment/key domain | Giới hạn quyền decrypt theo use case | KMS grants và workload identities có thực sự tách? |
| Separate account/project/region | Tách mạnh hơn theo kiến trúc | Chi phí, IAM propagation, DR và data residency |
| Per-object DEK + scoped KEK | Giảm một số phạm vi mất an toàn | Recovery, metadata, object-level rights |
| Application-level field encryption | Bảo vệ trước các tầng trung gian | Query/index, nơi decrypt, nonce/integrity |

### 10.1. Key boundary phải khớp authorization

Có 100 key aliases theo tenant nhưng cùng một service account có **decrypt trên cả 100** thì hiệu quả tách tenant có giới hạn. Phải đánh giá **actor → service → KMS grant → key domain → asset** cùng API authorization và cách xử lý plaintext.

### 10.2. Không dùng key choice để thay policy

Một người dùng có quyền giải mã một key không tự có quyền đọc mọi record dưới key đó. **KMS biết workload và key**, nhưng thường không biết agent đang được giao ticket nào; backend phải kiểm **subject, action, resource, tenant và purpose** trước khi đưa dữ liệu ra.

## 11. Encryption at rest, DEK/KEK và tính toàn vẹn

**Encryption at rest** giúp giảm rủi ro nếu một bản volume, object hoặc snapshot bị truy cập ngoài quyền mà không có key. Tuy nhiên, nó không chặn chính một ứng dụng được phép đọc raw data qua SQL/API hoặc ghi plaintext vào log.

### 11.1. Các lớp khác nhau

| Lớp | Bảo vệ chính | Không tự bảo vệ |
| --- | --- | --- |
| Volume/disk encryption | Byte ở media trong điều kiện phù hợp | Query của app/DB operator hợp lệ |
| Transparent database encryption | Data files và các thành phần được engine hỗ trợ | CSV export, API output, logs bên ngoài |
| Storage service-side encryption | Objects ở storage trong phạm vi cấu hình | Client có quyền GET vẫn có thể nhận plaintext |
| Application-level encryption | Field/blob trước khi tới storage trung gian | Nơi app decrypt; index và cache raw |
| Envelope encryption | DEK cho data, KEK bảo vệ DEK, domain/version | User-record authorization nếu service có decrypt grant |
| TLS/mTLS | Bảo vệ in transit giữa endpoint có xác thực phù hợp | Dữ liệu đã đến bên nhận và được giải mã |
| Cryptographic authentication | Phát hiện sửa đổi ciphertext nếu dùng AEAD đúng | Độ chính xác nghiệp vụ của nguồn |

### 11.2. Encryption có xác thực và key lifecycle

Với dữ liệu cần bảo mật/tính toàn vẹn ở lớp ứng dụng, dùng **crypto profile/library được phê duyệt**, không tự thiết kế thuật toán; khi dùng AEAD phải quản trị **nonce uniqueness, tag verification và AAD/context** đúng cách. DEK có thể được wrap bằng KEK thuộc KMS/HSM; policy phải có owner, key scope, rotation, compromise response và recovery.

**Key rotation, DEK rewrap và re-encryption khác nhau.** Tạo key version mới không có nghĩa mọi ciphertext cũ đã tự đổi khóa hoặc bản backup cũ không còn phụ thuộc key cũ. Không hủy key trước khi xác minh nhu cầu phục hồi dữ liệu đang phải giữ.

### 11.3. Mã hóa không cấp phép giữ dữ liệu vô thời hạn

Một hồ sơ đã hết mục đích không nên được giữ thêm chỉ vì AES được bật. **Retention, hold và erasure** vẫn áp dụng; key destruction chỉ có thể hỗ trợ disposition trong những điều kiện chứng minh được về **key độc lập và tất cả các bản copy**.

## 12. Authorization và least privilege trên dữ liệu đã lưu

Quyền lưu trữ thường có nhiều lớp: **application authorization, database grants, storage IAM, key management, backup/DR role và quyền của người nhận export**. Mỗi lớp có chức năng riêng.

### 12.1. Phân biệt hành động

| Action | Ai cần? | Kiểm soát |
| --- | --- | --- |
| Create record | Service ghi đúng purpose | Field allowlist, tenant scope, validation |
| Read summary | Support có task | Projection và row/record authorization |
| Read restricted field | Reviewer có case/step-up khi cần | Field-level policy, audit |
| Update/correct | Owner/đơn vị có quyền | Provenance, version, validation |
| Bulk query/export | Data/Finance use case riêng | Approval, volume limits, recipient/retention |
| Backup | Automation/DR identity | Storage/key scope, no general raw export |
| Restore | DR principal theo incident case | Reapply current ACL/label/deletion |
| Delete/expire | Lifecycle controller có thẩm quyền | Hold check, lineage, verification |
| Change schema/policy | Admin/owner có review | Separation of duties, tests |
| Declassify | Role chuyên biệt có approval | Nội dung thực, output version, lineage |

### 12.2. Không dùng admin role chung cho mọi thao tác

DBA, key admin và SRE có thể quản trị hạ tầng mà không cần xem raw giấy tờ. Đặt nguyên tắc **separation of duties** phù hợp với rủi ro; tài khoản break-glass nếu cần phải có **scope, lý do, approval/monitoring, time limit và post-review**.

### 12.3. Chính sách phải theo record và purpose

Một service có quyền SELECT trong một schema vẫn cần chỉ trả **bản ghi user đang được phép xem**. Nếu app bỏ tenant predicate hoặc cho query trực tiếp qua công cụ AI, storage encryption không giúp tránh lỗi object-level authorization.

## 13. Bảo đảm accuracy, consistency và provenance khi lưu

Lưu tối thiểu không có nghĩa bỏ qua **tính đúng, tính toàn vẹn và khả năng sửa dữ liệu**. Dữ liệu sai có thể gây hại khi được dùng để ra quyết định hoặc chia sẻ.

### 13.1. Các nguyên tắc thiết kế

- Kiểm tra **data type, length, domain constraints, referential integrity** ở lớp thích hợp.
- Ghi nhận **source, effective time, observed time và version** khi nghiệp vụ cần.
- Dùng **optimistic concurrency hoặc locking** cho cập nhật tránh lost update.
- Định nghĩa **source of truth** khi nhiều hệ thống có bản cùng nội dung.
- Dữ liệu dẫn xuất có **source reference và transform version**, không lẫn với raw record.
- Sửa record ở nguồn có cơ chế **propagate correction đến index, cache, downstream**.
- Audit chỉ ghi **ai thay, loại thay đổi, reason, version**, không nhất thiết giữ full before/after PII.
- Khi phát hiện sai nhãn/category, chặn/đánh giá sử dụng không phù hợp và xử lý bản đã sao.

### 13.2. Immutable audit và quyền sửa/xóa

Không nên giải bài toán “cần evidence” bằng cách giữ **toàn bộ raw payload bất biến** nếu điều đó vượt mục đích. Có thể giữ **minimal business event, safe refs, hash/integrity evidence hoặc versioned snapshots có giới hạn**. Nếu có nghĩa vụ sửa/xóa, cần phân tích cách thực hiện mà vẫn giữ bằng chứng tối thiểu hợp lệ, không tự quyết từ đặc tính append-only.

### 13.3. Time semantics

**created_at** chưa chắc là retention anchor. Một hồ sơ có thể tính thời hạn từ **hợp đồng chấm dứt, ticket đóng, delivery hoàn tất, ngày nghĩa vụ kết thúc hoặc quyết định của records management**. Storage schema phải hỗ trợ **event/anchor có thẩm quyền** thay vì một cột expire_at tính bừa.

## 14. Transactional write, outbox và dữ liệu qua event

Trong kiến trúc microservice, ghi primary DB rồi phát event có thể xảy ra không đồng bộ. Nếu event chứa full data, cả broker và mọi consumer có thể trở thành nơi lưu mới.

### 14.1. Ghi và phát sự kiện tối thiểu

Ví dụ **ShipmentDelivered** chỉ cần:
- shipment_ref có phạm vi an toàn;
- trạng thái DELIVERED và version;
- event ID để idempotency;
- timestamp nghiệp vụ;
- các thuộc tính thật sự cần theo contract.

Không mặc định phát **tên, địa chỉ, số điện thoại, mọi mặt hàng và full customer profile**. Consumer cần dữ liệu riêng phải được **authorize theo task/purpose** tại nguồn hoặc nhận projection được duyệt.

### 14.2. Transactional outbox và bản sao tạm

Outbox giúp điều phối **trạng thái ghi và event phát** nhưng bản thân nó là một **persistent copy**; phải có retention/cleanup và không chứa dữ liệu nhạy cảm dư. DLQ, retry logs và CDC snapshots cũng là storage. Không gửi secret vào message chỉ vì broker at rest encrypted.

### 14.3. Idempotency không đồng nghĩa giữ vô hạn

Idempotency keys có thể cần lưu để tránh xử lý trùng; nhưng key nên **opaque, TTL có căn cứ và không chứa PII**. Không để bảng idempotency trở thành nơi lưu raw request bodies vô hạn.

## 15. File và object storage: upload, version, preview, metadata

File như ảnh giấy tờ hoặc PDF nên lưu qua **quy trình intake đã xác thực, staging hạn quyền, kiểm tra file/content và release đúng version** thay vì cho public access ngay khi tải lên.

~~~mermaid
flowchart TD
    UPLOAD[Client gửi upload intent] --> SCOPE[Actor task tenant purpose authorization]
    SCOPE --> STAGE[(Encrypted restricted staging)]
    STAGE --> SCAN[File safety + content/classification inspection]
    SCAN --> DECISION{Approved content and purpose?}
    DECISION -->|No| DISPOSE[Reject / review / safe cleanup]
    DECISION -->|Yes| VERSION[Pin immutable approved object version]
    VERSION --> VAULT[(Approved object store/key domain)]
    VAULT --> PREVIEW[Minimum preview/OCR if justified]
    VAULT --> POLICY[Record ownership retention and access]
    PREVIEW --> POLICY
    POLICY --> CLEANUP[Lifecycle and deletion propagation]
~~~

### 15.1. Metadata cũng có thể nhạy cảm

Filename, object path, EXIF/GPS, PDF hidden layer, DOCX comments, XLSX hidden sheets, video transcript có thể mang PII ngoài nội dung hiển thị. **Server-side encryption của object body** không thay chính sách hạn metadata và việc scan nội dung ẩn.

### 15.2. Default bucket encryption không đồng nghĩa mọi version đạt

Cấu hình default encryption có thể áp theo semantics của hệ thống đối với **object mới**, không tự khẳng định mọi version/snapshot cũ được mã hóa cùng key domain. Cần **actual object/version evidence**, quyền bucket, KMS key grant và vùng replica.

### 15.3. Presigned URL và tải thẳng

Presigned upload/download URLs là quyền tạm gắn với operation/object/time, nhưng **URL hết hạn không làm object tự xóa**. Khi direct-to-object upload, chỉ cấp URL vào **quarantine**, scanner kiểm đúng bytes/version rồi mới promote; tránh TOCTOU do ghi đè sau scan. Audit không log full signed URL/token.

### 15.4. Dữ liệu dẫn xuất của file

OCR/thumbnail/preview có thể chứa nội dung nhạy cảm tương tự hoặc cao hơn file gốc vì dễ tìm kiếm. Phải có **classification, quyền, key/region, retention, lineage và deletion** cho từng bản, không coi “file tạm” là không cần quản lý.

## 16. Cache, search, RAG và bản dẫn xuất do hiệu năng

Một dữ liệu có thể được copy để giảm latency, hỗ trợ tìm kiếm hoặc AI. Đây là **quyết định lưu trữ mới**, không là hiệu ứng miễn trừ governance.

| Nơi lưu | Nhu cầu hợp lý | Cần kiểm soát |
| --- | --- | --- |
| In-memory cache | Tăng tốc request lặp trong phạm vi | Bounded TTL, tenant scope, không copy raw nếu không cần |
| Redis/persistent cache | Giảm đọc DB | At-rest/transit, cache keys, snapshot, revocation |
| CDN/browser cache | Phân phối nội dung tĩnh đã duyệt | Không cache bản RESTRICTED cho public hoặc shared user |
| Search index | Tìm theo từ khóa | Chỉ index fields cần; ACL và classification |
| Vector store | Semantic search/RAG | Chunk text/meta, encryption, ACL trước retrieval |
| BI query cache | Lưu kết quả phân tích | Group size, người nhận, retention và export |
| Feature store | Phục vụ ML inference | Source lineage, purpose, expiration, reuse |
| AI conversation memory | Giữ ngữ cảnh cho nhiệm vụ hợp lệ | Consent/purpose, người nhận, provider, deletion |

### 16.1. Cache plaintext là bản dữ liệu thật

Khi một service decrypt object rồi cache nguyên customer profile, cache có thể có **quyền rộng hơn DB**. TTL và khóa cache phải xét **tenant, principal scope, purpose, asset/version** nếu dùng chung; tránh một user nhận cached response của người khác.

### 16.2. Source deleted không làm vector index tự xóa

Xóa row gốc có thể để lại **chunk, embedding, prompt, output, feedback hoặc vector metadata**. Cần deletion propagation và test truy vấn lại. Embeddings không mặc nhiên vô danh; có thể liên kết tới khách hàng hoặc suy luận thuộc tính.

### 16.3. Chỉ giữ derived form khi được phép

Một summary đã loại trường PII có thể là giải pháp tốt cho BI, nhưng phải đánh giá **small-group inference, join attacks, metadata leakage và retention riêng**. “Derived” không đồng nghĩa được hạ nhãn tự động.

## 17. Logs, tracing, audit và error storage

Log là một loại **data store**. Một ứng dụng có thể lưu tối thiểu trong database nhưng tạo bản sao thừa trong **request logs, exception traces, APM spans, query logs, replay sessions và debug bundles**.

| Mục đích quan sát | Nên giữ | Không nên mặc định giữ |
| --- | --- | --- |
| API request tracing | Route pattern, safe correlation ID, latency, status | Request/response body đầy PII |
| Business audit | Actor-safe-ref, action, asset-safe-ref, reason, version | Full before/after entity |
| Error diagnosis | Error class, code, stack đã scrub, service version | Password, token, raw document |
| Database performance | Query plan/aggregates phù hợp | Query values chứa PII/secret |
| AI observability | Tokens count, latency, safe tool/error refs | Raw prompts, model output, secret context |
| Data lifecycle execution | Asset ref, policy ID, action, result | Raw row/file trong deletion logs |
| KMS audit | Operation, key safe ref, principal, outcome | Plaintext DEK, raw encryption context PII |
| Support incident | Case reference và evidence trong kho riêng nếu cần | Attachment nhạy cảm ở group chat |

### 17.1. Log minimization tại nguồn

Hạn raw logging **trước** khi thư viện middleware serialize request. Chỉ masking sau khi log đã nhận có thể để bản plaintext trong queue/agent. Dùng **attribute allowlist**, sensitive headers suppression, exception sanitization và synthetic negative tests.

### 17.2. Retention của log không bằng retention source

Operational logs có purpose riêng, thời hạn riêng và quyền riêng. Không tự đồng bộ tất cả theo source record khi không cần, nhưng cũng không dùng “security audit” làm lý do giữ raw PII quá thời hạn.

### 17.3. Audit evidence phải đáng tin mà không quá chi tiết

Một event có thể chứng minh **record X được sửa bởi role Y theo policy Z**, không cần ghi số điện thoại cũ/mới. Trong trường hợp cần evidence payload theo nghĩa vụ, sử dụng **secure evidence storage** có owner, scope và disposition riêng.

## 18. Dev, staging, test và analytics: không mặc nhiên dùng production data

Một lỗi phổ biến là lấy bản database production về máy developer hoặc staging để debug, tạo **storage mới không có cùng IAM, encryption, retention hay DLP**.

### 18.1. Thứ tự lựa chọn dữ liệu thử nghiệm

1. **Synthetic fixtures** mô phỏng schema/edge cases nhưng không lấy dữ liệu thật.
2. **Generated pseudonymous test data** với kiểm soát tránh liên kết nếu cần use case thực.
3. **Approved de-identified or redacted dataset** đã được kiểm chứng, có giới hạn tái nhận dạng.
4. **Production data exception** chỉ nếu thật sự cần, với purpose, authority, môi trường tương đương, giới hạn truy cập, retention, masking và deletion plan.

“Đã hash email” không tự làm dữ liệu vô danh; email có entropy thấp và có thể bị thử đoán. Một tập data “anonymized” cần đánh giá khả năng tái nhận dạng theo bối cảnh.

### 18.2. CI artifacts và debug copies

Test logs, crash dumps, screenshots, screenshots trong báo cáo, coverage artifacts, notebooks và container layers có thể lưu PII. Không nhúng raw production credentials vào test YAML, environment snapshots hoặc object fixture. Kiểm thử cần **synthetic values không có giá trị thực**, không khóa/truy cập sản xuất.

### 18.3. Analytics minimization

Warehouse có thể chỉ cần **aggregate, derived status, safe grouping hoặc bounded event**. Không tự copy cả primary DB mỗi đêm khi purpose không đòi. Nếu cần analytical copy, áp **purpose registration, row/column access, export policy, query result cache, lineage và deletion/correction reconciliation**.

## 19. Backup và disaster recovery: dữ liệu phải khôi phục được nhưng không được hồi sinh sai quyền

**Backup là bản copy có mục đích phục hồi**, không phải nơi cất mọi dữ liệu vô thời hạn. Chính sách backup phải đáp ứng đồng thời **khả năng khôi phục khi sự cố** và **hạn chế nội dung, quyền và thời gian tồn tại**.

| Thành phần | Quyết định cần có |
| --- | --- |
| Backup scope | Những asset classes nào thực sự phải phục hồi? |
| Frequency/RPO | Mức mất dữ liệu tối đa chấp nhận theo nghiệp vụ, không tùy tiện |
| Restore time/RTO | Mục tiêu phục hồi được phê duyệt |
| Storage/region | Nơi lưu, residency và nhà cung cấp/processor |
| Encryption | Backup key/domain, managed identity và key versions |
| Access | Ai có quyền tạo, đọc, restore, delete backup? |
| Retention | Backup giữ bao lâu theo business/records requirements? |
| Immutability | Cân bằng anti-ransomware, legal holds và disposition |
| Recovery drill | Thử restore có kiểm tra integrity/authorization |
| Deletion ledger | Cách áp các bản xóa/sửa/label mới sau restore |
| Derived copies | Cache/index/AI output có được backup riêng không? |
| Evidence | Last restore verification, exceptions và dependencies |

### 19.1. RPO và RTO không phải retention

**RPO** là mục tiêu điểm dữ liệu có thể khôi phục; **RTO** là mục tiêu thời gian khôi phục. **Retention** là quyết định dữ liệu/bản backup còn cần giữ đến khi nào. Một hệ thống cần RPO ngắn có thể backup thường xuyên nhưng không nhất thiết giữ tất cả bản mãi.

### 19.2. Restore phải tôn trọng trạng thái hiện hành

Snapshot ngày trước có thể chứa **hồ sơ đã xóa theo yêu cầu hợp lệ, classification cũ hoặc ACL từng bị thu hồi**. Trước khi mở truy cập sau restore, cần chạy **replay/reconcile deletion ledger, access policy, label/current consent or purpose restrictions, data corrections và holds** trong scope thích hợp. Nếu không, backup vô tình hồi sinh dữ liệu bị thu hồi hoặc chia sẻ sai.

### 19.3. Key dependencies

Nếu backup ciphertext cần KEK/version cũ mới giải mã được, hủy key trước khi hết nhu cầu phục hồi có thể làm **mất dữ liệu hợp lệ**. Ngược lại, giữ key cũ không hạn định mở rộng khả năng decrypt. Cần **ciphertext → wrapped DEK → KEK/version → backup chain** được inventory và review trước key retirement.

### 19.4. Backup immutable và yêu cầu xóa

Một số bản sao immutable hoặc offsite có hạn chế xóa từng record ngay. Tổ chức cần **kiến trúc, lịch hết hạn, truy cập hạn chế và restore safeguards** tương thích nghĩa vụ thực tế; không nói “đã xóa hoàn toàn” khi bản trong backup còn theo lịch. Cần phân biệt **ngừng sử dụng, hạn truy cập, xóa theo lịch và verified disposition**.

## 20. Retention: gắn thời hạn với record class, purpose và sự kiện

Mỗi record/copy cần một **retention rule**, không đơn thuần một cột TTL được suy từ nhãn. Rule thường có:

1. **Record class**: ví dụ ticket, shipment contact, evidence file, audit metadata.
2. **Purpose**: lý do còn giữ và những use case được phép.
3. **Anchor/event**: thời điểm bắt đầu tính, ví dụ ticket closed hoặc delivery completed.
4. **Duration hoặc review condition**: theo policy đã duyệt; không tự đặt số ngày pháp lý.
5. **Legal/regulatory/contract basis** nếu áp dụng và được xác minh.
6. **Hold override**: phạm vi và thẩm quyền tạm ngừng disposition.
7. **Action khi hết hạn**: delete, aggregate, de-identify có kiểm chứng, archive hoặc review.
8. **Copies/derivatives**: áp cho source, cache, search, exports, backups/partners theo tính khả thi và nghĩa vụ.
9. **Owner và verification**: ai xác nhận điều kiện và kiểm chứng kết quả.

### 20.1. TTL khác nghiệp vụ hết mục đích

Một cache có TTL 10 phút có thể giúp giảm tồn lưu nhưng không giải quyết source record. Một object retention policy có thể chạy sau một mốc và vẫn còn **noncurrent versions, backups, replicated copies**. TTL là **cơ chế thực thi**, không phải bằng chứng mọi bản đã biến mất.

### 20.2. Không lưu “để biết đâu cần về sau”

“Phục vụ tương lai có thể cần” không phải một purpose đủ cụ thể để nhân bản raw PII. Nếu muốn mở use case mới, cần đánh giá **mục đích, cơ sở xử lý, data minimization, category, người nhận và retention** trước khi tái sử dụng.

### 20.3. Retention được version hóa

Khi policy đổi, cần xác định bản đã lưu áp rule nào, có cần migration và thông báo/approval không. Ghi **policy_id/version/effective_at và decision evidence**, tránh thay một config global rồi coi toàn bộ dữ liệu cũ đã được xử lý đúng.

## 21. Legal hold, incident evidence và preservation có phạm vi

**Legal hold** hoặc một nghĩa vụ bảo tồn hợp lệ có thể tạm ngừng xóa một tập dữ liệu cụ thể, nhưng không biến mọi bản sao/metadata thành dữ liệu phải giữ vĩnh viễn.

| Yếu tố của hold | Câu hỏi |
| --- | --- |
| Holder/authority | Ai quyết định và ai review? |
| Scope | Những asset IDs, tenant, trường, version, time window nào? |
| Reason | Vụ việc/nghĩa vụ gì, reference an toàn nào? |
| Start/end/review | Khi nào bắt đầu, khi nào xem lại hoặc gỡ? |
| Storage compartment | Có cần secure evidence store riêng? |
| Access | Ai có thể đọc, có cần separation of duties? |
| Integrity | Cách kiểm chứng dữ liệu không bị chỉnh sửa trái phép? |
| Copies | Bản sao nào phải giữ và bản nào không cần? |
| Key lifetime | Key cần bảo tồn để giải mã chứng cứ hợp lệ? |
| Release | Khi hold kết thúc, chạy disposition đã bị trì hoãn thế nào? |

### 21.1. Hold không cấp quyền sử dụng mới

Một file bị giữ vì điều tra không tự được phép đem vào analytics hoặc AI. **Purpose limitation, access controls, location và confidentiality** vẫn áp dụng trong giai đoạn preservation.

### 21.2. Tránh giữ cả dataset vì một record

Nếu hệ thống chỉ có khả năng giữ toàn bộ backup/database, phải ghi **kiến trúc và rủi ro/compensating controls**, xem có thể tách chứng cứ, giảm bản sao hoặc thiết kế hold per asset trong tương lai. Không tự tuyên bố retention của mọi record trở nên vô hạn vì có một vụ việc.

### 21.3. Log hold state và kiểm chứng

Các sự kiện **hold applied, reviewed, released** cần audit metadata an toàn, chủ sở hữu và effective time. Một scanner không nên tự xóa tài sản đang có hold hợp lệ chỉ vì TTL đã đến; nhưng cũng không bỏ qua những bản sao không nằm trong hold scope.

## 22. Data accuracy, correction và propagation đến mọi nơi lưu

Một hồ sơ đã lưu có thể sai, cũ hoặc bị cập nhật từ nhiều nguồn. Vòng đời bảo vệ dữ liệu không chỉ xử lý bảo mật mà còn **tính chính xác và khả năng sửa**.

### 22.1. Source of truth và versioning

Chọn một nơi có thẩm quyền cho từng thuộc tính; dùng **effective version, updated_at/valid_from** theo use case, và kiểm tra concurrency. Consumer cache/index phải biết khi nào dữ liệu đã stale. Không cho một data lake tự động ghi đè primary record bằng thông tin suy luận từ AI mà chưa có validation và quyền.

### 22.2. Correction trong hệ thống bất đồng bộ

Khi một số điện thoại được sửa tại nguồn:
- Primary record có **version mới** và lý do/thẩm quyền.
- Các service không cần raw contact có thể giữ **reference** thay vì sửa copy.
- Cache/index phải invalidate hoặc update dựa trên event có phiên bản.
- Exports đã gửi phải đánh giá **recipient correction obligation** trong phạm vi thực tế.
- Backup cũ cần **restore reconciliation**, không nhất thiết mutate ngay bản snapshot immutable.
- Audit không cần ghi nguyên giá trị cũ/mới nếu không có mục đích bắt buộc.

### 22.3. Không đánh đồng integrity cryptographic với accuracy

AEAD tag hoặc checksum có thể xác nhận byte không bị thay đổi ngoài điều kiện mong muốn; nó **không chứng minh địa chỉ, ngày sinh hoặc trạng thái thanh toán là đúng**. Data validation, provenance và thủ tục sửa độc lập vẫn cần thiết.

## 23. Delete, dispose và xóa theo lineage

Khi một purpose chấm dứt, retention deadline đạt và không có hold/ngoại lệ cần thiết, phải xử lý **source và các bản dẫn xuất/bản sao thuộc phạm vi** theo policy. Không coi một câu lệnh DELETE trên primary DB là toàn bộ vòng đời.

### 23.1. Từng trạng thái có nghĩa khác nhau

| State | Ý nghĩa |
| --- | --- |
| **ACTIVE** | Có purpose và quyền xử lý hợp lệ |
| **RESTRICTED/QUARANTINED** | Đang hạn dùng chờ review/policy |
| **RETENTION_DUE** | Đã tới điểm đánh giá disposition |
| **HOLD_ACTIVE** | Chưa được disposition trong hold scope |
| **DELETION_REQUESTED** | Đã nhận yêu cầu hoặc trigger xóa |
| **DELETION_PENDING** | Đang xử lý source/downstream |
| **SOURCE_DISPOSED** | Nguồn đã xử lý, các bản khác có thể còn |
| **DOWNSTREAM_PENDING** | Cache/index/recipient/backup chưa xác minh |
| **DISPOSED_VERIFIED** | Hoàn thành kiểm chứng trong phạm vi xác định |
| **RESIDUAL_COPY_DECLARED** | Có bản còn tồn tại theo nghĩa vụ/giới hạn đã ghi |

**Không báo DISPOSED_VERIFIED khi mới gửi event xóa**, nhận một HTTP 202 hoặc một worker log “scheduled”. Trạng thái cần dựa trên readback/evidence của các hệ thống thuộc phạm vi.

### 23.2. Sơ đồ xóa có điều kiện

~~~mermaid
flowchart TD
    TRIGGER[Retention deadline or valid erasure trigger] --> HOLD{Active scoped hold/obligation?}
    HOLD -->|Yes| REVIEW[Preserve only scoped data, schedule review]
    HOLD -->|No| AUTH[Authorize disposition action]
    AUTH --> FREEZE[Stop new reads/exports and writes as required]
    FREEZE --> PRIMARY[Dispose source data or verified transform]
    PRIMARY --> EVENT[Publish minimal idempotent deletion event]
    EVENT --> CACHE[Cache/index/vector/derived copies]
    EVENT --> EXPORT[Exports/partners/processors]
    EVENT --> BACKUP[Backup/DR lifecycle and restore safeguards]
    CACHE --> RECON[Reconcile evidence and exceptions]
    EXPORT --> RECON
    BACKUP --> RECON
    RECON --> DONE{All required actions verified?}
    DONE -->|Yes| COMPLETE[DISPOSED_VERIFIED with scope]
    DONE -->|No| PENDING[DOWNSTREAM_PENDING/RESIDUAL_COPY_DECLARED]
    PENDING --> RECON
~~~

### 23.3. Deletion events cũng phải được tối thiểu hóa

Một event **RecordDeletionRequested** có thể chỉ cần **safe asset reference, scope, version, event ID và policy reason code**. Không nhúng toàn bộ dữ liệu đang yêu cầu xóa vào message “để consumer biết phải xóa gì”. Consumer phải **authorize và lookup lineage** theo quyền.

### 23.4. Replay và resurrected data

Một Kafka replay, CDC rebuild, restored snapshot hoặc batch chạy lại từ file cũ có thể **tạo lại record đã xóa**. Cần deletion tombstone/ledger hoặc equivalent guard với retention và semantics phù hợp, cùng bài kiểm thử **backfill sau xóa**. Tombstone trong một stream không chứng minh mọi bản vật lý đã biến mất.

## 24. Cryptographic erasure: có ích nhưng cần điều kiện

**Crypto-erasure/crypto-shredding** là cách làm ciphertext không thể giải mã được bằng cách hủy quyền truy cập **key material thiết yếu** trong những điều kiện được kiểm chứng. Nó không tự thay xóa vật lý, nghĩa vụ lưu hay xử lý bản plaintext đã sao.

### 24.1. Điều kiện cần đánh giá

- Key/DEK có **granularity đủ hẹp** cho dữ liệu muốn disposition không?
- Có **wrapped DEK copies, key backup, imported key material và old versions**?
- Có raw/plaintext copies ở **cache, log, recipient device, AI, partner, screenshot hoặc export**?
- Key destroy được nhà cung cấp định nghĩa thế nào: disable, schedule deletion hay actual destroy?
- Dữ liệu khác còn cần phục hồi từ key đó không?
- Có record bị hold hợp lệ không?
- Có audit/approval, recovery plan và bằng chứng phạm vi đã xử lý không?

### 24.2. Ví dụ phản chứng

Một DEK chung bảo vệ 100.000 hồ sơ. Hủy DEK để xóa một hồ sơ sẽ làm mất mọi hồ sơ còn phải giữ, trong khi file CSV của hồ sơ mục tiêu vẫn nằm ở partner. Đây **không phải cách xóa đúng**. Muốn crypto-erasure theo record cần đánh giá thiết kế key scope và mọi bản sao từ đầu, chứ không sửa một field cryptoShredded=true.

### 24.3. Thông báo tiến độ trung thực

Có thể báo “Nguồn và index đã được xóa; backup bản X còn theo lịch được bảo vệ, restore sẽ áp deletion ledger; vendor Y đang chờ xác nhận xóa”. Không tự khẳng định **mọi byte đã biến mất** khi chưa có bằng chứng.

## 25. Data residency, processor và external storage

“Store data” cần xác định **nơi dữ liệu thực sự được lưu và xử lý**, không chỉ vùng của primary DB. CDN, backup, analytics, AI provider, email service và vendor đều có thể tạo bản sao ở vùng khác.

### 25.1. Data placement policy

Đối với mỗi asset/copy, ghi:
- **Region và data center class** trong scope.
- **Cloud account/project/tenant** và người chịu trách nhiệm.
- **Processor/subprocessor** hoặc entity sở hữu bản sao.
- **Approved purpose và categories** được phép tới nơi đó.
- **Transport/security controls**, key custody và quyền.
- **Transfer/retention/deletion/correction mechanisms** theo hợp đồng/luật áp dụng.
- **Logs, backups, DR và metadata locations** nếu khác primary.
- **Evidence source/freshness và exceptions**.

### 25.2. Không suy nghĩa vụ pháp lý từ tên nhãn

Một bản RESTRICTED không tự bắt buộc ở một country cụ thể nếu không có nghĩa vụ áp dụng đã được xác minh. Ngược lại, một bản INTERNAL có thể chịu ràng buộc địa điểm bởi hợp đồng hoặc quy định đặc thù. Privacy/Legal/Compliance xác định điều kiện theo bối cảnh, data owner và Security phối hợp thực thi.

### 25.3. Shared responsibility

Provider có thể mã hóa storage theo cấu hình nền tảng, nhưng **khách hàng vẫn quyết định field nào được gửi, IAM, retention, recipient, key/grant và data export**. Một chứng nhận chung của provider không chứng minh mọi tài sản/tenant/cấu hình của tổ chức đáp ứng policy.

## 26. Storage policy-as-code theo nhãn, purpose và lifecycle

Ví dụ sau là **YAML minh họa cho registry nội bộ**, không phải cú pháp trực tiếp của một KMS/database/cloud. Những tên approved/reviewed biểu thị **reference giả định**, phải có quyết định thật trước khi triển khai.

~~~yaml
policy_id: classification-lifecycle-store-policy-v3
version: 3
state: APPROVED_POLICY
service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Data lifecycle
topic: Store data

governance:
  data_owner_registry: trusted-data-owner-catalog
  classification_registry: verified-effective-labels
  category_registry: approved-data-category-map
  purpose_registry: approved-processing-purposes
  retention_registry: reviewed-record-class-retention
  tenant_registry: trusted-tenant-identity
  legal_hold_registry: authorized-hold-register

defaults:
  no_verified_label: QUARANTINE_AND_REVIEW
  no_approved_purpose: DENY_PERSISTENCE
  no_storage_domain: DENY_PERSISTENCE
  client_claimed_label: IGNORE
  client_claimed_tenant: VERIFY_AGAINST_IDENTITY
  unknown_retention: REVIEW_BEFORE_LONG_TERM_STORE
  policy_service_unavailable: NO_UNAPPROVED_RAW_COPY

record_classes:
  - id: shipment.status
    categories:
      - business_reference
    labels:
      - INTERNAL
      - CONFIDENTIAL
    purpose: delivery_tracking
    storage_domain: approved-shipment-database
    allowed_fields:
      - tenant_ref
      - shipment_ref
      - status
      - status_version
      - event_time
    deny_fields:
      - raw_identity_document
      - payment_secret
      - marketing_profile
    access_policy_ref: shipment-record-action-policy
    retention_rule_ref: shipment-status-record-rule
    derived_copy_rules:
      event: MINIMAL_STATUS_EVENT
      cache: BOUNDED_APPROVED
      search: SAFE_FIELDS_ONLY

  - id: shipment.delivery_contact
    categories:
      - personal_contact
      - delivery_address
    labels:
      - CONFIDENTIAL
      - RESTRICTED
    purpose: active_delivery
    storage_domain: protected-delivery-contact
    allowed_fields_ref: delivery-contact-minimum-fields
    access_policy_ref: assigned-delivery-workload-access
    key_domain_ref: approved-delivery-contact-key-domain
    retention_rule_ref: active-delivery-contact-rule
    prohibit:
      - general_analytics_raw_copy
      - raw_log_payload
      - unapproved_ai_input
      - shared_public_cache

  - id: support.identity_evidence
    categories:
      - identity_document
    labels:
      - RESTRICTED
    purpose: approved_evidence_review
    storage_domain: restricted-evidence-objects
    key_domain_ref: approved-restricted-evidence-key-domain
    access_policy_ref: case_scoped_reviewer_authorization
    retention_rule_ref: evidence-class-retention
    derived_copy_rules:
      ocr: RESTRICTED_WITH_EXPIRY
      preview: SCOPED_CONTROLLED_VIEW
      vector_index: DENY_UNLESS_SEPARATELY_APPROVED
    require:
      - exact_object_version
      - authenticated_upload_intent
      - pre_release_content_review
      - no_public_signed_link

  - id: service.authentication_secret
    categories:
      - authentication_secret
    labels:
      - RESTRICTED
    purpose: workload_authentication
    storage_domain: approved-secret-manager
    prohibit:
      - normal_business_database
      - event_payload
      - browser_response_by_default
      - raw_debug_log

copies:
  registered_copy_required: true
  source_lineage_required: true
  owner_and_purpose_required: true
  backup:
    rule_ref: approved-backup-dr-policy
    require_key_version_dependency_inventory: true
    restore_requires_current_policy_reconciliation: true
  cache:
    require_bounded_ttl: true
    disallow_cross_tenant_raw_reuse: true
  log:
    attribute_allowlist_ref: metadata-only-observability
  ai:
    require_separate_approved_purpose_and_recipient: true
    apply_source_deletion_lineage: true

encryption:
  profile_ref: organization-approved-cryptographic-profile
  require_at_rest_for_nonpublic: true
  require_protected_transit: true
  source_label_to_key_mapping_ref: reviewed-key-domain-policy
  prohibit_dek_plaintext_in_logs: true

lifecycle:
  data_anchor_source: approved_business_event
  retention_set_per_record_class: true
  legal_hold_scoped_override: true
  expiration_outcomes:
    - DISPOSE
    - APPROVED_AGGREGATE
    - ARCHIVE_IF_JUSTIFIED
    - REVIEW_REQUIRED
  deletion:
    require_idempotent_event: true
    downstream_reconciliation: true
    no_claim_of_all_copies_deleted_without_evidence: true

evidence:
  allowed:
    - safe_asset_ref
    - record_class
    - effective_label_version
    - purpose_ref
    - retention_policy_version
    - storage_domain_safe_ref
    - lifecycle_state
    - operation_and_outcome
  prohibited:
    - raw_personal_identifier
    - plaintext_credential
    - plaintext_dek
    - full_sensitive_document
    - unredacted_ai_prompt

review_triggers:
  - new_field_or_data_category
  - new_recipient_or_storage_region
  - classification_or_purpose_change
  - added_cache_index_ai_or_export_path
  - changed_backup_key_or_retention_policy
  - legal_hold_or_erasure_request
  - security_incident_or_restore_event
~~~

### 26.1. Không nhầm policy với thực thi

YAML là **ý định chính sách**. Database, object store, application PEP, KMS, retention scheduler, storage IAM và deletion workers phải **thực thi/verify**. Một giá trị require_at_rest=true không chứng minh mọi object/version cũ đã mã hóa hoặc KMS grant hẹp. Cần adapter và runtime tests.

### 26.2. Chống rule xung đột

Nếu rule chung cho CONFIDENTIAL cho phép BI copy nhưng category identity_document cấm BI, chính sách phải xác định **precedence/deny overrides và authority**. Không chọn rule tiện nhất để đưa dữ liệu vào storage. Một exception chỉ tồn tại khi có **scope, approver, purpose, expiry và evidence** được phê duyệt.

## 27. SQL ví dụ: schema lưu tối thiểu và retention metadata

Ví dụ SQL dưới đây **mang tính minh họa**, theo hướng PostgreSQL-like; không phải migration dùng trực tiếp trong production. Cần xem lại constraint, partitioning, RLS, IAM, transaction và retention semantics theo ứng dụng thực.

~~~sql
-- Một record chỉ giữ các thuộc tính theo purpose delivery tracking.
CREATE TABLE shipment_status (
    tenant_ref        TEXT NOT NULL,
    shipment_ref      TEXT NOT NULL,
    status            TEXT NOT NULL,
    status_version    BIGINT NOT NULL CHECK (status_version > 0),
    event_time        TIMESTAMPTZ NOT NULL,
    effective_label   TEXT NOT NULL,
    label_version     TEXT NOT NULL,
    purpose_ref       TEXT NOT NULL,
    retention_ref     TEXT NOT NULL,
    retention_anchor  TIMESTAMPTZ,
    row_version       BIGINT NOT NULL DEFAULT 1,
    PRIMARY KEY (tenant_ref, shipment_ref)
);

-- Dữ liệu liên hệ có purpose và quyền riêng, không gộp full profile.
CREATE TABLE delivery_contact_ref (
    tenant_ref        TEXT NOT NULL,
    shipment_ref      TEXT NOT NULL,
    contact_safe_ref  TEXT NOT NULL,
    purpose_ref       TEXT NOT NULL,
    access_policy_ref TEXT NOT NULL,
    retention_ref     TEXT NOT NULL,
    effective_label   TEXT NOT NULL,
    label_version     TEXT NOT NULL,
    PRIMARY KEY (tenant_ref, shipment_ref)
);

-- Ledger chỉ giữ safe refs và trạng thái, không nhúng raw payload.
CREATE TABLE lifecycle_action (
    action_ref        TEXT PRIMARY KEY,
    tenant_ref        TEXT NOT NULL,
    asset_safe_ref    TEXT NOT NULL,
    record_class      TEXT NOT NULL,
    action_type       TEXT NOT NULL,
    policy_version    TEXT NOT NULL,
    requested_at      TIMESTAMPTZ NOT NULL,
    outcome           TEXT NOT NULL,
    downstream_state  TEXT NOT NULL
);

-- Query ở application luôn phải có tenant, record và purpose authorization.
-- RLS (nếu dùng) cần cài đặt/kiểm chứng riêng theo phiên làm việc.
SELECT shipment_ref, status, status_version
FROM shipment_status
WHERE tenant_ref = :authorized_tenant_ref
  AND shipment_ref = :authorized_shipment_ref;
~~~

### 27.1. Vì sao bảng không có raw_contact ở shipment_status?

Service theo dõi trạng thái **không cần lưu bản raw liên hệ**; việc liên hệ có thể thực hiện qua contact service với record/task authorization. Thiết kế có thể cần snapshot tối thiểu trong các trường hợp nhất định, nhưng phải nêu purpose và retention riêng.

### 27.2. SQL injection và tenant spoofing

Các placeholder trong ví dụ có nghĩa **bind variables**, không ghép SQL từ input thô. tenant_ref phải lấy từ **trusted identity/relationship**, không tin query parameter. Query mẫu cũng không tự chứng minh authorization; phải có PEP và positive/negative tests.

### 27.3. Retention không thể chỉ bằng một cột

Cột retention_ref/anchor hỗ trợ metadata, nhưng nghiệp vụ phải **resolve rule, check hold, schedule disposition, propagate tới copies, verify outcome**. DELETE rows mà không xử lý index/export/backups chưa hoàn thành mục tiêu.

## 28. Pseudocode: lưu và xử lý dữ liệu theo policy

Đoạn Python-like dưới đây minh họa **policy check trước persistence**, không gọi cloud SDK thật. Các API trừu tượng, chưa đủ cho production nếu thiếu transaction, concurrency, authentication, secret handling và error controls.

~~~python
def decide_storage(actor, incoming, task_ref, services):
    identity = services.identity.require_authenticated(actor)
    task = services.workflow.current_authorized_task(identity, task_ref)
    if task is None:
        return {"decision": "DENY", "reason": "task_scope"}

    record_class = services.schema.resolve_approved_record_class(
        task, incoming.declared_type
    )
    if record_class is None:
        return {"decision": "REVIEW", "reason": "record_class_unknown"}

    purpose = services.purposes.approved_for_task(
        task, record_class, action="store"
    )
    if purpose is None:
        return {"decision": "DENY", "reason": "purpose_missing"}

    label = services.classification.verified_effective_label(
        record_class=record_class,
        source_ref=incoming.trusted_source_ref,
        content_category_signals=incoming.safe_signals,
    )
    if label is None:
        return {"decision": "QUARANTINE", "reason": "label_unverified"}

    asset = services.catalog.resolve_asset_and_tenant(
        identity, task, record_class, incoming
    )
    if not services.authorization.can_store(
        identity, asset, purpose, label
    ):
        return {"decision": "DENY", "reason": "not_authorized"}

    policy = services.storage_policy.active_for(
        record_class, label, asset.category_tags, purpose, asset.tenant
    )
    if policy is None:
        return {"decision": "REVIEW", "reason": "storage_policy_missing"}

    # Field allowlist tạo dữ liệu tối thiểu từ nguồn được xác minh.
    projected = services.schema.project_and_validate(
        incoming, allowed_fields=policy.allowed_fields,
        prohibited_fields=policy.prohibited_fields,
    )
    if projected.invalid or projected.contains_disallowed_fields:
        return {"decision": "DENY", "reason": "schema_or_field_policy"}

    anchor = services.retention.authoritative_anchor(
        asset=asset, record_class=record_class, policy=policy
    )
    if policy.requires_anchor and anchor is None:
        return {"decision": "REVIEW", "reason": "retention_anchor"}

    return {
        "decision": "ALLOW",
        "asset": asset,
        "payload": projected.minimal_payload,
        "label": label,
        "purpose": purpose,
        "retention_policy": policy.retention_rule_ref,
        "retention_anchor": anchor,
        "storage_domain": policy.approved_storage_domain,
        "key_domain": policy.approved_key_domain,
        "policy_version": policy.version,
    }


def store_record(actor, incoming, task_ref, services):
    grant = decide_storage(actor, incoming, task_ref, services)
    if grant["decision"] != "ALLOW":
        services.audit.metadata_only("store_denied", grant)
        return {"status": grant["decision"], "reason": grant["reason"]}

    # Ghi transactional, concurrency control và outbox theo nền tảng thực.
    with services.database.transaction() as tx:
        services.storage.persist_minimal_versioned(
            tx=tx,
            domain=grant["storage_domain"],
            key_domain=grant["key_domain"],
            asset=grant["asset"],
            payload=grant["payload"],
            label_version=grant["label"].version,
            purpose_ref=grant["purpose"].safe_ref,
            retention_rule=grant["retention_policy"],
            anchor=grant["retention_anchor"],
            policy_version=grant["policy_version"],
        )
        services.events.outbox_minimal_ref(
            tx=tx,
            asset_ref=grant["asset"].safe_ref,
            event_type="StorageCommitted",
        )

    services.catalog.register_storage_lineage_metadata_only(grant)
    services.audit.metadata_only("store_committed", grant)
    return {"status": "STORED", "asset_ref": grant["asset"].safe_ref}
~~~

### 28.1. Mã giả còn thiếu những gì?

- Không mô tả hoàn chỉnh **atomic relationship** giữa catalog và DB khi ở hai dịch vụ.
- Chưa xử lý full **schema evolution, retry/idempotency, optimistic locking, lost updates và race với deletion**.
- Chưa trình bày cách vật lý mã hóa payload, nonce/tag, KMS encryption context và buffer plaintext.
- Audit/metadata cần safe refs; không serialize cả grant vì payload vẫn có thể nằm trong đó.
- Event publisher phải không biến outbox thành nơi giữ **raw payload**.
- Với file lớn/streaming, dùng quarantine/upload finalization thay vì một payload trong memory.
- Nếu policy store bị lỗi, phải xử lý fail-safe; **không fallback ghi raw vào local disk hoặc log**.
- Cần phản hồi khi đã ghi thành công nhưng **catalog registration** thất bại: reconcile và không mở truy cập không có metadata.

### 28.2. Pseudocode đọc dữ liệu theo quyền

~~~python
def read_stored_projection(actor, asset_ref, task_ref, fields, services):
    identity = services.identity.require_authenticated(actor)
    asset = services.catalog.resolve_current(asset_ref)
    task = services.workflow.current_authorized_task(identity, task_ref)
    label = services.classification.current_effective_label(asset)

    if not services.authorization.can_read(
        identity, task, asset, label
    ):
        raise PermissionError("Access denied")

    allowed = services.authorization.allowed_fields_for_purpose(
        identity, task, asset, label
    )
    selected = set(fields).intersection(allowed)
    if not selected:
        raise PermissionError("No allowed fields")

    data = services.storage.read_exact_version_projection(
        asset, selected, tenant_scope=identity.tenant_ref
    )
    if not services.authorization.revalidate_before_delivery(
        identity, task, asset, label
    ):
        raise PermissionError("Authorization changed")

    services.audit.metadata_only("read_projection", asset.safe_ref)
    return data
~~~

Ứng dụng không nên dùng một hàm **readFullProfile()** cho mọi màn hình chỉ vì dữ liệu đã được lưu hợp lệ. **Quyền lưu và quyền đọc/chia sẻ là những action độc lập**.

## 29. Threat model: các lỗi phổ biến của Store data

| Nguy cơ | Kịch bản | Kiểm soát |
| --- | --- | --- |
| **Overcollection** | Service nhận full CustomerEntity dù chỉ cần status | Field/purpose allowlist |
| **Shadow storage** | Developer dump production về laptop | Inventory, synthetic tests, endpoint controls |
| **Mixed tenancy** | Cache/index trả row tenant khác | Tenant scoping, RLS/PEP và negative tests |
| **Excessive grants** | BI principal decrypt mọi restricted documents | Key domain, workload isolation, IAM reviews |
| **Unencrypted copy** | Primary DB encrypted nhưng CSV export plaintext | Copy/flow coverage và secure export |
| **Log leakage** | Debug lưu toàn request, token và file | Source-side log minimization |
| **Incorrect retention** | Cùng TTL cho mọi nhãn và record class | Purpose/anchor-based rules |
| **Soft-delete illusion** | deleted_at set nhưng API/export vẫn đọc | State enforcement, physical disposition plan |
| **Restore resurrection** | Snapshot cũ hồi sinh record đã xóa | Deletion ledger & current policy reconciliation |
| **Unknown copy** | OCR/vector/index không có owner | Lineage registration, discovery |
| **Stale data** | Search index giữ địa chỉ cũ | Versioned correction propagation |
| **Dangling references** | Xóa object nhưng row/meta vẫn chỉ vào bản cũ | Referential cleanup và audit |
| **Crypto-shred error** | DEK chung bị hủy khi còn record hợp lệ | Key dependencies, scope & hold review |
| **Wrong region** | DR replica ở nơi chưa được duyệt | Placement policy và discovery |
| **Unauthorized repurposing** | Customer contacts dùng cho training chưa được duyệt | Purpose review, separate derived data controls |
| **SaaS secondary storage** | AI provider giữ prompt/response khác dự định | Recipient contract/config/retention review |
| **Backfill after delete** | ETL replay tái lưu PII | Deletion guards và idempotency |
| **Retention scheduler outage** | Expired objects tích lũy không ai thấy | Monitoring, backlog và re-run |
| **Audit becoming data lake** | Audit lưu raw before/after | Metadata-only evidence |
| **Data corruption** | Update lost version hoặc source sai | Constraints, versioning, provenance |
| **Backup not recoverable** | Key đã hủy hoặc restore identity không có quyền | DR drills và key lifecycle |
| **Public object path** | File RESTRICTED có URL không kiểm soát | Object IAM, no-public defaults, proxy |
| **Staging forever** | Quarantine không có TTL/owner | Session/cleanup policy |
| **Unsanctioned analytics copy** | Warehouse lấy toàn bộ source hàng ngày | Approved dataset projections, lineage |

### 29.1. Rủi ro đáng ưu tiên

Không dùng một checklist áp cùng severity cho mọi trường hợp. **Một raw RESTRICTED evidence bucket public**, một backup mất key khiến không thể khôi phục dữ liệu cần giữ hoặc một lỗi cross-tenant thường cần ưu tiên cao theo threat model; một field INTERNAL ít nhạy cảm có thể có kế hoạch cải thiện khác. Người chịu trách nhiệm quyết định risk acceptance theo policy và nghĩa vụ áp dụng.

## 30. Bộ kiểm thử end-to-end cho lưu trữ tối thiểu và lifecycle

| Test | Tình huống | Kỳ vọng |
| --- | --- | --- |
| Field không có purpose | Gửi marketing_profile tới ShipmentService | DENY hoặc loại theo contract, không lưu raw |
| Client giả tenant | Request lưu vào tenant khác | Trusted identity/relationship ngăn |
| Client giả label PUBLIC | Nguồn có verified RESTRICTED | Dùng effective label và policy bảo vệ |
| Label chưa xác minh | Asset unknown category | REVIEW/QUARANTINE, không lưu bình thường |
| Missing retention policy | Record class mới | Không tự lưu vô hạn |
| Record class sai schema | Nested secret ngoài allowlist | Validation ngăn persistence |
| Raw PII trong log khi DENY | Request bị block trước DB | Negative scan không thấy raw body |
| DB write được nhưng outbox fail | Transaction commit/rollback | Không mất consistency ngoài thiết kế |
| Duplicate event | Consumer nhận cùng event hai lần | Idempotent, không tạo bản sao dư |
| Tenant A đọc cache tenant B | Cache key collisions | DENY/isolation |
| Redis snapshot giữ raw sau TTL | Persistent cache enabled | Lifecycle policy nhận diện bản copy |
| Search index giữ old contact | Source correction | Update/purge theo version |
| RAG chunk ngoài ACL | Agent truy xuất khác tenant | Filter trước model |
| OCR chứa PII trong metadata | File gốc RESTRICTED | Derived label, access và retention đúng |
| Object version cũ | Bucket vừa bật encryption | Kiểm tra actual versions, không auto PASS |
| Signed URL hết hạn | Object vẫn còn | Cleanup policy đánh giá riêng |
| Access grant wildcard | BI service decrypt evidence | Key/IAM review FAIL |
| Key rotation | Object cũ còn old key | Dependency inventory thể hiện đúng |
| Key destruction có hold | Retention chưa hết hoặc hold active | Chặn/REVIEW |
| Retention anchor sai | Dùng created_at thay ticket closed | Policy test FAIL |
| TTL job bị tắt | Expired records không xử lý | Backlog alert |
| Soft delete nhưng GET trả row | deleted_at set | Query/PEP phải chặn |
| Deletion event mất consumer | Search index chưa xóa | PENDING, retry/reconcile |
| Rebuild index từ snapshot cũ | Source đã disposition | Deletion ledger ngăn hồi sinh |
| Backup restore trước erasure | Snapshot chứa deleted record | Apply current state trước serve |
| Backup mất KEK | Restore drill | Fail và incident/change required |
| Finance export sai purpose | Role có DB SELECT | Application policy từ chối |
| Test staging dùng production dump | Copy chưa được duyệt | BLOCK, synthetic default |
| AI prompt lưu raw profile | Provider/prompt observability | DLP/purpose/retention test FAIL |
| Legal hold ngoài scope | Hold một file nhưng giữ cả tenant | Scope review FAIL |
| Unknown location | SaaS replica không có evidence | UNKNOWN/REVIEW, không khẳng định compliant |
| Data subject correction | Contact thay trong source | Downstream propagation/reconciliation |
| Delete proof giả | Worker report success nhưng copy vẫn truy cập | Không DISPOSED_VERIFIED |
| Encryption succeeds but wrong tenant key | Wrapped DEK context mismatch | Fail-safe, không trả plaintext |
| Scanner config inaccessible | Discovery permission denied | UNKNOWN, không coi không có resource |

### 30.1. Positive tests bảo đảm hoạt động hợp lệ

Hệ thống phải lưu và đọc được **bản ghi đúng mục đích, đúng trường, đúng tenant**, hỗ trợ cập nhật đồng thời hợp lệ, phục hồi bản còn phải giữ, bảo đảm outbox eventual delivery và xử lý hold hợp lệ. Không thiết kế một rule **DENY mọi thứ** để tạo ra kết quả kiểm thử bảo mật “đẹp” nhưng phá nghiệp vụ.

### 30.2. Dùng synthetic fixtures

Bài test nên dùng **hồ sơ tổng hợp và tài khoản giả không có giá trị thực**. Với integration tests có dữ liệu đặc biệt, cần scope/approval và cleanup riêng; không chép raw production data vào assertion logs, CI artifacts hoặc snapshot tests.

## 31. Metrics: không đếm bytes nhiều là thành công

| Chỉ số | Cách đo | Điểm cần thận trọng |
| --- | --- | --- |
| **Purpose coverage** | Assets có purpose được duyệt / assets cần | Purpose khai báo chưa chứng minh use đúng |
| **Field minimization coverage** | Record classes có allowlist enforced / classes cần | UI hide không thay server projection |
| **Verified classification coverage** | Assets/copies có label & category được xác minh | Unknown không được tự coi an toàn |
| **Copy amplification** | Physical copies/derived stores trên mỗi logical asset class | Cần phân biệt bản hợp lệ và dư thừa |
| **Sensitive bytes footprint** | Bytes raw thuộc nhãn/category cao theo scope | Không phải ít bytes luôn có rủi ro thấp |
| **Storage encryption coverage** | Verified at-rest instances/versions trên scope | Encryption không thay authorization |
| **Least-privilege conformance** | Grants/roles đã review đạt policy | Có grant hẹp vẫn có bug record authorization |
| **Data location coverage** | Copies có nơi lưu/processor xác định | Shadow copies vẫn có thể chưa khám phá |
| **Retention policy coverage** | Record classes có anchor/action/owner rõ | Chỉ có duration không đủ |
| **Retention overdue backlog** | Assets đến hạn chưa disposition, phân theo age/risk | Hold hợp lệ phải báo riêng |
| **Deletion verification** | Assets có downstream verified / assets yêu cầu | Không lấy event sent làm verified |
| **Derived data orphan rate** | Caches/indexes/exports không có source lineage | Discovery có thể bỏ sót |
| **Restore correctness** | DR drills phục hồi đúng key, label, ACL, deletion | Backup pass không nghĩa permission pass |
| **Key version backlog** | Copies còn phụ thuộc old key ngoài plan | Không hủy key gây mất dữ liệu |
| **Stale correction rate** | Copies chưa nhận version sửa sau deadline | Eventual consistency phải có SLO |
| **Access anomaly** | Read/export trái scope hoặc bất thường được phát hiện | Không tự xem mọi spike là tấn công |
| **Incident evidence privacy** | Logs/audit không raw PII theo policy | Chưa detect không chứng minh sạch |
| **Authorized task completion** | Quy trình đúng hoàn thành với latency/availability phù hợp | Zero data stored có thể làm mất dịch vụ |

### 31.1. Ví dụ copy amplification

Một logical shipment có **1 primary row, 1 read replica, 1 cache entry, 1 search document, 1 event retention copy, 1 backup**. Đó là **6 hiện diện vật lý theo cách đếm minh họa**, chưa tính ảnh, export hay logs. Không có nghĩa phải xóa tất cả replica/backup, nhưng mỗi copy phải có **lý do, owner, access, retention/deletion và evidence**.

### 31.2. Ví dụ retention backlog

Nếu có 1.000 assets đã tới mốc disposition; 800 DISPOSED_VERIFIED, 100 có hold hợp lệ, 70 đang chờ downstream và 30 chưa được xử lý, không nên báo “90% đã xóa” bằng cách cộng hold như đã disposition. Cần báo rõ **800 verified, 100 scoped hold, 70 pending, 30 overdue**; severity và tuổi backlog có thể quan trọng hơn tỷ lệ tổng.

### 31.3. Báo metric cùng phạm vi và thời điểm

Một dashboard “100% encrypted” chỉ có nghĩa nếu scope bao phủ **actual objects/versions, databases/replicas, backups, caches, index, logs và partner copies theo khả năng quan sát**, có evidence còn hiệu lực. Đừng mở rộng claim sang hệ thống chưa kiểm kê.

## 32. Governance, change management và ownership

| Vai trò | Nhiệm vụ |
| --- | --- |
| **Business/Product owner** | Xác định mục đích thực, giá trị/necessity của field |
| **Data owner** | Quyết định loại dữ liệu, người nhận, quyền lưu/chia sẻ |
| **Data steward** | Inventory, quality, provenance, lineage, classification |
| **Privacy/Legal/Records** | Retention/hold/erasure obligations và quyền của chủ thể |
| **Security architect** | Threat model, labels, storage/key/access policy |
| **IAM/KMS owner** | Workload grants, key domain, rotation/recovery |
| **Application team** | Data contracts, authorization và field projection |
| **DBA/Storage team** | Physical storage, indexing, backups, encryption |
| **Data engineering/BI** | Data lake/warehouse, approved datasets, exports |
| **AI/RAG team** | Chunk/index/prompt/memory và derived copies |
| **SRE/DR** | Restore, availability, monitoring, retention jobs |
| **Partner/Processor owner** | Contract, location, recipient scope, deletion |
| **Incident response** | Preservation, investigation và evidence handling |
| **Control assessor/auditor** | Kiểm chứng scope, evidence, deviations và remediation |

### 32.1. Review triggers

Rà soát lại policy khi **thêm field, data category, storage tier, cache/index, CDC consumer, event topic, vendor, AI provider, vùng/region, key domain, retention rule, legal hold, backup architecture hoặc deletion workflow**. Cần kiểm cả schema/data contract và actual runtime configuration.

### 32.2. Exceptions có thời hạn

Một hệ thống legacy có thể không hỗ trợ xóa per record trong snapshot hoặc đang cần migration. Exception phải có **asset scope, reason, severity, approver, owner, compensating controls, expiry/review date và kế hoạch khắc phục**. Nó không biến dữ liệu đang lưu sai thành compliant, và không cho phép tự bỏ nghĩa vụ bắt buộc.

### 32.3. Trạng thái policy và trạng thái rollout khác nhau

Phân biệt **POLICY_APPROVED**, **SCHEMA_DEPLOYED**, **STORAGE_CONTROLS_APPLIED**, **DATA_MIGRATED**, **COPY_RECONCILED** và **LIFECYCLE_VERIFIED**. Không dùng một cờ storePolicyEnabled=true để tuyên bố mọi dữ liệu hiện tại và lịch sử đã được xử lý đúng.

## 33. Case study: lưu toàn bộ hồ sơ khách ở mọi service

**Bối cảnh:** một nền tảng thương mại điện tử có CustomerService, ShipmentService, Support, Billing, Fraud, Analytics, Search/RAG, broker, object storage, APM và backups. Đội phát triển tạo CustomerDTO gồm tên, email, số điện thoại, địa chỉ, ảnh giấy tờ, lịch sử giao dịch và trạng thái xác minh rồi **lưu hoặc publish nguyên DTO** vào hầu hết service vì tiện dùng lại.

Tất cả primary databases đều bật TDE. Tuy nhiên:
- **ShipmentService** lưu raw contact sau khi giao hàng hoàn tất dù chỉ cần status.
- **Analytics** copy toàn bộ CustomerDTO vào warehouse, dùng chung với dataset test.
- **Support** có OCR/text search của ảnh giấy tờ không cùng quyền với source.
- **Broker/DLQ** giữ full payload trong retry và error streams.
- **APM** ghi request/response body của endpoint xử lý profile.
- **Cache** dùng key không gắn tenant và đôi khi trả nhầm record.
- **Export CSV** gửi vendor chứa nhiều trường hơn hợp đồng.
- **Backup** có key versions cũ, chưa chạy restore drill.
- **Deletion API** chỉ soft-delete CustomerService; index và AI summary vẫn tìm được khách.
- **Staging** dùng production dump, chưa rõ owner hoặc ngày xóa.

### 33.1. Bảng chẩn đoán

| Nhóm | Sai lệch từ Store data | Giải pháp |
| --- | --- | --- |
| Data contract | Full CustomerDTO tái sử dụng mọi purpose | DTO/projection chuyên biệt; field allowlists |
| Shipment | Contact không còn cần sau giao | Reference/limited retention, dispose khi trigger |
| Analytics | PII raw ngoài mục đích | Dataset tổng hợp, aggregation thresholds, source-side minimization |
| Support OCR | Derived copy có ACL/key yếu hơn | Classified derivative, case-scoped access |
| Broker/DLQ | Message payload quá rộng | Minimal event refs, topic/consumer controls, bounded DLQ |
| Logs/APM | Raw payload được lưu tự động | Metadata-only allowlist, scrub và xử lý tồn lưu |
| Cache | Cross-tenant data leak | Tenant/subject scope, TTL, no shared raw cache |
| Partner export | Oversharing và bản sao ngoài công ty | Contract-scoped export, recipient/retention |
| Backup/DR | Không biết key/restore semantics | Key dependency inventory và restore drill |
| Soft-delete | Không có downstream deletion | Ledger, idempotent purge và reconciliation |
| Test/staging | Shadow raw production copy | Synthetic fixtures, exception control |
| Encryption | TDE bị coi là đủ bảo vệ | Record authz, field restrictions, key grant review |

### 33.2. Thiết kế lại theo từng bước

1. **Phân nhóm asset:** Customer profile, delivery contact, evidence document, billing evidence, business status, derived analytics.
2. **Xác định owner, purpose và record classes** cho từng nhóm; ghi retention rule/anchor.
3. **Lập field-purpose matrix**; loại fields không cần khỏi các service.
4. **Chọn storage domain** theo nhu cầu consistency, access và risk; tách evidence/secret khỏi pipeline thông thường.
5. **Sửa API/event contracts** để truyền reference/status thay full entity.
6. **Áp classification-aware authorization** theo user/tenant/record/task, không chỉ DB role.
7. **Đối chiếu key/IAM** cho database, object, warehouse, index và backups.
8. **Dọn raw logs**, dùng reason codes và synthetic test.
9. **Đăng ký derived copies** của OCR, preview, vector, cache, export và provider.
10. **Xây retention scheduler và deletion ledger**, thử purge index/cache và xử lý partner.
11. **Định nghĩa backup/restore policy**, không phá key cũ trước khi xác minh dependency.
12. **Migrates/corrects** dữ liệu cũ bằng kế hoạch có version, idempotency và verification.
13. **Đo KPI**, báo UNKNOWN/exceptions và critical gaps, không đơn giản tính tổng GB.
14. **Triển khai theo mức rủi ro**, bảo đảm công việc hợp lệ không bị hỏng.

### 33.3. Một phương án hợp lý không phải không lưu gì

ShipmentService vẫn cần giữ **shipment_ref, status, event_time và một số dữ liệu giao nhận trong thời kỳ thực hiện**. Billing vẫn cần record phục vụ đối soát hợp lệ; backup vẫn cần phục hồi. Mục tiêu là **đủ và đúng**, không cực đoan xóa mọi dữ liệu trước khi có thể hoàn thành nhiệm vụ.

### 33.4. Điều báo cáo được phép kết luận

Có thể khẳng định “đã giảm số field được lưu tại ShipmentService, xử lý bản sao log và index trong scope đã xác minh; những bản backup/partner còn theo lịch hoặc đang chờ xác nhận”. Không khẳng định “đã xóa tất cả dữ liệu khách” nếu còn bản hợp lệ, ngoại lệ hoặc nơi chưa kiểm chứng.

## 34. Bài tập thực hành có đáp án định hướng

### 34.1. Đề bài

Một doanh nghiệp có các tài sản:
- **A:** hồ sơ liên hệ khách, CONFIDENTIAL/personal_contact.
- **B:** ảnh giấy tờ để xác minh khiếu nại, RESTRICTED/identity_document.
- **C:** trạng thái giao hàng, INTERNAL/CONFIDENTIAL theo nội dung thực.
- **D:** log ứng dụng chứa request body có PII.
- **E:** bản tổng hợp doanh thu theo nhóm nhỏ, cần đánh giá khả năng tái nhận dạng.
- **F:** một token truy cập dịch vụ, RESTRICTED/authentication_secret.

Kiến trúc hiện có PostgreSQL cho source, Redis cache, object storage, Kafka topic + DLQ, data warehouse, vector index cho Support AI, nightly backups và staging dùng bản copy production. Không có data catalog thống nhất. Một API chỉ cập nhật deleted_at, nhưng AI index vẫn trả nội dung hồ sơ đã “xóa”; team DR định hủy key cũ vì đã rotate.

**Yêu cầu:**
1. Viết **field-purpose-necessity matrix** cho A–F, chỉ ra field nào không nên lưu.
2. Chọn storage/domain phù hợp, tenant boundaries và key management cho từng record class.
3. Vẽ data map từ primary đến cache, index, broker, warehouse, backup, provider.
4. Thiết kế metadata **owner, label/category, purpose, retention trigger, lineage**.
5. Phân biệt **MUST_STORE, MAY_STORE, PROCESS_EPHEMERALLY, DO_NOT_STORE**.
6. Nêu vì sao **TDE không giải quyết API authorization** hoặc log chứa raw PII.
7. Mô tả một **idempotent deletion workflow** tới search/vector/cache với bằng chứng.
8. Thiết kế chính sách xử lý record có **legal hold** và bản không thuộc hold.
9. Giải thích vì sao **key rotation không đủ để hủy key cũ an toàn**.
10. Viết tối thiểu 15 negative tests về tenant, label, retention, restores, logs và index.
11. Đặt metrics cho **copy amplification, retention backlog, deletion verification, restore correctness**.
12. Lên kế hoạch chuyển staging sang **synthetic fixtures** và xử lý production dump cũ.

### 34.2. Đáp án định hướng

**Câu 1–2:** Customer/Delivery contact lưu ở domain phù hợp mục đích, không copy vào mọi service; B dùng restricted evidence storage có file version/scan và rights; C chỉ cần status/event/version; D phải tránh raw body; E cần phân tích group-size/linkability và category thực trước quyết định; F đi secret manager, không trong log/event/DB thông thường.

**Câu 3–4:** Inventory không chỉ primary DB mà gồm Kafka/DLQ, Redis snapshot, OCR, vector chunks, BI export, backup, provider. Metadata cần purpose, label version, owner, record class, retention anchor và data lineage. Trạng thái UNKNOWN phải được review, không tự coi PUBLIC.

**Câu 5–6:** Lưu khi cần nghiệp vụ hoặc nghĩa vụ, xử lý tạm nếu chỉ cần kết quả, từ chối lưu dữ liệu thừa. TDE bảo vệ byte trên media trong điều kiện nhất định, không ngăn API GET sai tenant hoặc PII trong APM.

**Câu 7–8:** Deletion trigger → kiểm hold → block new use → source disposition → minimal event → cache/index/vector/recipient purge → backup safeguards → reconcile và evidence. Hold chỉ áp **scope có thẩm quyền**, không giữ toàn bộ dataset khi không cần.

**Câu 9:** Key version cũ có thể còn cần cho backup ciphertext; trước destroy phải đánh giá version dependencies, restore drills và hold. Crypto-erasure không xóa bản plaintext đã phát cho recipient.

**Câu 10:** Test spoofed label/tenant, raw nested JSON, DB encryption vs export, stale cache, index leak sau delete, Kafka replay hồi sinh, log body, KMS shared decrypt, restore ACL cũ, wrong retention anchor, hold bypass, orphan copies, scanner UNKNOWN, key destroy trước migration, staging production dump, stale correction và vendor acknowledgment.

**Câu 11–12:** KPI phải dùng mẫu số/scope/time rõ ràng, nêu UNKNOWN, exceptions và risk severity. Ưu tiên synthetic tests; các bản production dump có owner, containment, expiry/disposal và bằng chứng trong phạm vi chính sách.

## 35. Các hiểu lầm thường gặp khi Store data

| Hiểu lầm | Vì sao không đúng | Cách tiếp cận phù hợp |
| --- | --- | --- |
| “Có chỗ lưu rẻ thì cứ giữ toàn bộ.” | Tăng bản sao/rủi ro/retention | Purpose và field necessity |
| “Mọi service nên có full CustomerEntity.” | Data contract vượt nhu cầu | Purpose-specific DTO/reference |
| “Đã mã hóa thì lưu mãi được.” | Retention độc lập encryption | Record class/anchor/hold/disposition |
| “Nhãn RESTRICTED nghĩa giữ lâu hơn.” | Nhãn nói về bảo vệ, không thời hạn | Retention policy riêng |
| “Database primary là tất cả dữ liệu.” | Có log, cache, index, export, backup | Physical copy graph/lineage |
| “Cache tạm không tính là storage.” | Có TTL, snapshot, plaintext copy | Inventory và lifecycle |
| “Vector không đọc được nên vô danh.” | Embedding/metadata có thể liên kết | Classification và ACL |
| “Soft delete nghĩa không còn dữ liệu.” | Row và bản sao vẫn tồn tại | Access block + disposition |
| “DELETE đã chạy là xóa mọi nơi.” | Async consumers, backups, recipients còn | Reconciliation/evidence |
| “TTL link nghĩa object đã xóa.” | URL expiry khác object lifecycle | Storage deletion policy |
| “TDE bảo vệ khỏi mọi API leak.” | Authorized app có thể trả raw | Record/field authorization |
| “KMS grant thay user entitlement.” | KMS không hiểu task/tenant record | Backend PEP |
| “Key đã rotate nên có thể hủy old key.” | Snapshot/object cũ có thể cần | Key dependency và restore drill |
| “Backup encrypted luôn restore được.” | Key/role/version và integrity có thể lỗi | Authorized DR test |
| “Immutable audit được ghi full payload vô hạn.” | Overcollection và rights conflict | Minimal evidence, scoped snapshots |
| “Một legal hold giữ được mọi thứ mãi mãi.” | Hold có scope/time/authority | Scoped preservation và review |
| “Dữ liệu test không cần policy.” | Production dump dễ tạo leak | Synthetic default, approved exception |
| “Data catalog có nghĩa không có shadow data.” | Discovery có thể chưa đầy đủ | Runtime reconciliation |
| “AI output tự có nhãn thấp hơn source.” | Có thể lặp PII/suy luận | Content-based derived classification |
| “Hash email là anonymization.” | Có thể đoán và liên kết | Assess entropy/linkability |
| “Event stream chỉ truyền, không lưu.” | Replay/DLQ/consumer có persistent copies | Minimal message + retention |
| “Đổi label là xong bảo vệ.” | Key grants/cache/index vẫn cũ | Propagation và re-evaluation |
| “Lưu càng ít byte càng bảo mật.” | Một byte secret lộ có thể nguy hiểm | Risk and purpose-aware metrics |
| “Có policy YAML là đã enforce.” | Runtime config/old data vẫn khác | Tests, actual state, evidence |

## 36. Checklist triển khai Store data

- [ ] Mỗi record class có **owner, steward, purpose và business necessity**.
- [ ] Data inventory có **verified label/category**, tenant và safe asset reference.
- [ ] Phân biệt **must store, conditional store, ephemeral process, do-not-store**.
- [ ] Mỗi field có schema/validation, purpose và consumer scope rõ.
- [ ] Không deserialize/serialize full entities khi API/event chỉ cần projection.
- [ ] Không đưa raw identity document/payment secret vào service ngoài purpose.
- [ ] Dùng references thay raw duplicates khi phù hợp, có đánh giá latency/availability.
- [ ] Có data map từ source tới **replica/cache/index/queue/DLQ/AI/log/export/backup/partner**.
- [ ] Chọn storage engine theo consistency/query và confidentiality/retention needs.
- [ ] Storage IAM, DB roles, tenant/row/field authorization và key grants được test.
- [ ] Dữ liệu UNKNOWN không tự nhập kho ít bảo vệ.
- [ ] Mã hóa at-rest/transit theo policy, có bằng chứng actual resource/version.
- [ ] KMS/DEK/KEK/key versions có owner, scope, rotation và recovery.
- [ ] Không log plaintext DEK, credentials hoặc raw customer body.
- [ ] Dữ liệu có integrity, provenance, source-of-truth và update/version semantics.
- [ ] Có ứng dụng PEP kiểm subject/action/resource/purpose trước read/write/export.
- [ ] Transactional writes/outbox không lưu payload thừa, có idempotency.
- [ ] Object uploads vào staging hạn quyền; scan/release đúng object version.
- [ ] Metadata filename/EXIF/PDF layers được xem là có thể nhạy cảm.
- [ ] Cache có TTL, tenant-scoped keys, invalidation và snapshot handling.
- [ ] Search/vector index có ACL, source lineage, deletion/correction propagation.
- [ ] OCR/preview/thumbnail/AI summary có classification và retention riêng.
- [ ] Logs/traces/APM dùng allowlist, có negative tests và retention riêng.
- [ ] Dev/staging dùng synthetic fixtures; raw production copy có exception/cleanup nếu thật cần.
- [ ] Warehouse/BI chỉ lưu dataset được duyệt với mục đích và quyền rõ.
- [ ] Backups có RPO/RTO thích hợp, encryption, key dependency và restore drill.
- [ ] Restore không tự phát lại dữ liệu đã xóa hoặc ACL/label cũ.
- [ ] Retention rule gắn **record class, purpose, trigger/anchor, owner, action và version**.
- [ ] Không suy thời hạn giữ chỉ từ PUBLIC/CONFIDENTIAL/RESTRICTED.
- [ ] Legal hold có authority, asset/version/time scope, review và release workflow.
- [ ] Delete workflow idempotent, có source/derived/copy/recipient reconciliation.
- [ ] Phân biệt source deleted, downstream pending và verified disposition.
- [ ] Có chống replay/backfill hồi sinh record đã xóa.
- [ ] Crypto-erasure chỉ được xem xét khi key/ciphertext/plaintext dependencies đã xác minh.
- [ ] Data residency/regions và processor/recipient được khai báo đúng actual copies.
- [ ] Policy YAML có adapter/enforcement và runtime evidence, không chỉ tài liệu.
- [ ] Test spoofed tenant/label, missing retention, overbroad field, wrong key/grant.
- [ ] Test stale cache/index, wrong purpose, log PII, AI overreach và production dump.
- [ ] Test key rotation, restore old backup, legal hold và expired retention.
- [ ] Metrics đo minimization, copy amplification, backlog, correction và deletion verification.
- [ ] UNKNOWN/exception được báo thật, không tính như đã hoàn thành.
- [ ] Positive tests chứng minh tác vụ hợp lệ vẫn hoạt động và data restore được.
- [ ] Change review kích hoạt khi thêm field, storage, provider, AI, backup hoặc retention rule.
- [ ] Có owner và evidence cho toàn bộ vòng đời, kể cả bản sao bên nhận ngoài tổ chức.

## 37. Tổng kết: Store đúng dữ liệu, đúng nơi, đúng thời hạn

Trong data lifecycle, **Store data không chỉ là tạo trạng thái persisted**. Nó quyết định kiến trúc và trách nhiệm đối với dữ liệu trong nhiều năm hoặc nhiều lần sử dụng: chọn **tập trường cần thiết, storage boundary, tenant/record access, encryption/key custody, integrity, copy lineage, retention, hold và disposition**, với khả năng chứng minh rằng những gì lưu là cần thiết và những gì hết cần đã được xử lý đúng.

Một hệ thống tốt không cố giảm mọi bản sao về 0 nếu backup/replication thật sự cần cho sẵn sàng; nó **giữ có căn cứ, cho đúng chủ thể truy cập, bảo vệ từng bản và biết cách kết thúc vòng đời**. Đặc biệt với dữ liệu cá nhân/nhạy cảm, phải luôn hỏi: “**Nếu một record bị sửa, đổi nhãn, thu hồi quyền hoặc xóa, những bản nào khác phải được cập nhật và ta có bằng chứng nào?**”

**Ghi nhớ:** **Chỉ lưu dữ liệu tối thiểu phục vụ mục đích đã được phép; không lấy mã hóa để biện minh cho lưu quá mức.** Hãy coi **database, object, cache, log, message, AI index, file export, staging, backup và bản đối tác** đều là những nơi lưu cần inventory, quyền, retention và deletion. Store data chỉ được quản trị đầy đủ khi **source, copies và key/restore dependencies** có thể được truy vết, kiểm chứng và xử lý theo chính sách trong suốt vòng đời.

