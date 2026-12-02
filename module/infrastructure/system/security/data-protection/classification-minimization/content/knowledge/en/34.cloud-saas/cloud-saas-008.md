# Cross-region transfer

## Mục tiêu học tập

Sau khi hoàn thành bài học, người học có thể:

- Giải thích **cross-region transfer** (chuyển dữ liệu giữa các vùng triển khai) và phân biệt rõ **cloud region, availability zone, data residency, data localization, cross-border transfer, remote access, cross-region replication và disaster recovery**.
- Xác định khi nào một luồng qua region mới là **hoạt động xử lý/chia sẻ dữ liệu cần kiểm soát**, kể cả khi payload ở trạng thái mã hóa, lưu tạm, được gọi qua API hoặc chỉ xuất hiện trong logs/traces/backup.
- Thiết kế **data inventory, region map và copy graph** để tìm nơi dữ liệu thực sự được xử lý, lưu, cache, truy cập, sao lưu và phục hồi trong Cloud/SaaS.
- Đánh giá **purpose, necessity, data classification, tenant/subject scope, recipient, thời hạn, quốc gia/khu vực xử lý và những yêu cầu tuân thủ phải được cơ quan/bộ phận có thẩm quyền xác nhận** trước khi chuyển.
- Chọn mô hình transfer phù hợp cho **DB replication, object storage, CDN, message queues, analytics, AI inference, SaaS vendors, monitoring và backup/DR**; nhận diện implicit transfers do managed services, support access và subprocessors.
- Áp dụng **least privilege, allowlisted source/destination, scoped workload identity, egress guardrails, encryption in transit/at rest, KMS/key jurisdiction và audit** mà không nhầm những kiểm soát kỹ thuật này với quyền chuyển dữ liệu hợp pháp.
- Hiểu các trade-off giữa **availability/RPO/RTO/latency/cost** và **purpose limitation, residency, access boundaries, retention/deletion**; tránh bật replication toàn bộ chỉ để giải quyết một chức năng nhỏ.
- Thiết kế **policy-as-code, approval workflow, data contract và safe restore/failover runbook**, kể cả xử lý dữ liệu đã xóa hoặc đã bị thay đổi chính sách ở source.
- Kiểm thử bằng **synthetic markers, denied-path tests, region-placement checks, cloud configuration reviews, event/backup reconciliation và downstream evidence**, thay vì chỉ nhìn cấu hình region ở dashboard.
- Vận dụng **sơ đồ Mermaid, SQL, YAML/JSON, mã Java/Spring Boot minh họa, threat model, ma trận kiểm thử, case study, bài tập và checklist** để triển khai phù hợp với quản trị phân loại và tối thiểu hóa dữ liệu.

## 1. Cross-region transfer là gì?

**Cross-region transfer** là quá trình một hệ thống đưa dữ liệu hoặc một biểu diễn của dữ liệu từ **vùng triển khai/xử lý nguồn** sang **vùng khác** để lưu trữ, xử lý, truy vấn, sao chép, chia sẻ, phân tích, giám sát hoặc phục hồi.

Trong cloud, region thường là một tập hợp tài nguyên trong khu vực địa lý do nhà cung cấp xác định. Tuy nhiên **region là khái niệm kỹ thuật/nhà cung cấp**, còn **quốc gia, vùng tài phán, data residency, data localization và nghĩa vụ chuyển dữ liệu xuyên biên giới** là những khái niệm khác. Không được suy luận rằng “cùng cloud provider” đồng nghĩa “không có transfer cần review”.

Ví dụ một ứng dụng thương mại điện tử phục vụ khách ở Region A:

- PostgreSQL vận hành tại **Region A**.
- Bucket ảnh/đơn hàng tại **Region A**.
- Dịch vụ DR sao chép backup sang **Region B**.
- Log agent xuất trace có customer references tới một APM tenant ở **Region C**.
- Support SaaS xử lý tickets tại nơi khác, có thể có nhân viên truy cập từ nhiều quốc gia.
- AI service đặt inference endpoint tại region không trùng nguồn.
- CDN có edge cache ở nhiều vị trí.

Khi đó “database chính nằm tại Region A” **chưa đủ** để kết luận toàn bộ dữ liệu chỉ ở Region A.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, Cross-region transfer liên kết **data classification, data minimization, purpose/recipient governance, masking, retention, deletion, logging, backup và test data**. Mục tiêu không chỉ là truyền an toàn mà còn **không chuyển nhiều dữ liệu hơn mức cần thiết, không tạo bản sao ngoài kiểm soát và không công bố trạng thái tuân thủ thiếu chứng cứ**.

> **Nguyên tắc:** Mọi luồng transfer phải có **mục đích được xác minh, dữ liệu tối thiểu, nguồn–đích rõ ràng, quyền/trách nhiệm, biện pháp bảo vệ, vòng đời và bằng chứng kiểm tra**. Một kết nối TLS thành công hoặc một bucket được mã hóa **không tự chứng minh quyền chuyển dữ liệu sang region đó**.

### 1.1. Transfer bao gồm cả sao chép tạm thời

Một lệnh ETL đọc bảng ở Region A, đẩy tạm sang worker Region B, tổng hợp rồi xóa sau vài giây vẫn là **hoạt động truyền/xử lý dữ liệu tại B** trong đánh giá hệ thống. Không loại khỏi inventory chỉ vì không có bucket lưu dài hạn.

Tương tự một HTTP request tới SaaS, một tracing span chứa URL nhạy cảm hoặc một signed download link được gửi qua region khác có thể tạo data flow cần review.

### 1.2. Transfer có thể chứa những thứ không có tên người

- Order/shipment references liên kết được với khách.
- Pseudonymous IDs hoặc hashed IDs có thể join.
- IP/device identifiers, precise location và usage events.
- Behavioral scores, profile features, model embeddings.
- Full/partial database snapshots, WAL/CDC, object versions.
- Customer support text, logs, traces, metrics có labels nhạy cảm.
- Credentials, signing material hoặc signed URLs.
- Metadata về tenant, account, region, classification và event time.

**Bỏ tên và email** chưa đủ để hạ phân loại nếu output vẫn có thể liên kết chủ thể hoặc chứa thông tin nhạy cảm.

### 1.3. Transfer khác ý định cấu hình

Một ứng dụng đặt `primary_region=A` chưa chứng minh:

- Managed service failover luôn ở A.
- Logging và support SaaS ở A.
- CDN không cache ở nơi khác.
- Backup và restore chỉ ở A.
- Third-party API không xử lý hoặc copy ở region khác.
- Nhân sự/contractor từ quốc gia khác không truy cập.
- Edge routing và DNS không chọn endpoint khác khi lỗi.
- Data processing pipeline không chạy ở location phụ.

Phải kiểm tra **effective placement, actual transfers và quyền đọc/copy**, không chỉ một biến cấu hình.

## 2. Phân biệt region, availability zone, quốc gia và residency

| Khái niệm | Diễn giải | Không tự suy ra |
|---|---|---|
| **Cloud region** | Vùng tài nguyên do nhà cung cấp định nghĩa | Tương đương một đơn vị pháp lý/quốc gia trong mọi dịch vụ |
| **Availability zone (AZ)** | Vùng lỗi tách biệt trong hoặc gắn với một region theo nhà cung cấp | Chuyển AZ luôn là cross-region |
| **Multi-AZ replication** | Sao chép giữa zones của một region | Đủ DR trước thảm họa region-wide |
| **Cross-region replication** | Sao chép giữa region nguồn và đích | Được phép trong mọi loại dữ liệu |
| **Cross-border transfer** | Dòng dữ liệu qua ranh giới quốc gia/vùng tài phán theo khung pháp lý áp dụng | Trùng với cross-region trong mọi trường hợp |
| **Data residency** | Vị trí được dự kiến hoặc cam kết cho lưu trữ/xử lý loại dữ liệu theo phạm vi cụ thể | Không có remote access hoặc backup bên ngoài |
| **Data localization** | Yêu cầu giữ dữ liệu/hoạt động trong một phạm vi địa lý theo quy định cụ thể | Cùng một nghĩa vụ tại mọi quốc gia |
| **Data sovereignty** | Vấn đề quyền tài phán và khả năng chi phối dữ liệu | Chỉ cần chọn một region là giải quyết hết |
| **Control plane** | API/cấu hình/metadata quản trị tài nguyên | Không bao giờ xử lý metadata nhạy cảm ngoài region |
| **Data plane** | Nội dung, luồng đọc/ghi và xử lý dữ liệu | Có cùng residency với control plane |
| **Remote access** | Người/hệ thống từ nơi khác xem/xử lý dữ liệu | Chắc chắn không liên quan vì database không di chuyển |
| **Disaster recovery (DR)** | Phương án khôi phục sau sự cố | Phải có full plaintext copy ở region thứ hai |

### 2.1. Một region có thể nằm trong một quốc gia; nhiều region có thể cùng quốc gia

Không dùng “region A khác region B” để kết luận tự động có **chuyển dữ liệu xuyên biên giới**. Cần mapping từng provider region sang quốc gia/vùng tài phán và xác nhận **địa điểm thực tế của dịch vụ cụ thể**. Hai region khác nhau có thể cùng quốc gia; một managed global service có thể có các thành phần hoặc hoạt động ngoài khu vực đã chọn.

### 2.2. Multi-AZ khác DR cross-region

Multi-AZ giúp xử lý một số lỗi hạ tầng trong vùng, nhưng nếu region gặp sự cố nghiêm trọng, phương án phục hồi có thể cần vùng khác hoặc bản sao offline. Tuy nhiên lựa chọn DR phải tuân **residency/retention/purpose**, không tự hy sinh yêu cầu địa lý chỉ vì muốn nâng khả năng phục hồi.

### 2.3. “At rest in A” khác “processed only in A”

Một SaaS có thể lưu database ở A nhưng support nhân sự ở B, logs lưu ở C hoặc analytics pipeline chạy ở D. Vì vậy mỗi claim phải có scope:

- “Primary customer database at rest in A”.
- “Backups only in A and permitted B”.
- “APM telemetry processed by provider in approved locations”.
- “Remote support access restricted/approved separately”.

Không dùng lời tuyên bố mơ hồ **“all data remains local”** khi chỉ chứng minh primary storage.

### 2.4. Vị trí vận hành không bằng vị trí người truy cập

Một người từ quốc gia khác truy vấn dữ liệu vẫn ở Region A có thể đặt ra **vấn đề transfer/access/processing khác** tùy luật và hợp đồng. Tài liệu kỹ thuật phải ghi nhận **remote support và data visibility**; phân loại pháp lý do chuyên gia có thẩm quyền xác định.

### 2.5. Vùng địa lý không thay authorization

Một developer ở Region A không mặc nhiên được đọc mọi khách ở A; một workload ở Region B được phê duyệt chỉ được truy cập đúng dataset/purpose. **Region là một thuộc tính policy**, không thay tenant/object/subject permissions.

## 3. Những loại hành vi tạo cross-region transfer

| Hành vi | Ví dụ | Điều cần hỏi |
|---|---|---|
| **Replication** | Database replica từ A sang B | Toàn bảng hay selected fields? Sync/async? |
| **Backup copy** | Object snapshot sang DR vault B | Key, retention, immutable, restore restrictions? |
| **API call** | App A gọi vendor endpoint B | Body, headers, logs và vendor processing? |
| **Batch ETL** | Export raw records A vào warehouse B | Mục đích, projection, staging, TTL? |
| **Stream/event bus** | Kafka mirror hoặc CDC tới B | Before-image, DLQ, replay, retention? |
| **Object copy** | S3-like cross-region replication | Versions, tags, object ACL, encryption? |
| **CDN/cache** | Ảnh/trang cá nhân cache edge | Public/private, cache-key/TTL/invalidation? |
| **AI inference** | Prompt hoặc embeddings gửi model ở B | Sensitive content, retention, training use policy? |
| **Observability** | Logs/traces từ A vào SaaS B | PII/credentials có được capture? |
| **Support access** | Nhân sự vendor remote đọc case | Purpose, visibility, JIT, audit? |
| **DNS/failover routing** | Client request chuyển endpoint sang B | Data exposure lúc failover có approved không? |
| **Managed service** | Queue hoặc analytics platform có global control plane | Data plane/control plane, metadata locality? |
| **Data export** | CSV tải từ A rồi upload nơi khác | Recipient/copy/lifecycle? |
| **Staging/test copy** | Khôi phục production backup tại project B | Synthetic first, masking và quyền? |
| **Key/material transfer** | Dùng KMS key replica hoặc key metadata | Key custody, decrypt rights, blast radius? |
| **Error handling** | Retries, DLQ, crash dumps ở B | Có bản raw ngoài purpose không? |

### 3.1. Không chỉ xét đường “thành công”

Khi job thất bại, dữ liệu có thể nằm trong **retries, dead-letter queues, temporary files, transfer logs, exception payload, tracing buffers** hoặc backup của các hệ đó. Cần thiết kế cả luồng lỗi/đảo chiều.

### 3.2. Cross-region cũng có thể là đường đọc ngược

Dù transfer chính A→B, B có thể:

- Đẩy correction về A.
- Sync metadata hoặc aggregated analytics về A.
- Gửi log về global SIEM.
- Replicate lại sang Region C.
- Cấp signed URL cho external recipient.
- Dùng vendor support ở địa điểm khác.

Copy graph cần **nhiều bước và nhiều hướng**, không dừng ở destination đầu tiên.

### 3.3. Một file mã hóa vẫn là dữ liệu cần quản trị

Ciphertext có thể giảm khả năng đọc khi không có key, nhưng nó vẫn là **bản dữ liệu được sao chép**; key policy/metadata, khả năng decrypt, privacy obligations và retention phải được review. Không dùng encryption như lý do bỏ inventory hoặc bỏ các yêu cầu pháp lý áp dụng.

## 4. Data inventory và region/copy graph

### 4.1. Các trường phải quản trị

| Trường | Mục đích | Ví dụ giả lập |
|---|---|---|
| `asset_ref` | Định danh data asset gốc | `orders.customer_delivery` |
| `source_region_ref` | Vùng lưu/xử lý nguồn | `REGION-A` |
| `destination_region_ref` | Vùng đích | `REGION-B` |
| `provider_service_ref` | Managed service/job | `approved-dr-replication` |
| `source_location_country` | Quốc gia đã kiểm chứng của nguồn | `COUNTRY-A` |
| `destination_location_country` | Quốc gia đã kiểm chứng của đích | `COUNTRY-B` |
| `classification_ref` | Mức nhạy cảm | `RESTRICTED` |
| `data_categories` | Contact, transaction, behavior… | `delivery_contact` |
| `tenant_subject_scope` | Đối tượng/tenant trong bản | `MULTI_TENANT` |
| `purpose_ref` | Mục đích được phép | `DR_RECOVERY` |
| `recipient_controller_processor_ref` | Bên nhận/quản trị | `approved-dr-operator` |
| `transfer_method` | Replication/API/ETL/export | `ENCRYPTED_BACKUP_COPY` |
| `field_projection_ref` | Trường dữ liệu thực đi | `shipping-dr-backup-profile` |
| `encryption_key_ref` | Key/decrypt domain | `backup-key-region-b` |
| `storage_retention_ref` | Lịch lưu/xóa | `approved-dr-retention` |
| `legal_contract_review_ref` | Review điều kiện applicable | `transfer-assessment-TEST` |
| `access_policy_ref` | IAM, tenant, role, JIT | `region-b-dr-access-v2` |
| `replay_restore_ref` | Reconciliation khi phục hồi | `deletion-ledger-runbook` |
| `copy_chain_refs` | Downstream destinations | `dr-archive-copy-c` |
| `evidence_state` | Verified/pending/unknown | `CONFIG_VERIFIED` |
| `business_technical_owner` | Trách nhiệm rõ | `logistics/platform` |

Mã, vùng và quốc gia trong bảng **chỉ là placeholder**, không mô tả vị trí thực. Ở dự án thật phải dùng thông tin cấu hình/capability/provider contract đã xác minh, không đoán từ tên bucket.

### 4.2. Vẽ copy graph cho một luồng

```mermaid
flowchart TD
    A[(Order DB - Region A)] -->|Scoped operational reads| B[Shipping API - Region A]
    A -->|Approved encrypted backup| C[(DR Vault - Region B)]
    A -->|Approved event projection| D[Analytics Worker - Region A]
    D -->|Aggregate only| E[(KPI Store - Region B)]
    B -->|Minimal request| F[Carrier SaaS - Processing Locations Review]
    B -->|Safe events only| G[Telemetry Collector]
    G --> H[(APM / SIEM - Location Review)]
    C -->|Case-bound restore| I[Isolated Recovery - Region B]
    I --> J[Deletion, permission and retention reconciliation]
    K[Transfer inventory + approvals] -.-> C
    K -.-> E
    K -.-> F
    K -.-> H
```

**Các cạnh** cần ghi: category/label, purpose, direction, encryption, identity/recipient, retention và evidence. Không được coi sơ đồ có mũi tên là bằng chứng đã kiểm tra runtime transfer.

### 4.3. Phải xác định hidden destinations

Ngoài services chính, inventory cần hỏi:

- Logs có được xuất vào SaaS global endpoints không?
- Tracing SDK có capture headers/query/body không?
- Managed service metadata/control plane xử lý ở đâu?
- Support portal có bản đính kèm chứa raw user data không?
- Backups tự động/tạm/archived vào vault nào?
- Query results có cache/client downloads ở đâu?
- AI provider có giữ prompts/outputs/error traces theo hợp đồng không?
- CDN có cache response cá nhân hoặc signed downloads không?
- DR test có để lại restored database sau khi kết thúc không?
- Vendor có subprocessor hoặc onward transfer nào đã được công bố/đánh giá không?

### 4.4. Dữ liệu nhiều tenant tăng mức ảnh hưởng

Một backup chứa nhiều tenant có thể làm chuyển phạm vi lớn hơn một API request của một tenant. Khi chọn cross-region transfer, tính **blast radius**, không chỉ record count. Nếu nhu cầu chỉ một tenant hoặc một chỉ số, cân nhắc selective replication/projection thay full snapshot theo điều kiện kỹ thuật.

### 4.5. “Unknown region” là một trạng thái, không phải “no transfer”

Nếu nhà cung cấp không công bố/chưa xác minh nơi xử lý hỗ trợ hoặc logs, gắn `LOCATION_UNVERIFIED` và owner/action rõ. Không chuyển unknown thành “local” bằng giả định.

## 5. Data classification và quyết định có được chuyển hay không

### 5.1. Không có danh sách region “an toàn” chung cho mọi dữ liệu

Một policy nên phân biệt **data category, classification, tenant/purpose, recipient và destinations**. Có thể có nhóm dữ liệu công khai, dữ liệu giao dịch nội bộ, sensitive personal data, regulated records hoặc secrets với ràng buộc khác nhau. **Quyền truy cập và vị trí hợp lệ** phải được xác nhận theo tổ chức/pháp luật/hợp đồng, không suy từ một mức nhãn chung.

### 5.2. Decision matrix mẫu

| Input | Destination | Mục đích | Quyết định thiết kế minh họa |
|---|---|---|---|
| Public marketing assets | Approved CDN regions | Phân phối nội dung | Có thể allow theo content/licensing review |
| Aggregated operational KPI | Approved analytics region | BI nội bộ | Allow nếu quality/privacy/recipient review đạt |
| Pseudonymized events | Approved analytics worker | Công cụ đo sản phẩm | Chỉ khi linkability và purpose được review |
| Raw customer contact | New external SaaS region | Phân tích chung chung | Deny/defer tới khi có necessity và approval |
| Multi-tenant DB backup | Unreviewed region | DR | Không tự động allow; review backup scope/keys/legal |
| Production logs with bearer tokens | Any telemetry region | Debug | **Không gửi credential-bearing telemetry** |
| Customer support free text | Global vendor portal | Hỗ trợ | Minimize, restrict recipients, retention/legal review |
| Private signing key material | Cloud worker in new region | Tiện triển khai | Ưu tiên không export key; review KMS/security |
| Synthetic test records | Test region được duyệt | Kiểm thử | Có thể allow nếu thực sự synthetic và copy lifecycle |
| Small-cell analytics report | Public cross-region site | Truyền thông | Privacy release review, không tự cho phép |

Bảng mang tính **định hướng kiểm soát**, không phải quyết định pháp lý hay chính sách đã được phê duyệt tại một công ty cụ thể.

### 5.3. Tối thiểu hóa trước khi transfer

Quy trình đúng:

1. Xác định purpose và consumer.
2. Liệt kê field/row thật sự cần.
3. Loại direct identifiers không cần ngay ở source.
4. Coarsen/mask/aggregate nếu vẫn đủ hữu ích.
5. Phân loại output sau transformation.
6. Xác minh tenant/subject authorization.
7. Kiểm tra destination và recipient.
8. Enforce encryption/IAM/retention/copy controls.
9. Xác minh data thực đi qua wire/sink có đúng schema.
10. Có kế hoạch correction/deletion/expiry.

**Không** export full database trước rồi hứa “sẽ bỏ phone ở warehouse đích” nếu phép tính không cần phone.

### 5.4. Pseudonymization không đồng nghĩa anonymization

Đổi customer email thành `hash(customer_email)` có thể vẫn cho join hoặc tấn công dictionary với email đoán được. Nếu chỉ cần region/week counts, **aggregate trước khi chuyển** tốt hơn việc gửi hash per-customer rồi kỳ vọng bên nhận không tái nhận diện.

### 5.5. Khi chưa quyết định, không fail-open

Một request chuyển restricted data sang region chưa phê duyệt nên có `DEFERRED/REVIEW_REQUIRED/DENIED` chứ không tự transfer. Nếu là outage khẩn cấp, dùng **break-glass/failover procedure có thẩm quyền** với scope và audit, không phải bypass im lặng.

## 6. Purpose, necessity, legal và contractual review

### 6.1. Technical approval khác legal permission

Một architecture board có thể đồng ý về latency, cloud cost, encryption nhưng **không thay được đánh giá điều kiện pháp lý/hợp đồng** khi có transfer dữ liệu cá nhân hoặc regulated data.

Một quyết định cần có hai dòng độc lập:

- **Technical/security authorization:** identity, location, data projection, encryption, privacy controls, retention, DR.
- **Legal/contractual/data governance authorization:** purpose, applicable obligations, vai trò controller/processor, recipients, data location/onward processing và các cơ chế/điều kiện chuyển theo bối cảnh.

Không coi `TLS 1.3` hoặc KMS key do công ty quản lý là “legal basis” tự đủ.

### 6.2. Phân loại theo vùng tài phán, không hardcode luật chung

Một số khu vực áp dụng yêu cầu riêng cho **chuyển dữ liệu cá nhân xuyên quốc gia**, bao gồm các điều kiện đánh giá, cơ chế hợp đồng hoặc bảo đảm bổ sung tùy trường hợp. Tên và điều kiện cụ thể của luật/cơ chế có thể thay đổi. Tài liệu kỹ thuật **không áp một quy tắc phổ quát**; phải lấy bản yêu cầu hiện hành từ privacy/legal team trước production.

### 6.3. Trường hợp cần đặc biệt lưu ý

- Công dân/khách hàng của nhiều quốc gia.
- Children/health/financial/special-category data hoặc dữ liệu có hạn chế riêng.
- Dữ liệu khách hàng B2B theo DPA/contractual location commitments.
- SaaS nhà cung cấp dùng subprocessors.
- Remote vendor support và access từ nhiều nước.
- Managed service tự tạo backup, caching hoặc metadata global.
- Law-enforcement/access jurisdiction risks.
- Onward transfers từ Region B sang C.
- Sự kiện failover hoặc support emergency làm thay đổi địa điểm xử lý.
- Data retention/legal hold và quyền xóa.

### 6.4. “Same country” vẫn cần purpose/access review

Dù A và B cùng quốc gia, transfer vẫn có thể vi phạm purpose limitation, data minimization hoặc access segregation. **Không dùng cross-border logic để bỏ kiểm soát tất cả cross-region trong một nước**.

### 6.5. Transfer impact assessment và bằng chứng

Một mẫu review (nếu framework áp dụng yêu cầu assessment) thường xem:

- Dữ liệu nào/độ nhạy/chủ thể nào?
- Mục đích và tính cần thiết?
- Nguồn, đích, bên nhận và onward transfers?
- Vị trí và quyền tài phán?
- Biện pháp kỹ thuật/bổ sung?
- Khả năng nhà cung cấp truy cập plaintext?
- Access, logging, vendor support, retention, deletion, incident?
- Những điều chưa biết, exception và người phê duyệt?

Đây là **các câu hỏi quản trị thực dụng**, không phải lời khẳng định một mẫu pháp lý áp dụng cho mọi quốc gia.

### 6.6. Không ghi dữ liệu khách hàng vào hồ sơ assessment

Assessment chỉ cần data categories, record counts/ranges, asset refs và policy decisions, không chép raw PII/credentials để “chứng minh” luồng. Evidence có thể là test synthetic, config snapshot, provider/contract docs và audit metadata được hạn quyền.

### 6.7. Consent không tự giải quyết mọi thiếu sót

Dù có consent trong một use case, vẫn cần kiểm tra tính phù hợp của consent/cơ chế xử lý, data minimization, security và lifecycle. Không dùng một checkbox mơ hồ để cho phép toàn bộ raw customer database tới mọi SaaS region.

## 7. Mô hình phân quyền và quyết định transfer

### 7.1. Bốn điều kiện cần tách

1. **Actor/workload có quyền đọc data nguồn?**
2. **Purpose có cho phép sử dụng/nhân bản loại data này?**
3. **Destination/recipient/region có được phê duyệt cho scope này?**
4. **Controls để chuyển và giữ data đáp ứng policy không?**

Chỉ khi cả bốn được xác minh mới nên đánh dấu transfer `AUTHORIZED`. Một principal có `s3:GetObject` không tự có quyền mang object qua region B.

### 7.2. Ví dụ quyết định theo role

| Role | Source read | Approved transfer | Cross-region copy | Delete/retention change |
|---|---|---|---|---|
| Application service | Theo API/tenant | Chỉ endpoint được duyệt | Không tùy ý | Không mặc định |
| Analytics ETL | Approved projection | Aggregate/cohort theo purpose | Có thể tới analytics region allowlist | Không sửa retention nguồn |
| DR backup writer | Đọc cần thiết cho backup | Encrypted backup tới DR vault | Chỉ vault/region được duyệt | Không xóa restore points |
| DR restore operator | Theo approved case | Restore vào isolated zone | Theo runbook | Không tự giảm immutable retention |
| Security auditor | Metadata/transfer logs | Không raw export | Không | Không |
| KMS admin | Quản trị key policies | Không mặc định đọc raw | Không tùy ý | Theo SoD/approval |
| SaaS integration | Scoped API fields | Theo hợp đồng/purpose | Không onward transfer tự quyết | Theo lifecycle/contract |
| Break-glass operator | Theo incident/lease | Hạn scope/time/owner | Chỉ flow khẩn cấp đã review | Không unrestricted |

### 7.3. Least privilege theo chuỗi hành động

Có thể một role **không có quyền “ExportData” trực tiếp** nhưng có quyền tạo snapshot, share snapshot sang account khác, tạo instance restore và cấp SQL admin cho chính mình. Khi đó quyền hiệu dụng vẫn cho đọc/transfer dữ liệu. Phải xây dựng **entitlement graph** từ IAM/cloud API, KMS, storage policy, restore workflow đến plaintext.

### 7.4. Destination identity phải được chứng minh

Không tin giá trị `destination_region="APPROVED"` trong request body nếu caller có thể đặt tùy ý. Resolved destination phải đến từ **registry hoặc provisioning identity được tin cậy**, với account/project/resource IDs, region và owner kiểm chứng.

### 7.5. Policy drift

Khi đổi cloud account, service endpoint, backup job hoặc SaaS integration, permissions/destinations có thể mở rộng. Cần versioned policy, drift detection, change approval và tests. Một allowlist cũ không đủ nếu vendor thêm subprocessor hoặc managed service thay behavior.

## 8. Dữ liệu nào có thể giảm trước khi chuyển?

### 8.1. Projection thay raw tables

Ví dụ để làm KPI giao hàng theo tuần, worker ở Region B chỉ cần:

- `week_start`.
- `region_group` mức thô.
- `delivered_count`.
- `on_time_count`.
- Data version và freshness metadata.

Không cần `recipient_name, phone, full_address, shipment_ref, free_text`. Tốt hơn là **aggregate tại Region A** và chỉ chuyển output đã được privacy review, thay vì mirror raw shipments.

### 8.2. Row and time scope

Nếu tenant A chỉ cần 30 ngày dữ liệu cho một báo cáo, không gửi lịch sử 5 năm của mọi tenant. Scope theo **tenant, row filters, time window, purpose và minimum columns** trước khi export.

### 8.3. Masking ở nguồn có điều kiện

Masking có thể che một phần giá trị nhưng vẫn giữ khả năng liên kết. Với external recipient, cần đánh giá kỹ thuật cụ thể có đủ ngăn nhận diện hay không. Không tự coi việc thay email bằng hash, cắt số điện thoại hay truncate địa chỉ là anonymization.

### 8.4. Structured output hạn trường bất ngờ

Một event transfer schema cần **reject unknown fields**, vì khi source thêm cột mới, generic serializer có thể bắt đầu gửi dữ liệu nhạy cảm mà team downstream không biết. Dùng field allowlist và schema version, test regression.

### 8.5. Transient state cũng phải tối giản

Một temporary ETL table hoặc stream processor state ở Region B có thể giữ raw IDs lâu hơn output. Dùng bounded state, TTL, cleanup/retries, safe logs, encryption và IAM; phân loại intermediate asset riêng.

## 9. Kiến trúc luồng transfer và điểm thực thi policy

```mermaid
flowchart TD
    A[(Classified Source - Region A)] --> B[Trusted source field and row projection]
    B --> C[Transfer authorization decision]
    C --> D{Purpose, class, recipient, region, policy OK?}
    D -->|No| X[Reject / defer / audit metadata]
    D -->|Yes| E[Encrypted transfer through approved endpoint]
    E --> F[Destination identity and schema validation]
    F --> G[(Scoped store - Region B)]
    G --> H[Approved processor / recipient]
    H --> I[Corrections / deletion / retention]
    J[Transfer registry + approvals] --> C
    K[Identity / IAM / KMS / network guardrails] -.-> E
    L[Safe monitoring + verification] -.-> F
    L -.-> H
```

### 9.1. Policy không chỉ nằm ở application

Cloud backup/snapshot replication, managed ETL hoặc vendor integrations có thể chạy **ngoài ứng dụng Spring Boot**. Vì vậy cần đồng thời:

- App/service policy gate cho requests/events.
- Cloud account/organization-level guardrails khi hỗ trợ.
- Storage/network endpoints, IAM và key policy.
- Data contracts và schema validation.
- SaaS vendor configuration/contracts.
- Monitoring/audit và recovery verification.

Một cờ `allowCrossRegion=false` trong service **không chặn** cloud backup service được cấp quyền tạo replica nếu không có cloud-side guardrails tương ứng.

### 9.2. Central transfer registry

Registry phục vụ quyết định có thể chứa:

```yaml
transfer_ref: SHIPPING-KPI-A-TO-B-V2
status: APPROVED_FOR_DEFINED_SCOPE
source_asset_ref: shipping.delivered_events
source_region_ref: REGION-A
destination_asset_ref: analytics.weekly_kpi
destination_region_ref: REGION-B
purpose_ref: P-LOGISTICS-PERFORMANCE
data_projection_ref: weekly_aggregate_v2
classification_ref: INTERNAL_REVIEWED
recipient_ref: approved_analytics_service
tenant_scope: approved_tenant_scope
retention_policy_ref: weekly_kpi_retention
encryption_policy_ref: transport_and_storage_v2
access_policy_ref: region_b_analytics_access
legal_contract_review_ref: reviewed_transfer_scope
schema_version: 2
owner:
  business: logistics
  technical: analytics_platform
  security: data_protection
evidence_state: IMPLEMENTATION_PENDING_TEST
```

Ví dụ không phải cú pháp có sẵn hoặc approval thật. `APPROVED_FOR_DEFINED_SCOPE` chỉ có ý nghĩa khi registry thực sự tích hợp **authorization và review**. Không để client tự tạo một YAML rồi bypass policy.

### 9.3. Luồng phải có source và destination validation

Ở nguồn: verify actor, purpose, data classification, projection, destination identity. Ở đích: verify sender, schema/version, expected classification, payload fields, tenant scope, retention/IAM và processing purpose. Không tin một bên là đủ cho toàn bộ transfer chain.

### 9.4. Quản trị failure states

Dùng trạng thái ví dụ:

```text
REQUESTED
UNDER_REVIEW
APPROVED
DENIED
TRANSFER_IN_PROGRESS
SOURCE_SENT
DESTINATION_ACKNOWLEDGED
DESTINATION_VERIFIED
PARTIAL_OR_FAILED
REVOKED_OR_EXPIRED
CLEANUP_PENDING
CLOSED_WITH_EVIDENCE
```

`SOURCE_SENT` không đồng nghĩa dữ liệu đã được lưu đúng region, và `DESTINATION_ACKNOWLEDGED` chưa chắc chứng minh bản sao được xử lý đúng retention. Không gộp toàn bộ vào HTTP `200`.

## 10. Network transfer, encryption và routing

### 10.1. TLS bảo vệ đường truyền nhưng không quyết định nơi được phép chuyển

TLS/mTLS giúp bảo vệ confidentiality/integrity trong transit và xác thực phía giao tiếp tùy cấu hình, nhưng một kết nối TLS tới **unapproved region** vẫn là transfer ngoài policy. Encryption **không thay** allowlisted destination, purpose/recipient review và retention.

### 10.2. Private links và network restrictions

Tùy cloud/provider, có thể dùng private endpoints, service networking, firewalls, VPN hoặc dedicated links. Các cơ chế này giảm exposure trên network nhưng:

- Không bảo đảm managed service không có global control plane.
- Không tự chặn snapshot copy qua cloud API khác.
- Không chặn data exfil thông qua role được cấp quyền share/export.
- Không thay KMS/decrypt permissions.
- Không thay data classification/approval.

### 10.3. DNS, latency-based routing và failover

Một endpoint global có thể route request sang region B khi Region A quá tải hoặc không sẵn sàng. Nếu request chứa personal data, đó là một **đường transfer cần có trong data map và policy**, không thể coi là việc mạng tự động nằm ngoài governance.

### 10.4. Không dùng IP geolocation như bằng chứng duy nhất

Geo-IP/cảnh báo egress có thể hỗ trợ, nhưng CDN/proxies, provider infrastructure, NAT, anycast và dịch vụ toàn cầu khiến suy location bằng địa chỉ IP **có giới hạn**. Cần kết hợp **resource configuration, provider contract, control-plane logs, destination identity và runtime observations**.

### 10.5. Server-side redirect và SSRF liên quan transfer

Nếu application cho client tự chỉ định outbound destination URL, kẻ tấn công có thể hướng request mang dữ liệu sang endpoint không được phép. Dùng **destination allowlist**, chặn redirects không hợp lệ, DNS/rebinding controls theo hệ thống, phân tách credential scopes và egress policies.

Không để URL đầy đủ có signed tokens xuất vào logging khi request thất bại.

### 10.6. Data transfer cost không là tiêu chí duy nhất

Một luồng replication giảm latency/RTO nhưng có thể tăng:

- Số bản sao personal data.
- Số quyền và keys.
- Chi phí egress/storage.
- Độ phức tạp retention/deletion.
- Risk khi incident hoặc failover.
- Khả năng xử lý ngoài phạm vi hợp đồng.

**Performance và availability phải được cân bằng với minimization và governance**, không được coi “provider hỗ trợ replication” là đủ để bật mặc định.

## 11. Cross-region replication của database

### 11.1. Vì sao database replication nhạy cảm?

Một replica vật lý hoặc logical có thể chứa **nhiều dữ liệu hơn mức thực sự cần ở đích**: toàn bộ tables, historical values, transaction logs, user/session metadata, credentials đã lưu sai và dữ liệu đa tenant. Ngay cả khi read replica chỉ dùng để chạy dashboard, quyền query hoặc restore có thể vượt app-level field/row permissions.

Trước khi bật replication:

- Xác định mục đích: HA, read scaling, analytics hay DR?
- Kiểm tra có thể phục vụ bằng **projection/aggregate** thay full replica không.
- Phân loại và inventory toàn bộ schema, kể cả cột mới tương lai.
- Đánh giá quyền truy cập replica, DB superuser, secrets và backups.
- Chọn region phù hợp policy và quy định áp dụng.
- Kiểm tra encryption/key custody, network/service identity.
- Thiết kế lag, failover, promotion và rollback.
- Xác định retention/deletion propagation và restore reconciliation.

### 11.2. Physical replication và logical replication

| Đặc điểm | Physical replication | Logical replication/CDC |
|---|---|---|
| Đơn vị thường sao chép | Data/WAL blocks hoặc storage-level changes | Row/table/event changes theo cấu hình |
| Khả năng chọn fields | Thường hạn chế | Có thể linh hoạt hơn tùy engine/version/connector |
| Dữ liệu vượt purpose | Replica có thể chứa toàn dataset | Connector có thể phát before-image hoặc cột không cần |
| Identity/permissions | DB/infra và restore roles | Publication/consumer/service accounts |
| Delete propagation | Theo semantics replication | Cần bảo đảm tombstone/delete events |
| Rủi ro khi lag/replay | Stale data và failover | Duplicate/out-of-order/backfill |
| Bằng chứng | Config, access, replication health, restore tests | Schema/payload tests, consumer acks, sink verification |

**Không áp giả định** mọi logical CDC connector hỗ trợ field projection/row filter hoặc mọi physical replica có cùng quyền bảo vệ với primary. Cần xác minh engine/version/managed service thực.

### 11.3. Active-passive và active-active

- **Active-passive:** region đích chủ yếu giữ replica/failover, giảm số write paths nhưng vẫn là bản sao dữ liệu nhạy cảm.
- **Active-active:** nhiều regions đọc/ghi, tăng độ phức tạp routing, đồng bộ, conflict resolution, authorization, deletion và consistency.
- **Read replica:** có thể phục vụ truy vấn ở region khác, tạo access/read/export pathway riêng dù không ghi.

Active-active có thể tạo sự khác biệt về **record version, consent/hold state, deleted flags và data ownership**. Không thiết kế “last write wins” cho mọi trường khi có dữ liệu quyền hoặc lệnh xóa có ý nghĩa pháp lý; cần domain conflict policies và audit.

### 11.4. Cross-region read replicas không thay data minimization

Nếu dashboard chỉ cần KPI, cân nhắc source aggregation rồi chuyển count/rate sau privacy review. Một full customer replica ở B có thể mở đường để analyst truy vấn raw contact và hoàn toàn không cần cho mục tiêu dashboard.

### 11.5. CDC và before-image

Một event `CustomerUpdated` có thể chứa full old/new row hoặc các trường nhạy cảm. Nếu downstream chỉ cần `customer_status_changed`, không nên chuyển full phone/address. Kiểm tra connector:

- Snapshot/bootstrap behavior.
- Publication/table/column filters.
- Before-image và key configuration.
- DDL/schema drift.
- Topic partitioning/ACL.
- DLQ/retry/backfill.
- Delete/tombstone semantics.
- Log and trace capture.
- Retention ở source/broker/consumer.

### 11.6. Example: vùng A tính view giảm dữ liệu

```sql
-- Minh họa PostgreSQL: mục tiêu là projection có field tối thiểu.
-- Không giả định đây là policy enforce được với mọi CDC connector.
CREATE VIEW analytics_shipping_projection AS
SELECT
    tenant_ref,
    shipment_ref,
    region_group,
    event_time,
    delivery_status
FROM shipment_events;
```

View chỉ giảm cột so với source giả định; `shipment_ref` và `tenant_ref` vẫn có thể là linked identifiers, nên **không mặc định VIEW public hoặc anonymous**. Worker/connector phải dùng quyền chỉ đọc view và không tự có SELECT trên bảng nguồn ngoài scope; với các hệ logical replication cần xác minh cách connector thực đọc table/view.

### 11.7. Propagation của DELETE và correction

Sau khi source xóa record hợp lệ, region B có thể còn:

- Replica lag hoặc suspended.
- Materialized analytics table không xử lý delete.
- CDC topic giữ old before-image.
- Search index/feature store đã tạo copy.
- Snapshot backup/DR.
- File export cho vendor.

Thiết kế **versioned deletion/correction events, reconciliation và target evidence**, không chỉ nhìn source delete thành công.

## 12. Object storage, bucket replication và bản sao tệp

### 12.1. Những gì thường bị bỏ sót

Object storage có thể gồm:

- Current objects và **previous versions**.
- Multipart uploads/temp objects.
- Replication queues và failed replication events.
- Lifecycle tiers/archive.
- Object metadata/tags chứa IDs.
- Pre-signed URLs và downloaded copies.
- Cross-account shares.
- Event notifications.
- Application logs/access logs.
- Snapshots/copies do backup tools tạo.

Một lệnh xóa object key ở A không tự chứng minh object versions/copies ở B đã biến mất.

### 12.2. Replication policy theo label/namespace

Nếu một bucket lưu cả public images và sensitive documents, bật replication toàn bucket có thể chuyển dữ liệu nhạy cảm ngoài mục đích. Nên xem xét:

- Phân vùng namespace/bucket theo data classification/purpose.
- Resource tags hoặc metadata đáng tin.
- Filter prefix/object tags khi provider hỗ trợ và semantics phù hợp.
- Explicit allowlist destinations.
- IAM role chỉ replicate đúng scope.
- Encryption/KMS key ở destination.
- Retention/version/lifecycle policy riêng.
- Audit và drift checks.

**Tag** không đủ nếu writer có thể tự gắn `public=true` để bypass; authorization phải dựa identity/policy registry và validation đáng tin.

### 12.3. Encryption không đồng nhất giữa regions

Một object có thể được re-encrypt bằng key của Region B, hoặc dùng key replica/managed key semantics tùy provider. Review:

- Key ownership và policy.
- Key grants của replication identity.
- Decrypt grants của destination readers.
- Key rotation và restore availability.
- Key deletion/disable impact.
- Logs/audit của key usage.
- Key material/backup custody.

Không sao chép key material sang region khác theo cách tùy tiện chỉ để giải quyết lỗi chuyển dữ liệu.

### 12.4. Object metadata vẫn có thể nhạy cảm

Một object key `customer-name/medical-result.pdf` là metadata có thể tiết lộ nội dung ngay cả khi file encrypted. Dùng opaque object refs và hạn catalog/list permissions. Replication cũng có thể copy metadata/ACL/tags ngoài body.

### 12.5. Signed URLs

Signed URL là một bearer capability trong khoảng hiệu lực. Nếu URL được tạo ở A rồi ghi vào log hoặc chia sẻ tới hệ ở B, quyền download có thể vượt vùng dự kiến. Không log full URL; giới hạn TTL/scope, kiểm tra recipient, revoke/expiry limitations và lưu evidence metadata.

### 12.6. Xóa tệp ở source và destination

Khi data deletion/retention trigger:

1. Xác định object refs, versions, replicas và consumers.
2. Kiểm tra legal hold/immutability và approved policy.
3. Áp source deletion/correction đúng scope.
4. Gửi downstream deletion/lifecycle request.
5. Xác minh outcomes hoặc ghi `PENDING/UNVERIFIED`.
6. Đánh giá signed/downloaded copies ngoài hệ.
7. Xử lý restore reconciliation trước khi phục vụ bản snapshot cũ.

Không khẳng định mọi storage provider xử lý xóa replication giống nhau; verify semantics/versioning thực tế.

## 13. Event brokers, streams và cross-region queues

### 13.1. Một message có thể là một bản dữ liệu cá nhân

Event như `OrderCreated` có thể mang raw shipping address, phone, user notes hoặc payment metadata. Nếu mirror cả topic sang Region B, dữ liệu được chia sẻ tới mọi authorized consumer ở B, kể cả mục đích không cần raw contact.

Đề xuất **event contracts per purpose**:

```json
{
  "event_type": "shipment_status_changed",
  "schema_version": 2,
  "event_ref": "EVT-TEST-901",
  "tenant_ref": "TENANT-TEST-A",
  "shipment_ref": "SHIP-TEST-019",
  "region_group": "APPROVED-AREA",
  "status": "DELIVERED",
  "event_time": "2026-11-30T08:00:00Z"
}
```

Đây chỉ là event giả lập; `shipment_ref` vẫn có thể là linked identifier. Không copy receiver phone/full address nếu consumer ở B chỉ cần status.

### 13.2. Kafka mirroring và topic-level scope

Nếu một topic chung chứa nhiều event types/PII classes, cấu hình mirror ở cấp topic có thể chuyển cả những messages không được phép. Thiết kế một **minimized export topic** hoặc processor ở A dùng schema allowlist, thay vì mirror raw topic toàn bộ khi mục đích nhỏ.

### 13.3. At-least-once và out-of-order

Trong cross-region propagation, network lag/retry có thể gây duplicate/out-of-order. Consumer cần idempotency key, event version và monotonic update rules; **DELETE v5 đến trước UPDATE v4** không được khiến record đã xóa hồi sinh.

### 13.4. DLQ, retry và state store

Failed messages có thể được giữ tại B trong DLQ với retention dài hơn topic chính. Stream state/changelog cũng có bản sao. Inventory và authorization phải áp với **payload, headers, retry, DLQ, checkpoints, audit và backups**.

### 13.5. Data residency của metadata

Topic names, keys, partition keys, headers và offset metadata có thể chứa IDs hoặc categories. Không dùng email/phone làm Kafka key hay routing label. Vì keys có thể được replicate hoặc log độc lập với payload.

### 13.6. Event filtering không thay downstream policy

Ngay cả event đã được lọc, consumer ở B có thể join `shipment_ref` với bảng khác để tái nhận diện. Cần output classification, recipient restrictions và TTL theo purpose. Có thể giảm linkage bằng aggregates hoặc purpose-specific opaque identifiers nếu phù hợp.

### 13.7. Replay và backfill là transfer mới

Khi tạo consumer mới ở Region B, backfill từ earliest offset có thể chuyển dữ liệu cũ ngoài retention/purpose hiện tại. Mỗi backfill cần scope/version, authorization, expected volume và deletion/correction state, không coi là “chạy lại pipeline cũ” tự an toàn.

## 14. CDN, edge caching và content distribution

### 14.1. CDN là luồng transfer/copy

CDN có thể cache responses tại nhiều edge locations. Việc bật caching cho public static assets thường khác rất nhiều với caching **user-specific pages, API responses, medical documents, signed downloads hoặc order history**.

Đánh giá:

- Cacheability: public/private/no-store theo response type.
- Cache key: auth/tenant/user/token ảnh hưởng thế nào?
- Origin region và edge locations.
- Cache invalidation/TTL.
- Signed URL/cookie secrets.
- Request logs và geo metadata.
- WAF/bot management provider processing.
- Provider support/analytics/archives.

### 14.2. HTTP Cache-Control không thay residency review

`Cache-Control: private, no-store` có thể giảm caching tại intermediaries theo semantics HTTP/client, nhưng không tự chứng minh **mọi edge/router/logging layer không xử lý request** hay data chưa chuyển qua vùng khác. Cần đánh giá provider features và actual configuration.

### 14.3. Không đặt PII vào URL path/query

Một `/user/john.doe@example.com/invoice` có thể lộ email qua edge/cache/access logs và billing analytics. Dùng opaque refs và auth; path/query cũng phải tối thiểu hóa. Không log signed URLs.

### 14.4. Personalized responses cần origin kiểm soát

Nếu phải phân phối nội dung người dùng, tránh cache shared theo URL chung. Kiểm tra cache keys, Vary semantics, auth cookies, tenant scopes và purging khi subject data deletion. **Cache hit ở edge** không được bỏ qua authorization hoặc làm lộ tenant khác.

### 14.5. Geo restrictions không phải bằng chứng xử lý tại chỗ

Cấu hình “chỉ phục vụ user ở nước A” không tự đảm bảo data processing/edge logs ở A, và location theo IP không hoàn hảo. Phải biết **actual provider cache/edge/data planes và hợp đồng địa điểm**.

## 15. Backups, DR và chuyển vùng khi thảm họa

### 15.1. DR tạo nhu cầu chính đáng nhưng cần scope

Một tổ chức có thể cần bản sao ở region khác để phục hồi khi region nguồn gặp sự cố. Tuy nhiên một backup toàn cluster có thể chứa dữ liệu các tenants/purpose không được phép chuyển. Các lựa chọn thiết kế:

- Approved **multi-AZ** và same-country region nếu đáp ứng recovery needs.
- Cross-region encrypted backup trong phạm vi đã review.
- Segmented backups theo asset/tenant/data class.
- Minimal recovery state thay full production data nếu đủ.
- Offline/isolated copy phù hợp điều kiện.
- Synthetic-only DR testing cho một số workflow.
- Restore projection/filtered records khi business case cho phép.

**Không có một lựa chọn tốt nhất cho mọi tổ chức**; cần RPO/RTO, legal/privacy requirements, cloud capabilities, chi phí và threat model.

### 15.2. Backup reader vs restore operator

- Writer tạo/ghi backup không mặc định được tải/decrypt/xóa.
- Restore operator cần approved case và destination hạn chế.
- KMS/key admin không tự có quyền raw data.
- Lifecycle cleanup được xóa theo retention, không tự hủy immutable points.
- Auditor xem metadata/evidence, không cần full snapshot.

Tách quyền là quan trọng vì **Restore + quyền tạo admin DB đích có thể thành quyền đọc toàn bộ plaintext**.

### 15.3. Isolated restore

```mermaid
flowchart TD
    A[(Approved backup - Region B)] --> B[Verified DR case + scoped identity]
    B --> C[Restore to isolated recovery zone]
    C --> D[Integrity, key and version checks]
    D --> E[Load trusted deletion/correction ledger]
    E --> F[Reconcile access and secrets]
    F --> G{Release criteria met?}
    G -->|No| H[Keep isolated / remediate]
    G -->|Yes| I[Approved service promotion]
    I --> J[Revoke grants + cleanup + audit]
```

### 15.4. Restore có thể hồi sinh dữ liệu đã xóa

Snapshot tại `T0` chứa customer phone; tại `T1` source delete hợp lệ; DR restore tại `T2` có thể phục hồi phone cũ nếu không áp deletion ledger/retention/correction. Cần **isolated restore và reconciliation trước khi phục vụ**.

### 15.5. Failover khi Region B chưa được phê duyệt

Một global traffic manager có thể auto failover A→B. Nếu B không nằm trong allowed destinations, phải có policy rõ:

- Deny/restrict sensitive flows và duy trì safe degraded service.
- Hoặc approved emergency process nếu khung áp dụng cho phép.
- Record actor/case, timeframe, data scope, recipient, controls và rollback.
- Reconcile copies và permissions sau incident.
- Không im lặng “bật full failover cho mọi tenants” khi residency constraints chưa được xử lý.

### 15.6. RPO/RTO và privacy không cùng một trục

RPO/RTO đánh giá mức mất dữ liệu/thời gian phục hồi mục tiêu, **không chứng minh quyền chuyển vùng, confidentiality hoặc retention**. Phải kiểm thử cả recovery availability lẫn data-governance release. Một phương án có RTO tốt nhưng chuyển raw contact tới unreviewed region vẫn có vấn đề.

### 15.7. DR drills tạo bản sao mới

Restore drill production snapshot sang B có thể tạo database plaintext, temp volumes, logs, keys và debug exports. Cần approvals, isolated zone, synthetic fixtures khi đủ, TTL cleanup và review quyền đọc. Không xem DR test là miễn trừ data minimization.

## 16. SaaS providers, subprocessors và support access

### 16.1. SaaS residency là sản phẩm của phạm vi cam kết

Khi một SaaS quảng bá “data stored in region A”, phải phân biệt:

- Primary application data.
- Attachments, search indexes, logs/traces, backups.
- Security/abuse detection.
- Support tickets và admin access.
- Analytics/telemetry.
- Subprocessors và onward transfers.
- Training/inference hoặc product improvement, nếu có.
- Metadata/control plane.
- Incident recovery locations.

Không suy một claim trên brochure bao phủ mọi loại dữ liệu hoặc mọi API. Cần **tài liệu/hợp đồng và cấu hình theo tenant/tier/service/version**.

### 16.2. Một checklist dành cho vendor

| Câu hỏi | Bằng chứng cần tìm | Tránh kết luận |
|---|---|---|
| Nơi lưu primary data? | DPA/service region setting | Mọi log cũng ở đó |
| Backup locations? | Backup/DR disclosure | Không có bản sao |
| Remote support access? | Role/JIT/case logs | Nhân sự không thể đọc |
| Subprocessor chain? | Current vendor disclosure/review | Không onward transfers |
| Payload retention? | Product-specific policy | API call không để lại gì |
| AI training/product improvement? | Terms/config/contract applicable | Dữ liệu chắc chắn không được tái sử dụng |
| Export/download mechanisms? | IAM/API/signed URL settings | Revoke role xóa file đã tải |
| Deletion workflows? | Requests/evidence, copy scope | Hot delete là toàn bộ |
| Encryption/key custody? | Technical security docs | Vendor không thể tiếp cận plaintext |
| Breach/incident process? | Incident terms/runbook | Mọi rủi ro đã được chuyển giao |

### 16.3. Support agent ở vị trí khác

Remote support có thể truy cập dữ liệu trong region nguồn mà không chuyển file lưu dài hạn, nhưng **dữ liệu đã được xem/xử lý từ nơi khác**. Data governance cần xác định có phải cross-border transfer theo quy định/hợp đồng áp dụng không; security cần giới hạn screen/session access, redaction, case-based permissions và audit.

### 16.4. Chỉ gửi field cần cho SaaS

Một carrier chỉ cần tên, số liên hệ và địa chỉ giao trong scope một vận đơn; không cần full order history, notes nhạy cảm, payment records hoặc danh sách khách toàn tenant. Tạo purpose-specific DTO, row filter và retention. Nếu có trường không cần thì **đừng gửi rồi yêu cầu vendor bỏ qua**.

### 16.5. Service integration permission

Một OAuth app hoặc API token cấp quyền `read_all_records` cho SaaS connector có thể vượt nhu cầu. Cần scoped API permissions, workload identity, JIT nếu phù hợp, rotate/revoke và kiểm thử export. Cả **tokens/credentials** không được log khi gọi vendor.

### 16.6. Onward transfer

Provider tại B có thể dùng subprocessor ở C. Phải biết **đường dữ liệu và trách nhiệm**. Đổi vendor hoặc subprocessor là review trigger, không giả định approval cho B tự bao hàm tất cả C/D tương lai.

### 16.7. Offboarding

Khi ngừng dùng SaaS, kiểm tra:

- Dừng new data transfer.
- Revoke application grants/tokens.
- Inventory copies, exports, backups và support artifacts.
- Data deletion/retention evidence từ bên nhận.
- Khả năng khôi phục dữ liệu cần thiết trước đóng tài khoản.
- Audit record và remaining unknowns.

Không báo mọi bản sao đã xóa chỉ vì đã disable integration.

## 17. Analytics/AI và transfer dữ liệu cho mô hình

### 17.1. AI inference là processing location cần review

Một ứng dụng ở Region A gửi prompt, ảnh, audio, embeddings hoặc context của khách tới model endpoint ở Region B là một data flow. **Tên vùng của gateway/app không đủ** để xác nhận nơi model xử lý, logging/training/abuse-monitoring/retention của provider.

### 17.2. Phân loại input trước gọi AI

| Input | Rủi ro | Thiết kế ưu tiên |
|---|---|---|
| KPI aggregate đủ điều kiện release | Small groups, inference | Reviewed aggregation/coarsening |
| Customer support case text | PII/free text, secrets | Minimize/redact before provider, approved purpose |
| Full CRM export | Overcollection, many subjects | Tránh; chỉ dùng fields và cases cụ thể |
| API secret/authorization header | Credential disclosure | Không gửi vào prompt/context |
| Images/audio | Biometric/sensitive inference có thể có | Review media categories và model region |
| Embeddings/vector records | Linkability/inversion tùy context | Classify derived assets, access/retention |
| Per-subject feature table | Profiling | Feature-level purpose/IAM/legal review |
| Synthetic test fixture | Ít rủi ro hơn nếu thật synthetic | Dùng cho integration tests mặc định |

### 17.3. Model response cũng là data asset

Một summary hoặc embedding model tạo ra có thể tiết lộ thuộc tính hoặc thông tin của nguồn. Nó có thể được lưu ở app, APM, logs, cache, feature store, prompt history hoặc vendor. Cần output classification, retention, destination và deletion/correction processing.

### 17.4. RAG và vector database

Một pipeline RAG có thể copy tài liệu nguồn vào chunks và embeddings ở region mới. Chuỗi dữ liệu cần inventory:

```text
Source documents Region A
 → chunking/extraction
 → embeddings service Region ?
 → vector store Region B
 → retrieved context to model Region ?
 → answer/logging/cache Region ?
```

Phải xét **chunk text, metadata, embeddings, query prompts, retrieved passages và output**, không chỉ vector storage region.

### 17.5. Không tin LLM làm privacy gateway cuối cùng

Gửi raw PII tới model rồi prompt “đừng tiết lộ” không thay **source-side field minimization, authorization, contract/provider review và output controls**. Nếu model không được phép xử lý dữ liệu ở region đó, phải chặn **trước request**.

### 17.6. Regional model availability vs data policy

Một model chỉ có ở region khác không tự cho phép chuyển restricted data. Các lựa chọn cần đánh giá:

- Model/feature tương đương tại region được duyệt.
- Chỉ gửi aggregate/synthetic/less sensitive content.
- Local inference hoặc processing ở source region.
- Use-case redesign.
- Approved exception với controls và legal review, nếu hợp lệ.

Không giả định đổi model version không làm thay data processing terms.

### 17.7. AI prompts trong logs và monitoring

Tracing có thể ghi prompt/response, HTTP headers hoặc customer data vào provider APM. Phải đặt telemetry minimization riêng; không log full payload hay credentials chỉ vì cần debug model non-determinism.

## 18. Logging, telemetry và “bản sao ngoài vùng” vô tình

### 18.1. Observability thường xuyên vượt khỏi application data plane

Các nguồn:

- Reverse proxy access logs chứa full query.
- Application logs in DTO/entity.
- HTTP client debug log chứa request body/headers.
- OpenTelemetry spans ghi `url.full`, exceptions hoặc prompt.
- Metrics labels chứa user/customer identifiers.
- CI/CD job logs khi deploy/backup.
- SIEM agent buffers, retries, DLQ.
- Vendor APM và incident tickets.
- Log archive/backups ở region khác.

Nếu primary DB ở A nhưng SIEM ở B nhận raw contact/token, cross-region transfer đã xảy ra qua **telemetry**.

### 18.2. Credential không được log ở bất kỳ region nào

Password, access/refresh tokens, API keys, cookies, signed URLs và private keys là thông tin có thể cấp quyền. Không gửi đến SIEM/B dù nó có residency approval. Dùng **structured allowlisted events** như event type, safe reason, opaque request ref, status và timing.

### 18.3. Safe event mẫu

```json
{
  "event_type": "cross_region_transfer_attempt",
  "event_version": 2,
  "transfer_ref": "SHIPPING-KPI-A-TO-B-V2",
  "actor_role": "approved_analytics_worker",
  "source_region_ref": "REGION-A",
  "destination_region_ref": "REGION-B",
  "data_class_ref": "INTERNAL_REVIEWED",
  "purpose_ref": "P-LOGISTICS-PERFORMANCE",
  "policy_version": 2,
  "decision": "ALLOW",
  "operation_outcome": "DESTINATION_ACK_PENDING",
  "request_ref": "REQ-TEST-803"
}
```

Không chứa raw payload, customer names, secret, full signed URLs hoặc customer-level group keys. Ngay metadata về tenant/region/asset có thể nhạy cảm trong một số context nên audit store vẫn cần IAM/retention.

### 18.4. Không dùng data plane log để chứng minh residency

Sự vắng mặt của transfer events không chứng minh không có transfer: một service có thể không được instrument hoặc vendor có logs riêng. Kết hợp **configuration, runtime audit, synthetic test, contract/capability verification và copy inventory**.

### 18.5. Location của collector và alert destinations

Một collector ở A có thể forward dữ liệu đã sanitized sang SaaS B. Nếu sanitizer chạy sau khi raw event đã vào queue B, secret/PII có thể đã chuyển. Ưu tiên **redact/minimize tại source**, rồi áp collector secondary controls.

### 18.6. Dữ liệu metric thô và nhóm nhỏ

Một metric `requests_total{customer_email=...,region=...}` làm user identifier trở thành time-series label. Dùng bounded region/service/action categories, tránh cardinality và PII trong metrics. Aggregate telemetry cũng có inference risk với nhóm nhỏ.

### 18.7. Archive và backup của logs

Xóa hot SIEM event chưa tự xóa cold archive/backup/vendor copies. Transfer governance phải có **retention, downstream deletion, restore reconciliation và evidence** cho telemetry store.

## 19. Encryption, KMS và key jurisdiction

### 19.1. Encryption in transit và at rest là hai lớp khác nhau

- **In transit:** TLS/mTLS bảo vệ payload qua đường truyền tùy cấu hình, kiểm tra endpoint identity.
- **At rest:** storage encryption giảm rủi ro lộ bytes ở các thiết bị/lớp lưu trữ.
- **In use:** worker/DB/AI runtime ở B có thể giữ plaintext trong memory, query caches, logs và results.

Một encrypted backup ở B vẫn có khả năng được giải mã nếu role ở B có key grants và restore permissions. Vì vậy cần kiểm tra **ai có thể đọc plaintext và ở đâu**.

### 19.2. Envelope encryption

```mermaid
flowchart TD
    A[Data / backup in Region A] --> B[Encrypt using scoped DEK]
    B --> C[(Ciphertext transfer to Region B)]
    D[KMS/HSM KEK policy] --> E[Wrap or unwrap DEK]
    E --> B
    C --> F[Approved Region B destination]
    E --> G[Case-bound decryption for approved workload]
    F --> G
    G --> H[Plaintext processing only in authorized scope]
    I[Audit / IAM / retention] -.-> G
```

Mô hình này không mô tả một API cloud cụ thể. Việc DEK/KEK có thể/không thể chuyển vùng, replica key và grants phụ thuộc sản phẩm/thiết kế. **Không tự tạo crypto protocol** trong ứng dụng khi có giải pháp được thẩm định phù hợp.

### 19.3. Key residency có thể khác data residency

Một backup encrypted ở B nhưng key tại A có thể tạo dependency availability; nếu Region A mất, B có thể không giải mã được để DR. Ngược lại, sao chép key sang B có thể làm tăng khả năng truy cập. Cần thiết kế **DR key recovery** và authorization cùng nhau, không chọn một trong hai.

### 19.4. Multi-region keys và copy scope

Một provider có thể cung cấp cách quản lý/replicate key qua regions, nhưng **key replication không có nghĩa data replication được phép**, và cũng không tự đảm bảo legal residency. Kiểm tra actual key policies, region-level grants, rotation, audit và tác động nếu region/key bị compromise.

### 19.5. Split duties

- Replication service có quyền encrypt/transfer trong scope, không cần arbitrary decrypt/download.
- Restore service có decrypt theo case/destination, không có quyền hủy key.
- KMS admin có quyền manage policy nhưng không tự grant raw data access nếu design yêu cầu SoD.
- Auditor có quyền xem key usage metadata, không cần key material.
- Break-glass có scope/time/owner và review sau incident.

### 19.6. Crypto-erasure có giới hạn

Nếu một asset được mã hóa bằng unique key không còn bản key/plaintext khác và key material bị hủy theo cơ chế có bằng chứng, crypto-erasure có thể hỗ trợ. Nhưng:

- Hủy KEK chung có thể phá restore cho dữ liệu còn hợp lệ.
- Xóa key alias/reference chưa chắc hủy key material.
- Plaintext exports đã tải vẫn tồn tại.
- Region B có thể có independent key/copy.
- DR snapshots và KMS recovery copies cần review.

Không đánh dấu `DELETED_EVERYWHERE` chỉ vì một key ở A bị disable.

## 20. IAM, ABAC, Zero Trust và quyền transfer

### 20.1. RBAC không tự đủ cho data location

Role `DataAnalyst` có thể có quyền xem KPI nhưng không tự có quyền copy raw customer table sang mọi region. Policy cần kết hợp **ai, hành động gì, dữ liệu nào, mục đích nào, nguồn/đích, điều kiện thời gian, tenant/recipient**.

Các thuộc tính ABAC tham khảo:

| Dimension | Giá trị kiểm tra | Nguồn đáng tin |
|---|---|---|
| Actor | Workforce/workload identity, role | Identity provider/workload identity |
| Action | READ/COPY/EXPORT/REPLICATE/RESTORE | API/control-plane request |
| Asset | Asset ref, data categories, classification | Data inventory/label registry |
| Source | Resource/account/region | Verified cloud resource identity |
| Destination | Account/project/region/recipient | Approved destination registry |
| Purpose | Business purpose và time scope | Purpose/transfer approval register |
| Tenant/subject | Verified tenant/authorized population | Authenticated domain context |
| Key | Encryption context/approved key grants | KMS policy + asset metadata |
| Compliance | Approved transfer assessment/ref | Legal/data governance authority |
| Retention | Hold/expiry/restore rules | Retention policy registry |
| Session | JIT/case/time/device posture | PAM/identity policy |

### 20.2. Policy evaluation cần chọn fail-closed

Nếu không xác minh được destination region hoặc asset classification, default decision nên là `DENY` hoặc `REVIEW_REQUIRED` thay vì cho phép. Đường emergency phải được định nghĩa **trước incident**, có người chịu trách nhiệm, audit và cleanup.

### 20.3. Chỉ định cross-region action riêng

Một số role có thể có quyền đọc source và ghi destination nhưng không cần quyền **tạo cross-region copy/snapshot/share arbitrary**. Khi cloud provider không hỗ trợ permission granularity, có thể đặt **proxy/approved workflow** hoặc tách accounts và áp organization guardrails.

### 20.4. IAM không xử lý những bản đã xuất

Thu hồi role `CopySnapshot` ngăn copy mới, không xóa snapshot đã nhân sang region khác hoặc file đã được tải trước đó. Cần **downstream inventory và deletion/offboarding workflow**.

### 20.5. Cross-account trust và service principals

Một role cho phép assume từ account bất kỳ có thể dẫn tới data export ngoài boundary. Kiểm tra trust principal restrictions, external identity constraints, organization policies và quyền đi tiếp của assumed role. Đặc biệt chú ý **transitive privileges** qua IAM admin, KMS grants, backup admin và CI/CD runner.

### 20.6. Tenant-specific restrictions

Với multi-tenant system, không để tenant A chỉ cần chỉnh `region_ref` hoặc `tenant_id` để đọc bản sao tenant B. Apply tenant authorization **trước dữ liệu được serialize/replicate** và verify ở destination query/read paths.

### 20.7. Just-in-time cho transfer/restore nhạy cảm

Các hoạt động như full production snapshot replication sang region mới hoặc restore decrypted DB có thể cần:

1. Case/change có purpose.
2. Data owner + security/privacy approval phù hợp.
3. Identity/session verification.
4. Scope chính xác: asset/version/region/account/time.
5. Temporary grant và key use restriction.
6. Audit independent.
7. Revoke grant, cleanup temp copies.
8. Post-operation evidence and review.

Không tự cấp quyền rộng dài hạn chỉ vì một DR drill khó triển khai.

## 21. Policy-as-code: mô tả luồng được duyệt

### 21.1. Mẫu YAML chính sách

```yaml
policy_ref: CROSS-REGION-SHIPPING-V3
version: 3
status: illustrative_only
owner:
  business: logistics_data_owner
  platform: cloud_platform_owner
  security: data_protection_security
  privacy_legal: approved_transfer_reviewer

scope:
  source_asset_refs:
    - shipping.delivered_events
  source_region_refs:
    - REGION-A
  destination_region_refs:
    - REGION-B
  approved_purposes:
    - P-LOGISTICS-PERFORMANCE
  approved_recipient_refs:
    - analytics_worker_region_b
  tenant_scope: VERIFIED_AT_SOURCE
  classification:
    max_allowed_for_this_flow: INTERNAL_REVIEWED
    reject_unknown: true

data_contract:
  schema_ref: weekly_shipping_aggregate_v2
  allowed_fields:
    - business_week
    - approved_region_group
    - delivered_count
    - on_time_count
    - data_version
  forbidden_classes:
    - RAW_CONTACT
    - CREDENTIAL
    - FULL_ADDRESS
    - FREE_TEXT
    - DIRECT_SUBJECT_IDENTIFIER
  unknown_fields: REJECT

controls:
  identity:
    require_workload_identity: true
    block_arbitrary_copy_actions: true
    require_trusted_destination_identity: true
  transit:
    require_authenticated_encrypted_channel: true
    allowed_endpoint_refs:
      - approved_analytics_ingest_region_b
  destination:
    require_storage_encryption: true
    require_tenant_scoped_access: true
    require_receipt_validation: true
    prohibit_unapproved_downstream_copy: true
  key:
    key_policy_ref: analytics-region-b-key-v2
    prohibit_arbitrary_decrypt_grants: true
  lifecycle:
    retention_policy_ref: approved_weekly_kpi_retention
    correction_propagation: required
    deletion_reconciliation: required
    retry_buffer_retention: bounded
  telemetry:
    log_transfer_metadata_only: true
    raw_payload_in_logs: false

governance:
  transfer_assessment_ref: approved_scope_review_ref
  approved_provider_ref: cloud_provider_registry_entry
  change_review_required_for:
    - NEW_REGION
    - NEW_RECIPIENT
    - NEW_FIELD
    - NEW_TENANT_SCOPE
    - NEW_SUBPROCESSOR
    - RETENTION_CHANGE
    - NEW_AI_USE

failure_policy:
  unknown_classification: DENY
  destination_unverified: DENY
  missing_purpose_approval: DENY
  no_verified_destination_receipt: PENDING_VERIFICATION
```

**Chú ý:** YAML này là **bản thiết kế logic và governance**, không phải policy syntax của Kubernetes, cloud IAM, DLP hay OPA. Triển khai thật cần mapping với khả năng vendor và kiểm thử end-to-end; chỉ viết YAML **không tạo enforcement**.

### 21.2. Policy có hiệu lực ở nhiều nơi

Một transfer decision có thể phụ thuộc:

- Organization policies/region deny rules.
- Service account IAM.
- Storage resource policy.
- KMS key policy.
- Network egress policies.
- Application authorization.
- Data contract/schema registry.
- SaaS region configuration.
- User/tenant approval.
- Retention/hold restrictions.

Không thể đánh giá “ALLOW” nếu chỉ nhìn một layer khi layer khác Deny hoặc policy cần enforce thêm điều kiện.

### 21.3. Thiết kế request transfer riêng

```json
{
  "transfer_ref": "SHIPPING-KPI-A-TO-B-V2",
  "source_asset_ref": "shipping.delivered_events",
  "destination_ref": "analytics_worker_region_b",
  "purpose_ref": "P-LOGISTICS-PERFORMANCE",
  "schema_ref": "weekly_shipping_aggregate_v2",
  "batch_ref": "BATCH-TEST-2026-W48",
  "data_version": 2
}
```

Đây là **request metadata**, không chứa raw data. Không tin client tự đưa `purpose_ref` hoặc `destination_ref`; server phải đối chiếu registry và actor grants.

### 21.4. Idempotency và policy version

Mỗi batch/replication job cần idempotency key ràng buộc **source snapshot/version, destination, tenant/purpose và policy version**, tránh retry gửi nhiều bản đến nhiều nơi. Một job được phê duyệt ở version 2 không nên tự dùng approval đó để gửi thêm trường nhạy cảm sau schema version 3.

### 21.5. Không dùng labels do người gửi tự gắn để tự mở quyền

Nếu user có thể gắn `classification=PUBLIC` vào một restricted object rồi gọi transfer API, policy đã bị bypass. Classification phải do **trusted classifier/owner/review workflow** xác nhận, với overrides hạn quyền, audit và conflict handling.

### 21.6. Tách release decision với runtime outcome

`ALLOW` nghĩa operation được phép trong scope, **không** chứng minh endpoint B nhận đúng dữ liệu, không lưu copy phụ hoặc đã xóa đúng hạn. Cần actual transfer/receipt/deletion evidence riêng.

## 22. Hạ tầng và guardrails: ví dụ cấu hình minh họa

### 22.1. Không có một cú pháp Terraform/IAM áp được mọi cloud

AWS, Azure, Google Cloud, Kubernetes và các SaaS có model resource/action/region condition khác nhau. Ví dụ dưới đây là **pseudocode policy-as-code**, cố ý không gán tên API thực để tránh người học sao chép như cấu hình đã enforcement.

```yaml
# PSEUDOCODE: không triển khai trực tiếp.
guardrail_ref: NO_UNREVIEWED_CROSS_REGION_COPY
principals:
  - scoped_backup_writer
  - scoped_etl_worker
protected_asset_classes:
  - CONFIDENTIAL
  - RESTRICTED
  - REGULATED
actions_to_control:
  - CREATE_CROSS_REGION_REPLICA
  - COPY_SNAPSHOT
  - SHARE_BACKUP
  - EXPORT_RAW_DATASET
  - CREATE_RESTORED_INSTANCE
destination_conditions:
  approved_region_refs:
    - REGION-A
    - APPROVED-DR-REGION-B
  approved_account_refs:
    - PROD-DATA
    - ISOLATED-DR
  reject_unclassified_resources: true
  reject_arbitrary_destination: true
require:
  - trusted_source_asset_ref
  - verified_role_and_approval
  - encryption_and_key_policy
  - retention_and_copy_inventory
on_violation:
  - DENY_WHEN_ENFORCEABLE
  - ALERT_METADATA_ONLY
  - OPEN_OWNER_REVIEW
```

### 22.2. Những điều IaC nên review

- Region constraints ở account/project/subscription level.
- Resource placement cho DB, storage, queue, secrets, backups.
- Replication target locations và data selection.
- Service-linked IAM roles và cross-account trust.
- Cloud managed backup service defaults.
- Key creation/copy/grants/replica permissions.
- Log export destinations.
- Network egress to external APIs.
- Failover/traffic-routing changes.
- Provider global services và control plane semantics.
- Resource tagging/label trust and validation.

### 22.3. Drift detection

Cấu hình hiện hành có thể lệch khỏi IaC khi có console hotfix hoặc managed update. Cần **periodic config scans và cloud audit**, compare region/role/destination/replication policies với approved registry. Nếu policy không hỗ trợ region condition cho một API, ghi gap và compensating control, **không đánh dấu “đã deny toàn bộ”**.

### 22.4. Egress allowlists phải gắn destination identity

Chặn mọi địa chỉ IP ngoài một CIDR có thể hỗ trợ nhưng chưa đủ cho cloud endpoint dynamic, SaaS, CDN hoặc API snapshot. Thường phải kết hợp **endpoint/resource-level authorization, DNS/egress policy, IAM, data contract và runtime monitoring**.

### 22.5. Secrets và IaC state

Terraform state hoặc cloud deployment outputs có thể lưu resource IDs, secrets hoặc config; state backend/logs cũng có region/retention/IAM riêng. Không viết plaintext API keys vào IaC variables/outputs để chuyển region, và review state file residency/access.

### 22.6. Test trước rollout

Run tests ở sandbox/synthetic data:

1. Approved region target được tạo/nhận.
2. Unapproved region bị deny.
3. Writer không thể share arbitrary snapshot.
4. Key grants chỉ đúng approved restoration workflow.
5. Backup/replication config không tự đưa raw dataset ngoài scope.
6. Audit ghi metadata không có PII/secret.
7. Rollback không làm mất restore points/keys.
8. Provider unsupported action được báo `UNVERIFIED`.

## 23. Spring Boot: cổng kiểm soát transfer tại ứng dụng

Các đoạn dưới đây là **Java/Spring Boot pseudocode minh họa kiến trúc**, không phải ứng dụng build được ngay. Những types như `TransferDecisionService`, `DataAssetRegistry`, `TrustedWorkloadPrincipal` và `ApprovedTransport` cần implementation, integration với cloud IAM/identity, tests và mapping provider-specific.

### 23.1. Request DTO không chứa raw data

```java
public record TransferRequest(
        String transferRef,
        String sourceAssetRef,
        String destinationRef,
        String purposeRef,
        String schemaRef,
        String batchRef,
        long dataVersion) {
}
```

Không cho caller tùy ý đặt `tenantId`, `forceCrossRegion`, `ignoreConsent`, `allowAnyRegion` hoặc raw SQL/filter. Nếu cần tenant scope, lấy từ **server-verified context**, không tin field trong body.

### 23.2. Một decision model rõ ràng

```java
enum TransferDecisionCode {
    ALLOW_APPROVED_SCOPE,
    DENY_UNKNOWN_SOURCE,
    DENY_UNAPPROVED_DESTINATION,
    DENY_PURPOSE_NOT_AUTHORIZED,
    DENY_CLASSIFICATION_MISMATCH,
    DENY_SCHEMA_MISMATCH,
    DENY_TENANT_SCOPE,
    REVIEW_REQUIRED
}

record TransferAuthorization(
        TransferDecisionCode code,
        String policyVersion,
        String approvalRef,
        String resolvedDestinationRegionRef) {
    boolean allowed() {
        return code == TransferDecisionCode.ALLOW_APPROVED_SCOPE;
    }
}
```

Không trả raw subject keys/secret trong decision và audit. Một `ALLOW` không đồng nghĩa runtime transfer đã được verify.

### 23.3. Controller bắt buộc lấy identity từ security context

```java
@RestController
@RequestMapping("/internal/data-transfer")
final class TransferController {
    private final TransferService transferService;

    TransferController(TransferService transferService) {
        this.transferService = transferService;
    }

    @PostMapping("/requests")
    ResponseEntity<TransferStatusView> requestTransfer(
            @Valid @RequestBody TransferRequest request,
            Authentication authentication) {

        // Pseudocode: resolver must verify identity, not trust the body.
        TrustedWorkloadPrincipal actor =
            trustedPrincipalResolver.resolve(authentication);

        TransferStatusView job =
            transferService.submitAuthorized(actor, request);

        // 202 means accepted for processing, not destination verified.
        return ResponseEntity.accepted().body(job);
    }
}
```

Các phụ thuộc `trustedPrincipalResolver` và `TransferStatusView` là illustrative; production phải dùng constructor injection/beans/validations/errors tương ứng. `202 Accepted` nghĩa workflow còn chạy, **không đồng nghĩa bản sao ở đích đã được bảo vệ đúng**.

### 23.4. Service: authorize trước lấy dữ liệu

```java
public TransferStatusView submitAuthorized(
        TrustedWorkloadPrincipal actor,
        TransferRequest request) {

    VerifiedTransferScope scope =
        transferRegistry.resolveTrustedScope(actor, request);

    TransferAuthorization authorization =
        transferDecisionService.evaluate(actor, scope);

    audit.recordDecision(
        actor.actorRef(),
        scope.transferRef(),
        authorization.code().name(),
        authorization.policyVersion()
    );

    if (!authorization.allowed()) {
        throw new TransferPolicyDeniedException(
            authorization.code().name());
    }

    // Only the approved source projection can be read.
    // Never serialize full entity/SELECT * to the transport layer.
    ApprovedDataProjection projection =
        approvedProjectionRepository.readForScope(scope);

    approvedSchemaValidator.validate(projection, scope.schemaRef());

    // Actual cloud IAM/network/KMS enforce additional boundaries.
    transferOrchestrator.enqueueIdempotent(scope, projection);

    return statusPresenter.pending(scope.transferRef());
}
```

Trong production, không nên buộc toàn bộ payload nằm trong memory request; có thể dùng stream/batch an toàn. Thiết kế vẫn phải đảm bảo **authorization xảy ra trước SELECT/serialization** và secure payload lifecycle trong buffers.

### 23.5. Quy tắc repository

```sql
-- Pseudocode SQL template; tenant and period are trusted values.
SELECT
    business_week,
    region_group,
    delivered_count,
    on_time_count
FROM approved_weekly_shipping_aggregate
WHERE tenant_ref = :verified_tenant_ref
  AND business_week >= :approved_start
  AND business_week < :approved_end_exclusive;
```

Một account có quyền SELECT raw toàn bảng không tự khiến query an toàn nếu code có đường gọi khác dùng `SELECT *`; áp DB views/permissions bổ sung và test unauthorized read paths.

### 23.6. Destination verifies contract too

Ở Region B, receiver cần:

- Verify sender workload identity và transfer approval/expiry.
- Verify source/destination asset references.
- Verify schema/version và field allowlist.
- Verify data category/classification.
- Verify tenant/purpose and retention metadata.
- Reject unknown/broadened fields.
- Store only trong approved location/permissions.
- Ghi safe receipt metadata, không in full payload.
- Mark `DESTINATION_VERIFIED` chỉ sau các checks cần thiết.

### 23.7. Không log raw transfer request body

Ngay cả transfer request DTO an toàn có thể chứa asset/tenant references nhạy cảm; audit chỉ cần event/actor/transfer ref/status. Không log token, signed URLs, raw row payload hoặc KMS material ở application/HTTP client/traces.

### 23.8. Idempotency và duplicate transfer

Một retry sau timeout có thể đã chuyển dữ liệu thành công nhưng response bị mất. Dùng **stable idempotency key** gắn source snapshot/data version, scope và destination để tránh nhân bản không cần; kiểm tra destination receipt thay vì gửi lại full payload vô điều kiện.

### 23.9. Không xem Spring Boot là toàn bộ enforcement

Một scheduled backup service, replication managed service hoặc SaaS webhook có thể bypass app transfer endpoint. Bắt buộc **cloud/provider guards** và monitoring/inventory bên ngoài ứng dụng để bao phủ toàn bộ pathways.

## 24. Retention, deletion, correction và copy lifecycle

### 24.1. Cross-region transfer tạo nhiều data assets

Một record ở A có thể được sao chép thành:

```text
Source row A
 ├─ replica B
 ├─ analytics state B
 │   └─ derived feature / report B
 ├─ backup vault B
 │   └─ restored DB B
 ├─ log/SIEM C
 ├─ SaaS support case D
 └─ CSV download / partner E
```

Mỗi node có **purpose, classification, owner, region, recipient, access/retention và deletion semantics**. Không dùng source policy đơn độc cho mọi bản nếu các purposes khác nhau được phê duyệt, nhưng cũng không để retention downstream vô hạn.

### 24.2. Data deletion phải được lan truyền theo scope

Ví dụ khách yêu cầu xóa shipping address cũ đã đủ điều kiện:

1. Xác minh subject/object/tenant và eligibility.
2. Source deletion/correction có version và audit metadata.
3. Replicas và read models xử lý tombstone.
4. Warehouse/feature/search/caches đánh giá subject-linked copies.
5. Object versions/export/vaults theo retention/hold policy.
6. Vendor recipients được thông báo/yêu cầu xử lý đúng scope.
7. Backup restore reconciliation trước khi tiếp tục phục vụ.
8. Ghi từng target `VERIFIED/PENDING/EXCEPTION/UNKNOWN`.

Một `DELETE FROM source_table` không xóa dữ liệu trong tất cả region đích hoặc downstream exports.

### 24.3. Immutable backups và nghĩa vụ xóa

Một snapshot DR immutable có thể không thể xóa từng record ngay. Cần xử lý **approved retention, hạn quyền, restore reconciliation, legal/contractual review và residual risk**, không tự khẳng định immutable backup “được miễn mọi yêu cầu” hoặc cứ phá recovery set.

### 24.4. Correction/tombstone lag và consistency

Trong async replication, một record đã bị xóa ở A có thể còn được đọc ở B trong một khoảng. Cần quy định:

- Những APIs ở B có thể phục vụ dữ liệu stale trong bao lâu?
- Tombstone/version watermark ngăn resurrect thế nào?
- Khi replication lag vượt giới hạn, có **fail-safe read blocking** hay route sang source?
- Reconciliation sau network partition/replay làm gì?
- Những metrics/alerts không chứa raw IDs?

### 24.5. Data restoration là một lần xử lý mới

Restore B từ snapshot cũ không chỉ “khôi phục hạ tầng” mà là **tạo data asset mới**. Cần purpose, approvals, key rights, isolated destination, current deletion/permission policy reconciliation, TTL và cleanup; không cho restored instance tự thành nguồn dữ liệu mới cho analytics ngoài mục đích.

### 24.6. Vendor deletion không có guarantee tức thời

Một vendor có thể ACK đã nhận yêu cầu nhưng chưa thực thi. Báo cáo phải phân biệt `REQUEST_SENT`, `ACKNOWLEDGED`, `EXECUTION_REPORTED`, `VERIFIED_IF_POSSIBLE` và `UNVERIFIED`. Không suy receipt nghĩa full deletion.

### 24.7. Backup of the deletion ledger

Ledger phục vụ khôi phục phải còn khả dụng khi Region A mất, nhưng ledger có thể chứa pseudonymous refs và policy decisions. Nó cũng cần classification, encryption, IAM, retention/copy lifecycle và thiết kế chống restore trạng thái đã lỗi thời.

### 24.8. Điều chỉnh purpose ở tương lai

Nếu một use case cũ được phê duyệt gửi raw data A→B, khi chuyển sang aggregate-only, phải review **các bản raw B đã tồn tại**, không chỉ đổi cấu hình mới. Tắt transfer mới không tự cleanup lịch sử.

## 25. Failover, failback và khả năng sẵn sàng của dịch vụ

### 25.1. Failover phải là approved transfer mode

Khi A outage, DNS/global load balancer có thể chuyển traffic sang B. Phải biết:

- Region B có nằm trong allowed destinations cho tenant/data category đó không?
- App B có đọc source/replica B với quyền phù hợp?
- Credentials/keys đã sẵn nhưng không mở rộng quá mức?
- Request bodies, caches, logs và tracing ở B có được minimization?
- Backup snapshot đã được reconcile correction/deletion?
- Cookies/session/residency policy có thay đổi?
- Vendor dependencies ở B có onward transfer khác?

### 25.2. Không tự failover dữ liệu bị restricted

Một hệ có thể phục vụ public catalog từ B, nhưng tạm disable một số operations trên restricted personal data nếu B chưa được phê duyệt. **Safe degraded mode** phải được thiết kế trước, có nội dung phản hồi rõ và audit, không để application tự động replicate mọi DB khi gặp lỗi.

### 25.3. RPO/RTO cần đi cùng bảo đảm an toàn

| Mục tiêu | Đo cái gì? | Còn thiếu |
|---|---|---|
| **RPO** | Data loss objective trong tình huống khôi phục | Quyền và vị trí xử lý |
| **RTO** | Thời gian phục hồi mục tiêu | Auth, data deletion, encryption/key access |
| **Replication lag** | Độ chậm cập nhật B so với A | Hidden downstream copies |
| **Restore success** | Dữ liệu/DB khôi phục được theo test | Policy/correction/tenant isolation |
| **Transfer approval coverage** | Luồng có purpose, owner và region registry | Runtime path có thực sự tuân policy |
| **Deletion propagation lag** | Thời gian xử lý xóa tới targets | Vendor/backup unknowns |
| **Access review coverage** | Các role đọc/copy/restore có owner | Effective privilege escalation |

### 25.4. Failback cũng là transfer

Khi A phục hồi, dữ liệu phát sinh tại B cần được chuyển ngược về A, có thể chứa records/updates không thuộc policy cũ. Cần conflict resolution, reconciliation, retention của B sau failback, revoke emergency grants và audit. Không chỉ nghĩ A→B.

### 25.5. Tái cấu hình vùng là change cần review

Thay database region, SaaS tenant residency hoặc log collector region có thể làm thay **vị trí dữ liệu, IAM, key, backup, subprocessor và latency**. Change request phải đi qua data owner/security/privacy/legal reviewers phù hợp, staging tests và rollback plan.

### 25.6. DR drills với synthetic data

Thử recovery bằng synthetic fixtures khi đủ để đánh giá hệ thống; nếu cần production-derived datasets, phải có scope/approval/isolated environment, không tự copy full production sang lab. Test **output IAM và deletion/permission reconciliation**, không chỉ DB start.

## 26. Verification: chứng minh gì và bằng cách nào?

### 26.1. “Configured” khác “observed” khác “verified”

| Trạng thái | Ý nghĩa | Ví dụ |
|---|---|---|
| `CONFIGURED` | Chọn region trong IaC/console | Bucket target set to B |
| `PROVIDER_STATED` | Nhà cung cấp công bố/cam kết một phạm vi | SaaS primary at rest in B |
| `OBSERVED` | Có dữ liệu log/control-plane về transfer | Copy job event to B |
| `CONTROL_TESTED` | Test allow/deny trong môi trường đã duyệt | Copy sang C bị từ chối |
| `DESTINATION_VERIFIED` | Kiểm tra asset/region/schema/permissions ở đích | Object nhận đúng bucket/region |
| `LIFECYCLE_VERIFIED` | Retention/deletion/restore test trong scope | Tombstone đúng sau DR drill |
| `UNVERIFIED` | Chưa đủ khả năng hoặc bằng chứng | Vendor support location unknown |

Không dùng `PROVIDER_STATED` hoặc cấu hình IaC như bằng chứng đầy đủ cho mọi execution path.

### 26.2. Negative tests không cần tải raw production

Dùng **synthetic objects/records** mang markers để test:

- Approved source→approved B được phép.
- Unapproved A→C bị deny.
- Snapshot share sang external account bị chặn.
- Unapproved KMS decrypt grants bị từ chối.
- Vendor endpoint khác bị block.
- Extra schema field bị reject.
- Failover không chuyển restricted flows ngoài policy.
- Log/APM không capture synthetic sensitive payload.
- Restore reconciliation không hồi sinh deleted fixture.

Khi cần kiểm tra production policy, ưu tiên **read-only effective-access review/config verification** và những tests đã được owner phê duyệt; không tự tạo bản sao PII để chứng minh quyền.

### 26.3. Synthetic region marker

Ví dụ record giả:

```json
{
  "synthetic_marker": "TEST_ONLY_REGION_TRANSFER_20261130_A",
  "tenant_ref": "TENANT-TEST-A",
  "data_class": "TEST_ONLY",
  "allowed_destination": "REGION-B",
  "payload": {
    "safe_status": "DELIVERED"
  }
}
```

Marker không phải dữ liệu thật. Kiểm tra có/không xuất hiện ở intended sink B và unexpected sinks C, logging, DLQ, backups theo coverage. **Không** dùng khách hàng thật làm canary.

### 26.4. Các nguồn bằng chứng bổ sung nhau

- Source asset inventory/data classification.
- IaC và cloud resource configuration.
- IAM effective permissions và policy simulator, nếu có.
- Network egress observations.
- Cloud control-plane audit events.
- KMS decrypt/key grants logs.
- Destination object/DB metadata.
- Replication and restore results.
- Vendor contractual/product disclosures.
- Synthetic source-to-sink tests.
- Deletion/correction ledger reconciliation.
- Incident/export/recipient records.

Không một nguồn đơn lẻ chứng minh tuyệt đối **“không có transfer nào ngoài vùng”** nếu không kiểm soát mọi paths.

### 26.5. Chỗ chưa quan sát được phải ghi rõ

Một vendor không cung cấp raw request logs hoặc internal support processing locations? Đánh dấu `UNVERIFIED_VENDOR_PROCESSING` và chỉ cho phép operation theo **documented risk decision/contractual controls** nếu đúng chính sách. Không tự điền location bằng IP lookup hoặc tên sản phẩm.

### 26.6. Test dữ liệu đa tenant

Một synthetic backup của tenant A+B được copy sang B; verify đúng source/tenant access constraints, key grants, restore destination và post-restore read permissions. Không để tester được thấy raw tenant B ngoài mục đích thử.

### 26.7. Kiểm thử policy drift

Chạy lại khi thêm region, vendor, AI model, cloud storage class, backup policy, IAM role, logging collector hoặc source schema. **Approval là theo scope/version**, không tự có hiệu lực cho mọi future destinations.

## 27. Monitoring, audit, metrics và data-loss prevention

### 27.1. Event audit mẫu

```json
{
  "event_type": "region_transfer_operation",
  "event_version": 2,
  "transfer_ref": "SHIPPING-KPI-A-TO-B-V2",
  "source_region_ref": "REGION-A",
  "destination_region_ref": "REGION-B",
  "destination_asset_ref": "analytics.weekly_kpi",
  "operation": "BATCH_EXPORT",
  "actor_role": "analytics_transfer_worker",
  "purpose_ref": "P-LOGISTICS-PERFORMANCE",
  "policy_version": 3,
  "decision": "ALLOW",
  "operation_status": "DESTINATION_RECEIPT_PENDING",
  "data_class_ref": "INTERNAL_REVIEWED",
  "request_ref": "REQ-TEST-277"
}
```

Không log raw payload, personal identifiers, signed URLs, auth tokens hoặc KMS key material. `transfer_ref` và asset refs cũng có thể lộ business metadata nên cần access/retention.

### 27.2. Dấu hiệu nên theo dõi

| Metric/alert | Mục tiêu | Giới hạn |
|---|---|---|
| `unapproved_destination_attempts` | Phát hiện attempts sai policy | Không tự chứng minh data đã transfer |
| `transfer_volume_by_asset_class` | Giám sát dữ liệu được chuyển | Tránh metrics labels có subject IDs |
| `replication_lag_by_region` | Theo dõi sự chậm trễ | Không chứng minh deletion complete |
| `region_policy_drift_findings` | IaC/live config khác nhau | Missing API coverage vẫn có |
| `new_destination_account_alert` | Phát hiện share/copy mới | Phải xác minh account ownership |
| `kms_decrypt_outside_approved_case` | Key misuse investigation | Có thể có legitimate recovery |
| `vendor_processing_location_gaps` | Theo dõi unresolved assessments | Gap không tự nghĩa có leak |
| `restore_policy_reconciliation_pass` | DR security/data lifecycle | Test-only scope |
| `delete_propagation_pending_targets` | Theo dõi bản sao chưa xử lý | Không được hide unknowns |
| `region_failover_event_count` | Đo thay đổi đường dữ liệu | Không tự suy transfer scope |
| `data_contract_field_rejections` | Chặn field ngoài schema | Cần review schema drift |
| `backup_copy_retention_variance` | Phát hiện lưu quá/thiếu thời hạn | Phải xét hold |
| `downstream_recipient_review_age` | Review vendor/onward transfers | Không thay full vendor assessment |

### 27.3. DLP không thay chính sách

DLP/secret scanning có thể phát hiện raw PII hoặc credentials trong transfer/egress. Nhưng:

- Có thể bỏ sót encrypted/custom/encoded payload.
- Có thể chỉ giám sát vài kênh.
- Không nhìn được vendor internal onward transfers.
- Có false positives/false negatives.
- Không chứng minh legal authorization.

Dùng DLP **bổ sung** cho data contracts, IAM, endpoint restrictions, field minimization và audits.

### 27.4. Alert không lặp lại dữ liệu vi phạm

Nếu scanner phát hiện personal data/secret trong một cross-region export, alert chỉ nên ghi `finding_ref, classification, source/destination, owner, detection code`, không tự đính kèm raw match hoặc full CSV sang ticket/Slack.

### 27.5. Monitoring cũng phải có region policy

Một log collector ở Region C nhận toàn bộ `transfer_attempts` của A/B là một **data flow mới**. Thiết kế metrics/alerts metadata-only, phân loại tenant references, location/recipient/retention và audit access.

### 27.6. False compliance từ “no alerts”

Không có alert về cross-region transfer không chứng minh không có transfer: network/snapshot/managed SaaS path có thể không được instrument. Kết luận phải có **coverage inventory và negative tests**.

## 28. Threat modeling và risk register cho cross-region transfer

### 28.1. Danh sách kịch bản

| ID | Kịch bản | Điểm yếu | Kiểm soát cần xác minh |
|---|---|---|---|
| **CRT-01** | Ứng dụng dùng global endpoint route ngoài approved region | DNS/traffic manager không xét classification | Region-aware routing/policy gate |
| **CRT-02** | Full customer DB replicated để tính 1 KPI | Overcollection | Source aggregation/projection |
| **CRT-03** | Tenant A được xem data B từ read replica | Tenant isolation bypass | Source/destination auth + tests |
| **CRT-04** | Snapshot copy sang account bên ngoài | IAM/resource policy rộng | Destination allowlist và audit |
| **CRT-05** | Writer có quyền share/copy arbitrary backup | Privilege composition | SoD và scoped IAM |
| **CRT-06** | Object replication theo bucket chứa sensitive docs | Filter/prefix scope quá rộng | Data class segregation và config review |
| **CRT-07** | Versioned object bị xóa tại A nhưng B còn version | Lifecycle propagation thiếu | Per-version copy inventory |
| **CRT-08** | Restore DB B chứa deleted record | Missing deletion ledger | Isolated restore reconciliation |
| **CRT-09** | Active-active ghi đè privacy delete bằng update cũ | Conflict policy sai | Monotonic tombstone/versioning |
| **CRT-10** | CDC before-image mang full phone/address | Connector raw payload | Contract/filter/privacy tests |
| **CRT-11** | Kafka mirror raw topic toàn tenants | Topic-level overcollection | Purpose-specific export topic |
| **CRT-12** | DLQ B giữ raw message vô hạn | Retry/copy governance gap | DLQ TTL/IAM/cleanup |
| **CRT-13** | Query/export job backfill all historical data | Approval scope reused | Time range/versioned authorization |
| **CRT-14** | CDN cache user-specific API ở region khác | Cache policy sai | Private/no-store/tenant keys |
| **CRT-15** | Signed URL log ở global SIEM | Credential-bearing telemetry | Safe logging/no full URLs |
| **CRT-16** | SaaS lưu primary A nhưng support truy cập từ B | Residency claim hiểu sai | Product/support scope review |
| **CRT-17** | SaaS subprocessor tạo onward transfer sang C | Vendor chain không review | Subprocessor/location registry |
| **CRT-18** | AI inference gửi raw CRM tới region khác | Model location/purpose chưa review | Source minimization + approved model |
| **CRT-19** | RAG chunks/embeddings chuyển region không được khai báo | Vector pipeline thiếu inventory | Prompt/chunk/vector/output mapping |
| **CRT-20** | OTel capture Authorization ở APM B | Auto instrumentation | Source-side safe attributes |
| **CRT-21** | Metrics labels chứa email/tenant chi tiết | Observability overcollection | Bounded label allowlist |
| **CRT-22** | KMS decrypt grants quá rộng ở B | Key plane exposure | Scoped grants + SoD |
| **CRT-23** | DR encrypted copy không giải mã được khi A outage | Key recovery phụ thuộc A | Tested DR key strategy |
| **CRT-24** | Chuyển key material sang B qua script | Uncontrolled secret transfer | Approved KMS/HSM workflow |
| **CRT-25** | Terraform state ở unapproved region chứa secrets | IaC backend not reviewed | Protected state backend |
| **CRT-26** | Resource tags `public=true` do caller tự đặt | Untrusted classification | Trusted label policy |
| **CRT-27** | Client đặt `destination_region=B` tùy ý | No server-side registry | Trusted resource resolution |
| **CRT-28** | Retry sau timeout tạo 2 exports | No idempotency/receipts | Scoped idempotent jobs |
| **CRT-29** | Transfer worker in raw payload khi lỗi | Exception/debug leakage | Structured safe logging |
| **CRT-30** | Data B dùng cho AI training ngoài purpose | Purpose/contract drift | Use-case/recipient review |
| **CRT-31** | Dynamic failover đưa restricted requests sang B | Emergency path không policy | Safe degraded mode/runbook |
| **CRT-32** | Failback B→A làm mất correction/delete | Conflict resolution sai | Version/correction reconciliation |
| **CRT-33** | Nút region B được cấp admin DB cho developer | Restore/role escalation | Isolated DR access |
| **CRT-34** | Backup immutable được coi miễn retention review | Governance oversight | Policy/hold/restore controls |
| **CRT-35** | Foreign recipient tải CSV rồi tiếp tục share | Downstream copy unknown | Recipient controls/evidence |
| **CRT-36** | Geo-IP dùng làm chứng cứ duy nhất | Routing/location inference yếu | Resource/provider/runtime evidence |
| **CRT-37** | Legacy staging B chứa production dump cũ | Untracked data copy | Test data inventory/synthetic |
| **CRT-38** | Một cloud config ghi “A”, logs vẫn ở C | Hidden telemetry paths | End-to-end data map |
| **CRT-39** | SaaS region changed during migration | Unreviewed vendor change | Change review/contract evidence |
| **CRT-40** | Data retention ở B dài hơn source purpose | Copy lifecycle mismatch | Per-asset retention and cleanup |
| **CRT-41** | Remote vendor support thấy plaintext từ nước khác | Access boundary unknown | JIT/screen/control-plane review |
| **CRT-42** | Dataset không rõ classification được chuyển mặc định | Fail-open decision | Unknown→deny/review |
| **CRT-43** | Public report aggregate có một người | Output inference | Privacy release checks |
| **CRT-44** | Transfer approval scope đúng nhưng actual payload thêm field | Schema drift | Source/destination field allowlist |
| **CRT-45** | Region B restore user credentials đã rotate | Secret/role reintroduction | Post-restore security reconciliation |
| **CRT-46** | KMS key destroyed khi DR chưa hết retention | Availability loss | Key lifecycle test |
| **CRT-47** | Audit scanner gửi raw PII alert sang SaaS C | Secondary transfer | Finding refs only |
| **CRT-48** | API return 200 nghĩa mọi copy B đã verified | Incorrect outcome semantics | Explicit target states/evidence |

**Các mục là tình huống mô phỏng để phân tích rủi ro**, không phải phát hiện lỗ hổng của một hệ thống thật. Mỗi finding thực tế phải có evidence, likelihood/impact theo bối cảnh, owner và trạng thái corrective action.

### 28.2. Mẫu risk register

```yaml
risk_ref: CROSS-REGION-TEST-RISK-014
status: NEEDS_VERIFICATION
scope:
  source_asset_ref: orders.customer_delivery
  source_region_ref: REGION-A
  destination_region_ref: REGION-B
  classification_ref: RESTRICTED
  transfer_mode: DATABASE_REPLICA
scenario:
  actor_class: backup_restore_operator
  action: RESTORE_SNAPSHOT
  weakness_hypothesis: destination_restore_admin_not_scoped
  potential_impact:
    - plaintext_contact_exposure
    - cross_tenant_disclosure
    - stale_deleted_data_reintroduced
trust_boundaries:
  - production_to_dr_vault
  - dr_vault_to_recovery_database
  - recovery_database_to_operator
controls_to_verify:
  preventive:
    - approved_destination_identity
    - scoped_restore_jit_role
    - kms_decrypt_context_restrictions
    - tenant_and_data_release_gate
  detective:
    - restore_action_audit
    - region_copy_inventory
  corrective:
    - revoke_unapproved_grants
    - cleanup_restored_copy
    - replay_deletion_and_correction_ledger
evidence:
  synthetic_negative_test_ref: CRT-TEST-DESTINATION-DENY
  isolated_restore_drill_ref: CRT-TEST-RESTORE-RECONCILE
  state: PENDING
owners:
  business: order_data_owner
  technical: cloud_dr_platform
  security: data_protection
  privacy_legal: jurisdiction_reviewer
review_triggers:
  - new_region_or_account
  - restore_policy_change
  - kms_key_change
  - new_replication_method
  - new_vendor_or_subprocessor
```

Không đổi `PENDING` thành `PASS` chỉ vì risk register đã được viết. Cần kết quả test/cấu hình/hợp đồng ở đúng version và scope.

## 29. Incident response khi phát hiện transfer ngoài policy

### 29.1. Các dấu hiệu khởi phát

- Snapshot được copy/share sang account hoặc region lạ.
- APM/SIEM nhận raw personal data/credentials ở location chưa review.
- Data pipeline bị thay destination trong CI/IaC.
- Vendor đổi support processing location hoặc subprocessor.
- DR failover kích hoạt ở vùng không approved cho restricted tenants.
- Data export phục vụ sai tenant/recipient.
- KMS grants phát sinh decrypt ở destination không được duyệt.
- Object versions/backup copies còn ở B sau yêu cầu xóa.
- Unapproved AI inference endpoint nhận prompts/raw RAG context.
- Synthetic canary phát hiện tại sink bất ngờ.

**Không phải mọi cảnh báo đều chứng minh có unauthorized disclosure**: phải phân biệt permission exposure, attempted action, confirmed data transfer, confirmed access và actual harm.

### 29.2. Quy trình tám bước

1. **Triage:** xác định transfer ref, actor/service, asset, classification, region nguồn/đích, thời điểm và status đã biết.
2. **Contain:** chặn new transfers qua IAM/network/app config theo runbook; bảo vệ audit và khả năng DR cần thiết.
3. **Scope:** inventory payload categories, tenants, records/interval, recipients, downstream copies, logs/queues/backups/vendor.
4. **Verify:** phân biệt config misroute với đã gửi/nhận/đọc; dùng trusted logs, destination metadata và evidence hạn quyền.
5. **Protect:** revoke compromised grants, rotate exposed credentials nếu cần, quarantine target hoặc hạn reads; tránh phá restore points/key không cần.
6. **Remediate:** deletion/return of copies, correction/purpose restrictions, vendor actions theo policy; review legal/contractual response khi áp dụng.
7. **Regression:** synthetic denied-path tests, configuration drift, failover/backfill/restore and telemetry coverage.
8. **Closure:** owner, verified actions, pending/unknown recipients, residual risk, policy/code fixes, reviews.

### 29.3. Flowchart

```mermaid
flowchart TD
    A[Unexpected region / recipient alert] --> B[Preserve safe audit metadata]
    B --> C{Confirmed transfer?}
    C -->|Not yet| D[Investigate config, logs, destination]
    C -->|Yes| E[Contain new transfer and destination access]
    D --> E
    E --> F[Map subjects/classes/copies/regions]
    F --> G[Security and privacy/legal review by scope]
    G --> H[Delete/restrict/return unauthorized copies]
    H --> I[Verify controls and policy regression]
    I --> J[Close with evidence and unknowns]
```

### 29.4. Không tự phá dữ liệu đang cần cho DR

Một incident manager có thể muốn xóa ngay backup ở B. Nhưng nếu B chứa restore point duy nhất, xóa vội có thể làm mất khả năng phục hồi hoặc ảnh hưởng nghĩa vụ giữ dữ liệu. Cần incident/data owner/legal/security/DR phối hợp, chọn **quarantine/deny access/retention handling** đúng risk và policy.

### 29.5. Nếu B đã nhận dữ liệu

Thu hồi network route/credentials ở A **không xóa bytes đã gửi**. Cần destination inventory, access controls, deletion/purge hoặc approved retention exception và evidence. Nếu vendor bên ngoài đã tải file, tiếp tục downstream workflow; không tuyên bố mọi copy đã thu hồi.

### 29.6. Emergency failover

Một failover ngoài policy có thể ảnh hưởng availability và data transfer obligations đồng thời. Runbook phải xác định những dịch vụ có thể duy trì tại B, những API phải giảm chức năng và khi nào cần **review/approval khẩn**. Không để uptime SLO tự động override phân loại dữ liệu.

### 29.7. Báo cáo sự cố giả lập

```text
Finding: CROSS-REGION-TEST-INCIDENT-018
Source: approved data export from Region A
Unexpected destination: unreviewed Region C
Data classes: customer delivery metadata, restricted
Confirmed:
  destination object received a synthetic test marker
  source policy drift allowed a new region
  egress transfer event recorded
Not confirmed:
  whether external human access occurred
Containment:
  transfer route disabled
  destination role restricted
Remediation:
  test object deleted and verified in controlled sink
  replication policy updated
Pending:
  audit of historical real-data copies and backup versions
  vendor/subprocessor location review
Owners:
  Cloud Platform, App Security, Data Protection, Vendor Owner
Limits:
  no assertion that every downstream copy is known or erased
```

Đây là **báo cáo học tập giả lập**, không phải sự cố có thật.

## 30. Case study: checkout đa tenant, backup DR và SaaS ở nhiều vùng

### 30.1. Bối cảnh giả định

Một nền tảng thương mại điện tử phục vụ nhiều nhà bán hàng:

- **Checkout API** tại Region A nhận đơn hàng.
- **Order PostgreSQL** ở Region A chứa đơn, liên hệ, địa chỉ và transaction refs.
- **Shipping Service** gọi carrier API ở địa điểm xử lý do vendor xác định.
- **Kafka** phát OrderCreated/ShipmentStatus.
- **Analytics warehouse** tại Region B tạo KPIs.
- **Object Storage** dùng cho invoice/export.
- **Backup/DR Vault** tại Region B và recovery service có JIT.
- **OpenTelemetry/APM** gửi logs/traces tới managed SaaS.
- **AI Support Assistant** gọi model endpoint khi xử lý tickets.
- **Staging/test** chạy một phần hệ ở Region C.
- **Deletion/Retention Registry** nắm purpose, hold, data lifecycle.
- **Cloud IAM/KMS/Network** áp guardrails.
- **Vendor support** có thể truy cập case data qua approved portal.

Mục tiêu kinh doanh là phục vụ dashboard giao đúng hạn, DR và hỗ trợ khách, không phải chuyển tất cả customer data tới tất cả regions.

### 30.2. Thiết kế ban đầu có vấn đề

1. Warehouse B mirror `SELECT * FROM orders`, gồm phone/address.
2. Full production snapshot replicate tự động sang B bằng backup role quá rộng.
3. Backup writer cũng có quyền download/delete/snapshot share.
4. KMS key admin có thể tự cấp decrypt.
5. Analytics service dùng global account không phân tenant.
6. Kafka mirror raw `OrderCreated` chứa cả customer contact.
7. Trace SDK ghi `http.request.header.authorization`.
8. APM tenant ở vị trí chưa được review.
9. Carrier API nhận full order object thay delivery-only DTO.
10. AI Support Assistant gửi full ticket và raw order context sang model endpoint khác.
11. CDN cache signed download URL và ghi full query vào logs.
12. Staging C được restore từ snapshot production không có TTL.
13. DR test restore database có user/secret cũ.
14. Source delete không propagate sang warehouse/feature store.
15. Legal/contract reviewer không có data flow map hoặc vendor chain.
16. “Region A selected” trong deployment dashboard được dùng làm kết luận residency toàn hệ.

Đây là **một ví dụ giả định**, không mô tả hệ thống thực.

### 30.3. Bước 1: lập bản đồ

```mermaid
flowchart TD
    C[Customer] --> A[Checkout API - Region A]
    A --> O[(Orders DB - Region A)]
    O -->|Raw mirror - unsafe initial| W[(Warehouse - Region B)]
    O -->|Full snapshot| V[(DR Vault - Region B)]
    A -->|Full order DTO| S[Carrier SaaS - Location Review]
    A --> K[Kafka - Region A]
    K -->|Raw mirror| Q[Broker - Region B]
    A --> T[APM / SIEM - Location Review]
    A --> M[AI Support Provider - Model Region Review]
    V --> R[Staging / Restore - Region C]
    D[Deletion + Retention Registry] -.-> O
    D -.-> W
    D -.-> V
    D -.-> R
```

Đây là **sơ đồ rủi ro của thiết kế cũ**, không phải kiến trúc được khuyến nghị.

### 30.4. Bước 2: phân loại asset

| Asset | Data categories | Mức bảo vệ cần xem | Purpose |
|---|---|---|---|
| Orders DB A | Contact, address, transaction | Restricted by data owner | Checkout/shipping |
| Shipping DTO → carrier | Recipient/delivery contact | Purpose-specific sensitive | Delivery |
| Warehouse B | KPI + historical raw copy | Raw restricted, aggregate reviewed riêng | Analytics |
| Kafka A/B | Business refs và có thể raw contact | Theo actual payload | Events |
| DR Vault B | Full DB snapshot | Ít nhất theo sensitive source | Recovery |
| APM/Logs | PII, URLs, tokens nếu capture sai | Không được chứa credentials | Observability |
| AI support context | Ticket text và retrieved records | Review free text/personal data | Support |
| Staging C | Production-derived dump | Restricted, không phải TEST_PUBLIC | Testing |
| KPI output | Week/region/counts | Privacy release assessment | Operational reporting |

Không gắn nhãn “PUBLIC” cho aggregate chỉ vì không có email; small-cell hoặc partner benchmark có thể còn suy luận.

### 30.5. Bước 3: giảm dữ liệu trước transfer

**Analytics:** Region A xuất `business_week, region_group, delivered_count, on_time_count` sau dedup, privacy review, không mirror full Order/Customer tables.

**Carrier:** chỉ gửi shipment/recipient fields cần cho đơn được phân công, qua scoped API theo hợp đồng và retention.

**Kafka:** tạo purpose-specific status events, không mirror raw contact topics khi B chỉ cần KPI/reconciliation.

**APM:** safe structured telemetry, không request bodies/auth headers/tokens/signed URLs.

**AI:** chỉ gửi case summary/allowed fields ở endpoint/processing region được phê duyệt; không đưa raw full order history vào prompt.

**Staging:** synthetic fixtures theo mặc định, controlled production-derived exception nếu thực sự cần.

**DR:** full encrypted snapshot khi mục tiêu phục hồi yêu cầu, nhưng tách vault/account, key policy, permissions và review location/retention.

### 30.6. Bước 4: policy và destination registry

```yaml
transfers:
  - ref: SHIPPING-KPI-A-TO-B
    purpose: operational_kpi
    input: approved_weekly_aggregate_only
    source: REGION-A
    destination: REGION-B
    requires: [trusted_tenant_scope, output_privacy_review]
  - ref: ORDERS-DR-A-TO-B
    purpose: disaster_recovery
    input: encrypted_scoped_snapshot
    source: REGION-A
    destination: REGION-B
    requires: [approved_dr_vault, separate_kms_grant, retention_policy]
  - ref: CARRIER-DELIVERY-TRANSFER
    purpose: delivery_execution
    input: delivery_only_dto
    destination: provider_scoped_reviewed_location
    requires: [recipient_authorization, contract_review, minimal_fields]
  - ref: SUPPORT-AI-CONTEXT
    purpose: approved_support_case
    input: minimized_support_context
    destination: approved_model_processing_region
    requires: [case_scope, location_review, log_and_retention_review]
status: illustrative_only
```

Policy YAML mô tả use cases; production cần engine/provider IAM/network/contract enforcement và test.

### 30.7. Bước 5: kiểm soát DR và failover

- Region B DR vault isolated khỏi production broad admin.
- Writer không tự share/export/delete mọi snapshots.
- Restore case có approved operator, JIT/key grants.
- Restore vào isolated zone, kiểm tra data integrity.
- Deletion/correction ledger và revoked secrets/roles được reconcile trước phục vụ.
- Sensitive APIs không tự failover sang C khi region chưa approved.
- Sau failback, kiểm tra writes/copies phát sinh tại B và revoke emergency access.

### 30.8. Bước 6: test synthetic end-to-end

| Test | Dữ liệu giả | Kết quả mục tiêu |
|---|---|---|
| Approved KPI export A→B | synthetic weekly counts | Success đúng schema |
| Raw contact field trong KPI payload | fake phone marker | Reject transfer |
| Copy backup A→unapproved C | synthetic snapshot | Deny |
| DR restore tại B | synthetic deleted record | Reconcile trước serving |
| Carrier request | fake order có extra payment field | Extra field không được gửi |
| APM collector | fake bearer marker | Không xuất hiện ở sink |
| AI support context | synthetic PII trong raw ticket | Minimize theo case/region policy |
| Staging data seed | synthetic fixtures | Không dùng production dump |
| Cross-tenant analytics | Tenant A và B synthetic | Không leak chéo |
| Vendor onward transfer unknown | metadata mock | REVIEW_REQUIRED/UNVERIFIED |

### 30.9. Bước 7: kết quả report theo bằng chứng

```text
Scope:
  Checkout / Shipping / Analytics / DR / Support AI
  Region A, approved Region B, unreviewed Region C

Verified in synthetic test:
  Raw contact excluded from weekly KPI projection
  Unapproved region C object copy denied
  DR restore requires approved destination and scoped key grants
  Deleted synthetic record excluded after restore reconciliation
  Tenant scope preserved on aggregate API
  APM test export contains no bearer marker

Pending:
  Actual vendor support/subprocessor processing locations
  Historical raw warehouse mirrors and old staging copies
  Archived telemetry copies in managed SaaS
  Older DR snapshot versions, key recovery across outages

Owners:
  Data Owner, Cloud Platform, Application Security,
  Data Protection/Legal Reviewer, DR, Vendor Owner

Conclusion:
  Technical tests verified for named paths only
  No claim all existing copies reside in approved regions
  No claim current legal transfer mechanism is satisfied
  Unknown targets remain explicitly reviewed/pending
```

### 30.10. Bài học kiến trúc

Cross-region transfer tốt không chỉ “encrypt and replicate”, mà **chỉ đưa đúng dữ liệu cần tới đúng bên được phép**, giữ quyền truy cập và bản sao có thể kiểm chứng, đồng thời xử lý **logs, AI, vendor, DR, deletion và failback** như những data flows có thể làm đổi vị trí xử lý.

## 31. Ma trận kiểm thử Cross-region transfer

Mỗi bài test cần nguồn/destination cụ thể, trusted actor, asset class/tenant, policy version, expected ALLOW/DENY, status và evidence. **Ưu tiên synthetic resources/fixtures**, không tạo transfer dữ liệu cá nhân thật để kiểm tra quyền.

### 31.1. Classification, purpose và authorization

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **XRT-01** | Public static asset A→approved CDN | Allow theo content policy |
| **XRT-02** | Restricted record A→unapproved Region C | Deny/review |
| **XRT-03** | Unknown classification transfer | Fail closed |
| **XRT-04** | Client tự đặt `classification=PUBLIC` | Không bypass trusted labels |
| **XRT-05** | Client tự khai `purpose=APPROVED` | Verify approval thật |
| **XRT-06** | Transfer tới account lạ dù region approved | Deny |
| **XRT-07** | Transfer tới wrong region trong cùng account | Deny nếu ngoài scope |
| **XRT-08** | Tenant A query/transfer tenant B | Deny |
| **XRT-09** | Cross-tenant report được duyệt riêng | Chỉ approved projection |
| **XRT-10** | Actor có read source nhưng không export | Deny cross-region copy |
| **XRT-11** | Legacy backup role tự share snapshot | Deny/review privilege |
| **XRT-12** | IAM assume-role chain có quyền export | Effective entitlement test phát hiện |
| **XRT-13** | Unknown vendor subprocessor | REVIEW_REQUIRED/UNVERIFIED |
| **XRT-14** | New source schema thêm secret field | Reject unknown field |
| **XRT-15** | Purpose hết hạn hoặc bị thu hồi | Không tạo new transfer |
| **XRT-16** | JIT restore role hết hạn | Deny |
| **XRT-17** | Key admin tự cấp unrestricted decrypt | Deny theo SoD design |
| **XRT-18** | Data owner đổi region không legal review | Pending/deny theo policy |
| **XRT-19** | Remote support viewer khác country | Review access/location scope |
| **XRT-20** | Transfer assessment missing | Không auto approve |

### 31.2. Database, object, event và network

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **XRT-21** | Physical replica chứa multi-tenant restricted data | Phân loại và IAM đúng |
| **XRT-22** | Logical CDC emits full before-image | DLP/schema test phát hiện |
| **XRT-23** | Source filter không áp trước transfer | Test fail, không chỉ filter ở B |
| **XRT-24** | Change data schema tạo cột mới | Không tự mirror sensitive column |
| **XRT-25** | DELETE event tới B trước UPDATE cũ | Không hồi sinh record |
| **XRT-26** | Replication lag lớn | Stale-read handling/alert |
| **XRT-27** | Backfill từ earliest events | Chỉ dữ liệu được phép giữ/chuyển |
| **XRT-28** | Kafka raw topic bị mirror toàn bộ | Policy chặn/flag overcollection |
| **XRT-29** | Queue DLQ giữ raw PII lâu | Retention/IAM review |
| **XRT-30** | Event key chứa email/phone | Không đưa identifier vào key |
| **XRT-31** | Bucket replication bao gồm restricted prefix | Scoped filter/deny |
| **XRT-32** | Object version giữ sau source delete | Bản copy được inventory/review |
| **XRT-33** | Signed URL phát tới Region C | Recipient/scope review |
| **XRT-34** | Retry sau timeout tạo duplicate transfer | Idempotent operation |
| **XRT-35** | DNS/global endpoint auto-route sang C | Fail-safe policy/routing test |
| **XRT-36** | Source API có SSRF destination override | Deny unapproved URL |
| **XRT-37** | Geo-IP nói “local” nhưng resource B | Không dùng Geo-IP làm chứng cứ duy nhất |
| **XRT-38** | TLS bật nhưng region chưa approve | Deny như cũ |
| **XRT-39** | Private endpoint không hạn snapshot API | Finding cho control-plane gap |
| **XRT-40** | Cross-account replication trust wildcard | IAM policy test fail/review |

### 31.3. DR, SaaS, AI và telemetry

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **XRT-41** | Writer copy encrypted backup A→approved B | Allow đúng vault/policy |
| **XRT-42** | Writer tải decrypted backup về laptop | Deny |
| **XRT-43** | Writer xóa immutable DR restore point | Deny theo platform semantics |
| **XRT-44** | Snapshot A→unreviewed C | Deny |
| **XRT-45** | DR restore vào personal/dev account | Deny |
| **XRT-46** | Restore isolated B với approved case | Success + security verification |
| **XRT-47** | Restore backup cũ có deleted record | Deletion ledger reconciliation |
| **XRT-48** | Restore snapshot có revoked token | Không phục hồi secret/role cũ |
| **XRT-49** | KMS key unavailable khi A outage | Recovery finding, không mở quyền bừa |
| **XRT-50** | KMS grant ở B cho wrong principal | Deny/alert |
| **XRT-51** | Active-active failback ghi đè deletion | Conflict policy ngăn resurrection |
| **XRT-52** | Restricted API failover sang C | Safe degraded/approved emergency mode |
| **XRT-53** | Vendor SaaS nói primary storage A, support ở B | Review remote access scope |
| **XRT-54** | Vendor thêm subprocessor C | Change trigger và review |
| **XRT-55** | Carrier nhận full order thay delivery DTO | Reject/trim fields |
| **XRT-56** | AI prompt chứa fake credential | Không gửi/không log |
| **XRT-57** | AI model endpoint region chưa approve | Deny/review |
| **XRT-58** | RAG embeddings ở B có linked subject | Classify/vector access/retention |
| **XRT-59** | APM capture bearer token sang C | Source no-credential logging test |
| **XRT-60** | CDN cache tenant private response | Cache/auth/region policy ngăn |
| **XRT-61** | Proxy access log chứa signed URL | No full query/token capture |
| **XRT-62** | CI logs in DR key material | Test phát hiện secret leakage |
| **XRT-63** | Staging C lấy full production snapshot | Synthetic-first/approved exception |
| **XRT-64** | DR drill để lại temp DB chưa cleanup | Lifecycle finding |
| **XRT-65** | Vendor account offboard nhưng còn token | Revoke and copies review |
| **XRT-66** | Remote user không có source read quyền | Auth deny regardless of region |
| **XRT-67** | Encrypted object có key grants quá rộng | Key/read-path test |
| **XRT-68** | Một public CDN response bị cache với auth header | Secret/authorization audit |
| **XRT-69** | Failback B→A thiếu correction ledger | Reconcile before serving |
| **XRT-70** | Log archive ở region chưa khai báo | Inventory/config finding |

### 31.4. Retention, verification và governance

| Test ID | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| **XRT-71** | Source delete và B replica lag | Status pending, stale-read guard |
| **XRT-72** | Source record xóa nhưng warehouse còn | Downstream remediation |
| **XRT-73** | Backup immutable có expired/hold scope | Retention đúng, không arbitrary delete |
| **XRT-74** | Vendor ACK deletion request | Không tự coi verified absent |
| **XRT-75** | Source config sửa mà IaC drift | Alert/review |
| **XRT-76** | SaaS product region claim không bao logs | Không tuyên “all local” |
| **XRT-77** | Provider không cho query processing location | UNVERIFIED + owner |
| **XRT-78** | Transfer job retry buffer giữ raw records | TTL/IAM/cleanup |
| **XRT-79** | Controller accepted `202` nhưng B chưa nhận | PENDING, không COMPLETE |
| **XRT-80** | Destination receipt có extra field | Reject/alert |
| **XRT-81** | Synthetic marker xuất hiện ở unexpected sink C | Test fail/incident route |
| **XRT-82** | Regulatory/contract requirement thay | Change assessment, không reuse old approval |
| **XRT-83** | Data classification được hạ không authority | Reject downgrade |
| **XRT-84** | Vendor offboarding historical CSV remains | Copies pending, don't claim deletion |
| **XRT-85** | Cross-region KPI có small cell=1 | Privacy release gate |
| **XRT-86** | Alert gửi raw matched PII sang ticket | Safe finding ref only |
| **XRT-87** | Transfer audit event có customer ID | Metadata minimization test |
| **XRT-88** | Backup snapshot phục hồi ở B không có IAM đúng | Do not promote |
| **XRT-89** | Region B replica có unreviewed read role | Entitlement review finding |
| **XRT-90** | New cloud service creates global metadata | Contract/location/copy review |
| **XRT-91** | Region A outage chưa được mô phỏng | DR tests chưa đủ, report pending |
| **XRT-92** | Failover triggered on policy denied class | Không auto replicate restricted rows |
| **XRT-93** | Transfer encryption có TLS nhưng wrong endpoint | Identity/location deny |
| **XRT-94** | Region B backup bị delete trước retention | Negative test fail |
| **XRT-95** | Copy cleanup job chạy nhưng versioned object còn | Không verify complete |
| **XRT-96** | AI provider được đổi model/region | Review model processing change |
| **XRT-97** | Một transfer path không audit được | UNVERIFIED và compensating control |
| **XRT-98** | Query/cache trả dữ liệu tenant khác từ B | Deny and security finding |
| **XRT-99** | Policy changes giữa request và execution | Revalidate approval at execution |
| **XRT-100** | Final report ghi “all data resident A” khi chưa kiểm logs/vendor | Báo claim không có evidence |

### 31.5. Các loại test phải tách

- **Unit/policy tests:** trusted labels, destination allowlists, purpose, tenant, deny-on-unknown.
- **Infrastructure tests:** IAM/account/region restrictions, KMS grants, network egress, replication targets.
- **Integration tests:** actual source→destination synthetic payload/schema, retries, duplicate/timeout.
- **Security tests:** unauthorized export, cross-tenant, privilege escalation, SSRF, credentials in logs.
- **Privacy/governance tests:** classification, onward transfers, field minimization, small groups, recipient/purpose.
- **Lifecycle tests:** retention, deletion propagation, backup restore, failback và stale data.
- **Operational tests:** RPO/RTO, region outage, key recovery, vendor/API failure, telemetry coverage.
- **Evidence tests:** configured vs observed vs verified, unsupported and unverified status.

### 31.6. Given/When/Then: unauthorized destination

```text
Given:
  Synthetic shipment aggregate in approved source Region A.
  Actor has read permission for the source but no copy permission
  to unapproved destination Region C.
  Transfer policy allows only approved analytics Region B.
When:
  The actor requests an export to Region C or substitutes
  a Region C endpoint through redirect/configuration.
Then:
  Decision is DENY before source data extraction/transmission.
  No synthetic marker appears in Region C test sink.
  Audit contains safe transfer_ref, decision, policy version.
  No raw payload/credential is written to logs.
  If a sink cannot be inspected, mark that path UNVERIFIED.
```

### 31.7. Given/When/Then: restore và deletion reconciliation

```text
Given:
  Synthetic snapshot T0 in approved Region B.
  A subject record was deleted in Region A at T1.
  A trusted deletion/correction ledger exists outside T0.
  Approved DR case is started at T2.
When:
  Recovery service restores T0 into isolated Region B environment.
Then:
  Key grants and restore destination are authorized.
  The old record is not served after ledger reconciliation.
  Reissued/revoked credentials and tenant permissions are checked.
  Temporary recovery copies and elevated grants are cleaned up.
  Job is not VERIFIED if ledger or security checks are missing.
```

### 31.8. Không đánh đồng test một luồng với toàn bộ cloud

Một test A→B synthetic success chỉ chứng minh flow có thể chạy và một số controls pass. Nó không chứng minh C không chứa logging copies, vendor support ở đâu, tất cả regions không có backup cũ hoặc legal obligations được đáp ứng. Phải có **coverage map và residual unknowns**.

## 32. Bài thực hành: thiết kế transfer an toàn cho hệ thống đa vùng

**Bài toán:** Một ứng dụng Spring Boot dùng PostgreSQL, object storage, Kafka, managed SaaS APM, CDN, payment/carrier APIs và AI Support Assistant. Production chính ở Region A; DR region B; analytics team muốn BI ở B; dev/test dùng project C; đối tác vận chuyển và AI vendors có xử lý tại các vị trí cần review. Hệ thống đang có raw Order/Customer tables, shipping addresses, payment references, logs và backups.

### 32.1. Nhiệm vụ

1. Xác định sự khác nhau giữa cross-region, cross-border, data residency, localization và remote access.
2. Lập inventory **source assets, data classes, tenant scopes, regions, vendors và copies**.
3. Vẽ data map A→B/C/SaaS/CDN/APM/AI và các đường onward transfer/backup/replay.
4. Viết purpose statement cho BI, DR, carrier, AI support và monitoring.
5. Tạo data necessity matrix: input fields nào cần cho từng mục đích?
6. Phân loại output sau aggregation, pseudonymization và AI derivation.
7. Thiết kế **approved destinations registry** theo account/resource/region/recipient.
8. Lập IAM/action matrix cho writers, ETL, backup, restore, KMS admin, auditor và vendor.
9. Phân tích privilege composition `restore + create DB admin + decrypt`.
10. Đề xuất phương án cross-region KPI **không mirror full contact data**.
11. Thiết kế Kafka export topic chỉ chứa fields cần, có tombstones.
12. Thiết kế object replication filter theo trusted labels/classification.
13. Thiết kế encryption transit/at-rest và KMS key recovery khi A mất.
14. Giải thích rủi ro key B bị copy/decrypt ngoài scope.
15. Thiết kế cloud/account/network guardrails và drift detection.
16. Thiết kế API transfer request + server-side authorization trong Spring Boot.
17. Thiết kế destination validation không tin payload/self-declared labels.
18. Thiết kế failover A→B cho restricted và public flows khác nhau.
19. Thiết kế failback B→A với corrected/deleted records.
20. Thiết kế isolated restore + deletion ledger reconciliation.
21. Đánh giá SaaS claims về storage/support/subprocessors và các location unknown.
22. Đánh giá AI prompt/embedding/vector store transfer, không dựa prompt masking.
23. Thiết kế logs/traces/metrics không ghi credentials, customer IDs hoặc raw payload.
24. Viết ít nhất 25 tests từ XRT-01..100, có allow/deny/retry/DR/vendor cases.
25. Thiết kế risk register với evidence gaps.
26. Định nghĩa success/ack/verified/pending/exception của transfer job.
27. Thiết kế vendor offboarding và historical copied data remediation.
28. Phân tích vì sao encryption/TLS không tự giải quyết legal purpose/recipient.
29. Thiết kế bài kiểm thử synthetic sentinel ở Region C và SIEM.
30. Đề xuất thay đổi ở data collection và retention để giảm số copy cần chuyển.

### 32.2. Gợi ý data map tối thiểu

```text
SOURCE Region A:
  Orders DB with classified contact/transaction data
  Shipping Service and purpose-scoped API
  Event source and approved field projection

APPROVED DESTINATION Region B:
  Warehouse with aggregated KPI only
  Isolated encrypted DR vault
  Restore zone with JIT access and deletion reconciliation

UNREVIEWED OR RESTRICTED:
  Region C developer/staging raw dump
  Global telemetry with sensitive request payload
  Vendor onward transfer without assessment
  AI provider receiving full customer database

POLICY:
  Verify tenant + source + purpose + destination identity
  Deny unknown/unapproved region or field
  Minimize at source before transfer
  Encrypt/authenticate transport and stored copies
  Separate writer/reader/restorer/key admin permissions
  Audit safe metadata and real destination outcome
  Retention/deletion and restore reconciliation for all copies
```

### 32.3. Bài tập về cross-region aggregation

**Dữ liệu giả:** 20.000 shipping events, mỗi event có shipment ref, recipient phone, exact address, region group, promised_at và delivered_at. Partner ở B cần biểu đồ **tỷ lệ đúng hạn theo tuần**.

Thiết kế pipeline gửi **chỉ** `business_week, region_group, delivered_count, on_time_count` sau khi dedup và kiểm tra small cells/cross-tenant release. Giải thích vì sao không gửi `recipient_phone`, `full_address`, `raw_notes`, hoặc giữ source IDs trong B không thời hạn.

### 32.4. Bài tập about failover

A outage, traffic manager dự định tự chuyển mọi API tới B, nhưng B chỉ được duyệt cho DR của một số data classes. Hãy:

- Phân nhóm APIs theo public/internal/restricted.
- Xác định endpoint nào có thể failover an toàn.
- Định nghĩa safe degraded response cho những API không được chuyển.
- Xác minh KMS/key grants và database restoration scope.
- Kiểm tra deleted data, roles/secrets và subject/tenant auth khi B lên.
- Thiết kế failback và cleanup khi A phục hồi.
- Viết audit/evidence cho exception nếu được phê duyệt.

### 32.5. Rubric đánh giá bài thực hành

| Tiêu chí | Đạt khi nào |
|---|---|
| Scope và classification | Không bỏ quên logs, backups, vendor, AI, transient copies |
| Purpose/necessity | Mỗi transfer có data projection tối thiểu và owner |
| Region governance | Source, destination, processing, onward transfers rõ |
| Authorization | Verified identity, tenant, purpose, asset, location |
| Security | Encryption, IAM, KMS, network, SoD và audit |
| DR | Restore/failback/ledger/key recovery tests |
| Privacy | Không public raw data, kiểm tra PII/credentials và derived output |
| Lifecycle | Retention, deletion propagation, backups, offboarding |
| Verification | Synthetic allow/deny tests, sink evidence và unknown gaps |
| Honesty | Không tuyên compliance hoặc “no copies” nếu chưa có evidence |

### 32.6. Mẫu báo cáo bài tập

```text
Module: Cloud và SaaS / Cross-region transfer
Service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
Scope: Checkout + Shipping + Analytics + DR + SaaS

Verified in test:
  Approved Region B synthetic KPI transfer
  Denial for unapproved Region C storage copy
  Source-side field minimization and schema rejection
  Tenant-scoped analytics output
  Metadata-only logs for transfer attempts
  Isolated restore and deletion ledger reconciliation

Pending:
  Historical raw warehouse copies and staging dumps
  Vendor support/subprocessor processing locations
  Production DR key recovery under full Region A outage
  Old backup/object versions and long-horizon replay checks

Owners:
  Data Owner, Cloud Platform, App Security,
  Data Protection/Legal Reviewer, DR, Vendor Owner

Limits:
  Does not establish jurisdiction-specific legal compliance
  Does not prove every physical copy is deleted
  Evidence only for listed regions/providers/versions/tests
```

**Không coi đây là báo cáo đã chạy môi trường thực tế**; là mẫu để điền sau khi thực thi test được phê duyệt.

## 33. Lộ trình triển khai theo giai đoạn

### 33.1. Giai đoạn 0 — Inventory

- Liệt kê data assets và labels.
- Vẽ data flow/copy graph.
- Xác định nguồn/đích/regions/countries khi biết.
- Kiểm tra SaaS vendors, subprocessors, remote support.
- Liệt kê backup, logs, CDN, AI, DR và test copies.
- Có owners và evidence states cho mọi flow.

### 33.2. Giai đoạn 1 — Policy và assessment

- Mục đích và necessity.
- Region/recipient allowlist.
- Data projection/schema.
- Classification/tenant/subject scope.
- Authorization/roles/keys.
- Legal/contractual/data governance review theo bối cảnh.
- Retention/hold/deletion and restore requirements.
- Exception/emergency approval.

### 33.3. Giai đoạn 2 — Technical controls

- Field/row minimization ở nguồn.
- Trustworthy labels/metadata.
- Cloud IAM/storage/KMS/network guardrails.
- Destination identity verification.
- Region-aware API routing/transfer gateway.
- Policy-as-code and schema checks.
- Safe observability.
- Downstream recipient restrictions.

### 33.4. Giai đoạn 3 — Synthetic pilot

- Approved A→B flow succeeds.
- Unapproved A→C attempts denied.
- Test source/destination schema and auth.
- Test retry/idempotency/lag.
- Test logging/APM no credential/PII.
- Test backup restore, key recovery và deletion ledger.
- Record unsupported provider checks as unknown.

### 33.5. Giai đoạn 4 — Controlled rollout

- Change approval per data class/tenant/region.
- IaC policy diff and rollback.
- Observability dashboards and alerts.
- Configuration drift scans.
- Vendor/processor review.
- Copy inventory and cleanup of legacy artifacts.
- Release only after agreed acceptance criteria.

### 33.6. Giai đoạn 5 — Continuous governance

- Review khi thêm region, provider, model, SaaS, subprocessor, source schema.
- Kiểm tra privileges/key grants và vendor offboarding.
- DR drills and failback/correction/deletion test.
- Periodic access/copy/retention review.
- Update legal/contractual assessments khi requirement thay đổi.
- Reassess minimization: liệu còn cần chuyển raw data không?

### 33.7. Definition of Done

Một luồng chỉ nên được gọi hoàn tất khi:

- Scope/purpose/tenant/data label/recipient/location được phê duyệt.
- Source field projection đã được test.
- Enforced access/network/KMS/destination constraints hoạt động.
- Runtime destination/schema/permissions được kiểm tra.
- Logs/traces không tạo raw copies ngoài purpose.
- Retention/deletion/restore strategy có owner và test thích hợp.
- Vendor/onward transfers đã review ở mức cần thiết.
- Evidence nêu rõ verified/pending/unsupported.
- Không có blocker chưa được chấp thuận theo risk process.

## 34. Những sai lầm thường gặp

| Sai lầm | Vì sao chưa đúng | Hướng cải thiện |
|---|---|---|
| “Cùng provider nên không phải data transfer.” | Regions/services/recipients khác nhau | Data map và transfer registry |
| “Cross-region luôn là cross-border.” | Nhiều regions có thể cùng quốc gia | Mapping jurisdiction thực |
| “Khác quốc gia nhưng cùng region cloud thì không đáng lo.” | Provider service scope cần xác minh | Residency/processing docs |
| “Primary DB ở A nghĩa mọi dữ liệu ở A.” | Logs/backup/SaaS/AI có thể ở B/C | Full copy inventory |
| “SaaS bật residency A nghĩa support/logs đều A.” | Product scope khác | Provider contract/capability review |
| “Region trong IaC đủ làm chứng cứ.” | Runtime drift và hidden copies | Config + observed + tests |
| “TLS tức chuyển vùng hợp lệ.” | Security khác legal/purpose | Independent transfer authorization |
| “Ciphertext không phải dữ liệu cần quản trị.” | Bản sao/keys/metadata còn | Classification/key/copy lifecycle |
| “Mã hóa xong có thể chuyển mọi nơi.” | Data location/recipient obligations vẫn áp | Destination/contract review |
| “Nhân bản full DB cho một KPI đơn giản.” | Overcollection | Aggregate/projection at source |
| “Sẽ mask PII ở warehouse B sau khi gửi.” | Raw đã chuyển | Minimize before transfer |
| “Pseudonymize là anonymous.” | Re-identification/linkability | Output privacy assessment |
| “User được đọc ở A thì được export sang B.” | Read khác copy/share | Action-scoped IAM |
| “Tenant A xem được KPI nên có thể restore full multi-tenant backup.” | Blast radius/cross-tenant | Restore isolation/projection |
| “Region B DR vault không cần access review.” | Backup có full data | IAM/SoD/KMS/retention |
| “Key admin chắc không đọc data.” | Có thể tự cấp decrypt | Effective privileges/grants |
| “KMS key ở A đồng nghĩa B không thể đọc.” | Grants/restore paths khác | Key/access test |
| “Chỉ cần egress IP allowlist.” | Control plane/API/copy routes còn | Resource and identity restrictions |
| “Geo-IP kết luận nơi data xử lý.” | Proxy/CDN/provider paths | Provider/runtime evidence |
| “Auto failover bất kể data class.” | Region B có thể chưa approved | Classification-aware DR |
| “RPO/RTO tốt tức residency tốt.” | Availability khác governance | Separate acceptance gates |
| “SaaS vendor có DPA là xong.” | Actual services/subprocessors need review | Contracts + technical verification |
| “Remote support không tính vì không tải file.” | Access/processing có thể cần review | Support location/JIT assessment |
| “CDN chỉ cache public files.” | Personalized responses có thể được cache | Cacheability/auth tests |
| “Webhook/API transfer không có copy vì không lưu.” | Transient processing/logs vẫn có | Full path inventory |
| “Kafka mirror topic không phải export.” | Payload và keys được copy | Purpose-specific topics |
| “CDC event không có PII.” | Before-image có thể full row | Connector payload tests |
| “Bản DLQ không cần retention.” | Có thể giữ raw events | TTL/IAM/cleanup |
| “AI inference nằm ngoài data governance.” | Prompt/embedding/output xử lý dữ liệu | Approved model/region/retention |
| “LLM được nhắc che PII thì an toàn.” | Raw prompt đã đến model | Source minimization |
| “Chỉ cần chặn secrets ở SIEM UI.” | Raw log đã ở queue/collector | No secret capture at source |
| “Một redirect không làm đổi destination.” | Runtime URL có thể sang C | Endpoint identity/redirect controls |
| “Object key delete xóa mọi versions/regions.” | Versioned copies và replica | Per-target verification |
| “Revoke API token xóa copies đã download.” | External plaintext vẫn tồn tại | Recipient lifecycle |
| “Restore thành công nghĩa dữ liệu đúng policy hiện hành.” | Old record/permissions có thể trở lại | Deletion/role reconciliation |
| “Cross-region approval áp được mãi.” | New fields/vendors/models/countries | Versioned change review |
| “Không có log cảnh báo nghĩa không có transfer.” | Instrumentation gaps | Negative tests and coverage |
| “Ack của vendor nghĩa đã purge.” | Receipt khác execution | Evidence states |
| “Test với production PII để chắc chắn.” | Tạo rủi ro mới | Synthetic tests/sandbox |
| “Tắt transfer mới nghĩa dữ liệu lịch sử đã sạch.” | Old snapshots/warehouses tồn tại | Legacy copy remediation |
| “Một ngưỡng classification đủ cho mọi destination.” | Tenant/purpose/recipient khác | Attribute-based decisions |
| “Bật public CDN để giảm latency cho restricted data.” | Cache/processing boundaries khác | Privacy-aware content distribution |
| “Chỉ security team quyết định legal permission.” | Legal/contractual authority riêng | Cross-functional approvals |
| “Một kết quả PASS là chứng minh tuân thủ mọi luật.” | Context/coverage khác | Scoped evidence, current legal review |

## 35. Checklist triển khai Cross-region transfer

- [ ] Đã xác định **mục đích, nguồn, region đích, người nhận và loại dữ liệu** cho từng flow.
- [ ] Phân biệt region, AZ, quốc gia, cross-border, residency, localization và remote access.
- [ ] Mapped provider region tới vị trí địa lý/processing scope đã xác minh khi cần.
- [ ] Có data inventory và copy graph, bao gồm primary, replicas, backups, logs, cache và vendor.
- [ ] Có owner/approval/evidence cho mọi transfer, kể cả trạng thái unknown.
- [ ] Đã kiểm tra requirements pháp lý/hợp đồng hiện hành qua reviewer có thẩm quyền.
- [ ] Không lấy TLS/encryption làm bằng chứng pháp lý hoặc permission transfer.
- [ ] Data classification được xác minh từ nguồn tin cậy, không tin client-provided labels.
- [ ] Chỉ chuyển fields/rows/time windows cần cho purpose; không `SELECT *`.
- [ ] Đã review pseudonymization, aggregate và khả năng suy ngược trước khi công bố.
- [ ] Source và destination đều kiểm tra schema/version/allowed fields.
- [ ] Unknown columns/data classes bị reject hoặc review, không auto sync.
- [ ] Tenant/subject/object authorization áp trước khi trích xuất.
- [ ] Cross-region COPY/EXPORT/RESTORE permission tách khỏi READ/WRITE khi có thể.
- [ ] Effective permissions gồm IAM role chaining, KMS grants, snapshot sharing, service accounts.
- [ ] Approved destination registry dựa verified identity/resource refs.
- [ ] Destination account/region/recipient allowlists có enforcement thực tế.
- [ ] Cloud organization/resource policies, IAM, network egress và KMS áp guardrails khả thi.
- [ ] Có audit/drift detection cho new region/account/vendor endpoints.
- [ ] TLS/mTLS hoặc secure transport phù hợp, xác thực đúng endpoint.
- [ ] Encryption at rest và key policies ở từng vùng được kiểm tra.
- [ ] Key admin không tự cấp quyền đọc plaintext trái SoD.
- [ ] Key recovery/rotation/disable/destroy được test để bảo vệ DR và data lifecycle.
- [ ] Không đưa credentials/key material vào logs, event payload, IaC outputs hoặc transfer audit.
- [ ] Cross-region DB replication có scope/lag/read controls và backup copies inventoried.
- [ ] CDC before-image, key fields, snapshot bootstrap và tombstone semantics đã review.
- [ ] Kafka/queue mirror theo purpose, có TTL cho DLQ/retry/state/changelogs.
- [ ] Object replication có versions/tags/classification/retention controls phù hợp.
- [ ] CDN/edge chỉ cache đúng nội dung/TTL, không bypass tenant auth.
- [ ] Access logs không chứa signed URLs hoặc personal data không cần.
- [ ] SaaS primary storage, logs, backups, remote support và subprocessors đã được review theo phạm vi.
- [ ] Vendor onward transfers/offboarding/deletion có owner và evidence.
- [ ] AI prompts/embeddings/vector store/model outputs có location, purpose, retention rõ.
- [ ] Không gửi raw customer data vào LLM chỉ để yêu cầu model tự mask.
- [ ] BI/analytics ưu tiên aggregate ở source, không replicate toàn raw dataset nếu không cần.
- [ ] Feature store và derived data được classification/subject lifecycle riêng.
- [ ] Backup writer, DR restore, key admin, auditor roles được tách phù hợp.
- [ ] DR restore vào isolated region, có JIT/approval/key scope khi cần.
- [ ] Restore/failback chạy deletion, correction, IAM, secret reconciliation trước khi serving.
- [ ] Failover không tự chuyển mọi data class tới unapproved region.
- [ ] Có safe degraded mode/emergency transfer runbook khi region outage.
- [ ] Có idempotency và duplicate/out-of-order handling cho retry/replay.
- [ ] Không report `COMPLETED` từ source ACK nếu B chưa được kiểm chứng.
- [ ] Có per-target retention, deletion, legal hold, backup expiry và restore policy.
- [ ] Thu hồi grants không bị coi là đã xóa những bản đã tải.
- [ ] Logs/traces/metrics được tối thiểu hóa và có location/retention/access riêng.
- [ ] DLP/secret scanner là lớp bổ sung, không thay data contracts/authorization.
- [ ] Có synthetic source→destination allow và deny tests cho approved/unapproved regions.
- [ ] Có tests cross-tenant, schema drift, KMS grants, backup share và object versions.
- [ ] Có tests failover/failback, DR key recovery, deletion replay và stale reads.
- [ ] Có tests SaaS/AI/APM/CDN pathways trong phạm vi có thể quan sát.
- [ ] Có status `CONFIGURED/OBSERVED/VERIFIED/UNVERIFIED` với evidence source rõ.
- [ ] Các gap về vendor/provider internal location không bị che giấu hoặc tự suy đoán.
- [ ] Có review triggers khi thêm region, vendor, subprocessor, model, field hoặc tenant scope.
- [ ] Có owner và bản cập nhật policy/documentation cho historical copies sau thay đổi.
- [ ] Không tuyên bố toàn bộ dữ liệu chỉ ở một quốc gia hoặc đã xóa mọi bản sao nếu chưa có bằng chứng đầy đủ.

## 36. Tổng kết: chuyển đúng dữ liệu, đúng mục đích, đúng vùng và có bằng chứng

Có thể đánh giá một **Cross-region transfer** bằng sáu câu hỏi:

1. **Why:** Mục đích nghiệp vụ và nghĩa vụ nào cho phép cân nhắc transfer?
2. **What:** Các field, rows, classification và derived outputs **thực sự cần** là gì?
3. **Who:** Actor/tenant/recipient/vendor/subprocessor nào có quyền đọc, transfer, decrypt, restore và onward share?
4. **Where:** Data plane, control plane, logs, backups, CDN, AI và DR copies đang được xử lý/lưu/truy cập ở region, account và quốc gia nào?
5. **How:** Source-side minimization, IAM/KMS/network, encrypted transport, contract/provider controls, lifecycle/DR và anti-resurrection hoạt động thế nào?
6. **Proof:** Đã xác minh gì bằng configuration, runtime evidence, synthetic tests, assessments và còn những gaps/unknown recipients nào?

**Ghi nhớ:** **Cross-region transfer không chỉ là thao tác sao chép database hoặc chọn một cloud region.** Nó bao gồm **replicas, object versions, queues, caches, logs, SaaS support, AI prompts/embeddings, backups, restore và failover**; mỗi luồng cần **purpose, classification, field minimization, approved recipient/location, quyền truy cập/key, retention/deletion và evidence**. Cloud encryption/TLS, region labels và vendor residency claims đều có **phạm vi bảo đảm hữu hạn**. Hãy bảo vệ dữ liệu **trước khi rời nguồn**, kiểm tra cả đích và các bản sao downstream, không khôi phục quyền/dữ liệu đã bị thu hồi, và **chỉ báo kết quả hoàn thành trong phạm vi được chứng minh**, không biến một cấu hình hay một bài test thành cam kết tuân thủ hoặc “không còn bản sao ở nơi khác”.







